"""Run only against the isolated restored PostgreSQL copy, never production."""
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
from fastapi.testclient import TestClient
from app import main

assert main.engine.dialect.name=='postgresql'
assert '/ritmo_check' in os.environ.get('DATABASE_URL',''), 'Isolated test database required'
HEADERS={'Origin':'http://localhost:3210','X-Ritmo-Client':'web'}

def must(response,status=200):
    assert response.status_code==status, f'Unexpected HTTP status {response.status_code}'
    return response.json()

def state(client,identifier):
    return next(item for item in must(client.get('/state'))['conversations'] if item['id']==identifier)

def shared(owner,partner):
    identifier=must(owner.post('/conversations',json={'request_id':str(uuid4()),'participant_a':'QA A','participant_b':'QA B','topic':'QA isolated concurrency'}))['id']
    invite=must(owner.post(f'/conversations/{identifier}/invitation',json={'owner_slot':0,'expected_version':0,'confirm_shared_access':True}))
    must(partner.post('/conversations/invitations/accept',json={'token':invite['token'],'confirm_shared_access':True}))
    return identifier

def race(first,second):
    gate=Barrier(2)
    def run(fn):
        gate.wait(timeout=10)
        return fn()
    with ThreadPoolExecutor(max_workers=2) as pool:
        a=pool.submit(run,first);b=pool.submit(run,second)
        return a.result(timeout=20),b.result(timeout=20)

with TestClient(main.app,headers=HEADERS) as a, TestClient(main.app,headers=HEADERS) as b:
    for client in (a,b):
        must(client.post('/auth/register',json={'accept_terms_version': 1, 'email':'qa-lock-'+str(uuid4())+'@example.invalid','password':str(uuid4()),'name':'QA locks'}))
    # Reverse ownership to exercise both user-ID lock orders.
    for owner,partner in ((a,b),(b,a)):
        identifier=shared(owner,partner)
        version=state(owner,identifier)['version']
        payload={'action':'start','expected_version':version}
        first,second=race(lambda:owner.post(f'/conversations/{identifier}/control',json=payload),lambda:partner.post(f'/conversations/{identifier}/control',json=payload))
        assert sorted([first.status_code,second.status_code])==[200,409]
        item=state(owner,identifier)
        assert item['turns_total']==1
        must(owner.post(f'/conversations/{identifier}/control',json={'action':'end','expected_version':item['version']}))
    identifier=shared(a,b)
    task=must(b.post('/tasks',json={'title':'QA isolated focus'}))
    proposal=must(b.post(f'/tasks/{task["id"]}/proposal',json={'action':'start'}))
    version=state(a,identifier)['version']
    conversation,focus=race(lambda:a.post(f'/conversations/{identifier}/control',json={'action':'start','expected_version':version}),lambda:b.post(f'/proposals/{proposal["id"]}/confirm',json={}))
    assert sorted([conversation.status_code,focus.status_code])==[200,409]
    item=state(a,identifier);focus_state=must(b.get('/state'))['timer']
    assert (item['status']=='running') != focus_state['running']
    if focus_state['running']:
        must(b.post('/timer',json={'action':'stop','version':focus_state['version']}))
        must(a.post(f'/conversations/{identifier}/control',json={'action':'start','expected_version':item['version']}))
    before=state(a,identifier)
    revocation,turn=race(lambda:a.post(f'/conversations/{identifier}/access/revoke',json={'expected_access_version':before['access']['version']}),lambda:b.post(f'/conversations/{identifier}/control',json={'action':'pause','expected_version':before['version']}))
    assert revocation.status_code==200 and turn.status_code in (200,404)
    assert not any(item['id']==identifier for item in must(b.get('/state'))['conversations'])
    assert state(a,identifier)['access']['mode']=='private'
print('PostgreSQL concurrent shared starts, participant focus conflict and revocation passed.')


def audio_payload(client, identifier, **changes):
    item = state(client, identifier)
    return {'expected_access_version': item['access']['version'],
            'expected_consent_version': item['access']['audio']['version'],
            'policy_version': item['access']['audio']['policy']['version'],
            'allow_recording': True, 'allow_transcription': True, 'confirm_policy': True, **changes}


with TestClient(main.app, headers=HEADERS) as a, TestClient(main.app, headers=HEADERS) as b:
    for client in (a, b):
        must(client.post('/auth/register', json={'accept_terms_version': 1, 'email': 'qa-audio-'+str(uuid4())+'@example.invalid',
            'password': str(uuid4()), 'name': 'QA audio locks'}))
    identifier = shared(a, b)
    endpoint = f'/conversations/{identifier}/audio-consent'
    must(a.post(endpoint, json=audio_payload(a, identifier)))
    update = audio_payload(a, identifier, allow_transcription=False)
    withdrawal, save = race(lambda: a.delete(endpoint), lambda: a.post(endpoint, json=update))
    assert withdrawal.status_code == 200 and save.status_code in (200, 409)
    assert not state(a, identifier)['access']['audio']['self']['recording']
    partner_choice = audio_payload(b, identifier)
    version = state(a, identifier)['access']['version']
    unlink, save = race(lambda: a.post(f'/conversations/{identifier}/access/revoke',
        json={'expected_access_version': version}), lambda: b.post(endpoint, json=partner_choice))
    assert unlink.status_code == 200 and save.status_code in (200, 404, 409)
    item = state(a, identifier)
    assert not item['access']['audio']['self']['recording']
    assert not item['access']['audio']['other']['recording']
    assert not item['access']['audio']['capture_available']
print('PostgreSQL audio withdrawal versus save and unlink versus consent passed.')
