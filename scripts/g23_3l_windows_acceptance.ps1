# C16 G23.3l deterministic Windows regression; never opens camera/mic.
$ErrorActionPreference = "Stop"
function RunChecked([string]$Title, [string]$Executable, [string[]]$Arguments) {
    Write-Host ""
    Write-Host ("[G23.3l] " + $Title)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw ("[G23.3l] FAILED: " + $Title + " (exit " + $LASTEXITCODE + ")")
    }
}
RunChecked "Python syntax" "python" @("-m", "compileall", "-q",
    "satou/control", "satou/desktop_bridge", "satou/voice")
foreach ($testFile in @(
    "test_c16_g233i_managed_session_bridge.py",
    "test_c16_g233j_managed_disconnect.py",
    "test_c16_g233k_live_hold_to_talk.py",
    "test_c16_g233l_mapped_mic_bubble.py",
    "test_s15_c6_5_mic_voice_bridge.py")) {
    RunChecked $testFile "python" @("-m", "unittest", "discover",
        "-s", "tests", "-p", $testFile, "-v")
}
RunChecked "Offline gesture regression (expected 1183/1183)" "python" @(
    "-m", "satou.control.gesture_qa_bundle_g9", "--offline")
RunChecked "Desktop compile" "dotnet" @("build",
    "apps/satou-desktop/Satou.Desktop.csproj")
RunChecked "Avatar smoke (expected 898/898)" "dotnet" @("run", "--project",
    "apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj")
Write-Host ""
Write-Host "[G23.3l] Automated checks completed; physical camera+mic acceptance still manual."
Write-Host "Open docs/C16-G23-3l-mapping-and-listening-bubble.md for the manual checklist."
