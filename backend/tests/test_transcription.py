import httpx
import pytest

from app.transcription import TranscriptionError, VoiceStudioEvaluation, normalize_transcript


WAV = b'RIFF' + b'\x00' * 4 + b'WAVE' + b'\x00' * 40


def test_unknown_speaker_is_not_inferred_from_turn_or_upstream():
    result = normalize_transcript({'text': 'Olá', 'segments': [
        {'text': 'Olá', 'start': 0, 'end': 1, 'speaker': 'turn-owner'}]}, 2)
    assert result.segments[0].speaker is None
    assert result.segments[0].start_seconds == 0
    assert result.warnings == ('speakers_unidentified',)


@pytest.mark.parametrize('start,end', [(None, 1), (1, None), (-1, 1), (2, 1),
                                       (0, 4), (False, 1), (0, float('nan'))])
def test_invalid_timing_is_unknown_not_zero(start, end):
    result = normalize_transcript({'text': 'Fala', 'segments': [
        {'text': 'Fala', 'start': start, 'end': end}]}, 3)
    assert result.segments[0].start_seconds is None
    assert result.segments[0].end_seconds is None
    assert 'timing_unavailable' in result.warnings


def test_text_only_preserves_unknown_timing_and_ignores_refinement():
    result = normalize_transcript({'text': 'O que foi dito', 'refined_text': 'Outra ideia'}, 10)
    assert result.text == result.segments[0].text == 'O que foi dito'
    assert result.segments[0].start_seconds is None


@pytest.mark.parametrize('url', ['https://api.example.com', 'http://127.0.0.1.evil.test',
    'http://127.0.0.1@evil.test', 'http://user:secret@localhost',
    'http://localhost?key=secret', 'http://localhost/#fragment', 'http://localhost/redirect',
    'http://localhost:0', 'http://localhost:invalid', 'http://[invalid'])
def test_remote_and_ambiguous_endpoints_rejected(url):
    with pytest.raises(TranscriptionError, match='loopback_required'):
        VoiceStudioEvaluation(url)


def test_metadata_only_discovery_never_calls_health_or_uploads():
    requests = []
    def respond(request):
        requests.append((request.method, request.url.path))
        return httpx.Response(200, json={})
    VoiceStudioEvaluation(transport=httpx.MockTransport(respond)).discovery()
    assert requests == [('GET', '/.well-known/voicestudio-speech'), ('GET', '/engines/asr')]


def test_no_request_without_explicit_local_review():
    def unexpected(request):
        pytest.fail('Audio sent before engine review')
    adapter = VoiceStudioEvaluation(transport=httpx.MockTransport(unexpected))
    with pytest.raises(TranscriptionError, match='local_engine_review_required'):
        adapter.transcribe_synthetic(WAV, 2)


def test_multipart_reference_mode_no_refinement_or_retry():
    calls = []
    def respond(request):
        calls.append(request)
        body = request.read()
        assert request.url.path == '/transcribe'
        for name, value in [('language', 'pt'), ('mode', 'reference'), ('refine', 'false')]:
            assert f'name="{name}"\r\n\r\n{value}'.encode() in body
        assert b'name="audio"; filename="synthetic.wav"' in body
        return httpx.Response(200, json={'text': 'Olá'})
    result = VoiceStudioEvaluation(transport=httpx.MockTransport(respond)).transcribe_synthetic(
        WAV, 2, local_engine_reviewed=True)
    assert result.text == 'Olá'
    assert len(calls) == 1


@pytest.mark.parametrize('status,code', [(302, 'service_unavailable'), (401, 'access_denied'),
    (403, 'access_denied'), (409, 'model_not_ready'), (429, 'busy'), (500, 'service_unavailable')])
def test_upstream_failures_are_safe_no_redirect_fallback_or_retry(status, code):
    calls = []
    def respond(request):
        calls.append(request)
        return httpx.Response(status, headers={'Location': 'https://example.com'}, text='private upstream detail')
    with pytest.raises(TranscriptionError, match=code):
        VoiceStudioEvaluation(transport=httpx.MockTransport(respond)).transcribe_synthetic(
            WAV, 2, local_engine_reviewed=True)
    assert len(calls) == 1


def test_oversized_response_is_rejected():
    adapter = VoiceStudioEvaluation(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, content=b'x' * (1024 * 1024 + 1))))
    with pytest.raises(TranscriptionError, match='response_too_large'):
        adapter.discovery()


@pytest.mark.parametrize('payload', [[], {'text': None}, {'text': 'Oi', 'segments': {}},
                                    {'text': 'Oi', 'segments': [{'text': None}]}])
def test_malformed_response_does_not_become_transcript(payload):
    with pytest.raises(TranscriptionError, match='invalid_response'):
        normalize_transcript(payload, 2)


def test_unavailable_service_does_not_leak_credentials():
    def respond(request):
        raise httpx.ConnectError('secret server info', request=request)
    with pytest.raises(TranscriptionError) as error:
        VoiceStudioEvaluation(api_key='private-key', transport=httpx.MockTransport(respond)).discovery()
    assert str(error.value) == 'service_unavailable'
