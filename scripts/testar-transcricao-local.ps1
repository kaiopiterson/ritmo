param([switch]$Preparar)
$ErrorActionPreference = 'Stop'
$ritmoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ritmoTools = Join-Path $ritmoRoot '.local-tools\whisper-v1.9.0'
$ritmoResults = Join-Path $ritmoRoot 'test-results\transcricao-local'
New-Item -ItemType Directory -Path $ritmoTools,$ritmoResults -Force | Out-Null
$ritmoZip = Join-Path $ritmoTools 'whisper-bin-x64.zip'
$ritmoModel = Join-Path $ritmoTools 'ggml-base.bin'
$ritmoExe = Get-ChildItem -LiteralPath $ritmoTools -Filter whisper-cli.exe -Recurse | Select-Object -First 1
if ($Preparar) {
    # Official CPU release only; no installer, service, port, GPU setup or global PATH change.
    $ritmoRelease = Invoke-RestMethod -Uri 'https://api.github.com/repos/ggml-org/whisper.cpp/releases/tags/v1.9.0'
    $ritmoAsset = $ritmoRelease.assets | Where-Object { $_.name -eq 'whisper-bin-x64.zip' } | Select-Object -First 1
    if (-not $ritmoAsset -or $ritmoAsset.digest -notmatch '^sha256:([a-f0-9]{64})$') { throw 'Release oficial sem hash SHA256 verificável.' }
    $ritmoExpected = $Matches[1]
    if (-not (Test-Path -LiteralPath $ritmoZip)) { Invoke-WebRequest -Uri $ritmoAsset.browser_download_url -OutFile $ritmoZip }
    if ((Get-FileHash -LiteralPath $ritmoZip -Algorithm SHA256).Hash.ToLowerInvariant() -ne $ritmoExpected) { throw 'Hash do pacote diferente do publicado. Nenhum binário foi executado.' }
    if (-not $ritmoExe) { Expand-Archive -LiteralPath $ritmoZip -DestinationPath $ritmoTools }
    $ritmoFiles = Invoke-RestMethod -Uri 'https://huggingface.co/api/models/ggerganov/whisper.cpp/tree/main'
    $ritmoModelInfo = $ritmoFiles | Where-Object { $_.path -eq 'ggml-base.bin' } | Select-Object -First 1
    if (-not $ritmoModelInfo -or $ritmoModelInfo.lfs.oid -notmatch '^[a-f0-9]{64}$') { throw 'Modelo sem hash verificável.' }
    if (-not (Test-Path -LiteralPath $ritmoModel)) { Invoke-WebRequest -Uri 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin' -OutFile $ritmoModel }
    if ((Get-FileHash -LiteralPath $ritmoModel -Algorithm SHA256).Hash.ToLowerInvariant() -ne $ritmoModelInfo.lfs.oid) { throw 'Hash do modelo diferente do publicado.' }
    [pscustomobject]@{release='v1.9.0';zip_sha256=$ritmoExpected;model_sha256=$ritmoModelInfo.lfs.oid;model='base multilingual'} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $ritmoTools 'provenance.json') -Encoding utf8
    $ritmoExe = Get-ChildItem -LiteralPath $ritmoTools -Filter whisper-cli.exe -Recurse | Select-Object -First 1
}
if (-not $ritmoExe -or -not (Test-Path -LiteralPath $ritmoModel)) { throw 'Rode com -Preparar para baixar CLI/modelo oficiais somente nesta pasta do projeto.' }
$ritmoExpectedText = 'Hoje vou retomar meu projeto de escrever um livro. A próxima ação é revisar o primeiro capítulo por dez minutos. Depois vou fazer uma pausa. O tempo dedicado não significa que a entrega está concluída. Quero registrar uma decisão e continuar amanhã, sem precisar compensar os dias anteriores.'
Add-Type -AssemblyName System.Speech
$ritmoWav = Join-Path $ritmoResults 'amostra-sintetica.wav'
$ritmoSynth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $ritmoVoice = $ritmoSynth.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -eq 'pt-BR' -and $_.Enabled } | Select-Object -First 1
    if (-not $ritmoVoice) { throw 'Nenhuma voz sintética pt-BR instalada. Nenhum microfone será usado.' }
    $ritmoSynth.SelectVoice($ritmoVoice.VoiceInfo.Name)
    $ritmoFormat = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
    $ritmoSynth.SetOutputToWaveFile($ritmoWav, $ritmoFormat)
    $ritmoSynth.Speak($ritmoExpectedText)
} finally { $ritmoSynth.Dispose() }
$ritmoDuration = ((Get-Item -LiteralPath $ritmoWav).Length - 44) / 32000
$ritmoPrefix = Join-Path $ritmoResults 'resultado'
$ritmoClock = [Diagnostics.Stopwatch]::StartNew()
$ritmoProcess = Start-Process -FilePath $ritmoExe.FullName -ArgumentList @('-m', ('"' + $ritmoModel + '"'), '-f', ('"' + $ritmoWav + '"'), '-l', 'pt', '-t', '2', '-ng', '-otxt', '-oj', '-of', ('"' + $ritmoPrefix + '"')) -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $ritmoResults 'stdout.log') -RedirectStandardError (Join-Path $ritmoResults 'stderr.log')
try { $ritmoProcess.PriorityClass = 'BelowNormal' } catch { }
if (-not $ritmoProcess.WaitForExit(180000)) { $ritmoProcess.Kill(); throw 'Teste interrompido após 180 segundos. Processo de teste encerrado.' }
$ritmoProcess.Refresh()
$ritmoClock.Stop()
if ($ritmoProcess.ExitCode -ne 0) { throw 'O teste falhou. Consulte somente os logs sintéticos em test-results/transcricao-local.' }
$ritmoTranscript = Get-Content -LiteralPath ($ritmoPrefix + '.txt') -Raw
$ritmoReport = [pscustomobject]@{model='base multilingual';release='v1.9.0';threads=2;gpu=$false;synthetic_audio=$true;microphone_used=$false;audio_sent_to_cloud=$false;audio_seconds=[math]::Round($ritmoDuration,2);processing_seconds=[math]::Round($ritmoClock.Elapsed.TotalSeconds,2);real_time_factor=[math]::Round($ritmoClock.Elapsed.TotalSeconds/$ritmoDuration,3);expected=$ritmoExpectedText;transcript=$ritmoTranscript.Trim();limitation='Amostra sintética de uma voz. Não avalia conversa real, ruído, sobreposição ou identificação de falantes.'}
$ritmoReport | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $ritmoResults 'benchmark.json') -Encoding utf8
$ritmoReport | Select-Object model,threads,gpu,audio_seconds,processing_seconds,real_time_factor,limitation | ConvertTo-Json -Compress
