"""Opaque synthetic bytes only: no microphone, decoder, external service or key file."""
import hashlib
import secrets
from uuid import uuid4

from cryptography.fernet import Fernet
from fastapi import HTTPException
import pytest
from sqlmodel import Session, select

from app import main, audio_storage as storage, conversation_audio
from app.models import (LoginSession, User, ConversationRecording as Recording,
    ConversationAudioBlock as Block, ConversationAudioGap as Gap, AudioStorageQuota as Quota)
from test_app import client
from test_conversation_access import pair, be, revoke, invite, accept, identity
from test_conversations import session, control
from test_conversation_audio import save, withdraw


SAMPLE = b'opaque-synthetic-block-without-any-voice'


class Harness:
    def __init__(self, client, identifier, owner, partner):
        self.client, self.identifier, self.owner, self.partner = client, identifier, owner, partner
        self.now = 2_000_000_000.0
        self.capture, self.token = str(uuid4()), secrets.token_urlsafe(32)

    def call(self, method, *args, who=None):
        with Session(main.engine) as db:
            login = db.get(LoginSession, hashlib.sha256((who or self.owner).encode()).hexdigest())
            user = db.get(User, login.user_id)
            result = getattr(storage.AudioStore(db, user, clock=lambda: self.now), method)(self.identifier, *args)
            db.commit()
            return result

    def start(self, **changes):
        return self.call('start', changes.get('capture', self.capture), changes.get('token', self.token),
                         changes.get('mime', 'audio/webm;codecs=opus'), who=changes.get('who'))

    def upload(self, seq=0, start=0, end=1000, data=SAMPLE, **changes):
        return self.call('upload', self.capture, changes.get('token', self.token), seq, start, end, data,
                         who=changes.get('who'))

    def inspect(self, **changes):
        return self.call('inspect', self.capture, who=changes.get('who'))


@pytest.fixture
def h(client, monkeypatch):
    monkeypatch.setenv('AUDIO_STORAGE_KEY', Fernet.generate_key().decode())
    # This future policy is synthetic and exists only inside this test fixture.
    monkeypatch.setattr(conversation_audio, 'POLICY_VERSION', 2)
    monkeypatch.setattr(conversation_audio, 'POLICY', {**conversation_audio.POLICY, 'version': 2})
    monkeypatch.setattr(storage, 'capture_enabled', lambda: True)
    identifier, owner, partner, _ = pair(client)
    assert save(client, identifier).status_code == 200
    be(client, owner)
    assert save(client, identifier).status_code == 200
    assert control(client, identifier, 'start').status_code == 200
    return Harness(client, identifier, owner, partner)


def expect(status, fn):
    with pytest.raises(HTTPException) as error:
        fn()
    assert error.value.status_code == status


def test_activation_guard_and_unreviewed_policy_fail_closed(h, monkeypatch):
    monkeypatch.setattr(storage, 'capture_enabled', lambda: False)
    monkeypatch.setenv('AUDIO_CAPTURE_ENABLED', 'true')
    expect(409, h.start)
    monkeypatch.setattr(storage, 'capture_enabled', lambda: True)
    monkeypatch.setattr(conversation_audio, 'POLICY_VERSION', 1)
    expect(409, h.start)
    with Session(main.engine) as db:
        assert not db.exec(select(Recording)).all()


@pytest.mark.parametrize('key', [None, 'invalid-key'])
def test_storage_cannot_start_without_separate_valid_key(h, monkeypatch, key):
    if key is None:
        monkeypatch.delenv('AUDIO_STORAGE_KEY')
    else:
        monkeypatch.setenv('AUDIO_STORAGE_KEY', key)
    expect(503, h.start)


def test_start_idempotency_and_one_writer_even_on_another_account(h):
    h.start()
    assert h.start()['id'] == h.capture
    expect(409, lambda: h.start(capture=str(uuid4()), token=secrets.token_urlsafe(32), who=h.partner))
    expect(404, lambda: h.upload(who=h.partner))
    expect(404, lambda: h.upload(token=secrets.token_urlsafe(32)))
    with Session(main.engine) as db:
        row = db.get(Recording, h.capture)
        assert h.token not in str(row.model_dump())


def test_no_recording_started_by_timer_or_shared_consent(h):
    with Session(main.engine) as db:
        assert not db.exec(select(Recording)).all()
    state = session(h.client, h.identifier)
    assert not state['access']['audio_authorized'] and state['capture_mode'] == 'none'
    assert h.client.post(f'/conversations/{h.identifier}/audio/upload', content=SAMPLE).status_code == 404


def test_confirmed_block_is_encrypted_bound_to_context_and_retry_counts_once(h):
    h.start()
    assert not h.upload()['duplicate']
    before = h.inspect()
    assert h.upload()['duplicate']
    assert h.inspect()['stored_bytes'] == before['stored_bytes']
    assert h.call('read_block', h.capture, 0, who=h.partner) == SAMPLE
    assert before['confirmed_sequences'] == [0] and before['missing_sequences'] == []
    with Session(main.engine) as db:
        block = db.get(Block, (h.capture, 0))
        assert SAMPLE not in block.ciphertext
        assert db.get(Quota, 1).stored_bytes == before['stored_bytes']
        assert 'ciphertext' not in str(before) and 'writer_hash' not in str(before)


@pytest.mark.parametrize('kwargs', [{'data': b'changed'}, {'start': 1}, {'end': 1001}])
def test_same_sequence_with_changed_bytes_or_range_rejected(h, kwargs):
    h.start(); h.upload()
    expect(409, lambda: h.upload(**kwargs))
    assert h.inspect()['next_sequence'] == 1


@pytest.mark.parametrize('seq,start,end', [(1, 0, 1000), (True, 0, 1000), (0, -1, 1000),
    (0, 1000, 1000), (0, 0, storage.MAX_CAPTURE_MS+1)])
def test_bad_ranges_or_sequence_not_acknowledged(h, seq, start, end):
    h.start()
    expect(409 if seq == 1 and type(seq) is int else 400,
           lambda: h.upload(seq=seq, start=start, end=end))
    assert not h.inspect()['confirmed_sequences']


def test_overlapping_blocks_rejected_and_missing_interval_marked(h):
    h.start(); h.upload()
    expect(409, lambda: h.upload(seq=1, start=900, end=2000))
    h.upload(seq=1, start=2000, end=3000)
    assert h.inspect()['gaps'] == [{'start_ms': 1000, 'end_ms': 2000, 'reason': 'unconfirmed_interval'}]


@pytest.mark.parametrize('limit', ['MAX_CAPTURE_BYTES', 'MAX_CONVERSATION_BYTES', 'MAX_ACCOUNT_BYTES', 'MAX_GLOBAL_BYTES'])
def test_quota_failure_does_not_confirm_or_reserve_bytes(h, monkeypatch, limit):
    h.start()
    monkeypatch.setattr(storage, limit, 1)
    expect(413, h.upload)
    assert h.inspect()['next_sequence'] == 0
    with Session(main.engine) as db:
        assert db.get(Quota, 1).stored_bytes == 0
        assert not db.exec(select(Block)).all()


def test_oversized_or_empty_payload_rejected(h):
    h.start()
    expect(400, lambda: h.upload(data=b''))
    expect(400, lambda: h.upload(data=b'x'*(storage.MAX_BLOCK_BYTES+1)))


def test_refresh_preserves_blocks_and_does_not_reconstruct_audio_from_clock(h):
    h.start(); h.upload()
    h.call('heartbeat', h.capture, h.token, 3000)
    h.now += 61
    recovered = h.inspect()
    assert recovered['status'] == 'interrupted'
    assert recovered['last_offset_ms'] == 1000 and recovered['observed_offset_ms'] == 3000
    assert recovered['gaps'] == [{'start_ms': 1000, 'end_ms': 3000, 'reason': 'capture_interrupted'}]
    expect(409, h.upload)
    expect(409, h.start)
    assert h.start(capture=str(uuid4()), token=secrets.token_urlsafe(32))['status'] == 'recording'


def test_normal_stop_does_not_invent_missing_audio_and_cannot_resume(h):
    h.start(); h.upload()
    stopped = h.call('stop', h.capture, h.token)
    assert stopped['status'] == 'stopped' and stopped['gaps'] == []
    assert h.call('stop', h.capture, h.token)['gaps'] == []
    expect(409, h.upload)
    assert h.call('read_block', h.capture, 0) == SAMPLE


def test_heartbeat_cannot_keep_a_capture_open_beyond_duration_limit(h):
    h.start()
    for _ in range(11):
        h.now += 50
        h.call('heartbeat', h.capture, h.token, 1000)
    h.now += 50
    expect(409, lambda: h.call('heartbeat', h.capture, h.token, 1000))
    assert h.inspect()['status'] == 'interrupted'


def test_withdrawal_interrupts_writer_and_new_acceptance_does_not_restart(h):
    h.start(); h.upload()
    be(h.client, h.partner)
    assert withdraw(h.client, h.identifier).status_code == 200
    assert h.inspect()['stop_reason'] == 'consent_withdrawn'
    expect(409, h.upload)
    assert save(h.client, h.identifier).status_code == 200
    expect(409, h.upload)


def test_unlink_hides_old_media_from_new_peer_and_owner_can_erase(h):
    h.start(); h.upload()
    assert revoke(h.client, h.identifier).status_code == 200
    expect(404, lambda: h.call('read_block', h.capture, 0))
    expect(404, lambda: h.call('inspect', h.capture, who=h.partner))
    assert control(h.client, h.identifier, 'end').status_code == 200
    token = invite(h.client, h.identifier)
    third = identity(h.client, 'new-peer@example.com')
    assert accept(h.client, token).status_code == 200
    expect(404, lambda: h.call('read_block', h.capture, 0, who=third))
    h.call('delete', h.capture)
    with Session(main.engine) as db:
        assert db.get(Quota, 1).stored_bytes == 0
        assert db.get(Block, (h.capture, 0)).ciphertext is None


def test_either_current_participant_can_erase_idempotently_without_key(h, monkeypatch):
    h.start(); h.upload()
    monkeypatch.delenv('AUDIO_STORAGE_KEY')
    h.call('delete', h.capture, who=h.partner)
    h.call('delete', h.capture, who=h.partner)
    expect(410, lambda: h.call('read_block', h.capture, 0))
    monkeypatch.setenv('AUDIO_STORAGE_KEY', Fernet.generate_key().decode())
    expect(409, h.start)
    with Session(main.engine) as db:
        assert db.get(Quota, 1).stored_bytes == 0


def test_expiry_denies_read_before_maintenance_and_purges_after_unlink(h):
    h.start(); h.upload()
    h.now += storage.RETENTION_SECONDS
    expect(410, lambda: h.call('read_block', h.capture, 0))
    assert revoke(h.client, h.identifier).status_code == 200
    assert storage.expire_recordings(main.engine, now=h.now) == 1
    assert storage.expire_recordings(main.engine, now=h.now) == 0
    with Session(main.engine) as db:
        assert db.get(Block, (h.capture, 0)).ciphertext is None
        assert db.get(Quota, 1).stored_bytes == 0


def test_swapping_ciphertext_between_sequences_cannot_be_decrypted(h):
    h.start(); h.upload(); h.upload(seq=1, start=1000, end=2000, data=b'other-synthetic-block')
    with Session(main.engine) as db:
        block = db.get(Block, (h.capture, 0))
        block.ciphertext = db.get(Block, (h.capture, 1)).ciphertext
        db.add(block); db.commit()
    expect(503, lambda: h.call('read_block', h.capture, 0))


def test_lost_key_does_not_erase_metadata_or_leak_ciphertext(h, monkeypatch):
    h.start(); h.upload()
    monkeypatch.setenv('AUDIO_STORAGE_KEY', Fernet.generate_key().decode())
    expect(503, lambda: h.call('read_block', h.capture, 0))
    assert h.inspect()['confirmed_sequences'] == [0]


def test_unrelated_account_cannot_read_inspect_or_delete(h):
    h.start(); h.upload()
    outsider = identity(h.client, 'unrelated@example.com')
    expect(404, lambda: h.call('read_block', h.capture, 0, who=outsider))
    expect(404, lambda: h.call('inspect', h.capture, who=outsider))
    expect(404, lambda: h.call('delete', h.capture, who=outsider))


def test_missing_restored_block_is_visible_and_erasure_releases_reserved_quota(h):
    h.start(); h.upload()
    with Session(main.engine) as db:
        db.delete(db.get(Block, (h.capture, 0))); db.commit()
    recovered = h.inspect()
    assert recovered['confirmed_sequences'] == [] and recovered['missing_sequences'] == [0]
    h.call('delete', h.capture)
    with Session(main.engine) as db:
        assert db.get(Quota, 1).stored_bytes == 0


def test_end_and_delete_conversation_remove_only_its_media(h):
    h.start(); h.upload()
    assert control(h.client, h.identifier, 'end').status_code == 200
    assert h.inspect()['stop_reason'] == 'conversation_ended'
    item = session(h.client, h.identifier)
    assert h.client.request('DELETE', '/conversations/'+h.identifier,
        json={'expected_version': item['version']}).status_code == 200
    with Session(main.engine) as db:
        for model in (Recording, Block, Gap):
            assert not db.exec(select(model)).all()
        assert db.get(Quota, 1).stored_bytes == 0
