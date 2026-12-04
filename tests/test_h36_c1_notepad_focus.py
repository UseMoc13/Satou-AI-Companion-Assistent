"""H36-C1 focus-window offline tests: no actual UI or input ever touched."""
from __future__ import annotations

import json
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.control.agent_desktop_window_focus_h36c import (
    Outcome, Window, focus_notepad_once, main, preview_notepad,
)
from satou.control.desktop_input_lock_g7 import InputLockDenied


class _Lock:
    def __enter__(self): return self
    def __exit__(self, *args): pass


class _DeniedLock:
    def __enter__(self): raise InputLockDenied("busy")
    def __exit__(self, *args): pass


def _win(ident="w-123", pid=100, focused=False):
    return {"id": ident, "pid": pid, "app_name": "notepad.exe",
            "visible": True, "accessible": True, "is_focused": focused,
            "process_instance": "instance-a", "title": "PRIVATE_DOCUMENT_NAME"}


def _envelope(cmd, data, ok=True, version="2.6"):
    return SimpleNamespace(returncode=0, stdout=json.dumps(
        {"version": version, "ok": ok, "command": cmd, "data": data}),
        stderr="PRIVATE_STDERR")


class _Fake:
    def __init__(self, windows=None, *, focus_ok=True,
                 after=None, delivery="delivered_verified", version="2.6"):
        self.windows = [_win()] if windows is None else windows
        self.after = after
        self.delivery = delivery
        self.focus_ok = focus_ok
        self.version = version
        self.calls = []
        self.focused = False

    def __call__(self, args, **kwargs):
        self.calls.append(args)
        assert kwargs["shell"] is False
        assert kwargs["timeout"] == 8
        assert args[0] == "FAKE_BIN"
        if args[1] == "list-windows":
            windows = self.windows if not self.focused else (
                self.after if self.after is not None else [
                    dict(w, is_focused=True) for w in self.windows])
            return _envelope("list-windows", windows, version=self.version)
        if self.version == "2.6":
            assert args[1:3] == ["focus-window", "--window-id"]
            window_id = args[3]
        else:
            assert args[1:3] == ["--headed", "focus-window"]
            window_id = args[4]
        assert args[-2:] == ["--app", "notepad.exe"]
        if not self.focus_ok:
            return SimpleNamespace(returncode=2, stdout="PRIVATE", stderr="PRIVATE")
        self.focused = True
        result = {"focused": {"id": window_id, "app_name": "notepad.exe",
                              "is_focused": True}}
        if self.version == "2.7" or self.delivery != "delivered_verified":
            result["disposition"] = {"delivery": self.delivery}
        return _envelope("focus-window", result, version=self.version)


def _preview(fake, *, lock=_Lock):
    return preview_notepad(platform="win32", locate=lambda _: "FAKE_BIN",
                           runner=fake, lock_factory=lock)


def _focus(fake, preview, *, confirmed=True, lock=_Lock):
    return focus_notepad_once(preview, confirmed=confirmed,
                              platform="win32", locate=lambda _: "FAKE_BIN",
                              runner=fake, lock_factory=lock)


class NotepadFocusTests(unittest.TestCase):
    def test_preflight_lists_only_notepad_and_sanitizes_public_result(self):
        fake = _Fake()
        result = _preview(fake)
        self.assertTrue(result.ok)
        self.assertEqual(result.public(), {"ok": True, "reason": "ready"})
        self.assertNotIn("PRIVATE", repr(result))
        self.assertEqual(fake.calls[0][1:], ["list-windows", "--app", "notepad.exe"])

    def test_current_protocol_2_7_requires_headed_and_disposition(self):
        fake = _Fake(version="2.7")
        result = _focus(fake, _preview(fake))
        self.assertEqual(result.reason, "focus_verified")
        self.assertEqual(fake.calls[2][1:],
                         ["--headed", "focus-window", "--window-id", "w-123",
                          "--app", "notepad.exe"])

    def test_protocol_2_7_without_receipt_denied_even_if_focused(self):
        fake = _Fake(version="2.7")
        def no_receipt(args, **kwargs):
            out = fake(args, **kwargs)
            if args[1] == "--headed":
                return _envelope("focus-window", {
                    "focused": {"id": args[4], "is_focused": True,
                                "app_name": "notepad.exe"}}, version="2.7")
            return out
        preview = preview_notepad(platform="win32", runner=no_receipt,
                                  locate=lambda _: "FAKE_BIN", lock_factory=_Lock)
        outcome = focus_notepad_once(preview, confirmed=True, platform="win32",
                                     runner=no_receipt, locate=lambda _: "FAKE_BIN",
                                     lock_factory=_Lock)
        self.assertEqual(outcome.reason, "delivery_unknown")

    def test_legacy_protocol_2_6_success_without_disposition_requires_readback(self):
        fake = _Fake(version="2.6")
        result = _focus(fake, _preview(fake))
        self.assertEqual(result.reason, "focus_verified")
        self.assertEqual(len(fake.calls), 4)
        self.assertEqual(fake.calls[2][1], "focus-window")

    def test_malformed_focus_app_name_is_bounded_failure_not_crash(self):
        fake = _Fake(version="2.6")
        def corrupted(args, **kwargs):
            value = fake(args, **kwargs)
            if args[1] == "focus-window":
                return _envelope("focus-window", {
                    "focused": {"id": args[3], "is_focused": True,
                                "app_name": ["notepad.exe"]}}, version="2.6")
            return value
        first = preview_notepad(platform="win32", runner=corrupted,
                                locate=lambda _: "FAKE_BIN", lock_factory=_Lock)
        outcome = focus_notepad_once(first, confirmed=True, platform="win32",
                                     runner=corrupted, locate=lambda _: "FAKE_BIN",
                                     lock_factory=_Lock)
        self.assertEqual(outcome.reason, "delivery_unknown")

    def test_legacy_2_6_rejects_contradictory_receipt(self):
        fake = _Fake(version="2.6", delivery="delivered_unverified")
        self.assertEqual(_focus(fake, _preview(fake)).reason, "delivery_unknown")

    def test_changed_protocol_after_approval_fails_closed_without_focusing(self):
        fake = _Fake(version="2.6")
        preview = _preview(fake)
        fake.version = "2.7"
        result = _focus(fake, preview)
        self.assertEqual(result.reason, "unsupported_protocol")
        self.assertEqual(len(fake.calls), 2)

    def test_unsupported_envelope_protocol_never_executes_focus(self):
        fake = _Fake(version="9.0")
        result = _preview(fake)
        self.assertEqual(result.reason, "unsupported_protocol")
        self.assertEqual(len(fake.calls), 1)

    def test_refuses_missing_target(self):
        outcome = _preview(_Fake([]))
        self.assertEqual(outcome.reason, "notepad_missing")

    def test_refuses_multiple_private_documents(self):
        outcome = _preview(_Fake([_win(), _win("w-222", 101)]))
        self.assertEqual(outcome.reason, "ambiguous_notepad")
        self.assertNotIn("PRIVATE_DOCUMENT_NAME", repr(outcome))

    def test_bad_window_identity_fails_closed(self):
        for info in [_win("bad id"), _win(pid=True),
                     dict(_win(), app_name="powershell.exe"),
                     dict(_win(), accessible=False)]:
            with self.subTest(info=info.get("app_name")):
                self.assertEqual(_preview(_Fake([info])).reason, "invalid_target")

    def test_non_windows_and_missing_binary_never_invoke_runner(self):
        fake = _Fake()
        denied = preview_notepad(platform="linux", runner=fake)
        self.assertEqual(denied.reason, "unsupported_platform")
        missing = preview_notepad(platform="win32", locate=lambda _: None, runner=fake)
        self.assertEqual(missing.reason, "not_installed")
        self.assertFalse(fake.calls)

    def test_desktop_g7_lock_busy_refuses_preflight(self):
        fake = _Fake()
        outcome = _preview(fake, lock=_DeniedLock)
        self.assertEqual(outcome.reason, "desktop_input_busy")
        self.assertEqual(fake.calls, [])

    def test_owner_denial_never_executes_focus(self):
        fake = _Fake()
        first = _preview(fake)
        result = _focus(fake, first, confirmed=False)
        self.assertEqual(result.reason, "denied")
        self.assertEqual(len(fake.calls), 1)

    def test_consent_is_exact_bool_not_truthy(self):
        fake = _Fake()
        preview = _preview(fake)
        self.assertEqual(_focus(fake, preview, confirmed=1).reason, "denied")

    def test_success_rechecks_target_and_post_focus(self):
        fake = _Fake()
        result = _focus(fake, _preview(fake))
        self.assertEqual(result.public(), {"ok": True, "reason": "focus_verified"})
        self.assertEqual(len(fake.calls), 4)
        self.assertEqual(fake.calls[2][1:],
                         ["focus-window", "--window-id", "w-123",
                          "--app", "notepad.exe"])
        self.assertNotIn("PRIVATE", repr(result))

    def test_stale_window_refuses_action_without_retry(self):
        fake = _Fake()
        first = _preview(fake)
        fake.windows = [_win("w-new", pid=100)]
        result = _focus(fake, first)
        self.assertEqual(result.reason, "stale_target")
        self.assertEqual(len(fake.calls), 2)

    def test_replaced_process_same_window_id_fails_closed(self):
        fake = _Fake()
        first = _preview(fake)
        fake.windows = [_win(pid=111)]
        self.assertEqual(_focus(fake, first).reason, "stale_target")

    def test_failure_does_not_retry_ambiguous_delivery(self):
        fake = _Fake(focus_ok=False)
        outcome = _focus(fake, _preview(fake))
        self.assertEqual(outcome.reason, "command_failed")
        self.assertEqual(len(fake.calls), 3)

    def test_rejects_unverified_delivery(self):
        fake = _Fake(delivery="delivered_unverified", version="2.7")
        outcome = _focus(fake, _preview(fake))
        self.assertEqual(outcome.reason, "delivery_unknown")

    def test_post_action_focus_mismatch_rejected(self):
        fake = _Fake(after=[_win(focused=False)])
        outcome = _focus(fake, _preview(fake))
        self.assertEqual(outcome.reason, "verification_failed")

    def test_post_action_window_replaced_rejected(self):
        fake = _Fake(after=[_win("w-new", pid=999, focused=True)])
        self.assertEqual(_focus(fake, _preview(fake)).reason, "verification_failed")

    def test_spoofed_success_output_denied(self):
        fake = _Fake()
        def spoof(args, **kwargs):
            result = fake(args, **kwargs)
            if args[1] in {"--headed", "focus-window"}:
                return _envelope("list-windows", {"not": "focus"})
            return result
        first = preview_notepad(platform="win32", runner=spoof,
                                locate=lambda _: "FAKE_BIN", lock_factory=_Lock)
        result = focus_notepad_once(first, confirmed=True,
                                    platform="win32", runner=spoof,
                                    locate=lambda _: "FAKE_BIN", lock_factory=_Lock)
        self.assertEqual(result.reason, "invalid_output")

    def test_timeout_does_not_disclose_raw_text(self):
        def timed_out(*args, **kwargs):
            raise subprocess.TimeoutExpired("PRIVATE_COMMAND", 8)
        out = preview_notepad(platform="win32", runner=timed_out,
                              locate=lambda _: "FAKE_BIN", lock_factory=_Lock)
        self.assertEqual(out.public(), {"ok": False, "reason": "timeout"})

    def test_main_rejects_everything_except_fixed_flag(self):
        self.assertEqual(main(["--app", "explorer.exe"]), 2)

    def test_main_cancel_does_not_execute(self):
        with patch("satou.control.agent_desktop_window_focus_h36c.preview_notepad",
                   return_value=Outcome(True, "ready", Window("w-123", 100, None))), \
             patch("satou.control.agent_desktop_window_focus_h36c.focus_notepad_once") as run, \
             patch("builtins.input", return_value="Tidak"):
            self.assertEqual(main(["--notepad-focus"]), 1)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
