from copy import deepcopy
from sqlmodel import Session
from app import main, local_speech
from app.models import AccountTerms
from app.conversation_transcripts import process_next_job
from test_app import client, signup
from test_audio_storage import h, SAMPLE
from test_recording_transcripts import RESULT
from test_conversation_access import be, identity
from test_conversations import conversation, session
import pytest


def test_registration_requires_terms_and_preserves_legacy_account(client):
    data = {'email': 'terms@example.invalid', 'password': 'uma-senha-forte-123'}
    assert client.post('/auth/register', json=data).status_code == 400
    assert client.post('/auth/register', json={**data, 'accept_terms_version': 99}).status_code == 400
    assert client.post('/auth/register', json={**data, 'accept_terms_version': 1}).status_code == 200
    assert client.get('/state').json()['account_terms']['accepted']
    from app.models import User
    from sqlmodel import select
    with Session(main.engine) as db:
        user = db.exec(select(User)).one()
        db.delete(db.get(AccountTerms, user.id)); db.commit()
    assert not client.get('/state').json()['account_terms']['accepted']
    assert client.post('/account/terms', json={'version': 99}).status_code == 400
    assert client.post('/account/terms', json={'version': 1}).status_code == 200
    assert client.get('/state').json()['account_terms']['accepted']


def test_link_permissions_are_individual_explicit_and_do_not_start(client):
    owner = identity(client, 'owner-live@example.invalid')
    identifier, _ = conversation(client)
    token = client.post(f'/conversations/{identifier}/invitation', json={
        'expected_version': 0, 'owner_slot': 0, 'confirm_shared_access': True, 'authorize_audio': True}).json()['token']
    peer = identity(client, 'peer-live@example.invalid')
    assert client.post('/conversations/invitations/accept', json={'token': token,
        'confirm_shared_access': True, 'authorize_audio': False}).status_code == 200
    item = session(client, identifier)
    assert item['status'] == 'draft'
    assert not item['access']['audio']['self']['recording']
    assert item['access']['audio']['other']['recording']
    assert item['access']['audio']['recordings'] == []


def test_live_text_is_provisional_then_final_and_corrections_are_preserved(h, monkeypatch):
    monkeypatch.setattr(local_speech, 'transcribe_media', lambda *args: deepcopy(RESULT))
    h.start()
    base = f'/conversations/{h.identifier}/recordings/{h.capture}'
    assert h.client.put(base+'/blocks/0?start_ms=0&end_ms=1000', content=SAMPLE, headers={'X-Ritmo-Recorder': h.token}).status_code == 200
    assert h.client.get(base+'/transcript').json()['status'] == 'queued'
    assert process_next_job(main.engine)
    partial = h.client.get(base+'/transcript').json()
    assert partial['content']['partial'] is True
    assert h.client.post(base+'/transcript/review', json={'expected_version': partial['version']}).status_code == 409
    assert h.client.put(base+'/transcript', json={'expected_version': partial['version'], 'index': 0,
        'text': 'Corrigido', 'speaker': None}).status_code == 409
    assert h.client.post(base+'/stop', json={'writer_token': h.token}).status_code == 200
    assert process_next_job(main.engine)
    final = h.client.get(base+'/transcript').json()
    assert final['content']['partial'] is False
    assert h.client.put(base+'/transcript', json={'expected_version': final['version'], 'index': 0,
        'text': 'Corrigido', 'speaker': None}).status_code == 200
    assert h.client.post(base+'/transcribe', json={}).json()['status'] == 'ready'
    assert not process_next_job(main.engine)
    assert h.client.get(base+'/transcript').json()['content']['segments'][0]['text'] == 'Corrigido'


def test_final_snapshot_reconciles_stop_and_additional_blocks_during_inference(h, monkeypatch):
    h.start()
    base = f'/conversations/{h.identifier}/recordings/{h.capture}'
    assert h.client.put(base+'/blocks/0?start_ms=0&end_ms=1000', content=SAMPLE, headers={'X-Ritmo-Recorder': h.token}).status_code == 200
    def infer(*args):
        assert h.client.put(base+'/blocks/1?start_ms=1000&end_ms=2000', content=SAMPLE,
            headers={'X-Ritmo-Recorder': h.token}).status_code == 200
        assert h.client.post(base+'/stop', json={'writer_token': h.token}).status_code == 200
        return deepcopy(RESULT)
    monkeypatch.setattr(local_speech, 'transcribe_media', infer)
    assert process_next_job(main.engine)
    assert h.client.get(base+'/transcript').json()['status'] == 'queued'
    monkeypatch.setattr(local_speech, 'transcribe_media', lambda *args: deepcopy(RESULT))
    assert process_next_job(main.engine)
    final = h.client.get(base+'/transcript').json()
    assert final['content']['source_sequence'] == 2 and not final['content']['partial']


@pytest.mark.parametrize('action', ['pause', 'finish_turn', 'end'])
def test_other_participant_control_stops_capture_and_finalizes_text(h, monkeypatch, action):
    monkeypatch.setattr(local_speech, 'transcribe_media', lambda *args: deepcopy(RESULT))
    h.start()
    base = f'/conversations/{h.identifier}/recordings/{h.capture}'
    assert h.client.put(base+'/blocks/0?start_ms=0&end_ms=1000', content=SAMPLE,
        headers={'X-Ritmo-Recorder': h.token}).status_code == 200
    assert process_next_job(main.engine)
    assert h.client.get(base+'/transcript').json()['content']['partial']
    be(h.client, h.partner)
    item = session(h.client, h.identifier)
    assert h.client.post(f'/conversations/{h.identifier}/control', json={
        'action': action, 'expected_version': item['version']}).status_code == 200
    assert session(h.client, h.identifier)['access']['audio']['recordings'][0]['status'] == 'interrupted'
    assert process_next_job(main.engine)
    assert not h.client.get(base+'/transcript').json()['content']['partial']
    be(h.client, h.owner)
    assert h.client.put(base+'/blocks/1?start_ms=1000&end_ms=2000', content=SAMPLE,
        headers={'X-Ritmo-Recorder': h.token}).status_code == 409
    if action == 'pause':
        from uuid import uuid4
        assert h.client.post(f'/conversations/{h.identifier}/recordings', json={
            'recording_id': str(uuid4()), 'writer_token': h.token, 'mime_type': 'audio/webm;codecs=opus'}).status_code == 409


def test_turn_expiry_stops_capture_and_does_not_start_next_capture(h, monkeypatch):
    h.start()
    item = session(h.client, h.identifier)
    monkeypatch.setattr(main.time, 'time', lambda: item['turn_ends_at']+1)
    state = session(h.client, h.identifier)
    assert state['status'] == 'awaiting_switch'
    assert state['access']['audio']['recordings'][0]['status'] == 'interrupted'
    assert len(state['access']['audio']['recordings']) == 1
