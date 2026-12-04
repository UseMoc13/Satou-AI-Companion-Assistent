"""G17.4: bounded OFFLINE import matrix for the exact gesture interpreter.

No camera, cursor, microphone, consent, Windows injection, cloud, pip or
file logging. This diagnoses a discrepancy between G17.3 isolated individual
imports and Capri's combined, non-isolated imports. All names/code are fixed;
subprocess stdout is only parsed against a closed set of stage tokens.
"""
from __future__ import annotations

import subprocess
import sys


MODES = ("isolated_pair", "normal_pair", "runtime_pair")
TIMEOUT_SECONDS = 45
_STAGES = (
    "starting",
    "runtime_loading", "runtime_ready",
    "opencv_loading", "opencv_ready",
    "mediapipe_loading", "mediapipe_ready",
)
_PREFIX = "__G174_STAGE_"

# This fixed in-memory script deliberately has NO VideoCapture, Hands,
# input hooks, camera permissions or cloud access. It imports modules only.
# Import-time stdout/stderr are suppressed, keeping only constant markers.
_CHILD = r"""
import contextlib, importlib, os, sys
mode = sys.argv[1]
print("__G174_STAGE_starting", flush=True)
with open(os.devnull, "w", encoding="utf-8") as sink:
    if mode == "runtime_pair":
        print("__G174_STAGE_runtime_loading", flush=True)
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            importlib.import_module("satou.control.gesture_runtime_g14")
        print("__G174_STAGE_runtime_ready", flush=True)
    print("__G174_STAGE_opencv_loading", flush=True)
    with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        importlib.import_module("cv2")
    print("__G174_STAGE_opencv_ready", flush=True)
    print("__G174_STAGE_mediapipe_loading", flush=True)
    with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        importlib.import_module("mediapipe")
    print("__G174_STAGE_mediapipe_ready", flush=True)
"""


def last_stage(output: str | bytes | None) -> str:
    """Ignore every line other than an exact fixed token."""
    if isinstance(output, bytes):
        output = output.decode("utf-8", errors="replace")
    if not isinstance(output, str):
        return "unknown"
    found = "unknown"
    for line in output.splitlines():
        if line.startswith(_PREFIX):
            token = line[len(_PREFIX):]
            if token in _STAGES and len(line) == len(_PREFIX) + len(token):
                found = token
    return found


def probe_mode(mode: str, *, runner=None) -> tuple[str, str]:
    """Returns (ready|timeout|import_failed|launch_failed, last_stage)."""
    if type(mode) is not str or mode not in MODES:
        return ("invalid_mode", "unknown")
    command = [sys.executable]
    if mode == "isolated_pair":
        command.append("-I")
    command += ["-u", "-c", _CHILD, mode]
    execute = subprocess.run if runner is None else runner
    try:
        result = execute(
            command, timeout=TIMEOUT_SECONDS,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False, shell=False)
    except subprocess.TimeoutExpired as err:
        return ("timeout", last_stage(err.output))
    except (OSError, ValueError, subprocess.SubprocessError):
        return ("launch_failed", "unknown")
    stage = last_stage(getattr(result, "stdout", None))
    if result.returncode == 0 and stage == "mediapipe_ready":
        return ("ready", stage)
    return ("import_failed", stage)


def main(argv: list[str] | None = None, *, runner=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args != ["--offline-matrix"]:
        print("[C16-G174] Usage: python -m satou.control."
              "gesture_startup_matrix_g174 --offline-matrix")
        print("[C16-G174] camera=OFF; input=OFF; mic=OFF; cloud=OFF")
        return 2
    results = []
    for mode in MODES:
        print(f"[C16-G174] checking={mode}; camera=OFF; input=OFF",
              flush=True)
        status, stage = probe_mode(mode, runner=runner)
        print(f"[C16-G174] mode={mode}; result={status}; "
              f"last_stage={stage}; camera=OFF; input=OFF",
              flush=True)
        results.append(status)
    healthy = all(x == "ready" for x in results)
    print("[C16-G174] combined_imports=" +
          ("ready" if healthy else "needs_investigation") +
          "; camera=OFF; input=OFF; cloud=OFF", flush=True)
    return 0 if healthy else 1


if __name__ == "__main__":
    raise SystemExit(main())
