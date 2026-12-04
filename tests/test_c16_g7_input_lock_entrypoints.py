"""G7 entrypoint safety: verify exact consent precedes cooperative OS lock."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import unittest
from unittest.mock import patch

from satou.control.desktop_input_lock_g7 import InputLockDenied
from satou.control.gesture_finger_cursor_g6_3b import (
    APPROVAL as FINGER_APPROVAL, FingerSessionResult, main as finger_main,
)
from satou.control.gesture_cursor_smoke_g6_3a import (
    APPROVAL as SMOKE_APPROVAL, CursorSmokeResult, main as smoke_main,
)
from satou.control.notepad_once_g5 import (
    OnceResult, main as notepad_main,
)


class G7EntrypointTests(unittest.TestCase):
    def test_finger_lock_busy_prevents_camera_entry(self):
        with patch("builtins.input", return_value=FINGER_APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock",
                   side_effect=InputLockDenied("desktop_input_busy_or_unavailable")), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session") as native, \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(finger_main(["--finger-move-prearm"]), 1)
        native.assert_not_called()
        self.assertIn("cursor_moves=0", output.getvalue())

    def test_finger_refusal_never_requests_lock(self):
        with patch("builtins.input", return_value="NO"), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock") as lock, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(finger_main(["--finger-move-prearm"]), 1)
        lock.assert_not_called()

    def test_finger_exact_consent_uses_lock_once(self):
        with patch("builtins.input", return_value=FINGER_APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock",
                   side_effect=lambda fn: fn()) as lock, \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session",
                   return_value=FingerSessionResult("stopped", "emergency_f12")) as native, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(finger_main(["--finger-move-prearm"]), 0)
        lock.assert_called_once()
        native.assert_called_once()

    def test_smoke_busy_prevents_input_runner(self):
        with patch("builtins.input", return_value=SMOKE_APPROVAL), \
             patch("satou.control.gesture_cursor_smoke_g6_3a.run_with_input_lock",
                   side_effect=InputLockDenied("desktop_input_busy_or_unavailable")), \
             patch("satou.control.gesture_cursor_smoke_g6_3a.run_smoke") as native, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(smoke_main(["--move-smoke"]), 1)
        native.assert_not_called()

    def test_smoke_refusal_never_acquires_lock(self):
        with patch("builtins.input", return_value="NO"), \
             patch("satou.control.gesture_cursor_smoke_g6_3a.run_with_input_lock") as lock, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(smoke_main(["--move-smoke"]), 1)
        lock.assert_not_called()

    def test_smoke_exact_consent_holds_lock_through_run(self):
        with patch("builtins.input", return_value=SMOKE_APPROVAL), \
             patch("satou.control.gesture_cursor_smoke_g6_3a.run_with_input_lock",
                   side_effect=lambda fn: fn()) as lock, \
             patch("satou.control.gesture_cursor_smoke_g6_3a.run_smoke",
                   return_value=CursorSmokeResult("completed", "short_pattern_observed", 4)) as native, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(smoke_main(["--move-smoke"]), 0)
        lock.assert_called_once()
        native.assert_called_once()

    def test_pc_write_busy_prevents_notepad_action(self):
        with patch("builtins.input", return_value="TULIS CAPRI G5"), \
             patch("satou.control.notepad_once_g5.run_with_input_lock",
                   side_effect=InputLockDenied("desktop_input_busy_or_unavailable")), \
             patch("satou.control.notepad_once_g5.run_notepad_spike") as native, \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(notepad_main(["--write-once"]), 1)
        native.assert_not_called()
        self.assertIn("action_attempted=no", output.getvalue())

    def test_pc_write_refusal_never_acquires_lock(self):
        with patch("builtins.input", return_value="NO"), \
             patch("satou.control.notepad_once_g5.run_with_input_lock") as lock, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(notepad_main(["--write-once"]), 1)
        lock.assert_not_called()

    def test_pc_dry_run_holds_lock_once(self):
        with patch("builtins.input", return_value="SETUJU BACA"), \
             patch("satou.control.notepad_once_g5.run_with_input_lock",
                   side_effect=lambda fn: fn()) as lock, \
             patch("satou.control.notepad_once_g5.run_notepad_spike",
                   return_value=OnceResult("dry_run", "candidate_only")) as native, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(notepad_main(["--dry-run"]), 0)
        lock.assert_called_once()
        native.assert_called_once()


if __name__ == "__main__":
    unittest.main()
