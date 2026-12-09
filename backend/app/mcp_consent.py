"""Bind an MCP consent request to an existing Ritmo login session.

Not mounted as a route. A future route must use current_user, authenticate the
session independently, validate CSRF and commit only after the user approves.
"""
import hashlib
import secrets
import time

from sqlmodel import Field, SQLModel, select

from .mcp_authorization import create_code
from .mcp_security import _CHALLENGE, valid_redirect
from .mcp_tokens import ALLOWED_SCOPES
from .models import LoginSession


class McpConsent(SQLModel, table=True):
    id: str = Field(primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    # Do not reference loginsession with a foreign key: logout deletes it.
    # An absent or expired session invalidates approval below.
    session_id: str = Field(index=True)
    client_id: str
    redirect_uri: str
    audience: str
    scope: str
    challenge: str
    state: str = ''
    expires: float
    used: bool = False


def prepare(db, user_id, session_id, client_id, redirect_uri, audience, scopes, challenge, state=''):
    """Save a request only after its client and resource are independently validated."""
    requested = frozenset(scopes)
    if (not user_id or not session_id or not client_id or len(client_id) > 512
            or not valid_redirect(redirect_uri) or not audience
            or not requested or not requested <= ALLOWED_SCOPES
            or not isinstance(challenge, str) or not _CHALLENGE.fullmatch(challenge)
            or not isinstance(state, str) or len(state) > 1024):
        raise ValueError('Invalid consent request')
    session = db.exec(select(LoginSession).where(LoginSession.id == session_id).with_for_update()).first()
    if not session or session.user_id != user_id or session.expires <= time.time():
        raise ValueError('Invalid login session')
    raw = secrets.token_urlsafe(48)
    db.add(McpConsent(id=hashlib.sha256(raw.encode('ascii')).hexdigest(), user_id=user_id,
        session_id=session_id, client_id=client_id, redirect_uri=redirect_uri, audience=audience,
        scope=' '.join(sorted(requested)), challenge=challenge, state=state, expires=time.time() + 600))
    db.flush()
    return raw


def approve(db, user_id, session_id, raw):
    """Approve exactly once for the same authenticated user and login session."""
    if not isinstance(raw, str) or not 32 <= len(raw) <= 256:
        return None
    digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()
    row = db.exec(select(McpConsent).where(McpConsent.id == digest).with_for_update()).first()
    session = db.exec(select(LoginSession).where(LoginSession.id == session_id).with_for_update()).first()
    if (not row or row.used or row.expires <= time.time()
            or row.user_id != user_id or row.session_id != session_id
            or not session or session.user_id != user_id or session.expires <= time.time()):
        return None
    row.used = True
    db.add(row)
    code = create_code(db, row.user_id, row.client_id, row.redirect_uri, row.audience,
                       row.scope.split(), row.challenge)
    db.flush()
    return {'code': code, 'redirect_uri': row.redirect_uri, 'state': row.state}
