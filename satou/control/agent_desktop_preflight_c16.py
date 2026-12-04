"""C16-PC-G3: Notepad-only UI Automation *capability preflight*, no PC actions.

This manual, explicitly approved probe examines a single open Notepad window
to see whether semantic ref actions (Click/SetValue) are exposed. It does not
return element refs, names, values, window titles, snapshots or private text.

G3 preflight is NOT an executor. Permission to inspect does not grant permission
to click, set text, access other windows or send data to an LLM.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import shutil
import subprocess
import sys

from satou.control.exclusive_modes_c16 import (
    ControlLease, ControlMode, ExclusiveControl, NextStep,
)


_WINDOW_ARGS = ("list-windows", "--app", "notepad.exe")
_SNAPSHOT_ARGS = ("snapshot", "--app", "notepad.exe", "-i", "--compact")
_MAX_BYTES = 256_000
_MAX_NODES = 5_000
_TEXT_ROLES = frozenset({"textfield", "textbox", "textedit", "textarea", "document", "textview"})


@dataclass(frozen=True)
class CapabilitySummary:
    ok: bool
    reason: str
    window_count: int = 0
    ref_count: int = 0
    text_targets: int = 0
    set_value_targets: int = 0
    click_targets: int = 0
    node_count: int = 0


class _Abort(Exception):
    """Internal control-flow only. Never includes raw tool output."""


def _require_pc(control: ExclusiveControl, lease: ControlLease) -> None:
    if (not isinstance(control, ExclusiveControl)
            or control.mode is not ControlMode.PC
            or not isinstance(lease, ControlLease)
            or lease.mode is not ControlMode.PC
            or not control.allows(lease)):
        raise PermissionError("A valid PC-only lease is required")


def _envelope(binary: str, argv: tuple[str, ...], *, runner,
              control: ExclusiveControl, lease: ControlLease):
    """Fixed command, captured local output. Return only parsed memory object."""
    _require_pc(control, lease)
    try:
        proc = runner([binary, *argv], capture_output=True, text=True,
                      encoding="utf-8", errors="replace", timeout=10,
                      check=False, shell=False)
    except subprocess.TimeoutExpired:
        raise _Abort("timeout") from None
    except (OSError, ValueError, UnicodeError):
        raise _Abort("spawn_failed") from None
    # Revalidate in case control mode changed during the OS accessibility call.
    if not control.allows(lease):
        raise _Abort("lease_revoked")
    if proc.returncode != 0 or type(proc.stdout) is not str:
        raise _Abort("command_failed")
    raw = proc.stdout
    if len(raw.encode("utf-8")) > _MAX_BYTES:
        raise _Abort("invalid_output")
    try:
        response = json.loads(raw)
    except (TypeError, ValueError):
        raise _Abort("invalid_output") from None
    if (type(response) is not dict or response.get("ok") is not True
            or response.get("command") != argv[0]):
        raise _Abort("invalid_output")
    return response.get("data")


def _census(tree: dict) -> tuple[int, int, int, int]:
    """Iteratively count roles/actions, never store or return element details."""
    stack = [tree]
    total = texts = values = clicks = 0
    while stack:
        node = stack.pop()
        total += 1
        if total > _MAX_NODES or type(node) is not dict:
            raise _Abort("invalid_tree")
        role = node.get("role", "")
        if type(role) is not str:
            raise _Abort("invalid_tree")
        actions = node.get("available_actions", [])
        if type(actions) is not list or len(actions) > 50 or not all(
            type(a) is str and len(a) < 80 for a in actions
        ):
            raise _Abort("invalid_tree")
        actions_set = {a.casefold() for a in actions}
        if role.casefold() in _TEXT_ROLES:
            texts += 1
        if "setvalue" in actions_set or "set_value" in actions_set:
            values += 1
        if "click" in actions_set:
            clicks += 1
        children = node.get("children", [])
        if type(children) is not list or len(children) > _MAX_NODES:
            raise _Abort("invalid_tree")
        stack.extend(children)
    return total, texts, values, clicks


def inspect_notepad_capabilities(*, control: ExclusiveControl,
                                  lease: ControlLease, locate=shutil.which,
                                  runner=subprocess.run) -> CapabilitySummary:
    """No side effects unless explicitly called from the one-time manual CLI.

    Only observe a *single* already-running Notepad window. Never launch,
    focus, click, type, capture a screenshot or keep a raw UI reference.
    """
    _require_pc(control, lease)
    binary = locate("agent-desktop")
    if type(binary) is not str or not binary:
        return CapabilitySummary(False, "not_installed")
    try:
        windows = _envelope(binary, _WINDOW_ARGS, runner=runner,
                            control=control, lease=lease)
        if (type(windows) is not list or len(windows) > 500
                or not all(type(w) is dict for w in windows)):
            raise _Abort("invalid_windows")
        if len(windows) != 1:
            # A window count is not proof of a specific document identity.
            return CapabilitySummary(False,
                                     "notepad_missing" if not windows else "ambiguous_notepad",
                                     window_count=len(windows))

        data = _envelope(binary, _SNAPSHOT_ARGS, runner=runner,
                         control=control, lease=lease)
        if type(data) is not dict or data.get("complete") is not True:
            raise _Abort("incomplete_snapshot")
        refs = data.get("ref_count")
        if type(refs) is not int or not 0 <= refs <= 20_000:
            raise _Abort("invalid_output")
        tree = data.get("tree")
        if type(tree) is not dict:
            raise _Abort("invalid_tree")
        nodes, texts, values, clicks = _census(tree)
        if not control.allows(lease):
            raise _Abort("lease_revoked")
        return CapabilitySummary(True, "read_only_ok", 1, refs,
                                 texts, values, clicks, nodes)
    except _Abort as exc:
        # Only internal constant reason codes are allowed.
        return CapabilitySummary(False, exc.args[0])


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv != ["--notepad-capabilities"]:
        print("Usage: python -m satou.control.agent_desktop_preflight_c16 "
              "--notepad-capabilities")
        return 2

    print("[C16-PC-G3] Read-only capability audit for ONE open Notepad window.")
    print("[C16-PC-G3] No click, typing, screenshot, cloud, or GUI activation.")
    try:
        approved = input("Ketik SETUJU untuk membaca struktur Notepad: ")
    except (EOFError, KeyboardInterrupt):
        print("[C16-PC-G3] Dibatalkan.")
        return 1
    if approved != "SETUJU":
        print("[C16-PC-G3] Dibatalkan.")
        return 1

    controller = ExclusiveControl()
    controller.request(ControlMode.PC)
    lease = controller.acknowledge_started(ControlMode.PC)
    try:
        report = inspect_notepad_capabilities(control=controller, lease=lease)
    finally:
        # Read-only one-shot probe, no physical mouse/key worker.
        if controller.fail_closed() is NextStep.STOP_OLD:
            controller.acknowledge_stopped(ControlMode.PC)
    print(f"[C16-PC-G3] {report.reason}; ok={str(report.ok).lower()}; "
          f"windows={report.window_count}; refs={report.ref_count}; "
          f"nodes={report.node_count}; text_roles={report.text_targets}; "
          f"set_value_actions={report.set_value_targets}; "
          f"click_actions={report.click_targets}.")
    print("[C16-PC-G3] Tidak ada perubahan terhadap aplikasi atau data pengguna.")
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
