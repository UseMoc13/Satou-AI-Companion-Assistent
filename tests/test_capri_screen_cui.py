"""Offline CUI screen contracts: no Windows screen, OCR binary or network."""
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from satou.desktop_bridge.capri_screen_cui import validate_request, validate_result, result, allowed
from satou.voice.capri_screen_owner_cui import run_worker
from satou.desktop_bridge.gesture_session_g233i import validate_managed_gesture_lifecycle

ID = "cuiscreen-" + "a"*32


def request(**kwargs):
    p = dict(action="find", scope="screen", query="Login", approved=True)
    p.update(kwargs)
    return json.dumps(dict(version=1, type="capri.screen.request", request_id=ID, payload=p))


class ScreenContractTests(TestCase):
    def test_find_and_scopes(self):
        self.assertEqual(validate_request(request()).query, "Login")
        for scope in ("screen", "window", "crop"):
            self.assertIsNotNone(validate_request(request(action="capture", scope=scope, query="")))
        self.assertIsNone(validate_request(request(action="read", scope="crop", query="")))

    def test_no_approval_no_access(self):
        for approved in (False, 1, "true", None):
            self.assertIsNone(validate_request(request(approved=approved)))

    def test_literal_only(self):
        for query in ("", "itu", "Login lalu klik", "Login\nSend", "a"*81):
            self.assertIsNone(validate_request(request(query=query)))
        self.assertIsNone(validate_request(request(path="C:/secret")))

    def test_no_extra_payload(self):
        self.assertIsNone(validate_request(request().replace('"version": 1', '"version": 1, "version": 1')))

    def test_permissions_separate(self):
        req = validate_request(request())
        s = SimpleNamespace(screen_capture_enabled=True, screen_ocr_enabled=True,
                            window_inspection_enabled=False)
        self.assertFalse(allowed(s, req))
        s.window_inspection_enabled = True
        self.assertTrue(allowed(s, req))
        s.screen_ocr_enabled = False
        self.assertFalse(allowed(s, req))
        self.assertTrue(allowed(s, validate_request(request(action="capture", query=""))))

    def test_result_never_raw_text_or_absolute_path(self):
        self.assertIsNotNone(validate_result(result("saved", file="satou-screen-" + "a"*32 + ".png")))
        self.assertIsNone(validate_result(result("saved", file="C:/secret.png")))
        self.assertIsNone(validate_result(dict(result("read"), text="private")))
        self.assertIsNone(validate_result(result("found", count=21, source="uia")))
        self.assertIsNotNone(validate_result(result("found", count=2, source="ocr")))

    def test_cancel_during_target_delay_no_spawn(self):
        import threading
        cancel = threading.Event()
        cancel.set()
        with patch("satou.voice.capri_screen_owner_cui.subprocess.Popen") as spawn:
            self.assertEqual(run_worker(validate_request(request()), SimpleNamespace(), cancel),
                             result("cancelled"))
            spawn.assert_not_called()

    def test_legacy_shaka_and_dual_subset(self):
        p = dict(action="start", session_id="a"*32, character="capri",
                 mic_allowed=True, hold_pose="shaka")
        obj = dict(version=1, type="gesture.session", request_id="gmic-"+"b"*32, payload=p)
        self.assertIsNotNone(validate_managed_gesture_lifecycle(json.dumps(obj)))
        obj["version"] = 2
        p.update(dictation_pose="ring_only", dictation_review=False)
        self.assertIsNone(validate_managed_gesture_lifecycle(json.dumps(obj)))
