# Targeted recovery helper: starts the existing Windows service without changing
# its configuration, tunnel routes, startup type, credentials or other services.
$ErrorActionPreference = 'Stop'
$resultDirectory = Join-Path (Resolve-Path (Join-Path $PSScriptRoot '..')).Path 'test-results'
New-Item -ItemType Directory -Path $resultDirectory -Force | Out-Null
$report = Join-Path $resultDirectory 'cloudflared-cortexlab-recovery.txt'
try {
    $service = Get-Service -Name cloudflared -ErrorAction Stop
    if ($service.Status -ne 'Running') {
        Start-Service -Name cloudflared -ErrorAction Stop
        $service.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Running, [TimeSpan]::FromSeconds(30))
    }
    'cloudflared: ' + (Get-Service -Name cloudflared).Status | Set-Content -LiteralPath $report -Encoding utf8
} catch {
    ('Falha ao iniciar cloudflared: ' + $_.Exception.Message) | Set-Content -LiteralPath $report -Encoding utf8
    exit 1
}
