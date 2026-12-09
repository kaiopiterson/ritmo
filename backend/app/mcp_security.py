"""Primitives for a future account-scoped MCP OAuth integration.

This module is deliberately not mounted as an endpoint. It does not issue or
accept credentials; callers must persist single-use authorization codes and
validate account ownership, scope, expiration and revocation separately.
"""
import base64
import hashlib
import hmac
import re
from urllib.parse import urlsplit


_VERIFIER = re.compile(r'^[A-Za-z0-9._~-]{43,128}$', re.ASCII)
_CHALLENGE = re.compile(r'^[A-Za-z0-9_-]{43}$', re.ASCII)
_CALLBACK_ID = re.compile(r'^[A-Za-z0-9_-]{1,256}$', re.ASCII)


def valid_redirect(uri: str) -> bool:
    """Only the documented ChatGPT and Claude callback URLs are accepted."""
    if not isinstance(uri, str) or len(uri) > 1024:
        return False
    try:
        p = urlsplit(uri)
        if p.scheme != 'https' or p.username or p.password or p.port is not None or p.query or p.fragment:
            return False
        if p.netloc == 'chatgpt.com':
            if p.path == '/connector_platform_oauth_redirect':
                return True
            prefix = '/connector/oauth/'
            return p.path.startswith(prefix) and bool(_CALLBACK_ID.fullmatch(p.path[len(prefix):]))
        return p.netloc == 'claude.ai' and p.path == '/api/mcp/auth_callback'
    except ValueError:
        return False


def verify_pkce(verifier: str, challenge: str) -> bool:
    """Verify an RFC 7636 S256 challenge without accepting plain PKCE."""
    if not isinstance(verifier, str) or not isinstance(challenge, str):
        return False
    if not _VERIFIER.fullmatch(verifier) or not _CHALLENGE.fullmatch(challenge):
        return False
    digest = hashlib.sha256(verifier.encode('ascii')).digest()
    encoded = base64.urlsafe_b64encode(digest).rstrip(b'=').decode('ascii')
    return hmac.compare_digest(encoded, challenge)
