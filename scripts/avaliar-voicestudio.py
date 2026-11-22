"""Manual host-only evaluation, never starts services or downloads models."""
import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from app.transcription import TranscriptionError, VoiceStudioEvaluation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:3900')
    parser.add_argument('--transcrever-amostra-sintetica', action='store_true')
    parser.add_argument('--motor-local-verificado', action='store_true')
    args = parser.parse_args()
    directory = ROOT / 'test-results' / 'voicestudio'
    directory.mkdir(parents=True, exist_ok=True)
    report = {'client_started_service': False, 'client_requested_model_download': False,
              'microphone_used': False, 'user_audio_used': False,
              'transcription_requested': False}
    try:
        client = VoiceStudioEvaluation(args.url, api_key=os.getenv('RITMO_VOICESTUDIO_API_KEY'))
        discovery = client.discovery()
        # Only retain necessary engine identifiers, not arbitrary server config.
        engines = discovery['asr']
        report.update(active_engine=engines.get('active'), active_model=engines.get('active_model'),
                      discovery_available=True)
        if args.transcrever_amostra_sintetica:
            if not args.motor_local_verificado:
                raise TranscriptionError('local_engine_review_required')
            sample = ROOT / 'test-results' / 'transcricao-local' / 'amostra-sintetica.wav'
            baseline = json.loads(sample.with_name('benchmark.json').read_text(encoding='utf-8-sig'))
            if baseline.get('synthetic_audio') is not True or baseline.get('microphone_used') is not False:
                raise TranscriptionError('synthetic_baseline_required')
            with wave.open(str(sample), 'rb') as wav:
                duration = wav.getnframes() / wav.getframerate()
            audio = sample.read_bytes()
            started = time.perf_counter()
            report['transcription_requested'] = True
            transcript = client.transcribe_synthetic(audio, duration, local_engine_reviewed=True)
            elapsed = time.perf_counter() - started
            report.update(audio_sha256=hashlib.sha256(audio).hexdigest(), audio_seconds=duration,
                          processing_seconds=round(elapsed, 3), real_time_factor=round(elapsed / duration, 3),
                          expected=baseline['expected'], transcript=asdict(transcript),
                          limitation='Uma voz sintética; não valida conversa, ruído ou falantes.')
        report['status'] = 'ok'
    except TranscriptionError as exc:
        report.update(status='not_ready', reason=exc.code)
    except (OSError, ValueError, wave.Error, KeyError):
        report.update(status='not_ready', reason='synthetic_baseline_unavailable')
    (directory / 'assessment.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key not in {'expected', 'transcript'}}, ensure_ascii=False))
    return 0 if report['status'] == 'ok' else 2


if __name__ == '__main__':
    raise SystemExit(main())
