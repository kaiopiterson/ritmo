import hashlib
import logging
import json
import os
import secrets
import threading
import time
import asyncio
import re
from contextlib import suppress
from datetime import date
from uuid import UUID
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field as PField, SecretStr, field_validator
from pwdlib import PasswordHash
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, create_engine, select
from .models import Category, FocusLog, LoginSession, Proposal, Routine, Task, Timer, User, uid, AssistantMessage, OpenAIConnection
from .models import Project, TaskProject, FocusProject, Idea, Milestone, ProjectEntry, ProjectTaskCreation
from .models import Conversation, ConversationTurn
from .models import ConversationAccess, ConversationAccessEvent
from .conversation_access import accessible_query, lock_conversation, lock_people, owner_only, participant_ids, find_invitation, token_hash, audit_access, account_label
from .conversation_audio import save_consent, withdraw_consent, invalidate_consents, delete_audio_metadata
from .conversations import ACTIVE as CONVERSATION_ACTIVE, conversation_state, reconcile_conversation, control_conversation
from .migrations import migrate
from .projects import project_state, delivery_progress
from .ai import provider, LocalProvider, OpenAIProvider, GROQ_MODEL, LITE_MODEL
from .assistant_budget import reserve
from .assistant_context import get_profile, build_context, DEFAULT_GOAL, DEFAULT_PREFERENCES, DEFAULT_STARTER
from .assistant_errors import explain, ConnectionNotConfigured, CredentialUnavailable
from .credential_vault import encrypt_key, decrypt_key
from . import account_terms
from . import push
from . import release
from . import google_auth
from . import assistant_registration
from . import focus_policy
from . import assistant_surfaces
from . import organizer, planning

DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///./rotinas.db')
engine = create_engine(DATABASE_URL, connect_args={'check_same_thread': False} if DATABASE_URL.startswith('sqlite') else {}, pool_pre_ping=True)
if DATABASE_URL.startswith('sqlite'):
    @event.listens_for(engine, 'connect')
    def sqlite_foreign_keys(connection, _):
        connection.execute('PRAGMA foreign_keys=ON')
passwords = PasswordHash.recommended()
DUMMY_HASH = passwords.hash('constant-time-dummy-password')


@asynccontextmanager
async def lifespan(app):
    migrate(engine)
    from .audio_maintenance import maintain
    task = asyncio.create_task(maintain(engine)) if (os.getenv('AUDIO_CAPTURE_ENABLED', '').lower() == 'true'
        or os.getenv('AUDIO_MAINTENANCE_ENABLED', '').lower() == 'true') else None
    reminders = asyncio.create_task(push.maintain(lambda: engine)) if push.enabled() else None
    try:
        yield
    finally:
        for running in (task, reminders):
            if running:
                running.cancel()
                with suppress(asyncio.CancelledError):
                    await running


app = FastAPI(title='Ritmo · API de rotinas', lifespan=lifespan, docs_url=None, redoc_url=None)


@app.middleware('http')
async def security(request: Request, call_next):
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        origin = request.headers.get('origin')
        client = request.headers.get('x-ritmo-client')
        browser_request = client == 'web' and (not origin or origin == os.getenv('APP_ORIGIN', 'http://localhost:3210'))
        native_request = client == 'android' and not origin
        mcp_request = (client == 'mcp' and not origin and request.url.path in
                       ('/mcp/oauth/register', '/mcp/oauth/token', '/mcp/oauth/invoke', '/mcp/oauth/validate'))
        mcp_approval = request.url.path == '/mcp/oauth/approve' and origin == os.getenv('APP_ORIGIN')
        if not (browser_request or native_request or mcp_request or mcp_approval):
            return JSONResponse({'detail': 'Origem inválida. Atualize APP_ORIGIN se mudou o endereço.'}, status_code=403)
        raw_audio = request.method == 'PUT' and re.fullmatch(r'/conversations/[^/]+/recordings/[^/]+/blocks/[0-9]+', request.url.path)
        limit = 256*1024 if raw_audio else 32768
        try:
            length = int(request.headers.get('content-length', '0'))
        except ValueError:
            return JSONResponse({'detail': 'Tamanho inválido'}, status_code=400)
        if length < 0 or length > limit:
            return JSONResponse({'detail': 'Requisição muito grande'}, status_code=413)
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


def db_session():
    with Session(engine) as db:
        yield db


DB = Annotated[Session, Depends(db_session)]


def current_user(request: Request, db: DB):
    authorization = request.headers.get('authorization', '')
    token = request.cookies.get('ritmo_session', '')
    if request.headers.get('x-ritmo-client') == 'android' and authorization.startswith('Bearer '):
        token = authorization[7:]
    login = db.get(LoginSession, hashlib.sha256(token.encode()).hexdigest())
    if not login or login.expires < time.time():
        raise HTTPException(401, 'Entre na sua conta')
    # Serialize all writes and timer reconciliation per account, including across devices.
    query = select(User).where(User.id == login.user_id)
    # Shared conversation writes acquire both participant locks in a fixed order.
    # Authentication here must not acquire the actor lock out of that order.
    if not request.url.path.startswith('/conversations'):
        query = query.with_for_update()
    user = db.exec(query).first()
    if not user:
        raise HTTPException(401, 'Conta indisponível')
    return user


Account = Annotated[User, Depends(current_user)]

from .recording_routes import create_router
app.include_router(create_router(db_session, current_user))


def owned(db, model, item_id, user):
    item = db.get(model, item_id)
    if not item or item.user_id != user.id:
        raise HTTPException(404, 'Registro não encontrado')
    return item


def rows(db, model, user):
    return list(db.exec(select(model).where(model.user_id == user.id)).all())


def touch(db, user):
    user.revision += 1
    db.add(user)


attempts = defaultdict(deque)
attempts_lock = threading.Lock()


def throttle(key, limit):
    """Sliding 10-minute window per explicit key (e.g. normalized e-mail or user id).

    The API runs behind the web proxy, so the client IP is the proxy's address for every
    user; IP-based keys would share one bucket across the whole instance.
    """
    now = time.time()
    with attempts_lock:
        # Bounded retention; keys are server-derived, never raw forwarded headers.
        for old in list(attempts):
            if not attempts[old] or attempts[old][-1] < now - 600:
                del attempts[old]
        q = attempts[key]
        while q and q[0] < now - 600:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(429, 'Muitas tentativas. Aguarde 10 minutos.')
        q.append(now)


app.include_router(push.create_router(db_session, current_user, throttle))
app.include_router(release.router)
from . import mcp_routes
app.include_router(mcp_routes.create_router(db_session, current_user, throttle, lambda db, user, changes: check_schedule(db, user, changes)))


class Credentials(BaseModel):
    accept_terms_version: int | None = None
    email: str = PField(min_length=3, max_length=254)
    password: str = PField(min_length=10, max_length=128)
    name: str = PField(default='Você', min_length=1, max_length=80)

    @field_validator('email')
    @classmethod
    def email_valid(cls, value):
        value = value.strip().lower()
        if '@' not in value or '.' not in value.split('@')[-1] or ' ' in value:
            raise ValueError('E-mail inválido')
        return value


def login_cookie(db, user, response, auth_provider='password'):
    token = secrets.token_urlsafe(48)
    now = time.time()
    for expired in db.exec(select(LoginSession).where(LoginSession.expires < now)).all():
        db.delete(expired)
    db.add(LoginSession(id=hashlib.sha256(token.encode()).hexdigest(), user_id=user.id, expires=now + 7 * 86400, auth_provider=auth_provider))
    response.set_cookie('ritmo_session', token, httponly=True, secure=os.getenv('COOKIE_SECURE', 'false').lower() == 'true', samesite='strict', max_age=7 * 86400, path='/')


def login_token(db, user, auth_provider='password'):
    token = secrets.token_urlsafe(48)
    now = time.time()
    for expired in db.exec(select(LoginSession).where(LoginSession.expires < now)).all():
        db.delete(expired)
    db.add(LoginSession(id=hashlib.sha256(token.encode()).hexdigest(), user_id=user.id, expires=now + 7 * 86400, auth_provider=auth_provider))
    return token


@app.post('/auth/register')
def register(body: Credentials, request: Request, response: Response, db: DB):
    throttle(('register-global',), 60)
    if os.getenv('ALLOW_REGISTRATION', 'true').lower() != 'true':
        raise HTTPException(403, 'Novos cadastros desativados pelo administrador')
    if body.accept_terms_version != account_terms.VERSION:
        raise HTTPException(400, 'Leia e aceite os termos de uso ao criar sua conta.')
    user = User(email=body.email, name=body.name.strip() or 'Você', password=passwords.hash(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Não foi possível cadastrar este e-mail')
    db.add(Timer(user_id=user.id))
    account_terms.accept(db, user, body.accept_terms_version)
    login_cookie(db, user, response)
    google_auth.clear_cookie(response)
    db.commit()
    return {'name': user.name}


class TermsInput(BaseModel):
    version: int


@app.get('/terms')
def public_terms():
    return {'version': account_terms.VERSION, 'terms': account_terms.TERMS}


@app.post('/account/terms')
def accept_account_terms(body: TermsInput, db: DB, user: Account):
    account_terms.accept(db, user, body.version)
    db.commit()
    return {'ok': True}


@app.post('/auth/login')
def login(body: Credentials, request: Request, response: Response, db: DB):
    throttle(('login-global',), 300)
    throttle(('login-email', hashlib.sha256(body.email.encode()).hexdigest()), 10)
    user = db.exec(select(User).where(User.email == body.email)).first()
    valid = passwords.verify(body.password, user.password if user and user.password_login_enabled else DUMMY_HASH)
    if not user or not user.password_login_enabled or not valid:
        raise HTTPException(401, 'E-mail ou senha incorretos')
    login_cookie(db, user, response)
    google_auth.clear_cookie(response)
    db.commit()
    return {'name': user.name}


@app.post('/auth/android/login')
def android_login(body: Credentials, db: DB):
    throttle(('android-login-global',), 300)
    throttle(('android-login-email', hashlib.sha256(body.email.encode()).hexdigest()), 10)
    user = db.exec(select(User).where(User.email == body.email)).first()
    valid = passwords.verify(body.password, user.password if user and user.password_login_enabled else DUMMY_HASH)
    if not user or not user.password_login_enabled or not valid:
        raise HTTPException(401, 'E-mail ou senha incorretos. Contas com acesso exclusivo do Google podem entrar pelo site do Ritmo.')
    token = login_token(db, user)
    db.commit()
    return {'name': user.name, 'access_token': token, 'token_type': 'Bearer', 'expires_in': 7 * 86400}


@app.post('/auth/android/logout')
def android_logout(request: Request, db: DB, user: Account):
    token = request.headers.get('authorization', '')[7:]
    record = db.get(LoginSession, hashlib.sha256(token.encode()).hexdigest())
    if record and record.user_id == user.id:
        db.delete(record)
        db.commit()
    return {'ok': True}


@app.post('/auth/logout')
def logout(request: Request, response: Response, db: DB, user: Account):
    record = db.get(LoginSession, hashlib.sha256(request.cookies.get('ritmo_session', '').encode()).hexdigest())
    if record:
        db.delete(record)
    response.delete_cookie('ritmo_session', path='/')
    google_auth.clear_cookie(response)
    db.commit()
    return {'ok': True}


app.include_router(google_auth.create_router(db_session, current_user, login_cookie, passwords, DUMMY_HASH, throttle))
app.include_router(google_auth.create_android_router(db_session, login_token, throttle))


class CategoryIn(BaseModel):
    name: str = PField(min_length=1, max_length=80)
    color: str = PField(default='#658a76', pattern=r'^#[0-9a-fA-F]{6}$')


class RoutineIn(BaseModel):
    name: str = PField(min_length=1, max_length=80)
    description: str = PField(default='', max_length=1000)
    # Optional: older clients omit it, and an edit without it keeps the saved choice.
    track_duration: bool | None = None


def routine_values(body):
    values = body.model_dump()
    if values['track_duration'] is None:
        values.pop('track_duration')
    return values


@app.post('/categories')
def add_category(body: CategoryIn, db: DB, user: Account):
    item = Category(user_id=user.id, **body.model_dump())
    db.add(item)
    touch(db, user)
    db.commit()
    db.refresh(item)
    return item


@app.post('/routines')
def add_routine(body: RoutineIn, db: DB, user: Account):
    item = Routine(user_id=user.id, **routine_values(body))
    db.add(item)
    touch(db, user)
    db.commit()
    db.refresh(item)
    return item


@app.put('/categories/{item_id}')
def edit_category(item_id: str, body: CategoryIn, db: DB, user: Account):
    item = owned(db, Category, item_id, user)
    item.sqlmodel_update(body.model_dump())
    db.add(item)
    touch(db, user)
    db.commit()
    return {'ok': True}


@app.put('/routines/{item_id}')
def edit_routine(item_id: str, body: RoutineIn, db: DB, user: Account):
    item = owned(db, Routine, item_id, user)
    item.sqlmodel_update(routine_values(body))
    db.add(item)
    touch(db, user)
    db.commit()
    return {'ok': True}


class TaskIn(BaseModel):
    title: str = PField(min_length=1, max_length=160)
    notes: str = PField(default='', max_length=2000)
    category_id: str | None = None
    routine_id: str | None = None
    minutes: int = PField(default=30, ge=1, le=240)
    break_minutes: int = PField(default=5, ge=5, le=60)
    priority: int = PField(default=2, ge=1, le=3)
    scheduled_at: float | None = PField(default=None, ge=0, le=4102444800)
    # Migration 15. Older clients omit these fields; an edit then keeps what is saved.
    prep_minutes: int | None = PField(default=None, ge=0, le=720)
    prep_reminder: bool = False
    fixed_time: bool = False
    duration_unknown: bool = False

    @field_validator('title')
    @classmethod
    def title_valid(cls, value):
        if not value.strip():
            raise ValueError('Informe um título')
        return value.strip()


OPTIONAL_TASK_FIELDS = ('prep_minutes', 'prep_reminder', 'fixed_time', 'duration_unknown')


def task_fields(body):
    values = body.model_dump()
    for key in OPTIONAL_TASK_FIELDS:
        if key not in body.model_fields_set:
            values.pop(key)
    if values.get('prep_minutes') == 0:
        values['prep_minutes'] = None
    return values


def check_refs(db, body, user):
    if body.category_id:
        owned(db, Category, body.category_id, user)
    if body.routine_id:
        owned(db, Routine, body.routine_id, user)


def check_schedule(db, user, changes):
    tasks = {t.id: t.model_dump() for t in rows(db, Task, user)}
    for c in changes:
        if c['action'] == 'edit':
            tasks[c['task_id']].update(c['values'])
        elif c['action'] == 'complete':
            tasks[c['task_id']]['status'] = 'done'
        elif c['action'] == 'delete':
            tasks.pop(c['task_id'], None)
    slots = sorted([t for t in tasks.values() if t['scheduled_at'] is not None and t['status'] == 'pending'], key=lambda t: t['scheduled_at'])
    for a, b in zip(slots, slots[1:]):
        if a['scheduled_at'] + focus_policy.plan(a['minutes'],a['break_minutes'])['reserved_minutes'] * 60 > b['scheduled_at']:
            raise HTTPException(409, f'Conflito de horário entre “{a["title"]}” e “{b["title"]}”. Ajuste os horários ou use Organizar dia.')


@app.post('/tasks')
def add_task(body: TaskIn, db: DB, user: Account):
    check_refs(db, body, user)
    item = Task(user_id=user.id, **task_fields(body))
    db.add(item)
    db.flush()
    check_schedule(db, user, [])
    touch(db, user)
    db.commit()
    db.refresh(item)
    return item


def save_proposal(db, user, changes, summary):
    if not changes:
        raise HTTPException(400, 'Nenhuma tarefa pendente para organizar')
    check_schedule(db, user, changes)
    # Expired proposals are safe to delete; their confirmation window is gone.
    for old in db.exec(select(Proposal).where(Proposal.user_id == user.id, Proposal.expires < time.time())).all():
        db.delete(old)
    proposal = Proposal(user_id=user.id, revision=user.revision, changes=json.dumps(changes), summary=summary, expires=time.time() + 600)
    db.add(proposal)
    db.commit()
    db.refresh(proposal)
    return {'id': proposal.id, 'summary': summary, 'changes': changes, 'expires': proposal.expires}


@app.post('/tasks/{task_id}/edit-proposal')
def edit_task(task_id: str, body: TaskIn, db: DB, user: Account):
    task = owned(db, Task, task_id, user)
    check_refs(db, body, user)
    timer = get_timer(db, user)
    if timer.task_id == task.id and timer.phase != 'idle':
        raise HTTPException(409, 'Encerre o timer antes de editar esta atividade')
    return save_proposal(db, user, [{'action': 'edit', 'task_id': task_id, 'title': task.title, 'values': task_fields(body)}], 'Atualizar atividade: ' + task.title)


class ActionIn(BaseModel):
    action: Literal['start', 'complete', 'postpone', 'delete']
    delay_minutes: int = PField(default=30, ge=5, le=10080)


def action_changes(db, user, task, action, delay):
    if task.status == 'done' and action != 'delete':
        raise HTTPException(409, 'Atividade já concluída')
    if action == 'postpone':
        return [{'action': 'edit', 'task_id': task.id, 'title': task.title, 'values': {'scheduled_at': max(task.scheduled_at or 0, time.time()) + delay * 60}}]
    return [{'action': action, 'task_id': task.id, 'title': task.title}]


@app.post('/tasks/{task_id}/proposal')
def task_action(task_id: str, body: ActionIn, db: DB, user: Account):
    task = owned(db, Task, task_id, user)
    verbs = {'start': 'Iniciar foco', 'complete': 'Concluir', 'postpone': f'Adiar {body.delay_minutes} minutos', 'delete': 'Excluir atividade (histórico preservado)'}
    return save_proposal(db, user, action_changes(db, user, task, body.action, body.delay_minutes), verbs[body.action] + ': ' + task.title)


def plan_changes(db, user, start, end=None, exclude=(), today_minutes=None):
    timer = get_timer(db, user)
    return planning.plan_day(db, user, timer, time.time(), start, end, exclude, today_minutes)


class PlanIn(BaseModel):
    start_at: float | None = PField(default=None, ge=0, le=4102444800)
    # Optional (feature 8). Absent values keep the previous behavior: the rest of today, every pending activity.
    end_at: float | None = PField(default=None, ge=0, le=4102444800)
    exclude_task_ids: list[str] = PField(default_factory=list, max_length=500)
    today_minutes: dict[str, int] = PField(default_factory=dict, max_length=500)


@app.post('/plan')
def plan(body: PlanIn, db: DB, user: Account):
    if any(m < 1 or m > 240 for m in body.today_minutes.values()):
        raise HTTPException(422, 'Informe a parte de hoje entre 1 e 240 minutos')
    changes, capacity = plan_changes(db, user, max(body.start_at or time.time(), time.time()), body.end_at,
        set(body.exclude_task_ids), body.today_minutes)
    # Discarding the preview changes nothing: the calendar only moves after confirmation.
    return {**save_proposal(db, user, changes, 'Organizar pendentes por prioridade, incluindo pausas'), 'capacity': capacity}


def get_timer(db, user):
    timer = db.get(Timer, user.id)
    if not timer:
        timer = Timer(user_id=user.id)
        db.add(timer)
        db.flush()
    reconcile(db, timer)
    return timer


def log_focus(db, timer, seconds, end):
    if seconds > 0 and timer.task_id and not db.exec(select(FocusLog).where(FocusLog.cycle_id == timer.cycle_id)).first():
        db.add(FocusLog(user_id=timer.user_id, task_id=timer.task_id, seconds=int(seconds), ended_at=end, cycle_id=timer.cycle_id))


def reconcile(db, timer):
    now = time.time()
    if not timer.running or timer.ends_at is None or now < timer.ends_at:
        return
    end = timer.ends_at
    if timer.phase == 'focus':
        log_focus(db, timer, timer.elapsed + max(0, end - timer.started_at), end)
        task = db.get(Task, timer.task_id)
        focus_policy.recover(db,timer.user_id,end,task.break_minutes if task else 5)
        push.enqueue(db, timer.user_id, f'focus_end:{timer.cycle_id}', 'focus_end', end)
        timer.phase = 'break'
        timer.elapsed = 0
        timer.started_at = end
        timer.ends_at = end + max(5,task.break_minutes if task else 5) * 60
        timer.remaining = max(5,task.break_minutes if task else 5) * 60
    if timer.phase == 'break' and now >= timer.ends_at:
        push.enqueue(db, timer.user_id, f'break_end:{timer.cycle_id}', 'break_end', timer.ends_at)
        timer.phase = 'ready'
        timer.running = False
        timer.started_at = None
        timer.ends_at = None
        timer.remaining = 0
    timer.version += 1
    db.add(timer)


def stop_timer(db, timer):
    now = time.time()
    if timer.phase == 'focus':
        seconds = timer.elapsed + (max(0, now - timer.started_at) if timer.running else 0)
        log_focus(db, timer, seconds, now)
        # A start abandoned within the grace period (often a mis-tap) does not impose recovery.
        if seconds>=focus_policy.SHORT_FOCUS_GRACE_SECONDS:
            task=db.get(Task,timer.task_id)
            focus_policy.recover(db,timer.user_id,now,task.break_minutes if task else 5)
    timer.phase = 'idle'
    timer.running = False
    timer.started_at = timer.ends_at = None
    timer.remaining = timer.elapsed = 0
    timer.task_id = None
    timer.version += 1
    db.add(timer)


def start_timer(db, timer, task):
    if db.exec(accessible_query(task.user_id).where(Conversation.status.in_(CONVERSATION_ACTIVE))).first():
        raise HTTPException(409, 'Encerre a conversa a dois antes de iniciar um bloco de foco. Nenhuma sessão foi interrompida.')
    if timer.phase not in ('idle', 'ready'):
        raise HTTPException(409, 'Encerre o timer atual antes de iniciar outro')
    now = time.time()
    focus_policy.require_recovered(db,db.get(User,task.user_id),now)
    block_seconds=focus_policy.task_plan(db,db.get(User,task.user_id),task)['next_block_seconds']
    planning.clear_choice_for(db, task.user_id, task.id)
    timer.task_id = task.id
    timer.phase = 'focus'
    timer.running = True
    timer.started_at = now
    timer.ends_at = now + block_seconds
    timer.remaining = block_seconds
    timer.elapsed = 0
    timer.cycle_id = uid()
    link = db.get(TaskProject, task.id)
    db.add(FocusProject(cycle_id=timer.cycle_id, user_id=task.user_id, project_id=link.project_id if link and link.user_id == task.user_id else None))
    timer.version += 1
    db.add(timer)


def pause_timer(timer, now):
    timer.remaining = max(0, timer.ends_at - now)
    timer.elapsed += max(0, now - timer.started_at)
    timer.started_at = timer.ends_at = None
    timer.running = False
    timer.version += 1


app.include_router(organizer.create_router(db_session, current_user, get_timer, pause_timer, touch))
app.include_router(planning.create_router(db_session, current_user, touch))


@app.post('/proposals/{proposal_id}/confirm')
def confirm(proposal_id: str, db: DB, user: Account):
    proposal = owned(db, Proposal, proposal_id, user)
    if proposal.applied or proposal.expires < time.time():
        raise HTTPException(409, 'Proposta usada ou expirada. Gere uma nova.')
    if proposal.revision != user.revision:
        raise HTTPException(409, 'Sua agenda mudou em outro dispositivo. Revise uma nova proposta.')
    changes = json.loads(proposal.changes)
    if not isinstance(changes,list):
        raise HTTPException(409,'Use a confirmação própria do registro sugerido pela IA.')
    check_schedule(db, user, changes)
    timer = get_timer(db, user)
    for change in changes:
        task = owned(db, Task, change['task_id'], user)
        action = change['action']
        if action == 'start':
            start_timer(db, timer, task)
        elif action == 'complete':
            if timer.task_id == task.id:
                stop_timer(db, timer)
            task.status = 'done'
            task.completed_at = time.time()
            planning.clear_choice_for(db, user.id, task.id)
            db.flush()
            planning.record_completion(db, user, task, task.completed_at)
        elif action == 'delete':
            if timer.task_id == task.id:
                stop_timer(db, timer)
            # Soft deletion retains foreign keys and productivity history.
            task.status = 'deleted'
            task.scheduled_at = None
        else:
            if timer.task_id == task.id and timer.phase != 'idle':
                raise HTTPException(409, 'Encerre o timer antes de reorganizar esta atividade')
            task.sqlmodel_update(change['values'])
        db.add(task)
    proposal.applied = True
    db.add(proposal)
    touch(db, user)
    db.commit()
    return {'ok': True}


class TimerIn(BaseModel):
    action: Literal['pause', 'resume', 'stop', 'next']
    version: int


@app.post('/timer')
def timer_control(body: TimerIn, db: DB, user: Account):
    timer = get_timer(db, user)
    if body.version != timer.version:
        raise HTTPException(409, 'Timer atualizado em outro dispositivo. Atualize e tente novamente.')
    now = time.time()
    if body.action == 'stop':
        stop_timer(db, timer)
    elif body.action == 'next' and timer.phase == 'ready' and timer.task_id:
        start_timer(db, timer, owned(db, Task, timer.task_id, user))
    elif body.action == 'pause' and timer.running:
        pause_timer(timer, now)
    elif body.action == 'resume' and not timer.running and timer.phase in ('focus', 'break'):
        timer.started_at = now
        timer.ends_at = now + timer.remaining
        timer.running = True
        timer.version += 1
    else:
        raise HTTPException(409, 'Ação inválida para o estado do timer')
    db.add(timer)
    touch(db, user)
    db.commit()
    return {'ok': True}


@app.get('/state')
def state(db: DB, user: Account):
    timer = get_timer(db, user)
    conversations = conversation_state(db, user, time.time())
    db.commit()
    db.refresh(timer)
    tasks = [t for t in rows(db, Task, user) if t.status != 'deleted']
    logs = rows(db, FocusLog, user)
    logs.sort(key=lambda x: x.ended_at, reverse=True)
    projects, task_projects = project_state(db, user, timer, time.time())
    dedicated = {}
    for log in logs:dedicated[log.task_id]=dedicated.get(log.task_id,0)+log.seconds
    task_values=[{**t.model_dump(),'focus_plan':focus_policy.plan(t.minutes,t.break_minutes,dedicated.get(t.id,0))} for t in tasks]
    planning_values=planning.planning_state(db,user,time.time(),timer,tasks)
    return {'assistant_registrations':assistant_registration.pending_all(db,user),'assistant_surfaces':assistant_surfaces.PROFILES,'assistant_threads':assistant_threads(db,user),'focus_recovery_until':focus_policy.recovery_until(db,user),'assistant_registration': assistant_registration.pending(db,user), 'account_terms': account_terms.state(db, user), 'user': {'name': user.name, 'email': user.email}, 'revision': user.revision, 'server_time': time.time(), 'tasks': task_values, 'categories': rows(db, Category, user), 'routines': rows(db, Routine, user), 'timer': timer, 'logs': logs[:500], 'total_focus_seconds': sum(x.seconds for x in logs), 'ideas': rows(db, Idea, user), 'projects': projects, 'task_projects': task_projects, 'conversations': conversations, 'ai_provider': connection_status(db, user)['provider'], 'assistant_messages': recent_messages(db, user, 40), 'assistant_settings': public_settings(db, user), **organizer.organizer_state(db, user), **planning_values}


class ProjectIn(BaseModel):
    name: str = PField(min_length=1, max_length=120)
    outcome: str = PField(min_length=1, max_length=1500)
    starts_on: date
    due_on: date
    timezone: str = PField(default='America/Sao_Paulo', max_length=80)
    expected_version: int = PField(default=0, ge=0)

    @field_validator('name', 'outcome')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('Preencha o nome e o resultado esperado')
        return value.strip()

    @field_validator('timezone')
    @classmethod
    def timezone_exists(cls, value):
        from zoneinfo import ZoneInfo
        try:
            ZoneInfo(value)
        except (KeyError, ValueError):
            raise ValueError('Fuso horário inválido')
        return value


def project_values(body):
    if body.due_on < body.starts_on:
        raise HTTPException(400, 'O prazo deve ser igual ou posterior ao início')
    return body.model_dump(exclude={'expected_version'})


@app.post('/projects')
def create_project(body: ProjectIn, db: DB, user: Account):
    item = Project(user_id=user.id, **project_values(body))
    db.add(item)
    touch(db, user)
    db.commit()
    return {'id': item.id}


@app.put('/projects/{project_id}')
def update_project(project_id: str, body: ProjectIn, db: DB, user: Account):
    item = owned(db, Project, project_id, user)
    if body.expected_version != item.version:
        raise HTTPException(409, 'Projeto atualizado em outro dispositivo. Atualize e revise os dados.')
    item.sqlmodel_update(project_values(body))
    item.version += 1
    db.add(item)
    touch(db, user)
    db.commit()
    return {'ok': True}


class ProjectTaskIn(TaskIn):
    request_id: UUID
    expected_project_version: int = PField(ge=0)
    as_next_action: bool = False


@app.post('/projects/{project_id}/tasks')
def create_project_task(project_id: str, body: ProjectTaskIn, db: DB, user: Account):
    project = owned(db, Project, project_id, user)
    receipt_id = hashlib.sha256(f'{user.id}:{body.request_id}'.encode()).hexdigest()
    # Optional planning fields enter the fingerprint only when sent, so retries from older clients still match.
    values = {key: value for key, value in task_fields(body).items() if key not in {'request_id', 'expected_project_version', 'as_next_action'}}
    fingerprint = hashlib.sha256(json.dumps({**values, 'project_id': project.id,
        'expected_project_version': body.expected_project_version,
        'as_next_action': body.as_next_action}, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    receipt = db.get(ProjectTaskCreation, receipt_id)
    if receipt:
        if receipt.user_id != user.id or receipt.fingerprint != fingerprint:
            raise HTTPException(409, 'Este pedido já foi salvo com outros dados. Atualize o projeto e confira a atividade antes de criar outra.')
        return {'id': receipt.task_id, 'replayed': True}
    if project.version != body.expected_project_version:
        raise HTTPException(409, 'Projeto atualizado em outro dispositivo. Atualize e reabra o formulário para revisar.')
    check_refs(db, body, user)
    item = Task(user_id=user.id, **values)
    db.add(item)
    db.flush()
    check_schedule(db, user, [])
    db.add(TaskProject(task_id=item.id, project_id=project.id, user_id=user.id))
    if body.as_next_action:
        project.next_task_id = item.id
    project.version += 1
    db.add(project)
    db.add(ProjectTaskCreation(id=receipt_id, user_id=user.id, project_id=project.id,
                               task_id=item.id, fingerprint=fingerprint))
    touch(db, user)
    db.commit()
    return {'id': item.id, 'replayed': False}


class ProjectLinkIn(BaseModel):
    project_id: str | None = None
    expected_project_id: str | None = None


@app.put('/tasks/{task_id}/project')
def link_task_project(task_id: str, body: ProjectLinkIn, db: DB, user: Account):
    task = owned(db, Task, task_id, user)
    if task.status == 'deleted':
        raise HTTPException(409, 'Esta atividade foi excluída')
    if body.project_id:
        owned(db, Project, body.project_id, user)
    link = db.get(TaskProject, task.id)
    previous = link.project_id if link else None
    if body.expected_project_id != previous:
        raise HTTPException(409, 'O vínculo mudou em outro dispositivo. Atualize e revise.')
    timer = get_timer(db, user)
    if timer.task_id == task.id and timer.phase not in ('idle', 'ready'):
        raise HTTPException(409, 'Encerre a sessão antes de mudar o projeto desta atividade')
    if previous == body.project_id:
        return {'ok': True}
    if link:
        old = owned(db, Project, previous, user)
        if old.next_task_id == task.id:
            old.next_task_id = None
        old.version += 1
        db.add(old)
        db.delete(link)
        db.flush()
    if body.project_id:
        project = owned(db, Project, body.project_id, user)
        db.add(TaskProject(task_id=task.id, user_id=user.id, project_id=project.id))
        project.version += 1
        db.add(project)
    touch(db, user)
    db.commit()
    return {'ok': True}


class NextActionIn(BaseModel):
    task_id: str | None = None
    expected_version: int = PField(ge=0)


@app.put('/projects/{project_id}/next-action')
def set_next_action(project_id: str, body: NextActionIn, db: DB, user: Account):
    project = owned(db, Project, project_id, user)
    if body.expected_version != project.version:
        raise HTTPException(409, 'Projeto atualizado em outro dispositivo. Atualize e revise.')
    if body.task_id:
        task = owned(db, Task, body.task_id, user)
        link = db.get(TaskProject, task.id)
        if task.status != 'pending' or not link or link.project_id != project.id or link.user_id != user.id:
            raise HTTPException(400, 'Escolha uma atividade pendente vinculada a este projeto')
    project.next_task_id = body.task_id
    project.version += 1
    db.add(project)
    touch(db, user)
    db.commit()
    return {'ok': True}


class IdeaValues(BaseModel):
    title: str = PField(min_length=1, max_length=120)
    description: str = PField(default='', max_length=1500)

    @field_validator('title')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('Dê um nome à ideia')
        return value.strip()


class IdeaCreate(IdeaValues):
    request_id: UUID


class IdeaEdit(IdeaValues):
    expected_version: int = PField(ge=0)
    status: Literal['saved', 'archived'] = 'saved'


@app.post('/ideas')
def create_idea(body: IdeaCreate, db: DB, user: Account):
    previous = db.get(Idea, str(body.request_id))
    if previous:
        if previous.user_id != user.id or previous.title != body.title or previous.description != body.description:
            raise HTTPException(409, 'Este pedido já foi utilizado. Atualize e tente novamente.')
        return {'id': previous.id}
    item = Idea(id=str(body.request_id), user_id=user.id, title=body.title, description=body.description)
    db.add(item)
    db.commit()
    return {'id': item.id}


@app.put('/ideas/{idea_id}')
def edit_idea(idea_id: str, body: IdeaEdit, db: DB, user: Account):
    idea = owned(db, Idea, idea_id, user)
    if idea.status == 'promoted' or idea.version != body.expected_version:
        raise HTTPException(409, 'A ideia mudou ou já virou projeto. Atualize e revise.')
    idea.sqlmodel_update(body.model_dump(exclude={'expected_version'}))
    idea.version += 1
    db.add(idea)
    db.commit()
    return {'ok': True}


class IdeaPromotion(BaseModel):
    expected_version: int = PField(ge=0)
    project: ProjectIn


@app.post('/ideas/{idea_id}/promote')
def promote_idea(idea_id: str, body: IdeaPromotion, db: DB, user: Account):
    idea = owned(db, Idea, idea_id, user)
    if idea.status != 'saved' or idea.version != body.expected_version:
        raise HTTPException(409, 'A ideia mudou ou já virou projeto. Atualize e revise.')
    project = Project(user_id=user.id, **project_values(body.project))
    db.add(project)
    db.flush()
    idea.project_id = project.id
    idea.status = 'promoted'
    idea.version += 1
    db.add(idea)
    db.add(ProjectEntry(user_id=user.id, project_id=project.id, kind='project', content='Projeto assumido a partir de uma ideia, com resultado, início e prazo definidos pela pessoa.'))
    touch(db, user)
    db.commit()
    return {'id': project.id}


def project_version(project, expected):
    if project.version != expected:
        raise HTTPException(409, 'O projeto mudou em outro dispositivo. Atualize e revise os marcos.')


def milestone_progress(db, user, project):
    db.flush()
    return delivery_progress(db.exec(select(Milestone).where(Milestone.user_id == user.id, Milestone.project_id == project.id)).all())


def describe_progress(progress):
    percentage = progress['delivery_percent']
    return f"{progress['milestones_done']}/{progress['milestones_total']} marcos ({percentage}%)" if percentage is not None else 'entregas ainda não definidas'


class MilestoneCreate(BaseModel):
    request_id: UUID
    expected_project_version: int = PField(ge=0)
    title: str = PField(min_length=1, max_length=120)
    criterion: str = PField(min_length=1, max_length=1500)

    @field_validator('title', 'criterion')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('Defina a entrega e como reconhecer sua conclusão')
        return value.strip()


@app.post('/projects/{project_id}/milestones')
def create_milestone(project_id: str, body: MilestoneCreate, db: DB, user: Account):
    project = owned(db, Project, project_id, user)
    previous = db.get(Milestone, str(body.request_id))
    if previous:
        if previous.user_id != user.id or previous.project_id != project.id or previous.title != body.title or previous.criterion != body.criterion:
            raise HTTPException(409, 'Este pedido já foi utilizado. Atualize e tente novamente.')
        return {'id': previous.id}
    project_version(project, body.expected_project_version)
    before = milestone_progress(db, user, project)
    if before['milestones_total'] >= 100:
        raise HTTPException(400, 'Este projeto já tem 100 marcos ativos. Revise as entregas antes de acrescentar outras.')
    item = Milestone(id=str(body.request_id), user_id=user.id, project_id=project.id, title=body.title, criterion=body.criterion)
    db.add(item)
    after = milestone_progress(db, user, project)
    db.add(ProjectEntry(user_id=user.id, project_id=project.id, kind='milestone', content=f'Marco incluído: {item.title}. Critério: {item.criterion}. Cálculo: {describe_progress(before)} → {describe_progress(after)}.'))
    project.version += 1
    db.add(project)
    touch(db, user)
    db.commit()
    return {'id': item.id}


class MilestoneChange(BaseModel):
    expected_version: int = PField(ge=0)
    expected_project_version: int = PField(ge=0)
    done: bool | None = None
    archived: bool | None = None
    title: str | None = PField(default=None, min_length=1, max_length=120)
    criterion: str | None = PField(default=None, min_length=1, max_length=1500)

    @field_validator('title', 'criterion')
    @classmethod
    def nonblank(cls, value):
        if value is not None and not value.strip():
            raise ValueError('Preencha a entrega e o critério')
        return value.strip() if value is not None else None


@app.put('/milestones/{milestone_id}')
def change_milestone(milestone_id: str, body: MilestoneChange, db: DB, user: Account):
    item = owned(db, Milestone, milestone_id, user)
    project = owned(db, Project, item.project_id, user)
    project_version(project, body.expected_project_version)
    if body.expected_version != item.version:
        raise HTTPException(409, 'O marco mudou em outro dispositivo. Atualize e revise.')
    if body.criterion is not None and body.criterion != item.criterion and item.done:
        raise HTTPException(400, 'Reabra o marco antes de alterar seu critério de conclusão.')
    if item.archived and body.done is not None:
        raise HTTPException(400, 'Restaure o marco antes de alterar sua conclusão.')
    before = milestone_progress(db, user, project)
    if item.archived and body.archived is False and before['milestones_total'] >= 100:
        raise HTTPException(400, 'Este projeto já tem 100 marcos ativos. Revise as entregas antes de restaurar outro.')
    changes = {key: value for key, value in body.model_dump(exclude={'expected_version', 'expected_project_version'}, exclude_none=True).items() if getattr(item, key) != value}
    if not changes:
        return {'ok': True}
    item.sqlmodel_update(changes)
    if 'done' in changes:
        item.completed_at = time.time() if item.done else None
    item.version += 1
    db.add(item)
    after = milestone_progress(db, user, project)
    action = ('Retirado do cálculo' if item.archived else 'Restaurado no cálculo') if 'archived' in changes else ('Concluído' if item.done else 'Reaberto') if 'done' in changes else 'Critério/título revisado'
    db.add(ProjectEntry(user_id=user.id, project_id=project.id, kind='milestone', content=f'{action}: {item.title}. Critério: {item.criterion}. Cálculo: {describe_progress(before)} → {describe_progress(after)}.'))
    project.version += 1
    db.add(project)
    touch(db, user)
    db.commit()
    return {'ok': True}


class ManualEntry(BaseModel):
    request_id: UUID
    kind: Literal['action', 'decision', 'note']
    content: str = PField(min_length=1, max_length=2000)

    @field_validator('content')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('Escreva o que avançou ou decidiu')
        return value.strip()


@app.post('/projects/{project_id}/entries')
def add_project_entry(project_id: str, body: ManualEntry, db: DB, user: Account):
    project = owned(db, Project, project_id, user)
    previous = db.get(ProjectEntry, str(body.request_id))
    if previous:
        if previous.user_id != user.id or previous.project_id != project.id or previous.kind != body.kind or previous.content != body.content:
            raise HTTPException(409, 'Este pedido já foi utilizado. Atualize e tente novamente.')
        return {'id': previous.id}
    item = ProjectEntry(id=str(body.request_id), user_id=user.id, project_id=project.id, kind=body.kind, content=body.content)
    db.add(item)
    db.commit()
    return {'id': item.id}


@app.get('/projects/{project_id}/entries')
def list_project_entries(project_id: str, db: DB, user: Account, offset: int = 0):
    owned(db, Project, project_id, user)
    if offset < 0 or offset > 100000:
        raise HTTPException(400, 'Página inválida')
    entries = db.exec(select(ProjectEntry).where(ProjectEntry.user_id == user.id, ProjectEntry.project_id == project_id).order_by(ProjectEntry.created_at.desc(), ProjectEntry.id.desc()).offset(offset).limit(21)).all()
    return {'entries': entries[:20], 'has_more': len(entries) > 20}


class ConversationValues(BaseModel):
    participant_a: str = PField(min_length=1, max_length=80)
    participant_b: str = PField(min_length=1, max_length=80)
    topic: str = PField(min_length=1, max_length=500)
    minutes_a: int = PField(default=15, ge=1, le=60)
    minutes_b: int = PField(default=15, ge=1, le=60)
    first_speaker: Literal[0, 1] = 0

    @field_validator('participant_a', 'participant_b', 'topic')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('Preencha os participantes e o assunto')
        return value.strip()


class ConversationCreate(ConversationValues):
    request_id: UUID


class ConversationEdit(ConversationValues):
    expected_version: int = PField(ge=0)


def conversation_values(body):
    if body.participant_a.casefold() == body.participant_b.casefold():
        raise HTTPException(400, 'Use identificações distintas para os dois participantes, como Ana e Ana B.')
    return body.model_dump(exclude={'request_id', 'expected_version'})


@app.post('/conversations')
def create_conversation(body: ConversationCreate, db: DB, user: Account):
    lock_people(db, [user.id])
    values = conversation_values(body)
    previous = db.get(Conversation, str(body.request_id))
    if previous:
        if previous.user_id != user.id or any(getattr(previous, key) != value for key, value in values.items()):
            raise HTTPException(409, 'Este pedido já foi utilizado. Atualize e revise.')
        return {'id': previous.id}
    item = Conversation(id=str(body.request_id), user_id=user.id, **values)
    db.add(item)
    db.commit()
    return {'id': item.id}


@app.put('/conversations/{conversation_id}')
def edit_conversation(conversation_id: str, body: ConversationEdit, db: DB, user: Account):
    item, access = lock_conversation(db, conversation_id, user)
    owner_only(item, user)
    if access and (access.active or (access.invitation_hash and access.invitation_expires and access.invitation_expires > time.time())):
        raise HTTPException(409, 'Desvincule a outra conta ou cancele o convite antes de alterar a preparação.')
    if item.status != 'draft' or item.version != body.expected_version:
        raise HTTPException(409, 'A conversa mudou ou já foi iniciada. Atualize e revise.')
    item.sqlmodel_update(conversation_values(body))
    item.version += 1
    db.add(item)
    db.commit()
    return {'ok': True}


class ConversationAction(BaseModel):
    action: Literal['start', 'pause', 'resume', 'finish_turn', 'switch', 'end']
    expected_version: int = PField(ge=0)


@app.post('/conversations/{conversation_id}/control')
def conversation_control(conversation_id: str, body: ConversationAction, db: DB, user: Account):
    item, access = lock_conversation(db, conversation_id, user)
    now = time.time()
    reconcile_conversation(db, item, now)
    if item.version != body.expected_version:
        raise HTTPException(409, 'A conversa foi atualizada. Revise o estado antes de continuar.')
    if body.action in ('start', 'resume'):
        if access and not access.active and access.invitation_hash and access.invitation_expires and access.invitation_expires > now:
            raise HTTPException(409, 'Aguarde o aceite da outra conta ou cancele o convite antes de iniciar.')
        for person_id in participant_ids(item, access):
            other = db.exec(accessible_query(person_id).where(Conversation.id != item.id, Conversation.status.in_(CONVERSATION_ACTIVE))).first()
            if other:
                raise HTTPException(409, 'Uma conta participante está em outra conversa. Encerre a outra sessão antes de iniciar esta.')
            timer = get_timer(db, db.get(User, person_id))
            if timer.phase not in ('idle', 'ready'):
                raise HTTPException(409, 'Encerre os blocos de foco das contas participantes antes de iniciar a conversa. Nenhuma sessão foi interrompida.')
    control_conversation(db, item, body.action, now)
    db.commit()
    return {'ok': True}


class ConversationDelete(BaseModel):
    expected_version: int = PField(ge=0)


@app.delete('/conversations/{conversation_id}')
def delete_conversation(conversation_id: str, body: ConversationDelete, db: DB, user: Account):
    item, access = lock_conversation(db, conversation_id, user)
    if item.version != body.expected_version or item.status not in ('draft', 'ended'):
        raise HTTPException(409, 'Encerre a conversa e atualize os dados antes de apagá-la.')
    delete_audio_metadata(db, item)
    for turn in db.exec(select(ConversationTurn).where(ConversationTurn.conversation_id == item.id)).all():
        db.delete(turn)
    for access_event in db.exec(select(ConversationAccessEvent).where(ConversationAccessEvent.conversation_id == item.id)).all():
        db.delete(access_event)
    if access:
        db.delete(access)
    db.flush()
    db.delete(item)
    db.commit()
    return {'ok': True}


class AccessInviteIn(BaseModel):
    authorize_audio: bool = False
    expected_version: int = PField(ge=0)
    owner_slot: Literal[0, 1]
    confirm_shared_access: bool = False


@app.post('/conversations/{conversation_id}/invitation')
def invite_conversation(conversation_id: str, body: AccessInviteIn, db: DB, user: Account):
    item, access = lock_conversation(db, conversation_id, user)
    owner_only(item, user)
    if not body.confirm_shared_access:
        raise HTTPException(400, 'Confirme o compartilhamento de nomes, assunto e turnos, controle por ambas as contas e exclusão após encerrar. Isso não autoriza áudio.')
    if item.version != body.expected_version or item.status not in ('draft', 'ended'):
        raise HTTPException(409, 'Prepare ou encerre a conversa e atualize os dados antes de gerar o convite.')
    if access and access.active:
        raise HTTPException(409, 'Esta conversa já tem duas contas. Desvincule antes de convidar outra pessoa.')
    access = access or ConversationAccess(conversation_id=item.id)
    raw = secrets.token_urlsafe(32)
    now = time.time()
    access.owner_slot = body.owner_slot
    access.partner_user_id = None
    access.active = False
    access.invitation_hash = token_hash(raw)
    access.invitation_expires = now + 86400
    access.owner_accepted_at = now
    access.partner_accepted_at = None
    access.version += 1
    item.version += 1
    db.add(access)
    db.add(item)
    audit_access(db, item, user, 'invitation_created')
    if body.authorize_audio:
        from .conversation_audio import authorize_with_link
        authorize_with_link(db, item, access, user, pending=True)
    db.commit()
    return {'token': raw, 'expires_at': access.invitation_expires, 'policy_version': 1}


class InvitationInput(BaseModel):
    token: SecretStr


@app.post('/conversations/invitations/preview')
def preview_conversation_invitation(body: InvitationInput, db: DB, user: Account):
    item, access = find_invitation(db, body.token.get_secret_value())
    return {'conversation_id': item.id, 'participant_a': item.participant_a, 'participant_b': item.participant_b,
        'topic': item.topic, 'minutes_a': item.minutes_a, 'minutes_b': item.minutes_b,
        'own_slot': 1-access.owner_slot, 'is_owner': item.user_id == user.id,
        'owner': account_label(db, item.user_id), 'expires_at': access.invitation_expires,
        'policy_version': access.policy_version, 'audio_authorized': False}


class InvitationAccept(InvitationInput):
    authorize_audio: bool = False
    confirm_shared_access: bool = False


@app.post('/conversations/invitations/accept')
def accept_conversation_invitation(body: InvitationAccept, db: DB, user: Account):
    if not body.confirm_shared_access:
        raise HTTPException(400, 'Revise e aceite o compartilhamento desta sessão antes de continuar. Isso não autoriza áudio.')
    raw = body.token.get_secret_value()
    initial, _ = find_invitation(db, raw)
    if initial.user_id == user.id:
        raise HTTPException(400, 'O convite precisa ser aceito por outra conta. Compartilhe o link com a outra pessoa.')
    lock_people(db, [initial.user_id, user.id])
    item = db.exec(select(Conversation).where(Conversation.id == initial.id).with_for_update().execution_options(populate_existing=True)).first()
    fresh_item, access = find_invitation(db, raw)
    if not item or fresh_item.id != item.id or item.status not in ('draft', 'ended'):
        raise HTTPException(409, 'A conversa mudou. Peça que a pessoa atualize o convite.')
    access.partner_user_id = user.id
    access.partner_accepted_at = time.time()
    access.active = True
    access.invitation_hash = None
    access.invitation_expires = None
    access.version += 1
    item.version += 1
    db.add(access)
    db.add(item)
    audit_access(db, item, user, 'invitation_accepted')
    if body.authorize_audio:
        from .conversation_audio import authorize_with_link
        authorize_with_link(db, item, access, user)
    db.commit()
    return {'id': item.id, 'audio_authorized': False}


class AccessRevokeIn(BaseModel):
    expected_access_version: int = PField(ge=0)


@app.post('/conversations/{conversation_id}/access/revoke')
def revoke_conversation_access(conversation_id: str, body: AccessRevokeIn, db: DB, user: Account):
    item, access = lock_conversation(db, conversation_id, user)
    # Turn changes must never prevent a participant from withdrawing access.
    if not access or access.version != body.expected_access_version:
        raise HTTPException(409, 'O acesso mudou. Atualize e revise antes de desvincular.')
    invalidate_consents(db, item)
    if item.status == 'running':
        reconcile_conversation(db, item, time.time())
        if item.status == 'running':
            control_conversation(db, item, 'pause', time.time())
    access.active = False
    access.partner_user_id = None
    access.partner_accepted_at = None
    access.invitation_hash = None
    access.invitation_expires = None
    access.version += 1
    item.version += 1
    db.add(access)
    db.add(item)
    audit_access(db, item, user, 'access_revoked')
    db.commit()
    return {'ok': True, 'access_ended': item.user_id != user.id}


class AudioConsentIn(BaseModel):
    expected_access_version: int = PField(ge=0)
    expected_consent_version: int = PField(ge=0)
    policy_version: int = PField(ge=1)
    allow_recording: bool = False
    allow_transcription: bool = False
    confirm_policy: bool = False


@app.post('/conversations/{conversation_id}/audio-consent')
def set_conversation_audio_consent(conversation_id: str, body: AudioConsentIn, db: DB, user: Account):
    item, access = lock_conversation(db, conversation_id, user)
    save_consent(db, item, access, user, body)
    db.commit()
    return {'ok': True, 'audio_authorized': False}


@app.delete('/conversations/{conversation_id}/audio-consent')
def withdraw_conversation_audio_consent(conversation_id: str, db: DB, user: Account):
    item, access = lock_conversation(db, conversation_id, user)
    withdraw_consent(db, item, access, user)
    db.commit()
    return {'ok': True, 'audio_authorized': False}


def recent_messages(db, user, limit=20,surface='overview'):
    query=select(AssistantMessage).where(AssistantMessage.user_id==user.id)
    if surface is not None:query=query.where(AssistantMessage.surface==surface)
    messages=db.exec(query.order_by(AssistantMessage.created_at.desc(),AssistantMessage.id.desc()).limit(limit)).all()
    return [{'role':m.role,'content':m.content,'created_at':m.created_at,'surface':m.surface} for m in reversed(messages)]


def assistant_threads(db,user):
    result={}
    for message in recent_messages(db,user,200,surface=None):
        result.setdefault(message['surface'],[]).append(message)
    return {key:values[-40:] for key,values in result.items()}


def validate_assistant_scope(db,user,surface,project_id=None,routine_id=None):
    if (project_id and surface!='projects') or (routine_id and surface!='routines'):
        raise HTTPException(422,'Seleção incompatível com a área do assistente.')
    if project_id:owned(db,Project,project_id,user)
    if routine_id:owned(db,Routine,routine_id,user)
    if surface=='conversations':raise HTTPException(409,'A conversa a dois tem controles próprios e fica fora do assistente de organização.')
    return assistant_surfaces.key(surface,project_id,routine_id)


def connection_status(db, user):
    if os.getenv('AI_PROVIDER') == 'lite':
        return {'provider': 'lite', 'source': 'platform', 'configured': True, 'model': LITE_MODEL, 'masked_key': None, 'encryption_available': False}
    if os.getenv('AI_PROVIDER') == 'groq':
        return {'provider': 'groq', 'source': 'platform', 'configured': bool(os.getenv('GROQ_API_KEY')), 'model': os.getenv('GROQ_MODEL', GROQ_MODEL), 'masked_key': None, 'encryption_available': False}
    profile = get_profile(db, user)
    connection = db.get(OpenAIConnection, user.id)
    if profile.provider_mode == 'personal':
        return {'provider': 'openai', 'source': 'personal', 'configured': bool(connection), 'model': connection.model if connection else '', 'masked_key': ('••••' + connection.last_four) if connection else None, 'encryption_available': bool(os.getenv('AI_ENCRYPTION_KEY'))}
    use_server = profile.provider_mode != 'local' and os.getenv('AI_PROVIDER', 'local') == 'openai'
    return {'provider': 'openai' if use_server else 'local', 'source': 'server' if use_server else 'local', 'configured': bool(os.getenv('OPENAI_API_KEY')) if use_server else False, 'model': os.getenv('OPENAI_MODEL', 'gpt-4.1-mini'), 'masked_key': None, 'encryption_available': bool(os.getenv('AI_ENCRYPTION_KEY'))}


def public_settings(db, user):
    profile = get_profile(db, user)
    return {'goal': profile.goal, 'preferences': profile.preferences, 'timezone': profile.timezone, 'connection': connection_status(db, user), 'context_ready': True, 'defaults': {'goal': DEFAULT_GOAL, 'preferences': DEFAULT_PREFERENCES, 'starter': DEFAULT_STARTER, 'model': connection_status(db, user)['model']}}


def selected_assistant(db, user, status):
    if status['source'] == 'personal':
        connection = db.get(OpenAIConnection, user.id)
        if not connection:
            raise ConnectionNotConfigured()
        try:
            key = decrypt_key(user.id, connection.encrypted_key)
        except Exception:
            raise CredentialUnavailable()
        return OpenAIProvider(key, connection.model)
    if status['source'] == 'local':
        return LocalProvider()
    return provider()


def assistant_failure(error):
    if os.getenv('AI_PROVIDER') == 'lite':
        raise HTTPException(503, 'O Ritmo Lite V4 não conseguiu responder. Tente novamente ou use Priorizar em Meu dia. Sua agenda foi preservada.', headers={'X-Ritmo-AI-Error': 'lite_unavailable'}) from None
    http_status, code, message = explain(error, 'groq' if os.getenv('AI_PROVIDER') == 'groq' else 'openai')
    # Do not log exception text, API response bodies, credentials or personal data.
    logging.getLogger('ritmo.assistant').warning('assistant_failure code=%s status=%d', code, http_status)
    raise HTTPException(http_status, message, headers={'X-Ritmo-AI-Error': code}) from None


class ConnectionCheckIn(BaseModel):
    confirm_api_request: bool = False


@app.post('/assistant/connection/check')
def check_openai(body: ConnectionCheckIn, request: Request, db: DB, user: Account):
    if not body.confirm_api_request:
        raise HTTPException(400, 'Confirme que deseja fazer uma chamada de teste à API. Ela pode consumir créditos e não envia suas tarefas.')
    throttle(('assistant-check', user.id), 12)
    status = connection_status(db, user)
    if status['provider'] not in ('openai', 'groq', 'lite') or not status['configured']:
        assistant_failure(ConnectionNotConfigured())
    if status['provider'] in ('groq', 'lite'):
        reserve(engine, user.id)
    try:
        selected_assistant(db, user, status).respond('Confirme brevemente que o assistente está disponível, sem propor ações.', {'app': {'name': 'Ritmo', 'purpose': 'Organizar rotinas, foco e pausas'}, 'tasks': []}, [])
    except Exception as error:
        assistant_failure(error)
    return {'ok': True, 'model': status['model'], 'message': 'A IA do Ritmo respondeu ao teste. Você já pode autorizar o contexto no chat e enviar sua mensagem.' if status['provider'] in ('groq', 'lite') else 'A OpenAI respondeu ao teste com a chave e o modelo salvos. Você já pode autorizar o contexto no chat e enviar sua mensagem.'}


class ProfileIn(BaseModel):
    goal: str = PField(default='', max_length=1000)
    preferences: str = PField(default='', max_length=1500)
    timezone: str = PField(default='America/Sao_Paulo', max_length=80)

    @field_validator('timezone')
    @classmethod
    def valid_timezone(cls, value):
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError('Fuso horário inválido')
        return value


@app.get('/assistant/settings')
def assistant_settings(db: DB, user: Account):
    return public_settings(db, user)


@app.put('/assistant/profile')
def update_assistant_profile(body: ProfileIn, db: DB, user: Account):
    profile = get_profile(db, user)
    profile.sqlmodel_update(body.model_dump())
    db.add(profile)
    db.commit()
    return public_settings(db, user)


class ConnectionIn(BaseModel):
    api_key: SecretStr | None = None
    model: str = PField(default='gpt-4.1-mini', pattern=r'^[A-Za-z0-9][A-Za-z0-9._:-]{0,119}$')


@app.put('/assistant/connection')
def connect_openai(body: ConnectionIn, db: DB, user: Account):
    if os.getenv('AI_PROVIDER') in ('groq', 'lite'):
        raise HTTPException(409, 'A IA é gerenciada pela plataforma Ritmo. Você não precisa cadastrar uma chave pessoal.')
    connection = db.get(OpenAIConnection, user.id)
    key = body.api_key.get_secret_value().strip() if body.api_key else ''
    if key:
        if not key.startswith('sk-') or not 20 <= len(key) <= 512:
            raise HTTPException(400, 'Informe uma chave de API válida da OpenAI. A chave não será exibida nem registrada.')
        try:
            encrypted = encrypt_key(user.id, key)
        except Exception:
            raise HTTPException(503, 'A proteção de credenciais do servidor precisa ser configurada antes de salvar sua chave.')
        connection = OpenAIConnection(user_id=user.id, encrypted_key=encrypted, last_four=key[-4:], model=body.model)
    elif not connection:
        raise HTTPException(400, 'Informe sua chave de API para conectar a OpenAI')
    else:
        connection.model = body.model
    profile = get_profile(db, user)
    profile.provider_mode = 'personal'
    db.add(connection)
    db.add(profile)
    db.commit()
    return public_settings(db, user)


@app.delete('/assistant/connection')
def disconnect_openai(db: DB, user: Account):
    connection = db.get(OpenAIConnection, user.id)
    if connection:
        db.delete(connection)
    profile = get_profile(db, user)
    profile.provider_mode = 'local'
    db.add(profile)
    db.commit()
    return public_settings(db, user)


@app.get('/assistant/context')
def assistant_context(db: DB, user: Account,surface:assistant_surfaces.Surface='overview',project_id:str|None=None,routine_id:str|None=None):
    validate_assistant_scope(db,user,surface,project_id,routine_id)
    context = build_context(db, user, get_timer(db, user), time.time(),surface,project_id,routine_id)
    db.commit()
    return context


@app.delete('/assistant/messages')
def clear_assistant_messages(db: DB, user: Account):
    for message in rows(db, AssistantMessage, user):
        db.delete(message)
    for proposal in rows(db,Proposal,user):
        if not proposal.applied and assistant_registration.public(proposal):db.delete(proposal)
    db.commit()
    return {'ok': True}


class Turn(BaseModel):
    role: Literal['user', 'assistant']
    content: str = PField(max_length=3000)


class ChatIn(BaseModel):
    surface: assistant_surfaces.Surface = 'overview'
    project_id: str|None = PField(default=None,max_length=80)
    routine_id: str|None = PField(default=None,max_length=80)
    intent: Literal['conversation','primary_suggestion','secondary_suggestion']='conversation'
    message: str = PField(min_length=1, max_length=2000)
    history: list[Turn] = PField(default_factory=list, max_length=10)
    use_ai: bool = False


@app.post('/assistant/registrations/{identifier}/confirm')
def confirm_registration(identifier:str,body:assistant_registration.RegistrationDraft,db:DB,user:Account):
    result=assistant_registration.apply(db,user,identifier,body,check_schedule)
    db.add(AssistantMessage(user_id=user.id,role='assistant',content=result['message'],surface=result['surface']))
    db.flush()
    old=db.exec(select(AssistantMessage).where(AssistantMessage.user_id==user.id)
        .order_by(AssistantMessage.created_at.desc(),AssistantMessage.id.desc()).offset(200)).all()
    for message in old:db.delete(message)
    db.commit()
    return result


@app.delete('/assistant/registrations/{identifier}')
def cancel_registration(identifier:str,db:DB,user:Account):
    proposal=assistant_registration.own_proposal(db,user,identifier)
    if proposal.applied:raise HTTPException(409,'Este registro já foi confirmado.')
    db.delete(proposal);db.commit()
    return {'ok':True}


@app.post('/assistant')
def assistant(body: ChatIn, request: Request, db: DB, user: Account):
    scope_key=validate_assistant_scope(db,user,body.surface,body.project_id,body.routine_id)
    if os.getenv('AI_PROVIDER') != 'groq':
        throttle(('assistant', user.id), 60)
    status = connection_status(db, user)
    if status['provider'] == 'lite' and not body.use_ai:
        raise HTTPException(400, 'Autorize o uso do contexto desta área pelo Ritmo Lite V4 no servidor do Ritmo.')
    if status['provider'] != 'local' and not body.use_ai:
        raise HTTPException(400, 'Autorize o envio do seu objetivo, preferências, contexto das rotinas e conversa para a Groq' if status['provider'] == 'groq' else 'Autorize o envio do seu objetivo, preferências, contexto das rotinas e conversa para a OpenAI')
    if status['provider'] in ('groq', 'lite'):
        if not status['configured']:
            assistant_failure(ConnectionNotConfigured())
        reserve(engine, user.id)
    context = build_context(db, user, get_timer(db, user), time.time(),body.surface,body.project_id,body.routine_id,body.intent)
    history = [{'role': m['role'], 'content': m['content']} for m in recent_messages(db, user,surface=scope_key)]
    try:
        selected = selected_assistant(db, user, status)
        intent = selected.respond(body.message, context, history)
        draft=getattr(intent,'registration',None)
        if draft is not None:
            draft=assistant_registration.RegistrationDraft.model_validate(draft)
    except Exception as error:
        assistant_failure(error)
    allowed=assistant_surfaces.PROFILES[body.surface]['can_register']
    registration=assistant_registration.prepare(db,user,draft,scope_key,body.project_id) if draft and allowed else None
    reply = intent.reply
    if registration and status['provider'] != 'lite':
        reply += '\n\nProposta preparada, ainda não registrada. Revise e use Confirmar registro para salvar.'
    if draft and not allowed:reply+='\n\nNesta área, vamos explorar sem criar compromissos. Para registrar atividades, use Meu dia, Projetos ou Rotinas.'
    db.add(AssistantMessage(user_id=user.id, role='user', content=body.message,surface=scope_key))
    db.add(AssistantMessage(user_id=user.id, role='assistant', content=reply,surface=scope_key))
    # Model output can prepare only a bounded creation draft; no timer/edit/delete.
    db.commit()
    # Retain at most 200 private messages per account; only the latest 20 go to AI.
    old_messages = db.exec(select(AssistantMessage).where(AssistantMessage.user_id == user.id).order_by(AssistantMessage.created_at.desc(), AssistantMessage.id.desc()).offset(200)).all()
    for old in old_messages:
        db.delete(old)
    db.commit()
    return {'reply': reply, 'proposal': None,'registration':registration}


@app.get('/health')
def health(db: DB):
    from sqlalchemy import text
    db.exec(text('SELECT 1'))
    return {'status': 'ok'}

