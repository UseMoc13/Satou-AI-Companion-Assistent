"""C16-G6.1: optional local-only camera HAND PREVIEW; NEVER controls the OS.

No camera access or native imports on import. The CLI must receive exactly
--camera-preview AND explicit typed approval. Only a fixed local model path
is read. MediaPipe frames remain in memory, and only constant status counts
leave this module. No files are written and no frames are transmitted.

Not a PC/Gesture runtime integration: the local ExclusiveControl manager is
process-local. A later unified controller must arbitrate other PC processes.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import importlib
import sys
import time

from satou.control.exclusive_modes_c16 import (
    ControlLease, ControlMode, ExclusiveControl, NextStep,
)
from satou.control.gesture_intent_g6 import (
    GestureIntentPreview, NormalizedPoint,
)
from satou.control.gesture_finger_states_g12 import (
    classify_fingers, UNKNOWN,
)
from satou.control.gesture_finger_skeleton_g123 import FingerSkeletonPreview
from satou.control.desktop_input_lock_g7 import (
    InputLockDenied, run_with_input_lock,
)

MODEL_RELATIVE = Path("workspace/models/hand_landmarker.task")
WINDOW_TITLE = "CAPRI G6.1 - CAMERA ACTIVE - ESC STOP"
APPROVAL = "AKTIFKAN KAMERA G6.1"
G12_APPROVAL = "AKTIFKAN KAMERA JARI G12"
MAX_SECONDS = 45
MAX_FRAMES = 400
G12_MAX_SECONDS = 120
G12_MAX_FRAMES = 7200
MIN_MODEL_BYTES = 100_000
MAX_MODEL_BYTES = 50_000_000
MAX_FAILED_READS = 3


@dataclass(frozen=True)
class CameraResult:
    status: str
    reason: str
    frames: int = 0
    click_previews: int = 0


def _require_gesture(control: ExclusiveControl, lease: ControlLease) -> None:
    if (not isinstance(control, ExclusiveControl)
            or control.mode is not ControlMode.GESTURE
            or not isinstance(lease, ControlLease)
            or lease.mode is not ControlMode.GESTURE
            or not control.allows(lease)):
        raise PermissionError("Active GESTURE lease required")


def _model_ready(path: Path) -> bool:
    """Never download a model or read arbitrary model path from CLI."""
    try:
        if path.is_symlink() or not path.is_file() or path.suffix != ".task":
            return False
        size = path.stat().st_size
        return MIN_MODEL_BYTES <= size <= MAX_MODEL_BYTES
    except (OSError, ValueError):
        return False


def _hand_points(detected) -> list[list[NormalizedPoint]]:
    """Map MP landmarks to validated core-only values, no frame retention."""
    hands = getattr(detected, "hand_landmarks", None)
    if not isinstance(hands, (list, tuple)) or len(hands) > 2:
        return [] if hands == [] else [[NormalizedPoint(-1, -1)]]
    result = []
    for hand in hands:
        if not isinstance(hand, (list, tuple)) or len(hand) != 21:
            return [[NormalizedPoint(-1, -1)]]
        result.append([NormalizedPoint(point.x, point.y) for point in hand])
    return result


def preview_local_camera(*, control: ExclusiveControl, lease: ControlLease,
                         approved: bool = False,
                         model_path: Path | None = None,
                         cv2_module=None, mp_module=None,
                         clock=time.monotonic,
                         finger_preview_enabled: bool = False
                         ) -> CameraResult:
    """Read the webcam only after separate exact approval, never inject input.

    Optional dependency injection is for offline mocking. This function has
    NO arbitrary CLI flags for camera index, model path, duration or actions.
    """
    _require_gesture(control, lease)
    if approved is not True:
        return CameraResult("blocked", "explicit_approval_required")
    if type(finger_preview_enabled) is not bool:
        return CameraResult("blocked", "invalid_finger_preview_mode")
    model = Path.cwd() / MODEL_RELATIVE if model_path is None else model_path
    if not isinstance(model, Path) or not _model_ready(model):
        return CameraResult("blocked", "model_missing_or_invalid")

    try:
        cv2 = cv2_module if cv2_module is not None else importlib.import_module("cv2")
        mp = mp_module if mp_module is not None else importlib.import_module("mediapipe")
    except (ImportError, ModuleNotFoundError, OSError):
        return CameraResult("blocked", "dependencies_unavailable")

    cap = None
    window_created = False
    engine = GestureIntentPreview()
    skeleton = FingerSkeletonPreview()
    frames = 0
    click_previews = 0
    reason = "session_limit"
    try:
        base_options = mp.tasks.BaseOptions(model_asset_path=str(model))
        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=2,
        )
        with mp.tasks.vision.HandLandmarker.create_from_options(options) as tracker:
            _require_gesture(control, lease)
            backend = getattr(cv2, "CAP_DSHOW", 0) if sys.platform == "win32" else getattr(cv2, "CAP_ANY", 0)
            cap = cv2.VideoCapture(0, backend)
            if not cap.isOpened():
                return CameraResult("blocked", "camera_unavailable")
            start = clock()
            last_ts = -1
            failed = 0
            while frames < (G12_MAX_FRAMES if finger_preview_enabled
                            else MAX_FRAMES):
                _require_gesture(control, lease)
                now = clock()
                if now < start:
                    reason = "clock_invalid"
                    break
                if now - start >= (G12_MAX_SECONDS if finger_preview_enabled
                                   else MAX_SECONDS):
                    reason = "session_limit"
                    break
                ok, frame = cap.read()
                if not ok or frame is None:
                    failed += 1
                    engine.reset()
                    if failed >= MAX_FAILED_READS:
                        reason = "camera_read_failed"
                        break
                    continue
                failed = 0
                # Use a strictly increasing VIDEO timestamp. Never use the
                # wall-clock; monotonic avoids NTP/timezone changes.
                ts = int((now - start) * 1000)
                if ts <= last_ts:
                    ts = last_ts + 1
                last_ts = ts

                flipped = cv2.flip(frame, 1)
                rgb = cv2.cvtColor(flipped, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                recognized = tracker.detect_for_video(image, ts)
                hands = _hand_points(recognized)
                try:
                    evt = engine.evaluate(hands, ts, control=control, lease=lease)
                except PermissionError:
                    reason = "lease_revoked"
                    break
                frames += 1
                if evt.kind == "click_preview":
                    click_previews += 1

                # This overlay is visible in the local preview only. No
                # screenshot, video, frame, text or landmark is saved.
                cv2.putText(flipped, "CAMERA ACTIVE - LOCAL PREVIEW ONLY",
                            (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                            (0, 255, 0), 2)
                cv2.putText(flipped, "ESC / Q TO STOP - NO MOUSE INPUT",
                            (12, 54), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                            (0, 255, 0), 2)
                cv2.putText(flipped, "Gesture: " + evt.kind,
                            (12, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.50,
                            (255, 255, 255), 1)
                if finger_preview_enabled:
                    # CVZone-inspired five-finger classifier reads only the
                    # existing 21 Tasks landmarks; this NEVER grants
                    # any Win32 input or camera access beyond this preview.
                    pattern = (classify_fingers(hands[0])
                               if len(hands) == 1 else UNKNOWN)
                    # 21 joints + anatomical bones + local index-tip trail.
                    # This is a drawing only; it never changes the gesture
                    # intent, mouse state, camera authorization or OS input.
                    skeleton.draw(cv2, flipped, hands, pattern)
                    cv2.putText(
                        flipped, "INDEX TRACE = CAMERA MOTION ONLY",
                        (12, 168), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                        (0, 235, 255), 1)
                    cv2.putText(
                        flipped, "G12 FINGERS: " + pattern.label,
                        (12, 112), cv2.FONT_HERSHEY_SIMPLEX, 0.58,
                        (0, 255, 255), 2)
                    cv2.putText(
                        flipped, pattern.preview_text()
                        + (" | count=" + str(pattern.count)
                           if pattern.count is not None else " | uncertain"),
                        (12, 140), cv2.FONT_HERSHEY_SIMPLEX, 0.51,
                        (0, 255, 0), 1)
                if evt.x is not None and evt.y is not None:
                    h, w = flipped.shape[:2]
                    cv2.circle(flipped, (int(evt.x * w), int(evt.y * h)),
                               8, (0, 255, 255), 2)
                cv2.imshow(WINDOW_TITLE, flipped)
                window_created = True
                key = cv2.waitKey(1) & 0xFF
                if key in (27, ord("q"), ord("Q")):
                    reason = "user_stop"
                    break
                if hasattr(cv2, "getWindowProperty"):
                    # X on a preview window is an independent stop.
                    if cv2.getWindowProperty(WINDOW_TITLE, cv2.WND_PROP_VISIBLE) < 1:
                        reason = "window_closed"
                        break
        return CameraResult("stopped", reason, frames, click_previews)
    except PermissionError:
        return CameraResult("stopped", "lease_revoked", frames, click_previews)
    except Exception:
        # No arbitrary device exception, model data, driver stack, camera frame,
        # or personal information is printed to stdout.
        return CameraResult("stopped", "preview_runtime_failed", frames, click_previews)
    finally:
        engine.reset()
        skeleton.reset()
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass
        if window_created:
            try:
                cv2.destroyWindow(WINDOW_TITLE)
            except Exception:
                pass


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args not in (["--camera-preview"], ["--finger-preview-g12"]):
        print("Usage: python -m satou.control.gesture_camera_g6_1 "
              "[--camera-preview | --finger-preview-g12]")
        print("[C16-G6.1] Webcam OFF; no input attempted.")
        return 2
    g12 = args == ["--finger-preview-g12"]
    print("[C16-G6.1] Kamera lokal PREVIEW ONLY; ESC/Q atau tutup jendela untuk stop.")
    if g12:
        print("[C16-G12] Pengenalan 5 jari dengan adaptasi CVZone MIT; "
              "maksimum 120 detik, tanpa gerakan cursor/click/drag/scroll.")
        print("[C16-G12] 21 landmark diproses secara lokal; "
              "tidak mengirim rekaman/frame/koordinat ke cloud.")
    else:
        print("[C16-G6.1] Maksimal 45 detik; "
              "tidak mengklik/menggerakkan pointer Windows.")
    print("[C16-G6.1] Tidak merekam, menyimpan frame atau mengirim data cloud.")
    try:
        required = G12_APPROVAL if g12 else APPROVAL
        approval = input(f"Ketik {required} untuk membuka webcam: ")
    except (EOFError, KeyboardInterrupt):
        print("[C16-G6.1] Dibatalkan; kamera belum dibuka.")
        return 1
    if approval != (G12_APPROVAL if g12 else APPROVAL):
        print("[C16-G6.1] Dibatalkan; kamera belum dibuka.")
        return 1

    def one_preview():
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        try:
            return preview_local_camera(
                control=owner, lease=lease, approved=True,
                finger_preview_enabled=g12)
        finally:
            if owner.fail_closed() is NextStep.STOP_OLD:
                owner.acknowledge_stopped(ControlMode.GESTURE)

    try:
        # G12 camera-only preview must not compete with a concurrent G11
        # controller for the same camera/GESTURE session. G6.1 legacy
        # original command deliberately retains its original behavior.
        result = run_with_input_lock(one_preview) if g12 else one_preview()
    except InputLockDenied:
        print("[C16-G12] blocked: desktop_input_busy_or_unavailable; "
              "camera=OFF; cursor_moves=0; cloud=OFF.")
        return 1
    print(f"[C16-G6.1] {result.status}: {result.reason}; "
          f"frames={result.frames}; click_previews={result.click_previews}.")
    print("[C16-G6.1] Physical clicks=0; mouse=OFF; cloud=OFF.")
    return 0 if result.status == "stopped" and result.reason in (
        "user_stop", "window_closed", "session_limit") else 1


if __name__ == "__main__":
    raise SystemExit(main())
