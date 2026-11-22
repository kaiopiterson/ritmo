from concurrent.futures import ThreadPoolExecutor
import hashlib

from fastapi import HTTPException
from sqlmodel import Session, select

from app import main
from app.models import User
from test_app import client as client, signup


def login(client, email, **headers):
    return client.post('/auth/login', json={'email': email, 'password': '0123456789'}, headers=headers)


def test_email_normalization_and_forwarded_headers_cannot_bypass_limit(client):
    for index in range(10):
        assert login(client, '  ALVO@EXAMPLE.COM  ', **{'X-Forwarded-For': f'192.0.2.{index}'}).status_code == 401
    assert login(client, 'alvo@example.com', **{'X-Forwarded-For': '198.51.100.1'}).status_code == 429
    assert login(client, 'outra@example.com').status_code == 401
    assert ('login-email', hashlib.sha256(b'alvo@example.com').hexdigest()) in main.attempts
    assert all('alvo@example.com' not in str(key) for key in main.attempts)


def test_failed_logins_do_not_consume_registration_bucket(client):
    for _ in range(10):
        assert login(client, 'alvo@example.com').status_code == 401
    signup(client, 'nova@example.com')
    assert client.get('/state').status_code == 200


def test_global_guard_rejects_before_allocating_email_bucket(client):
    for _ in range(300):
        main.throttle(('login-global',), 300)
    assert login(client, 'nao-alocar@example.com').status_code == 429
    assert len(main.attempts) == 1


def test_assistant_and_connection_check_use_authenticated_account(client):
    signup(client, 'primeira@example.com')
    with Session(main.engine) as db:
        identifier = db.exec(select(User).where(User.email == 'primeira@example.com')).one().id
    for _ in range(60):
        main.throttle(('assistant', identifier), 60)
    for _ in range(12):
        main.throttle(('assistant-check', identifier), 12)
    assert client.post('/assistant', json={'message': 'Olá'}).status_code == 429
    assert client.post('/assistant/connection/check', json={'confirm_api_request': True}).status_code == 429
    signup(client, 'segunda@example.com')
    assert client.post('/assistant', json={'message': 'Olá'}).status_code == 200
    # Local mode rejects a provider check as unconfigured, rather than sharing 429.
    assert client.post('/assistant/connection/check', json={'confirm_api_request': True}).status_code == 409


def test_window_expires_and_stale_keys_are_removed(client, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(main.time, 'time', lambda: clock[0])
    main.throttle(('old',), 1)
    clock[0] += 601
    main.throttle(('new',), 1)
    assert ('old',) not in main.attempts
    main.throttle(('old',), 1)


def test_concurrent_attempts_do_not_exceed_bucket_limit(client):
    def attempt(_):
        try:
            main.throttle(('concurrent',), 20)
            return 200
        except HTTPException as error:
            return error.status_code
    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(attempt, range(80)))
    assert statuses.count(200) == 20
    assert statuses.count(429) == 60
