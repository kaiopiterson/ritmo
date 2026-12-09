import pytest
from sqlmodel import Session, SQLModel, create_engine
from app.mcp_tokens import McpToken, issue, revoke, verify
from app.models import User


def test_scope_audience_expiry_owner_and_revocation(monkeypatch):
    engine = create_engine('sqlite://')
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr('app.mcp_tokens.time.time', lambda: 1000)
    with Session(engine) as db:
        user = User(email='ana@example.com', name='Ana', password='hash')
        other = User(email='bia@example.com', name='Bia', password='hash')
        db.add_all([user, other]); db.flush()
        raw = issue(db, user.id, ['ritmo:read'], 'https://example.org/mcp', 60)
        assert db.get(McpToken, raw) is None
        assert verify(db, raw, 'https://example.org/mcp', 'ritmo:read') == user.id
        assert verify(db, raw, 'https://example.org/mcp', 'ritmo:propose') is None
        assert verify(db, raw, 'https://other.example/mcp', 'ritmo:read') is None
        assert revoke(db, other.id, raw) is False
        assert revoke(db, user.id, raw) is True
        assert verify(db, raw, 'https://example.org/mcp', 'ritmo:read') is None
        raw2 = issue(db, user.id, ['ritmo:read'], 'https://example.org/mcp', 60)
        monkeypatch.setattr('app.mcp_tokens.time.time', lambda: 1060)
        assert verify(db, raw2, 'https://example.org/mcp', 'ritmo:read') is None
        with pytest.raises(ValueError):
            issue(db, user.id, ['admin'], 'https://example.org/mcp')
    engine.dispose()
