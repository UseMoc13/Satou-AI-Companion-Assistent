"""C16-G6.2 synthetic desktop coordinate mapper: ZERO OS interaction."""
from __future__ import annotations

import math
import unittest

from satou.control.exclusive_modes_c16 import (
    ControlLease, ControlMode, ExclusiveControl,
)
from satou.control.gesture_intent_g6 import GesturePreview
from satou.control.gesture_pointer_mapping_g6_2 import (
    MappingConfig, PixelPreview, ScreenRect, map_pointer_preview,
)


class PointerMapperG62Tests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.screen = ScreenRect(left=0, top=0, width=1920, height=1080)

    def map(self, gesture, *, screen=None, config=None):
        return map_pointer_preview(
            gesture, self.screen if screen is None else screen,
            control=self.owner, lease=self.lease, config=config)

    def test_center_maps_to_center_screen(self):
        result = self.map(GesturePreview("move_preview", "open", 0.5, 0.5))
        self.assertEqual(result, PixelPreview("pointer_preview", "mapped", 960, 540))

    def test_camera_active_area_edges_expand_to_display_edges(self):
        self.assertEqual(
            self.map(GesturePreview("move_preview", "open", 0.12, 0.12)),
            PixelPreview("pointer_preview", "mapped", 0, 0))
        self.assertEqual(
            self.map(GesturePreview("move_preview", "open", 0.88, 0.88)),
            PixelPreview("pointer_preview", "mapped", 1919, 1079))

    def test_outside_active_area_stays_within_display(self):
        for x, y in ((0.0, 0.0), (1.0, 1.0), (0.0, 1.0), (1.0, 0.0)):
            with self.subTest(x=x, y=y):
                p = self.map(GesturePreview("move_preview", "open", x, y))
                self.assertTrue(0 <= p.x <= 1919)
                self.assertTrue(0 <= p.y <= 1079)

    def test_multi_monitor_virtual_desktop_negative_origin(self):
        virtual = ScreenRect(-1920, -240, 3840, 1440)
        low = self.map(GesturePreview("move_preview", "open", 0.0, 0.0),
                       screen=virtual)
        high = self.map(GesturePreview("move_preview", "open", 1.0, 1.0),
                        screen=virtual)
        self.assertEqual((low.x, low.y), (-1920, -240))
        self.assertEqual((high.x, high.y), (1919, 1199))

    def test_custom_config_can_mirror_horizontal_display(self):
        p = self.map(GesturePreview("move_preview", "open", 0.12, 0.5),
                     config=MappingConfig(invert_x=True))
        self.assertEqual((p.x, p.y), (1919, 540))

    def test_can_mirror_y_independently(self):
        p = self.map(GesturePreview("move_preview", "open", 0.5, 0.12),
                     config=MappingConfig(invert_y=True))
        self.assertEqual((p.x, p.y), (960, 1079))

    def test_can_set_zero_margin_for_full_camera_range(self):
        p = self.map(GesturePreview("move_preview", "open", 0.25, 0.5),
                     config=MappingConfig(margin_x=0.0, margin_y=0.0))
        self.assertEqual(p.x, round(0.25 * 1919))

    def test_hold_preview_inert_and_separate_from_click(self):
        p = self.map(GesturePreview("hold_preview", "pinch_pending", 0.5, 0.5))
        self.assertEqual(p.kind, "hold_preview")

    def test_pinch_click_candidate_does_not_execute_click(self):
        p = self.map(GesturePreview("click_preview", "pinch_confirmed", 0.5, 0.5))
        self.assertEqual(p.kind, "pinch_candidate")
        self.assertEqual((p.x, p.y), (960, 540))

    def test_lost_hand_pauses_without_reusing_old_coordinates(self):
        p = self.map(GesturePreview("paused", "no_hand", 0.4, 0.5))
        self.assertEqual(p, PixelPreview("paused", "tracking_not_ready"))
        self.assertIsNone(p.x)
        self.assertIsNone(p.y)

    def test_blocked_preview_never_mapped(self):
        p = self.map(GesturePreview("blocked", "invalid_landmarks", 0.5, 0.5))
        self.assertEqual(p.kind, "paused")

    def test_unknown_preview_action_rejected(self):
        p = self.map(GesturePreview("system_click", "open", 0.5, 0.5))
        self.assertEqual(p, PixelPreview("blocked", "unsupported_preview"))

    def test_no_raw_coordinates_or_private_reason_exposed_on_bad_input(self):
        p = self.map(GesturePreview("move_preview", "PRIVATE", -99, 0.5))
        self.assertEqual(p, PixelPreview("blocked", "invalid_coordinates"))
        self.assertNotIn("PRIVATE", repr(p))

    def test_nan_or_infinity_rejected(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(bad=bad):
                p = self.map(GesturePreview("move_preview", "open", bad, 0.5))
                self.assertEqual(p.reason, "invalid_coordinates")

    def test_bool_coordinates_rejected(self):
        self.assertEqual(
            self.map(GesturePreview("move_preview", "open", True, 0.5)).reason,
            "invalid_coordinates")

    def test_missing_coordinates_rejected(self):
        self.assertEqual(
            self.map(GesturePreview("move_preview", "open")).reason,
            "invalid_coordinates")

    def test_malformed_preview_type_rejected(self):
        self.assertEqual(self.map({"kind":"click_preview"}).reason,
                         "invalid_preview")

    def test_forged_lease_cannot_map_preview(self):
        with self.assertRaises(PermissionError):
            map_pointer_preview(
                GesturePreview("move_preview", "open", 0.5, 0.5),
                self.screen, control=self.owner,
                lease=ControlLease(ControlMode.GESTURE, -1))

    def test_pc_mode_lease_cannot_map_gesture(self):
        pc = ExclusiveControl()
        pc.request(ControlMode.PC)
        lease = pc.acknowledge_started(ControlMode.PC)
        with self.assertRaises(PermissionError):
            map_pointer_preview(
                GesturePreview("click_preview", "pinch_confirmed", 0.5, 0.5),
                self.screen, control=pc, lease=lease)

    def test_lease_revocation_stops_even_synthetic_mapping(self):
        self.owner.fail_closed()
        with self.assertRaises(PermissionError):
            self.map(GesturePreview("move_preview", "open", 0.5, 0.5))

    def test_pending_switch_to_pc_denies_gesture(self):
        self.owner.request(ControlMode.PC)
        with self.assertRaises(PermissionError):
            self.map(GesturePreview("move_preview", "open", 0.5, 0.5))

    def test_screen_dimensions_must_be_int_and_bounded(self):
        for values in ((0, 0, 0, 1080), (0, 0, True, 1080),
                       (0, 0, 1920.5, 1080), (0, 0, 50000, 1080),
                       (100000, 0, 1000, 1000)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                ScreenRect(*values)

    def test_negative_origin_allowed(self):
        a = ScreenRect(-1920, -500, 3200, 1800)
        self.assertEqual(a.left, -1920)

    def test_invalid_margin_values_denied(self):
        for args in (
            {"margin_x": 0.5}, {"margin_x": -0.01},
            {"margin_y": math.nan}, {"margin_y": float("inf")},
            {"invert_x": "yes"}, {"margin_x": True},
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                MappingConfig(**args)

    def test_invalid_runtime_config_is_safe(self):
        p = self.map(GesturePreview("move_preview", "open", 0.5, 0.5),
                     config="PRIVATE")
        self.assertEqual(p.reason, "invalid_config")
        self.assertNotIn("PRIVATE", repr(p))

    def test_invalid_screen_type_is_safe(self):
        p = self.map(GesturePreview("move_preview", "open", 0.5, 0.5),
                     screen="PRIVATE")
        self.assertEqual(p.reason, "invalid_screen")

    def test_no_os_input_helpers_in_pure_mapper(self):
        import satou.control.gesture_pointer_mapping_g6_2 as mod
        self.assertFalse(hasattr(mod, "SetCursorPos"))
        self.assertFalse(hasattr(mod, "click"))
        self.assertFalse(hasattr(mod, "send_input"))
        self.assertFalse(hasattr(mod, "VideoCapture"))
        self.assertFalse(hasattr(mod, "cv2"))
        self.assertFalse(hasattr(mod, "mediapipe"))


if __name__ == "__main__":
    unittest.main()
