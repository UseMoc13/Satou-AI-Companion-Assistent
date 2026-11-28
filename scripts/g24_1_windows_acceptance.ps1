# C16 G24.1 deterministic Windows regression; never opens camera/mic.
$ErrorActionPreference = "Stop"
function RunChecked([string]$Title, [string]$Executable, [string[]]$Arguments) {
    Write-Host ""
    Write-Host ("[G24.1] " + $Title)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw ("[G24.1] FAILED: " + $Title + " (exit " + $LASTEXITCODE + ")")
    }
}
RunChecked "Python syntax" "python" @("-m", "compileall", "-q",
    "satou/control", "satou/desktop_bridge", "satou/voice")
foreach ($testFile in @(
    "test_c16_g233i_managed_session_bridge.py",
    "test_c16_g233j_managed_disconnect.py",
    "test_c16_g233k_live_hold_to_talk.py",
    "test_c16_g233l_mapped_mic_bubble.py",
    "test_c16_g233m_control_only.py",
    "test_c16_g233n_unified_start_pose.py",
    "test_c16_g233o_cross_app_shaka.py",
    "test_c16_g233p_cross_app_rearm.py",
    "test_c16_g233q_cross_app_continuity.py",
    "test_c16_g233r_focus_continuity.py",
    "test_c16_g233s_discord_stop_audit.py",
    "test_c16_g233t_cursor_move_rejection.py",
    "test_c16_g233u_bounded_mouse_fallback.py",
    "test_c16_g233v_full_cross_app_audit.py",
    "test_c16_g233w_live_input_decision.py",
    "test_c16_g233z_handoff_diagnostics.py",
    "test_c16_g234_move_ab_probe.py",
    "test_c16_g234a_move_evidence.py",
    "test_c16_g234b_foreground_desktop.py",
    "test_c16_g234c_readonly_security.py",
    "test_c16_g241_capri_local_action.py",
    "test_s15_c6_5_mic_voice_bridge.py")) {
    RunChecked $testFile "python" @("-m", "unittest", "discover",
        "-s", "tests", "-p", $testFile, "-v")
}
RunChecked "Offline gesture regression (expected 1312/1312)" "python" @(
    "-m", "satou.control.gesture_qa_bundle_g9", "--offline")
RunChecked "Desktop compile" "dotnet" @("build",
    "apps/satou-desktop/Satou.Desktop.csproj")
RunChecked "Avatar smoke (expected 914/914)" "dotnet" @("run", "--project",
    "apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj")
Write-Host ""
Write-Host "[G24.1] Automated checks completed; physical camera+mic acceptance still manual."
Write-Host "Open docs/C16-G24-1-safe-capri-local-action-bridge.md for the manual checklist."

Write-Host "G24.1 local Capri action has no mouse/keyboard/voice output."
Write-Host "G24.1 synthetic suite target: 26/26; G23.4c remains 27/27."
Write-Host "G9 expected 1312/1312; avatar smoke expected 914/914."
Write-Host "No camera, OS input, microphone or network launches automatically."
