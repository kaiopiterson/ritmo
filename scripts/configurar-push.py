"""Create the Web Push (VAPID) key in .env.push without printing or rotating it.

Rotating the key invalidates every device subscription, so an existing key is kept.
"""
from pathlib import Path
import base64
import re
import sys

from cryptography.hazmat.primitives.asymmetric import ec

root = Path(__file__).resolve().parent.parent
path = root / '.env.push'
text = path.read_text(encoding='utf-8-sig') if path.exists() else (root / '.env.push.example').read_text(encoding='utf-8')
match = re.search(r'^VAPID_PRIVATE_KEY=(.*)$', text, re.M)
if match and match.group(1).strip():
    print('Chave de push existente preservada; nenhuma inscrição foi invalidada.')
else:
    secret = ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value.to_bytes(32, 'big')
    line = 'VAPID_PRIVATE_KEY=' + base64.urlsafe_b64encode(secret).rstrip(b'=').decode()
    text = re.sub(r'^VAPID_PRIVATE_KEY=.*$', line, text, flags=re.M) if match else text.rstrip() + '\n' + line + '\n'
    path.write_text(text, encoding='utf-8')
    print('Chave de push criada em .env.push; nenhum segredo exibido.')
if not re.search(r'^VAPID_SUBJECT=(mailto:|https://)\S+', text, re.M):
    print('Preencha VAPID_SUBJECT em .env.push (mailto:seu-email ou https://seu-site) antes de reiniciar a API.')
    sys.exit(1)
