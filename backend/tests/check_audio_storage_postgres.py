"""Real transaction races, only in the isolated restored ritmo_check database."""
import hashlib
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from cryptography.fernet import Fernet
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlmodel import Session

from app import main, audio_storage as storage, conversation_audio
from app.models import LoginSession, User, AudioStorageQuota as Quota

assert main.engine.dialect.name == 'postgresql'
assert os.environ.get('DATABASE_URL', '').endswith('/ritmo_check'), 'Isolated database required'
os.environ['AUDIO_STORAGE_KEY'] = Fernet.generate_key().decode()
storage.capture_enabled = lambda: True
conversation_audio.POLICY_VERSION = 2
conversation_audio.POLICY = {**conversation_audio.POLICY, 'version': 2}
HEADERS = {'Origin': 'http://localhost:3210', 'X-Ritmo-Client': 'web'}
PAYLOAD = b'opaque synthetic storage test; no human audio'


def must(response):
    assert response.status_code == 200, f'Unexpected status {response.status_code}'
    return response.json()


def item(client, identifier):
    return next(row for row in must(client.get('/state'))['conversations'] if row['id'] == identifier)


def pair(owner, partner):
    identifier = must(owner.post('/conversations', json={'request_id': str(uuid4()),
        'participant_a': 'QA A', 'participant_b': 'QA B', 'topic': 'QA synthetic storage'}))['id']
    token = must(owner.post(f'/conversations/{identifier}/invitation', json={
        'owner_slot': 0, 'expected_version': 0, 'confirm_shared_access': True}))['token']
    must(partner.post('/conversations/invitations/accept', json={'token': token, 'confirm_shared_access': True}))
    for client in (owner, partner):
        state = item(client, identifier)
        must(client.post(f'/conversations/{identifier}/audio-consent', json={
            'expected_access_version': state['access']['version'], 'expected_consent_version': 0,
            'policy_version': 2, 'allow_recording': True, 'allow_transcription': False, 'confirm_policy': True}))
    must(owner.post(f'/conversations/{identifier}/control', json={
        'action': 'start', 'expected_version': item(owner, identifier)['version']}))
    return identifier


def call(client, conversation_id, method, *args):
    try:
        with Session(main.engine) as db:
            login = db.get(LoginSession, hashlib.sha256(client.cookies.get('ritmo_session').encode()).hexdigest())
            user = db.get(User, login.user_id)
            result = getattr(storage.AudioStore(db, user), method)(conversation_id, *args)
            db.commit()
            return 200, result
    except HTTPException as error:
        return error.status_code, None


def race(first, second):
    gate = Barrier(2)
    def run(fn):
        gate.wait(timeout=10)
        return fn()
    with ThreadPoolExecutor(max_workers=2) as pool:
        left, right = pool.submit(run, first), pool.submit(run, second)
        return left.result(timeout=25), right.result(timeout=25)


with TestClient(main.app, headers=HEADERS) as a, TestClient(main.app, headers=HEADERS) as b, \
     TestClient(main.app, headers=HEADERS) as c, TestClient(main.app, headers=HEADERS) as d:
    for client in (a, b, c, d):
        must(client.post('/auth/register', json={'accept_terms_version': 1, 'email': 'qa-store-'+str(uuid4())+'@example.invalid',
            'password': str(uuid4()), 'name': 'QA synthetic storage'}))
    first, second = pair(a, b), pair(c, d)
    rec_a, rec_b = str(uuid4()), str(uuid4())
    token_a, token_b = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    one, two = race(lambda: call(a, first, 'start', rec_a, token_a, 'audio/webm;codecs=opus'),
                    lambda: call(b, first, 'start', rec_b, token_b, 'audio/webm;codecs=opus'))
    assert sorted([one[0], two[0]]) == [200, 409]
    writer, recording, writer_token = (a, rec_a, token_a) if one[0] == 200 else (b, rec_b, token_b)
    rec_c, token_c = str(uuid4()), secrets.token_urlsafe(32)
    assert call(c, second, 'start', rec_c, token_c, 'audio/webm;codecs=opus')[0] == 200
    one, two = race(lambda: call(writer, first, 'upload', recording, writer_token, 0, 0, 1000, PAYLOAD),
                    lambda: call(writer, first, 'upload', recording, writer_token, 0, 0, 1000, PAYLOAD))
    assert one[0] == two[0] == 200
    assert sorted([one[1]['duplicate'], two[1]['duplicate']]) == [False, True]
    with Session(main.engine) as db:
        charged = db.get(Quota, 1).stored_bytes
    assert charged > 0
    assert call(writer, first, 'delete', recording)[0] == 200
    # A new capture in the first conversation and one in an unrelated pair
    # must compete for the same global budget under real row locks.
    rec_new, token_new = str(uuid4()), secrets.token_urlsafe(32)
    assert call(a, first, 'start', rec_new, token_new, 'audio/webm;codecs=opus')[0] == 200
    storage.MAX_GLOBAL_BYTES = charged
    one, two = race(lambda: call(a, first, 'upload', rec_new, token_new, 0, 0, 1000, PAYLOAD),
                    lambda: call(c, second, 'upload', rec_c, token_c, 0, 0, 1000, PAYLOAD))
    assert sorted([one[0], two[0]]) == [200, 413]
    with Session(main.engine) as db:
        assert db.get(Quota, 1).stored_bytes == charged
    assert call(a, first, 'delete', rec_new)[0] == 200
    assert call(c, second, 'delete', rec_c)[0] == 200
    storage.MAX_GLOBAL_BYTES = 64 * 1024 * 1024
    new_id, new_token = str(uuid4()), secrets.token_urlsafe(32)
    assert call(a, first, 'start', new_id, new_token, 'audio/webm;codecs=opus')[0] == 200
    uploaded, withdrawal = race(lambda: call(a, first, 'upload', new_id, new_token, 0, 0, 1000, PAYLOAD),
        lambda: b.delete(f'/conversations/{first}/audio-consent').status_code)
    assert uploaded[0] in (200, 409) and withdrawal == 200
    assert call(a, first, 'inspect', new_id)[1]['stop_reason'] == 'consent_withdrawn'
    assert call(a, first, 'upload', new_id, new_token, 1, 1000, 2000, PAYLOAD)[0] == 409
    assert call(a, first, 'delete', new_id)[0] == 200
    with Session(main.engine) as db:
        assert db.get(Quota, 1).stored_bytes == 0
print('PostgreSQL storage races passed: single writer, deduplication, global quota across unrelated accounts, withdrawal and cleanup.')
