import pytest
from sqlmodel import Session, select
from app import main, conversation_audio
from app.models import ConversationAudioConsent, ConversationAudioEvent
from test_app import client
from test_conversations import conversation, session, control
from test_conversation_access import identity, be, pair, invite, accept, revoke


def audio(c, identifier):
    return session(c, identifier)['access']['audio']


def body(c, identifier, **changes):
    state = session(c, identifier)
    return {'expected_access_version': state['access']['version'],
            'expected_consent_version': state['access']['audio']['version'],
            'policy_version': state['access']['audio']['policy']['version'],
            'allow_recording': True, 'allow_transcription': True, 'confirm_policy': True, **changes}


def save(c, identifier, **changes):
    return c.post(f'/conversations/{identifier}/audio-consent', json=body(c, identifier, **changes))


def withdraw(c, identifier):
    return c.delete(f'/conversations/{identifier}/audio-consent')


def test_no_audio_consent_from_private_or_invited_session(client):
    identity(client, 'owner@example.com')
    identifier, _ = conversation(client)
    assert save(client, identifier).status_code == 409
    invite(client, identifier)
    assert save(client, identifier).status_code == 409
    assert not audio(client, identifier)['self']['recording']


@pytest.mark.parametrize('changes,status', [({'confirm_policy': False}, 400),
    ({'allow_recording': False}, 400), ({'policy_version': 999}, 409),
    ({'expected_access_version': 999}, 409), ({'expected_consent_version': 999}, 409)])
def test_policy_and_own_explicit_choices_required(client, changes, status):
    identifier, _, _, _ = pair(client)
    assert save(client, identifier, **changes).status_code == status
    assert not audio(client, identifier)['self']['recording']


def test_independent_choices_cannot_consent_for_other_and_never_enable_capture(client, monkeypatch):
    identifier, owner, partner, _ = pair(client)
    assert save(client, identifier, allow_transcription=False, user_id='owner@example.com').status_code == 200
    p = audio(client, identifier)
    assert p['self']['recording'] and not p['self']['transcription']
    assert not p['other']['recording']
    be(client, owner)
    assert save(client, identifier).status_code == 200
    state = session(client, identifier)
    assert state['status'] == 'draft' and state['capture_mode'] == 'none'
    assert state['access']['audio']['self']['transcription']
    assert not state['access']['audio']['other']['transcription']
    assert not state['access']['audio']['capture_available']
    assert not state['access']['audio_authorized']
    monkeypatch.setenv('AUDIO_CAPTURE_ENABLED', 'true')
    assert not audio(client, identifier)['capture_available']
    assert client.post(f'/conversations/{identifier}/audio/start', json={}).status_code == 404
    assert client.get('/state').json()['timer']['phase'] == 'idle'


def test_repeated_save_does_not_duplicate_audit_and_stale_form_rejected(client):
    identifier, _, _, _ = pair(client)
    old = body(client, identifier)
    assert save(client, identifier).status_code == 200
    assert save(client, identifier).status_code == 200
    assert len(audio(client, identifier)['events']) == 1
    assert client.post(f'/conversations/{identifier}/audio-consent', json=old).status_code == 409


def test_withdrawal_independent_of_turn_and_old_consent_versions(client):
    identifier, owner, partner, _ = pair(client)
    assert save(client, identifier).status_code == 200
    be(client, owner)
    assert save(client, identifier).status_code == 200
    assert control(client, identifier, 'start').status_code == 200
    be(client, partner)
    assert withdraw(client, identifier).status_code == 200
    state = session(client, identifier)
    assert state['status'] == 'running'  # Consent and turn clocks are independent.
    assert not state['access']['audio']['self']['recording']
    assert state['access']['audio']['other']['recording']
    count = len(state['access']['audio']['events'])
    assert withdraw(client, identifier).status_code == 200
    assert len(audio(client, identifier)['events']) == count


def test_revoking_and_relinking_invalidates_both_and_rejects_old_forms(client):
    identifier, owner, partner, _ = pair(client)
    assert save(client, identifier).status_code == 200
    be(client, owner)
    assert save(client, identifier).status_code == 200
    old = body(client, identifier)
    assert revoke(client, identifier).status_code == 200
    assert not audio(client, identifier)['self']['recording']
    be(client, partner)
    assert withdraw(client, identifier).status_code == 404
    be(client, owner)
    token = invite(client, identifier)
    third = identity(client, 'third@example.com')
    assert accept(client, token).status_code == 200
    state = audio(client, identifier)
    assert not state['self']['recording'] and not state['other']['recording'] and not state['events']
    be(client, owner)
    assert client.post(f'/conversations/{identifier}/audio-consent', json=old).status_code == 409


def test_policy_update_requires_new_choices_from_both(client, monkeypatch):
    identifier, owner, partner, _ = pair(client)
    assert save(client, identifier).status_code == 200
    be(client, owner)
    assert save(client, identifier).status_code == 200
    monkeypatch.setattr(conversation_audio, 'POLICY_VERSION', 3)
    monkeypatch.setattr(conversation_audio, 'POLICY', {**conversation_audio.POLICY, 'version': 3})
    state = audio(client, identifier)
    assert not state['self']['recording'] and not state['other']['recording']
    assert save(client, identifier).status_code == 200
    assert audio(client, identifier)['self']['recording']
    assert not audio(client, identifier)['other']['recording']


def test_outsider_and_ai_cannot_read_or_change_consent(client):
    identifier, owner, _, _ = pair(client)
    assert save(client, identifier).status_code == 200
    outsider = identity(client, 'outsider@example.com')
    assert client.post(f'/conversations/{identifier}/audio-consent', json={}).status_code == 422
    assert client.post(f'/conversations/{identifier}/audio-consent', json={
        'expected_access_version': 0, 'expected_consent_version': 0, 'policy_version': 1}).status_code == 404
    assert withdraw(client, identifier).status_code == 404
    assert client.get('/state').json()['conversations'] == []
    be(client, owner)
    context = client.get('/assistant/context').text
    assert 'audio_consent' not in context and 'audio_retention_days' not in context


def test_delete_cleans_audio_metadata_only(client):
    identifier, _, _, _ = pair(client)
    assert save(client, identifier).status_code == 200
    item = session(client, identifier)
    assert client.request('DELETE', '/conversations/'+identifier, json={'expected_version': item['version']}).status_code == 200
    with Session(main.engine) as db:
        assert not db.exec(select(ConversationAudioConsent)).all()
        assert not db.exec(select(ConversationAudioEvent)).all()
