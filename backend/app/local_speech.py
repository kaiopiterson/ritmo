"""Offline CPU inference. No SDK/network/provider fallback. Inputs stay in tempfs."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import wave

MODEL_HASH = '60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe'
PLAYBACK_SLOTS = threading.BoundedSemaphore(2)


@lru_cache(maxsize=2)
def _verified_model(path, modified_ns, size):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest() == MODEL_HASH


def runtime_ready():
    try:
        model = Path(os.getenv('WHISPER_MODEL', '/nonexistent'))
        stat = model.stat()
        return bool(shutil.which('ffmpeg') and shutil.which(os.getenv('WHISPER_BIN', 'whisper-cli'))
                    and _verified_model(str(model), stat.st_mtime_ns, stat.st_size))
    except OSError:
        return False


def media_for_playback(media, mime_type):
    """Finalize the container/index so browser metadata and seeking are usable."""
    container = {'audio/webm;codecs=opus': ('matroska', 'webm'),
                 'audio/ogg;codecs=opus': ('ogg', 'ogg')}.get(mime_type)
    if not container or len(media) > 8*1024*1024 or not PLAYBACK_SLOTS.acquire(blocking=False):
        raise RuntimeError('playback_unavailable')
    try:
        base = '/dev/shm' if Path('/dev/shm').is_dir() else None
        with tempfile.TemporaryDirectory(prefix='ritmo-playback-', dir=base) as directory:
            source, output = Path(directory)/'input.media', Path(directory)/('output.'+container[1])
            source.write_bytes(media)
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-protocol_whitelist', 'file,pipe',
                '-threads', '1', '-f', container[0], '-i', str(source), '-map', '0:a:0',
                '-t', '600', '-c:a', 'copy', '-y', str(output)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=True)
            if output.stat().st_size > 8*1024*1024:
                raise RuntimeError('playback_unavailable')
            return output.read_bytes()
    except (subprocess.SubprocessError, OSError):
        raise RuntimeError('playback_unavailable') from None
    finally:
        PLAYBACK_SLOTS.release()


def transcribe_media(media, mime_type='audio/webm;codecs=opus'):
    if not runtime_ready() or len(media) > 8 * 1024 * 1024:
        raise RuntimeError('speech_runtime_unavailable')
    # /dev/shm is memory-backed on the Linux service; no plaintext audio in its volume.
    base = '/dev/shm' if Path('/dev/shm').is_dir() else None
    with tempfile.TemporaryDirectory(prefix='ritmo-speech-', dir=base) as directory:
        folder = Path(directory)
        source, wav, prefix = folder/'input.media', folder/'input.wav', folder/'output'
        source.write_bytes(media)
        try:
            container = {'audio/webm;codecs=opus': 'matroska', 'audio/ogg;codecs=opus': 'ogg'}.get(mime_type)
            if not container:
                raise RuntimeError('invalid_audio')
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-protocol_whitelist', 'file,pipe',
                '-threads', '1', '-f', container, '-i', str(source), '-t', '601', '-vn', '-ac', '1', '-ar', '16000',
                '-c:a', 'pcm_s16le', '-y', str(wav)], stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=45, check=True)
            if wav.stat().st_size > 20 * 1024 * 1024:
                raise RuntimeError('invalid_audio')
            with wave.open(str(wav), 'rb') as stream:
                duration = stream.getnframes()/stream.getframerate()
            if not 0 < duration <= 600:
                raise RuntimeError('invalid_audio')
            subprocess.run([os.getenv('WHISPER_BIN', 'whisper-cli'), '-m', os.environ['WHISPER_MODEL'],
                '-f', str(wav), '-l', 'pt', '-t', '2', '-ng', '-oj', '-of', str(prefix)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180, check=True)
            result = json.loads(prefix.with_suffix('.json').read_text(encoding='utf-8'))
            segments = []
            for index, segment in enumerate(result.get('transcription', [])):
                offsets = segment.get('offsets', {})
                start, end = offsets.get('from'), offsets.get('to')
                if (type(start) is not int or type(end) is not int or not 0 <= start <= end <= duration*1000+100):
                    start = end = None
                text = str(segment.get('text', '')).strip()[:4000]
                segments.append({'index': index, 'start_ms': start, 'end_ms': end,
                    'original_text': text, 'text': text, 'speaker': None})
            if len(segments) > 1500:
                raise RuntimeError('invalid_audio')
            return {'segments': segments, 'duration_seconds': duration, 'engine': 'whisper.cpp/base',
                    'warnings': ['Falantes não identificados. Revise a transcrição; ela pode conter erros.']}
        except (subprocess.SubprocessError, OSError, ValueError, wave.Error) as exc:
            raise RuntimeError('local_transcription_failed') from None
