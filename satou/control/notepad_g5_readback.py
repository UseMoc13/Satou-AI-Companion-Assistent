"""C16-PC-G5.1: one-shot, read-only verification of an EXISTING G5 note.

No write, click, type, launch, clipboard, screenshot, network, AI or camera.
Only fixed status codes and a title-changed boolean leave this module.
A UIA get may fall back to saved snapshot text; results are observation, not
an atomic live guarantee or permission for subsequent writes.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import shutil
import subprocess
import sys

from satou.control.agent_desktop_preflight_c16 import (
    _Abort, _envelope, _require_pc, _SNAPSHOT_ARGS, _WINDOW_ARGS,
)
from satou.control.exclusive_modes_c16 import (
    ControlLease, ControlMode, ExclusiveControl, NextStep,
)
from satou.control.notepad_write_review_c16 import (
    _ALLOWED_APP_LABELS, _ALLOWED_TITLES, _EDITOR_NAME, _REF,
    _WINDOW_ID, _editor_candidates,
)
from satou.control.notepad_fixture_c16 import SYNTHETIC_TEXT


@dataclass(frozen=True)
class ReadbackResult:
    status: str
    reason: str
    title_changed: bool = False


def verify_existing_notepad(*, control: ExclusiveControl,
                            lease: ControlLease,
                            expected_window_id: str | None = None,
                            previous_snapshot_id: str | None = None,
                            locate=shutil.which,
                            runner=subprocess.run) -> ReadbackResult:
    """Inspect one open Notepad; never invoke a mutation or echo content."""
    _require_pc(control, lease)
    # Optional post-write pin is internal and cannot be arbitrary CLI text.
    if expected_window_id is not None and (
            type(expected_window_id) is not str or
            _WINDOW_ID.fullmatch(expected_window_id) is None):
        raise ValueError("Invalid trusted window id")
    if previous_snapshot_id is not None and (
            type(previous_snapshot_id) is not str or
            re.fullmatch(r"s[a-zA-Z0-9]{4,48}", previous_snapshot_id) is None):
        raise ValueError("Invalid trusted snapshot id")
    binary = locate("agent-desktop")
    if type(binary) is not str or not binary:
        return ReadbackResult("blocked", "not_installed")
    title_changed = False
    try:
        wins = _envelope(binary, _WINDOW_ARGS, control=control,
                         lease=lease, runner=runner)
        if type(wins) is not list or len(wins) != 1 or type(wins[0]) is not dict:
            raise _Abort("single_notepad_required")
        win = wins[0]
        wid, title = win.get("id"), win.get("title")
        if type(wid) is not str or _WINDOW_ID.fullmatch(wid) is None:
            raise _Abort("window_identity_invalid")
        if expected_window_id is not None and wid != expected_window_id:
            raise _Abort("window_identity_changed")
        if type(title) is not str or not 0 < len(title) <= 256:
            raise _Abort("window_title_invalid")
        # The title may change AFTER writing; never relax the pre-write title
        # rule. Readback is read-only and can safely report this as metadata.
        title_changed = title not in _ALLOWED_TITLES
        snap = _envelope(binary, (*_SNAPSHOT_ARGS, "--window-id", wid),
                         control=control, lease=lease, runner=runner)
        if (type(snap) is not dict or snap.get("complete") is not True
                or snap.get("identity_unproven") is True):
            raise _Abort("snapshot_incomplete")
        win2 = snap.get("window")
        if (type(win2) is not dict or win2.get("id") != wid
                or win2.get("title") != title):
            raise _Abort("window_changed_during_read")
        app = snap.get("app")
        if type(app) is not str or app.casefold() not in _ALLOWED_APP_LABELS:
            raise _Abort("app_identity_invalid")
        sid, count = snap.get("snapshot_id"), snap.get("ref_count")
        if (type(sid) is not str
                or re.fullmatch(r"s[a-zA-Z0-9]{4,48}", sid) is None
                or type(count) is not int or not 0 < count <= 20000):
            raise _Abort("invalid_snapshot")
        if previous_snapshot_id is not None and sid == previous_snapshot_id:
            raise _Abort("snapshot_not_refreshed")
        matches = _editor_candidates(snap.get("tree"), sid)
        if len(matches) != 1:
            raise _Abort("editor_not_unique")
        editor = matches[0]
        ref = editor.get("ref_id")
        if (type(ref) is not str or _REF.fullmatch(ref) is None
                or not ref.startswith("@" + sid + ":")
                or editor.get("role") != "textfield"
                or editor.get("name") != _EDITOR_NAME):
            raise _Abort("editor_identity_invalid")
        states = editor.get("states", [])
        if (type(states) is not list
                or not all(type(s) is str for s in states)
                or any(s.casefold() in {"offscreen", "disabled"} for s in states)):
            raise _Abort("editor_not_readable")
        if "value" in editor:
            value = editor["value"]
            if type(value) is not str:
                raise _Abort("value_unavailable")
            if value != SYNTHETIC_TEXT:
                raise _Abort("content_mismatch")
        data = _envelope(binary, ("get", ref, "--property", "value"),
                         control=control, lease=lease, runner=runner)
        if (type(data) is not dict or data.get("ref") != ref
                or data.get("property") != "value"):
            raise _Abort("readback_invalid")
        if type(data.get("value")) is not str:
            raise _Abort("value_unavailable")
        if data["value"] != SYNTHETIC_TEXT:
            raise _Abort("content_mismatch")
        _require_pc(control, lease)
        return ReadbackResult("observed", "exact_synthetic_text", title_changed)
    except _Abort as exc:
        return ReadbackResult("unverified", exc.args[0], title_changed)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args != ["--verify-existing"]:
        print("Usage: python -m satou.control.notepad_g5_readback "
              "--verify-existing")
        return 2
    print("[C16-PC-G5.1] Inspeksi BACA-SAJA satu Notepad yang masih terbuka.")
    print("[C16-PC-G5.1] Tidak menulis, klik, simpan, screenshot, atau cloud.")
    try:
        answer = input("Ketik VERIFIKASI CAPRI G5 untuk satu pembacaan: ")
    except (KeyboardInterrupt, EOFError):
        print("[C16-PC-G5.1] Dibatalkan.")
        return 1
    if answer != "VERIFIKASI CAPRI G5":
        print("[C16-PC-G5.1] Dibatalkan.")
        return 1
    controller = ExclusiveControl()
    controller.request(ControlMode.PC)
    lease = controller.acknowledge_started(ControlMode.PC)
    try:
        result = verify_existing_notepad(control=controller, lease=lease)
    finally:
        if controller.fail_closed() is NextStep.STOP_OLD:
            controller.acknowledge_stopped(ControlMode.PC)
    print(f"[C16-PC-G5.1] {result.status}: {result.reason}; "
          f"title_changed={'yes' if result.title_changed else 'no'}.")
    print("[C16-PC-G5.1] Tidak ada aksi tulis. Observasi bukan izin menulis.")
    return 0 if result.status == "observed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
