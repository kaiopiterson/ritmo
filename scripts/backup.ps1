$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$backupRoot = Join-Path (Get-Location).Path 'backups'
New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
$backupName = 'ritmo-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.dump'
$ritmoExclusions = @(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'audio-backup-tables.json') -Raw | ConvertFrom-Json | ForEach-Object { if ($_ -notmatch '^[a-z]+$') { throw 'Tabela de exclusão inválida.' }; '--exclude-table-data='+$_ })
docker compose exec -T db pg_dump -U rotinas -d rotinas -Fc @ritmoExclusions -f "/tmp/$backupName"
if ($LASTEXITCODE -ne 0) { throw 'Falha no pg_dump.' }
docker compose cp "db:/tmp/$backupName" (Join-Path $backupRoot $backupName)
if ($LASTEXITCODE -ne 0) { throw 'Falha na cópia do backup.' }
Write-Host "Backup criado em backups/$backupName. Contém dados pessoais; armazene com acesso restrito."
Write-Host 'Áudio, transcrições, revisões e metadados de captura foram excluídos deste dump. Restaurar não recupera esses conteúdos.'
