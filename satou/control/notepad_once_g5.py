"""C16-PC-G5: opt-in, one-shot synthetic Notepad SetValue experiment.

OFF by default. No Capri Chat/Voice wiring. No camera, clipboard, screenshot,
file write, cloud data or arbitrary commands. A real Windows mutation occurs
ONLY on the explicit --write-once CLI path after the separate exact approval.

THIS IS A CONTROLLED EXPERIMENT, NOT A GENERAL PC EXECUTOR.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
import shutil
import subprocess
import sys

from satou.control.exclusive_modes_c16 import (
    ControlLease, ControlMode, ExclusiveControl, NextStep,
)
from satou.control.agent_desktop_preflight_c16 import (
    _Abort, _envelope, _require_pc, _WINDOW_ARGS, _SNAPSHOT_ARGS,
)
from satou.control.notepad_write_review_c16 import (
    _ALLOWED_APP_LABELS, _ALLOWED_TITLES, _EDITOR_NAME,
    _REF, _WINDOW_ID, _editor_candidates,
)
from satou.control.notepad_fixture_c16 import SYNTHETIC_TEXT

from satou.control.desktop_input_lock_g7 import InputLockDenied, run_with_input_lock

# Fully deterministic text: no user prompts, tool outputs or AI-generated
# text ever enter a PC action. This text is not written to any disk by G5.
_APPROVAL = "TULIS CAPRI G5"
_MAX_OUTPUT = 65_536


@dataclass(frozen=True)
class OnceResult:
    status: str
    reason: str
    attempted: bool = False

    # Status is intentionally content-free and cannot carry UIA text or refs.


def _assert_scope(control: ExclusiveControl, lease: ControlLease) -> None:
    _require_pc(control, lease)


def _read_exact_editor(binary: str, *, expected: str,
                       control: ExclusiveControl, lease: ControlLease,
                       runner) -> tuple[str, str, str]:
    """Recheck exactly one allowlisted Notepad editor and exact value.

    Output ref exists only within the synchronous action function. A positive
    read can fall back to a saved UIA value: this is a defensive gate, NOT
    proof of an atomic live precondition. Separate user approval is essential.
    """
    _assert_scope(control, lease)
    wins = _envelope(binary, _WINDOW_ARGS, runner=runner,
                     control=control, lease=lease)
    if type(wins) is not list or len(wins) != 1 or type(wins[0]) is not dict:
        raise _Abort("single_notepad_required")
    win = wins[0]
    wid, title = win.get("id"), win.get("title")
    if type(wid) is not str or _WINDOW_ID.fullmatch(wid) is None:
        raise _Abort("window_identity_invalid")
    if type(title) is not str or title not in _ALLOWED_TITLES:
        raise _Abort("notepad_title_unrecognized")

    snap = _envelope(binary, (*_SNAPSHOT_ARGS, "--window-id", wid),
                     runner=runner, control=control, lease=lease)
    if type(snap) is not dict or snap.get("complete") is not True:
        raise _Abort("snapshot_incomplete")
    if snap.get("identity_unproven") is True:
        raise _Abort("identity_unproven")
    actual_win = snap.get("window")
    if (type(actual_win) is not dict or actual_win.get("id") != wid
            or actual_win.get("title") != title):
        raise _Abort("window_changed")
    app = snap.get("app")
    if type(app) is not str or app.casefold() not in _ALLOWED_APP_LABELS:
        raise _Abort("app_identity_invalid")
    sid, refs = snap.get("snapshot_id"), snap.get("ref_count")
    if (type(sid) is not str or re.fullmatch(r"s[a-zA-Z0-9]{4,48}", sid) is None
            or type(refs) is not int or not 0 < refs <= 20_000):
        raise _Abort("snapshot_invalid")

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
    actions, states = editor.get("available_actions"), editor.get("states", [])
    if (type(actions) is not list or "SetValue" not in actions
            or len(actions) > 32 or not all(type(a) is str for a in actions)):
        raise _Abort("set_value_unavailable")
    if (type(states) is not list or not all(type(st) is str for st in states)
            or any(st.casefold() in {"offscreen", "disabled", "readonly"}
                   for st in states)):
        raise _Abort("editor_unavailable")
    snap_val = editor.get("value")
    if "value" in editor and (type(snap_val) is not str or snap_val != expected):
        raise _Abort("content_not_expected")

    data = _envelope(binary, ("get", ref, "--property", "value"),
                     runner=runner, control=control, lease=lease)
    if (type(data) is not dict or data.get("ref") != ref
            or data.get("property") != "value"):
        raise _Abort("readback_invalid")
    if type(data.get("value")) is not str:
        raise _Abort("value_unavailable")
    if data["value"] != expected:
        raise _Abort("content_not_expected")
    _assert_scope(control, lease)
    return ref, sid, wid


def _act_once(binary: str, ref: str, *, control: ExclusiveControl,
              lease: ControlLease, runner) -> None:
    """Exactly one synthetic semantic action; no retry under any condition."""
    _assert_scope(control, lease)
    try:
        result = runner([binary, "set-value", ref, "--stdin",
                         "--timeout-ms", "5000"],
                        input=SYNTHETIC_TEXT,
                        capture_output=True, text=True,
                        encoding="utf-8", errors="replace",
                        timeout=10, check=False, shell=False)
    except (OSError, ValueError, UnicodeError, subprocess.TimeoutExpired):
        raise _Abort("action_uncertain") from None

    # After an attempted action, *any* failure may still have delivered text.
    # Never retry, and never print stdout, stderr, values, error messages.
    if not control.allows(lease):
        raise _Abort("action_uncertain")
    if result.returncode != 0 or type(result.stdout) is not str:
        raise _Abort("action_uncertain")
    if len(result.stdout.encode("utf-8")) > _MAX_OUTPUT:
        raise _Abort("action_uncertain")
    try:
        data = json.loads(result.stdout)
    except (TypeError, ValueError):
        raise _Abort("action_uncertain") from None
    if (type(data) is not dict or data.get("ok") is not True
            or data.get("command") != "set-value"
            or type(data.get("data")) is not dict):
        raise _Abort("action_uncertain")
    delivery = data["data"].get("disposition")
    if (type(delivery) is not dict
            or delivery.get("delivery") not in
            {"delivered_verified", "delivered_unverified"}):
        raise _Abort("action_uncertain")


def run_notepad_spike(*, write: bool, control: ExclusiveControl,
                      lease: ControlLease, approved: bool = False,
                      locate=shutil.which,
                      runner=subprocess.run) -> OnceResult:
    """One-shot. Synthetic only. No built-in cloud or automatic write route."""
    if type(write) is not bool or type(approved) is not bool:
        raise TypeError("Trusted boolean flags only")
    _assert_scope(control, lease)
    if write and not approved:
        return OnceResult("blocked", "explicit_approval_required")
    binary = locate("agent-desktop")
    if type(binary) is not str or not binary:
        return OnceResult("blocked", "not_installed")

    try:
        ref, old_sid, old_wid = _read_exact_editor(binary, expected="",
                                          control=control, lease=lease,
                                          runner=runner)
    except _Abort as exc:
        return OnceResult("blocked", exc.args[0])

    if not write:
        return OnceResult("dry_run", "candidate_only")

    # The approval is exact and specific to the fixed, displayed text. The
    # ref is fresh and scoped to the window, but OS mutations are non-atomic.
    try:
        _act_once(binary, ref, control=control, lease=lease, runner=runner)
    except _Abort as exc:
        return OnceResult("uncertain", exc.args[0], attempted=True)

    # POST-WRITE ONLY: Windows Notepad changes its title when it becomes
    # modified. Reusing the strict pre-write Untitled allowlist caused G5's
    # false-negative. Pin the original window ID and require a new snapshot;
    # do not relax the PRE-WRITE check or retry the action.
    from satou.control.notepad_g5_readback import verify_existing_notepad

    verification = verify_existing_notepad(
        control=control, lease=lease,
        expected_window_id=old_wid,
        previous_snapshot_id=old_sid,
        locate=lambda _: binary, runner=runner)
    if verification.status != "observed":
        return OnceResult("unverified", "post_write_check_failed", attempted=True)
    return OnceResult("observed", "synthetic_text_observed", attempted=True)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args not in (["--dry-run"], ["--write-once"]):
        print("Usage: python -m satou.control.notepad_once_g5 "
              "[--dry-run | --write-once]")
        return 2
    write = args == ["--write-once"]
    print("[C16-PC-G5] Percobaan SATU Notepad kosong; teks tetap:")
    print(SYNTHETIC_TEXT)
    print("[C16-PC-G5] Tidak menyimpan file, membuka app, screenshot, "
          "atau mengirim data cloud.")
    print("[C16-PC-G5] Risiko: SetValue dapat mengubah dokumen tidak tersimpan; "
          "pilih hanya Notepad BARU dan KOSONG.")
    prompt = (_APPROVAL if write else "SETUJU BACA")
    try:
        answer = input(f"Ketik {prompt} untuk "
                       f"{'SATU penulisan' if write else 'pemeriksaan saja'}: ")
    except (KeyboardInterrupt, EOFError):
        print("[C16-PC-G5] Dibatalkan sebelum eksekusi.")
        return 1
    if answer != prompt:
        print("[C16-PC-G5] Tidak ada tindakan.")
        return 1
    def one_session():
        owner = ExclusiveControl()
        owner.request(ControlMode.PC)
        lease = owner.acknowledge_started(ControlMode.PC)
        try:
            return run_notepad_spike(write=write, approved=write,
                                     control=owner, lease=lease)
        finally:
            if owner.fail_closed() is NextStep.STOP_OLD:
                owner.acknowledge_stopped(ControlMode.PC)

    try:
        result = run_with_input_lock(one_session)
    except InputLockDenied:
        print("[C16-G7] blocked: desktop_input_busy_or_unavailable; "
              "action_attempted=no.")
        return 1
    print(f"[C16-PC-G5] {result.status}: {result.reason}; "
          f"action_attempted={'yes' if result.attempted else 'no'}.")
    if result.attempted:
        print("[C16-PC-G5] Jika belum terbukti, periksa Notepad secara manual. "
              "JANGAN mengulang penulisan otomatis.")
    return 0 if result.status in ("dry_run", "observed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
