param([switch]$PausarCaptura)
$ErrorActionPreference = 'Stop'
$ritmoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location -LiteralPath $ritmoRoot
try {
    if (-not $PausarCaptura) {
        docker run --rm --network none --entrypoint python assistente-rotinas-api -c 'from app.local_speech import runtime_ready; assert runtime_ready(), "Runtime local incompleto"'
        if ($LASTEXITCODE -ne 0) { throw 'Runtime local ainda não foi validado. Nenhuma ativação ocorreu.' }
    }
    $ritmoMode = if ($PausarCaptura) { '--pausar' } else { '--habilitar' }
    & (Join-Path $ritmoRoot '.venv/Scripts/python.exe') scripts/configurar-audio.py $ritmoMode
    if ($LASTEXITCODE -ne 0) { throw 'Falha na configuração de áudio.' }
    $ritmoSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    icacls (Join-Path $ritmoRoot '.env.audio') /inheritance:r /grant:r ('*'+$ritmoSid+':(F)') '*S-1-5-18:(F)' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível restringir o acesso à chave. Nenhum serviço foi recriado.' }
    docker compose config --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Compose inválido; serviço não alterado.' }
    docker compose --profile external up -d --no-deps --wait api
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível atualizar a API.' }
} finally { Pop-Location }
