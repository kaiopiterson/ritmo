"""Prepare the authorized public origin and a reviewable recovery-script patch.

The deployed recovery script is read here; it is updated separately after parsing.
No credential contents are read or printed.
"""
from datetime import datetime
from pathlib import Path
import re
import shutil

root = Path(__file__).resolve().parent.parent
source = Path('E:/cortexlab/recuperar.ps1')
backup = root / '.private-backups' / datetime.now().strftime('%Y%m%d-%H%M%S')
backup.mkdir(parents=True, exist_ok=False)
shutil.copy2(root / '.env', backup / 'ritmo.env')
shutil.copy2(source, backup / 'recuperar.ps1')

env = (root / '.env').read_text(encoding='utf-8-sig')
values = {
    'APP_ORIGIN': 'https://ritmo.cortexlab.software',
    'COOKIE_SECURE': 'true',
    'CLOUDFLARED_CREDENTIALS_FILE': 'C:/Users/Kaio/.cloudflared/3b7937a9-5e81-4dd8-a04d-79bd3060e097.json',
}
for key, value in values.items():
    if re.search(rf'^{key}=', env, re.M):
        env = re.sub(rf'^{key}=.*$', f'{key}={value}', env, flags=re.M)
    else:
        env = env.rstrip() + f'\n{key}={value}\n'
(root / '.env').write_text(env, encoding='utf-8')

original_bytes = source.read_bytes()
text = original_bytes.decode('utf-8-sig')
newline = '\r\n' if '\r\n' in text else '\n'
text = text.replace('\r\n', '\n')
if '[4/5] Ritmo' not in text:
    for old, new in [('[1/4]', '[1/5]'), ('[2/4]', '[2/5]'), ('[3/4]', '[3/5]'), ('[4/4]', '[5/5]')]:
        text = text.replace(old, new)
    anchor = "    Write-Host '[5/5] Cloudflare Tunnel'"
    if text.count(anchor) != 1:
        raise RuntimeError('Recovery-script insertion point is ambiguous; original preserved.')
    section = """    Write-Host '[4/5] Ritmo - rotinas e tunel exclusivo'
    $ritmoRecovery = 'E:\\gestao-de-tempo\\assistente-rotinas\\scripts\\recuperar-ritmo.ps1'
    if (Test-Path -LiteralPath $ritmoRecovery) {
        & $ritmoRecovery
    } else {
        Write-Warning 'Recuperador do Ritmo nao encontrado. Projeto: E:\\gestao-de-tempo\\assistente-rotinas. Publico: https://ritmo.cortexlab.software'
    }
"""
    text = text.replace(anchor, section + anchor)
    target = "'https://ollama.cortexlab.software/'"
    if text.count(target) != 1:
        raise RuntimeError('URL-list insertion point is ambiguous; original preserved.')
    text = text.replace(target, target + ",'http://127.0.0.1:3210/api/health','https://ritmo.cortexlab.software/','https://ritmo.cortexlab.software/api/health'")

candidate = backup / 'recuperar-candidato.ps1'
candidate.write_bytes(text.replace('\n', newline).encode('utf-8-sig' if original_bytes.startswith(b'\xef\xbb\xbf') else 'utf-8'))
(root / '.private-backups' / 'ultimo-preparo.txt').write_text(str(backup), encoding='utf-8')
print(f'Backups privados e script candidato: {backup}')
print('Origem HTTPS e cookie Secure configurados. Senhas e chaves preservadas.')
