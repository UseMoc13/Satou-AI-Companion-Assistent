"""C16-PC-G4: strict, local, READ-ONLY Notepad write-target eligibility audit.

This module DOES NOT execute SetValue, Click, Type, or any other mutation.
A positive eligibility finding is not permission to write: a later separately
reviewed executor must re-check all conditions immediately before an action,
obtain fresh user approval, and verify the result without cloud data leakage.
"""
from __future__ import annotations

from dataclasses import dataclass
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

# Do not broaden to arbitrary windows or translated title guesses.
# If Windows Notepad uses a different title, record a SANITIZED diagnostic and
# review the specific supported identity before considering a new allowlist.
_ALLOWED_TITLES = frozenset({"Untitled - Notepad"})
# Snapshot data.app is an application *label* supplied by Agent Desktop,
# not necessarily the executable argument used in --app. Do not accept
# prefixes (Notepad++), paths or missing values. Our CLI is separately scoped
# to notepad.exe and the specific window identity must also match.
_ALLOWED_APP_LABELS = frozenset({"notepad", "notepad.exe"})
_WINDOW_ID = re.compile(r"w-[A-Za-z0-9_.:-]{1,100}\Z")
_EDITOR_NAME = "Text editor"
_REF = re.compile(r"@s[a-zA-Z0-9]{4,48}:e[0-9]{1,6}\Z")
_MAX_TREE_NODES = 5000


@dataclass(frozen=True)
class Eligibility:
    """Safe-to-display summary. Never contains UIA refs, text, names or ids."""
    eligible: bool
    reason: str
    window_count: int = 0
    editor_candidates: int = 0


def _editor_candidates(root: dict, snapshot_id: str):
    if type(root) is not dict or root.get("role") != "window":
        raise _Abort("invalid_tree")
    stack = [root]
    count = 0
    matches = []
    while stack:
        node = stack.pop()
        count += 1
        if count > _MAX_TREE_NODES or type(node) is not dict:
            raise _Abort("invalid_tree")
        children = node.get("children", [])
        if type(children) is not list or len(children) > _MAX_TREE_NODES:
            raise _Abort("invalid_tree")
        stack.extend(children)
        if node.get("role") == "textfield" and node.get("name") == _EDITOR_NAME:
            matches.append(node)
            if len(matches) > 2:
                break
    return matches


def review_empty_notepad(*, control: ExclusiveControl, lease: ControlLease,
                         locate=shutil.which,
                         runner=subprocess.run) -> Eligibility:
    """Check one exact unsaved English Notepad editor; never execute an action."""
    _require_pc(control, lease)
    binary = locate("agent-desktop")
    if type(binary) is not str or not binary:
        return Eligibility(False, "not_installed")
    try:
        windows = _envelope(binary, _WINDOW_ARGS, runner=runner,
                            control=control, lease=lease)
        if type(windows) is not list or len(windows) > 500 or not all(
                type(w) is dict for w in windows):
            raise _Abort("invalid_windows")
        if len(windows) != 1:
            return Eligibility(False, "notepad_missing" if not windows
                               else "multiple_notepad_windows", len(windows))
        window = windows[0]
        if (type(window.get("title")) is not str
                or window["title"] not in _ALLOWED_TITLES):
            return Eligibility(False, "title_unrecognized", 1)
        window_id = window.get("id")
        if type(window_id) is not str or _WINDOW_ID.fullmatch(window_id) is None:
            return Eligibility(False, "window_identity_missing", 1)

        # Bind snapshot to the exact UIA window already enumerated. The id is
        # validated before being passed as a separate argv element (no shell).
        snapshot_args = (*_SNAPSHOT_ARGS, "--window-id", window_id)
        snap = _envelope(binary, snapshot_args, runner=runner,
                         control=control, lease=lease)
        if type(snap) is not dict or snap.get("complete") is not True:
            raise _Abort("incomplete_snapshot")
        # Match the target Notepad WINDOW, never merely another app's
        # text box with a similar role. Modern UIA layouts can differ.
        captured_window = snap.get("window")
        if (type(captured_window) is not dict
                or captured_window.get("id") != window_id
                or captured_window.get("title") != window["title"]):
            raise _Abort("window_identity_mismatch")
        app = snap.get("app")
        if type(app) is not str or app.casefold() not in _ALLOWED_APP_LABELS:
            raise _Abort("app_identity_mismatch")
        sid = snap.get("snapshot_id")
        if type(sid) is not str or not re.fullmatch(r"s[a-zA-Z0-9]{4,48}", sid):
            raise _Abort("invalid_snapshot")
        ref_count = snap.get("ref_count")
        if type(ref_count) is not int or not 0 < ref_count <= 20_000:
            raise _Abort("invalid_snapshot")
        matches = _editor_candidates(snap.get("tree"), sid)
        if len(matches) != 1:
            return Eligibility(False, "editor_ambiguous_or_absent",
                               1, len(matches))
        editor = matches[0]
        ref = editor.get("ref_id")
        if (type(ref) is not str or _REF.fullmatch(ref) is None
                or not ref.startswith("@" + sid + ":")):
            raise _Abort("invalid_ref")
        actions = editor.get("available_actions")
        if (type(actions) is not list or len(actions) > 32
                or not all(type(a) is str for a in actions)
                or "SetValue" not in actions):
            return Eligibility(False, "editor_not_settable", 1, 1)
        states = editor.get("states", [])
        if (type(states) is not list or not all(type(s) is str for s in states)
                or any(s.casefold() in {"disabled", "readonly", "offscreen"}
                       for s in states)):
            return Eligibility(False, "editor_unavailable", 1, 1)
        # A snapshot may omit text-field value even when a UIA ref exists.
        # An explicitly nonempty snapshot is immediate evidence to STOP; a
        # masked/non-string value remains unknown, not a blank document.
        if "value" in editor:
            if type(editor["value"]) is not str:
                return Eligibility(False, "editor_value_unavailable", 1, 1)
            if editor["value"] != "":
                return Eligibility(False, "document_not_empty", 1, 1)

        # Agent Desktop v1.3.1 supports get REF --property value as a separate
        # read-only operation. It may fall back to saved ref data when a live
        # value is unavailable: this is ONLY a review candidate, never proof
        # sufficient to authorize or execute a write.
        value_data = _envelope(binary, ("get", ref, "--property", "value"),
                               runner=runner, control=control, lease=lease)
        if (type(value_data) is not dict
                or value_data.get("ref") != ref
                or value_data.get("property") != "value"):
            raise _Abort("value_read_invalid")
        raw_value = value_data.get("value")
        if type(raw_value) is not str:
            return Eligibility(False, "editor_value_unavailable", 1, 1)
        if raw_value != "":
            return Eligibility(False, "document_not_empty", 1, 1)
        # Raw values and the ref are NEVER exported or logged. A later action
        # would require an independent, freshly approved and verified gate.
        if not control.allows(lease):
            raise _Abort("lease_revoked")
        return Eligibility(True, "review_only_candidate", 1, 1)
    except _Abort as exc:
        return Eligibility(False, exc.args[0])


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args != ["--review-empty-notepad"]:
        print("Usage: python -m satou.control.notepad_write_review_c16 "
              "--review-empty-notepad")
        return 2
    print("[C16-PC-G4] Read-only check for a blank, single English Notepad editor.")
    print("[C16-PC-G4] Tidak menulis, klik, membuka aplikasi, screenshot atau menghubungi cloud.")
    try:
        approval = input("Ketik SETUJU untuk inspeksi lokal satu kali: ")
    except (EOFError, KeyboardInterrupt):
        return 1
    if approval != "SETUJU":
        return 1
    control = ExclusiveControl()
    control.request(ControlMode.PC)
    lease = control.acknowledge_started(ControlMode.PC)
    try:
        result = review_empty_notepad(control=control, lease=lease)
    finally:
        if control.fail_closed() is NextStep.STOP_OLD:
            control.acknowledge_stopped(ControlMode.PC)
    print(f"[C16-PC-G4] {result.reason}; eligible={str(result.eligible).lower()}; "
          f"windows={result.window_count}; candidates={result.editor_candidates}.")
    print("[C16-PC-G4] eligibility bukan izin menulis. Tidak ada aksi PC yang dieksekusi.")
    # A conservative 'unsupported' result is a successful *diagnostic*, not an
    # actionable approval. Return 0 only for an unambiguous safe candidate.
    return 0 if result.eligible else 1


if __name__ == "__main__":
    raise SystemExit(main())
