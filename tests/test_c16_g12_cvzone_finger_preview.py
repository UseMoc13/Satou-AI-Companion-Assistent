"""G12: synthetic-only CVZone-adapted 5-finger camera preview regression.

ALL tests use fake hands/cameras. Never open a physical webcam, move the
Windows cursor, click, write screenshots or contact a cloud provider.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import math
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_finger_states_g12 import (
    classify_fingers, UNKNOWN, FINGER_NAMES,
)
from satou.control.gesture_camera_g6_1 import (
    G12_APPROVAL, APPROVAL, CameraResult,
    preview_local_camera, main,
)
from satou.control.desktop_input_lock_g7 import InputLockDenied
from test_c16_gesture_g6_3b_camera_cursor_bridge import (
    FakeCV, FakeMP, Monotonic,
)


def hand(*, thumb=False, index=False, middle=False, ring=False, pinky=False):
    """Synthetic upright palm, positive x right and fingers upward."""
    p = [NormalizedPoint(0.5, 0.55) for _ in range(21)]
    p[0] = NormalizedPoint(0.50, 0.82)  # wrist
    p[9] = NormalizedPoint(0.50, 0.50)  # middle MCP / palm axis
    p[2] = NormalizedPoint(0.34, 0.60)  # thumb MCP
    p[3] = NormalizedPoint(0.26, 0.58)  # thumb IP
    p[5] = NormalizedPoint(0.44, 0.50)  # index MCP
    p[4] = (NormalizedPoint(0.13, 0.56) if thumb
            else NormalizedPoint(0.46, 0.62))
    for tip, pip, x, extended in (
        (8, 6, 0.44, index),
        (12, 10, 0.50, middle),
        (16, 14, 0.57, ring),
        (20, 18, 0.64, pinky),
    ):
        p[pip] = NormalizedPoint(x, 0.40)
        p[tip] = NormalizedPoint(x, 0.16 if extended else 0.53)
    return p


def rotated(points, angle):
    a = math.radians(angle)
    return [
        NormalizedPoint(
            0.5 + (p.x - .5) * math.cos(a) - (p.y - .5) * math.sin(a),
            0.5 + (p.x - .5) * math.sin(a) + (p.y - .5) * math.cos(a))
        for p in points
    ]


class CvzoneAdaptedFingerStatesTests(unittest.TestCase):
    def test_open_palm_all_five_extended(self):
        out = classify_fingers(hand(thumb=True, index=True, middle=True,
                                    ring=True, pinky=True))
        self.assertEqual(out.label, "OPEN_PALM")
        self.assertEqual(out.count, 5)
        self.assertEqual(out.states, (True,) * 5)

    def test_closed_fist_zero(self):
        out = classify_fingers(hand())
        self.assertEqual(out.label, "FIST")
        self.assertEqual(out.count, 0)

    def test_only_index(self):
        out = classify_fingers(hand(index=True))
        self.assertEqual(out.label, "INDEX_ONLY")
        self.assertEqual(out.states, (False, True, False, False, False))

    def test_peace_sign_two(self):
        out = classify_fingers(hand(index=True, middle=True))
        self.assertEqual(out.label, "PEACE")
        self.assertEqual(out.count, 2)

    def test_thumb_only(self):
        out = classify_fingers(hand(thumb=True))
        self.assertEqual(out.label, "THUMB_ONLY")
        self.assertEqual(out.count, 1)

    def test_other_open_finger_combination(self):
        out = classify_fingers(hand(index=True, pinky=True))
        self.assertEqual(out.label, "OTHER")
        self.assertEqual(out.count, 2)

    def test_horizontal_rotation_preserves_index(self):
        original = hand(index=True)
        self.assertEqual(classify_fingers(rotated(original, 90)).label,
                         "INDEX_ONLY")

    def test_mirrored_hand_preserves_thumb_rule(self):
        mirror = [NormalizedPoint(1 - p.x, p.y) for p in hand(thumb=True)]
        self.assertEqual(classify_fingers(mirror).label, "THUMB_ONLY")

    def test_rotated_open_palm(self):
        self.assertEqual(classify_fingers(rotated(
            hand(thumb=True, index=True, middle=True, ring=True, pinky=True),
            -55)).label, "OPEN_PALM")

    def test_ambiguous_thumb_returns_uncertain_not_fake_count(self):
        points = hand(index=True)
        points[4] = points[3]
        out = classify_fingers(points)
        self.assertEqual(out.label, "UNSURE")
        self.assertIsNone(out.count)
        self.assertIsNone(out.states[0])

    def test_small_palm_fails_closed(self):
        pts = hand(index=True)
        pts[9] = NormalizedPoint(.50, .81)
        self.assertEqual(classify_fingers(pts), UNKNOWN)

    def test_invalid_hand_lengths_and_points_fail_closed(self):
        for bad in ([], [None] * 21, hand()[:-1],
                    hand()[:-1] + [NormalizedPoint(-1, 0)],
                    hand()[:-1] + [NormalizedPoint(math.nan, 0)],
                    hand()[:-1] + [NormalizedPoint(True, 0)],
                    "private_hand_text"):
            with self.subTest(kind=type(bad).__name__):
                self.assertEqual(classify_fingers(bad), UNKNOWN)

    def test_finger_state_text_is_safe_and_fixed(self):
        out = classify_fingers(hand(index=True))
        self.assertEqual(out.preview_text(), "T I M R P: 0 1 0 0 0")
        self.assertEqual(FINGER_NAMES,
                         ("thumb", "index", "middle", "ring", "pinky"))

    def test_classifier_has_no_camera_cursor_or_cloud_apis(self):
        from satou.control import gesture_finger_states_g12 as module
        self.assertFalse(hasattr(module, "move"))
        self.assertFalse(hasattr(module, "click"))
        for dependency in ("cv2", "mediapipe", "subprocess", "socket"):
            self.assertNotIn(dependency, vars(module))


class PreviewCV(FakeCV):
    def __init__(self):
        super().__init__()
        self.texts = []
        self.lines = []
        self.circles = []

    def putText(self, frame, text, *args):
        self.texts.append(text)

    def imshow(self, title, frame):
        self.windows += 1

    def destroyWindow(self, title):
        self.closed = True

    def line(self, frame, start, end, color, thickness):
        self.lines.append((start, end, color, thickness))

    def circle(self, frame, center, radius, color, thickness):
        self.circles.append((center, radius, color, thickness))


class G12CameraPreviewTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.model = Path(self.temp.name) / "hand_landmarker.task"
        self.model.write_bytes(b"x" * 100001)
        self.cv = PreviewCV()
        self.cv.escape_at = 6
        p = hand(index=True)
        self.mp = FakeMP([
            [[SimpleNamespace(x=v.x, y=v.y) for v in p]]
            for _ in range(12)
        ])

    def session(self, **kwargs):
        return preview_local_camera(
            control=self.owner, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            clock=Monotonic(), **kwargs)

    def test_camera_only_preview_displays_index_and_finger_bits(self):
        result = self.session(finger_preview_enabled=True)
        self.assertEqual(result.reason, "user_stop")
        self.assertTrue(self.cv.capture.released)
        self.assertTrue(self.cv.closed)
        self.assertTrue(any("INDEX_ONLY" in t for t in self.cv.texts))
        self.assertTrue(any("T I M R P: 0 1 0 0 0" in t
                            for t in self.cv.texts))

    def test_legacy_camera_preview_has_no_finger_overlay(self):
        self.session()
        self.assertFalse(any("G12 FINGERS" in t for t in self.cv.texts))

    def test_invalid_finger_mode_denied_before_camera(self):
        out = self.session(finger_preview_enabled="yes")
        self.assertEqual(out.reason, "invalid_finger_preview_mode")
        self.assertEqual(self.cv.created, 0)

    def test_no_hand_shows_uncertain_not_click(self):
        self.mp = FakeMP([[]] * 12)
        out = self.session(finger_preview_enabled=True)
        self.assertEqual(out.click_previews, 0)
        self.assertTrue(any("UNSURE" in t for t in self.cv.texts))

    def test_g12_exact_consent_blocks_legacy_approval(self):
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_camera_g6_1.run_with_input_lock") as lock, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-preview-g12"]), 1)
        lock.assert_not_called()

    def test_g12_approval_invokes_trusted_lock(self):
        result = CameraResult("stopped", "user_stop", 20, 0)
        with patch("builtins.input", return_value=G12_APPROVAL), \
             patch("satou.control.gesture_camera_g6_1.run_with_input_lock",
                   side_effect=lambda action: action()) as lock, \
             patch("satou.control.gesture_camera_g6_1.preview_local_camera",
                   return_value=result) as camera, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-preview-g12"]), 0)
        self.assertEqual(lock.call_count, 1)
        self.assertIs(camera.call_args.kwargs["finger_preview_enabled"], True)

    def test_g12_lock_busy_prevents_camera(self):
        with patch("builtins.input", return_value=G12_APPROVAL), \
             patch("satou.control.gesture_camera_g6_1.run_with_input_lock",
                   side_effect=InputLockDenied("busy")), \
             patch("satou.control.gesture_camera_g6_1.preview_local_camera") as camera, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-preview-g12"]), 1)
        camera.assert_not_called()

    def test_unknown_camera_argument_never_prompts(self):
        with patch("builtins.input", side_effect=AssertionError("must not prompt")), \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--finger-preview-g12", "--click"]), 2)

    def test_g12_approval_does_not_start_legacy_camera(self):
        with patch("builtins.input", return_value=G12_APPROVAL), \
             patch("satou.control.gesture_camera_g6_1.preview_local_camera") as camera, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--camera-preview"]), 1)
        camera.assert_not_called()


class G12MovementOverlayTests(unittest.TestCase):
    """Real controller logic with a FAKE cursor and FAKE camera only."""

    def session(self, overlay: bool = False, hands_present: bool = True):
        from satou.control.gesture_finger_cursor_g6_3b import run_finger_session
        from test_c16_gesture_g6_3b_camera_cursor_bridge import FakeCursor
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        model = Path(temp.name) / "hand_landmarker.task"
        model.write_bytes(b"x" * 100001)
        cv = PreviewCV()
        cv.escape_at = 13
        frames = []
        for i in range(30):
            if not hands_present:
                frames.append([])
            else:
                p = hand(index=True)
                p[8] = NormalizedPoint(0.44 + 0.015 * (i % 15), 0.16)
                frames.append([[
                    SimpleNamespace(x=v.x, y=v.y) for v in p
                ]])
        mp = FakeMP(frames)
        cursor = FakeCursor()
        result = run_finger_session(
            control=owner, lease=lease, approved=True,
            model_path=model, cv2_module=cv, mp_module=mp,
            cursor_factory=lambda: cursor, clock=Monotonic(),
            prearm_enabled=True, smooth_enabled=True,
            extended_enabled=True, finger_overlay_enabled=overlay)
        return result, cursor, cv

    def test_live_mock_overlay_labels_index_only(self):
        result, cursor, cv = self.session(overlay=True)
        self.assertEqual(result.reason, "user_stop")
        self.assertTrue(any("G12 FIVE FINGERS: INDEX_ONLY" in t
                            for t in cv.texts))
        self.assertTrue(cv.capture.released)

    def test_overlay_does_not_change_real_cursor_decisions(self):
        normal, cursor1, cv1 = self.session(overlay=False)
        labeled, cursor2, cv2 = self.session(overlay=True)
        self.assertEqual(normal.reason, labeled.reason)
        self.assertEqual(cursor1.moves, cursor2.moves)
        self.assertEqual(normal.moves, labeled.moves)
        self.assertFalse(any("G12 FIVE FINGERS:" in t for t in cv1.texts))
        self.assertTrue(any("G12 FIVE FINGERS:" in t for t in cv2.texts))

    def test_without_extended_mode_overlay_denied_before_camera(self):
        from satou.control.gesture_finger_cursor_g6_3b import run_finger_session
        from test_c16_gesture_g6_3b_camera_cursor_bridge import FakeCursor
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        cv = PreviewCV()
        result = run_finger_session(
            control=owner, lease=lease, approved=True,
            cv2_module=cv, cursor_factory=FakeCursor,
            prearm_enabled=True, smooth_enabled=True,
            extended_enabled=False, finger_overlay_enabled=True)
        self.assertEqual(result.reason, "invalid_finger_overlay_mode")
        self.assertEqual(cv.created, 0)

    def test_non_boolean_overlay_denied_before_camera(self):
        from satou.control.gesture_finger_cursor_g6_3b import run_finger_session
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        result = run_finger_session(
            control=owner, lease=lease, approved=True,
            prearm_enabled=True, smooth_enabled=True,
            extended_enabled=True, finger_overlay_enabled="yes")
        self.assertEqual(result.reason, "invalid_finger_overlay_mode")

    def test_unknown_hands_show_uncertain_not_movement(self):
        result, cursor, cv = self.session(overlay=True, hands_present=False)
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(cursor.moves, [])
        self.assertTrue(any("G12 FIVE FINGERS: UNSURE" in t
                            for t in cv.texts))

    def test_g11_overlay_cli_reuses_exact_existing_extended_consent(self):
        from satou.control.gesture_finger_cursor_g6_3b import (
            main as gesture_main, EXTENDED_APPROVAL, FingerSessionResult,
        )
        result = FingerSessionResult("stopped", "emergency_f12", 60, 12)
        with patch("builtins.input", return_value=EXTENDED_APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock",
                   side_effect=lambda action: action()) as lock, \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session",
                   return_value=result) as runner, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(gesture_main(
                ["--finger-move-prearm-smooth-status-f12-fingers"]), 0)
        self.assertEqual(lock.call_count, 1)
        self.assertIs(runner.call_args.kwargs["finger_overlay_enabled"], True)
        self.assertIs(runner.call_args.kwargs["extended_enabled"], True)

    def test_g11_overlay_cli_refuses_old_short_consent(self):
        from satou.control.gesture_finger_cursor_g6_3b import (
            main as gesture_main, APPROVAL as SHORT_CURSOR_APPROVAL,
        )
        with patch("builtins.input", return_value=SHORT_CURSOR_APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock") as lock, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(gesture_main(
                ["--finger-move-prearm-smooth-status-f12-fingers"]), 1)
        lock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
