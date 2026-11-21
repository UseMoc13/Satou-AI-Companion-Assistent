# S10.7 — safe read-only .NET SDK preflight for Satou's Windows GUI.
# No installation, network access, settings edits, or project modifications.
$ErrorActionPreference = 'Stop'
$requiredMajor = 10

if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) {
    Write-Host "[Satou Desktop] 'dotnet' tidak ditemukan dalam PATH." -ForegroundColor Yellow
    Write-Host "Instal .NET 10 SDK (x64) dari https://dotnet.microsoft.com/download/dotnet/10.0"
    Write-Host "Atau jalankan: winget install --id Microsoft.DotNet.SDK.10 --exact --source winget"
    exit 1
}

try {
    $installed = @(dotnet --list-sdks 2>&1)
    if ($LASTEXITCODE -ne 0) { throw "dotnet --list-sdks failed" }
} catch {
    Write-Host "[Satou Desktop] Gagal membaca daftar SDK: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

Write-Host "[Satou Desktop] SDK terdeteksi:"
$installed | ForEach-Object { Write-Host "  $_" }
$matches = @($installed | Where-Object { $_ -match '^\s*(\d+)\.(\d+)\.(\d+)' -and [int]$Matches[1] -eq $requiredMajor })
if ($matches.Count -eq 0) {
    Write-Host ""
    Write-Host "[Satou Desktop] SDK .NET 10 belum terpasang. Proyek menargetkan net10.0-windows." -ForegroundColor Yellow
    Write-Host "Microsoft.DotNet.SDK.10 diperlukan; SDK 9 saja memicu NETSDK1045."
    Write-Host "Perintah instalasi (jalankan sendiri jika setuju):"
    Write-Host "  winget install --id Microsoft.DotNet.SDK.10 --exact --source winget"
    Write-Host "Setelah instalasi, buka PowerShell baru dan ulangi skrip ini."
    exit 1
}

Write-Host "[Satou Desktop] SDK 10 tersedia. Siap mencoba build WinForms." -ForegroundColor Green
Write-Host "  dotnet build apps/satou-desktop/Satou.Desktop.csproj"
Write-Host "  dotnet run --project apps/satou-desktop/Satou.Desktop.csproj"
exit 0
