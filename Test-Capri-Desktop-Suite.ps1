# One consolidated local QA run. No live desktop mutations.
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
function Invoke-Checked {
    param([string]$Exe, [string[]]$Arguments)
    Write-Host ("`n[QA] " + $Exe + " " + ($Arguments -join " ")) -ForegroundColor Cyan
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "QA command failed ($LASTEXITCODE): $Exe" }
}
try {
    Invoke-Checked "python" @("-m","compileall","-q","satou")
    Invoke-Checked "python" @("-m","unittest","discover","-s","tests","-p","test_h36_*.py","-v")
    foreach ($pattern in @("test_c16_pc_g2_agent_desktop_observer.py","test_c16_pc_g3_notepad_preflight.py","test_c16_pc_g4_notepad_write_review.py","test_c16_pc_g5_notepad_once.py","test_c16_pc_g5_1_notepad_readback.py","test_h34b_permission_gateway.py","test_desktop_tool_catalog.py")) {
        Invoke-Checked "python" @("-m","unittest","discover","-s","tests","-p",$pattern,"-v")
    }
    foreach ($project in @(
        "apps/satou-pc-control-smoke/Satou.PcControl.Smoke.csproj",
        "apps/satou-slash-catalog-smoke/Satou.SlashCatalog.Smoke.csproj",
        "apps/satou-voice-tool-smoke/Satou.VoiceTool.Smoke.csproj",
        "apps/satou-planner-gui-smoke/Satou.PlannerGui.Smoke.csproj"
    )) {
        Invoke-Checked "dotnet" @("run","--project",$project,"--configuration","Release")
    }
    Invoke-Checked "dotnet" @("build","apps/satou-desktop/Satou.Desktop.csproj")
    Write-Host "H36 consolidated automated QA PASS. Native manual QA remains required." -ForegroundColor Green
    if (Get-Command agent-desktop -ErrorAction SilentlyContinue) {
        Write-Host "Installed Agent Desktop version:"
        & agent-desktop version
        if ($LASTEXITCODE -ne 0) { Write-Warning "Agent Desktop version probe failed; native QA is blocked." }
    } else { Write-Warning "Agent Desktop CLI not found on PATH. Native QA requires it." }
    if (-not (Get-Command tesseract -ErrorAction SilentlyContinue)) {
        Write-Warning "Tesseract not on PATH; local OCR acceptance is blocked."
    }
} finally { Pop-Location }
