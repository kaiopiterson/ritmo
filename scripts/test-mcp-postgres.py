"""Concurrent single-use OAuth code test against a disposable PostgreSQL."""
import os
import threading
from concurrent.futures import ThreadPoolExecutor

from sqlmodel import SQLModel, Session, create_engine
from app import models  # noqa: F401 -- load the user table
from app.mcp_authorization import create_code, exchange_code
from app.mcp_clients import McpClient  # noqa: F401
from app.mcp_consent import McpConsent  # noqa: F401
from app.mcp_tokens import McpRefreshToken, McpToken  # noqa: F401
from app.models import User

engine = create_engine(os.environ['DATABASE_URL'])
SQLModel.metadata.create_all(engine)
verifier = 'dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'
challenge = 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM'
redirect = 'https://chatgpt.com/connector_platform_oauth_redirect'
audience = 'https://mcp.cortexlab.software/mcp'
with Session(engine) as db:
    user = User(email='isolated@example.invalid', name='QA', password='hash')
    db.add(user); db.flush()
    code = create_code(db, user.id, 'test-client', redirect, audience, ['ritmo:read'], challenge)
    db.commit()

barrier = threading.Barrier(2)


def redeem():
    with Session(engine) as db:
        barrier.wait(timeout=10)
        result = exchange_code(db, code, 'test-client', redirect, audience, verifier)
        db.commit()
        return result is not None


with ThreadPoolExecutor(max_workers=2) as executor:
    results = list(executor.map(lambda _: redeem(), range(2)))
assert sorted(results) == [False, True], results
print('PostgreSQL: concurrent OAuth code exchange succeeded exactly once.')
engine.dispose()
