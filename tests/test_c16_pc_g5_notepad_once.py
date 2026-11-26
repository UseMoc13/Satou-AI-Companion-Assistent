"""C16-PC-G5: all tests are synthetic subprocess mocks; no PC actions."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
import subprocess
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.notepad_once_g5 import (
    OnceResult, SYNTHETIC_TEXT, main, run_notepad_spike,
)


class FakeAgentDesktop:
    """Deterministic replay of Agent Desktop v1.3.1 JSON contract."""

    def __init__(self):
        self.calls = []
        self.value = ""
        self.set_attempts = 0
        self.snapshot_count = 0
        self.window_title = "Untitled - Notepad"
        self.window_count = 1
        self.editor_count = 1
        self.app = "Notepad"
        self.snapshot_value = "omitted"  # matches the owner's G4 observation
        self.expire_at = None
        self.revoke = None
        self.fail_action = False
        self.fail_post = False
        self.action_disposition = "delivered_verified"
        self.duplicate_snapshot = False
        self.wrong_get_ref = False
        self.get_missing = False
        self.wrong_window = False
        self.raise_timeout_on_action = False
        self.action_bad_json = False
        self.change_title_after_action = False
        self.change_window_after_action = False
        self.extra_input = None

    def __call__(self, args, **kwargs):
        self.calls.append((list(args), kwargs))
        stage = len(self.calls)
        if stage == self.expire_at and self.revoke is not None:
            self.revoke()
        assert kwargs["shell"] is False
        assert kwargs["timeout"] == 10
        assert kwargs["capture_output"] is True
        assert kwargs["check"] is False
        cmd = args[1]
        assert cmd in {"list-windows", "snapshot", "get", "set-value"}, cmd
        assert not any(k in args for k in ("--headed", "click", "type", "launch", "screenshot"))
        if cmd == "list-windows":
            assert args[2:] == ["--app", "notepad.exe"]
            active_id = "w-10" if self.change_window_after_action and self.set_attempts else "w-9"
            data = [{"id": active_id, "title": self.window_title}] * self.window_count
        elif cmd == "snapshot":
            assert args[2:] == ["--app", "notepad.exe", "-i", "--compact", "--window-id", "w-9"]
            self.snapshot_count += 1
            sid = "s1234" if self.duplicate_snapshot or self.snapshot_count == 1 else "s5678"
            editor = {"role": "textfield", "name": "Text editor",
                      "ref_id": "@" + sid + ":e1",
                      "available_actions": ["SetValue"], "states": []}
            if self.snapshot_value == "present":
                editor["value"] = self.value
            if self.editor_count == 0:
                editors = []
            else:
                editors = [dict(editor) for _ in range(self.editor_count)]
            data = {
                "complete": not (self.fail_post and self.set_attempts > 0),
                "identity_unproven": False, "app": self.app,
                "window": {
                    "id": "w-12" if self.wrong_window else "w-9",
                    "title": self.window_title,
                },
                "snapshot_id": sid, "ref_count": 5,
                "tree": {"role": "window", "children": editors},
            }
        elif cmd == "get":
            assert len(args) == 5 and args[3:] == ["--property", "value"]
            data = {
                "ref": "@sXXXX:e55" if self.wrong_get_ref else args[2],
                "property": "value", "value": None if self.get_missing else self.value,
            }
        else:
            self.set_attempts += 1
            assert args == ["agent-desktop-test", "set-value", "@s1234:e1",
                            "--stdin", "--timeout-ms", "5000"]
            assert kwargs["input"] == SYNTHETIC_TEXT
            self.extra_input = kwargs["input"]
            if self.raise_timeout_on_action:
                # An action can change data before the process times out!
                self.value = SYNTHETIC_TEXT
                raise subprocess.TimeoutExpired(args, 10, output="PRIVATE")
            self.value = SYNTHETIC_TEXT  # Simulated Windows mutation
            if self.change_title_after_action:
                self.window_title = "*Untitled - Notepad"
            data = {"action": "set-value",
                    "disposition": {"delivery": self.action_disposition, "retry": "unsafe"}}
            if self.action_bad_json:
                return subprocess.CompletedProcess(args, 0, "PRIVATE_DATA", "PRIVATE")
            if self.fail_action:
                return subprocess.CompletedProcess(
                    args, 1, json.dumps({"ok": False, "command": cmd,
                                         "error": {"message": "PRIVATE"}}), "PRIVATE")
        return subprocess.CompletedProcess(
            args, 0, json.dumps({"version": "2.6", "ok": True,
                                 "command": cmd, "data": data,
                                 "sensitive": "PRIVATE_NOTEPAD_CONTENT"}),
            "PRIVATE_STDERR")


class OneShotG5Tests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.PC)
        self.lease = self.owner.acknowledge_started(ControlMode.PC)
        self.driver = FakeAgentDesktop()

    def run_case(self, *, write=False, approved=False, driver=None):
        fake = self.driver if driver is None else driver
        return run_notepad_spike(
            write=write, approved=approved,
            control=self.owner, lease=self.lease,
            locate=lambda _: "agent-desktop-test", runner=fake)

    def test_dry_run_never_writes_or_leaks_content(self):
        result = self.run_case()
        self.assertEqual(result, OnceResult("dry_run", "candidate_only"))
        self.assertEqual(self.driver.set_attempts, 0)
        self.assertEqual([c[0][1] for c in self.driver.calls],
                         ["list-windows", "snapshot", "get"])
        self.assertNotIn("PRIVATE", repr(result))

    def test_explicit_approval_required_before_even_observation(self):
        result = self.run_case(write=True)
        self.assertEqual(result.reason, "explicit_approval_required")
        self.assertEqual(len(self.driver.calls), 0)

    def test_single_approved_synthetic_write_postchecks_with_new_snapshot(self):
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result, OnceResult(
            "observed", "synthetic_text_observed", attempted=True))
        self.assertEqual(self.driver.set_attempts, 1)
        self.assertEqual(self.driver.value, SYNTHETIC_TEXT)
        self.assertEqual([c[0][1] for c in self.driver.calls],
                         ["list-windows", "snapshot", "get",
                          "set-value", "list-windows", "snapshot", "get"])
        self.assertEqual(self.driver.calls[3][0],
                         ["agent-desktop-test", "set-value", "@s1234:e1",
                          "--stdin", "--timeout-ms", "5000"])
        self.assertNotIn(SYNTHETIC_TEXT, repr(result))

    def test_postwrite_title_change_is_verified_only_after_mutation(self):
        self.driver.change_title_after_action = True
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.status, "observed")
        self.assertEqual(self.driver.set_attempts, 1)
        self.assertEqual(self.driver.window_title, "*Untitled - Notepad")
        self.assertEqual([c[0][1] for c in self.driver.calls],
                         ["list-windows", "snapshot", "get",
                          "set-value", "list-windows", "snapshot", "get"])

    def test_postwrite_replaced_window_is_not_treated_as_verified(self):
        self.driver.change_window_after_action = True
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.status, "unverified")
        self.assertEqual(result.reason, "post_write_check_failed")
        self.assertEqual(self.driver.set_attempts, 1)
        self.assertEqual([c[0][1] for c in self.driver.calls],
                         ["list-windows", "snapshot", "get",
                          "set-value", "list-windows"])

    def test_no_notepad_no_attempt(self):
        self.driver.window_count = 0
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.reason, "single_notepad_required")
        self.assertEqual(self.driver.set_attempts, 0)

    def test_multiple_notepad_windows_no_attempt(self):
        self.driver.window_count = 2
        self.assertEqual(self.run_case(write=True, approved=True).status, "blocked")
        self.assertEqual(self.driver.set_attempts, 0)

    def test_document_title_unrecognized_no_attempt(self):
        self.driver.window_title = "A personal file - Notepad"
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.reason, "notepad_title_unrecognized")
        self.assertEqual(self.driver.set_attempts, 0)

    def test_nonempty_document_rejected_without_attempt(self):
        self.driver.value = "SECRET NOTES"
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.reason, "content_not_expected")
        self.assertEqual(result.attempted, False)
        self.assertEqual(self.driver.set_attempts, 0)
        self.assertNotIn("SECRET", repr(result))

    def test_null_value_is_unknown_never_empty(self):
        self.driver.get_missing = True
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.reason, "value_unavailable")
        self.assertEqual(self.driver.set_attempts, 0)

    def test_notepad_app_spoof_denied(self):
        self.driver.app = "Notepad++"
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.reason, "app_identity_invalid")
        self.assertEqual(self.driver.set_attempts, 0)

    def test_swapped_window_denied(self):
        self.driver.wrong_window = True
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.reason, "window_changed")
        self.assertEqual(self.driver.set_attempts, 0)

    def test_second_editor_ambiguous_no_attempt(self):
        self.driver.editor_count = 2
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.reason, "editor_not_unique")
        self.assertEqual(self.driver.set_attempts, 0)

    def test_gesture_and_off_modes_denied_before_binary_lookup(self):
        gesture = ExclusiveControl()
        gesture.request(ControlMode.GESTURE)
        lease = gesture.acknowledge_started(ControlMode.GESTURE)
        for owner, ticket in ((ExclusiveControl(), self.lease), (gesture, lease)):
            with self.subTest(mode=owner.mode):
                with self.assertRaises(PermissionError):
                    run_notepad_spike(write=True, approved=True,
                                     control=owner, lease=ticket,
                                     locate=lambda _: self.fail("lookup occurred"))

    def test_switch_revokes_write_permission_before_observation(self):
        self.owner.request(ControlMode.GESTURE)
        with self.assertRaises(PermissionError):
            self.run_case(write=True, approved=True)

    def test_revoke_before_set_value_prevents_action(self):
        self.driver.expire_at = 3
        self.driver.revoke = self.owner.fail_closed
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.driver.set_attempts, 0)

    def test_mutation_timeout_is_uncertain_and_never_retried(self):
        self.driver.raise_timeout_on_action = True
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.status, "uncertain")
        self.assertTrue(result.attempted)
        self.assertEqual(self.driver.set_attempts, 1)
        self.assertEqual(self.driver.value, SYNTHETIC_TEXT)
        self.assertNotIn("PRIVATE", repr(result))

    def test_mutation_error_response_is_uncertain_never_retried(self):
        self.driver.fail_action = True
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.status, "uncertain")
        self.assertEqual(self.driver.set_attempts, 1)

    def test_unparseable_mutation_response_uncertain_no_retry(self):
        self.driver.action_bad_json = True
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.status, "uncertain")
        self.assertEqual(self.driver.set_attempts, 1)

    def test_unverified_delivery_requires_independent_readback(self):
        self.driver.action_disposition = "delivered_unverified"
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.status, "observed")
        self.assertEqual(self.driver.set_attempts, 1)

    def test_unknown_action_disposition_is_uncertain(self):
        self.driver.action_disposition = "unknown"
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.status, "uncertain")
        self.assertEqual(self.driver.set_attempts, 1)

    def test_postwrite_snapshot_failure_may_have_modified_notepad(self):
        self.driver.fail_post = True
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.status, "unverified")
        self.assertTrue(result.attempted)
        self.assertEqual(self.driver.set_attempts, 1)
        self.assertEqual(self.driver.value, SYNTHETIC_TEXT)

    def test_postwrite_refreshed_snapshot_required(self):
        self.driver.duplicate_snapshot = True
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.status, "unverified")
        self.assertEqual(self.driver.set_attempts, 1)

    def test_postwrite_value_mismatch_does_not_retry(self):
        class WrongPostValue(FakeAgentDesktop):
            def __call__(self, args, **kwargs):
                if args[1] == "get" and self.set_attempts:
                    self.get_missing = True
                return super().__call__(args, **kwargs)
        drv = WrongPostValue()
        result = self.run_case(write=True, approved=True, driver=drv)
        self.assertEqual(result.status, "unverified")
        self.assertEqual(drv.set_attempts, 1)

    def test_lease_revoked_during_write_is_not_success(self):
        self.driver.expire_at = 4
        self.driver.revoke = self.owner.fail_closed
        result = self.run_case(write=True, approved=True)
        self.assertEqual(result.status, "uncertain")
        self.assertEqual(self.driver.set_attempts, 1)

    def test_missing_binary_safe_failure(self):
        result = run_notepad_spike(
            write=True, approved=True, control=self.owner, lease=self.lease,
            locate=lambda _: None)
        self.assertEqual(result, OnceResult("blocked", "not_installed"))

    def test_flags_must_be_trusted_booleans(self):
        with self.assertRaises(TypeError):
            run_notepad_spike(write="yes", approved=True,
                              control=self.owner, lease=self.lease,
                              locate=lambda _: "fake")

    def test_cli_refuses_nonexplicit_argv(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([]), 2)
            self.assertEqual(main(["--write-once", "--headed"]), 2)

    def test_cli_cancel_does_not_even_run_observer(self):
        with patch("builtins.input", return_value="NO"):
            with patch("satou.control.notepad_once_g5.run_notepad_spike") as call:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["--write-once"]), 1)
                call.assert_not_called()

    def test_cli_dry_run_requires_read_approval(self):
        with patch("builtins.input", return_value="TULIS CAPRI G5"):
            with patch("satou.control.notepad_once_g5.run_notepad_spike") as call:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["--dry-run"]), 1)
                call.assert_not_called()

    def test_cli_write_calls_only_after_exact_dedicated_consent(self):
        with patch("builtins.input", return_value="TULIS CAPRI G5"):
            with patch("satou.control.notepad_once_g5.run_notepad_spike",
                       return_value=OnceResult("observed", "synthetic_text_observed", True)) as call:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["--write-once"]), 0)
                self.assertTrue(call.call_args.kwargs["write"])
                self.assertTrue(call.call_args.kwargs["approved"])


if __name__ == "__main__":
    unittest.main()
