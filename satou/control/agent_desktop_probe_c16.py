"""Optional, explicitly invoked Agent Desktop *read-only* capability probe.

No install, no model, no network, no window content, and no PC input on import.
The only allowed CLI commands are status and version; raw stdout/stderr and
absolute executable paths are NEVER printed or retained in the result.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import shutil
import subprocess


_ALLOWED = frozenset({"status", "version"})


@dataclass(frozen=True)
class ProbeResult:
    command: str
    ready: bool
    reason: str


def probe_agent_desktop(command: str = "status", *, locate=shutil.which,
                        runner=subprocess.run) -> ProbeResult:
    if type(command) is not str or command not in _ALLOWED:
        raise ValueError("Read-only command allowlist: status / version")
    binary = locate("agent-desktop")
    if not binary:
        return ProbeResult(command, False, "not_installed")
    try:
        result = runner([binary, command], capture_output=True,
                        text=True, timeout=6, check=False)
    except subprocess.TimeoutExpired:
        return ProbeResult(command, False, "timeout")
    except (OSError, ValueError):
        return ProbeResult(command, False, "spawn_failed")
    if result.returncode != 0:
        return ProbeResult(command, False, "command_failed")
    raw = result.stdout
    if type(raw) is not str or len(raw.encode("utf-8")) > 65536:
        return ProbeResult(command, False, "invalid_output")
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return ProbeResult(command, False, "invalid_output")
    if (type(data) is not dict or data.get("ok") is not True
            or data.get("command") != command):
        return ProbeResult(command, False, "invalid_output")
    return ProbeResult(command, True, "read_only_ok")


def main() -> int:
    outcome = probe_agent_desktop()
    print(f"[C16-PC-G1] Agent Desktop: {outcome.reason}; "
          f"ready={'yes' if outcome.ready else 'no'}.")
    print("[C16-PC-G1] Probe baca-saja; kontrol PC, kamera, dan cloud tetap OFF.")
    return 0 if outcome.ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
