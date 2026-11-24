import os
import time
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select
from sqlalchemy.pool import StaticPool

os.environ['DATABASE_URL'] = 'sqlite://'
os.environ['AI_PROVIDER'] = 'local'
from app import main
from app.models import Timer, FocusLog, User, GoogleIdentity
from app import google_auth

HEADERS = {'X-Ritmo-Client': 'web', 'Origin': 'http://localhost:3210'}


@pytest.fixture
def client(monkeypatch):
    test_engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    monkeypatch.setattr(main, 'engine', test_engine)
    monkeypatch.setenv('APP_ORIGIN', 'http://localhost:3210')
    monkeypatch.setenv('COOKIE_SECURE', 'false')
    monkeypatch.setenv('AI_PROVIDER', 'local')
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    monkeypatch.delenv('AI_ENCRYPTION_KEY', raising=False)
    main.attempts.clear()
    monkeypatch.setenv('ALLOW_REGISTRATION', 'true')
    with TestClient(main.app, headers=HEADERS) as c:
        yield c
    test_engine.dispose()


def signup(c, email='ana@example.com'):
    response = c.post('/auth/register', json={'accept_terms_version': 1, 'email': email, 'password': 'uma-senha-forte-123', 'name': 'Ana'})
    assert response.status_code == 200, response.text


def task(c, title='Ler um livro', **kwargs):
    response = c.post('/tasks', json={'title': title, **kwargs})
    assert response.status_code == 200, response.text
    return response.json()


def propose(c, item, action):
    response = c.post(f'/tasks/{item["id"]}/proposal', json={'action': action})
    assert response.status_code == 200, response.text
    return response.json()


def confirm(c, proposal):
    return c.post(f'/proposals/{proposal["id"]}/confirm', json={})


def test_auth_cookie_and_logout(client):
    assert client.get('/state').status_code == 401
    signup(client)
    assert 'ritmo_session' in client.cookies
    assert client.get('/state').json()['user']['email'] == 'ana@example.com'
    assert client.post('/auth/logout', json={}).status_code == 200
    assert client.get('/state').status_code == 401
    assert client.post('/auth/login', json={'accept_terms_version': 1, 'email': 'ana@example.com', 'password': 'uma-senha-forte-123'}).status_code == 200


def test_android_bearer_session_is_revocable(client):
    signup(client)
    android = TestClient(main.app, headers={'X-Ritmo-Client': 'android'})
    login = android.post('/auth/android/login', json={'email': 'ana@example.com', 'password': 'uma-senha-forte-123'})
    assert login.status_code == 200, login.text
    token = login.json()['access_token']
    assert login.json()['token_type'] == 'Bearer'

    headers = {'X-Ritmo-Client': 'android', 'Authorization': f'Bearer {token}'}
    state = android.get('/state', headers=headers)
    assert state.status_code == 200
    assert state.json()['user']['email'] == 'ana@example.com'
    assert android.post('/auth/android/logout', headers=headers).status_code == 200
    assert android.get('/state', headers=headers).status_code == 401

    # Browser requests cannot opt into the native no-Origin write path.
    invalid = TestClient(main.app, headers={'X-Ritmo-Client': 'android', 'Origin': 'https://attacker.invalid'})
    assert invalid.post('/auth/android/login', json={'email': 'ana@example.com', 'password': 'uma-senha-forte-123'}).status_code == 403


def test_android_google_uses_one_use_nonce_for_linked_identity(client, monkeypatch):
    signup(client)
    monkeypatch.setenv('GOOGLE_CLIENT_ID', 'web-client.apps.googleusercontent.com')
    monkeypatch.setenv('GOOGLE_CLIENT_SECRET', 'sufficiently-long-test-secret')
    monkeypatch.setenv('GOOGLE_ANDROID_CLIENT_ID', 'android-client.apps.googleusercontent.com')
    with Session(main.engine) as db:
        user = db.exec(select(User).where(User.email == 'ana@example.com')).first()
        db.add(GoogleIdentity(subject='google-subject-test', user_id=user.id, email=user.email))
        db.commit()

    claims = {}
    monkeypatch.setattr(google_auth.id_token, 'verify_oauth2_token', lambda *_args, **_kwargs: claims.copy())
    native = TestClient(main.app, headers={'X-Ritmo-Client': 'android'})
    challenge = native.get('/auth/android/google/challenge')
    assert challenge.status_code == 200, challenge.text
    data = challenge.json()
    assert data['server_client_id'] == 'web-client.apps.googleusercontent.com'
    claims.update({'sub': 'google-subject-test', 'email': 'ana@example.com', 'email_verified': True,
        'nonce': data['nonce'], 'azp': 'android-client.apps.googleusercontent.com'})
    login = native.post('/auth/android/google/login', json={'state': data['state'], 'id_token': 'test-token'})
    assert login.status_code == 200, login.text
    headers = {'X-Ritmo-Client': 'android', 'Authorization': f"Bearer {login.json()['access_token']}"}
    assert native.get('/state', headers=headers).status_code == 200
    assert native.post('/auth/android/google/login', json={'state': data['state'], 'id_token': 'test-token'}).status_code == 400


def test_cross_account_isolation(client):
    signup(client)
    own = task(client)
    proposal = propose(client, own, 'complete')
    category = client.post('/categories', json={'name': 'Pessoal'}).json()
    client.post('/auth/logout', json={})
    signup(client, 'bia@example.com')
    assert client.get('/state').json()['tasks'] == []
    assert client.post(f'/tasks/{own["id"]}/proposal', json={'action': 'start'}).status_code == 404
    assert confirm(client, proposal).status_code == 404
    assert client.post('/tasks', json={'title': 'Teste', 'category_id': category['id']}).status_code == 404


def test_changes_require_confirmation_and_are_single_use(client):
    signup(client)
    own = task(client)
    proposal = propose(client, own, 'complete')
    assert client.get('/state').json()['tasks'][0]['status'] == 'pending'
    assert confirm(client, proposal).status_code == 200
    assert client.get('/state').json()['tasks'][0]['status'] == 'done'
    assert confirm(client, proposal).status_code == 409


def test_stale_and_expired_proposals(client):
    signup(client)
    own = task(client)
    old = propose(client, own, 'complete')
    task(client, 'Outra tarefa')
    assert confirm(client, old).status_code == 409
    proposal = propose(client, own, 'complete')
    from app.models import Proposal
    with Session(main.engine) as db:
        p = db.get(Proposal, proposal['id']); p.expires = time.time() - 1; db.add(p); db.commit()
    assert confirm(client, proposal).status_code == 409


def test_plan_priority_breaks_and_no_mutation_before_confirmation(client):
    signup(client)
    a = task(client, 'Baixa', priority=3, minutes=20)
    b = task(client, 'Alta', priority=1, minutes=40, break_minutes=10)
    response = client.post('/plan', json={})
    proposal = response.json()
    assert response.status_code == 200
    assert proposal['changes'][0]['task_id'] == b['id']
    assert proposal['changes'][1]['values']['scheduled_at'] - proposal['changes'][0]['values']['scheduled_at'] == 3600
    assert all(t['scheduled_at'] is None for t in client.get('/state').json()['tasks'])
    assert confirm(client, proposal).status_code == 200


def test_manual_schedule_conflict_includes_break(client):
    signup(client)
    start = time.time() + 3600
    task(client, scheduled_at=start, minutes=30, break_minutes=5)
    assert client.post('/tasks', json={'title': 'Conflito', 'scheduled_at': start + 1800}).status_code == 409
    task(client, 'Sem conflito', scheduled_at=start + 2100)


def test_timer_pause_resume_no_double_accounting(client):
    signup(client)
    own = task(client)
    assert confirm(client, propose(client, own, 'start')).status_code == 200
    with Session(main.engine) as db:
        timer = db.exec(select(Timer)).one()
        timer.started_at -= 90; timer.ends_at -= 90; db.add(timer); db.commit()
    state = client.get('/state').json()
    version = state['timer']['version']
    assert client.post('/timer', json={'action': 'pause', 'version': version}).status_code == 200
    assert client.post('/timer', json={'action': 'resume', 'version': version}).status_code == 409
    state = client.get('/state').json()
    assert client.post('/timer', json={'action': 'resume', 'version': state['timer']['version']}).status_code == 200
    state = client.get('/state').json()
    assert client.post('/timer', json={'action': 'stop', 'version': state['timer']['version']}).status_code == 200
    for _ in range(3): state = client.get('/state').json()
    assert len(state['logs']) == 1
    assert 90 <= state['logs'][0]['seconds'] < 100


def test_focus_automatically_enters_break_and_stops_after_break(client):
    signup(client)
    own = task(client, minutes=1, break_minutes=5)
    confirm(client, propose(client, own, 'start'))
    with Session(main.engine) as db:
        timer = db.exec(select(Timer)).one()
        timer.started_at = time.time() - 61; timer.ends_at = timer.started_at + 60; db.add(timer); db.commit()
    state = client.get('/state').json()
    assert state['timer']['phase'] == 'break'
    assert state['logs'][0]['seconds'] == 60
    with Session(main.engine) as db:
        timer = db.exec(select(Timer)).one()
        timer.ends_at = time.time() - 1; db.add(timer); db.commit()
    state = client.get('/state').json()
    assert state['timer']['phase'] == 'ready'
    assert state['timer']['running'] is False
    assert len(state['logs']) == 1


def test_cannot_start_two_timers(client):
    signup(client)
    a = task(client, 'A'); b = task(client, 'B')
    assert confirm(client, propose(client, a, 'start')).status_code == 200
    assert confirm(client, propose(client, b, 'start')).status_code == 409
    assert client.get('/state').json()['timer']['task_id'] == a['id']


def test_assistant_proposal_local(client):
    signup(client)
    own = task(client)
    result = client.post('/assistant', json={'message': 'concluir Ler um livro'}).json()
    assert result['proposal'] is None
    assert client.get('/state').json()['tasks'][0]['status'] == 'pending'
    assert client.get('/state').json()['timer']['running'] is False


def test_openai_requires_consent_and_failure_does_not_mutate(client, monkeypatch):
    signup(client)
    task(client)
    monkeypatch.setenv('AI_PROVIDER', 'openai')
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    assert client.post('/assistant', json={'message': 'Organizar'}).status_code == 400
    assert client.post('/assistant', json={'message': 'Organizar', 'use_ai': True}).status_code == 409
    assert client.get('/state').json()['tasks'][0]['scheduled_at'] is None


def test_csrf_registration_toggle_and_validation(client, monkeypatch):
    assert client.post('/auth/register', headers={'Origin': 'https://outro.site'}, json={}).status_code == 403
    monkeypatch.setenv('ALLOW_REGISTRATION', 'false')
    assert client.post('/auth/register', json={'accept_terms_version': 1, 'email': 'a@example.com', 'password': '0123456789'}).status_code == 403
    monkeypatch.setenv('ALLOW_REGISTRATION', 'true')
    signup(client)
    assert client.post('/tasks', json={'title': '   '}).status_code == 422
    assert client.post('/tasks', json={'title': 'A', 'minutes': 0}).status_code == 422


def test_delete_retains_history_and_does_not_return_in_planner(client):
    signup(client)
    a = task(client, 'A'); b = task(client, 'B')
    confirm(client, propose(client, a, 'start'))
    with Session(main.engine) as db:
        timer = db.exec(select(Timer)).one(); timer.started_at -= 20; timer.ends_at -= 20; db.add(timer); db.commit()
    assert confirm(client, propose(client, a, 'delete')).status_code == 200
    state = client.get('/state').json()
    assert len(state['tasks']) == 1 and state['tasks'][0]['id'] == b['id']
    assert len(state['logs']) == 1
    assert all(c['task_id'] != a['id'] for c in client.post('/plan', json={}).json()['changes'])


def test_edit_validates_refs_and_does_not_apply_early(client):
    signup(client)
    a = task(client)
    proposal = client.post(f'/tasks/{a["id"]}/edit-proposal', json={'title': 'Ler dois capítulos', 'minutes': 45}).json()
    assert client.get('/state').json()['tasks'][0]['title'] == a['title']
    assert confirm(client, proposal).status_code == 200
    assert client.get('/state').json()['tasks'][0]['minutes'] == 45


def test_throttle(client):
    for _ in range(10):
        assert client.post('/auth/login', json={'accept_terms_version': 1, 'email': 'x@example.com', 'password': '0123456789'}).status_code == 401
    assert client.post('/auth/login', json={'accept_terms_version': 1, 'email': 'x@example.com', 'password': '0123456789'}).status_code == 429


def test_throttle_is_per_account_not_shared_by_all_clients(client):
    # All requests share one proxy address in production; one account's failures must not block another.
    for _ in range(10):
        client.post('/auth/login', json={'accept_terms_version': 1, 'email': 'alvo@example.com', 'password': '0123456789'})
    assert client.post('/auth/login', json={'accept_terms_version': 1, 'email': 'alvo@example.com', 'password': '0123456789'}).status_code == 429
    assert client.post('/auth/login', json={'accept_terms_version': 1, 'email': 'outra@example.com', 'password': '0123456789'}).status_code == 401
