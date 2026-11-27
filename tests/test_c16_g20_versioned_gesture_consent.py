"""C16-G20: strict versioned human consent protocol, fake-only offline QA.

No camera, desktop input, local personal files, network or cloud APIs.
G20.2 GUI uses only a human button click; its approved C# process
relays the fixed 'Mulai Gesture' token to --capri-gesture-g20 internally.
This is not a user-entered phrase. Legacy --capri-gesture-g15 remains
independently gated by its historical typed text.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import unittest
from unittest.mock import patch

from satou.control.gesture_runtime_g14 import G14Result, main
from satou.control.gesture_tuning_g15 import (
    CONSENT as LEGACY_CONSENT, CONSENT_G20, parse_capri_args,
)


def argv(version="g20"):
    return ["--capri-gesture-" + version, "balanced", "100", "balanced",
            "100", "240", "0", "0", "1", "100", "100", "10", "1"]


class NoBackgroundThread:
    def __init__(self, *args, **kwargs):
        pass
    def start(self):
        pass


class G20VersionedConsentTests(unittest.TestCase):
    def run_denied(self, text, args=None):
        with patch("builtins.input", return_value=text), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock") as lock, \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies") as preload, \
             redirect_stdout(io.StringIO()):
            result = main(argv() if args is None else args)
        self.assertEqual(result, 1)
        lock.assert_not_called()
        preload.assert_not_called()

    def test_g20_capri_tuning_keeps_existing_safe_defaults(self):
        for version in ("g15", "g20"):
            tuning = parse_capri_args(argv(version))
            self.assertIsNotNone(tuning)
            self.assertEqual(tuning.session_minutes, 10)
            self.assertTrue(tuning.preview_enabled)
            self.assertEqual(tuning.smoothing, "balanced")

    def test_g20_legacy_short_arguments_keep_defaults(self):
        tuning = parse_capri_args(argv()[:10])
        self.assertEqual(tuning.thumb_deadzone_height_percent, 100)
        self.assertEqual(tuning.session_minutes, 10)
        self.assertTrue(tuning.preview_enabled)

    def test_unknown_or_extra_flags_cannot_bypass_grammar(self):
        for bad in (["--capri-gesture-g21"] + argv()[1:],
                    argv() + ["--unsafe"],
                    argv()[:12] + ["2"],
                    argv()[:11] + ["999", "1"]):
            with self.subTest(bad=bad):
                self.assertIsNone(parse_capri_args(bad))

    def test_old_g15_consent_denied_in_new_g20_session(self):
        self.assertNotEqual(LEGACY_CONSENT, CONSENT_G20)
        self.run_denied(LEGACY_CONSENT)

    def test_g20_phrase_is_case_and_whitespace_sensitive(self):
        for wrong in ("mulai gesture", "MULAI GESTURE",
                      "Mulai Gesture ", " Mulai Gesture", ""):
            with self.subTest(text=wrong):
                self.run_denied(wrong)

    def test_g20_eof_cancels_without_preloading_or_lock(self):
        with patch("builtins.input", side_effect=EOFError), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock") as lock, \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies") as preload, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(argv()), 1)
        preload.assert_not_called()
        lock.assert_not_called()

    def test_exact_g20_phrase_reaches_existing_safe_lock_once(self):
        callback_calls = []
        def locked(callback):
            callback_calls.append("called")
            return callback()
        with patch("builtins.input", return_value=CONSENT_G20), \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies",
                   return_value=(object(), object())) as preload, \
             patch("satou.control.gesture_runtime_g14.threading.Thread",
                   NoBackgroundThread), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                   side_effect=locked), \
             patch("satou.control.gesture_runtime_g14.run_g14",
                   return_value=G14Result("stopped", "operator_stop")) as session, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(argv()), 0)
        preload.assert_called_once()
        session.assert_called_once()
        self.assertEqual(len(callback_calls), 1)
        self.assertTrue(session.call_args.kwargs["approved"])

    def test_g202_button_relay_notice_does_not_request_typed_text(self):
        output = io.StringIO()
        with patch("builtins.input", return_value="invalid-internal-token"), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock") as lock, \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies") as preload, \
             redirect_stdout(output):
            result = main(argv())
        self.assertEqual(result, 1)
        self.assertIn("[C16-G202] Menunggu konfirmasi tombol Mulai",
                      output.getvalue())
        self.assertNotIn("Ketik Mulai Gesture", output.getvalue())
        preload.assert_not_called()
        lock.assert_not_called()

    def test_g202_legacy_g15_console_still_asks_for_manual_text(self):
        output = io.StringIO()
        with patch("builtins.input", return_value="wrong-legacy-token"), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock") as lock, \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies") as preload, \
             redirect_stdout(output):
            result = main(argv("g15"))
        self.assertEqual(result, 1)
        self.assertIn("Ketik " + LEGACY_CONSENT, output.getvalue())
        self.assertNotIn("[C16-G202]", output.getvalue())
        preload.assert_not_called()
        lock.assert_not_called()

    def test_legacy_g15_phrase_is_not_silently_migrated_or_bypassed(self):
        # The legacy direct g15 CLI retains its old independent gate;
        # the Capri GUI itself only launches versioned g20.
        self.run_denied(CONSENT_G20, argv("g15"))
        self.assertEqual(LEGACY_CONSENT,
                         "IZINKAN KONTROL GESTUR DESKTOP G15")


if __name__ == "__main__":
    unittest.main()
