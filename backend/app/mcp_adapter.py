"""Account-scoped building blocks for authenticated MCP tools."""
import json
import time
from fastapi import HTTPException
from datetime import date
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlmodel import select

from . import assistant_registration
from .models import Idea, Project, Proposal, Routine, Task, Timer


class ProposalConfirmation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    proposal_id: UUID


class TaskEdit(BaseModel):
    model_config = ConfigDict(extra='forbid')
    task_id: str = Field(min_length=1, max_length=80)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    minutes: int | None = Field(default=None, ge=1, le=240, strict=True)
    break_minutes: int | None = Field(default=None, ge=5, le=60, strict=True)
    priority: int | None = Field(default=None, ge=1, le=3, strict=True)
    scheduled_at: float | None = Field(default=None, ge=0, le=4102444800)

    @model_validator(mode='after')
    def valid_changes(self):
        fields = self.model_fields_set - {'task_id'}
        if not fields or any(getattr(self, key) is None for key in fields - {'scheduled_at'}):
            raise ValueError('Informe alterações válidas')
        if self.title is not None:
            self.title = self.title.strip()
            if not self.title:
                raise ValueError('Informe um título')
        return self


class RoutineEdit(BaseModel):
    model_config = ConfigDict(extra='forbid')
    routine_id: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=80)

    @field_validator('name')
    @classmethod
    def valid_name(cls, value):
        if not value.strip():
            raise ValueError('Informe o nome da rotina')
        return value.strip()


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
    return [{'id': row.id, 'title': row.title, 'minutes': row.minutes, 'break_minutes': row.break_minutes,
             'priority': row.priority, 'scheduled_at': row.scheduled_at, 'routine_id': row.routine_id} for row in rows]


def propose_registration(db, user, draft):
    """Save a proposal for the person to review in the existing Ritmo UI."""
    validated = assistant_registration.RegistrationDraft.model_validate(draft)
    if assistant_registration.pending(db, user, surface='overview'):
        raise HTTPException(409, 'Há uma proposta aguardando revisão no Ritmo. Revise-a antes de enviar outra.')
    proposal = assistant_registration.prepare(db, user, validated, surface='overview')
    db.commit()
    return {'id': proposal['id'], 'expires': proposal['expires'], 'draft': proposal['draft'],
            'message': 'Revise e peça explicitamente a confirmação no chat ou confirme no Ritmo. Nada foi criado ainda.'}


def propose_task_edit(db, user, args, check_schedule):
    value = TaskEdit.model_validate(args)
    task = db.get(Task, value.task_id)
    if not task or task.user_id != user.id or task.status != 'pending':
        raise HTTPException(404, 'Atividade pendente não encontrada nesta conta.')
    timer = db.get(Timer, user.id)
    if timer and timer.task_id == task.id and timer.phase != 'idle':
        raise HTTPException(409, 'Encerre o timer antes de editar esta atividade.')
    changes = value.model_dump(exclude={'task_id'}, exclude_unset=True)
    check_schedule(db, user, [{'action': 'edit', 'task_id': task.id, 'values': changes}])
    before = {key: getattr(task, key) for key in changes}
    proposal = Proposal(user_id=user.id, revision=user.revision, expires=time.time() + 600,
                        summary='Revisar edição de atividade', changes=json.dumps({
                            'kind': 'mcp_task_edit', 'task_id': task.id, 'title': task.title,
                            'before': before, 'values': changes}, ensure_ascii=False))
    db.add(proposal)
    db.commit()
    return {'id': proposal.id, 'expires': proposal.expires, 'task_id': task.id,
            'title': task.title, 'antes': before, 'depois': changes,
            'message': 'Nenhuma alteração foi aplicada. Peça confirmação explícita no chat.'}


def propose_routine_edit(db, user, args):
    value = RoutineEdit.model_validate(args)
    routine = db.get(Routine, value.routine_id)
    if not routine or routine.user_id != user.id:
        raise HTTPException(404, 'Rotina não encontrada nesta conta.')
    content = {'kind': 'mcp_routine_edit', 'routine_id': routine.id,
               'before': {'name': routine.name}, 'values': {'name': value.name}}
    proposal = Proposal(user_id=user.id, revision=user.revision, expires=time.time() + 600,
                        summary='Revisar edição de rotina', changes=json.dumps(content, ensure_ascii=False))
    db.add(proposal)
    db.commit()
    return {'id': proposal.id, 'expires': proposal.expires, 'routine_id': routine.id,
            'antes': content['before'], 'depois': content['values'],
            'message': 'Nenhuma alteração foi aplicada. Peça confirmação explícita no chat.'}


def confirm_proposal(db, user, args, check_schedule):
    identifier = str(ProposalConfirmation.model_validate(args).proposal_id)
    proposal = db.exec(select(Proposal).where(Proposal.id == identifier, Proposal.user_id == user.id)
                       .with_for_update()).first()
    if not proposal:
        raise HTTPException(404, 'Proposta não encontrada nesta conta.')
    content = json.loads(proposal.changes)
    if not isinstance(content, dict) or content.get('kind') not in ('assistant_registration', 'mcp_task_edit', 'mcp_routine_edit'):
        raise HTTPException(409, 'Tipo de proposta não permitido pelo conector.')
    if proposal.applied:
        return {'ok': True, 'replayed': True, 'result': content.get('result')}
    if proposal.expires <= time.time() or proposal.revision != user.revision:
        raise HTTPException(409, 'Proposta expirada ou agenda alterada. Prepare uma nova proposta.')
    if content['kind'] == 'assistant_registration':
        draft = assistant_registration.RegistrationDraft.model_validate(content['draft'])
        result = assistant_registration.apply(db, user, identifier, draft, check_schedule)
    elif content['kind'] == 'mcp_task_edit':
        task = db.get(Task, content['task_id'])
        if not task or task.user_id != user.id or task.status != 'pending':
            raise HTTPException(404, 'Atividade pendente não encontrada nesta conta.')
        timer = db.get(Timer, user.id)
        if timer and timer.task_id == task.id and timer.phase != 'idle':
            raise HTTPException(409, 'Encerre o timer antes de editar esta atividade.')
        values = content['values']
        check_schedule(db, user, [{'action': 'edit', 'task_id': task.id, 'values': values}])
        task.sqlmodel_update(values)
        db.add(task)
        result = {'ok': True, 'task_id': task.id, 'updated': values}
        content['result'] = result
        proposal.changes = json.dumps(content, ensure_ascii=False)
        proposal.applied = True
        user.revision += 1
        db.add(proposal)
        db.add(user)
    else:
        routine = db.get(Routine, content['routine_id'])
        if not routine or routine.user_id != user.id:
            raise HTTPException(404, 'Rotina não encontrada nesta conta.')
        routine.name = content['values']['name']
        db.add(routine)
        result = {'ok': True, 'routine_id': routine.id, 'updated': content['values']}
        content['result'] = result
        proposal.changes = json.dumps(content, ensure_ascii=False)
        proposal.applied = True
        user.revision += 1
        db.add(proposal)
        db.add(user)
    db.commit()
    return {'ok': True, 'replayed': False, 'result': result}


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
