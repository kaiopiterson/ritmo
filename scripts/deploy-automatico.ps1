$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = 'E:\gestao-de-tempo\assistente-rotinas'
$target = $env:RITMO_TARGET_REVISION
if ($target -notmatch '^[0-9a-f]{40}$') { throw 'Revisão inválida.' }
function Check-Exit { if ($LASTEXITCODE -ne 0) { throw "Comando externo falhou: $LASTEXITCODE" } }
function Check-Main {
    $current = (Invoke-RestMethod 'https://api.github.com/repos/kaiopiterson/ritmo/commits/main' -Headers @{ 'User-Agent'='Ritmo-deploy' }).sha
    if ($current -ne $target) { throw 'A main avançou; esta publicação antiga foi cancelada.' }
}
function Check-Recordings {
    $count = docker exec assistente-rotinas-db-1 psql -U rotinas -d rotinas -Atc "SELECT COUNT(*) FROM conversationrecording WHERE status='recording' AND ended_at IS NULL AND expires_at > EXTRACT(EPOCH FROM NOW())"
    Check-Exit
    if ($count.Trim() -ne '0') { throw 'Há gravação ativa; tente novamente após o encerramento.' }
}
Check-Main
$head = git -C $root rev-parse HEAD
Check-Exit
if ($head.Trim() -ne $target) { throw 'Checkout diferente da revisão aprovada.' }
if (git -C $root status --porcelain) { throw 'Checkout contém alterações.' }
foreach ($file in @('.env','.env.audio','.env.google','.env.groq','.env.push')) {
    if (!(Test-Path -LiteralPath (Join-Path $runtime $file))) { throw "Configuração local ausente: $file" }
}
$assets = @{'ggml-base.bin'='60ED5BC3DD14EEA856493D334349B405782DDCAF0028D4B5DF4088345FBA2EFE'; 'whisper-source.tar.gz'='2C2B020305ABE6024C07716D40C71A7172182DD2063E076B8B509882023AA7BB'}
$assetDir = Join-Path $root 'backend\.local-tools'
New-Item -ItemType Directory -Path $assetDir -Force | Out-Null
foreach ($name in $assets.Keys) {
    $src = Join-Path $runtime "backend\.local-tools\$name"
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $src).Hash -ne $assets[$name]) { throw "Asset inválido: $name" }
    Copy-Item -LiteralPath $src -Destination (Join-Path $assetDir $name) -Force
}
$protected = Join-Path $runtime '.private-backups'
if (!(Test-Path -LiteralPath $protected)) { throw 'Diretório de backups indisponível.' }
$backupDir = Join-Path $protected ('auto-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + $target.Substring(0,7))
$security = [System.Security.AccessControl.DirectorySecurity]::new()
$security.SetAccessRuleProtection($true, $false)
$runnerSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
foreach ($sid in @($runnerSid, [System.Security.Principal.SecurityIdentifier]::new('S-1-5-18'), [System.Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'))) {
    $rule = [System.Security.AccessControl.FileSystemAccessRule]::new($sid, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
    $security.AddAccessRule($rule)
}
[System.IO.FileSystemAclExtensions]::CreateDirectory($security, $backupDir) | Out-Null
if (!(Get-Acl -LiteralPath $backupDir).AreAccessRulesProtected) { throw 'Não foi possível proteger o backup.' }
$dump = 'ritmo-' + [guid]::NewGuid().ToString('N') + '.dump'
Check-Recordings
docker exec assistente-rotinas-db-1 pg_dump -U rotinas -d rotinas -Fc -f "/tmp/$dump"
Check-Exit
try {
    docker exec assistente-rotinas-db-1 pg_restore --list "/tmp/$dump" | Out-Null
    Check-Exit
    docker cp "assistente-rotinas-db-1:/tmp/$dump" (Join-Path $backupDir $dump)
    Check-Exit
} finally { docker exec assistente-rotinas-db-1 rm -f "/tmp/$dump" | Out-Null }
foreach ($file in @('.env','.env.audio','.env.google','.env.groq','.env.push')) { Copy-Item -LiteralPath (Join-Path $runtime $file) -Destination $backupDir }
$override = Join-Path $backupDir 'compose-runtime.yaml'
@'
services:
  api:
    env_file:
      - E:/gestao-de-tempo/assistente-rotinas/.env.groq
      - E:/gestao-de-tempo/assistente-rotinas/.env.audio
      - E:/gestao-de-tempo/assistente-rotinas/.env.google
      - E:/gestao-de-tempo/assistente-rotinas/.env.push
'@ | Set-Content -LiteralPath $override -Encoding utf8
$compose = @('compose','--project-name','assistente-rotinas','--env-file', (Join-Path $runtime '.env'),'-f',(Join-Path $root 'compose.yaml'),'-f',$override)
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
foreach ($service in @('api','web')) {
    $image = docker inspect "assistente-rotinas-$service-1" --format '{{.Image}}'
    Check-Exit
    docker image tag $image "assistente-rotinas-${service}:rollback-auto-$stamp"
    Check-Exit
}
$env:RITMO_REVISION = $target
docker @compose build api web
Check-Exit
$env:RITMO_MCP_CREDENTIAL_FILE = 'E:\gestao-de-tempo\ritmo-mcp\.mcp-private\tunnel.json'
if (!(Test-Path -LiteralPath $env:RITMO_MCP_CREDENTIAL_FILE)) { throw 'Credencial do túnel MCP indisponível.' }
$mcpCompose = @('compose', '--project-name', 'ritmo-mcp', '-f', (Join-Path $root 'compose.mcp.yaml'))
docker @mcpCompose build mcp
Check-Exit
& (Join-Path $root 'scripts\testar-migracao.ps1') -Backup (Join-Path $backupDir $dump)
if (-not $?) { throw 'Ensaio de migração falhou.' }
Check-Main
Check-Recordings
docker @compose up -d --no-deps --wait api web
Check-Exit
docker @mcpCompose up -d --no-deps --wait mcp
Check-Exit
foreach ($endpoint in @('http://127.0.0.1:3210/api/version','http://127.0.0.1:3210/version')) {
    $actual = Invoke-RestMethod $endpoint -TimeoutSec 20
    if ($actual.revision -ne $target) { throw "Versão incorreta: $endpoint" }
}
$mcpHealth = Invoke-RestMethod 'http://127.0.0.1:38761/health' -TimeoutSec 20
if ($mcpHealth.status -ne 'ok') { throw 'MCP indisponível após a atualização.' }
$mcpMetadata = Invoke-RestMethod 'http://127.0.0.1:38761/.well-known/oauth-authorization-server' -TimeoutSec 20
if ($mcpMetadata.issuer -ne 'https://mcp.cortexlab.software') { throw 'Autorização MCP indisponível após a atualização.' }
Write-Host "Deploy concluído: $target. Backup: $backupDir"

