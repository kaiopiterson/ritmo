"""Account-scoped building blocks for MCP tools; not exposed as HTTP routes.

The caller must authenticate and authorize the account before invoking these
functions. They cannot issue tokens or confirm a proposal.
"""
from fastapi import HTTPException
from datetime import date
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlmodel import select

from . import assistant_registration
from .models import Idea, Project, Routine, Task


class IdeaInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    request_id: UUID
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default='', max_length=1500)

    @field_validator('title')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('Dê um nome à ideia')
        return value.strip()


class ProjectInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    request_id: UUID
    name: str = Field(min_length=1, max_length=120)
    outcome: str = Field(min_length=1, max_length=1500)
    starts_on: date
    due_on: date
    timezone: str = Field(default='America/Sao_Paulo', max_length=80)

    @field_validator('name', 'outcome')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('Preencha nome e resultado')
        return value.strip()

    @field_validator('timezone')
    @classmethod
    def valid_zone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError('Fuso inválido') from None
        return value

    @model_validator(mode='after')
    def valid_dates(self):
        if self.due_on < self.starts_on:
            raise ValueError('Prazo anterior ao início')
        return self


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


def save_idea(db, user, args):
    value = IdeaInput.model_validate(args)
    identifier = str(value.request_id)
    item = db.get(Idea, identifier)
    if item:
        if item.user_id != user.id or item.title != value.title or item.description != value.description:
            raise HTTPException(409, 'Este pedido já foi utilizado com outros dados.')
        return {'id': item.id, 'replayed': True}
    item = Idea(id=identifier, user_id=user.id, title=value.title, description=value.description)
    db.add(item)
    db.commit()
    return {'id': item.id, 'replayed': False}


def create_project(db, user, args):
    value = ProjectInput.model_validate(args)
    identifier = str(value.request_id)
    values = value.model_dump(exclude={'request_id'})
    existing = db.get(Project, identifier)
    if existing:
        if existing.user_id != user.id or any(getattr(existing, key) != val for key, val in values.items()):
            raise HTTPException(409, 'Este pedido já foi utilizado com outros dados.')
        return {'id': existing.id, 'replayed': True}
    item = Project(id=identifier, user_id=user.id, **values)
    user.revision += 1
    db.add(item)
    db.add(user)
    db.commit()
    return {'id': item.id, 'replayed': False}
