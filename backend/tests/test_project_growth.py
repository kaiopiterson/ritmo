from uuid import uuid4
import pytest
from sqlmodel import Session, select
from app import main
from app.models import Idea, Milestone, ProjectEntry, Project, SchemaMigration
from app.migrations import migrate
from test_app import client, signup, task
from test_projects import project, state_project


def idea(c, title='IDEIA-PRIVADA', description='ANOTACAO-PRIVADA'):
    body={'request_id':str(uuid4()),'title':title,'description':description}
    response=c.post('/ideas',json=body)
    assert response.status_code==200,response.text
    return response.json()['id'],body


def milestone(c, identifier, title='Primeiro capítulo'):
    p=state_project(c,identifier)
    body={'request_id':str(uuid4()),'expected_project_version':p['version'],'title':title,'criterion':'Arquivo revisado e salvo na pasta final'}
    response=c.post(f'/projects/{identifier}/milestones',json=body)
    assert response.status_code==200,response.text
    return response.json()['id'],body


def change(c,identifier,milestone_id,**values):
    p=state_project(c,identifier)
    m=next(m for m in p['milestones'] if m['id']==milestone_id)
    return c.put(f'/milestones/{milestone_id}',json={'expected_version':m['version'],'expected_project_version':p['version'],**values})


def test_ideas_have_no_commitment_and_are_excluded_from_ai(client):
    signup(client)
    identifier,body=idea(client)
    assert client.post('/ideas',json=body).json()['id']==identifier
    state=client.get('/state').json()
    assert len(state['ideas'])==1 and state['ideas'][0]['status']=='saved'
    assert state['tasks']==[] and state['projects']==[] and state['timer']['phase']=='idle'
    assert 'IDEIA-PRIVADA' not in client.get('/assistant/context').text
    edit={'title':'Ainda é possibilidade','description':'ANOTACAO-PRIVADA','status':'archived','expected_version':0}
    assert client.put('/ideas/'+identifier,json=edit).status_code==200
    assert client.put('/ideas/'+identifier,json=edit).status_code==409
    edit['status']='saved';edit['expected_version']=1
    assert client.put('/ideas/'+identifier,json=edit).status_code==200
    assert client.get('/state').json()['ideas'][0]['status']=='saved'


def test_promotion_is_explicit_atomic_and_does_not_create_tasks(client):
    signup(client)
    identifier,_=idea(client)
    body={'expected_version':0,'project':{'name':'Projeto assumido','outcome':'Entregar rascunho','starts_on':'2026-11-19','due_on':'2026-11-01'}}
    assert client.post('/ideas/'+identifier+'/promote',json=body).status_code==400
    assert client.get('/state').json()['ideas'][0]['status']=='saved'
    body['project']['due_on']='2027-02-16'
    response=client.post('/ideas/'+identifier+'/promote',json=body)
    assert response.status_code==200,response.text
    assert client.post('/ideas/'+identifier+'/promote',json=body).status_code==409
    state=client.get('/state').json()
    assert len(state['projects'])==1 and state['tasks']==[] and not state['timer']['running']
    assert state['ideas'][0]['project_id']==response.json()['id']
    assert state['ideas'][0]['description']=='ANOTACAO-PRIVADA'
    assert state['projects'][0]['entries'][0]['kind']=='project'


def test_equal_weight_progress_and_scope_changes_have_history(client):
    signup(client)
    identifier=project(client)
    assert state_project(client,identifier)['delivery_percent'] is None
    first,_=milestone(client,identifier,'Um')
    second,_=milestone(client,identifier,'Dois')
    assert state_project(client,identifier)['delivery_percent']==0
    assert change(client,identifier,first,done=True).status_code==200
    assert state_project(client,identifier)['delivery_percent']==50
    assert change(client,identifier,second,archived=True).status_code==200
    p=state_project(client,identifier)
    assert p['delivery_percent']==100 and p['milestones_total']==1
    assert change(client,identifier,second,archived=False).status_code==200
    assert state_project(client,identifier)['delivery_percent']==50
    assert change(client,identifier,first,done=False).status_code==200
    p=state_project(client,identifier)
    assert p['delivery_percent']==0 and p['focus_seconds']==0
    history=' '.join(e['content'] for e in p['entries'])
    assert '50%' in history and '100%' in history and 'Retirado do cálculo' in history and 'Restaurado' in history
    assert client.get('/state').json()['timer']['phase']=='idle'


def test_all_archived_is_undefined_not_100_percent(client):
    signup(client)
    identifier=project(client)
    item,_=milestone(client,identifier)
    change(client,identifier,item,done=True)
    change(client,identifier,item,archived=True)
    p=state_project(client,identifier)
    assert p['delivery_percent'] is None and p['milestones_total']==0
    assert len(p['milestones'])==1 and p['milestones'][0]['done'] is True
    assert change(client,identifier,item,done=False).status_code==400


def test_milestone_retry_and_stale_versions_do_not_duplicate_events(client):
    signup(client)
    identifier=project(client)
    item,body=milestone(client,identifier)
    assert client.post(f'/projects/{identifier}/milestones',json=body).status_code==200
    p=state_project(client,identifier)
    assert len(p['milestones'])==1 and len(p['entries'])==1
    payload={'expected_version':0,'expected_project_version':p['version'],'done':True}
    assert client.put('/milestones/'+item,json=payload).status_code==200
    assert client.put('/milestones/'+item,json=payload).status_code==409
    assert len(state_project(client,identifier)['entries'])==2
    assert change(client,identifier,item,criterion='Outro critério').status_code==400
    assert change(client,identifier,item,done=False).status_code==200
    assert change(client,identifier,item,criterion='Outro critério').status_code==200


def test_manual_progress_is_private_idempotent_and_does_not_change_delivery_or_time(client):
    signup(client)
    identifier=project(client)
    milestone(client,identifier)
    before=client.get('/state').json()
    body={'request_id':str(uuid4()),'kind':'decision','content':'DECISAO-PRIVADA: defini o tema'}
    first=client.post(f'/projects/{identifier}/entries',json=body)
    assert first.status_code==200
    assert client.post(f'/projects/{identifier}/entries',json=body).json()==first.json()
    body['content']='Mudança com o mesmo pedido'
    assert client.post(f'/projects/{identifier}/entries',json=body).status_code==409
    after=client.get('/state').json()
    assert after['timer']==before['timer'] and after['logs']==before['logs']
    assert after['projects'][0]['delivery_percent']==before['projects'][0]['delivery_percent']==0
    assert len([e for e in after['projects'][0]['entries'] if e['kind']=='decision'])==1
    assert 'DECISAO-PRIVADA' not in client.get('/assistant/context').text
    assert client.get('/assistant/context').json()['projects'][0]['milestones_total']==1


def test_growth_records_are_isolated_between_accounts(client):
    signup(client)
    identifier=project(client)
    idea_id,_=idea(client)
    item,_=milestone(client,identifier)
    client.post('/auth/logout',json={})
    signup(client,'another@example.com')
    state=client.get('/state').json()
    assert state['ideas']==[] and state['projects']==[]
    assert client.put('/ideas/'+idea_id,json={'title':'x','description':'','status':'archived','expected_version':0}).status_code==404
    assert client.put('/milestones/'+item,json={'done':True,'expected_version':0,'expected_project_version':0}).status_code==404
    assert client.get(f'/projects/{identifier}/entries').status_code==404
    assert client.post(f'/projects/{identifier}/entries',json={'request_id':str(uuid4()),'kind':'note','content':'x'}).status_code==404
    assert client.post(f'/projects/{identifier}/milestones',json={'request_id':str(uuid4()),'title':'x','criterion':'x','expected_project_version':0}).status_code==404


def test_history_is_paginated_without_losing_records(client):
    signup(client)
    identifier=project(client)
    for i in range(23):
        assert client.post(f'/projects/{identifier}/entries',json={'request_id':str(uuid4()),'kind':'action','content':f'Avanço {i}'}).status_code==200
    first=client.get(f'/projects/{identifier}/entries').json()
    second=client.get(f'/projects/{identifier}/entries?offset=20').json()
    assert len(first['entries'])==20 and first['has_more']
    assert len(second['entries'])==3 and not second['has_more']
    assert len({e['id'] for e in first['entries']+second['entries']})==23
    assert len(state_project(client,identifier)['entries'])==20
    assert client.get(f'/projects/{identifier}/entries?offset=-1').status_code==400


def test_v2_migration_preserves_existing_projects_and_snapshots(client):
    signup(client)
    identifier=project(client)
    item=task(client)
    with Session(main.engine) as db:
        before=db.get(Project,identifier).model_dump()
    migrate(main.engine)
    migrate(main.engine)
    with Session(main.engine) as db:
        assert db.get(Project,identifier).model_dump()==before
        assert {r.version for r in db.exec(select(SchemaMigration)).all()}=={1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16}
    assert client.get('/state').json()['tasks'][0]['id']==item['id']


def test_delivery_rounding_matches_scope_preview():
    from types import SimpleNamespace
    from app.projects import delivery_progress
    milestones=[SimpleNamespace(done=index==0,archived=False) for index in range(8)]
    assert delivery_progress(milestones)['delivery_percent']==13
