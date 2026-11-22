$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$envFile = Join-Path $projectRoot '.env'
if (Test-Path -LiteralPath $envFile) { Write-Host '.env existente preservado.'; exit 0 }
$bytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$rng.Dispose()
$password = -join ($bytes | ForEach-Object { $_.ToString('x2') })
$template = Get-Content -Raw -LiteralPath (Join-Path $projectRoot '.env.example')
$keyBytes = New-Object byte[] 32
$keyRng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$keyRng.GetBytes($keyBytes)
$keyRng.Dispose()
$encryptionKey = [Convert]::ToBase64String($keyBytes).Replace('+','-').Replace('/','_')
$template.Replace('SUBSTITUA_POR_UMA_SENHA_HEXADECIMAL_ALEATORIA', $password).Replace('AI_ENCRYPTION_KEY=', ('AI_ENCRYPTION_KEY=' + $encryptionKey)) | Set-Content -LiteralPath $envFile -Encoding utf8
Write-Host '.env criado com senha aleatória. Nenhuma credencial foi exibida.'
