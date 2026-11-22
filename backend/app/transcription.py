"""Host-only evaluation adapter. Not wired to routes, timers or conversations.

An operator must verify the selected VoiceStudio engine is local before uploading.
No fallback provider, retry, recording, speaker inference or remote refinement.
"""
from dataclasses import dataclass
import json
import math
from urllib.parse import urlsplit

import httpx


class TranscriptionError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class TranscriptSegment:
    text: str
    start_seconds: float | None
    end_seconds: float | None
    speaker: None = None


@dataclass(frozen=True)
class Transcript:
    text: str
    segments: tuple[TranscriptSegment, ...]
    language: str | None
    engine: str | None
    warnings: tuple[str, ...]


def _seconds(value):
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        return None
    return float(value) if math.isfinite(value) and value >= 0 else None


def normalize_transcript(payload: dict, duration_seconds: float) -> Transcript:
    """Missing/invalid timing stays unknown; a turn never supplies a speaker."""
    if not isinstance(payload, dict) or not isinstance(payload.get('text'), str):
        raise TranscriptionError('invalid_response')
    if _seconds(duration_seconds) is None or duration_seconds <= 0:
        raise TranscriptionError('invalid_duration')
    raw_segments = payload.get('segments', [])
    if not isinstance(raw_segments, list) or len(raw_segments) > 10000:
        raise TranscriptionError('invalid_response')
    segments = []
    warnings = ['speakers_unidentified']
    for raw in raw_segments:
        if not isinstance(raw, dict) or not isinstance(raw.get('text'), str):
            raise TranscriptionError('invalid_response')
        start, end = _seconds(raw.get('start')), _seconds(raw.get('end'))
        if start is None or end is None or end < start or end > duration_seconds:
            start = end = None
            if 'timing_unavailable' not in warnings:
                warnings.append('timing_unavailable')
        segments.append(TranscriptSegment(raw['text'].strip(), start, end))
    if payload['text'].strip() and not segments:
        segments.append(TranscriptSegment(payload['text'].strip(), None, None))
        warnings.append('timing_unavailable')
    return Transcript(
        payload['text'].strip(), tuple(segments),
        payload.get('language') if isinstance(payload.get('language'), str) else None,
        payload.get('engine') if isinstance(payload.get('engine'), str) else None,
        tuple(warnings),
    )


class VoiceStudioEvaluation:
    """Loopback-only diagnostic client; deliberately unusable from Docker bridge."""

    def __init__(self, base_url='http://127.0.0.1:3900', *, api_key=None, transport=None):
        try:
            url = urlsplit(base_url)
            port = url.port
        except ValueError:
            raise TranscriptionError('loopback_required') from None
        if (url.scheme != 'http' or url.hostname not in {'127.0.0.1', 'localhost', '::1'}
                or url.username or url.password or url.query or url.fragment
                or url.path not in {'', '/'} or port == 0):
            raise TranscriptionError('loopback_required')
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.transport = transport

    def _request(self, method, path, **kwargs):
        headers = {'Authorization': f'Bearer {self.api_key}'} if self.api_key else {}
        try:
            with httpx.Client(
                base_url=self.base_url, headers=headers, trust_env=False,
                follow_redirects=False, transport=self.transport,
                timeout=httpx.Timeout(120, connect=3, pool=3),
            ) as client:
                with client.stream(method, path, **kwargs) as response:
                    if response.status_code != 200:
                        code = {401: 'access_denied', 403: 'access_denied',
                                409: 'model_not_ready', 429: 'busy'}.get(
                                    response.status_code, 'service_unavailable')
                        raise TranscriptionError(code)
                    content = bytearray()
                    for chunk in response.iter_bytes(chunk_size=65536):
                        content.extend(chunk)
                        if len(content) > 1024 * 1024:
                            raise TranscriptionError('response_too_large')
                    result = json.loads(content)
                    if not isinstance(result, dict):
                        raise TranscriptionError('invalid_response')
                    return result
        except (httpx.HTTPError, ValueError) as exc:
            code = 'invalid_response' if isinstance(exc, ValueError) else 'service_unavailable'
            raise TranscriptionError(code) from None

    def discovery(self):
        """Metadata only. No engine health endpoints: some spawn sidecars."""
        capabilities = self._request('GET', '/.well-known/voicestudio-speech')
        engines = self._request('GET', '/engines/asr')
        return {'capabilities': capabilities, 'asr': engines}

    def transcribe_synthetic(self, audio: bytes, duration_seconds: float, *, local_engine_reviewed=False):
        if not local_engine_reviewed:
            raise TranscriptionError('local_engine_review_required')
        if (not isinstance(audio, bytes) or len(audio) < 44 or len(audio) > 5 * 1024 * 1024
                or audio[:4] != b'RIFF' or audio[8:12] != b'WAVE'):
            raise TranscriptionError('synthetic_wav_required')
        if _seconds(duration_seconds) is None or not 0 < duration_seconds <= 120:
            raise TranscriptionError('invalid_duration')
        payload = self._request(
            'POST', '/transcribe', files={'audio': ('synthetic.wav', audio, 'audio/wav')},
            data={'language': 'pt', 'mode': 'reference', 'refine': 'false'},
        )
        return normalize_transcript(payload, duration_seconds)
