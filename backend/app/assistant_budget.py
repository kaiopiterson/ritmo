"""Atomic, persistent quotas for one centrally managed provider credential."""
import os
import time
from fastapi import HTTPException
from sqlalchemy import delete
from sqlmodel import Session
from .models import AssistantBudget


def reserve(engine, user_id):
    now = time.time()
    dimensions = [
        ('global-minute', 60, int(os.getenv('AI_GLOBAL_RPM', '20'))),
        ('global-day', 86400, int(os.getenv('AI_GLOBAL_RPD', '800'))),
        ('user-minute:' + user_id, 60, int(os.getenv('AI_USER_RPM', '5'))),
        ('user-day:' + user_id, 86400, int(os.getenv('AI_USER_RPD', '50'))),
    ]
    if engine.dialect.name == 'postgresql':
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    # Separate committed reservation: failed upstream calls also consume budget.
    with Session(engine) as db:
        db.execute(delete(AssistantBudget).where(AssistantBudget.expires < now - 86400))
        for name, seconds, limit in dimensions:
            bucket = int(now // seconds)
            statement = insert(AssistantBudget).values(id=f'{name}:{bucket}', used=1, expires=(bucket + 1) * seconds)
            statement = statement.on_conflict_do_update(
                index_elements=['id'], set_={'used': AssistantBudget.used + 1},
                where=AssistantBudget.used < limit,
            ).returning(AssistantBudget.used)
            if limit < 1 or db.execute(statement).scalar_one_or_none() is None:
                raise HTTPException(429, 'O limite de uso da IA do Ritmo foi atingido. Tente novamente mais tarde; suas tarefas foram preservadas.', headers={'X-Ritmo-AI-Error': 'ritmo_shared_limit', 'Retry-After': str(max(1, int((bucket + 1) * seconds - now)))})
        db.commit()
