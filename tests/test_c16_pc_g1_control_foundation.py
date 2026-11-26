"""Offline-only regression for exclusive PC / gesture control and CLI probe."""
import json
import subprocess
import unittest

from satou.control.exclusive_modes_c16 import (
    ControlLease, ControlMode, ExclusiveControl, NextStep,
)
from satou.control.agent_desktop_probe_c16 import probe_agent_desktop


class ExclusiveModesTests(unittest.TestCase):
    def test_startup_is_off_and_has_no_grant(self):
        mgr = ExclusiveControl()
        self.assertEqual(mgr.status(), {"mode": "off", "pending": "none"})
        with self.assertRaises(PermissionError):
            mgr.lease(ControlMode.PC)

    def test_start_requires_explicit_acknowledgement(self):
        mgr = ExclusiveControl()
        self.assertEqual(mgr.request(ControlMode.PC), NextStep.START_NEW)
        with self.assertRaises(PermissionError):
            mgr.lease(ControlMode.PC)
        grant = mgr.acknowledge_started(ControlMode.PC)
        self.assertTrue(mgr.allows(grant))
        self.assertFalse(mgr.allows(ControlLease(ControlMode.GESTURE, grant.generation)))

    def test_switch_revokes_old_lease_before_new_driver_starts(self):
        mgr = ExclusiveControl()
        mgr.request(ControlMode.PC)
        old = mgr.acknowledge_started(ControlMode.PC)
        self.assertEqual(mgr.request(ControlMode.GESTURE), NextStep.STOP_OLD)
        self.assertFalse(mgr.allows(old))
        with self.assertRaises(RuntimeError):
            mgr.acknowledge_started(ControlMode.GESTURE)
        self.assertEqual(mgr.acknowledge_stopped(ControlMode.PC), NextStep.START_NEW)
        gesture = mgr.acknowledge_started(ControlMode.GESTURE)
        self.assertTrue(mgr.allows(gesture))
        self.assertFalse(mgr.allows(old))

    def test_emergency_stop_requires_external_release(self):
        mgr = ExclusiveControl()
        mgr.request(ControlMode.PC)
        old = mgr.acknowledge_started(ControlMode.PC)
        self.assertEqual(mgr.fail_closed(), NextStep.STOP_OLD)
        self.assertFalse(mgr.allows(old))
        self.assertEqual(mgr.status(), {"mode": "pc", "pending": "off"})
        self.assertEqual(mgr.acknowledge_stopped(ControlMode.PC), NextStep.OFF)
        self.assertEqual(mgr.mode, ControlMode.OFF)

    def test_cancel_pending_start_and_fail_closed(self):
        mgr = ExclusiveControl()
        mgr.request(ControlMode.GESTURE)
        self.assertEqual(mgr.request(ControlMode.OFF), NextStep.OFF)
        with self.assertRaises(RuntimeError):
            mgr.acknowledge_started(ControlMode.GESTURE)
        self.assertEqual(mgr.fail_closed(), NextStep.OFF)

    def test_invalid_transitions_rejected(self):
        mgr = ExclusiveControl()
        with self.assertRaises(TypeError):
            mgr.request("pc")
        with self.assertRaises(RuntimeError):
            mgr.acknowledge_stopped(ControlMode.PC)
        mgr.request(ControlMode.PC)
        with self.assertRaises(RuntimeError):
            mgr.request(ControlMode.GESTURE)
        with self.assertRaises(RuntimeError):
            mgr.acknowledge_started(ControlMode.GESTURE)


class AgentDesktopReadOnlyProbeTests(unittest.TestCase):
    def test_missing_binary_is_not_installed(self):
        result = probe_agent_desktop(locate=lambda _: None)
        self.assertEqual(result.reason, "not_installed")

    def test_strict_allowlist_never_runs_input_tools(self):
        for name in ("click", "snapshot", "list-windows", "mcp", "launch", "../status"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                probe_agent_desktop(name, locate=lambda _: "fake")

    def test_version_probe_uses_fixed_argv_and_bounded_output(self):
        calls = []
        def runner(argv, **kwargs):
            calls.append((argv, kwargs))
            return subprocess.CompletedProcess(
                argv, 0, json.dumps({"ok": True, "command": "version",
                                     "data": {"version": "1.3.1"}}), "")
        result = probe_agent_desktop("version", locate=lambda _: "fake-agent",
                                     runner=runner)
        self.assertTrue(result.ready)
        self.assertEqual(calls[0][0], ["fake-agent", "version"])
        self.assertEqual(calls[0][1]["timeout"], 6)
        self.assertNotIn("version", result.reason)

    def test_sensitive_or_invalid_output_is_not_exposed(self):
        def runner(argv, **kwargs):
            return subprocess.CompletedProcess(argv, 0, "SECRET-CONTENT", "SECRET-ERROR")
        result = probe_agent_desktop(runner=runner, locate=lambda _: "fake")
        self.assertFalse(result.ready)
        self.assertEqual(result.reason, "invalid_output")
        self.assertNotIn("SECRET", repr(result))

    def test_timeout_fails_closed(self):
        def runner(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, 6)
        self.assertEqual(probe_agent_desktop(runner=runner,
                                             locate=lambda _: "fake").reason,
                         "timeout")


if __name__ == "__main__":
    unittest.main()
