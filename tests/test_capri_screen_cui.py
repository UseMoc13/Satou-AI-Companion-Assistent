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

    def test_legacy_shaka_and_dual_expansion(self):
        p = dict(action="start", session_id="a"*32, character="capri",
                 mic_allowed=True, hold_pose="shaka")
        obj = dict(version=1, type="gesture.session", request_id="gmic-"+"b"*32, payload=p)
        self.assertIsNotNone(validate_managed_gesture_lifecycle(json.dumps(obj)))
        obj["version"] = 2
        p.update(dictation_pose="ring_only", dictation_review=False)
        self.assertIsNotNone(validate_managed_gesture_lifecycle(json.dumps(obj)))
        p["dictation_pose"] = "shaka"
        self.assertIsNone(validate_managed_gesture_lifecycle(json.dumps(obj)))

    def test_open_existing_only(self):
        for scope in ("latest", "folder"):
            req = validate_request(request(action="open", scope=scope, query=""))
            self.assertIsNotNone(req)
            self.assertTrue(allowed(SimpleNamespace(screen_capture_enabled=False), req))
        self.assertIsNone(validate_request(request(action="open", scope="latest", query="../secret.png")))
        self.assertIsNone(validate_request(request(action="open", scope="screen", query="")))
        self.assertIsNone(validate_result(result("open_requested", file="../secret.png")))
        self.assertIsNotNone(validate_result(result("folder_requested")))


"""Synthetic saved screenshot navigation, no native shell or screen."""
import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock
from satou.tools.capri_screenshot_open_cui import open_screenshot, PNG
from satou.desktop_bridge.capri_screen_cui import result

class ScreenshotOpenTests(TestCase):
    def test_missing_folder_is_not_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            launch = Mock()
            self.assertEqual(open_screenshot(tmp, "folder", launch), result("no_folder"))
            self.assertFalse((Path(tmp)/"screenshots").exists())
            launch.assert_not_called()

    def test_latest_and_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"screenshots"
            folder.mkdir()
            a = folder/("satou-screen-"+"a"*32+".png")
            b = folder/("satou-crop-"+"b"*32+".png")
            a.write_bytes(PNG+b"synthetic")
            b.write_bytes(PNG+b"synthetic")
            os.utime(a, (100,100))
            os.utime(b, (200,200))
            (folder/"other.png").write_bytes(PNG+b"ignored")
            (folder/("satou-window-"+"c"*32+".png")).write_bytes(b"not png")
            launch = Mock()
            self.assertEqual(open_screenshot(tmp,"latest",launch),result("open_requested",file=b.name))
            launch.assert_called_once_with(str(b.resolve()))
            launch.reset_mock()
            self.assertEqual(open_screenshot(tmp,"folder",launch),result("folder_requested"))
            launch.assert_called_once_with(str(folder.resolve()))

    def test_invalid_scope_and_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/"screenshots").mkdir()
            launch=Mock()
            self.assertEqual(open_screenshot(tmp,"latest",launch),result("no_screenshot"))
            self.assertEqual(open_screenshot(tmp,"../other",launch),result("error"))
            launch.assert_not_called()
