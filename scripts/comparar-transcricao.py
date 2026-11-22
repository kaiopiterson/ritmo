"""Compare the VoiceStudio synthetic reports with a fresh offline whisper.cpp run.

Does not start VoiceStudio, use a microphone, download, or accept user audio paths.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
import wave

ROOT = Path(__file__).resolve().parents[1]


def words(text):
    return re.findall(r'\w+', text.casefold())


def main():
    output = ROOT / 'test-results' / 'voicestudio'
    sample = ROOT / 'test-results' / 'transcricao-local' / 'amostra-sintetica.wav'
    audio_hash = hashlib.sha256(sample.read_bytes()).hexdigest()
    reports = [json.loads((output / name).read_text(encoding='utf-8-sig'))
               for name in ('first-request.json', 'assessment.json')]
    baseline = json.loads(sample.with_name('benchmark.json').read_text(encoding='utf-8-sig'))
    if not baseline.get('synthetic_audio') or baseline.get('microphone_used'):
        raise RuntimeError('Synthetic baseline required')
    if any(item.get('status') != 'ok' or item.get('audio_sha256') != audio_hash for item in reports):
        raise RuntimeError('Both successful reports must use this exact synthetic sample')
    tools = ROOT / '.local-tools' / 'whisper-v1.9.0'
    executable = next(tools.rglob('whisper-cli.exe'))
    model = tools / 'ggml-base.bin'
    provenance = json.loads((tools / 'provenance.json').read_text(encoding='utf-8-sig'))
    if hashlib.sha256(model.read_bytes()).hexdigest() != provenance['model_sha256']:
        raise RuntimeError('Model hash changed; do not execute')
    with wave.open(str(sample), 'rb') as wav:
        duration = wav.getnframes() / wav.getframerate()
    prefix = output / 'whisper-repeat'
    started = time.perf_counter()
    with (output / 'whisper-stdout.log').open('wb') as stdout, (output / 'whisper-stderr.log').open('wb') as stderr:
        subprocess.run(
            [str(executable), '-m', str(model), '-f', str(sample), '-l', 'pt',
             '-t', '2', '-ng', '-otxt', '-of', str(prefix)],
            stdout=stdout, stderr=stderr, timeout=120,
            creationflags=(getattr(subprocess, 'CREATE_NO_WINDOW', 0)
                           | getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)),
            check=True,
        )
    elapsed = time.perf_counter() - started
    transcript = prefix.with_suffix('.txt').read_text(encoding='utf-8-sig').strip()
    expected_words = words(baseline['expected'])
    report = {
        'synthetic_audio_only': True, 'audio_sha256': audio_hash, 'audio_seconds': duration,
        'microphone_used': False, 'cloud_transcription_requested': False,
        'voicestudio': [
            {'request_number': index + 1, 'engine': item['active_engine'], 'model': item['active_model'],
             'processing_seconds': item['processing_seconds'], 'real_time_factor': item['real_time_factor'],
             'text': item['transcript']['text'],
             'literal_words_match': words(item['transcript']['text']) == expected_words}
            for index, item in enumerate(reports)],
        'whisper_cpp': {'model': 'base multilingual', 'threads': 2, 'gpu': False,
                        'processing_seconds': round(elapsed, 3),
                        'real_time_factor': round(elapsed / duration, 3),
                        'text': transcript, 'literal_words_match': words(transcript) == expected_words},
        'limitations': [
            'Different models and runtimes; not an engine-only comparison.',
            'One synthetic voice, no overlapping speakers or noise.',
            'Literal comparison ignores punctuation/case but preserves number spelling.',
            'Two HTTP requests do not imply model weights stayed loaded between calls.',
            'No concurrency or sustained resource benchmark.',
        ],
    }
    (output / 'comparison.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({'audio_seconds': duration, 'whisper_cpp_seconds': round(elapsed, 3),
                      'voicestudio_seconds': [item['processing_seconds'] for item in reports]}))


if __name__ == '__main__':
    main()
