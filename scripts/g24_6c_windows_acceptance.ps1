# C16 G24.6c deterministic Windows regression; never opens camera/mic.
$ErrorActionPreference = "Stop"
function RunChecked([string]$Title, [string]$Executable, [string[]]$Arguments) {
    Write-Host ""
    Write-Host ("[G24.6c] " + $Title)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw ("[G24.6c] FAILED: " + $Title + " (exit " + $LASTEXITCODE + ")")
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
    "test_c16_g242_keyboard_slots.py",
    "test_c16_g243_preview_window.py",
    "test_c16_g244_preview_themes.py",
    "test_c16_g245a_preview_hover_controls.py",
    "test_c16_g245b_gesture_state_feedback.py",
    "test_c16_g245c_hold_prepress_stability.py",
    "test_c16_g246_same_pose_auto_rearm.py",
    "test_c16_g246b_left_auto_drag.py",
    "test_c16_g246c_hold_first_cursor_motion.py",
    "test_s15_c6_5_mic_voice_bridge.py")) {
    RunChecked $testFile "python" @("-m", "unittest", "discover",
        "-s", "tests", "-p", $testFile, "-v")
}
RunChecked "Offline gesture regression (expected 1587/1587)" "python" @(
    "-m", "satou.control.gesture_qa_bundle_g9", "--offline")
RunChecked "Desktop compile" "dotnet" @("build",
    "apps/satou-desktop/Satou.Desktop.csproj")
RunChecked "Avatar smoke (expected 989/989)" "dotnet" @("run", "--project",
    "apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj")
Write-Host ""
Write-Host "[G24.6c] Automated checks completed; physical camera/overlay/mic acceptance still manual."
Write-Host "Open docs/C16-G24-6c-hold-first-cursor-motion.md for the manual checklist."

Write-Host "Themes remain render-only and off until a separately approved camera session begins."
Write-Host "G24.6c theme synthetic tests target: 49/49; G24.3 preview 43/43; G24.2 keyboard 36/36."
Write-Host "G9 expected 1587/1587; avatar smoke expected 989/989; Windows owner tests must confirm."
Write-Host "No webcam, actual OS input, cursor overlay display or camera window mutation runs automatically."
