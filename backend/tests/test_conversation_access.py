from sqlmodel import Session, select
from app import main
from app.models import ConversationAccess, ConversationAccessEvent
from test_app import client, signup, task, propose, confirm
from test_conversations import conversation, session, control, advance


def identity(c,email):
    signup(c,email)
    return c.cookies.get('ritmo_session')


def be(c,cookie):
    c.cookies.clear();c.cookies.set('ritmo_session',cookie,domain='testserver.local',path='/')


def invite(c,identifier,slot=0):
    response=c.post(f'/conversations/{identifier}/invitation',json={'expected_version':session(c,identifier)['version'],'owner_slot':slot,'confirm_shared_access':True})
    assert response.status_code==200,response.text
    return response.json()['token']


def accept(c,token):
    return c.post('/conversations/invitations/accept',json={'token':token,'confirm_shared_access':True})


def revoke(c,identifier):
    item=session(c,identifier)
    return c.post(f'/conversations/{identifier}/access/revoke',json={'expected_version':item['version'],'expected_access_version':item['access']['version']})


def pair(c):
    owner=identity(c,'owner@example.com')
    identifier,_=conversation(c)
    token=invite(c,identifier)
    partner=identity(c,'partner@example.com')
    assert accept(c,token).status_code==200
    return identifier,owner,partner,token


def test_invite_requires_owner_ack_and_stores_only_hash(client):
    owner=identity(client,'owner@example.com')
    identifier,_=conversation(client)
    before=session(client,identifier)
    assert client.post(f'/conversations/{identifier}/invitation',json={'expected_version':before['version'],'owner_slot':0}).status_code==400
    token=invite(client,identifier)
    with Session(main.engine) as db:
        stored=db.get(ConversationAccess,identifier)
        assert stored.invitation_hash!=token and len(stored.invitation_hash)==64
        assert token not in str(stored.model_dump())
    state=client.get('/state')
    assert token not in state.text and 'invitation_hash' not in state.text
    assert session(client,identifier)['access']['mode']=='invited'
    assert control(client,identifier,'start').status_code==409
    assert accept(client,token).status_code==400
    other=identity(client,'other@example.com')
    assert client.post(f'/conversations/{identifier}/invitation',json={'expected_version':0,'owner_slot':0,'confirm_shared_access':True}).status_code==404


def test_accept_is_explicit_two_accounts_and_only_once(client):
    owner=identity(client,'owner@example.com')
    identifier,_=conversation(client)
    token=invite(client,identifier,slot=1)
    partner=identity(client,'partner@example.com')
    preview=client.post('/conversations/invitations/preview',json={'token':token})
    assert preview.status_code==200 and preview.json()['own_slot']==0
    assert preview.json()['audio_authorized'] is False
    assert client.get('/state').json()['conversations']==[]
    assert client.post('/conversations/invitations/accept',json={'token':token}).status_code==400
    assert accept(client,token).status_code==200
    access=session(client,identifier)['access']
    assert access['role']=='participant' and access['own_slot']==0 and access['mode']=='shared'
    assert access['owner_accepted_at'] and access['partner_accepted_at']
    assert access['audio_authorized'] is False
    assert accept(client,token).status_code==404
    be(client,owner)
    assert session(client,identifier)['access']['own_slot']==1
    assert len(session(client,identifier)['access']['events'])==2


def test_regeneration_expiry_and_cancellation_invalidate_links(client,monkeypatch):
    owner=identity(client,'owner@example.com')
    identifier,_=conversation(client)
    old=invite(client,identifier)
    fresh=invite(client,identifier)
    assert client.post('/conversations/invitations/preview',json={'token':old}).status_code==404
    assert client.post('/conversations/invitations/preview',json={'token':fresh}).status_code==200
    advance(monkeypatch,86401)
    assert client.post('/conversations/invitations/preview',json={'token':fresh}).status_code==404
    token=invite(client,identifier)
    assert revoke(client,identifier).status_code==200
    assert client.post('/conversations/invitations/preview',json={'token':token}).status_code==404
    assert control(client,identifier,'start').status_code==200


def test_shared_controls_use_same_version_and_turn_history(client):
    identifier,owner,partner,_=pair(client)
    assert control(client,identifier,'start').status_code==200
    p=session(client,identifier)
    be(client,owner)
    assert session(client,identifier)['turns_total']==1
    assert control(client,identifier,'pause').status_code==200
    be(client,partner)
    assert control(client,identifier,'resume',p['version']).status_code==409
    assert control(client,identifier,'resume').status_code==200
    assert control(client,identifier,'finish_turn').status_code==200
    be(client,owner)
    assert session(client,identifier)['status']=='awaiting_switch'
    assert control(client,identifier,'switch').status_code==200
    be(client,partner)
    assert session(client,identifier)['turns_total']==2
    assert client.get('/state').json()['logs']==[]


def test_shared_session_does_not_share_other_private_data_or_ai_context(client):
    owner=identity(client,'owner@example.com')
    task(client,'OWNER-PRIVATE-TASK')
    client.put('/assistant/profile',json={'goal':'OWNER-PRIVATE-GOAL','preferences':'PRIVATE','timezone':'America/Sao_Paulo'})
    identifier,_=conversation(client,topic='SHARED-TOPIC-PRIVATE-FROM-AI')
    token=invite(client,identifier)
    partner=identity(client,'partner@example.com')
    assert accept(client,token).status_code==200
    state=client.get('/state')
    assert state.json()['tasks']==[] and state.json()['projects']==[]
    assert 'OWNER-PRIVATE-TASK' not in state.text and 'OWNER-PRIVATE-GOAL' not in state.text
    assert 'owner@example.com' not in state.text
    assert state.json()['conversations'][0]['topic']=='SHARED-TOPIC-PRIVATE-FROM-AI'
    assert 'SHARED-TOPIC' not in client.get('/assistant/context').text
    outsider=identity(client,'outsider@example.com')
    assert client.get('/state').json()['conversations']==[]
    assert client.post(f'/conversations/{identifier}/control',json={'action':'end','expected_version':0}).status_code==404


def test_prepare_edit_and_invite_generation_remain_owner_only(client):
    identifier,owner,partner,_=pair(client)
    item=session(client,identifier)
    values={key:item[key] for key in ('participant_a','participant_b','topic','minutes_a','minutes_b','first_speaker')}
    values['expected_version']=item['version']
    assert client.put('/conversations/'+identifier,json=values).status_code==403
    assert client.post(f'/conversations/{identifier}/invitation',json={'expected_version':item['version'],'owner_slot':0,'confirm_shared_access':True}).status_code==403
    be(client,owner)
    assert client.put('/conversations/'+identifier,json=values).status_code==409
    assert revoke(client,identifier).status_code==200
    values['expected_version']=session(client,identifier)['version']
    assert client.put('/conversations/'+identifier,json=values).status_code==200


def test_partner_focus_prevents_start_for_both_without_interrupting(client):
    owner=identity(client,'owner@example.com')
    identifier,_=conversation(client)
    token=invite(client,identifier)
    partner=identity(client,'partner@example.com')
    own_task=task(client,'FOCUS-PRIVATE-TITLE')
    assert confirm(client,propose(client,own_task,'start')).status_code==200
    assert accept(client,token).status_code==200
    before=client.get('/state').json()['timer']
    be(client,owner)
    response=control(client,identifier,'start')
    assert response.status_code==409 and 'FOCUS-PRIVATE' not in response.text
    be(client,partner)
    assert client.get('/state').json()['timer']==before
    assert client.post('/timer',json={'action':'stop','version':before['version']}).status_code==200
    be(client,owner)
    assert control(client,identifier,'start').status_code==200
    be(client,partner)
    proposal=propose(client,own_task,'start')
    assert confirm(client,proposal).status_code==409
    assert client.get('/state').json()['timer']['phase']=='idle'


def test_other_conversation_of_partner_blocks_shared_start(client):
    owner=identity(client,'owner@example.com')
    identifier,_=conversation(client)
    token=invite(client,identifier)
    partner=identity(client,'partner@example.com')
    another,_=conversation(client,topic='PARTNER-PRIVATE-OTHER')
    assert control(client,another,'start').status_code==200
    assert accept(client,token).status_code==200
    be(client,owner)
    response=control(client,identifier,'start')
    assert response.status_code==409 and 'PARTNER-PRIVATE-OTHER' not in response.text
    assert len(client.get('/state').json()['conversations'])==1


def test_partner_revoke_pauses_and_removes_access_immediately(client):
    identifier,owner,partner,token=pair(client)
    assert control(client,identifier,'start').status_code==200
    old=session(client,identifier)['version']
    assert revoke(client,identifier).status_code==200
    assert client.get('/state').json()['conversations']==[]
    assert client.post(f'/conversations/{identifier}/control',json={'action':'resume','expected_version':old}).status_code==404
    be(client,owner)
    item=session(client,identifier)
    assert item['status']=='paused' and item['access']['mode']=='private'
    assert item['access']['peer'] is None
    assert client.post('/conversations/invitations/preview',json={'token':token}).status_code==404


def test_partner_may_delete_ended_session_for_both_only(client):
    identifier,owner,partner,_=pair(client)
    own_task=task(client,'PARTNER-TASK')
    assert control(client,identifier,'start').status_code==200
    assert control(client,identifier,'end').status_code==200
    item=session(client,identifier)
    assert client.request('DELETE','/conversations/'+identifier,json={'expected_version':item['version']}).status_code==200
    assert client.get('/state').json()['tasks'][0]['id']==own_task['id']
    assert client.get('/state').json()['conversations']==[]
    be(client,owner)
    assert client.get('/state').json()['conversations']==[]
    with Session(main.engine) as db:
        assert db.get(ConversationAccess,identifier) is None
        assert db.exec(select(ConversationAccessEvent).where(ConversationAccessEvent.conversation_id==identifier)).all()==[]


def test_revocation_is_not_blocked_by_concurrent_turn_updates(client):
    identifier,owner,partner,_=pair(client)
    control(client,identifier,'start')
    before=session(client,identifier)
    control(client,identifier,'pause')
    be(client,owner)
    response=client.post(f'/conversations/{identifier}/access/revoke',json={'expected_version':before['version'],'expected_access_version':before['access']['version']})
    assert response.status_code==200
    be(client,partner)
    assert client.get('/state').json()['conversations']==[]
