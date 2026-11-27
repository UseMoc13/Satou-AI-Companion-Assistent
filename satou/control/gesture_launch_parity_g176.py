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
    g15_parity = args == ["--offline-g15-lock-parity"]
    if args != ["--offline-launch-parity"] and not g15_parity:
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
    if g15_parity:
        # This extra doctor mode replicates G15's STOP listener and
        # cooperative input lock, but never opens a camera or sends input.
        import threading
        from satou.control.desktop_input_lock_g7 import (
            InputLockDenied, DesktopInputLock,
        )
        stop_requested = threading.Event()

        def watch_stop():
            try:
                for line in sys.stdin:
                    if line.strip() == "STOP GESTURE G15":
                        stop_requested.set()
                        break
                else:
                    stop_requested.set()
            except (OSError, ValueError, UnicodeError):
                stop_requested.set()

        threading.Thread(target=watch_stop, name="g177-parity-stop",
                         daemon=True).start()
        _stage("stop_listener_ready")
        try:
            with DesktopInputLock():
                _stage("input_lock_acquired")
                return _run_probe(load, stop_requested=stop_requested)
        except InputLockDenied:
            _stage("lock_denied")
            return 4
    return _run_probe(load)

def _run_probe(load, *, stop_requested=None):
    # Only presence bits, NEVER environment values, secrets or local paths.
    # Order: PYTHONPATH, PYTHONHOME, VIRTUAL_ENV, CONDA_PREFIX,
    # OMP_NUM_THREADS, OPENBLAS_NUM_THREADS, MKL_NUM_THREADS,
    # CUDA_VISIBLE_DEVICES.
    env_keys = ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "CONDA_PREFIX",
                "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                "MKL_NUM_THREADS", "CUDA_VISIBLE_DEVICES")
    flags = "".join("1" if name in os.environ else "0" for name in env_keys)
    print(f"[C16-G176] env_flags={flags}", flush=True)
    # G17.6 hides import stdout during diagnostic. G15 does not;
    # the second comparison intentionally preserves real G15 stdout while
    # Capri's C# whitelist continues to discard non-phase lines.
    def quiet(sink):
        return (contextlib.redirect_stdout(sink)
                if stop_requested is None else contextlib.nullcontext())

    try:
        if stop_requested is not None and stop_requested.is_set():
            _stage("operator_stop")
            return 5
        with open(os.devnull, "w", encoding="utf-8") as sink:
            _stage("runtime_loading")
            with quiet(sink), contextlib.redirect_stderr(sink):
                runtime = load("satou.control.gesture_runtime_g14")
            _stage("runtime_ready")
            model = Path.cwd() / runtime.MODEL_RELATIVE
            if not runtime._model_ready(model):
                _stage("model_invalid")
                return 3
            _stage("model_valid")
            if stop_requested is not None and stop_requested.is_set():
                _stage("operator_stop")
                return 5
            _stage("opencv_loading")
            with quiet(sink), contextlib.redirect_stderr(sink):
                load("cv2")
            if stop_requested is not None and stop_requested.is_set():
                _stage("operator_stop")
                return 5
            _stage("opencv_ready")
            _stage("mediapipe_loading")
            with quiet(sink), contextlib.redirect_stderr(sink):
                mp = load("mediapipe")
            if stop_requested is not None and stop_requested.is_set():
                _stage("operator_stop")
                return 5
            _stage("mediapipe_ready")
            _stage("landmarker_initializing")
            with quiet(sink), contextlib.redirect_stderr(sink):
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
