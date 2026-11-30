"""D1: source-pinned command inventory and explicit installed CLI metadata audit.

Only version and top-level --help are invoked. Help visibility is not proof
of Windows operational support, and no advertised operation is executed.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass

# Upstream README at v1.3.1; not a claim that all commands work on Windows.
GROUPS = (
    ("observation", "snapshot find get is screenshot list-surfaces"),
    ("element_actions", "click double-click triple-click right-click type set-value clear focus select toggle check uncheck expand collapse scroll scroll-to"),
    ("input", "press hover drag mouse-move mouse-click mouse-wheel key-down key-up mouse-down mouse-up"),
    ("applications_windows", "launch close-app list-apps list-windows list-displays focus-window resize-window move-window minimize maximize restore open-system-surface"),
    ("notifications", "list-notifications dismiss-notification dismiss-all-notifications notification-action"),
    ("clipboard", "clipboard-get clipboard-set clipboard-clear"),
    ("wait", "wait"),
    ("sessions", "session trace cursor-overlay"),
    ("sandboxes", "sandbox"),
    ("system", "status permissions version batch skills"),
)
COMMANDS = tuple(command for _, group in GROUPS for command in group.split())
_MAX_BYTES = 128 * 1024


@dataclass(frozen=True)
class Audit:
    ok: bool
    version: str
    advertised: tuple[str, ...]
    reason: str


def _run(binary, command, runner):
    try:
        result = runner([binary, command], capture_output=True, text=True,
                        encoding="utf-8", errors="strict", timeout=8,
                        check=False, shell=False)
    except subprocess.TimeoutExpired:
        return None, "timeout"
    except (OSError, ValueError, UnicodeError):
        return None, "spawn_failed"
    if result.returncode != 0:
        return None, "command_failed"
    raw = result.stdout
    if type(raw) is not str or len(raw.encode("utf-8")) > _MAX_BYTES:
        return None, "invalid_output"
    return raw, "ok"


def audit_cli(*, locate=shutil.which, runner=subprocess.run) -> Audit:
    binary = locate("agent-desktop")
    if type(binary) is not str or not binary:
        return Audit(False, "", (), "not_installed")
    raw, reason = _run(binary, "version", runner)
    if raw is None:
        return Audit(False, "", (), reason)
    try:
        obj = json.loads(raw)
        if type(obj) is not dict or obj.get("ok") is not True or obj.get("command") != "version":
            raise ValueError()
        version = obj["data"]["version"]
        if type(version) is not str or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]{1,32})?", version):
            raise ValueError()
    except (ValueError, TypeError, KeyError):
        return Audit(False, "", (), "invalid_version")
    raw, reason = _run(binary, "--help", runner)
    if raw is None:
        return Audit(False, version, (), reason)
    # Only command rows within a Commands/Subcommands section; never echo help.
    found = set()
    in_commands = False
    for line in raw.splitlines():
        if line.strip().casefold() in ("commands:", "subcommands:"):
            in_commands = True
            continue
        if not in_commands:
            continue
        if line and not line[0].isspace():
            in_commands = False
            continue
        match = re.match(r"^\s+([a-z][a-z0-9-]*)(?:\s{2,}|\s*$)", line)
        if match and match.group(1) in COMMANDS:
            found.add(match.group(1))
    if not {"version", "status"} <= found:
        return Audit(False, version, (), "unrecognized_help")
    return Audit(True, version, tuple(x for x in COMMANDS if x in found), "ok")


def main():
    result = audit_cli()
    print("[H36-D1] version=" + (result.version or "unknown") + "; status=" + result.reason)
    print("[H36-D1] documented baseline commands=" + str(len(COMMANDS)))
    if result.ok:
        for category, group in GROUPS:
            names = group.split()
            advertised = [name for name in names if name in result.advertised]
            print(category + ": " + str(len(advertised)) + "/" + str(len(names)) +
                  " advertised; " + ", ".join(advertised))
        print("[H36-D1] Advertised != operational or authorized. No desktop operation tested.")
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
