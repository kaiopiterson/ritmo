"""Disposable loopback test server. Never imported by production application."""
import os
from pathlib import Path
import sys
import tempfile

if os.getenv('RITMO_E2E') != '1':
    raise SystemExit('Set RITMO_E2E=1 for the disposable test server.')

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
with tempfile.TemporaryDirectory(prefix='ritmo-e2e-') as directory:
    for key in ('OPENAI_API_KEY', 'GROQ_API_KEY', 'AI_ENCRYPTION_KEY', 'AUDIO_STORAGE_KEY'):
        os.environ.pop(key, None)
    os.environ.update(
        DATABASE_URL='sqlite:///' + (Path(directory) / 'test.db').as_posix(),
        APP_ORIGIN='http://127.0.0.1:4173', COOKIE_SECURE='false',
        AI_PROVIDER='local', ALLOW_REGISTRATION='true',
        AUDIO_CAPTURE_ENABLED='false', AUDIO_MAINTENANCE_ENABLED='false',
    )
    from app import ai, main
    import uvicorn

    original = ai.LocalProvider.respond

    def respond(self, message, context, history):
        if '[e2e-register]' not in message:
            return original(self, message, context, history)
        return ai.AssistantReply(reply='Revise esta atividade antes de registrar.', registration={
            'routine_name': None, 'routine_id': None, 'activities': [{
                'title': 'Leitura de demonstração', 'minutes': 30, 'break_minutes': 5,
                'priority': 2, 'scheduled_for': None,
            }],
        })

    ai.LocalProvider.respond = respond

    # Every browser test creates its own account. The disposable server raises only the global
    # registration ceiling so the whole suite fits in one 10-minute window; per-e-mail limits stay.
    original_throttle = main.throttle

    def throttle(key, limit):
        return original_throttle(key, 1000 if key == ('register-global',) else limit)

    main.throttle = throttle
    try:
        uvicorn.run(main.app, host='127.0.0.1', port=8173, proxy_headers=False, workers=1)
    finally:
        main.engine.dispose()
