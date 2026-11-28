"""C16 G9: one-command offline safety regression for G6/G7/G8.

Fixed allowlist of synthetic unittest files only; never loads webcam,
moves the cursor, initiates a PC tool action or connects to cloud.
Individual tests may use fake devices and temporary synthetic files.
"""
from __future__ import annotations

import io
import re
from pathlib import Path
import sys
import unittest

# Explicit filenames: never auto-discover arbitrary user or integration tests.
OFFLINE_SUITES = (
    ("test_c16_gesture_g6_3b45_optin_prearm_bridge.py", 17),
    ("test_c16_gesture_g6_3b44_prearm_stability_mock.py", 13),
    ("test_c16_gesture_g6_3b43_camera_startup_readonly.py", 10),
    ("test_c16_gesture_g6_3b42_readonly_cursor_drift.py", 10),
    ("test_c16_gesture_g6_3b41_startup_takeover_audit.py", 5),
    ("test_c16_gesture_g6_3b_finger_move_gate.py", 44),
    ("test_c16_gesture_g6_3b_camera_cursor_bridge.py", 33),
    ("test_c16_gesture_g6_3b3_motion_quality_mock.py", 6),
    ("test_c16_gesture_g6_3a_cursor_smoke.py", 26),
    ("test_c16_gesture_g6_2_pointer_mapping.py", 27),
    ("test_c16_gesture_g6_offline_intents.py", 26),
    ("test_c16_g7_desktop_input_lock.py", 14),
    ("test_c16_g7_input_lock_entrypoints.py", 9),
    ("test_c16_g8_gesture_motion_smoother.py", 17),
    ("test_c16_g8_smoothed_bridge.py", 11),
    ("test_c16_g8_motion_benchmark.py", 5),
    ("test_c16_g9_offline_qa_bundle.py", 4),
    ("test_c16_g10_local_gesture_status.py", 22),
    ("test_c16_g101_runtime_status_projection.py", 16),
    ("test_c16_g101_runtime_status_bridge.py", 13),
    ("test_c16_g101_status_demo.py", 6),
    ("test_c16_g11_extended_f12_movement.py", 25),
    ("test_c16_g12_cvzone_finger_preview.py", 30),
    ("test_c16_g121_thumb_geometry.py", 10),
    ("test_c16_g122_thumb_palm_fold.py", 10),
    ("test_c16_g123_thumb_touch_skeleton.py", 18),
    ("test_c16_g13_optin_click.py", 28),
    ("test_c16_g14_three_gesture_desktop.py", 37),
    ("test_c16_g141_palm_deadzone_cursor_only.py", 19),
    ("test_c16_g142_open_palm_smooth_holds.py", 28),
    ("test_c16_g143_four_way_scroll.py", 36),
    ("test_c16_g144_slow_cursor_easy_scroll.py", 13),
    ("test_c16_g144_startup_center_scroll_stationary.py", 5),
    ("test_c16_g15_capri_gesture_settings.py", 24),
    ("test_c16_g171_cursor_scroll_audit.py", 11),
    ("test_c16_g172_startup_stop_lifecycle.py", 8),
    ("test_c16_g173_dependency_import_diagnostics.py", 10),
    ("test_c16_g174_startup_import_matrix.py", 9),
    ("test_c16_g175_landmarker_preflight.py", 9),
    ("test_c16_g176_launch_parity.py", 10),
    ("test_c16_g177_g15_lock_thread_parity.py", 8),
    ("test_c16_g178_prelock_native_import.py", 10),
    ("test_c16_g191_deadzone_visual_contract.py", 10),
    ("test_c16_g192_vertical_deadzone_contract.py", 11),
    ("test_c16_g181_extended_pose_catalog.py", 16),
    ("test_c16_g193_mapping_runtime_optin.py", 27),
    ("test_c16_g193c_recoverable_rate_limits.py", 14),
    ("test_c16_g194_session_preview_pacing.py", 19),
    ("test_c16_g195_cursor_middleclick_camera_metrics.py", 8),
    ("test_c16_g1951_cursor_microjitter_stability.py", 4),
    ("test_c16_g196_fresh_frame_capture.py", 13),
    ("test_c16_g20_versioned_gesture_consent.py", 10),
    ("test_c16_g211_mouse_dispatcher.py", 13),
    ("test_c16_g212_bounded_drag_release.py", 23),
    ("test_c16_g213_pose_expansion_migration.py", 18),
    ("test_c16_g214_low_latency_pose_blip.py", 19),
    ("test_c16_g215_cursor_anchor_rate_hints.py", 18),
    ("test_c16_g221_bounded_foreground_navigation.py", 41),
    ("test_c16_g222_rate_controls.py", 19),
    ("test_c16_g223_selectable_neutral_rearm.py", 25),
    ("test_c16_g224_live_rate_diagnostics.py", 25),
    ("test_c16_g231_mic_owner_protocol.py", 25),
    ("test_c16_g232_owner_loop_preflight.py", 11),
    ("test_c16_g233a_owner_ack_authority.py", 10),
    ("test_c16_g233b_recorder_adapter.py", 12),
    ("test_c16_g233c_engine_owner_hook.py", 6),
    ("test_c16_g233d_owner_lifecycle.py", 10),
    ("test_c16_g233e_stale_event_recovery.py", 7),
    ("test_c16_g233f_owner_interrupts.py", 10),
    ("test_c16_g233g_runtime_exit_bridge.py", 11),
    ("test_c16_g233h_trusted_child_lease.py", 12),
    ("test_c16_g233i_managed_session_bridge.py", 10),
    ("test_c16_g233j_managed_disconnect.py", 7),
    ("test_c16_g233k_live_hold_to_talk.py", 15),
    ("test_c16_g233l_mapped_mic_bubble.py", 12),
    ("test_c16_g233m_control_only.py", 6),
    ("test_c16_g233n_unified_start_pose.py", 7),
    ("test_c16_g233o_cross_app_shaka.py", 12),
    ("test_c16_g233p_cross_app_rearm.py", 8),
    ("test_c16_g233q_cross_app_continuity.py", 6),
    ("test_c16_g233r_focus_continuity.py", 6),
    ("test_c16_g233s_discord_stop_audit.py", 6),
    ("test_c16_g233t_cursor_move_rejection.py", 6),
    ("test_c16_g233u_bounded_mouse_fallback.py", 12),
    ("test_c16_g233v_full_cross_app_audit.py", 10),
    ("test_c16_g233w_live_input_decision.py", 13),
    ("test_c16_g233z_handoff_diagnostics.py", 11),
    ("test_c16_g242_keyboard_slots.py", 36),
    ("test_c16_g243_preview_window.py", 43),
    ("test_c16_g244_preview_themes.py", 49),
    ("test_c16_g245a_preview_hover_controls.py", 29),
    ("test_c16_g245b_gesture_state_feedback.py", 37),
    ("test_c16_g245c_hold_prepress_stability.py", 22),
    ("test_c16_g246_same_pose_auto_rearm.py", 27),
    ("test_c16_g246b_left_auto_drag.py", 28),
    ("test_c16_g246c_hold_first_cursor_motion.py", 30),
)
EXPECTED_TOTAL = sum(n for _, n in OFFLINE_SUITES)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args != ["--offline"]:
        print("Usage: python -m satou.control.gesture_qa_bundle_g9 --offline")
        print("[C16-G9] No camera or native input is invoked.")
        return 2
    folder = Path(__file__).resolve().parents[2] / "tests"
    if not folder.is_dir():
        print("[C16-G9] blocked: tests_directory_missing")
        return 1
    count = 0
    for filename, expected in OFFLINE_SUITES:
        test_file = folder / filename
        if not test_file.is_file():
            print(f"[C16-G9] blocked: suite_missing: {filename}")
            return 1
        loader = unittest.TestLoader()
        try:
            suite = loader.discover(str(folder), pattern=filename,
                                    top_level_dir=str(folder))
            runner = unittest.TextTestRunner(stream=io.StringIO(),
                                             verbosity=0)
            result = runner.run(suite)
        except Exception:
            print(f"[C16-G9] failed: suite_exception: {filename}")
            return 1
        if not result.wasSuccessful() or result.testsRun != expected:
            # Runner captures raw tracebacks to avoid exposing local paths
            # or arbitrary exception payloads. Safe test METHOD names only.
            failing = result.failures + result.errors
            methods = []
            for case, _traceback in failing[:4]:
                name = case.id().rsplit(".", 1)[-1]
                if re.fullmatch(r"test_[A-Za-z0-9_]{1,96}", name):
                    methods.append(name)
                else:
                    methods.append("unknown_test")
            description = ",".join(methods) if methods else "count_mismatch"
            print(f"[C16-G9] failed: {filename}; "
                  f"observed={result.testsRun}; expected={expected}; "
                  f"failures={len(result.failures)}; "
                  f"errors={len(result.errors)}; "
                  f"methods={description}; "
                  "run suite alone with -v to diagnose.")
            return 1
        count += result.testsRun
        print(f"[C16-G9] PASS: {filename}; tests={result.testsRun}")
    if count != EXPECTED_TOTAL:
        print("[C16-G9] failed: aggregate_mismatch")
        return 1
    print(f"[C16-G9] PASS: total={count}/{EXPECTED_TOTAL}; "
          "camera=OFF; cursor_moves=0; cloud=OFF.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
