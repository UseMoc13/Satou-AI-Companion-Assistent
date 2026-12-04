"""G17.5: bounded local HandLandmarker initialization preflight, NO camera.

Run with the gesture venv in the repo root. A short-lived child repeats the
gesture runtime import, OpenCV/MediaPipe imports and local .task model
initialization. NEVER opens VideoCapture, reads frames, uses a cursor/mic,
sends cloud data, requests consent, changes packages or writes files.

When a native library hangs, subprocess.run kills ONLY this preflight child
after 60 seconds. This is never the live gesture process.
"""
from __future__ import annotations

import subprocess
import sys

MAX_SECONDS = 60
_PREFIX = "__G175_STAGE_"
_STAGES = frozenset((
    "starting", "runtime_loading", "runtime_ready", "model_valid",
    "opencv_loading", "opencv_ready", "mediapipe_loading", "mediapipe_ready",
    "landmarker_initializing", "landmarker_ready", "landmarker_closed",
    "model_invalid",
))

# Only fixed code is passed to Python, no arbitrary module names/paths.
# The task model is the SAME fixed relative model as the G15 gesture child.
# Redirect Python import warnings and native stderr; no screenshots, frames,
# personal paths or exception traces are sent back to Capri or caller.
_CHILD = r"""
import contextlib, importlib, os
from pathlib import Path

print("__G175_STAGE_starting", flush=True)
with open(os.devnull, "w", encoding="utf-8") as sink:
    print("__G175_STAGE_runtime_loading", flush=True)
    with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        importlib.import_module("satou.control.gesture_runtime_g14")
    print("__G175_STAGE_runtime_ready", flush=True)

    model = Path("workspace/models/hand_landmarker.task")
    if (model.is_symlink() or not model.is_file()
            or model.suffix != ".task"
            or not 100_000 <= model.stat().st_size <= 50_000_000):
        print("__G175_STAGE_model_invalid", flush=True)
        raise SystemExit(3)
    print("__G175_STAGE_model_valid", flush=True)

    print("__G175_STAGE_opencv_loading", flush=True)
    with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        importlib.import_module("cv2")
    print("__G175_STAGE_opencv_ready", flush=True)

    print("__G175_STAGE_mediapipe_loading", flush=True)
    with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        mp = importlib.import_module("mediapipe")
    print("__G175_STAGE_mediapipe_ready", flush=True)

    print("__G175_STAGE_landmarker_initializing", flush=True)
    with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=2)
        with mp.tasks.vision.HandLandmarker.create_from_options(options):
            pass
    print("__G175_STAGE_landmarker_ready", flush=True)
    print("__G175_STAGE_landmarker_closed", flush=True)
"""


def last_stage(source: str | bytes | None) -> str:
    """Only a known exact token survives; all other output is discarded."""
    if isinstance(source, bytes):
        source = source.decode("utf-8", errors="replace")
    if not isinstance(source, str):
        return "unknown"
    stage = "unknown"
    for line in source.splitlines():
        if line.startswith(_PREFIX):
            candidate = line[len(_PREFIX):]
            if candidate in _STAGES and len(line) == len(_PREFIX) + len(candidate):
                stage = candidate
    return stage


def probe(*, runner=None) -> tuple[str, str]:
    """(ready|timeout|model_invalid|load_failed|launch_failed, stage)."""
    run = subprocess.run if runner is None else runner
    try:
        result = run(
            [sys.executable, "-u", "-c", _CHILD],
            timeout=MAX_SECONDS,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False, shell=False,
        )
    except subprocess.TimeoutExpired as err:
        return "timeout", last_stage(err.output)
    except (OSError, ValueError, subprocess.SubprocessError):
        return "launch_failed", "unknown"
    stage = last_stage(getattr(result, "stdout", None))
    if result.returncode == 0 and stage == "landmarker_closed":
        return "ready", stage
    if stage == "model_invalid":
        return "model_invalid", stage
    return "load_failed", stage


def main(argv: list[str] | None = None, *, runner=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args != ["--offline-landmarker"]:
        print("[C16-G175] Usage: python -m satou.control."
              "gesture_landmarker_preflight_g175 --offline-landmarker")
        print("[C16-G175] camera=OFF; cursor=OFF; microphone=OFF; cloud=OFF")
        return 2
    print("[C16-G175] checking=local_landmarker; camera=OFF; input=OFF",
          flush=True)
    status, stage = probe(runner=runner)
    print(f"[C16-G175] result={status}; last_stage={stage}; "
          "camera=OFF; input=OFF; cloud=OFF", flush=True)
    return 0 if status == "ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())
