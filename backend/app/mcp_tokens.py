"""Revocable MCP access-token records. Not connected to HTTP endpoints yet."""
import hashlib
import secrets
import time

from sqlmodel import Field, SQLModel, select


class McpToken(SQLModel, table=True):
    id: str = Field(primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    scope: str
    audience: str
    expires: float
    revoked: bool = False


ALLOWED_SCOPES = frozenset({'ritmo:read', 'ritmo:propose'})


def issue(db, user_id, scopes, audience, lifetime=3600):
    """Call only after the account owner explicitly consents to these scopes."""
    requested = frozenset(scopes)
    if not requested or not requested <= ALLOWED_SCOPES or not audience or not 1 <= lifetime <= 3600:
        raise ValueError('Invalid token parameters')
    raw = secrets.token_urlsafe(48)
    digest = hashlib.sha256(raw.encode('ascii')).hexdigest()
    db.add(McpToken(id=digest, user_id=user_id, scope=' '.join(sorted(requested)),
                    audience=audience, expires=time.time() + lifetime))
    db.flush()
    return raw


def verify(db, raw, audience, required_scope):
    if not isinstance(raw, str) or not 32 <= len(raw) <= 256 or required_scope not in ALLOWED_SCOPES:
        return None
    digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()
    token = db.exec(select(McpToken).where(McpToken.id == digest)).first()
    if not token or token.revoked or token.expires <= time.time() or token.audience != audience:
        return None
    if required_scope not in token.scope.split():
        return None
    return token.user_id


def revoke(db, user_id, raw):
    digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()
    token = db.get(McpToken, digest)
    if not token or token.user_id != user_id:
        return False
    token.revoked = True
    db.add(token)
    db.flush()
    return True
