"""C16-PC-G2: local-only Agent Desktop observer; no real desktop actions."""
import json
import subprocess
import unittest

from satou.control.agent_desktop_observer_c16 import (
    ObservationKind, observe_notepad, main,
)
from satou.control.exclusive_modes_c16 import ControlLease, ControlMode, ExclusiveControl


class AgentDesktopObservationTests(unittest.TestCase):
    def setUp(self):
        self.control = ExclusiveControl()
        self.control.request(ControlMode.PC)
        self.lease = self.control.acknowledge_started(ControlMode.PC)

    def _run(self, kind, payload, *, command=None, ok=True, returncode=0,
             on_run=None):
        invocations = []
        def runner(argv, **kwargs):
            invocations.append((argv, kwargs))
            if on_run:
                on_run()
            return subprocess.CompletedProcess(
                argv, returncode,
                json.dumps({"version": "2.6", "ok": ok,
                            "command": command or ("list-windows" if kind is ObservationKind.WINDOWS else "snapshot"),
                            "data": payload, "private": "DO-NOT-LOG"}),
                "private error"
            )
        result = observe_notepad(kind, control=self.control, lease=self.lease,
                                 locate=lambda _: "agent-desktop-test", runner=runner)
        return result, invocations

    def test_window_list_scoped_to_notepad_and_only_count_returned(self):
        res, calls = self._run(ObservationKind.WINDOWS, [
            {"id": "w-1", "title": "Private patient name"},
            {"id": "w-2", "title": "SECRET"}
        ])
        self.assertTrue(res.ok)
        self.assertEqual(res.count, 2)
        self.assertEqual(calls[0][0], ["agent-desktop-test", "list-windows",
                                       "--app", "notepad.exe"])
        self.assertFalse(calls[0][1]["shell"])
        self.assertEqual(calls[0][1]["timeout"], 10)
        self.assertNotIn("SECRET", repr(res))
        self.assertNotIn("Private", repr(res))

    def test_snapshot_returns_only_ref_count_never_tree(self):
        res, calls = self._run(ObservationKind.SNAPSHOT, {
            "complete": True, "ref_count": 3, "snapshot_id": "secret",
            "tree": {"role": "window", "name": "Personal letter"}
        })
        self.assertTrue(res.ok)
        self.assertEqual(res.count, 3)
        self.assertEqual(calls[0][0], ["agent-desktop-test", "snapshot", "--app",
                                       "notepad.exe", "-i", "--compact"])
        self.assertNotIn("letter", repr(res))
        self.assertNotIn("secret", repr(res))

    def test_off_mode_denies_before_spawning(self):
        control = ExclusiveControl()
        def fail(_):
            raise AssertionError("No process should be consulted")
        with self.assertRaises(PermissionError):
            observe_notepad(ObservationKind.WINDOWS, control=control,
                            lease=self.lease, locate=fail)

    def test_gesture_lease_is_denied(self):
        control = ExclusiveControl()
        control.request(ControlMode.GESTURE)
        lease = control.acknowledge_started(ControlMode.GESTURE)
        with self.assertRaises(PermissionError):
            observe_notepad(ObservationKind.WINDOWS, control=control,
                            lease=lease, locate=lambda _: "fake")

    def test_gesture_lease_denied_without_even_locating_binary(self):
        control = ExclusiveControl()
        control.request(ControlMode.GESTURE)
        gesture = control.acknowledge_started(ControlMode.GESTURE)

        def unexpected_lookup(_):
            raise AssertionError("Agent Desktop must not be consulted in gesture mode")

        with self.assertRaises(PermissionError):
            observe_notepad(ObservationKind.SNAPSHOT, control=control,
                            lease=gesture, locate=unexpected_lookup)

    def test_forged_or_invalid_lease_never_grants_pc_observation(self):
        def unexpected_lookup(_):
            raise AssertionError("No executable access for a bad lease")

        for wrong in (None, object(),
                      ControlLease(ControlMode.GESTURE, self.lease.generation)):
            with self.subTest(lease=type(wrong).__name__):
                with self.assertRaises(PermissionError):
                    observe_notepad(ObservationKind.WINDOWS, control=self.control,
                                    lease=wrong, locate=unexpected_lookup)

    def test_switch_to_gesture_revokes_before_observing(self):
        self.control.request(ControlMode.GESTURE)
        with self.assertRaises(PermissionError):
            observe_notepad(ObservationKind.WINDOWS, control=self.control,
                            lease=self.lease, locate=lambda _: "fake")

    def test_lease_revoked_while_command_running_cannot_return_success(self):
        res, _ = self._run(
            ObservationKind.WINDOWS, [{"title": "data"}],
            on_run=lambda: self.control.fail_closed()
        )
        self.assertFalse(res.ok)
        self.assertEqual(res.reason, "lease_revoked")
        self.assertEqual(res.count, 0)

    def test_no_binary_fails_closed(self):
        res = observe_notepad(ObservationKind.WINDOWS, control=self.control,
                              lease=self.lease, locate=lambda _: None)
        self.assertEqual(res.reason, "not_installed")

    def test_invalid_action_rejected_before_any_tool(self):
        for invalid in ["click", "list-windows", None, 1]:
            with self.subTest(value=invalid), self.assertRaises(TypeError):
                observe_notepad(invalid, control=self.control, lease=self.lease,
                                locate=lambda _: "fake")

    def test_malformed_response_never_leaks_raw_stdout(self):
        def runner(argv, **kwargs):
            return subprocess.CompletedProcess(argv, 0, "PRIVATE_CONTENT", "PRIVATE_ERR")
        res = observe_notepad(ObservationKind.SNAPSHOT,
                              control=self.control, lease=self.lease,
                              locate=lambda _: "fake", runner=runner)
        self.assertEqual(res.reason, "invalid_output")
        self.assertNotIn("PRIVATE", repr(res))

    def test_unexpected_command_envelope_fails_closed(self):
        res, _ = self._run(ObservationKind.WINDOWS, [], command="click")
        self.assertFalse(res.ok)
        self.assertEqual(res.reason, "invalid_output")

    def test_incomplete_snapshot_fails_closed(self):
        res, _ = self._run(ObservationKind.SNAPSHOT,
                            {"complete": False, "ref_count": 10})
        self.assertFalse(res.ok)
        self.assertEqual(res.reason, "incomplete_snapshot")

    def test_wrong_data_types_and_oversize_are_rejected(self):
        for payload in ("private", [1, 2], [{"title": "x"}] * 501):
            with self.subTest(payload_type=type(payload).__name__):
                res, _ = self._run(ObservationKind.WINDOWS, payload)
                self.assertFalse(res.ok)
        def runner(argv, **kwargs):
            return subprocess.CompletedProcess(argv, 0, "x" * 256_001, "")
        res = observe_notepad(ObservationKind.WINDOWS, control=self.control,
                              lease=self.lease, locate=lambda _: "fake", runner=runner)
        self.assertEqual(res.reason, "invalid_output")

    def test_timeout_and_cli_failure_are_sanitized(self):
        def timeout(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, 10, output="private")
        res = observe_notepad(ObservationKind.WINDOWS, control=self.control,
                              lease=self.lease, locate=lambda _: "fake", runner=timeout)
        self.assertEqual(res.reason, "timeout")
        failed, _ = self._run(ObservationKind.WINDOWS, [], returncode=1)
        self.assertEqual(failed.reason, "command_failed")

    def test_manual_entry_without_arguments_does_not_observe(self):
        self.assertEqual(main([]), 2)


if __name__ == "__main__":
    unittest.main()
