"""G23.3u bounded relative movement fallback: synthetic Win32 tests only."""
import unittest
from types import SimpleNamespace

from satou.control.gesture_cursor_fallback_g233u import bounded_relative_move
from satou.control.gesture_windows_input_g14 import GestureWindowsCursor


class RelativeMovementTests(unittest.TestCase):
    def make(self, *, native_ok=False, send_ok=True, apply=True, allowed=True,
             f12=False, physical=False):
        xy = [350, 250]
        calls = []
        class FakeAPI:
            def SetCursorPos(self, x, y):
                calls.append(("native", x, y))
                if native_ok:
                    xy[:] = [x, y]
                return 1 if native_ok else 0

            def SendInput(self, count, data, sz):
                calls.append(("fallback", count, data[0].mi.dwFlags,
                              data[0].mi.dx, data[0].mi.dy))
                if send_ok and apply:
                    xy[0] += data[0].mi.dx
                    xy[1] += data[0].mi.dy
                return 1 if send_ok else 0

        obj = object.__new__(GestureWindowsCursor)
        obj._api = FakeAPI()
        obj._held = False
        obj._held_right = False
        obj.allow_restricted_move_fallback = allowed
        obj.f12_pressed = lambda: f12
        obj.buttons_pressed = lambda: physical
        obj.position = lambda: tuple(xy)
        obj.bounds = lambda: SimpleNamespace(
            left=0, top=0, width=1600, height=900)
        return obj, xy, calls

    def test_relative_guard_bounded(self):
        self.assertEqual(
            bounded_relative_move((350, 250), (365, 265),
                                  (0, 0, 1600, 900)), (15, 15))

    def test_guard_rejects_large_jump(self):
        self.assertIsNone(bounded_relative_move(
            (350, 250), (420, 250), (0, 0, 1600, 900)))

    def test_guard_rejects_invalid_target(self):
        self.assertIsNone(bounded_relative_move(
            (350, 250), (-1, 10), (0, 0, 1600, 900)))

    def test_native_success_never_sends_fallback(self):
        obj, xy, calls = self.make(native_ok=True)
        self.assertTrue(obj.move(365, 258))
        self.assertEqual(xy, [365, 258])
        self.assertEqual(len(calls), 1)

    def test_opt_out_rejects_without_fallback(self):
        obj, xy, calls = self.make(allowed=False)
        self.assertFalse(obj.move(365, 258))
        self.assertEqual(len(calls), 1)

    def test_native_failure_uses_one_bounded_move(self):
        obj, xy, calls = self.make()
        self.assertTrue(obj.move(366, 246))
        self.assertEqual(xy, [366, 246])
        self.assertEqual(calls[-1], ("fallback", 1, 1, 16, -4))
        self.assertEqual(len(calls), 2)

    def test_sendinput_denied_fails_closed(self):
        obj, xy, calls = self.make(send_ok=False)
        self.assertFalse(obj.move(366, 246))
        self.assertEqual(xy, [350, 250])
        self.assertEqual(len(calls), 2)

    def test_sendinput_ignored_fails_readback(self):
        obj, xy, calls = self.make(apply=False)
        self.assertFalse(obj.move(366, 246))
        self.assertEqual(xy, [350, 250])

    def test_physical_mouse_suppresses_fallback(self):
        obj, xy, calls = self.make(physical=True)
        self.assertFalse(obj.move(365, 258))
        self.assertEqual(len(calls), 1)

    def test_f12_suppresses_fallback(self):
        obj, xy, calls = self.make(f12=True)
        self.assertFalse(obj.move(365, 258))
        self.assertEqual(len(calls), 1)

    def test_held_gesture_button_suppresses_fallback(self):
        obj, xy, calls = self.make()
        obj._held = True
        self.assertFalse(obj.move(365, 258))
        self.assertEqual(len(calls), 1)

    def test_oversized_delta_cannot_fallback(self):
        obj, xy, calls = self.make()
        self.assertFalse(obj.move(450, 258))
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
