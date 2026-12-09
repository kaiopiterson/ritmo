"""Account-scoped building blocks for MCP tools; not exposed as HTTP routes.

The caller must authenticate and authorize the account before invoking these
functions. They cannot issue tokens or confirm a proposal.
"""
from fastapi import HTTPException
from sqlmodel import select

from . import assistant_registration
from .models import Idea, Project, Routine, Task


def list_routines(db, user):
    rows = db.exec(select(Routine).where(Routine.user_id == user.id).order_by(Routine.name).limit(100)).all()
    return [{'id': row.id, 'name': row.name, 'description': row.description} for row in rows]


def list_ideas(db, user):
    rows = db.exec(select(Idea).where(Idea.user_id == user.id, Idea.status == 'saved')
                   .order_by(Idea.created_at.desc()).limit(100)).all()
    return [{'id': row.id, 'title': row.title, 'description': row.description} for row in rows]


def list_projects(db, user):
    rows = db.exec(select(Project).where(Project.user_id == user.id).order_by(Project.created_at.desc()).limit(100)).all()
    return [{'id': row.id, 'name': row.name, 'outcome': row.outcome,
             'starts_on': row.starts_on.isoformat(), 'due_on': row.due_on.isoformat()} for row in rows]


def list_tasks(db, user):
    rows = db.exec(select(Task).where(Task.user_id == user.id, Task.status == 'pending')
                   .order_by(Task.created_at.desc()).limit(100)).all()
    return [{'id': row.id, 'title': row.title, 'minutes': row.minutes,
             'scheduled_at': row.scheduled_at, 'routine_id': row.routine_id} for row in rows]


def propose_registration(db, user, draft):
    """Save a proposal for the person to review in the existing Ritmo UI."""
    validated = assistant_registration.RegistrationDraft.model_validate(draft)
    if assistant_registration.pending(db, user, surface='overview'):
        raise HTTPException(409, 'Há uma proposta aguardando revisão no Ritmo. Revise-a antes de enviar outra.')
    proposal = assistant_registration.prepare(db, user, validated, surface='overview')
    db.commit()
    return {'id': proposal['id'], 'expires': proposal['expires'], 'draft': proposal['draft'],
            'message': 'Abra o Ritmo para revisar e confirmar. Nenhuma rotina ou atividade foi criada ainda.'}
