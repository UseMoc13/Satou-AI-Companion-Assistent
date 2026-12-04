"""C16-G17.3: offline-only, bounded, isolated import checks for gesture deps.

This module imports standard-library modules ONLY. The command does not
request permission or start a gesture session: no camera, cursor, mic,
frames, cloud, downloads, system configuration, or filesystem writes.

Each dependency import runs in a *fresh* subprocess of this exact Python
interpreter, isolated from application startup. A stuck native DLL import
is terminated by the timeout; it cannot delay the Capri UI indefinitely.
"""
from __future__ import annotations

import subprocess
import sys

_ALLOWED = ("cv2", "mediapipe")
_IMPORT_TIMEOUT_SECONDS = 30


def probe_one(name: str, *, runner=None) -> str:
    """One fixed-name offline import; never accept shell/code from caller."""
    if type(name) is not str or name not in _ALLOWED:
        return "invalid_module"
    execute = subprocess.run if runner is None else runner
    command = [sys.executable, "-I", "-c",
               "import importlib; importlib.import_module(" + repr(name) + ")"]
    try:
        outcome = execute(
            command,
            timeout=_IMPORT_TIMEOUT_SECONDS,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            shell=False)
    except subprocess.TimeoutExpired:
        return "timeout"
    except (OSError, ValueError, subprocess.SubprocessError):
        # Do not echo local paths, DLL names, or exception strings.
        return "launch_failed"
    return "ready" if outcome.returncode == 0 else "import_failed"


def main(argv: list[str] | None = None, *, runner=None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if arguments != ["--offline-import-check"]:
        print("[C16-G173] Usage: python -m satou.control."
              "gesture_dependency_probe_g173 --offline-import-check")
        print("[C16-G173] camera=OFF; cursor=OFF; microphone=OFF; cloud=OFF.")
        return 2
    results = []
    for name in _ALLOWED:
        print(f"[C16-G173] importing={name}; camera=OFF; input=OFF",
              flush=True)
        status = probe_one(name, runner=runner)
        print(f"[C16-G173] {name}={status}; camera=OFF; input=OFF",
              flush=True)
        results.append(status)
    print("[C16-G173] result=" +
          ("ready" if all(state == "ready" for state in results)
           else "dependency_attention") +
          "; no_device_access=TRUE; no_cloud=TRUE", flush=True)
    return 0 if all(state == "ready" for state in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
