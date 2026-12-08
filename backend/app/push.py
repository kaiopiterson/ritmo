"""Web Push reminders for the focus timer and scheduled activities.

Design notes:
- Optional: enabled only when VAPID_PRIVATE_KEY and VAPID_SUBJECT are configured.
- The server posts to browser push services only. Endpoints are restricted to an
  allowlist of known push-service hosts so a subscription cannot turn the API into
  a request relay (SSRF).
- Payloads are encrypted end to end (RFC 8291, aes128gcm) and carry generic text:
  no activity titles, notes or conversation content.
- Reminders go through an outbox (PushEvent) keyed per event, so each reminder is
  sent at most once even if reconcile runs from several requests or the loop.
- Single process: the loop takes a PostgreSQL advisory lock so a second worker
  would skip rather than duplicate sends.
"""
import asyncio
import base64
import json
import logging
import os
import time
from urllib.parse import urlsplit

import http_ece
import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlmodel import Session, select

from .models import PushEvent, PushSubscription, Task, Timer, User

log = logging.getLogger('ritmo.push')

MAX_SUBSCRIPTIONS_PER_USER = 10
STALE_AFTER_SECONDS = 300          # never deliver a reminder older than 5 minutes
TASK_WINDOW_SECONDS = 120          # scheduled activities are picked up within 2 minutes
EVENT_RETENTION_SECONDS = 2 * 86400
MAX_FAILURES = 5
LOOP_SECONDS = 15
ADVISORY_LOCK_ID = 734821910
ALLOWED_HOSTS = {'fcm.googleapis.com', 'updates.push.services.mozilla.com', 'web.push.apple.com'}
ALLOWED_SUFFIXES = ('.push.apple.com', '.notify.windows.com')

MESSAGES = {
    'focus_end': ('Uma pausa para recarregar', 'Seu bloco terminou. Respire, descanse e beba água.', 'ritmo-timer'),
    'break_end': ('Pausa concluída', 'Volte quando estiver pronto; o próximo bloco começa por um clique.', 'ritmo-timer'),
    'task': ('Hora de uma atividade', 'Uma atividade agendada começa agora. Abra o Ritmo para ver.', None),
    # Discreet on the lock screen: no title, no time, no place.
    'prep': ('Hora de se preparar', 'Um compromisso se aproxima. Abra o Ritmo para ver.', None),
    'test': ('Lembretes ativos', 'É assim que os avisos do Ritmo vão chegar neste aparelho.', 'ritmo-test'),
}


class PushError(Exception):
    def __init__(self, status: int | None):
        self.status = status
        super().__init__(f'push_failed:{status}')


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode()


def _private_key():
    raw = os.getenv('VAPID_PRIVATE_KEY', '').strip()
    if not raw:
        return None
    try:
        secret = _b64decode(raw)
        if len(secret) != 32:
            return None
        return ec.derive_private_key(int.from_bytes(secret, 'big'), ec.SECP256R1())
    except (ValueError, TypeError):
        return None


def enabled() -> bool:
    subject = os.getenv('VAPID_SUBJECT', '').strip()
    return bool(_private_key() and (subject.startswith('mailto:') or subject.startswith('https://')))


def public_key() -> str | None:
    key = _private_key()
    if not key:
        return None
    return _b64encode(key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))


def valid_endpoint(endpoint: str) -> bool:
    try:
        url = urlsplit(endpoint)
        port = url.port
    except ValueError:
        return False
    host = (url.hostname or '').lower()
    return (url.scheme == 'https' and not url.username and not url.password and port in (None, 443)
            and (host in ALLOWED_HOSTS or any(host.endswith(suffix) for suffix in ALLOWED_SUFFIXES)))


def vapid_header(endpoint: str, now: float | None = None) -> str:
    key = _private_key()
    url = urlsplit(endpoint)
    header = _b64encode(json.dumps({'typ': 'JWT', 'alg': 'ES256'}, separators=(',', ':')).encode())
    claims = {'aud': f'{url.scheme}://{url.netloc}', 'exp': int((now or time.time()) + 12 * 3600),
              'sub': os.getenv('VAPID_SUBJECT', '').strip()}
    body = _b64encode(json.dumps(claims, separators=(',', ':')).encode())
    signing_input = f'{header}.{body}'.encode()
    r, s = decode_dss_signature(key.sign(signing_input, ec.ECDSA(hashes.SHA256())))
    signature = _b64encode(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))
    return f'vapid t={header}.{body}.{signature}, k={public_key()}'


def encrypt(payload: bytes, p256dh: str, auth: str) -> bytes:
    return http_ece.encrypt(payload, private_key=ec.generate_private_key(ec.SECP256R1()),
                            dh=_b64decode(p256dh), auth_secret=_b64decode(auth), version='aes128gcm')


def deliver(subscription: PushSubscription, payload: dict, ttl: int = 300) -> None:
    """Send one encrypted message. Replaced in tests; raises PushError on failure."""
    body = encrypt(json.dumps(payload).encode(), subscription.p256dh, subscription.auth)
    headers = {'Authorization': vapid_header(subscription.endpoint), 'Content-Encoding': 'aes128gcm',
               'Content-Type': 'application/octet-stream', 'TTL': str(ttl), 'Urgency': 'high'}
    try:
        with httpx.Client(timeout=httpx.Timeout(10, connect=5), follow_redirects=False) as client:
            response = client.post(subscription.endpoint, content=body, headers=headers)
    except httpx.HTTPError:
        raise PushError(None) from None
    if response.status_code not in (200, 201, 202):
        raise PushError(response.status_code)


def has_subscription(db: Session, user_id: str) -> bool:
    return db.exec(select(PushSubscription.id).where(PushSubscription.user_id == user_id)).first() is not None


def enqueue(db: Session, user_id: str, key: str, kind: str, event_at: float) -> None:
    """Record a reminder once. Cheap no-op when push is off or the user has no device."""
    if not enabled() or db.get(PushEvent, key) or not has_subscription(db, user_id):
        return
    db.add(PushEvent(key=key, user_id=user_id, kind=kind, event_at=event_at))


def payload_for(event: PushEvent) -> dict:
    title, body, tag = MESSAGES[event.kind]
    return {'title': title, 'body': body, 'tag': tag or f'ritmo-{event.key.split(":")[0]}-{event.key.split(":")[1]}', 'url': '/'}


def _send_to_user(db: Session, user_id: str, payload: dict) -> int:
    sent = 0
    for subscription in db.exec(select(PushSubscription).where(PushSubscription.user_id == user_id)).all():
        try:
            deliver(subscription, payload)
            subscription.last_success_at = time.time()
            subscription.failures = 0
            db.add(subscription)
            sent += 1
        except PushError as error:
            if error.status in (404, 410) or subscription.failures + 1 >= MAX_FAILURES:
                db.delete(subscription)
            else:
                subscription.failures += 1
                db.add(subscription)
            log.warning('Push delivery failed (status=%s); endpoint details omitted.', error.status)
    return sent


def reconcile_due_timers(engine, now: float) -> None:
    """Advance timers whose phase ended so reminders fire even with every page closed."""
    from .main import reconcile  # late import: main imports this module
    with Session(engine) as db:
        due = db.exec(select(Timer.user_id).where(Timer.running == True, Timer.ends_at <= now)).all()  # noqa: E712
    for user_id in due:
        with Session(engine) as db:
            # Same per-account lock order as authenticated requests.
            db.exec(select(User).where(User.id == user_id).with_for_update()).first()
            timer = db.get(Timer, user_id)
            if timer:
                reconcile(db, timer)
                db.commit()


def enqueue_task_reminders(engine, now: float) -> None:
    with Session(engine) as db:
        users = db.exec(select(PushSubscription.user_id).distinct()).all()
        if not users:
            return
        tasks = db.exec(select(Task).where(Task.user_id.in_(users), Task.status == 'pending',
                                           Task.scheduled_at > now - TASK_WINDOW_SECONDS,
                                           Task.scheduled_at <= now)).all()
        for task in tasks:
            enqueue(db, task.user_id, f'task:{task.id}:{int(task.scheduled_at)}', 'task', task.scheduled_at)
        # Optional preparation reminder, chosen per activity. The key carries the time and the
        # preparation, so an edit produces a new key and the old one is dropped before sending.
        preparing = db.exec(select(Task).where(Task.user_id.in_(users), Task.status == 'pending', Task.prep_reminder == True,  # noqa: E712
                                               Task.prep_minutes > 0, Task.scheduled_at > now,
                                               Task.scheduled_at <= now + 12 * 3600 + TASK_WINDOW_SECONDS)).all()
        for task in preparing:
            start = task.scheduled_at - task.prep_minutes * 60
            if now - TASK_WINDOW_SECONDS < start <= now:
                enqueue(db, task.user_id, prep_key(task), 'prep', start)
        db.commit()


def task_key(task: Task) -> str:
    return f'task:{task.id}:{int(task.scheduled_at)}' if task.scheduled_at is not None else ''


def prep_key(task: Task) -> str:
    return f'prep:{task.id}:{int(task.scheduled_at)}:{task.prep_minutes or 0}' if task.scheduled_at is not None else ''


def still_current(db: Session, event: PushEvent) -> bool:
    """An activity reminder is sent only if the activity still matches the reminder (no duplicates after edits)."""
    if event.kind not in ('task', 'prep'):
        return True
    task = db.get(Task, event.key.split(':')[1])
    if not task or task.user_id != event.user_id or task.status != 'pending':
        return False
    if event.kind == 'prep':
        return task.prep_reminder and prep_key(task) == event.key
    return task_key(task) == event.key


def send_pending(engine, now: float) -> int:
    sent = 0
    with Session(engine) as db:
        events = db.exec(select(PushEvent).where(PushEvent.sent_at == None).order_by(PushEvent.event_at)).all()  # noqa: E711
        for event in events:
            event.sent_at = now
            db.add(event)
            if event.event_at >= now - STALE_AFTER_SECONDS and event.kind in MESSAGES and still_current(db, event):
                sent += _send_to_user(db, event.user_id, payload_for(event))
            db.commit()
        for old in db.exec(select(PushEvent).where(PushEvent.created_at < now - EVENT_RETENTION_SECONDS)).all():
            db.delete(old)
        db.commit()
    return sent


def run_cycle(engine, now: float | None = None) -> int:
    now = now or time.time()
    with engine.connect() as connection:
        postgres = engine.dialect.name == 'postgresql'
        if postgres and not connection.execute(text(f'SELECT pg_try_advisory_lock({ADVISORY_LOCK_ID})')).scalar():
            return 0
        try:
            reconcile_due_timers(engine, now)
            enqueue_task_reminders(engine, now)
            return send_pending(engine, now)
        finally:
            if postgres:
                connection.execute(text(f'SELECT pg_advisory_unlock({ADVISORY_LOCK_ID})'))


async def maintain(engine_getter):
    while True:
        try:
            await asyncio.to_thread(run_cycle, engine_getter())
        except asyncio.CancelledError:
            raise
        except Exception:
            log.warning('Push reminder cycle failed; retrying.')
        await asyncio.sleep(LOOP_SECONDS)


class SubscriptionKeys(BaseModel):
    p256dh: str = Field(min_length=80, max_length=128)
    auth: str = Field(min_length=16, max_length=64)


class SubscriptionIn(BaseModel):
    endpoint: str = Field(min_length=20, max_length=1024)
    keys: SubscriptionKeys


class SubscriptionRemove(BaseModel):
    endpoint: str = Field(min_length=20, max_length=1024)


def _validate(body: SubscriptionIn):
    if not valid_endpoint(body.endpoint):
        raise HTTPException(400, 'Serviço de notificação não reconhecido. Use um navegador atualizado.')
    try:
        p256dh, auth = _b64decode(body.keys.p256dh), _b64decode(body.keys.auth)
    except (ValueError, TypeError):
        raise HTTPException(400, 'Chaves de notificação inválidas.') from None
    if len(p256dh) != 65 or p256dh[0] != 4 or len(auth) != 16:
        raise HTTPException(400, 'Chaves de notificação inválidas.')
    try:
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), p256dh)
    except ValueError:
        raise HTTPException(400, 'Chaves de notificação inválidas.') from None


def create_router(db_session, current_user, throttle):
    router = APIRouter(prefix='/push')

    @router.get('/config')
    def config(user=Depends(current_user)):
        return {'enabled': enabled(), 'public_key': public_key() if enabled() else None}

    @router.post('/subscriptions')
    def subscribe(body: SubscriptionIn, db=Depends(db_session), user=Depends(current_user)):
        if not enabled():
            raise HTTPException(409, 'Avisos com o app fechado ainda não foram ativados neste servidor.')
        _validate(body)
        existing = db.exec(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint)).first()
        if existing:
            # The device now belongs to this account; the previous account stops receiving there.
            existing.user_id, existing.p256dh, existing.auth, existing.failures = user.id, body.keys.p256dh, body.keys.auth, 0
            db.add(existing)
        else:
            count = len(db.exec(select(PushSubscription.id).where(PushSubscription.user_id == user.id)).all())
            if count >= MAX_SUBSCRIPTIONS_PER_USER:
                raise HTTPException(409, 'Limite de aparelhos com avisos atingido. Desative em outro aparelho.')
            db.add(PushSubscription(user_id=user.id, endpoint=body.endpoint, p256dh=body.keys.p256dh, auth=body.keys.auth))
        db.commit()
        return {'ok': True}

    @router.delete('/subscriptions')
    def unsubscribe(body: SubscriptionRemove, db=Depends(db_session), user=Depends(current_user)):
        row = db.exec(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint,
                                                     PushSubscription.user_id == user.id)).first()
        if row:
            db.delete(row)
            db.commit()
        return {'ok': True}

    @router.post('/test')
    def test(db=Depends(db_session), user=Depends(current_user)):
        if not enabled():
            raise HTTPException(409, 'Avisos com o app fechado ainda não foram ativados neste servidor.')
        throttle(('push-test', user.id), 5)
        sent = _send_to_user(db, user.id, {**dict(zip(('title', 'body', 'tag'), MESSAGES['test'])), 'url': '/'})
        db.commit()
        if not sent:
            raise HTTPException(409, 'Nenhum aparelho recebeu o aviso. Ative os lembretes de novo neste aparelho.')
        return {'sent': sent}

    return router
