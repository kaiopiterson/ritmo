import time
from copy import deepcopy
from uuid import uuid4

from sqlmodel import Session, select
from app import main, local_speech
from app.conversation_transcripts import process_next_job, maintain_transcripts
from app.models import ConversationTranscript as Transcript, ConversationTranscriptReview as Review
from test_audio_storage import h, SAMPLE
from test_app import client
from test_conversation_access import be, identity, revoke
from test_conversation_audio import save, withdraw


RESULT = {'segments': [{'index': 0, 'start_ms': 0, 'end_ms': 1000,
    'original_text': 'Vou retomar o projeto.', 'text': 'Vou retomar o projeto.', 'speaker': None}],
    'duration_seconds': 1, 'engine': 'synthetic-test', 'warnings': ['Falantes não identificados.']}


def prepare(h):
    h.start(); h.upload(); h.call('stop', h.capture, h.token)
    return f'/conversations/{h.identifier}/recordings/{h.capture}'


def generate(h, monkeypatch):
    base = prepare(h)
    monkeypatch.setattr(local_speech, 'transcribe_media', lambda data, mime: deepcopy(RESULT))
    assert h.client.post(base+'/transcribe', json={}).status_code == 200
    assert process_next_job(main.engine)
    return base


def test_routes_require_bilateral_current_consent_and_bound_writer(h):
    # Starting a new device while another writes must be rejected.
    h.start()
    base = f'/conversations/{h.identifier}/recordings/{h.capture}'
    payload = {'recording_id': str(uuid4()), 'writer_token': h.token, 'mime_type': 'audio/webm;codecs=opus'}
    assert h.client.post(f'/conversations/{h.identifier}/recordings', json=payload).status_code == 409
    assert h.client.put(base+'/blocks/0?start_ms=0&end_ms=1000', content=SAMPLE,
        headers={'X-Ritmo-Recorder': 'x'*43}).status_code == 404
    be(h.client, h.partner)
    assert withdraw(h.client, h.identifier).status_code == 200
    assert h.client.post(base+'/transcribe', json={}).status_code == 409


def test_upload_transport_accepts_binary_above_json_limit_but_bounds_total(h):
    h.start()
    base = f'/conversations/{h.identifier}/recordings/{h.capture}'
    result = h.client.put(base+'/blocks/0?start_ms=0&end_ms=1000', content=b'x'*40000,
        headers={'X-Ritmo-Recorder': h.token, 'Content-Type': 'application/octet-stream'})
    assert result.status_code == 200, result.text
    assert h.client.put(base+'/blocks/1?start_ms=1000&end_ms=2000', content=b'x'*(256*1024+1),
        headers={'X-Ritmo-Recorder': h.token}).status_code == 413
    assert h.client.post('/conversations', content=b'x'*40000).status_code == 413
    assert h.client.put(base+'/blocks/1?start_ms=1000&end_ms=2000',
        content=(part for part in (b'a'*130000, b'b'*140000)),
        headers={'X-Ritmo-Recorder': h.token}).status_code == 413
    assert h.inspect()['next_sequence'] == 1


def test_job_is_idempotent_and_encrypted_text_does_not_enter_state_or_ai(h, monkeypatch):
    base = generate(h, monkeypatch)
    response = h.client.get(base+'/transcript').json()
    assert response['status'] == 'ready' and response['content']['segments'][0]['speaker'] is None
    assert h.client.post(base+'/transcribe', json={}).json()['status'] == 'ready'
    assert not process_next_job(main.engine)
    assert 'Vou retomar o projeto.' not in h.client.get('/state').text
    assert 'Vou retomar o projeto.' not in h.client.get('/assistant/context').text
    with Session(main.engine) as db:
        job = db.get(Transcript, h.capture)
        assert b'Vou retomar o projeto.' not in job.ciphertext


def test_revision_preserves_original_unknown_speaker_and_requires_new_reviews(h, monkeypatch):
    base = generate(h, monkeypatch)
    old = h.client.get(base+'/transcript').json()
    assert h.client.post(base+'/transcript/review', json={'expected_version': old['version']}).status_code == 200
    be(h.client, h.partner)
    assert h.client.post(base+'/transcript/review', json={'expected_version': old['version']}).status_code == 200
    assert h.client.put(base+'/transcript', json={'expected_version': old['version'], 'index': 0,
        'text': 'Decidi retomar o projeto amanhã.', 'speaker': 1, 'original_text': 'attempt to replace'}).status_code == 200
    changed = h.client.get(base+'/transcript').json()
    segment = changed['content']['segments'][0]
    assert segment['text'] == 'Decidi retomar o projeto amanhã.' and segment['speaker'] == 1
    assert segment['original_text'] == RESULT['segments'][0]['original_text']
    assert not changed['reviewed_self'] and not changed['reviewed_other']
    assert h.client.put(base+'/transcript', json={'expected_version': old['version'], 'index': 0,
        'text': 'Stale overwrite', 'speaker': None}).status_code == 409
    assert h.client.post(base+'/transcript/review', json={'expected_version': old['version']}).status_code == 409


def test_withdrawal_before_claim_prevents_any_inference(h, monkeypatch):
    base = prepare(h)
    assert h.client.post(base+'/transcribe', json={}).status_code == 200
    be(h.client, h.partner)
    assert withdraw(h.client, h.identifier).status_code == 200
    def forbidden(*args):
        raise AssertionError('Must not compute after withdrawal')
    monkeypatch.setattr(local_speech, 'transcribe_media', forbidden)
    assert not process_next_job(main.engine)
    assert h.client.get(base+'/transcript').json()['status'] == 'blocked'


def test_withdrawal_during_inference_discards_result(h, monkeypatch):
    base = prepare(h)
    assert h.client.post(base+'/transcribe', json={}).status_code == 200
    def infer(data, mime):
        be(h.client, h.partner)
        assert withdraw(h.client, h.identifier).status_code == 200
        return deepcopy(RESULT)
    monkeypatch.setattr(local_speech, 'transcribe_media', infer)
    assert process_next_job(main.engine)
    value = h.client.get(base+'/transcript').json()
    assert value['status'] == 'blocked' and 'content' not in value
    with Session(main.engine) as db:
        assert db.get(Transcript, h.capture).ciphertext is None


def test_delete_during_inference_never_resurrects_text(h, monkeypatch):
    base = prepare(h)
    assert h.client.post(base+'/transcribe', json={}).status_code == 200
    def infer(data, mime):
        assert h.client.delete(base).status_code == 200
        return deepcopy(RESULT)
    monkeypatch.setattr(local_speech, 'transcribe_media', infer)
    assert process_next_job(main.engine)
    assert h.client.get(base+'/transcript').json()['status'] == 'deleted'


def test_inference_failure_requires_explicit_retry_and_does_not_log_payload(h, monkeypatch):
    base = prepare(h)
    def fail(*args):
        raise RuntimeError('secret transcript and provider details')
    monkeypatch.setattr(local_speech, 'transcribe_media', fail)
    assert h.client.post(base+'/transcribe', json={}).status_code == 200
    assert process_next_job(main.engine)
    response = h.client.get(base+'/transcript')
    assert response.json()['status'] == 'failed' and 'secret' not in response.text
    assert not process_next_job(main.engine)
    monkeypatch.setattr(local_speech, 'transcribe_media', lambda *args: deepcopy(RESULT))
    assert h.client.post(base+'/transcribe', json={}).status_code == 200
    assert process_next_job(main.engine)
    assert h.client.get(base+'/transcript').json()['status'] == 'ready'


def test_unrelated_or_unlinked_account_cannot_read_edit_or_review(h, monkeypatch):
    base = generate(h, monkeypatch)
    owner = h.owner
    identity(h.client, 'outsider-transcript@example.invalid')
    assert h.client.get(base+'/transcript').status_code == 404
    assert h.client.put(base+'/transcript', json={'expected_version': 2, 'index': 0, 'text': 'x'}).status_code == 404
    assert h.client.post(base+'/transcript/review', json={'expected_version': 2}).status_code == 404
    be(h.client, owner)
    assert revoke(h.client, h.identifier).status_code == 200
    assert h.client.get(base+'/transcript').status_code == 404


def test_text_retention_and_erase_are_independent_of_audio_expiration(h, monkeypatch):
    base = generate(h, monkeypatch)
    from app.audio_storage import expire_recordings
    assert expire_recordings(main.engine, now=h.now+8*86400) == 1
    assert h.client.get(base+'/transcript').json()['status'] == 'ready'
    with Session(main.engine) as db:
        job = db.get(Transcript, h.capture); job.expires_at = time.time()-1; db.add(job); db.commit()
    assert 'content' not in h.client.get(base+'/transcript').json()
    maintain_transcripts(main.engine)
    with Session(main.engine) as db:
        assert db.get(Transcript, h.capture).ciphertext is None


def test_erasing_text_removes_reviews_and_cannot_be_undone_by_repeated_job(h, monkeypatch):
    base = generate(h, monkeypatch)
    version = h.client.get(base+'/transcript').json()['version']
    h.client.post(base+'/transcript/review', json={'expected_version': version})
    assert h.client.delete(base+'/transcript').status_code == 200
    assert h.client.post(base+'/transcribe', json={}).status_code == 410
    with Session(main.engine) as db:
        assert not db.exec(select(Review)).all()
        assert db.get(Transcript, h.capture).ciphertext is None


def test_new_policy_with_fresh_consents_does_not_reuse_old_queued_capture(h, monkeypatch):
    from app import conversation_audio
    base = prepare(h)
    assert h.client.post(base+'/transcribe', json={}).status_code == 200
    monkeypatch.setattr(conversation_audio, 'POLICY_VERSION', 3)
    monkeypatch.setattr(conversation_audio, 'POLICY', {**conversation_audio.POLICY, 'version': 3})
    for cookie in (h.owner, h.partner):
        be(h.client, cookie); assert save(h.client, h.identifier).status_code == 200
    calls = []
    monkeypatch.setattr(local_speech, 'transcribe_media', lambda *args: calls.append(True) or deepcopy(RESULT))
    assert not process_next_job(main.engine)
    assert not calls
    assert h.client.get(base+'/transcript').json()['status'] == 'failed'


def test_policy_change_during_inference_discards_even_after_new_acceptances(h, monkeypatch):
    from app import conversation_audio
    base = prepare(h)
    assert h.client.post(base+'/transcribe', json={}).status_code == 200
    def infer(*args):
        monkeypatch.setattr(conversation_audio, 'POLICY_VERSION', 3)
        monkeypatch.setattr(conversation_audio, 'POLICY', {**conversation_audio.POLICY, 'version': 3})
        for cookie in (h.owner, h.partner):
            be(h.client, cookie); assert save(h.client, h.identifier).status_code == 200
        return deepcopy(RESULT)
    monkeypatch.setattr(local_speech, 'transcribe_media', infer)
    assert process_next_job(main.engine)
    assert h.client.get(base+'/transcript').json()['status'] == 'blocked'
    with Session(main.engine) as db:
        assert db.get(Transcript, h.capture).ciphertext is None


def test_original_account_can_erase_old_link_contents_without_reopening_them(h, monkeypatch):
    base = generate(h, monkeypatch)
    assert revoke(h.client, h.identifier).status_code == 200
    from test_conversations import session
    assert session(h.client, h.identifier)['access']['audio']['previous_link_count'] == 1
    assert h.client.get(base+'/transcript').status_code == 404
    assert h.client.delete(f'/conversations/{h.identifier}/audio-previous-links').status_code == 200
    assert session(h.client, h.identifier)['access']['audio']['previous_link_count'] == 0
    with Session(main.engine) as db:
        assert db.get(Transcript, h.capture).ciphertext is None
