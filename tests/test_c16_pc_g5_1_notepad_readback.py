"""G5.1: synthetic-only tests for read-only verification; never write to PC."""
from __future__ import annotations
from contextlib import redirect_stdout
import io
import json
import subprocess
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.notepad_once_g5 import SYNTHETIC_TEXT
from satou.control.notepad_g5_readback import (
    ReadbackResult, verify_existing_notepad, main,
)


class FakeReadback:
    def __init__(self):
        self.calls = []
        self.title = "*Untitled - Notepad"
        self.app = "Notepad"
        self.windows = 1
        self.value = SYNTHETIC_TEXT
        self.snapshot_value = "omitted"
        self.editors = 1
        self.window_id = "w-9"
        self.snapshot_window_id = None
        self.snapshot_window_title = None
        self.ref_invalid = False
        self.get_ref_invalid = False
        self.get_property_invalid = False
        self.get_value_missing = False
        self.snapshot_incomplete = False
        self.error_command = None
        self.bad_json_command = None
        self.on_call = None

    def __call__(self, argv, **kwargs):
        self.calls.append(list(argv))
        if self.on_call:
            self.on_call(len(self.calls))
        assert kwargs["shell"] is False
        assert kwargs["timeout"] == 10
        assert kwargs["check"] is False
        assert kwargs["capture_output"] is True
        command = argv[1]
        assert command in ("list-windows", "snapshot", "get")
        if command == "list-windows":
            assert argv[2:] == ["--app", "notepad.exe"]
            data = [{"id": self.window_id, "title": self.title}
                    for _ in range(self.windows)]
        elif command == "snapshot":
            assert argv[2:] == ["--app", "notepad.exe", "-i", "--compact",
                                "--window-id", self.window_id]
            node = {
                "role": "textfield", "name": "Text editor",
                "ref_id": "@s1234:e1" if not self.ref_invalid else "@bad:e1",
                "available_actions": ["SetValue"], "states": [],
            }
            if self.snapshot_value == "present":
                node["value"] = self.value
            if self.snapshot_value == "null":
                node["value"] = None
            data = {
                "complete": not self.snapshot_incomplete,
                "snapshot_id": "s1234", "ref_count": 7,
                "app": self.app, "identity_unproven": False,
                "window": {
                    "id": self.snapshot_window_id
                          if self.snapshot_window_id is not None else self.window_id,
                    "title": self.snapshot_window_title
                             if self.snapshot_window_title is not None else self.title,
                },
                "tree": {
                    "role": "window",
                    "children": [dict(node) for _ in range(self.editors)],
                }
            }
        else:
            assert argv == ["fake-agent", "get", "@s1234:e1",
                            "--property", "value"]
            data = {
                "ref": "@s5678:e2" if self.get_ref_invalid else argv[2],
                "property": "title" if self.get_property_invalid else "value",
                "value": None if self.get_value_missing else self.value
            }
        if command == self.bad_json_command:
            return subprocess.CompletedProcess(argv, 0, "SECRET", "SECRET")
        response = {"version": "2.6", "ok": True, "command": command,
                    "data": data, "private": "DO-NOT-PRINT"}
        return subprocess.CompletedProcess(
            argv, 1 if command == self.error_command else 0,
            json.dumps(response), "DO-NOT-PRINT")


class ExistingNotepadTests(unittest.TestCase):
    def setUp(self):
        self.control = ExclusiveControl()
        self.control.request(ControlMode.PC)
        self.lease = self.control.acknowledge_started(ControlMode.PC)
        self.fake = FakeReadback()

    def run_check(self):
        return verify_existing_notepad(
            control=self.control, lease=self.lease,
            locate=lambda _: "fake-agent", runner=self.fake)

    def test_changed_title_readback_is_read_only_and_observed(self):
        result = self.run_check()
        self.assertEqual(result, ReadbackResult(
            "observed", "exact_synthetic_text", True))
        self.assertEqual([c[1] for c in self.fake.calls],
                         ["list-windows", "snapshot", "get"])
        self.assertNotIn("Untitled", repr(result))
        self.assertNotIn(SYNTHETIC_TEXT, repr(result))

    def test_unchanged_title_is_reported_without_guessing(self):
        self.fake.title = "Untitled - Notepad"
        self.assertEqual(self.run_check(), ReadbackResult(
            "observed", "exact_synthetic_text", False))

    def test_user_document_title_is_not_exposed(self):
        self.fake.title = "PRIVATE patient notes - Notepad"
        result = self.run_check()
        self.assertTrue(result.title_changed)
        self.assertNotIn("PRIVATE", repr(result))
        self.assertEqual(result.status, "observed")

    def test_postwrite_verify_pins_same_original_window(self):
        result = verify_existing_notepad(
            control=self.control, lease=self.lease,
            expected_window_id="w-9", previous_snapshot_id="s0000",
            locate=lambda _: "fake-agent", runner=self.fake)
        self.assertEqual(result.status, "observed")
        self.assertTrue(result.title_changed)

    def test_postwrite_wrong_original_window_rejected_before_snapshot(self):
        result = verify_existing_notepad(
            control=self.control, lease=self.lease,
            expected_window_id="w-12", previous_snapshot_id="s0000",
            locate=lambda _: "fake-agent", runner=self.fake)
        self.assertEqual(result.status, "unverified")
        self.assertEqual(result.reason, "window_identity_changed")
        self.assertEqual([c[1] for c in self.fake.calls], ["list-windows"])

    def test_postwrite_reusing_old_snapshot_rejected(self):
        result = verify_existing_notepad(
            control=self.control, lease=self.lease,
            expected_window_id="w-9", previous_snapshot_id="s1234",
            locate=lambda _: "fake-agent", runner=self.fake)
        self.assertEqual(result.status, "unverified")
        self.assertEqual(result.reason, "snapshot_not_refreshed")
        self.assertEqual([c[1] for c in self.fake.calls],
                         ["list-windows", "snapshot"])

    def test_zero_or_multiple_windows_no_read(self):
        for n in (0, 2):
            with self.subTest(n=n):
                self.fake.windows = n
                self.fake.calls.clear()
                result = self.run_check()
                self.assertEqual(result.reason, "single_notepad_required")
                self.assertEqual([c[1] for c in self.fake.calls], ["list-windows"])

    def test_bad_window_id_rejected_before_snapshot(self):
        self.fake.window_id = "--headed"
        result = self.run_check()
        self.assertEqual(result.reason, "window_identity_invalid")
        self.assertEqual(len(self.fake.calls), 1)

    def test_window_changed_between_list_and_snapshot_denied(self):
        self.fake.snapshot_window_title = "Some other Notepad"
        result = self.run_check()
        self.assertEqual(result.reason, "window_changed_during_read")
        self.assertEqual(len(self.fake.calls), 2)

    def test_wrong_window_id_denied(self):
        self.fake.snapshot_window_id = "w-100"
        result = self.run_check()
        self.assertEqual(result.reason, "window_changed_during_read")

    def test_spoofed_app_label_rejected(self):
        self.fake.app = "Notepad++"
        result = self.run_check()
        self.assertEqual(result.reason, "app_identity_invalid")
        self.assertEqual(len(self.fake.calls), 2)

    def test_ambiguous_editor_denied(self):
        self.fake.editors = 2
        result = self.run_check()
        self.assertEqual(result.reason, "editor_not_unique")

    def test_missing_editor_denied(self):
        self.fake.editors = 0
        result = self.run_check()
        self.assertEqual(result.reason, "editor_not_unique")

    def test_invalid_ref_denied_before_get(self):
        self.fake.ref_invalid = True
        result = self.run_check()
        self.assertEqual(result.reason, "editor_identity_invalid")
        self.assertEqual(len(self.fake.calls), 2)

    def test_missing_value_is_not_a_match(self):
        self.fake.get_value_missing = True
        result = self.run_check()
        self.assertEqual(result.reason, "value_unavailable")
        self.assertEqual(result.status, "unverified")

    def test_value_mismatch_never_echoes_content(self):
        self.fake.value = "PRIVATE DO NOT PRINT"
        result = self.run_check()
        self.assertEqual(result.reason, "content_mismatch")
        self.assertNotIn("PRIVATE", repr(result))
        self.assertEqual([c[1] for c in self.fake.calls],
                         ["list-windows", "snapshot", "get"])

    def test_snapshot_contradiction_denies_without_get(self):
        self.fake.value = "PRIVATE note"
        self.fake.snapshot_value = "present"
        result = self.run_check()
        self.assertEqual(result.reason, "content_mismatch")
        self.assertEqual(len(self.fake.calls), 2)

    def test_snapshot_null_is_not_blank(self):
        self.fake.snapshot_value = "null"
        result = self.run_check()
        self.assertEqual(result.reason, "value_unavailable")
        self.assertEqual(len(self.fake.calls), 2)

    def test_get_ref_or_property_mismatch_denied(self):
        for key in ("get_ref_invalid", "get_property_invalid"):
            with self.subTest(key=key):
                setattr(self.fake, key, True)
                self.assertEqual(self.run_check().reason, "readback_invalid")
                setattr(self.fake, key, False)

    def test_malformed_json_or_command_failed_sanitized(self):
        self.fake.bad_json_command = "get"
        self.assertEqual(self.run_check().reason, "invalid_output")
        self.fake.bad_json_command = None
        self.fake.error_command = "snapshot"
        self.assertEqual(self.run_check().reason, "command_failed")

    def test_snapshot_incomplete_denied(self):
        self.fake.snapshot_incomplete = True
        self.assertEqual(self.run_check().reason, "snapshot_incomplete")

    def test_off_and_gesture_denied_before_any_process(self):
        off = ExclusiveControl()
        gesture = ExclusiveControl()
        gesture.request(ControlMode.GESTURE)
        glease = gesture.acknowledge_started(ControlMode.GESTURE)
        for control, lease in ((off, self.lease), (gesture, glease)):
            with self.subTest(mode=control.mode):
                with self.assertRaises(PermissionError):
                    verify_existing_notepad(
                        control=control, lease=lease,
                        locate=lambda _: self.fail("process access attempted"))

    def test_revocation_during_get_discards_value(self):
        self.fake.on_call = lambda n: self.control.fail_closed() if n == 3 else None
        result = self.run_check()
        self.assertEqual(result.reason, "lease_revoked")
        self.assertEqual(result.status, "unverified")

    def test_missing_executable(self):
        result = verify_existing_notepad(
            control=self.control, lease=self.lease, locate=lambda _: None)
        self.assertEqual(result, ReadbackResult("blocked", "not_installed"))

    def test_cli_requires_single_explicit_flag(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([]), 2)
            self.assertEqual(main(["--write-once"]), 2)

    def test_cli_wrong_consent_never_calls_verifier(self):
        with patch("builtins.input", return_value="TULIS CAPRI G5"):
            with patch("satou.control.notepad_g5_readback.verify_existing_notepad") as f:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["--verify-existing"]), 1)
                f.assert_not_called()

    def test_cli_correct_consent_calls_read_only_verifier(self):
        with patch("builtins.input", return_value="VERIFIKASI CAPRI G5"):
            with patch("satou.control.notepad_g5_readback.verify_existing_notepad",
                       return_value=ReadbackResult("observed", "exact_synthetic_text", True)) as f:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["--verify-existing"]), 0)
                f.assert_called_once()


if __name__ == "__main__":
    unittest.main()
