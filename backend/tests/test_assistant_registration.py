import json,time
from copy import deepcopy
from types import SimpleNamespace
import pytest
from sqlmodel import Session,select
from app import ai,main
from app.models import Proposal,User
from test_app import client,signup,task
from test_conversation_access import identity,be

DRAFT={'routine_name':'Manhã possível','routine_id':None,'activities':[
    {'title':'Ler um capítulo','minutes':20,'break_minutes':5,'priority':2,'scheduled_for':None},
    {'title':'Alongar','minutes':10,'break_minutes':5,'priority':3,'scheduled_for':None}]}


def suggest(c,monkeypatch,draft=None):
    monkeypatch.setattr(ai.LocalProvider,'respond',lambda *args:ai.AssistantReply(
        reply='Preparei uma rotina para revisar.',registration=deepcopy(draft or DRAFT)))
    response=c.post('/assistant',json={'message':'Quero organizar minha manhã e registrar essas atividades.'})
    assert response.status_code==200,response.text
    return response.json()['registration']


def confirm(c,proposal,draft=None):
    return c.post('/assistant/registrations/'+proposal['id']+'/confirm',json=draft or proposal['draft'])


def test_chat_prepares_only_then_confirmation_creates_linked_tasks_and_routine(client,monkeypatch):
    signup(client);p=suggest(client,monkeypatch)
    before=client.get('/state').json()
    assert before['tasks']==[] and before['routines']==[]
    assert before['assistant_registration']['id']==p['id']
    assert not before['timer']['running']
    result=confirm(client,p)
    assert result.status_code==200 and result.json()['created_tasks']==2
    after=client.get('/state').json()
    assert len(after['routines'])==1 and len(after['tasks'])==2
    assert all(t['routine_id']==after['routines'][0]['id'] for t in after['tasks'])
    assert not after['timer']['running'] and after['assistant_registration'] is None
    assert confirm(client,p).status_code==409
    assert client.post('/proposals/'+p['id']+'/confirm',json={}).status_code==409


def test_review_can_edit_remove_and_choose_existing_routine(client,monkeypatch):
    signup(client);r=client.post('/routines',json={'name':'Estudo'}).json();p=suggest(client,monkeypatch)
    edited={**p['draft'],'routine_name':None,'routine_id':r['id'],'activities':[
        {**p['draft']['activities'][0],'title':'Revisar capítulo 1','minutes':15}]}
    assert confirm(client,p,edited).status_code==200
    state=client.get('/state').json()
    assert len(state['routines'])==1 and state['tasks'][0]['title']=='Revisar capítulo 1'
    assert state['tasks'][0]['minutes']==15
    with Session(main.engine) as db:
        saved=json.loads(db.get(Proposal,p['id']).changes)
        assert saved['draft']['activities'][0]['title']=='Revisar capítulo 1'
        assert saved['result']['created_task_ids']==[state['tasks'][0]['id']]


def test_repeat_suggestion_reuses_existing_pending_task_and_named_routine(client,monkeypatch):
    signup(client);p=suggest(client,monkeypatch);assert confirm(client,p).status_code==200
    p=suggest(client,monkeypatch);result=confirm(client,p).json()
    assert result['created_tasks']==0 and result['reused_tasks']==2 and not result['created_routine']
    assert len(client.get('/state').json()['tasks'])==2


def test_cancel_replacement_and_plain_yes_never_apply(client,monkeypatch):
    signup(client);first=suggest(client,monkeypatch);second=suggest(client,monkeypatch)
    assert confirm(client,first).status_code==404
    monkeypatch.setattr(ai.LocalProvider,'respond',lambda *args:ai.AssistantReply(reply='Use Confirmar registro.'))
    assert client.post('/assistant',json={'message':'Sim, confirmado'}).status_code==200
    assert client.get('/state').json()['tasks']==[]
    assert client.delete('/assistant/registrations/'+second['id']).status_code==200
    assert confirm(client,second).status_code==404
    assert client.get('/state').json()['routines']==[]


def test_clearing_chat_removes_unconfirmed_draft(client,monkeypatch):
    signup(client);p=suggest(client,monkeypatch)
    assert client.delete('/assistant/messages').status_code==200
    assert client.get('/state').json()['assistant_registration'] is None
    assert confirm(client,p).status_code==404


@pytest.mark.parametrize('expired',[True,False])
def test_stale_and_expired_proposal_cannot_create_anything(client,monkeypatch,expired):
    signup(client);p=suggest(client,monkeypatch)
    if expired:
        with Session(main.engine) as db:
            row=db.get(Proposal,p['id']);row.expires=time.time()-1;db.add(row);db.commit()
    else:task(client,'Outro compromisso')
    assert confirm(client,p).status_code==409
    state=client.get('/state').json()
    assert len(state['tasks'])==(0 if expired else 1) and state['routines']==[]


def test_scheduling_conflict_rolls_back_routine_and_all_tasks(client,monkeypatch):
    signup(client);when=time.time()+3600;task(client,'Já agendada',scheduled_at=when)
    from datetime import datetime,timezone
    draft=deepcopy(DRAFT);draft['activities'][0]['scheduled_for']=datetime.fromtimestamp(when,timezone.utc).isoformat()
    p=suggest(client,monkeypatch,draft);assert confirm(client,p).status_code==409
    state=client.get('/state').json();assert len(state['tasks'])==1 and state['routines']==[]
    with Session(main.engine) as db:assert not db.get(Proposal,p['id']).applied
    assert confirm(client,p,DRAFT).status_code==200


def test_other_account_cannot_read_confirm_cancel_or_link_foreign_routine(client,monkeypatch):
    owner=identity(client,'a@example.com');r=client.post('/routines',json={'name':'PRIVADA'}).json();p=suggest(client,monkeypatch)
    peer=identity(client,'b@example.com')
    assert client.get('/state').json()['assistant_registration'] is None
    assert confirm(client,p).status_code==404
    assert client.delete('/assistant/registrations/'+p['id']).status_code==404
    own=suggest(client,monkeypatch)
    assert confirm(client,own,{**DRAFT,'routine_name':None,'routine_id':r['id']}).status_code==404
    assert client.get('/state').json()['tasks']==[]


@pytest.mark.parametrize('change',[{'activities':[],'routine_name':None},
    {'activities':[{'title':' ','minutes':20}]}, {'activities':[{'title':'X','minutes':True}]},
    {'activities':[{'title':'X','scheduled_for':'2026-11-22T12:00:00'}]},
    {'activities':[{'title':'X','action':'delete'}]},
    {'activities':[{'title':'X'},{'title':'x'}]}])
def test_invalid_edited_drafts_do_not_write(client,monkeypatch,change):
    signup(client);p=suggest(client,monkeypatch)
    assert confirm(client,p,{**DRAFT,**change}).status_code==422
    assert client.get('/state').json()['tasks']==[]


def test_routine_without_activities_and_manual_proposal_cannot_cross_routes(client,monkeypatch):
    signup(client);p=suggest(client,monkeypatch,{'routine_name':'Só rotina','routine_id':None,'activities':[]})
    assert client.post('/proposals/'+p['id']+'/confirm',json={}).status_code==409
    assert confirm(client,p).status_code==200
    item=task(client);manual=client.post('/tasks/'+item['id']+'/proposal',json={'action':'start'}).json()
    assert confirm(client,manual,DRAFT).status_code==404
    assert not client.get('/state').json()['timer']['running']
