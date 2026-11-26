"""C16-PC-G3: Notepad capability census is a read-only, OFF-by-default tool."""
import io
import json
import subprocess
import unittest
from unittest.mock import patch

from satou.control.agent_desktop_preflight_c16 import (
    CapabilitySummary, inspect_notepad_capabilities, main,
)
from satou.control.exclusive_modes_c16 import (
    ControlLease, ControlMode, ExclusiveControl,
)


class NotepadSemanticPreflightTests(unittest.TestCase):
    def setUp(self):
        self.control = ExclusiveControl()
        self.control.request(ControlMode.PC)
        self.lease = self.control.acknowledge_started(ControlMode.PC)

    def _run(self, windows=None, snapshot=None, *, altered=None,
             after=None, fail_cmd=None):
        windows = [{"title": "PRIVATE document"}] if windows is None else windows
        snapshot = snapshot if snapshot is not None else {
            "complete": True, "ref_count": 75,
            "tree": {
                "role": "window", "name": "PRIVATE heading",
                "children": [
                    {"role": "document", "name": "PRIVATE note",
                     "value": "SECRET DATA", "available_actions": ["SetValue"]},
                    {"role": "button", "name": "PRIVATE toolbar",
                     "available_actions": ["Click"]},
                ],
            },
        }
        invocations = []
        def runner(argv, **kwargs):
            invocations.append((argv, kwargs))
            if after is not None:
                after(len(invocations))
            cmd = argv[1]
            result = {"version": "2.6", "ok": True,
                      "command": cmd, "data": windows if cmd == "list-windows" else snapshot}
            if altered is not None:
                result = altered(cmd, result)
            return subprocess.CompletedProcess(
                argv, 1 if cmd == fail_cmd else 0,
                json.dumps(result), "PRIVATE stderr"
            )
        result = inspect_notepad_capabilities(
            control=self.control, lease=self.lease,
            locate=lambda _: "fake-agent-desktop", runner=runner)
        return result, invocations

    def test_single_notepad_capabilities_are_counts_only(self):
        r, calls = self._run()
        self.assertEqual(r, CapabilitySummary(
            True, "read_only_ok", 1, 75, 1, 1, 1, 3))
        self.assertNotIn("SECRET", repr(r))
        self.assertNotIn("PRIVATE", repr(r))
        self.assertEqual(calls[0][0], ["fake-agent-desktop", "list-windows",
                                       "--app", "notepad.exe"])
        self.assertEqual(calls[1][0], ["fake-agent-desktop", "snapshot", "--app",
                                       "notepad.exe", "-i", "--compact"])
        self.assertTrue(all(c[1]["shell"] is False and c[1]["timeout"] == 10
                            for c in calls))

    def test_notepad_absent_stops_without_snapshot(self):
        r, calls = self._run(windows=[])
        self.assertFalse(r.ok)
        self.assertEqual(r.reason, "notepad_missing")
        self.assertEqual(len(calls), 1)

    def test_more_than_one_window_is_ambiguous_without_snapshot(self):
        r, calls = self._run(windows=[{"title": "PRIVATE 1"}, {"title": "PRIVATE 2"}])
        self.assertEqual(r.reason, "ambiguous_notepad")
        self.assertEqual(r.window_count, 2)
        self.assertEqual(len(calls), 1)

    def test_off_and_gesture_mode_rejected_before_process_lookup(self):
        for mode in (ControlMode.OFF, ControlMode.GESTURE):
            with self.subTest(mode=mode):
                manager = ExclusiveControl()
                lease = self.lease
                if mode is ControlMode.GESTURE:
                    manager.request(mode)
                    lease = manager.acknowledge_started(mode)
                def forbidden(_):
                    raise AssertionError("No process lookup in this mode")
                with self.assertRaises(PermissionError):
                    inspect_notepad_capabilities(
                        control=manager, lease=lease, locate=forbidden)

    def test_gesture_lease_must_never_be_used_as_pc_capability(self):
        invalid = ControlLease(ControlMode.GESTURE, self.lease.generation)
        with self.assertRaises(PermissionError):
            inspect_notepad_capabilities(
                control=self.control, lease=invalid,
                locate=lambda _: "fake")

    def test_pending_switch_revokes_pc_permission(self):
        self.control.request(ControlMode.GESTURE)
        with self.assertRaises(PermissionError):
            inspect_notepad_capabilities(control=self.control,
                                         lease=self.lease, locate=lambda _: "fake")

    def test_revoke_during_first_call_prevents_second(self):
        r, calls = self._run(after=lambda count: self.control.fail_closed()
                             if count == 1 else None)
        self.assertEqual(r.reason, "lease_revoked")
        self.assertEqual(len(calls), 1)

    def test_revoke_during_snapshot_discards_result(self):
        r, calls = self._run(after=lambda count: self.control.fail_closed()
                             if count == 2 else None)
        self.assertEqual(r.reason, "lease_revoked")
        self.assertEqual(len(calls), 2)
        self.assertEqual(r.ref_count, 0)

    def test_missing_binary_is_nonfatal(self):
        r = inspect_notepad_capabilities(
            control=self.control, lease=self.lease,
            locate=lambda _: None)
        self.assertEqual(r.reason, "not_installed")

    def test_bad_windows_envelope_denied(self):
        for data in ("PRIVATE", [{"title": "x"}] * 501, [42]):
            with self.subTest(data_type=type(data).__name__):
                r, _ = self._run(windows=data)
                self.assertEqual(r.reason, "invalid_windows")

    def test_bad_json_or_unexpected_command_denied(self):
        def malformed(argv, **kwargs):
            return subprocess.CompletedProcess(argv, 0, "PRIVATE_TEXT", "SECRET")
        r = inspect_notepad_capabilities(
            control=self.control, lease=self.lease, locate=lambda _: "fake",
            runner=malformed)
        self.assertEqual(r.reason, "invalid_output")
        self.assertNotIn("PRIVATE", repr(r))
        wrong, _ = self._run(altered=lambda cmd, d:
                             {**d, "command": "click"})
        self.assertEqual(wrong.reason, "invalid_output")

    def test_snapshot_incomplete_and_invalid_ref_count(self):
        for snapshot in (
            {"complete": False, "ref_count": 75, "tree": {}},
            {"complete": True, "ref_count": -1, "tree": {}},
            {"complete": True, "ref_count": True, "tree": {}},
        ):
            with self.subTest(snapshot=snapshot):
                r, _ = self._run(snapshot=snapshot)
                self.assertFalse(r.ok)

    def test_tree_invalid_format_rejected(self):
        for tree in (
            "PRIVATE", {"role": 4}, {"role": "window", "children": "private"},
            {"role": "document", "available_actions": [42]},
            {"role": "window", "children": [{"role": None}]},
        ):
            with self.subTest(tree_type=type(tree).__name__):
                r, _ = self._run(snapshot={
                    "complete": True, "ref_count": 2, "tree": tree})
                self.assertEqual(r.reason, "invalid_tree")

    def test_node_budget_rejected_without_echoing_sensitive_text(self):
        r, _ = self._run(snapshot={
            "complete": True, "ref_count": 15,
            "tree": {"role": "window",
                     "children": [{"role": "button", "name": "PRIVATE"}
                                  for _ in range(5001)]}
        })
        self.assertEqual(r.reason, "invalid_tree")
        self.assertNotIn("PRIVATE", repr(r))

    def test_command_failure_and_timeout_are_sanitized(self):
        r, _ = self._run(fail_cmd="snapshot")
        self.assertEqual(r.reason, "command_failed")
        def timed_out(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, 10, output=b"PRIVATE")
        failure = inspect_notepad_capabilities(
            control=self.control, lease=self.lease,
            locate=lambda _: "fake", runner=timed_out)
        self.assertEqual(failure.reason, "timeout")
        self.assertNotIn("PRIVATE", repr(failure))

    def test_no_start_without_explicit_cli_option_or_consent(self):
        with patch("builtins.input", side_effect=AssertionError("Must not prompt")):
            with patch("sys.stdout", new_callable=io.StringIO):
                self.assertEqual(main([]), 2)
        with patch("builtins.input", return_value="TIDAK"):
            with patch("sys.stdout", new_callable=io.StringIO):
                self.assertEqual(main(["--notepad-capabilities"]), 1)


if __name__ == "__main__":
    unittest.main()
