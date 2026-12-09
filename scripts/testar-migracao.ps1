param([Parameter(Mandatory=$true)][string]$Backup, [switch]$TestarAcesso, [switch]$TestarArmazenamento, [switch]$TestarRegistro, [string]$ApiImage = 'assistente-rotinas-api')
$ErrorActionPreference = 'Stop'
$ritmoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ritmoBackup = (Resolve-Path -LiteralPath $Backup).Path
$ritmoContainer = 'ritmo-migration-check-' + [Guid]::NewGuid().ToString('N').Substring(0, 10)
$ritmoStarted = $false
Push-Location -LiteralPath $ritmoRoot
try {
    # New temporary PostgreSQL only: no host port, no network and no production volume.
    docker run --rm -d --name $ritmoContainer --label ritmo.test=migration --network none --memory 512m --cpus 1 -e POSTGRES_USER=rotinas -e POSTGRES_DB=ritmo_check -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível criar o PostgreSQL temporário.' }
    $ritmoStarted = $true
    $ritmoReady = $false
    for ($ritmoAttempt = 0; $ritmoAttempt -lt 40; $ritmoAttempt++) {
        docker exec $ritmoContainer pg_isready -U rotinas -d ritmo_check 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $ritmoReady = $true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $ritmoReady) { throw 'O PostgreSQL de teste não ficou pronto.' }
    docker cp $ritmoBackup ($ritmoContainer + ':/tmp/snapshot.dump')
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao copiar backup para teste.' }
    docker exec $ritmoContainer pg_restore --exit-on-error --no-owner --no-privileges -U rotinas -d ritmo_check /tmp/snapshot.dump
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao restaurar o backup na cópia temporária.' }
    $ritmoCode = @'
import hashlib, json, os
from sqlalchemy import create_engine, inspect, text
from app.migrations import migrate
engine = create_engine(os.environ['DATABASE_URL'])
tables = sorted(name for name in inspect(engine).get_table_names() if name not in {'schemamigration', 'audiostoragequota'})
columns = {name:[column['name'] for column in inspect(engine).get_columns(name)] for name in tables}
quote = lambda value: chr(34)+value.replace(chr(34),chr(34)*2)+chr(34)
def fingerprint():
    result = {}
    with engine.connect() as db:
        for name in tables:
            rows = [tuple(str(value) for value in row) for row in db.execute(text('SELECT '+','.join(quote(column) for column in columns[name])+' FROM '+quote(name)))]
            payload = json.dumps(sorted(rows), ensure_ascii=False).encode()
            result[name] = (len(rows), hashlib.sha256(payload).hexdigest())
    return result
before = fingerprint()
migrate(engine)
migrate(engine)
assert fingerprint() == before, 'Existing records changed'
assert {'project', 'taskproject', 'focusproject', 'schemamigration', 'idea', 'milestone', 'projectentry', 'conversation', 'conversationturn', 'conversationaccess', 'conversationaccessevent', 'conversationaudioconsent', 'conversationaudioevent', 'conversationrecording', 'conversationaudioblock', 'conversationaudiogap', 'audiostoragequota', 'conversationtranscript', 'conversationtranscriptreview'} <= set(inspect(engine).get_table_names())
print('PostgreSQL backup restored and migrated twice: all existing business-table counts and content hashes preserved (migration ledger advances).')
'@
    if ($TestarAcesso) { $ritmoCode += "`nimport runpy; runpy.run_path('tests/check_access_postgres.py')`n" }
    if ($TestarArmazenamento) { $ritmoCode += "`nimport runpy; runpy.run_path('tests/check_audio_storage_postgres.py')`n" }
    if ($TestarRegistro) { $ritmoCode += "`nimport runpy; runpy.run_path('tests/check_registration_postgres.py')`n" }
    docker run --rm --network ('container:' + $ritmoContainer) --memory 512m --cpus 1 -e DATABASE_URL=postgresql+psycopg://rotinas@127.0.0.1:5432/ritmo_check --entrypoint python $ApiImage -c $ritmoCode
    if ($LASTEXITCODE -ne 0) { throw 'A validação da migração falhou.' }
} finally {
    if ($ritmoStarted) {
        # Stop only the uniquely named container created above; --rm also removes its temporary data.
        $ritmoLabel = docker inspect --format '{{index .Config.Labels "ritmo.test"}}' $ritmoContainer 2>$null
        if ($ritmoLabel -eq 'migration') { docker stop $ritmoContainer | Out-Null }
    }
    Pop-Location
}

