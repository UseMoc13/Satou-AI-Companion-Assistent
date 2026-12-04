# G25 Windows convenience entry point. No device access or git mutation.
# Delegates exclusively to the guarded, fixed Python QA collector.
param([switch]$DryRun)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $root
try {
    Write-Host "[G25] Offline checkpoint only. No camera/OS input; no merge."
    if ($DryRun) {
        & python ".\scripts\g25_checkpoint_qa.py" --dry-run
    } else {
        & python ".\scripts\g25_checkpoint_qa.py"
    }
    $code = $LASTEXITCODE
    if ($code -ne 0) {
        Write-Host ("[G25] Checkpoint BLOCKED/FAILED (exit " + $code + ").")
    } elseif ($DryRun) {
        Write-Host "[G25] DRY RUN completed. No tests ran; no QA evidence was collected."
    } else {
        Write-Host "[G25] Automated evidence collected. Manual acceptance still required."
    }
} finally {
    Pop-Location
}
exit $code
