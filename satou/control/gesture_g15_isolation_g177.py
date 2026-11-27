"""G17.7: run G15-only STOP thread / input-lock steps without a webcam.

This diagnostic runs only after an explicit, different offline-only handshake.
Unlike the G176 doctor, it reproduces G15's stdin STOP listener, cooperative
cross-process lock and ExclusiveControl lease before importing OpenCV/MediaPipe
and creating/closing the same hand model. It NEVER opens VideoCapture, uses
cursor or buttons, reads frames/mic, contacts cloud or authorizes G15 actions.
"""
from __future__ import annotations

import importlib
from pathlib import Path
import sys
import threading

from satou.control.desktop_input_lock_g7 import InputLockDenied, run_with_input_lock
from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl, NextStep
from satou.control.gesture_camera_g6_1 import MODEL_RELATIVE, _model_ready

TOKEN = "AUDIT G15 G177"
PROFILES = ("stop_listener", "input_lock", "both")
_PREFIX = "[C16-G177] phase="


def _phase(name: str) -> None:
    print(_PREFIX + name, flush=True)


def _stop_reader(stop_event: threading.Event) -> None:
    """Replicate exactly G15's redirected-stdin STOP/EOF listener."""
    try:
        for line in sys.stdin:
            if line.strip() == "STOP GESTURE G15":
                stop_event.set()
                return
        stop_event.set()
    except (OSError, UnicodeError, ValueError):
        stop_event.set()


def run_profile(profile: str, *, importer=None, lock_run=None,
                model_checker=None, stop_thread=None) -> int:
    if type(profile) is not str or profile not in PROFILES:
        return 2
    load = importlib.import_module if importer is None else importer
    locked = run_with_input_lock if lock_run is None else lock_run
    check = _model_ready if model_checker is None else model_checker
    launch_thread = (lambda target, event: threading.Thread(
        target=target, args=(event,), daemon=True,
        name="capri-gesture-stop").start()) if stop_thread is None else stop_thread

    stop_event = threading.Event()
    if profile in ("stop_listener", "both"):
        _phase("stop_listener_starting")
        launch_thread(_stop_reader, stop_event)
        _phase("stop_listener_started")

    model = Path.cwd() / MODEL_RELATIVE

    def import_under_g15_lease() -> int:
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        owner.acknowledge_started(ControlMode.GESTURE)
        try:
            if stop_event.is_set():
                _phase("stop_requested")
                return 5
            # The real G15 checks the model *after* obtaining its input
            # lock and control lease; preserve that order in this probe.
            _phase("model_checking")
            if not check(model):
                _phase("model_invalid")
                return 3
            _phase("model_valid")
            try:
                _phase("opencv_loading")
                load("cv2")
                if stop_event.is_set():
                    _phase("stop_requested")
                    return 5
                _phase("opencv_ready")
                _phase("mediapipe_loading")
                mp = load("mediapipe")
                if stop_event.is_set():
                    _phase("stop_requested")
                    return 5
                _phase("mediapipe_ready")
                _phase("landmarker_initializing")
                options = mp.tasks.vision.HandLandmarkerOptions(
                    base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
                    running_mode=mp.tasks.vision.RunningMode.VIDEO,
                    num_hands=2)
                with mp.tasks.vision.HandLandmarker.create_from_options(options):
                    pass
                _phase("landmarker_closed")
                return 0
            except (OSError, ImportError, RuntimeError, ValueError,
                    AttributeError, TypeError):
                # Never expose exceptions containing local paths or DLL text.
                _phase("dependency_or_model_failed")
                return 1
        finally:
            if owner.fail_closed() is NextStep.STOP_OLD:
                owner.acknowledge_stopped(ControlMode.GESTURE)

    if profile in ("input_lock", "both"):
        _phase("lock_wait")
        try:
            return locked(lambda: _locked_session(import_under_g15_lease))
        except InputLockDenied:
            _phase("lock_denied")
            return 4
    return import_under_g15_lease()


def _locked_session(action):
    _phase("lock_acquired")
    return action()


def main(argv: list[str] | None = None, *, importer=None, lock_run=None,
         model_checker=None, stop_thread=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if (len(args) != 2 or args[0] != "--offline-g15-isolation"
            or args[1] not in PROFILES):
        print("[C16-G177] usage=offline_g15_isolation_only; camera=OFF; input=OFF")
        return 2
    _phase("awaiting_probe")
    try:
        answer = input()
    except (EOFError, KeyboardInterrupt):
        _phase("probe_denied")
        return 1
    if answer != TOKEN:
        _phase("probe_denied")
        return 1
    _phase("probe_ack")
    return run_profile(args[1], importer=importer, lock_run=lock_run,
                       model_checker=model_checker, stop_thread=stop_thread)


if __name__ == "__main__":
    raise SystemExit(main())
