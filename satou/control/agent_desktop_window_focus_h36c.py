"""H36-C1: explicitly consented, Notepad-only window focus (Windows).

Local terminal proof of concept; no AI/Groq, arbitrary app, screenshots, typing,
clicks, clipboard or background actions. Window titles and ids stay private.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
import shutil
import subprocess
import sys

from satou.control.desktop_input_lock_g7 import (
    DesktopInputLock, InputLockDenied, run_with_input_lock,
)
from satou.control.exclusive_modes_c16 import (
    ControlMode, ExclusiveControl, NextStep,
)

_APP = "notepad.exe"
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_:.\-]{1,190}\Z")


@dataclass(frozen=True)
class Window:
    ident: str = field(repr=False)
    pid: int = field(repr=False)
    instance: str | None = field(repr=False)


@dataclass(frozen=True)
class Outcome:
    ok: bool
    reason: str
    target: Window | None = field(default=None, repr=False, compare=False)
    # Agent Desktop v1.3.1 uses protocol 2.6; newer builds use 2.7.
    # This metadata is private; it is not a permission or user input.
    protocol: str | None = field(default=None, repr=False, compare=False)

    def public(self) -> dict:
        return {"ok": self.ok, "reason": self.reason}


def _cli(binary, args, expected, runner):
    try:
        result = runner([binary, *args], capture_output=True, text=True,
                        encoding="utf-8", errors="replace", timeout=8,
                        check=False, shell=False)
    except subprocess.TimeoutExpired:
        return None, "timeout", None
    except (OSError, ValueError, UnicodeError):
        return None, "spawn_failed", None
    if result.returncode != 0:
        return None, "command_failed", None
    if type(result.stdout) is not str or len(result.stdout.encode("utf-8")) > 256000:
        return None, "invalid_output", None
    try:
        value = json.loads(result.stdout)
    except (ValueError, TypeError):
        return None, "invalid_output", None
    if (type(value) is not dict or value.get("ok") is not True
            or value.get("command") != expected):
        return None, "invalid_output", None
    protocol = value.get("version")
    if type(protocol) is not str or protocol not in {"2.6", "2.7"}:
        return None, "unsupported_protocol", None
    return value.get("data"), "ok", protocol


def _window(binary, runner):
    data, reason, protocol = _cli(binary, ["list-windows", "--app", _APP],
                                  "list-windows", runner)
    if reason != "ok":
        return Outcome(False, reason), None
    if type(data) is not list or len(data) > 500:
        return Outcome(False, "invalid_output"), None
    if not data:
        return Outcome(False, "notepad_missing"), None
    if len(data) != 1:
        return Outcome(False, "ambiguous_notepad"), None
    item = data[0]
    if type(item) is not dict or type(item.get("app_name")) is not str:
        return Outcome(False, "invalid_target"), None
    ident, pid, instance = item.get("id"), item.get("pid"), item.get("process_instance")
    if (item["app_name"].casefold() != _APP or type(ident) is not str
            or not _ID.fullmatch(ident) or type(pid) is not int or pid < 1
            or (instance is not None and
                (type(instance) is not str or len(instance) > 160))
            or item.get("accessible") is False or item.get("visible") is False):
        return Outcome(False, "invalid_target"), None
    return Outcome(True, "ready", Window(ident, pid, instance), protocol), item


def _lease(fn, lock_factory):
    def guarded():
        control = ExclusiveControl()
        control.request(ControlMode.PC)
        lease = control.acknowledge_started(ControlMode.PC)
        try:
            if not control.allows(lease):
                return Outcome(False, "lease_revoked")
            return fn()
        finally:
            if control.fail_closed() is NextStep.STOP_OLD:
                control.acknowledge_stopped(ControlMode.PC)
    try:
        return run_with_input_lock(guarded, lock_factory=lock_factory)
    except InputLockDenied:
        return Outcome(False, "desktop_input_busy")
    except (OSError, ValueError, RuntimeError, PermissionError):
        return Outcome(False, "operation_failed")


def preview_notepad(*, locate=shutil.which, runner=subprocess.run,
                    platform=None, lock_factory=DesktopInputLock):
    if (sys.platform if platform is None else platform) != "win32":
        return Outcome(False, "unsupported_platform")
    binary = locate("agent-desktop")
    if type(binary) is not str or not binary:
        return Outcome(False, "not_installed")
    return _lease(lambda: _window(binary, runner)[0], lock_factory)


def focus_notepad_once(preview, *, confirmed, locate=shutil.which,
                       runner=subprocess.run, platform=None,
                       lock_factory=DesktopInputLock, authorized=None):
    if (sys.platform if platform is None else platform) != "win32":
        return Outcome(False, "unsupported_platform")
    if (confirmed is not True or type(preview) is not Outcome or
            not preview.ok or preview.target is None):
        return Outcome(False, "denied")
    binary = locate("agent-desktop")
    if type(binary) is not str or not binary:
        return Outcome(False, "not_installed")

    def still_authorized():
        if authorized is None:  # standalone H36-C1 exact terminal consent
            return True
        try:
            return authorized() is True
        except Exception:
            return False

    def act():
        if not still_authorized():
            return Outcome(False, "session_revoked")
        before, _ = _window(binary, runner)
        if not before.ok:
            return Outcome(False, before.reason)
        if before.target != preview.target:
            return Outcome(False, "stale_target")
        if before.protocol != preview.protocol or before.protocol not in {"2.6", "2.7"}:
            return Outcome(False, "unsupported_protocol")
        # v1.3.1 (envelope 2.6) focuses directly without --headed and
        # returns data.focused, but no disposition. Protocol 2.7 requires
        # --headed and includes a verified-delivery disposition.
        args = (["focus-window"] if before.protocol == "2.6"
                else ["--headed", "focus-window"])
        args += ["--window-id", before.target.ident, "--app", _APP]
        # H36-C3B: STOP, PAUSE, Gesture or lease expiry must be checked
        # immediately before the only OS-mutating command (no retry).
        if not still_authorized():
            return Outcome(False, "session_revoked")
        data, reason, action_protocol = _cli(
            binary, args, "focus-window", runner)
        if reason != "ok":
            return Outcome(False, reason)
        if action_protocol != before.protocol:
            return Outcome(False, "unsupported_protocol")
        if type(data) is not dict or type(data.get("focused")) is not dict:
            return Outcome(False, "delivery_unknown")
        focused = data["focused"]
        reported_app = focused.get("app_name", _APP)
        if (focused.get("id") != before.target.ident
                or focused.get("is_focused") is not True
                or type(reported_app) is not str or
                reported_app.casefold() != _APP):
            return Outcome(False, "delivery_unknown")
        if before.protocol == "2.7":
            receipt = data.get("disposition")
            if (type(receipt) is not dict or receipt.get("delivery")
                    not in {"delivered_verified", "not_delivered"}):
                return Outcome(False, "delivery_unknown")
        elif "disposition" in data:
            # Do not ignore a contradictory receipt from 2.6 if present.
            receipt = data["disposition"]
            if (type(receipt) is not dict or receipt.get("delivery")
                    not in {"delivered_verified", "not_delivered"}):
                return Outcome(False, "delivery_unknown")
        # Even legacy 2.6 must pass an independent live readback. No action
        # is retried, including if a focus command had uncertain delivery.
        after, raw = _window(binary, runner)
        if (not after.ok or after.protocol != before.protocol
                or after.target != before.target
                or raw.get("is_focused") is not True):
            return Outcome(False, "verification_failed")
        return Outcome(True, "focus_verified")
    return _lease(act, lock_factory)


def main(argv=None):
    if list(sys.argv[1:] if argv is None else argv) != ["--notepad-focus"]:
        print("Usage: python -m satou.control.agent_desktop_window_focus_h36c --notepad-focus")
        return 2
    print("H36-C1: fokus satu Notepad lokal, tanpa klik/ketik/buka aplikasi.")
    preview = preview_notepad()
    if not preview.ok:
        print(f"H36-C1: {preview.reason}; tidak ada aksi.")
        return 1
    print("Tepat satu Notepad ditemukan. Fokus akan berpindah ke jendela itu.")
    try:
        consent = input("Ketik SETUJU untuk fokus satu kali: ")
    except (EOFError, KeyboardInterrupt):
        consent = ""
    if consent != "SETUJU":
        print("H36-C1: dibatalkan; tidak ada aksi.")
        return 1
    result = focus_notepad_once(preview, confirmed=True)
    print(f"H36-C1: {result.reason}; verified={'yes' if result.ok else 'no'}.")
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
