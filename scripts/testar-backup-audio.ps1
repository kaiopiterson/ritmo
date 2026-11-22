$ErrorActionPreference = 'Stop'
$ritmoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ritmoQa = Get-Content -LiteralPath (Join-Path $ritmoRoot 'test-results/audio-qa.json') -Raw | ConvertFrom-Json
if ($ritmoQa.project -notmatch '^ritmo-audio-qa-[a-f0-9]{8}$') { throw 'Somente QA isolado.' }
$ritmoCompose = @('compose','--env-file',(Join-Path $ritmoRoot 'test-results/audio-qa.env'),'-f',(Join-Path $ritmoRoot 'compose.audio-qa.yaml'))
$ritmoSource = & docker @ritmoCompose exec -T db psql -U rotinas -d ritmo_audio_qa -tAc 'SELECT (SELECT count(*) FROM conversationaudioblock), (SELECT count(*) FROM conversationtranscript WHERE ciphertext IS NOT NULL), (SELECT count(*) FROM task);'
if ($LASTEXITCODE -ne 0) { throw 'Falha ao consultar a origem QA.' }
$ritmoCounts = $ritmoSource.Trim().Split('|')
if ([int]$ritmoCounts[0] -lt 1 -or [int]$ritmoCounts[1] -lt 1 -or [int]$ritmoCounts[2] -lt 1) { throw 'O QA precisa conter áudio sintético, transcrição pronta e uma tarefa para validar o backup.' }
$ritmoExclusions = @(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'audio-backup-tables.json') -Raw | ConvertFrom-Json | ForEach-Object { if ($_ -notmatch '^[a-z]+$') { throw 'Tabela inválida' }; '--exclude-table-data='+$_ })
$ritmoDump = Join-Path $ritmoRoot 'test-results/audio-qa-excluded.dump'
& docker @ritmoCompose exec -T db pg_dump -U rotinas -d ritmo_audio_qa -Fc @ritmoExclusions -f /tmp/privacy.dump
if ($LASTEXITCODE -ne 0) { throw 'Falha no dump QA.' }
& docker @ritmoCompose cp db:/tmp/privacy.dump $ritmoDump
if ($LASTEXITCODE -ne 0) { throw 'Falha na cópia do dump.' }
$ritmoContainer = 'ritmo-audio-backup-check-'+[Guid]::NewGuid().ToString('N').Substring(0,8)
$ritmoStarted = $false
try {
    docker run --rm -d --name $ritmoContainer --label ritmo.test=audio-backup --network none --tmpfs /var/lib/postgresql/data --memory 512m -e POSTGRES_USER=rotinas -e POSTGRES_DB=ritmo_check -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Falha no banco temporário.' }
    $ritmoStarted = $true
    $ritmoReady=$false
    for ($ritmoAttempt=0;$ritmoAttempt -lt 30;$ritmoAttempt++) {
        docker exec $ritmoContainer pg_isready -U rotinas -d ritmo_check 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $ritmoReady=$true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $ritmoReady) { throw 'Banco de teste não ficou pronto.' }
    docker cp $ritmoDump ($ritmoContainer+':/tmp/privacy.dump')
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao copiar.' }
    docker exec $ritmoContainer pg_restore --exit-on-error --no-owner --no-privileges -U rotinas -d ritmo_check /tmp/privacy.dump
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao restaurar.' }
    $ritmoCode = @'
import os
from sqlalchemy import create_engine, text
from app.migrations import migrate
engine=create_engine(os.environ['DATABASE_URL'])
migrate(engine)
with engine.connect() as db:
    for name in ('conversationrecording','conversationaudioblock','conversationaudiogap','conversationtranscript','conversationtranscriptreview'):
        assert db.execute(text('SELECT count(*) FROM '+name)).scalar()==0, 'Audio content survived backup exclusion'
    assert db.execute(text('SELECT count(*) FROM task')).scalar()>=1, 'Tasks lost'
    assert db.execute(text('SELECT count(*) FROM conversationaudioconsent')).scalar()>=2, 'Consents lost'
    assert db.execute(text('SELECT stored_bytes FROM audiostoragequota WHERE id=1')).scalar()==0, 'Restored quota not empty'
print('Privacy backup restored: no audio/transcripts/capture metadata; tasks and consents preserved; empty quota recreated.')
'@
    docker run --rm --network ('container:'+$ritmoContainer) -e DATABASE_URL=postgresql+psycopg://rotinas@127.0.0.1:5432/ritmo_check --entrypoint python assistente-rotinas-api -c $ritmoCode
    if ($LASTEXITCODE -ne 0) { throw 'A validação do backup falhou.' }
} finally {
    if ($ritmoStarted) {
        $ritmoLabel = docker inspect --format '{{index .Config.Labels "ritmo.test"}}' $ritmoContainer 2>$null
        if ($ritmoLabel -eq 'audio-backup') { docker stop $ritmoContainer | Out-Null }
    }
}
