import json
import logging
import time
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlmodel import Session, select

from app import google_auth, main
from app.models import GoogleAuthFlow, GoogleIdentity, LoginSession, User
from test_app import client, signup, task  # noqa: F401


@pytest.fixture(autouse=True)
def config(monkeypatch):
    monkeypatch.setenv('GOOGLE_CLIENT_ID', '000-test.apps.googleusercontent.com')
    monkeypatch.setenv('GOOGLE_CLIENT_SECRET', 'synthetic-test-secret-only')


def begin(c, intent='login', **values):
    response = c.post('/auth/google/start', json={'intent': intent, **values})
    assert response.status_code == 200, response.text
    query = parse_qs(urlsplit(response.json()['url']).query)
    assert query['scope'] == ['openid email profile']
    assert query['code_challenge_method'] == ['S256']
    assert query['redirect_uri'] == ['http://localhost:3210/api/auth/google/callback']
    return query


def callback(c, query, monkeypatch, subject='google-one', email='ana@gmail.com'):
    monkeypatch.setattr(google_auth, 'verify_code', lambda code, flow: {'subject': subject, 'email': email, 'name': 'Ana Google'})
    response = c.get('/auth/google/callback', params={'state': query['state'][0], 'code': 'synthetic-code'}, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers['location'].endswith('/?google_complete=1')


def complete(c):
    return c.post('/auth/google/complete', json={})


def test_not_configured_keeps_password_auth_working(client, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_SECRET')
    assert client.get('/auth/google/config').json()['enabled'] is False
    assert client.post('/auth/google/start', json={'intent': 'login'}).status_code == 409
    signup(client)
    assert client.get('/state').status_code == 200


def test_new_google_account_requires_signup_terms_and_has_no_password_access(client, monkeypatch):
    query = begin(client, 'register', accept_terms_version=1)
    callback(client, query, monkeypatch)
    assert complete(client).json() == {'ok': True, 'action': 'registered'}
    state = client.get('/state').json()
    assert state['user']['email'] == 'ana@gmail.com'
    assert state['account_terms']['accepted'] and state['timer']['phase'] == 'idle'
    assert state['tasks'] == []
    with Session(main.engine) as db:
        assert db.exec(select(User)).one().password_login_enabled is False
        assert db.exec(select(LoginSession)).one().auth_provider == 'google'
        assert db.exec(select(GoogleAuthFlow)).all() == []
    assert client.post('/account/google/unlink', json={'password': 'any-password'}).status_code == 409
    client.post('/auth/logout', json={})
    assert client.post('/auth/login', json={'email': 'ana@gmail.com', 'password': 'any-password'}).status_code == 401
    assert complete(client).status_code == 400


def test_login_does_not_create_user_without_explicit_terms(client, monkeypatch):
    query = begin(client)
    callback(client, query, monkeypatch)
    assert complete(client).status_code == 409
    with Session(main.engine) as db:
        assert db.exec(select(User)).all() == []


def test_signup_without_terms_is_rejected_before_external_redirect(client):
    assert client.post('/auth/google/start', json={'intent': 'register'}).status_code == 400


def test_email_match_does_not_automatically_link_existing_account(client, monkeypatch):
    signup(client, 'ana@gmail.com')
    existing = task(client)
    client.post('/auth/logout', json={})
    query = begin(client, 'register', accept_terms_version=1)
    callback(client, query, monkeypatch)
    response = complete(client)
    assert response.status_code == 409 and 'sua senha' in response.json()['detail']
    assert client.get('/state').status_code == 401
    with Session(main.engine) as db:
        assert len(db.exec(select(User)).all()) == 1
        assert db.exec(select(GoogleIdentity)).all() == []
    client.post('/auth/login', json={'email': 'ana@gmail.com', 'password': 'uma-senha-forte-123'})
    assert client.get('/state').json()['tasks'][0]['id'] == existing['id']


def test_link_requires_password_and_preserves_tasks_and_account_id(client, monkeypatch):
    signup(client)
    existing = task(client)
    assert client.post('/auth/google/start', json={'intent': 'link', 'password': 'wrong-password'}).status_code == 401
    query = begin(client, 'link', password='uma-senha-forte-123')
    callback(client, query, monkeypatch, email='another-google@gmail.com')
    assert complete(client).json()['action'] == 'linked'
    assert client.get('/state').json()['tasks'][0]['id'] == existing['id']
    assert client.get('/account/auth').json()['google']['email'] == 'another-google@gmail.com'
    client.post('/auth/logout', json={})
    query = begin(client)
    callback(client, query, monkeypatch, email='changed-email@gmail.com')
    assert complete(client).json()['action'] == 'login'
    state = client.get('/state').json()
    assert state['user']['email'] == 'ana@example.com'
    assert state['tasks'][0]['id'] == existing['id']


def test_link_cannot_transfer_google_from_another_account(client, monkeypatch):
    signup(client)
    query = begin(client, 'link', password='uma-senha-forte-123')
    callback(client, query, monkeypatch)
    complete(client)
    client.post('/auth/logout', json={})
    signup(client, 'bia@example.com')
    query = begin(client, 'link', password='uma-senha-forte-123')
    callback(client, query, monkeypatch)
    assert complete(client).status_code == 409
    assert client.get('/account/auth').json()['google'] is None


def test_logout_during_link_cancels_browser_binding(client, monkeypatch):
    signup(client)
    query = begin(client, 'link', password='uma-senha-forte-123')
    client.post('/auth/logout', json={})
    response = client.get('/auth/google/callback', params={'state': query['state'][0], 'code': 'x'}, follow_redirects=False)
    assert 'google_error' in response.headers['location']
    assert complete(client).status_code == 400


def test_current_account_must_match_link_start_at_completion(client, monkeypatch):
    signup(client)
    query = begin(client, 'link', password='uma-senha-forte-123')
    callback(client, query, monkeypatch)
    browser = client.cookies.get(google_auth.COOKIE)
    client.post('/auth/logout', json={})
    signup(client, 'bia@example.com')
    client.cookies.set(google_auth.COOKIE, browser)
    assert complete(client).status_code == 409
    assert client.get('/account/auth').json()['google'] is None


def test_invalid_state_missing_browser_expiry_and_callback_replay_are_rejected(client, monkeypatch):
    query = begin(client)
    response = client.get('/auth/google/callback', params={'state': 'x' * 43, 'code': 'x'}, follow_redirects=False)
    assert 'google_error' in response.headers['location']
    query = begin(client)
    cookie = client.cookies.get(google_auth.COOKIE)
    client.cookies.clear()
    response = client.get('/auth/google/callback', params={'state': query['state'][0], 'code': 'x'}, follow_redirects=False)
    assert 'google_error' in response.headers['location']
    client.cookies.set(google_auth.COOKIE, cookie)
    with Session(main.engine) as db:
        flow = db.get(GoogleAuthFlow, google_auth.digest(query['state'][0]))
        flow.expires_at = time.time() - 1
        db.add(flow); db.commit()
    assert complete(client).status_code == 400
    query = begin(client, 'register', accept_terms_version=1)
    callback(client, query, monkeypatch)
    response = client.get('/auth/google/callback', params={'state': query['state'][0], 'code': 'x'}, follow_redirects=False)
    assert 'google_error' in response.headers['location']
    assert complete(client).status_code == 400  # Replayed callback cleared its browser flow cookie.


def test_provider_cancellation_does_not_create_or_log_in(client):
    query = begin(client)
    response = client.get('/auth/google/callback', params={'state': query['state'][0], 'error': 'access_denied'}, follow_redirects=False)
    assert response.headers['location'].endswith('google_error=cancelled')
    assert client.get('/state').status_code == 401


def test_unlink_revokes_google_sessions_and_keeps_password_session(client, monkeypatch):
    signup(client)
    existing = task(client)
    query = begin(client, 'link', password='uma-senha-forte-123')
    callback(client, query, monkeypatch)
    complete(client)
    client.post('/auth/logout', json={})
    query = begin(client)
    callback(client, query, monkeypatch)
    complete(client)
    assert client.post('/account/google/unlink', json={'password': 'wrong'}).status_code == 401
    assert client.post('/account/google/unlink', json={'password': 'uma-senha-forte-123'}).status_code == 200
    assert client.get('/state').json()['tasks'][0]['id'] == existing['id']
    assert client.get('/account/auth').json()['google'] is None
    with Session(main.engine) as db:
        assert not any(row.auth_provider == 'google' for row in db.exec(select(LoginSession)).all())


def test_registration_disabled_still_allows_linked_accounts(client, monkeypatch):
    query = begin(client, 'register', accept_terms_version=1)
    callback(client, query, monkeypatch)
    complete(client)
    client.post('/auth/logout', json={})
    monkeypatch.setenv('ALLOW_REGISTRATION', 'false')
    assert client.post('/auth/google/start', json={'intent': 'register', 'accept_terms_version': 1}).status_code == 403
    query = begin(client)
    callback(client, query, monkeypatch)
    assert complete(client).status_code == 200


def test_callback_logs_redact_authorization_query():
    record = logging.LogRecord('uvicorn.access', 20, '', 1, '%s - "%s %s HTTP/%s" %d', ('client', 'GET', '/auth/google/callback?code=secret&state=secret', '1.1', 303), None)
    google_auth.RedactCallback().filter(record)
    assert 'secret' not in record.getMessage()
    assert '/auth/google/callback' in record.getMessage()
