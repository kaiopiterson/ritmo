param([switch]$Diagnostico)
$ErrorActionPreference = 'Stop'
$ritmoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$publicUrl = 'https://ritmo.cortexlab.software'
function Test-RitmoUrl([string]$Url) {
    try { return (Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 10 -ErrorAction Stop).StatusCode -eq 200 }
    catch { return $false }
}
try {
    $dockerCommand = Get-Command docker -ErrorAction SilentlyContinue
    $dockerPath = if ($dockerCommand) { $dockerCommand.Source } else { Join-Path $env:ProgramFiles 'Docker\Docker\resources\bin\docker.exe' }
    if (-not (Test-Path -LiteralPath $dockerPath)) { throw 'Docker CLI nao encontrado.' }
    if (-not (Test-Path -LiteralPath (Join-Path $ritmoRoot '.env'))) { throw 'Ritmo sem .env. Configure o projeto; nenhum arquivo de credenciais sera recriado pelo recuperador.' }
    & $dockerPath info --format '{{.ServerVersion}}' 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Docker API indisponivel. Inicie Docker Desktop e tente novamente.' }
    $composeArgs = @('compose', '--project-directory', $ritmoRoot, '--profile', 'external')
    & $dockerPath @composeArgs config --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Configuracao Compose do Ritmo invalida.' }
    $portLine = Get-Content -LiteralPath (Join-Path $ritmoRoot '.env') | Where-Object { $_ -match '^APP_PORT=' } | Select-Object -First 1
    $ritmoPort = if ($portLine) { [int]($portLine -split '=', 2)[1] } else { 3210 }
    $localHealth = "http://127.0.0.1:$ritmoPort/api/health"
    $webRunning = @(& $dockerPath @composeArgs ps --status running --services web)
    if ($LASTEXITCODE -ne 0) { throw 'Nao foi possivel consultar o frontend do Ritmo.' }
    if (-not $Diagnostico) {
        if ($webRunning -notcontains 'web') {
            $listeners = @(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object { $_.LocalPort -eq $ritmoPort })
            if ($listeners.Count -gt 0) { throw "Porta $ritmoPort ocupada por outro processo. Nenhum servico foi parado." }
        }
        # Start only this project's containers. No build, pull, recreation or volume removal.
        & $dockerPath @composeArgs start --wait --wait-timeout 120 db api web tunnel
        if ($LASTEXITCODE -ne 0) { throw 'Nao foi possivel iniciar os containers existentes do Ritmo. Consulte docker compose --profile external ps e logs; nao apague volumes.' }
    }
    & $dockerPath @composeArgs ps
    if (Test-RitmoUrl $localHealth) { Write-Host "OK Ritmo local: $localHealth" }
    else { Write-Warning "Ritmo local indisponivel: $localHealth" }
    if (Test-RitmoUrl "$publicUrl/api/health") { Write-Host "OK Ritmo publico: $publicUrl" }
    else { Write-Warning "Ritmo publico indisponivel: $publicUrl. Confira o conector exclusivo: docker compose --profile external logs --tail 50 tunnel. Preserve os outros tuneis." }
} catch { Write-Warning ('Ritmo: ' + $_.Exception.Message) }
