"""C16 G23.4 synthetic-only acceptance: no Win32 or camera calls."""
from contextlib import redirect_stdout
import io
import unittest
from unittest.mock import patch

from satou.control.gesture_win32_move_ab_g234 import (
    STEP_PX, CONSENT, absolute_coordinates, consent_valid, main,
    plan_horizontal_step, validated_rect, _send_absolute,
    _MOUSEEVENTF_MOVE, _MOUSEEVENTF_ABSOLUTE, _MOUSEEVENTF_VIRTUALDESK,
    _Input,
)


class MovementABOfflineTests(unittest.TestCase):
    def test_plan_bounded_horizontal(self):
        self.assertEqual(plan_horizontal_step((100, 100), (0, 0, 500, 400)),
                         (148, 100))

    def test_plan_from_right_edge_goes_left(self):
        self.assertEqual(plan_horizontal_step((480, 100), (0, 0, 500, 400)),
                         (432, 100))

    def test_plan_from_virtual_negative_monitor(self):
        self.assertEqual(plan_horizontal_step((-1900, 100),
                                              (-1920, 0, 1920, 1080)),
                         (-1852, 100))

    def test_target_must_stay_within_desktop(self):
        self.assertIsNone(plan_horizontal_step((600, 10),
                                               (0, 0, 200, 300)))
        self.assertIsNone(plan_horizontal_step((10, 0),
                                               (0, 0, 40, 50)))

    def test_step_always_capped(self):
        self.assertIsNone(plan_horizontal_step((20, 20),
                                               (0, 0, 500, 500), STEP_PX + 1))
        self.assertIsNone(plan_horizontal_step((20, 20),
                                               (0, 0, 500, 500), 0))
        self.assertIsNone(plan_horizontal_step((20, 20),
                                               (0, 0, 500, 500), True))

    def test_rect_rejects_bool_and_bad_types(self):
        self.assertFalse(validated_rect((True, 0, 600, 400)))
        self.assertFalse(validated_rect([0, 0, 600, 400]))
        self.assertFalse(validated_rect((0, 0, 0, 400)))

    def test_absolute_normalizes_both_edges(self):
        rect = (0, 0, 1920, 1080)
        self.assertEqual(absolute_coordinates((0, 0), rect), (0, 0))
        self.assertEqual(absolute_coordinates((1919, 1079), rect),
                         (65535, 65535))

    def test_absolute_negative_virtual_origin(self):
        rect = (-1920, -1080, 1920, 1080)
        self.assertEqual(absolute_coordinates((-1920, -1080), rect), (0, 0))
        self.assertEqual(absolute_coordinates((1919, 1079), rect),
                         (65535, 65535))

    def test_absolute_rejects_outside_and_invalid(self):
        rect = (0, 0, 1920, 1080)
        self.assertIsNone(absolute_coordinates((1920, 500), rect))
        self.assertIsNone(absolute_coordinates((0, 0), (0, 0, 1, 1)))
        self.assertIsNone(absolute_coordinates((True, 0), rect))

    def test_strict_session_consent(self):
        self.assertTrue(consent_valid(CONSENT))
        self.assertFalse(consent_valid(CONSENT + " "))
        self.assertFalse(consent_valid("yes"))
        self.assertFalse(consent_valid(True))

    def test_unknown_flag_never_loads_native_api(self):
        output = io.StringIO()
        with patch(
                "satou.control.gesture_win32_move_ab_g234._native_api",
                side_effect=AssertionError("native API must not load")), \\
             redirect_stdout(output):
            self.assertEqual(main([]), 2)
        self.assertIn("No Win32 calls", output.getvalue())

    def test_sendinput_packet_has_move_flags_only(self):
        calls = []
        class FakeApi:
            def SendInput(self, n, packet, size):
                calls.append((n, packet[0].type, packet[0].mi.dwFlags, size))
                return 1
        self.assertTrue(_send_absolute(FakeApi(), (100, 100),
                                       (0, 0, 1920, 1080)))
        self.assertEqual(calls[0][0], 1)
        self.assertEqual(calls[0][1], 0)  # INPUT_MOUSE
        self.assertEqual(calls[0][2],
                         _MOUSEEVENTF_MOVE | _MOUSEEVENTF_ABSOLUTE |
                         _MOUSEEVENTF_VIRTUALDESK)
        self.assertGreater(calls[0][3], 0)


if __name__ == "__main__":
    unittest.main()
