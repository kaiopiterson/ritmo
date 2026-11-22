from copy import deepcopy
import pytest
from sqlmodel import Session,create_engine,select
from sqlalchemy import text
from app import ai,main
from app.models import AssistantMessage,TaskProject
from app.migrations import migrate
from test_app import client,signup,task
from test_projects import project
from test_assistant_registration import DRAFT


@pytest.mark.parametrize('surface',['ideas','categories','history'])
def test_exploration_never_prepares_registration_even_if_model_returns_one(client,monkeypatch,surface):
    signup(client)
    captured=[]
    def respond(self,message,context,history):
        captured.append((context,history));return ai.AssistantReply(reply='Vamos explorar.',registration=deepcopy(DRAFT))
    monkeypatch.setattr(ai.LocalProvider,'respond',respond)
    assert client.post('/assistant',json={'message':'Pense comigo','surface':surface}).status_code==200
    state=client.get('/state').json()
    assert state['assistant_registrations']=={} and state['tasks']==[] and state['routines']==[]
    assert captured[0][0]['ui']['surface']==surface
    assert captured[0][0]['assistant_mode']=='exploration_only'


def test_ideas_context_excludes_saved_ideas_other_areas_and_their_history(client,monkeypatch):
    signup(client);task(client,'PRIVATE TASK')
    from uuid import uuid4
    client.post('/ideas',json={'title':'PRIVATE IDEA','description':'PRIVATE NOTES','request_id':str(uuid4())})
    calls=[]
    monkeypatch.setattr(ai.LocalProvider,'respond',lambda self,msg,ctx,hist:(calls.append((ctx,hist)) or ai.AssistantReply(reply='Uma pergunta.')))
    client.post('/assistant',json={'message':'PRIVATE OVERVIEW','surface':'overview'})
    client.post('/assistant',json={'message':'Explorar uma possibilidade','surface':'ideas'})
    assert calls[-1][1]==[]
    assert 'PRIVATE' not in str(calls[-1])
    client.post('/assistant',json={'message':'Outra possibilidade','surface':'ideas'})
    assert len(calls[-1][1])==2
    state=client.get('/state').json()
    assert len(state['assistant_threads']['ideas'])==4 and len(state['assistant_messages'])==2


def test_selected_project_has_separate_context_history_and_confirmed_link(client,monkeypatch):
    signup(client);a=project(client,'Projeto A');b=project(client,'Projeto B')
    calls=[]
    def respond(self,msg,ctx,hist):
        calls.append((ctx,hist));return ai.AssistantReply(reply='Próxima ação.',registration={'routine_name':None,'routine_id':None,'activities':[{'title':'Preparar rascunho'}]})
    monkeypatch.setattr(ai.LocalProvider,'respond',respond)
    response=client.post('/assistant',json={'message':'Retomar A','surface':'projects','project_id':a}).json()
    assert [p['id'] for p in calls[-1][0]['projects']]==[a]
    pending=response['registration'];assert pending['project']['id']==a
    client.post('/assistant',json={'message':'Retomar B','surface':'projects','project_id':b})
    assert calls[-1][1]==[]
    assert len(client.get('/state').json()['assistant_registrations'])==2
    assert client.post('/assistant/registrations/'+pending['id']+'/confirm',json=pending['draft']).status_code==200
    state=client.get('/state').json()
    assert state['task_projects'][0]['project_id']==a
    assert state['assistant_threads']['projects:'+a][-1]['content'].startswith('Registro confirmado')


def test_selected_routine_filters_by_id_and_intent_is_explicit(client,monkeypatch):
    signup(client);a=client.post('/routines',json={'name':'A'}).json();b=client.post('/routines',json={'name':'B'}).json()
    task(client,'Da A',routine_id=a['id']);task(client,'Da B',routine_id=b['id'])
    calls=[]
    monkeypatch.setattr(ai.LocalProvider,'respond',lambda self,msg,ctx,hist:(calls.append(ctx) or ai.AssistantReply(reply='Simplificar.')))
    response=client.post('/assistant',json={'message':'Simplificar','surface':'routines','routine_id':a['id'],'intent':'primary_suggestion'})
    assert response.status_code==200
    assert [t['title'] for t in calls[0]['tasks']]==['Da A']
    assert calls[0]['ui']['intent']=='primary_suggestion'


def test_unknown_foreign_and_couple_context_cannot_reach_provider(client,monkeypatch):
    signup(client);foreign=project(client);client.post('/auth/logout',json={});signup(client,'b@example.com')
    monkeypatch.setattr(ai.LocalProvider,'respond',lambda *args:pytest.fail('Provider should not be called'))
    assert client.post('/assistant',json={'message':'x','surface':'projects','project_id':foreign}).status_code==404
    assert client.get('/assistant/context?surface=projects&project_id='+foreign).status_code==404
    assert client.post('/assistant',json={'message':'x','surface':'unknown'}).status_code==422
    assert client.post('/assistant',json={'message':'x','surface':'conversations'}).status_code==409
    assert client.get('/assistant/context?surface=conversations').status_code==409


def test_legacy_messages_migrate_to_overview_without_altering_text(tmp_path):
    engine=create_engine('sqlite:///'+str(tmp_path/'legacy-message.db'))
    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE user (id VARCHAR PRIMARY KEY,email VARCHAR,name VARCHAR,password VARCHAR,revision INTEGER)'))
        connection.execute(text("INSERT INTO user VALUES ('u','a@example.invalid','Ana','hash',0)"))
        connection.execute(text('CREATE TABLE assistantmessage (id VARCHAR PRIMARY KEY,user_id VARCHAR,role VARCHAR,content VARCHAR,created_at FLOAT)'))
        connection.execute(text("INSERT INTO assistantmessage VALUES ('m','u','user','Preservar exatamente',123)"))
    migrate(engine);migrate(engine)
    with Session(engine) as db:
        row=db.get(AssistantMessage,'m');assert row.content=='Preservar exatamente' and row.created_at==123 and row.surface=='overview'
