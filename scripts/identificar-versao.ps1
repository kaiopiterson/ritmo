# Set build identity in this process only. A dirty checkout must not claim a commit.
$ritmoVersionRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$env:RITMO_REVISION = 'unknown'
$ritmoVersionGit = Get-Command git -ErrorAction SilentlyContinue
if ($ritmoVersionGit -and (Test-Path -LiteralPath (Join-Path $ritmoVersionRoot '.git'))) {
    $ritmoRevision = & git -c "safe.directory=$ritmoVersionRoot" -C $ritmoVersionRoot rev-parse HEAD 2>$null
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível identificar o commit do Ritmo.' }
    $ritmoVersionChanges = & git -c "safe.directory=$ritmoVersionRoot" -C $ritmoVersionRoot status --porcelain
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível verificar as alterações do Ritmo.' }
    if ($ritmoVersionChanges) { throw 'Há alterações sem commit. Revise e salve antes de construir uma versão identificada.' }
    if ($ritmoRevision -notmatch '^[0-9a-f]{40}$') { throw 'Commit do Ritmo inválido.' }
    $env:RITMO_REVISION = $ritmoRevision
}
Write-Host "Versão para build do Ritmo: $env:RITMO_REVISION"
