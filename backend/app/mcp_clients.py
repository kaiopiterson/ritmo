"""Registered public OAuth clients for the Ritmo MCP service."""
import json
import secrets
import time

from sqlmodel import Field, SQLModel

from .mcp_security import valid_redirect


class McpClient(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str = Field(max_length=120)
    redirect_uris: str
    created_at: float = Field(default_factory=time.time)


def register(db, name, redirect_uris):
    if (not isinstance(name, str) or not name.strip() or len(name) > 120
            or not isinstance(redirect_uris, list) or not 1 <= len(redirect_uris) <= 4
            or any(not valid_redirect(uri) for uri in redirect_uris)):
        raise ValueError('Invalid client metadata')
    client = McpClient(id=secrets.token_urlsafe(32), name=name.strip(),
                       redirect_uris=json.dumps(sorted(set(redirect_uris))))
    db.add(client)
    db.flush()
    return client


def redirect_registered(client, redirect_uri):
    return bool(client and valid_redirect(redirect_uri) and redirect_uri in json.loads(client.redirect_uris))
