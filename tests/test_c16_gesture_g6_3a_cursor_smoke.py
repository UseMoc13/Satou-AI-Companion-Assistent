"""C16-G6.3A: all cursor tests fake; no actual OS mouse or camera access."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import subprocess
import sys
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import (
    ControlMode, ExclusiveControl,
)
from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect
from satou.control.gesture_cursor_smoke_g6_3a import (
    CursorSmokeResult, WindowsCursor, main, run_smoke, MAX_MOVES,
)


class FakeCursor:
    def __init__(self, *, bounds=None, pos=(500, 400)):
        self.rect = bounds if bounds is not None else ScreenRect(0, 0, 1920, 1080)
        self.xy = pos
        self.start = pos
        self.movements = []
        self.keyboard_checks = 0
        self.position_checks = 0
        self.f12_at = None
        self.manual_at = None
        self.move_fails_at = None

    def bounds(self):
        return self.rect

    def position(self):
        self.position_checks += 1
        if self.position_checks == self.manual_at:
            self.xy = (self.xy[0] + 80, self.xy[1] + 80)
        return self.xy

    def f12_pressed(self):
        self.keyboard_checks += 1
        return self.keyboard_checks >= self.f12_at if self.f12_at else False

    def move(self, x, y):
        self.movements.append((x, y))
        if self.move_fails_at is not None and len(self.movements) == self.move_fails_at:
            return False
        self.xy = (x, y)
        return True


class CursorMoveSmokeTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = FakeCursor()
        self.sleeps = []

    def run_case(self, *, approved=True, cursor=None):
        used = self.cursor if cursor is None else cursor
        return run_smoke(
            control=self.owner, lease=self.lease,
            approved=approved, backend_factory=lambda: used,
            sleeper=lambda duration: self.sleeps.append(duration))

    def test_denied_approval_never_constructs_backend(self):
        result = run_smoke(control=self.owner, lease=self.lease, approved=False,
                           backend_factory=lambda: self.fail("opened cursor"))
        self.assertEqual(result, CursorSmokeResult("blocked", "explicit_approval_required"))

    def test_truthy_string_approval_is_refused(self):
        result = run_smoke(control=self.owner, lease=self.lease, approved="yes",
                           backend_factory=lambda: self.fail("opened cursor"))
        self.assertEqual(result.status, "blocked")

    def test_real_pattern_in_mock_moves_four_times_and_returns_start(self):
        result = self.run_case()
        self.assertEqual(result, CursorSmokeResult("completed", "short_pattern_observed", 4))
        self.assertEqual(self.cursor.movements, [
            (516, 400), (524, 412), (508, 412), (500, 400)])
        self.assertEqual(self.cursor.xy, self.cursor.start)
        self.assertGreater(self.cursor.keyboard_checks, 0)
        self.assertTrue(all(0 < x <= 0.02 for x in self.sleeps))

    def test_maximum_displacement_does_not_exceed_24px(self):
        self.run_case()
        for x, y in self.cursor.movements:
            self.assertLessEqual(abs(x - self.cursor.start[0]), 24)
            self.assertLessEqual(abs(y - self.cursor.start[1]), 24)

    def test_near_screen_bottom_right_clamped(self):
        cursor = FakeCursor(pos=(1915, 1075))
        result = self.run_case(cursor=cursor)
        self.assertEqual(result.status, "completed")
        self.assertEqual(cursor.xy, cursor.start)
        self.assertTrue(all(0 <= x < 1920 and 0 <= y < 1080
                            for x, y in cursor.movements))

    def test_negative_origin_virtual_desktop(self):
        cursor = FakeCursor(bounds=ScreenRect(-1920, -240, 3840, 1440),
                            pos=(-1000, 100))
        result = self.run_case(cursor=cursor)
        self.assertEqual(result.status, "completed")
        self.assertEqual(cursor.xy, (-1000, 100))

    def test_f12_pressed_before_any_move_stops(self):
        self.cursor.f12_at = 1
        result = self.run_case()
        self.assertEqual(result, CursorSmokeResult("stopped", "emergency_f12"))
        self.assertEqual(self.cursor.movements, [])

    def test_f12_pressed_after_first_move_never_triggers_another(self):
        # Nine polls before first command, more polls afterwards.
        self.cursor.f12_at = 13
        result = self.run_case()
        self.assertEqual(result.status, "stopped")
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(len(self.cursor.movements), 1)

    def test_manual_takeover_before_first_move(self):
        self.cursor.manual_at = 3
        result = self.run_case()
        self.assertEqual(result.reason, "manual_pointer_takeover")
        self.assertEqual(self.cursor.movements, [])

    def test_manual_takeover_after_first_move_does_not_restore(self):
        self.cursor.manual_at = 15
        result = self.run_case()
        self.assertEqual(result.reason, "manual_pointer_takeover")
        self.assertGreaterEqual(len(self.cursor.movements), 1)
        self.assertNotEqual(self.cursor.xy, self.cursor.start)

    def test_cursor_move_error_does_not_retry(self):
        self.cursor.move_fails_at = 2
        result = self.run_case()
        self.assertEqual(result.status, "stopped")
        self.assertEqual(result.reason, "cursor_move_failed")
        self.assertEqual(len(self.cursor.movements), 2)

    def test_cursor_initially_outside_desktop_denied(self):
        cursor = FakeCursor(pos=(-50, 0))
        result = self.run_case(cursor=cursor)
        self.assertEqual(result.reason, "cursor_outside_screen")
        self.assertEqual(cursor.movements, [])

    def test_invalid_geometry_denied(self):
        cursor = FakeCursor()
        cursor.rect = {"width": 1920}
        result = self.run_case(cursor=cursor)
        self.assertEqual(result.reason, "screen_unavailable")
        self.assertEqual(cursor.movements, [])

    def test_cursor_unavailable_is_sanitized(self):
        class Broken:
            def bounds(self):
                raise OSError("USER PRIVATE DEVICE")
        result = self.run_case(cursor=Broken())
        self.assertEqual(result.reason, "cursor_backend_unavailable")
        self.assertNotIn("PRIVATE", repr(result))

    def test_backend_ctor_failure_is_sanitized(self):
        def fail():
            raise OSError("PRIVATE CURSOR")
        result = run_smoke(control=self.owner, lease=self.lease, approved=True,
                           backend_factory=fail, sleeper=lambda x: None)
        self.assertEqual(result.reason, "cursor_backend_unavailable")
        self.assertNotIn("PRIVATE", repr(result))

    def test_off_mode_rejects_before_backend(self):
        with self.assertRaises(PermissionError):
            run_smoke(control=ExclusiveControl(), lease=self.lease,
                      approved=True, backend_factory=lambda: self.fail("opened"))

    def test_pc_mode_rejects_before_backend(self):
        pc = ExclusiveControl()
        pc.request(ControlMode.PC)
        lease = pc.acknowledge_started(ControlMode.PC)
        with self.assertRaises(PermissionError):
            run_smoke(control=pc, lease=lease, approved=True,
                      backend_factory=lambda: self.fail("opened"))

    def test_pending_pc_switch_revokes_gesture(self):
        self.owner.request(ControlMode.PC)
        with self.assertRaises(PermissionError):
            self.run_case()
        self.assertEqual(self.cursor.movements, [])

    def test_revoke_during_poll_stops_before_new_move(self):
        def sleeper(_):
            self.owner.fail_closed()
        result = run_smoke(control=self.owner, lease=self.lease, approved=True,
                           backend_factory=lambda: self.cursor, sleeper=sleeper)
        self.assertEqual(result.reason, "lease_revoked")
        self.assertEqual(self.cursor.movements, [])

    def test_no_click_or_keyboard_injection_exports(self):
        import satou.control.gesture_cursor_smoke_g6_3a as mod
        self.assertFalse(hasattr(mod, "SendInput"))
        self.assertFalse(hasattr(mod, "mouse_event"))
        self.assertFalse(hasattr(mod, "click"))
        self.assertFalse(hasattr(mod, "VideoCapture"))

    def test_max_moves_constant_is_four(self):
        self.assertEqual(MAX_MOVES, 4)

    def test_cli_rejects_unlisted_flags(self):
        with patch("builtins.input", side_effect=AssertionError("asked")):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([]), 2)
                self.assertEqual(main(["--move-smoke", "--click"]), 2)

    def test_cli_wrong_consent_never_moves(self):
        with patch("builtins.input", return_value=" NO"):
            with patch("satou.control.gesture_cursor_smoke_g6_3a.run_smoke") as f:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["--move-smoke"]), 1)
                f.assert_not_called()

    def test_cli_exact_consent_calls_smoke_once(self):
        with patch("builtins.input", return_value="IZINKAN GERAK KURSOR G6.3A"):
            with patch("satou.control.gesture_cursor_smoke_g6_3a.run_smoke",
                       return_value=CursorSmokeResult("completed",
                                                       "short_pattern_observed", 4)) as f:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["--move-smoke"]), 0)
                self.assertTrue(f.call_args.kwargs["approved"])
                f.assert_called_once()

    def test_cli_leading_whitespace_rejected(self):
        with patch("builtins.input", return_value=" IZINKAN GERAK KURSOR G6.3A"):
            with patch("satou.control.gesture_cursor_smoke_g6_3a.run_smoke") as f:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["--move-smoke"]), 1)
                f.assert_not_called()

    def test_non_windows_real_backend_rejected(self):
        with patch("satou.control.gesture_cursor_smoke_g6_3a.sys.platform", "linux"):
            with self.assertRaises(OSError):
                WindowsCursor()


if __name__ == "__main__":
    unittest.main()
