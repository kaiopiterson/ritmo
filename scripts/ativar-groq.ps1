$ErrorActionPreference = 'Stop'
$ritmoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ritmoGroqFile = Join-Path $ritmoRoot '.env.groq'
if (-not (Test-Path -LiteralPath $ritmoGroqFile)) { throw 'Copie .env.groq.example para .env.groq e preencha GROQ_API_KEY.' }
$ritmoGroqText = [IO.File]::ReadAllText($ritmoGroqFile)
if ($ritmoGroqText -notmatch '(?m)^GROQ_API_KEY=gsk_[A-Za-z0-9_-]{20,250}\s*$') { throw 'Preencha GROQ_API_KEY em .env.groq com uma chave válida. Nenhuma chave foi exibida.' }
$ritmoGroqText = $null
$ritmoEnvFile = Join-Path $ritmoRoot '.env'
if (-not (Test-Path -LiteralPath $ritmoEnvFile)) { throw 'Execute scripts/setup.ps1 primeiro.' }
$ritmoEnvText = [IO.File]::ReadAllText($ritmoEnvFile)
if ($ritmoEnvText -match '(?m)^AI_PROVIDER=') { $ritmoEnvText = [regex]::Replace($ritmoEnvText, '(?m)^AI_PROVIDER=.*\r?$', 'AI_PROVIDER=groq') }
else { $ritmoEnvText = $ritmoEnvText.TrimEnd() + "`r`nAI_PROVIDER=groq`r`n" }
[IO.File]::WriteAllText($ritmoEnvFile, $ritmoEnvText, (New-Object Text.UTF8Encoding($false)))
$ritmoEnvText = $null
Push-Location -LiteralPath $ritmoRoot
try {
    docker compose up -d --no-deps --wait api
    if ($LASTEXITCODE -ne 0) { throw 'A API não iniciou. Revise docker compose ps.' }
} finally { Pop-Location }
Write-Host 'Chave central aplicada somente à API do Ritmo. Autorize o contexto no chat e envie uma mensagem para validar o acesso real.'
