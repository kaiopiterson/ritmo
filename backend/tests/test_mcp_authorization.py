import pytest
from sqlmodel import Session, SQLModel, create_engine, select
from app.mcp_authorization import McpAuthorizationCode, create_code, exchange_code
from app.mcp_tokens import verify
from app.models import User


def test_code_is_bound_to_client_redirect_audience_pkce_and_is_single_use(monkeypatch):
    engine = create_engine('sqlite://')
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr('app.mcp_authorization.time.time', lambda: 1000)
    verifier = 'dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'
    challenge = 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM'
    redirect = 'https://chatgpt.com/connector_platform_oauth_redirect'
    audience = 'https://example.org/mcp'
    with Session(engine) as db:
        user = User(email='ana@example.com', name='Ana', password='hash')
        db.add(user); db.flush()
        code = create_code(db, user.id, 'client', redirect, audience, ['ritmo:read'], challenge)
        assert db.get(McpAuthorizationCode, code) is None
        assert exchange_code(db, code, 'other', redirect, audience, verifier) is None
        assert exchange_code(db, code, 'client', redirect, audience, verifier + 'x') is None
        assert exchange_code(db, code, 'client', redirect, 'https://evil.test', verifier) is None
        result = exchange_code(db, code, 'client', redirect, audience, verifier)
        assert verify(db, result['access_token'], audience, 'ritmo:read') == user.id
        assert exchange_code(db, code, 'client', redirect, audience, verifier) is None
        code2 = create_code(db, user.id, 'client', redirect, audience, ['ritmo:read'], challenge)
        monkeypatch.setattr('app.mcp_authorization.time.time', lambda: 1120)
        assert exchange_code(db, code2, 'client', redirect, audience, verifier) is None
        with pytest.raises(ValueError):
            create_code(db, user.id, 'client', 'https://evil.test', audience, ['ritmo:read'], challenge)
        assert len(db.exec(select(McpAuthorizationCode)).all()) == 2
    engine.dispose()
