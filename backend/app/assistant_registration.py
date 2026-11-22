"""Account-owned registration drafts. Model output never writes tasks directly."""
import json
import time
from datetime import datetime
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlmodel import select
from .models import Proposal, Routine, Task,Project,TaskProject


class ActivityDraft(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: str = Field(min_length=1, max_length=160)
    minutes: int = Field(default=30, ge=1, le=240, strict=True)
    break_minutes: int = Field(default=5, ge=5, le=60, strict=True)
    priority: int = Field(default=2, ge=1, le=3, strict=True)
    scheduled_for: str | None = Field(default=None, max_length=40)

    @field_validator('title')
    @classmethod
    def title_valid(cls, value):
        if not value.strip(): raise ValueError('Informe um título')
        return value.strip()

    @field_validator('scheduled_for')
    @classmethod
    def schedule_valid(cls, value):
        if value is not None:
            try:
                parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
                if parsed.utcoffset() is None or not 0 <= parsed.timestamp() <= 4102444800:
                    raise ValueError()
            except (ValueError, OverflowError):
                raise ValueError('Use uma data e hora com fuso explícito') from None
        return value


class RegistrationDraft(BaseModel):
    model_config = ConfigDict(extra='forbid')
    routine_name: str | None = Field(default=None, min_length=1, max_length=80)
    routine_id: str | None = Field(default=None, max_length=80)
    activities: list[ActivityDraft] = Field(default_factory=list, max_length=8)

    @field_validator('routine_name')
    @classmethod
    def name_valid(cls, value):
        if value is not None and not value.strip(): raise ValueError('Informe o nome da rotina')
        return value.strip() if value else None

    @model_validator(mode='after')
    def valid_draft(self):
        if self.routine_id and self.routine_name: raise ValueError('Escolha rotina existente ou nova')
        if not self.activities and not self.routine_name: raise ValueError('Proponha uma rotina ou atividade')
        names=[row.title.casefold() for row in self.activities]
        if len(names)!=len(set(names)): raise ValueError('Há atividades repetidas na proposta')
        return self


def public(proposal):
    content=json.loads(proposal.changes)
    if not isinstance(content,dict) or content.get('kind')!='assistant_registration': return None
    return {'id':proposal.id,'expires':proposal.expires,'summary':proposal.summary,'draft':content['draft'],
        'surface':content.get('surface','overview'),'project':content.get('project')}


def pending(db,user,surface='overview'):
    candidates=db.exec(select(Proposal).where(Proposal.user_id==user.id,Proposal.applied==False,
        Proposal.expires>time.time()).order_by(Proposal.expires.desc())).all()
    return next((value for row in candidates if (value:=public(row)) and value['surface']==surface),None)


def pending_all(db,user):
    result={}
    for row in db.exec(select(Proposal).where(Proposal.user_id==user.id,Proposal.applied==False,
            Proposal.expires>time.time()).order_by(Proposal.expires.desc()).limit(50)).all():
        value=public(row)
        if value:result.setdefault(value['surface'],value)
    return result


def validate_refs(db,user,draft):
    if draft.routine_id:
        row=db.get(Routine,draft.routine_id)
        if not row or row.user_id!=user.id: raise HTTPException(404,'Rotina não encontrada nesta conta.')


def prepare(db,user,draft,surface='overview',project_id=None):
    validate_refs(db,user,draft)
    for old in db.exec(select(Proposal).where(Proposal.user_id==user.id,Proposal.applied==False)).all():
        value=public(old)
        if value and value['surface']==surface: db.delete(old)
    project=db.get(Project,project_id) if project_id else None
    if project and project.user_id!=user.id:raise HTTPException(404,'Projeto não encontrado.')
    proposal=Proposal(user_id=user.id,revision=user.revision,changes=json.dumps({
        'kind':'assistant_registration','draft':draft.model_dump(),'surface':surface,
        'project':{'id':project.id,'name':project.name,'version':project.version} if project else None},ensure_ascii=False),
        summary='Revisar registro sugerido pela IA',expires=time.time()+600)
    db.add(proposal);db.flush()
    return public(proposal)


def own_proposal(db,user,identifier):
    proposal=db.exec(select(Proposal).where(Proposal.id==identifier,Proposal.user_id==user.id)
        .with_for_update()).first()
    if not proposal or not public(proposal): raise HTTPException(404,'Proposta de registro não encontrada.')
    return proposal


def apply(db,user,identifier,draft,check_schedule):
    proposal=own_proposal(db,user,identifier)
    if proposal.applied or proposal.expires<=time.time(): raise HTTPException(409,'Proposta usada ou expirada. Peça uma nova sugestão.')
    if proposal.revision!=user.revision: raise HTTPException(409,'Sua agenda mudou. Peça uma nova proposta para revisar o estado atual.')
    validate_refs(db,user,draft)
    source=json.loads(proposal.changes)
    project=source.get('project')
    if project:
        current=db.get(Project,project['id'])
        if not current or current.user_id!=user.id:raise HTTPException(404,'Projeto não encontrado.')
        if current.version!=project['version']:raise HTTPException(409,'O projeto mudou. Prepare uma nova proposta para revisar.')
    links={row.task_id:row.project_id for row in db.exec(select(TaskProject).where(TaskProject.user_id==user.id)).all()} if project else {}
    routine=db.get(Routine,draft.routine_id) if draft.routine_id else None
    created_routine=False
    if draft.routine_name:
        routine=next((r for r in db.exec(select(Routine).where(Routine.user_id==user.id)).all()
            if r.name.strip().casefold()==draft.routine_name.casefold()),None)
        if routine is None:
            routine=Routine(user_id=user.id,name=draft.routine_name)
            db.add(routine);db.flush();created_routine=True
    existing=db.exec(select(Task).where(Task.user_id==user.id,Task.status=='pending')).all()
    routine_id=routine.id if routine else None
    created=[];reused=[]
    for row in draft.activities:
        scheduled=datetime.fromisoformat(row.scheduled_for.replace('Z','+00:00')).timestamp() if row.scheduled_for else None
        duplicate=next((task for task in existing if task.title.strip().casefold()==row.title.casefold()
            and task.routine_id==routine_id and task.scheduled_at==scheduled
            and (not project or links.get(task.id)==project['id'])),None)
        if duplicate:
            reused.append(duplicate.id);continue
        task=Task(user_id=user.id,title=row.title,minutes=row.minutes,break_minutes=row.break_minutes,
            priority=row.priority,scheduled_at=scheduled,routine_id=routine_id)
        db.add(task);created.append(task)
    db.flush()
    if project:
        for task in created:db.add(TaskProject(task_id=task.id,user_id=user.id,project_id=project['id']))
        if created:current.version+=1;db.add(current)
        db.flush()
    check_schedule(db,user,[])
    proposal.changes=json.dumps({'kind':'assistant_registration','draft':draft.model_dump(),'surface':source.get('surface','overview'),'project':project,
        'confirmed_at':time.time(),'result':{'created_task_ids':[row.id for row in created],
            'reused_task_ids':reused,'routine_id':routine_id}},ensure_ascii=False)
    proposal.applied=True
    user.revision+=1
    db.add(proposal);db.add(user)
    return {'ok':True,'surface':source.get('surface','overview'),'created_tasks':len(created),'reused_tasks':len(reused),
        'created_routine':created_routine,'routine_id':routine_id,
        'message':f'Registro confirmado: {len(created)} atividade(s) criada(s), {len(reused)} já existente(s).'+
            (' Rotina criada.' if created_routine else ' Rotina existente utilizada.' if routine else '')}
