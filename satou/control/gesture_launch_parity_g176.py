"""G17.6: reproduce Capri-managed Python imports WITHOUT camera or OS input.

This CLI is invoked only on an explicit Night City "DIAGNOSA STARTUP"
button. It uses the SAME gesture interpreter, managed desktop process
environment, working directory and stdout pipe as the live gesture child.
No G15 consent, camera, frame processing, hand input, microphone, cloud,
file writes, tool use or desktop input lock is ever requested.
"""
from __future__ import annotations

from pathlib import Path
import contextlib
import importlib
import os
import sys


def _stage(name: str) -> None:
    # The fixed local UI only accepts exact stage strings from a whitelist.
    print(f"[C16-G176] phase={name}", flush=True)


def main(argv: list[str] | None = None, *, importer=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args != ["--offline-launch-parity"]:
        print("[C16-G176] usage=offline_launch_parity_only; camera=OFF; input=OFF")
        return 2
    load = importlib.import_module if importer is None else importer
    _stage("begin")
    # Exercise the SAME redirected stdin handshake as the real Capri Start,
    # but require an unrelated fixed DOCTOR token that cannot grant any
    # camera, input or tool capability.
    _stage("awaiting_probe")
    try:
        answer = input()
    except (EOFError, KeyboardInterrupt):
        _stage("probe_denied")
        return 1
    if answer != "AUDIT STARTUP G176":
        _stage("probe_denied")
        return 1
    _stage("probe_ack")
    # Only presence bits, NEVER environment values, secrets or local paths.
    # Order: PYTHONPATH, PYTHONHOME, VIRTUAL_ENV, CONDA_PREFIX,
    # OMP_NUM_THREADS, OPENBLAS_NUM_THREADS, MKL_NUM_THREADS,
    # CUDA_VISIBLE_DEVICES.
    env_keys = ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "CONDA_PREFIX",
                "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                "MKL_NUM_THREADS", "CUDA_VISIBLE_DEVICES")
    flags = "".join("1" if name in os.environ else "0" for name in env_keys)
    print(f"[C16-G176] env_flags={flags}", flush=True)
    try:
        with open(os.devnull, "w", encoding="utf-8") as sink:
            _stage("runtime_loading")
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                runtime = load("satou.control.gesture_runtime_g14")
            _stage("runtime_ready")
            model = Path.cwd() / runtime.MODEL_RELATIVE
            if not runtime._model_ready(model):
                _stage("model_invalid")
                return 3
            _stage("model_valid")
            _stage("opencv_loading")
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                load("cv2")
            _stage("opencv_ready")
            _stage("mediapipe_loading")
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                mp = load("mediapipe")
            _stage("mediapipe_ready")
            _stage("landmarker_initializing")
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                options = mp.tasks.vision.HandLandmarkerOptions(
                    base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
                    running_mode=mp.tasks.vision.RunningMode.VIDEO,
                    num_hands=2)
                with mp.tasks.vision.HandLandmarker.create_from_options(options):
                    pass
            _stage("landmarker_closed")
            return 0
    except (OSError, ImportError, ModuleNotFoundError, RuntimeError,
            ValueError, AttributeError):
        # Never print exception text: it may contain OS paths or DLL details.
        _stage("probe_failed")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
