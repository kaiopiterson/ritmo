from uuid import uuid4
import pytest
from app import main
from test_app import client, signup, task, propose, confirm


def conversation(c, **values):
    body={'request_id':str(uuid4()),'participant_a':'Pessoa A privada','participant_b':'Pessoa B privada','topic':'ASSUNTO-PRIVADO','minutes_a':1,'minutes_b':2,**values}
    response=c.post('/conversations',json=body)
    assert response.status_code==200,response.text
    return response.json()['id'],body


def session(c, identifier):
    return next(item for item in c.get('/state').json()['conversations'] if item['id']==identifier)


def control(c, identifier, action, version=None):
    version=session(c,identifier)['version'] if version is None else version
    return c.post(f'/conversations/{identifier}/control',json={'action':action,'expected_version':version})


def advance(monkeypatch, seconds):
    now=main.time.time()
    monkeypatch.setattr(main.time,'time',lambda:now+seconds)


def test_preparation_is_idempotent_and_does_not_start_or_record(client):
    signup(client)
    identifier,body=conversation(client,minutes_a=15,minutes_b=15)
    assert client.post('/conversations',json=body).json()['id']==identifier
    state=client.get('/state').json()
    assert len(state['conversations'])==1
    item=state['conversations'][0]
    assert item['status']=='draft' and item['turns']==[] and item['capture_mode']=='none'
    assert item['minutes_a']==item['minutes_b']==15
    assert state['timer']['phase']=='idle' and state['logs']==[]
    body['topic']='Outro assunto'
    assert client.post('/conversations',json=body).status_code==409


def test_participant_and_duration_validation(client):
    signup(client)
    body={'request_id':str(uuid4()),'participant_a':' Ana ','participant_b':'ana','topic':'Assunto'}
    assert client.post('/conversations',json=body).status_code==400
    body['participant_b']='Bruno';body['minutes_a']=0
    assert client.post('/conversations',json=body).status_code==422
    body['minutes_a']=15;body['minutes_b']=61
    assert client.post('/conversations',json=body).status_code==422
    body['minutes_b']=15;body['topic']=' '
    assert client.post('/conversations',json=body).status_code==422


def test_start_explicitly_uses_selected_person_and_is_single_use(client,monkeypatch):
    signup(client)
    identifier,_=conversation(client,first_speaker=1)
    advance(monkeypatch,0)
    assert control(client,identifier,'start').status_code==200
    item=session(client,identifier)
    assert item['speaker']==1 and item['turn_number']==1
    assert item['remaining_seconds']==120 and item['turns'][0]['planned_seconds']==120
    assert control(client,identifier,'start',0).status_code==409
    assert len(session(client,identifier)['turns'])==1
    assert client.get('/state').json()['logs']==[]


def test_expiry_after_closed_day_waits_for_click_and_never_adds_extra_time(client,monkeypatch):
    signup(client)
    identifier,_=conversation(client)
    advance(monkeypatch,0)
    control(client,identifier,'start')
    advance(monkeypatch,86400)
    for _ in range(3):
        item=session(client,identifier)
        assert item['status']=='awaiting_switch' and item['turn_number']==1 and item['speaker']==0
        assert item['remaining_seconds']==0 and len(item['turns'])==1
        assert item['turns'][0]['elapsed_seconds']==60 and item['completed_a_seconds']==60
    assert control(client,identifier,'switch',item['version']).status_code==200
    next_item=session(client,identifier)
    assert next_item['speaker']==1 and next_item['remaining_seconds']==120 and next_item['turn_number']==2
    assert control(client,identifier,'switch',item['version']).status_code==409
    assert session(client,identifier)['turns_total']==2


def test_pause_resume_excludes_paused_time_and_early_finish_preserves_actual_time(client,monkeypatch):
    signup(client)
    identifier,_=conversation(client)
    advance(monkeypatch,0)
    control(client,identifier,'start')
    advance(monkeypatch,25)
    assert control(client,identifier,'pause').status_code==200
    item=session(client,identifier)
    assert item['status']=='paused' and item['remaining_seconds']==35
    advance(monkeypatch,86400)
    assert session(client,identifier)['remaining_seconds']==35
    assert control(client,identifier,'resume').status_code==200
    advance(monkeypatch,10)
    assert control(client,identifier,'finish_turn').status_code==200
    item=session(client,identifier)
    assert item['status']=='awaiting_switch' and item['remaining_seconds']==0
    assert item['turns'][0]['elapsed_seconds']==35 and item['completed_a_seconds']==35
    assert control(client,identifier,'end').status_code==200
    assert session(client,identifier)['status']=='ended'
    assert session(client,identifier)['turns_total']==1


def test_stale_version_and_invalid_actions_do_not_advance_turns(client):
    signup(client)
    identifier,_=conversation(client)
    assert control(client,identifier,'switch').status_code==409
    assert control(client,identifier,'resume').status_code==409
    control(client,identifier,'start')
    old=session(client,identifier)['version']
    control(client,identifier,'pause')
    assert control(client,identifier,'resume',old).status_code==409
    assert session(client,identifier)['status']=='paused'
    assert session(client,identifier)['turns_total']==1


def test_cannot_run_two_conversations_including_awaiting_switch(client):
    signup(client)
    a,_=conversation(client)
    b,_=conversation(client,topic='Segunda conversa')
    control(client,a,'start')
    assert control(client,b,'start').status_code==409
    control(client,a,'finish_turn')
    assert control(client,b,'start').status_code==409
    control(client,a,'end')
    assert control(client,b,'start').status_code==200


def test_focus_and_conversation_do_not_interrupt_or_count_each_other(client,monkeypatch):
    signup(client)
    item=task(client)
    identifier,_=conversation(client)
    assert confirm(client,propose(client,item,'start')).status_code==200
    assert control(client,identifier,'start').status_code==409
    timer=client.get('/state').json()['timer']
    assert timer['running'] is True
    client.post('/timer',json={'action':'stop','version':timer['version']})
    assert control(client,identifier,'start').status_code==200
    before=client.get('/state').json()
    proposal=propose(client,item,'start')
    assert confirm(client,proposal).status_code==409
    after=client.get('/state').json()
    assert after['timer']==before['timer'] and after['logs']==before['logs']
    assert session(client,identifier)['status']=='running'
    control(client,identifier,'end')
    advance(monkeypatch,301)
    assert confirm(client,proposal).status_code==200


def test_preparation_edit_requires_version_and_cannot_change_started_session(client):
    signup(client)
    identifier,body=conversation(client)
    values={key:value for key,value in body.items() if key!='request_id'}
    values.update(topic='Assunto revisado',expected_version=0)
    assert client.put('/conversations/'+identifier,json=values).status_code==200
    assert client.put('/conversations/'+identifier,json=values).status_code==409
    control(client,identifier,'start')
    values['expected_version']=session(client,identifier)['version']
    assert client.put('/conversations/'+identifier,json=values).status_code==409


def test_conversation_is_private_and_absent_from_assistant_context(client):
    signup(client)
    identifier,_=conversation(client)
    assert 'ASSUNTO-PRIVADO' not in client.get('/assistant/context').text
    assert 'Pessoa A privada' not in client.get('/assistant/context').text
    client.post('/auth/logout',json={})
    signup(client,'other@example.com')
    assert client.get('/state').json()['conversations']==[]
    assert client.post(f'/conversations/{identifier}/control',json={'action':'start','expected_version':0}).status_code==404
    assert client.request('DELETE','/conversations/'+identifier,json={'expected_version':0}).status_code==404


def test_delete_requires_ended_or_draft_and_removes_only_own_turn_records(client):
    signup(client)
    identifier,_=conversation(client)
    another,_=conversation(client,topic='Manter')
    item=task(client)
    control(client,identifier,'start')
    assert client.request('DELETE','/conversations/'+identifier,json={'expected_version':session(client,identifier)['version']}).status_code==409
    control(client,identifier,'end')
    current=session(client,identifier)
    assert client.request('DELETE','/conversations/'+identifier,json={'expected_version':0}).status_code==409
    assert client.request('DELETE','/conversations/'+identifier,json={'expected_version':current['version']}).status_code==200
    state=client.get('/state').json()
    assert [c['id'] for c in state['conversations']]==[another]
    assert state['tasks'][0]['id']==item['id']
    assert state['logs']==[]
