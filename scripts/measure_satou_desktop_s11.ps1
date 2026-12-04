param(
    [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][int[]]$ProcessIds,
    [ValidateRange(2,300)][int]$Seconds = 20,
    [ValidatePattern('^[a-zA-Z0-9_-]{1,40}$')][string]$Label = "idle"
)
$ErrorActionPreference = "Stop"
$logical = [Environment]::ProcessorCount
$ids = @($ProcessIds | Select-Object -Unique)
$start = @{}
foreach ($idValue in $ids) {
    $p = Get-Process -Id $idValue
    $start[$idValue] = @{ Name = $p.ProcessName; CPU = $p.TotalProcessorTime.TotalSeconds; Started = $p.StartTime.Ticks; RAM = $p.WorkingSet64 }
}
$watch = [Diagnostics.Stopwatch]::StartNew()
Start-Sleep -Seconds $Seconds
$watch.Stop()
$elapsed = $watch.Elapsed.TotalSeconds
$rows = foreach ($idValue in $ids) {
    $p = Get-Process -Id $idValue -ErrorAction SilentlyContinue
    $first = $start[$idValue]
    if ($null -eq $p -or $p.StartTime.Ticks -ne $first.Started) {
        Write-Warning "Process $idValue exited or changed; sample omitted."
        continue
    }
    [pscustomobject]@{
        Label = $Label
        Id = $idValue
        Process = $first.Name
        Seconds = [math]::Round($elapsed,2)
        CPUPercentMachine = [math]::Round(100 * [math]::Max(0,($p.TotalProcessorTime.TotalSeconds - $first.CPU)) / $elapsed / $logical,2)
        WorkingSetStartMiB = [math]::Round($first.RAM / 1MB,2)
        WorkingSetEndMiB = [math]::Round($p.WorkingSet64 / 1MB,2)
        PrivateEndMiB = [math]::Round($p.PrivateMemorySize64 / 1MB,2)
    }
}
$rows | Format-Table -AutoSize
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
    Write-Host "GPU snapshot (entire device, MiB):"
    & nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv
}
