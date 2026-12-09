import pytest
from sqlmodel import Session, SQLModel, create_engine

from app.mcp_authorization import exchange_code
from app.mcp_consent import approve, prepare
from app.mcp_tokens import verify
from app.models import LoginSession, User


def test_consent_is_bound_to_user_and_session_and_can_be_used_once(monkeypatch):
    engine = create_engine('sqlite://')
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr('app.mcp_consent.time.time', lambda: 1000)
    verifier = 'dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'
    challenge = 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM'
    redirect = 'https://chatgpt.com/connector_platform_oauth_redirect'
    audience = 'https://mcp.example/mcp'
    with Session(engine) as db:
        ana = User(email='ana@example.com', name='Ana', password='hash')
        bia = User(email='bia@example.com', name='Bia', password='hash')
        db.add_all([ana, bia]); db.flush()
        db.add(LoginSession(id='session-a', user_id=ana.id, expires=2000)); db.flush()
        request = prepare(db, ana.id, 'session-a', 'client', redirect, audience, ['ritmo:read'], challenge)
        assert approve(db, bia.id, 'session-a', request) is None
        assert approve(db, ana.id, 'other-session', request) is None
        result = approve(db, ana.id, 'session-a', request)
        assert approve(db, ana.id, 'session-a', request) is None
        token = exchange_code(db, result['code'], 'client', redirect, audience, verifier)
        assert verify(db, token['access_token'], audience, 'ritmo:read') == ana.id
        with pytest.raises(ValueError):
            prepare(db, bia.id, 'session-a', 'client', redirect, audience, ['ritmo:read'], challenge)
        expired = prepare(db, ana.id, 'session-a', 'client', redirect, audience, ['ritmo:read'], challenge)
        monkeypatch.setattr('app.mcp_consent.time.time', lambda: 1600)
        assert approve(db, ana.id, 'session-a', expired) is None
        monkeypatch.setattr('app.mcp_consent.time.time', lambda: 1000)
        invalidated = prepare(db, ana.id, 'session-a', 'client', redirect, audience, ['ritmo:read'], challenge)
        db.delete(db.get(LoginSession, 'session-a')); db.flush()
        assert approve(db, ana.id, 'session-a', invalidated) is None
    engine.dispose()
