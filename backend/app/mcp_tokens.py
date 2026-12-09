"""Revocable MCP access-token records. Not connected to HTTP endpoints yet."""
import hashlib
import secrets
import time

from sqlmodel import Field, SQLModel, select
from .models import User


class McpToken(SQLModel, table=True):
    id: str = Field(primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    scope: str
    audience: str
    expires: float
    revoked: bool = False
    client_id: str = ''
    grant_id: str = Field(default='', index=True)


class McpRefreshToken(SQLModel, table=True):
    id: str = Field(primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    client_id: str
    grant_id: str = Field(index=True)
    scope: str
    audience: str
    expires: float
    revoked: bool = False


ALLOWED_SCOPES = frozenset({'ritmo:read', 'ritmo:propose', 'ritmo:write'})


def issue(db, user_id, scopes, audience, lifetime=3600, client_id='', grant_id=''):
    """Call only after the account owner explicitly consents to these scopes."""
    requested = frozenset(scopes)
    if not requested or not requested <= ALLOWED_SCOPES or not audience or not 1 <= lifetime <= 3600:
        raise ValueError('Invalid token parameters')
    raw = secrets.token_urlsafe(48)
    digest = hashlib.sha256(raw.encode('ascii')).hexdigest()
    db.add(McpToken(id=digest, user_id=user_id, scope=' '.join(sorted(requested)),
                    audience=audience, expires=time.time() + lifetime, client_id=client_id, grant_id=grant_id))
    db.flush()
    return raw


def issue_refresh(db, user_id, client_id, grant_id, scopes, audience):
    raw = secrets.token_urlsafe(48)
    db.add(McpRefreshToken(id=hashlib.sha256(raw.encode('ascii')).hexdigest(), user_id=user_id,
                           client_id=client_id, grant_id=grant_id, scope=' '.join(sorted(scopes)),
                           audience=audience, expires=time.time() + 30 * 86400))
    db.flush()
    return raw


def refresh(db, raw, client_id, audience):
    if not isinstance(raw, str) or not 32 <= len(raw) <= 256:
        return None
    digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()
    candidate = db.get(McpRefreshToken, digest)
    if not candidate:
        return None
    # Serialize refresh against the owner's revocation transaction.
    user = db.exec(select(User).where(User.id == candidate.user_id).with_for_update()).first()
    if not user:
        return None
    db.expire(candidate)
    row = db.exec(select(McpRefreshToken).where(McpRefreshToken.id == digest).with_for_update()).first()
    if not row or row.revoked or row.expires <= time.time() or row.client_id != client_id or row.audience != audience:
        return None
    row.revoked = True
    db.add(row)
    scopes = row.scope.split()
    access = issue(db, row.user_id, scopes, audience, client_id=client_id, grant_id=row.grant_id)
    refresh_token = issue_refresh(db, row.user_id, client_id, row.grant_id, scopes, audience)
    return {'access_token': access, 'refresh_token': refresh_token, 'token_type': 'Bearer',
            'expires_in': 3600, 'scope': row.scope}


def revoke_grant(db, user_id, grant_id):
    if not grant_id:
        return
    for model in (McpToken, McpRefreshToken):
        for row in db.exec(select(model).where(model.user_id == user_id, model.grant_id == grant_id)).all():
            row.revoked = True
            db.add(row)
    db.flush()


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
    if token.grant_id:
        revoke_grant(db, user_id, token.grant_id)
        return True
    token.revoked = True
    db.add(token)
    db.flush()
    return True
