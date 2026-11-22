"""Prepare a separate key without printing it. Does not start/recreate services."""
import argparse
from pathlib import Path
import os
import tempfile
from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--habilitar', action='store_true')
    parser.add_argument('--pausar', action='store_true')
    args = parser.parse_args()
    if args.habilitar and args.pausar:
        raise SystemExit('Escolha apenas habilitar ou pausar.')
    destination = ROOT / '.env.audio'
    existing = destination.read_text(encoding='utf-8-sig').splitlines() if destination.exists() else []
    values = {}
    for line in existing:
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1); values[key] = value
    key = values.get('AUDIO_STORAGE_KEY')
    if key:
        try:
            Fernet(key.encode())
        except ValueError:
            raise SystemExit('Chave existente inválida. Nenhuma chave foi substituída.') from None
    elif destination.exists():
        raise SystemExit('Configuração existente sem chave válida. Nenhuma chave nova foi criada.')
    else:
        values['AUDIO_STORAGE_KEY'] = Fernet.generate_key().decode()
    values.setdefault('AUDIO_CAPTURE_ENABLED', 'false')
    if args.habilitar:
        values['AUDIO_CAPTURE_ENABLED'] = 'true'
    if args.pausar:
        values['AUDIO_CAPTURE_ENABLED'] = 'false'
    values.update(AUDIO_MAINTENANCE_ENABLED='true', AUDIO_BACKUP_POLICY='exclude_payloads')
    descriptor, temporary = tempfile.mkstemp(prefix='.env.audio.tmp-', dir=ROOT)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
            stream.write('# Chave privada de áudio do Ritmo. Não incluir no repositório.\n')
            for name, value in values.items():
                stream.write(f'{name}={value}\n')
            stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    print('Configuração de áudio preparada; chave preservada e não exibida. Nenhum serviço foi alterado.')


if __name__ == '__main__':
    main()
