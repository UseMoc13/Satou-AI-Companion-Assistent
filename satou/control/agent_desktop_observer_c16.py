"""C16-PC-G2 optional Agent Desktop read-only Notepad observation.

No auto-start, input, screenshot, network, model access, clipboard or files.
CLI output can contain private window text: parse locally, immediately discard,
and return *only* counts and constant diagnostic categories.
This is a proof of concept, not a production PC executor or a permission broker.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import json
import shutil
import subprocess
import sys

from satou.control.exclusive_modes_c16 import (
    ControlLease, ControlMode, ExclusiveControl, NextStep,
)


class ObservationKind(str, Enum):
    WINDOWS = "windows"
    SNAPSHOT = "snapshot"


# No untrusted arguments, app labels, executable names or UI refs in argv.
# The Windows Notepad executable may be represented differently in some builds;
# report failure rather than widening the target silently.
_COMMANDS = {
    ObservationKind.WINDOWS: ("list-windows", "--app", "notepad.exe"),
    ObservationKind.SNAPSHOT: ("snapshot", "--app", "notepad.exe", "-i", "--compact"),
}
_MAX_OUTPUT_BYTES = 256_000


@dataclass(frozen=True)
class ObservationSummary:
    kind: ObservationKind
    ok: bool
    count: int
    reason: str


def observe_notepad(kind: ObservationKind, *, control: ExclusiveControl,
                    lease: ControlLease, locate=shutil.which,
                    runner=subprocess.run) -> ObservationSummary:
    """Observe a Notepad-only UI scope; all returned metadata is non-content.

    The caller must hold the PC-mode lease, granted via a separately
    authorized owner session. A revoked/transitioning lease is denied.
    Never write the full CLI JSON to Capri logs, a model, or the console.
    """
    if not isinstance(kind, ObservationKind):
        raise TypeError("Trusted ObservationKind required")
    if not isinstance(control, ExclusiveControl):
        raise TypeError("Trusted control owner required")
    # A lease can be valid for GESTURE, but that never authorizes PC tools.
    # Check BOTH the active mode and the lease's assigned capability.
    if (control.mode is not ControlMode.PC
            or not isinstance(lease, ControlLease)
            or lease.mode is not ControlMode.PC
            or not control.allows(lease)):
        raise PermissionError("PC observation requires a valid PC-mode lease")
    binary = locate("agent-desktop")
    if type(binary) is not str or not binary:
        return ObservationSummary(kind, False, 0, "not_installed")
    args = [binary, *_COMMANDS[kind]]
    try:
        completed = runner(args, capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           timeout=10, check=False, shell=False)
    except subprocess.TimeoutExpired:
        return ObservationSummary(kind, False, 0, "timeout")
    except (OSError, ValueError, UnicodeError):
        return ObservationSummary(kind, False, 0, "spawn_failed")

    # Discard data even when the owner revoked the lease during the call.
    if not control.allows(lease):
        return ObservationSummary(kind, False, 0, "lease_revoked")
    if completed.returncode != 0:
        return ObservationSummary(kind, False, 0, "command_failed")
    raw = completed.stdout
    if type(raw) is not str or len(raw.encode("utf-8")) > _MAX_OUTPUT_BYTES:
        return ObservationSummary(kind, False, 0, "invalid_output")
    try:
        envelope = json.loads(raw)
    except (ValueError, TypeError):
        return ObservationSummary(kind, False, 0, "invalid_output")

    expected = _COMMANDS[kind][0]
    if (type(envelope) is not dict or envelope.get("ok") is not True
            or envelope.get("command") != expected):
        return ObservationSummary(kind, False, 0, "invalid_output")
    payload = envelope.get("data")
    if kind is ObservationKind.WINDOWS:
        if type(payload) is not list or len(payload) > 500:
            return ObservationSummary(kind, False, 0, "invalid_output")
        # Window names, ids and titles must not leave this stack frame.
        if not all(type(item) is dict for item in payload):
            return ObservationSummary(kind, False, 0, "invalid_output")
        return ObservationSummary(kind, True, len(payload), "read_only_ok")

    if type(payload) is not dict or payload.get("complete") is not True:
        return ObservationSummary(kind, False, 0, "incomplete_snapshot")
    count = payload.get("ref_count")
    if type(count) is not int or not 0 <= count <= 20_000:
        return ObservationSummary(kind, False, 0, "invalid_output")
    # No tree, names, refs or screenshot objects retained by the result.
    return ObservationSummary(kind, True, count, "read_only_ok")


def main(argv: list[str] | None = None) -> int:
    """Manual Windows PoC only: explicitly scoped, one-shot and consented."""
    args = list(sys.argv[1:] if argv is None else argv)
    modes = {"--notepad-windows": ObservationKind.WINDOWS,
             "--notepad-snapshot": ObservationKind.SNAPSHOT}
    if len(args) != 1 or args[0] not in modes:
        print("Usage: python -m satou.control.agent_desktop_observer_c16 "
              "[--notepad-windows | --notepad-snapshot]")
        print("[C16-PC-G2] Tidak ada pembacaan atau kontrol PC.")
        return 2

    print("[C16-PC-G2] Hanya baca struktur Notepad di komputer lokal;")
    print("[C16-PC-G2] beberapa teks UI pribadi dapat terbaca di memori proses, "
          "tetapi tidak dicetak, disimpan atau diunggah.")
    try:
        approved = input("Ketik SETUJU untuk observasi satu kali: ")
    except (EOFError, KeyboardInterrupt):
        print("[C16-PC-G2] Dibatalkan.")
        return 1
    if approved != "SETUJU":
        print("[C16-PC-G2] Dibatalkan.")
        return 1

    control = ExclusiveControl()
    control.request(ControlMode.PC)
    # This one-shot read-only observer owns no mouse/key state or long-lived
    # PC driver. The acknowledgment is local to this explicit manual session.
    lease = control.acknowledge_started(ControlMode.PC)
    try:
        result = observe_notepad(modes[args[0]], control=control, lease=lease)
    finally:
        if control.fail_closed() is NextStep.STOP_OLD:
            control.acknowledge_stopped(ControlMode.PC)
    print(f"[C16-PC-G2] {result.kind.value}: {result.reason}; "
          f"ok={'yes' if result.ok else 'no'}; count={result.count}.")
    print("[C16-PC-G2] Tidak ada klik, pengetikan, kamera atau request cloud.")
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
