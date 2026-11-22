"""Generate one stable server encryption key without printing it or rotating it."""
from pathlib import Path
import re
from cryptography.fernet import Fernet

root = Path(__file__).resolve().parent.parent
path = root / '.env'
text = path.read_text(encoding='utf-8-sig')
match = re.search(r'^AI_ENCRYPTION_KEY=(.*)$', text, re.M)
if match and match.group(1).strip():
    Fernet(match.group(1).strip().encode())
    print('Chave de proteção existente preservada.')
else:
    line = 'AI_ENCRYPTION_KEY=' + Fernet.generate_key().decode()
    updated = re.sub(r'^AI_ENCRYPTION_KEY=.*$', line, text, flags=re.M) if match else text.rstrip() + '\n' + line + '\n'
    path.write_text(updated, encoding='utf-8')
    print('Chave de proteção criada no .env privado; nenhum segredo exibido.')
