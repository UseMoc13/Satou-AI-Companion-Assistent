# C5.2 Windows PowerShell 5.1 workaround: extract numeric Supertonic
# console profile lines from a user-selected clipboard copy.
# Explicit opt-in only: this script does not record, copy, clear or change
# clipboard contents and never persists other copied chat/terminal lines.
# No cloud, camera, mic, memory, or model access is performed.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$outDir = Join-Path $root 'benchmarks\c5-2-local'
$outFile = Join-Path $outDir 'clipboard-profile.local.txt'

$patterns = @(
    '^\[Profile\] Supertonic first phrase ready: [0-9]{1,7}ms; chars=[0-9]{1,7}$',
    '^\[Profile\] Supertonic first synthesis: [0-9]{1,7}ms$',
    '^\[Profile\] Supertonic ready WAV [0-9]{1,5}: dsp=[0-9]{1,7}ms audio=[0-9]{1,7}ms prepare_rtf=[0-9]{1,4}(\.[0-9]{1,5})?$',
    '^\[Profile\] Ollama-to-Supertonic first audio: [0-9]{1,6}(\.[0-9]{1,3})?s$',
    '^\[Profile\] Supertonic first playback callback: [0-9]{1,6}(\.[0-9]{1,3})?s$',
    '^\[Profile\] Supertonic queue health: underruns_ge_1s=[0-9]{1,7}; peak_wait_ms=[0-9]{1,7}; total_wait_ms=[0-9]{1,7}; synth_vs_playback=[0-9]{1,5}(\.[0-9]{1,5})?x$',
    '^\[Profile\] Supertonic stream chunks: [0-9]{1,5}/[0-9]{1,5}; synth=[0-9]{1,6}(\.[0-9]{1,3})?s; dsp=[0-9]{1,6}(\.[0-9]{1,3})?s; playback=[0-9]{1,6}(\.[0-9]{1,3})?s; elapsed=[0-9]{1,6}(\.[0-9]{1,3})?s$'
)
try {
    $raw = Get-Clipboard -Raw
    if ([string]::IsNullOrWhiteSpace($raw)) {
        Write-Host '[C5.2] Clipboard kosong; salin output konsol Capri terlebih dahulu.'
        exit 2
    }

    $accepted = New-Object 'System.Collections.Generic.List[string]'
    foreach ($line in ($raw -split '\r?\n')) {
        $clean = $line.TrimEnd([char]13)
        foreach ($pattern in $patterns) {
            if ($clean -cmatch $pattern) {
                $accepted.Add($clean)
                break
            }
        }
    }
    # Forget the raw clipboard snapshot before performing file writes.
    Remove-Variable raw, clean, line -ErrorAction SilentlyContinue

    if ($accepted.Count -eq 0) {
        Write-Host '[C5.2] Clipboard tidak mengandung baris metrik Supertonic yang cocok.'
        Write-Host '[C5.2] Salin ulang teks terminal lengkap, bukan hanya prompt PowerShell.'
        exit 2
    }

    New-Item -ItemType Directory -Force -Path $outDir | Out-Null
    # Only these exact-format numeric [Profile] lines are ever persisted.
    [System.IO.File]::WriteAllLines(
        $outFile, $accepted,
        (New-Object System.Text.UTF8Encoding($false))
    )
    Write-Host ('[C5.2] Tersaring baris metrik lokal: ' + $accepted.Count)
    Push-Location $root
    try {
        & python -m satou.voice.supertonic_latency_benchmark_c52 --log $outFile
        exit $LASTEXITCODE
    }
    finally {
        Pop-Location
    }
}
catch {
    # Never echo the clipboard, exception or owner file path.
    Write-Host '[C5.2] Clipboard/benchmark tidak tersedia. Tidak mengirim data.'
    exit 2
}
