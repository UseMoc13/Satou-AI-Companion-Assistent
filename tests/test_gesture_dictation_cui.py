"""Offline CUI contracts; all device/recorder callbacks are synthetic."""
from dataclasses import replace
import unittest
from unittest.mock import Mock

from satou.voice.gesture_dictation_cui import (
    DictationTransaction, FocusTarget, literal_units,
    MAX_CAPTURE_MS, MAX_TRANSCRIBE_MS, MAX_REVIEW_MS,
)


class DictationTests(unittest.TestCase):
    def setUp(self):
        self.target = FocusTarget(42, 21, (1, 2, 3), True, False, False, True)
        self.probe = Mock(return_value=self.target)
        self.insert = Mock(return_value="submitted")
        self.tx = DictationTransaction(self.probe, self.insert)
        self.session = "a" * 32

    def begin(self, review=False):
        self.assertTrue(self.tx.enable(self.session, consent=True, review=review))
        token = self.tx.begin(self.session, 100, recorder_idle=True, input_idle=True)
        self.assertIsNotNone(token)
        return token

    def release(self, review=False):
        token = self.begin(review)
        self.assertTrue(self.tx.release(token, 800))
        return token

    def test_session_disabled_and_invalid_consent(self):
        self.assertIsNone(self.tx.begin(self.session, 0, recorder_idle=True, input_idle=True))
        self.assertFalse(self.tx.enable(self.session, consent=1))
        self.assertFalse(self.tx.enable("bad", consent=True))
        self.probe.assert_not_called()

    def test_busy_and_wrong_session(self):
        self.assertTrue(self.tx.enable(self.session, consent=True))
        for session, rec, inp in ((self.session, False, True),
                                  (self.session, True, False),
                                  ("b" * 32, True, True)):
            self.assertIsNone(self.tx.begin(session, 0, recorder_idle=rec, input_idle=inp))

    def test_direct_literal_once(self):
        token = self.release()
        phrase = "Tutorial Python untuk pemula"
        self.assertEqual(self.tx.complete(token, phrase, 900), "submitted")
        self.assertEqual(self.tx.complete(token, phrase, 901), "cancelled")
        self.insert.assert_called_once_with(self.target, phrase)

    def test_unicode_and_control_keys(self):
        self.assertEqual(literal_units("A😀"), (65, 0xD83D, 0xDE00))
        for text in ("", " ", "a\nb", "a\rb", "a\tb", "\x1b", "a\u2028b",
                     "\ud800", "😀" * 251, "a" * 501):
            self.assertIsNone(literal_units(text))
        self.assertEqual(len(literal_units("a" * 500)), 500)

    def test_reject_protected_or_unknown(self):
        self.assertTrue(self.tx.enable(self.session, consent=True))
        for target in (None, replace(self.target, password=True),
                       replace(self.target, editable=False),
                       replace(self.target, elevated=True),
                       replace(self.target, desktop_safe=False),
                       replace(self.target, runtime_id=())):
            self.probe.return_value = target
            self.assertIsNone(self.tx.begin(self.session, 100, recorder_idle=True, input_idle=True))

    def test_focus_change_same_window(self):
        token = self.release()
        self.probe.return_value = replace(self.target, runtime_id=(4, 5))
        self.assertEqual(self.tx.complete(token, "abc", 900), "cancelled")
        self.insert.assert_not_called()

    def test_observed_focus_change_then_return(self):
        token = self.begin()
        self.probe.return_value = replace(self.target, hwnd=99)
        self.assertFalse(self.tx.observe(200))
        self.probe.return_value = self.target
        self.assertFalse(self.tx.release(token, 800))
        self.insert.assert_not_called()

    def test_revoke_during_transcribe(self):
        token = self.release()
        self.assertTrue(self.tx.revoke(self.session))
        self.assertEqual(self.tx.complete(token, "abc", 900), "cancelled")
        self.insert.assert_not_called()

    def test_cancel_and_stale_worker(self):
        token = self.release()
        self.tx.cancel()
        new = self.tx.begin(self.session, 1000, recorder_idle=True, input_idle=True)
        self.assertIsNotNone(new)
        self.assertEqual(self.tx.complete(token, "old", 1100), "cancelled")
        self.assertEqual(self.tx.phase, "recording")

    def test_capture_timeout_and_short_capture(self):
        token = self.begin()
        self.assertFalse(self.tx.release(token, 599))
        token = self.tx.begin(self.session, 1000, recorder_idle=True, input_idle=True)
        self.assertFalse(self.tx.release(token, 1000 + MAX_CAPTURE_MS))

    def test_transcription_timeout(self):
        token = self.release()
        self.assertEqual(self.tx.complete(token, "abc", 800 + MAX_TRANSCRIBE_MS), "cancelled")
        self.insert.assert_not_called()

    def test_review_explicit_approval(self):
        token = self.release(review=True)
        self.assertEqual(self.tx.complete(token, "abc", 900), "review")
        self.assertEqual(self.tx.review_text(token, 901), "abc")
        self.insert.assert_not_called()
        self.assertEqual(self.tx.confirm(token, 902, approved=True), "submitted")
        self.assertEqual(self.tx.confirm(token, 903, approved=True), "cancelled")
        self.insert.assert_called_once_with(self.target, "abc")

    def test_review_denial_and_timeout(self):
        token = self.release(review=True)
        self.assertEqual(self.tx.complete(token, "abc", 900), "review")
        self.assertEqual(self.tx.confirm(token, 901, approved=False), "cancelled")
        token = self.tx.begin(self.session, 1000, recorder_idle=True, input_idle=True)
        self.assertTrue(self.tx.release(token, 1700))
        self.assertEqual(self.tx.complete(token, "abc", 1800), "review")
        self.assertEqual(self.tx.confirm(token, 1800 + MAX_REVIEW_MS, approved=True), "cancelled")
        self.insert.assert_not_called()

    def test_uncertain_send_never_retry(self):
        token = self.release()
        self.insert.side_effect = OSError("synthetic")
        self.assertEqual(self.tx.complete(token, "abc", 900), "unverified")
        self.assertEqual(self.tx.complete(token, "abc", 901), "cancelled")
        self.assertEqual(self.insert.call_count, 1)

    def test_probe_error_fails_closed(self):
        token = self.release()
        self.probe.side_effect = OSError("synthetic")
        self.assertEqual(self.tx.complete(token, "abc", 900), "cancelled")
        self.insert.assert_not_called()

    def test_last_focus_check_before_insertion(self):
        token = self.release()
        self.probe.side_effect = [self.target, replace(self.target, pid=99)]
        self.assertEqual(self.tx.complete(token, "abc", 900), "cancelled")
        self.insert.assert_not_called()


if __name__ == "__main__":
    unittest.main()
