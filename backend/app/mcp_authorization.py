"""Authorization-code grant primitives; HTTP and consent UI are not mounted yet."""
import hashlib
import secrets
import time
from sqlmodel import Field, SQLModel, select

from .mcp_security import valid_redirect, verify_pkce
from .mcp_tokens import ALLOWED_SCOPES, issue, issue_refresh


class McpAuthorizationCode(SQLModel, table=True):
    id: str = Field(primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    client_id: str
    redirect_uri: str
    audience: str
    scope: str
    challenge: str
    expires: float
    used: bool = False


def create_code(db, user_id, client_id, redirect_uri, audience, scopes, challenge):
    """Call only after explicit consent in an authenticated Ritmo session."""
    from .mcp_security import _CHALLENGE
    requested = frozenset(scopes)
    if (not client_id or len(client_id) > 512 or not valid_redirect(redirect_uri)
            or not audience or not requested or not requested <= ALLOWED_SCOPES
            or not isinstance(challenge, str) or not _CHALLENGE.fullmatch(challenge)):
        raise ValueError('Invalid authorization request')
    raw = secrets.token_urlsafe(48)
    db.add(McpAuthorizationCode(id=hashlib.sha256(raw.encode('ascii')).hexdigest(),
        user_id=user_id, client_id=client_id, redirect_uri=redirect_uri, audience=audience,
        scope=' '.join(sorted(requested)), challenge=challenge, expires=time.time() + 120))
    db.flush()
    return raw


def exchange_code(db, raw, client_id, redirect_uri, audience, verifier):
    """Exchange once in a transaction; caller must commit before returning the token."""
    if not isinstance(raw, str) or not 32 <= len(raw) <= 256:
        return None
    digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()
    code = db.exec(select(McpAuthorizationCode).where(McpAuthorizationCode.id == digest).with_for_update()).first()
    if (not code or code.used or code.expires <= time.time() or code.client_id != client_id
            or code.redirect_uri != redirect_uri or code.audience != audience
            or not verify_pkce(verifier, code.challenge)):
        return None
    code.used = True
    db.add(code)
    grant_id = secrets.token_urlsafe(24)
    token = issue(db, code.user_id, code.scope.split(), code.audience, client_id=code.client_id, grant_id=grant_id)
    refresh_token = issue_refresh(db, code.user_id, code.client_id, grant_id, code.scope.split(), code.audience)
    db.flush()
    return {'access_token': token, 'refresh_token': refresh_token, 'token_type': 'Bearer', 'expires_in': 3600, 'scope': code.scope}
