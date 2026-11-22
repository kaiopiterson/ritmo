"""Prepare isolated synthetic QA configuration, checking its loopback port first."""
import json
from pathlib import Path
import socket
from uuid import uuid4
from cryptography.fernet import Fernet

root = Path(__file__).resolve().parents[1]
directory = root/'test-results'
directory.mkdir(exist_ok=True)
metadata = directory/'audio-qa.json'
if metadata.exists():
    raise SystemExit('Já existe uma configuração QA. Confira/encerre somente esse projeto antes de criar outra.')
port = None
for candidate in (3211, 3212, 3213):
    with socket.socket() as probe:
        try:
            probe.bind(('127.0.0.1', candidate))
        except OSError:
            continue
        port = candidate
        break
if port is None:
    raise SystemExit('Nenhuma porta de teste disponível.')
project = 'ritmo-audio-qa-'+uuid4().hex[:8]
(directory/'audio-qa.env').write_text(f'COMPOSE_PROJECT_NAME={project}\nRITMO_QA_PORT={port}\nRITMO_QA_AUDIO_KEY={Fernet.generate_key().decode()}\n', encoding='utf-8')
metadata.write_text(json.dumps({'project': project, 'port': port, 'url': f'http://127.0.0.1:{port}'}), encoding='utf-8')
print(f'QA isolado preparado: {project}, loopback {port}. Chave efêmera não exibida.')
