"""G4: no real OS input; strict Notepad write-target review with mock UIA."""
from copy import deepcopy
from dataclasses import replace
import io
import json
import subprocess
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import (
    ControlMode, ExclusiveControl, ControlLease,
)
from satou.control.notepad_write_review_c16 import (
    Eligibility, review_empty_notepad, main,
)


def fixture():
    windows = [{"id": "w-9", "title": "Untitled - Notepad"}]
    snapshot = {
        "app": "notepad.exe", "snapshot_id": "s1234",
        "complete": True, "ref_count": 3,
        "window": {"id": "w-9", "title": "Untitled - Notepad"},
        "tree": {
            "role": "window",
            "children": [
                {"role": "textfield", "name": "Text editor", "value": "",
                 "available_actions": ["SetValue", "SetFocus"],
                 "ref_id": "@s1234:e1", "states": []},
                {"role": "button", "name": "Secret private title",
                 "available_actions": ["Click"], "ref_id": "@s1234:e2"},
            ],
        },
    }
    return windows, snapshot


class ActionReviewTests(unittest.TestCase):
    def setUp(self):
        self.control = ExclusiveControl()
        self.control.request(ControlMode.PC)
        self.lease = self.control.acknowledge_started(ControlMode.PC)

    def run_case(self, windows=None, snapshot=None, after=None, bad_json=False,
                 cmd_failure=None, get_value="", get_data_override=None,
                 bad_get_json=False):
        standard_windows, standard_snapshot = fixture()
        windows = standard_windows if windows is None else windows
        snapshot = standard_snapshot if snapshot is None else snapshot
        calls = []

        def runner(argv, **kwargs):
            calls.append((argv, kwargs))
            if after:
                after(len(calls))
            command = argv[1]
            data = (windows if command == "list-windows" else snapshot)
            if command == "get":
                data = (get_data_override if get_data_override is not None
                        else {"ref": argv[2], "property": "value",
                              "value": get_value})
            output = ("PRIVATE" if bad_json or (bad_get_json and command == "get")
                      else json.dumps({"version": "2.6", "ok": True,
                                       "command": command, "data": data,
                                       "secret": "never retain"}))
            return subprocess.CompletedProcess(argv,
                1 if command == cmd_failure else 0, output, "PRIVATE ERROR")
        result = review_empty_notepad(
            control=self.control, lease=self.lease,
            locate=lambda _: "agent-desktop-test", runner=runner)
        return result, calls

    def test_blank_notepad_candidate_is_review_only_not_a_ticket(self):
        report, calls = self.run_case()
        self.assertEqual(report, Eligibility(
            True, "review_only_candidate", 1, 1))
        self.assertFalse(hasattr(report, "ref_id"))
        self.assertNotIn("Secret", repr(report))
        self.assertEqual([x[0][1] for x in calls],
                         ["list-windows", "snapshot", "get"])
        self.assertEqual(calls[0][0], [
            "agent-desktop-test", "list-windows", "--app", "notepad.exe"])
        self.assertEqual(calls[1][0], [
            "agent-desktop-test", "snapshot", "--app", "notepad.exe",
            "-i", "--compact", "--window-id", "w-9"])
        self.assertEqual(calls[2][0], [
            "agent-desktop-test", "get", "@s1234:e1", "--property", "value"])
        self.assertTrue(all(c[1]["shell"] is False and c[1]["timeout"] == 10
                            for c in calls))

    def test_missing_notepad_does_not_snapshot(self):
        result, calls = self.run_case(windows=[])
        self.assertEqual(result.reason, "notepad_missing")
        self.assertEqual(len(calls), 1)

    def test_two_notepad_windows_do_not_snapshot(self):
        wins, _ = fixture()
        result, calls = self.run_case(windows=wins * 2)
        self.assertEqual(result.reason, "multiple_notepad_windows")
        self.assertEqual(len(calls), 1)

    def test_nonblank_or_unsupported_title_rejected_before_snapshot(self):
        wins, _ = fixture()
        for title in ("Personal file - Notepad", "Untitled - Notepad - modified", "Tanpa Judul - Notepad"):
            with self.subTest(title=title):
                result, calls = self.run_case(windows=[{**wins[0], "title": title}])
                self.assertEqual(result.reason, "title_unrecognized")
                self.assertEqual(len(calls), 1)

    def test_window_identity_missing_rejected(self):
        wins, _ = fixture()
        result, _ = self.run_case(windows=[{"title": wins[0]["title"]}])
        self.assertEqual(result.reason, "window_identity_missing")

    def test_snapshot_with_swapped_window_denied(self):
        _, snap = fixture()
        snap["window"]["id"] = "w-10"
        report, _ = self.run_case(snapshot=snap)
        self.assertEqual(report.reason, "window_identity_mismatch")

    def test_snapshot_app_display_aliases_are_strictly_allowlisted(self):
        # Agent Desktop may report a display label instead of the --app
        # executable selector; only the exact known Notepad identity is allowed.
        for app in ("Notepad", "notepad", "NOTEPAD.EXE", "notepad.exe"):
            with self.subTest(app=app):
                _, snap = fixture()
                snap["app"] = app
                report, calls = self.run_case(snapshot=snap)
                self.assertTrue(report.eligible)
                self.assertEqual(report.reason, "review_only_candidate")
                self.assertEqual(calls[1][0][-2:], ["--window-id", "w-9"])

    def test_app_spoof_prefix_path_and_unknown_denied(self):
        for app in ("notepad++.exe", "Notepad Evil", "notepad.exe.backup",
                    "C:\\\\Windows\\\\notepad.exe", " notepad.exe ", None, 3):
            with self.subTest(app=app):
                _, snap = fixture()
                snap["app"] = app
                report, _ = self.run_case(snapshot=snap)
                self.assertFalse(report.eligible)
                self.assertEqual(report.reason, "app_identity_mismatch")

    def test_window_id_is_safe_opaque_argument_not_untrusted_flags(self):
        for ident in ("--app", "../w-9", "w-9\\n--headed", "w-9 extra",
                      "x-99", "w-", "w-" + "1" * 150):
            with self.subTest(id=ident):
                wins, _ = fixture()
                report, calls = self.run_case(windows=[{**wins[0], "id": ident}])
                self.assertFalse(report.eligible)
                self.assertEqual(report.reason, "window_identity_missing")
                self.assertEqual(len(calls), 1)

    def test_wrong_app_denied(self):
        _, snap = fixture()
        snap["app"] = "calculator.exe"
        report, _ = self.run_case(snapshot=snap)
        self.assertEqual(report.reason, "app_identity_mismatch")

    def test_incomplete_or_missing_snapshot_denied(self):
        for changes in ({"complete": False}, {"snapshot_id": "bad"},
                        {"ref_count": True}, {"ref_count": 0}):
            with self.subTest(changes=changes):
                _, snap = fixture()
                snap.update(changes)
                report, _ = self.run_case(snapshot=snap)
                self.assertFalse(report.eligible)

    def test_missing_snapshot_value_must_be_checked_with_get(self):
        _, snap = fixture()
        snap["tree"]["children"][0].pop("value")
        report, calls = self.run_case(snapshot=snap, get_value="")
        self.assertTrue(report.eligible)
        self.assertEqual([c[0][1] for c in calls],
                         ["list-windows", "snapshot", "get"])

    def test_nonempty_snapshot_denied_without_get(self):
        _, snap = fixture()
        snap["tree"]["children"][0]["value"] = "A personal document"
        report, calls = self.run_case(snapshot=snap)
        self.assertEqual(report.reason, "document_not_empty")
        self.assertEqual(len(calls), 2)
        self.assertNotIn("personal", repr(report).lower())

    def test_null_get_value_remains_denied(self):
        _, snap = fixture()
        snap["tree"]["children"][0].pop("value")
        result, _ = self.run_case(snapshot=snap, get_value=None)
        self.assertEqual(result.reason, "editor_value_unavailable")
        self.assertFalse(result.eligible)

    def test_get_value_nonempty_denied_even_if_snapshot_blank(self):
        result, calls = self.run_case(get_value="PRIVATE NOTE")
        self.assertEqual(result.reason, "document_not_empty")
        self.assertFalse(result.eligible)
        self.assertEqual(calls[-1][0][1], "get")
        self.assertNotIn("PRIVATE NOTE", repr(result))

    def test_get_value_wrong_types_denied(self):
        for value in (None, True, 4, [], {"text": ""}):
            with self.subTest(value_type=type(value).__name__):
                result, _ = self.run_case(get_value=value)
                self.assertEqual(result.reason, "editor_value_unavailable")
                self.assertFalse(result.eligible)

    def test_get_ref_and_property_identity_must_match(self):
        for override in (
            {"ref": "@s1234:e2", "property": "value", "value": ""},
            {"ref": "@s1234:e1", "property": "text", "value": ""},
            {"ref": "@s1234:e1", "value": ""},
            {"property": "value", "value": ""},
            [],
        ):
            with self.subTest(data_type=type(override).__name__):
                result, _ = self.run_case(get_data_override=override)
                self.assertEqual(result.reason, "value_read_invalid")
                self.assertFalse(result.eligible)

    def test_get_malformed_response_and_failed_command_are_sanitized(self):
        result, _ = self.run_case(bad_get_json=True)
        self.assertEqual(result.reason, "invalid_output")
        result, _ = self.run_case(cmd_failure="get")
        self.assertEqual(result.reason, "command_failed")
        self.assertFalse(result.eligible)

    def test_revoke_during_get_discards_empty_value(self):
        result, calls = self.run_case(
            after=lambda count: self.control.fail_closed()
            if count == 3 else None)
        self.assertEqual(result.reason, "lease_revoked")
        self.assertEqual(len(calls), 3)
        self.assertFalse(result.eligible)

    def test_explicit_snapshot_null_is_not_assumed_blank(self):
        _, snap = fixture()
        snap["tree"]["children"][0]["value"] = None
        result, calls = self.run_case(snapshot=snap)
        self.assertEqual(result.reason, "editor_value_unavailable")
        self.assertEqual(len(calls), 2)

    def test_second_editor_is_ambiguous(self):
        _, snap = fixture()
        snap["tree"]["children"].append(deepcopy(snap["tree"]["children"][0]))
        report, _ = self.run_case(snapshot=snap)
        self.assertEqual(report.reason, "editor_ambiguous_or_absent")

    def test_search_field_cannot_be_used_as_document(self):
        _, snap = fixture()
        snap["tree"]["children"][0]["name"] = "Search"
        report, _ = self.run_case(snapshot=snap)
        self.assertEqual(report.reason, "editor_ambiguous_or_absent")

    def test_set_value_missing_denied(self):
        _, snap = fixture()
        snap["tree"]["children"][0]["available_actions"] = ["SetFocus"]
        report, _ = self.run_case(snapshot=snap)
        self.assertEqual(report.reason, "editor_not_settable")

    def test_disabled_readonly_offscreen_denied(self):
        for state in ("disabled", "readonly", "offscreen"):
            with self.subTest(state=state):
                _, snap = fixture()
                snap["tree"]["children"][0]["states"] = [state]
                report, _ = self.run_case(snapshot=snap)
                self.assertEqual(report.reason, "editor_unavailable")

    def test_ref_and_snapshot_must_match(self):
        for ref in ("@s5678:e1", "@e1", "file.txt", "@s1234:eabc"):
            with self.subTest(ref=ref):
                _, snap = fixture()
                snap["tree"]["children"][0]["ref_id"] = ref
                report, _ = self.run_case(snapshot=snap)
                self.assertEqual(report.reason, "invalid_ref")

    def test_pc_lease_is_required_before_binary_lookup(self):
        off = ExclusiveControl()
        gesture = ExclusiveControl()
        gesture.request(ControlMode.GESTURE)
        gesture_lease = gesture.acknowledge_started(ControlMode.GESTURE)
        def no_lookup(_):
            raise AssertionError("Must not consult executable")
        for manager, lease in ((off, self.lease),
                               (gesture, gesture_lease),
                               (self.control, ControlLease(ControlMode.GESTURE, self.lease.generation)),
                               (self.control, None)):
            with self.subTest(mode=manager.mode), self.assertRaises(PermissionError):
                review_empty_notepad(control=manager, lease=lease, locate=no_lookup)

    def test_revocation_during_first_or_second_call_discards_result(self):
        for point in (1, 2):
            with self.subTest(point=point):
                manager = ExclusiveControl()
                manager.request(ControlMode.PC)
                lease = manager.acknowledge_started(ControlMode.PC)
                def runner(argv, **kwargs):
                    if argv[1] == ("list-windows" if point == 1 else "snapshot"):
                        manager.fail_closed()
                    w, s = fixture()
                    return subprocess.CompletedProcess(argv, 0,
                        json.dumps({"ok": True, "command": argv[1],
                                    "data": w if argv[1] == "list-windows" else s}), "")
                r = review_empty_notepad(control=manager, lease=lease,
                    locate=lambda _: "fake", runner=runner)
                self.assertEqual(r.reason, "lease_revoked")

    def test_invalid_command_output_sanitized(self):
        result, _ = self.run_case(bad_json=True)
        self.assertEqual(result.reason, "invalid_output")
        self.assertNotIn("PRIVATE", repr(result))
        result, _ = self.run_case(cmd_failure="snapshot")
        self.assertEqual(result.reason, "command_failed")

    def test_not_installed_fails_without_network(self):
        r = review_empty_notepad(control=self.control, lease=self.lease,
                                  locate=lambda _: None)
        self.assertEqual(r.reason, "not_installed")

    def test_manual_cli_not_executed_without_explicit_approval(self):
        with patch("builtins.input", side_effect=AssertionError("No prompt")):
            with patch("sys.stdout", new_callable=io.StringIO):
                self.assertEqual(main([]), 2)
        with patch("builtins.input", return_value="TIDAK"):
            with patch("sys.stdout", new_callable=io.StringIO):
                self.assertEqual(main(["--review-empty-notepad"]), 1)


if __name__ == "__main__":
    unittest.main()
