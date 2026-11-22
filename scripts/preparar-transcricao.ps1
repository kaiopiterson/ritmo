param([switch]$Verificar)
$ErrorActionPreference = 'Stop'
$ritmoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ritmoAssets = Join-Path $ritmoRoot 'backend/.local-tools'
New-Item -ItemType Directory -Path $ritmoAssets -Force | Out-Null
$ritmoSource = Join-Path $ritmoAssets 'whisper-source.tar.gz'
$ritmoModel = Join-Path $ritmoAssets 'ggml-base.bin'
if (-not $Verificar) {
    if (-not (Test-Path -LiteralPath $ritmoSource)) { Invoke-WebRequest 'https://codeload.github.com/ggml-org/whisper.cpp/tar.gz/86c40c3bd6fc86f1187fb751d111b49e0fc18e84' -OutFile $ritmoSource }
    if (-not (Test-Path -LiteralPath $ritmoModel)) { Invoke-WebRequest 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin' -OutFile $ritmoModel }
}
if ((Get-FileHash -LiteralPath $ritmoSource -Algorithm SHA256).Hash.ToLowerInvariant() -ne '2c2b020305abe6024c07716d40c71a7172182dd2063e076b8b509882023aa7bb') { throw 'Fonte diferente da versão fixada.' }
if ((Get-FileHash -LiteralPath $ritmoModel -Algorithm SHA256).Hash.ToLowerInvariant() -ne '60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe') { throw 'Modelo diferente do esperado.' }
Write-Output 'Fonte Whisper.cpp v1.9.0 e modelo base local com hashes verificados. Nenhum serviço iniciado.'
