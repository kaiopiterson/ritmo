import base64
import json
import os
import time

import http_ece
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine, select

os.environ['DATABASE_URL'] = 'sqlite://'
os.environ['AI_PROVIDER'] = 'local'
from app import main, push  # noqa: E402
from app.models import FocusLog, FocusRecovery, PushEvent, PushSubscription, Task, Timer, User  # noqa: E402

HEADERS = {'X-Ritmo-Client': 'web', 'Origin': 'http://localhost:3210'}
FCM = 'https://fcm.googleapis.com/fcm/send/'


def b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode()


def vapid_secret() -> str:
    key = ec.generate_private_key(ec.SECP256R1())
    return b64(key.private_numbers().private_value.to_bytes(32, 'big'))


def device():
    key = ec.generate_private_key(ec.SECP256R1())
    public = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return key, {'p256dh': b64(public), 'auth': b64(os.urandom(16))}


@pytest.fixture
def client(monkeypatch):
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    monkeypatch.setattr(main, 'engine', engine)
    monkeypatch.setenv('APP_ORIGIN', 'http://localhost:3210')
    monkeypatch.setenv('ALLOW_REGISTRATION', 'true')
    monkeypatch.setenv('VAPID_PRIVATE_KEY', vapid_secret())
    monkeypatch.setenv('VAPID_SUBJECT', 'mailto:qa@example.com')
    main.attempts.clear()
    with TestClient(main.app, headers=HEADERS) as c:
        yield c
    engine.dispose()


@pytest.fixture
def sent(monkeypatch):
    calls = []
    monkeypatch.setattr(push, 'deliver', lambda subscription, payload, ttl=300: calls.append((subscription.endpoint, payload)))
    return calls


def signup(c, email='ana@example.com'):
    response = c.post('/auth/register', json={'accept_terms_version': 1, 'email': email, 'password': 'uma-senha-forte-123', 'name': 'Ana'})
    assert response.status_code == 200, response.text


def subscribe(c, endpoint=FCM + 'abc'):
    _, keys = device()
    return c.post('/push/subscriptions', json={'endpoint': endpoint, 'keys': keys})


def user_id(email='ana@example.com'):
    with Session(main.engine) as db:
        return db.exec(select(User).where(User.email == email)).one().id


def due_focus(uid, ended_at):
    with Session(main.engine) as db:
        item = Task(user_id=uid, title='Escrever relatório')
        db.add(item)
        db.flush()
        timer = db.get(Timer, uid)
        timer.task_id, timer.phase, timer.running = item.id, 'focus', True
        timer.started_at, timer.ends_at = ended_at - 1800, ended_at
        db.add(timer)
        db.commit()


def test_disabled_without_vapid_keys(client, monkeypatch):
    signup(client)
    monkeypatch.delenv('VAPID_PRIVATE_KEY')
    assert client.get('/push/config').json() == {'enabled': False, 'public_key': None}
    assert subscribe(client).status_code == 409


def test_config_exposes_only_public_key(client):
    signup(client)
    config = client.get('/push/config').json()
    assert config['enabled'] is True
    assert len(base64.urlsafe_b64decode(config['public_key'] + '==')) == 65
    assert os.environ['VAPID_PRIVATE_KEY'] not in json.dumps(config)


@pytest.mark.parametrize('endpoint', [
    'http://fcm.googleapis.com/fcm/send/abc',             # not https
    'https://evil.example.com/fcm/send/abc',               # not a push service
    'https://fcm.googleapis.com.evil.example/x/abcdefgh',  # suffix trick
    'https://user:pw@fcm.googleapis.com/fcm/send/abc',     # credentials
    'https://fcm.googleapis.com:8443/fcm/send/abc',        # unusual port
    'https://169.254.169.254/latest/meta-data/xx',         # internal address
])
def test_rejects_endpoints_outside_push_services(client, endpoint):
    signup(client)
    assert subscribe(client, endpoint).status_code == 400
    with Session(main.engine) as db:
        assert db.exec(select(PushSubscription)).all() == []


def test_rejects_malformed_keys(client):
    signup(client)
    _, keys = device()
    bad = client.post('/push/subscriptions', json={'endpoint': FCM + 'x', 'keys': {**keys, 'auth': b64(os.urandom(15)).ljust(16, 'A')}})
    assert bad.status_code == 400


def test_accepts_known_services_and_reassigns_device(client):
    signup(client)
    for endpoint in (FCM + 'a', 'https://updates.push.services.mozilla.com/wpush/v2/b', 'https://web.push.apple.com/c-device',
                     'https://wns2-par02p.notify.windows.com/w/?token=d'):
        assert subscribe(client, endpoint).status_code == 200
    client.post('/auth/logout', json={})
    signup(client, 'bia@example.com')
    assert subscribe(client, FCM + 'a').status_code == 200
    with Session(main.engine) as db:
        row = db.exec(select(PushSubscription).where(PushSubscription.endpoint == FCM + 'a')).one()
        assert row.user_id == user_id('bia@example.com')
        assert len(db.exec(select(PushSubscription)).all()) == 4


def test_subscription_limit_per_account(client):
    signup(client)
    for index in range(push.MAX_SUBSCRIPTIONS_PER_USER):
        assert subscribe(client, FCM + f'device-{index}').status_code == 200
    assert subscribe(client, FCM + 'one-more').status_code == 409


def test_unsubscribe_only_affects_own_device(client):
    signup(client)
    subscribe(client, FCM + 'ana-phone')
    client.post('/auth/logout', json={})
    signup(client, 'bia@example.com')
    assert client.request('DELETE', '/push/subscriptions', json={'endpoint': FCM + 'ana-phone'}).status_code == 200
    with Session(main.engine) as db:
        assert db.exec(select(PushSubscription)).one().endpoint == FCM + 'ana-phone'


def test_payload_is_end_to_end_encrypted_for_the_device():
    key, keys = device()
    body = push.encrypt(b'{"title":"x"}', keys['p256dh'], keys['auth'])
    assert b'title' not in body
    plain = http_ece.decrypt(body, private_key=key, auth_secret=base64.urlsafe_b64decode(keys['auth'] + '=='), version='aes128gcm')
    assert plain == b'{"title":"x"}'


def test_vapid_header_is_signed_for_the_push_service_origin(client):
    header = push.vapid_header(FCM + 'abc', now=1000)
    token = header.split('t=')[1].split(',')[0]
    head, body, signature = token.split('.')
    claims = json.loads(base64.urlsafe_b64decode(body + '=='))
    assert claims == {'aud': 'https://fcm.googleapis.com', 'exp': 1000 + 12 * 3600, 'sub': 'mailto:qa@example.com'}
    raw = base64.urlsafe_b64decode(signature + '==')
    public = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), base64.urlsafe_b64decode(push.public_key() + '=='))
    public.verify(encode_dss_signature(int.from_bytes(raw[:32], 'big'), int.from_bytes(raw[32:], 'big')),
                  f'{head}.{body}'.encode(), ec.ECDSA(hashes.SHA256()))


def test_focus_end_reaches_closed_app_once(client, sent):
    signup(client)
    subscribe(client)
    uid = user_id()
    now = time.time()
    due_focus(uid, now - 10)
    push.run_cycle(main.engine, now)
    push.run_cycle(main.engine, now + 1)
    assert len(sent) == 1
    payload = sent[0][1]
    assert payload['tag'] == 'ritmo-timer' and 'Escrever' not in json.dumps(payload)
    with Session(main.engine) as db:
        assert db.get(Timer, uid).phase == 'break'
        assert db.exec(select(FocusLog)).one().seconds == 1800


def test_break_end_is_sent_after_focus_end(client, sent):
    signup(client)
    subscribe(client)
    uid = user_id()
    now = time.time()
    due_focus(uid, now - 10)
    push.run_cycle(main.engine, now)
    with Session(main.engine) as db:  # reconcile reads the real clock: end the break in the past
        timer = db.get(Timer, uid)
        timer.ends_at = time.time() - 1
        db.add(timer)
        db.commit()
    push.run_cycle(main.engine, time.time())
    assert [p['title'] for _, p in sent] == ['Uma pausa para recarregar', 'Pausa concluída']


def test_stale_reminders_are_not_delivered(client, sent):
    signup(client)
    subscribe(client)
    uid = user_id()
    now = time.time()
    due_focus(uid, now - 3600)
    push.run_cycle(main.engine, now)
    assert sent == []
    with Session(main.engine) as db:
        assert all(event.sent_at for event in db.exec(select(PushEvent)).all())


def test_no_events_without_a_subscribed_device(client, sent):
    signup(client)
    uid = user_id()
    now = time.time()
    due_focus(uid, now - 10)
    push.run_cycle(main.engine, now)
    with Session(main.engine) as db:
        assert db.exec(select(PushEvent)).all() == []


def test_gone_subscription_is_removed(client, monkeypatch):
    signup(client)
    subscribe(client)
    def gone(subscription, payload, ttl=300):
        raise push.PushError(410)
    monkeypatch.setattr(push, 'deliver', gone)
    now = time.time()
    due_focus(user_id(), now - 10)
    push.run_cycle(main.engine, now)
    with Session(main.engine) as db:
        assert db.exec(select(PushSubscription)).all() == []


def test_transient_failures_are_counted_then_dropped(client, monkeypatch):
    signup(client)
    subscribe(client)
    def busy(subscription, payload, ttl=300):
        raise push.PushError(503)
    monkeypatch.setattr(push, 'deliver', busy)
    assert client.post('/push/test').status_code == 409
    with Session(main.engine) as db:
        assert db.exec(select(PushSubscription)).one().failures == 1


def test_scheduled_activity_reminder_without_title(client, sent):
    signup(client)
    subscribe(client)
    uid = user_id()
    now = time.time()
    with Session(main.engine) as db:
        db.add(Task(user_id=uid, title='Consulta particular', scheduled_at=now - 30))
        db.add(Task(user_id=uid, title='Muito antiga', scheduled_at=now - 3600))
        db.add(Task(user_id=uid, title='Futura', scheduled_at=now + 600))
        db.commit()
    push.run_cycle(main.engine, now)
    push.run_cycle(main.engine, now + 15)
    assert len(sent) == 1
    assert sent[0][1]['title'] == 'Hora de uma atividade'
    assert 'Consulta' not in json.dumps(sent[0][1])


def test_test_message_only_reaches_own_devices(client, sent):
    signup(client)
    subscribe(client, FCM + 'ana')
    client.post('/auth/logout', json={})
    signup(client, 'bia@example.com')
    subscribe(client, FCM + 'bia')
    assert client.post('/push/test').json() == {'sent': 1}
    assert [endpoint for endpoint, _ in sent] == [FCM + 'bia']


def test_rejects_public_key_outside_curve_before_storing_subscription(client):
    signup(client)
    _, keys = device()
    # Correct length and uncompressed prefix, but not a valid P-256 point.
    invalid = {**keys, 'p256dh': b64(b'\x04' + b'\x00' * 64)}
    response = client.post('/push/subscriptions', json={'endpoint': FCM + 'invalid', 'keys': invalid})
    assert response.status_code == 400
    with Session(main.engine) as db:
        assert db.exec(select(PushSubscription)).all() == []
    assert subscribe(client, FCM + 'valid').status_code == 200


def test_short_stop_logs_time_without_imposing_recovery(client):
    signup(client)
    uid = user_id()
    now = time.time()
    due_focus(uid, now + 1700)
    with Session(main.engine) as db:
        timer = db.get(Timer, uid)
        timer.started_at = now - 30
        db.add(timer)
        db.commit()
        version = timer.version
    assert client.post('/timer', json={'action': 'stop', 'version': version}).status_code == 200
    with Session(main.engine) as db:
        assert db.get(FocusRecovery, uid) is None
        assert 25 <= db.exec(select(FocusLog)).one().seconds <= 40
    assert client.get('/state').json()['focus_recovery_until'] == 0


def test_longer_stop_still_requires_recovery(client):
    signup(client)
    uid = user_id()
    now = time.time()
    due_focus(uid, now + 1200)
    with Session(main.engine) as db:
        timer = db.get(Timer, uid)
        timer.started_at = now - 600
        db.add(timer)
        db.commit()
        version = timer.version
    assert client.post('/timer', json={'action': 'stop', 'version': version}).status_code == 200
    assert client.get('/state').json()['focus_recovery_until'] > now + 4 * 60
