$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location -LiteralPath $projectRoot
if (-not (Test-Path -LiteralPath '.env')) { & (Join-Path $PSScriptRoot 'setup.ps1') }
$portLine = Get-Content '.env' | Where-Object { $_ -match '^APP_PORT=' } | Select-Object -First 1
$appPort = if ($portLine) { [int]($portLine -split '=', 2)[1] } else { 3210 }
# Check in the host before binding. Never stop a listener or existing container.
$listener = Get-NetTCPConnection -State Listen -LocalPort $appPort -ErrorAction SilentlyContinue
if ($listener) { throw "Porta $appPort ocupada. Nenhum serviço foi alterado. Use outra APP_PORT e APP_ORIGIN no .env. Para um projeto já ativo use docker compose ps." }
docker info --format '{{.ServerVersion}}'
if ($LASTEXITCODE -ne 0) { throw 'Docker indisponível. Inicie Docker Desktop manualmente.' }
& (Join-Path $PSScriptRoot 'identificar-versao.ps1')
$composeArgs = @('compose')
$tunnelLine = Get-Content '.env' | Where-Object { $_ -match '^CLOUDFLARED_CREDENTIALS_FILE=.+\S' } | Select-Object -First 1
if ($tunnelLine) { $composeArgs += @('--profile', 'external') }
& docker @composeArgs config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Configuração inválida.' }
& docker @composeArgs up -d --build --wait
if ($LASTEXITCODE -ne 0) { throw 'Falha ao iniciar. Consulte docker compose logs --tail 100.' }
Write-Host "Ritmo disponível em http://localhost:$appPort"
if ($tunnelLine) { Write-Host 'Acesso principal: https://ritmo.cortexlab.software (origem HTTPS e cookie Secure).' }
