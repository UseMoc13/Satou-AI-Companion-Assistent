"""G6.3B.4.3 explicit local camera-startup READ-ONLY cursor drift check.

No mouse injection, gesture movement, screenshots, saved video, model,
network or cloud. In-memory cursor coordinates are converted to coarse
categories, then discarded. This diagnostic cannot identify the cause
of movement; it merely helps localize its startup phase.
"""
from __future__ import annotations

from dataclasses import dataclass
import importlib
import sys
import time

from satou.control.gesture_cursor_drift_g6_3b42 import (
    ReadOnlyWindowsPosition, summarize_positions,
)

APPROVAL = "IZINKAN KAMERA READ ONLY G6.3B.4.3"
WINDOW_TITLE = "CAPRI G6.3B.4.3 - BLACK CAMERA DIAGNOSTIC - Q STOP"
PHASES = ("baseline", "camera_open", "first_read", "preview")
MAX_READ_ATTEMPTS = 3


@dataclass(frozen=True)
class CameraStartupSummary:
    status: str
    reason: str
    buckets: tuple[str, ...] = ("unknown",) * 4


def _safe_bucket(a, b):
    result = summarize_positions((a, b))
    return result.bucket if result.status == "ok" else "unknown"


def inspect_startup(*, approved=False, cursor_factory=ReadOnlyWindowsPosition,
                    cv_module=None, sleeper=time.sleep) -> CameraStartupSummary:
    """Read cursor in phases. Never invoke SetCursorPos or model inference."""
    if approved is not True:
        return CameraStartupSummary("blocked", "consent_required")
    if cv_module is None and sys.platform != "win32":
        return CameraStartupSummary("blocked", "windows_only")
    camera = None
    window_created = False
    buckets = ["unknown"] * len(PHASES)
    try:
        cursor = cursor_factory()
        a = cursor.position()
        sleeper(0.12)
        b = cursor.position()
        buckets[0] = _safe_bucket(a, b)
        if buckets[0] == "unknown":
            return CameraStartupSummary("stopped", "cursor_unavailable",
                                        tuple(buckets))
        cv = cv_module if cv_module is not None else importlib.import_module("cv2")
        backend = getattr(cv, "CAP_DSHOW", 0)
        camera = cv.VideoCapture(0, backend)
        c = cursor.position()
        buckets[1] = _safe_bucket(b, c)
        if buckets[1] == "unknown":
            return CameraStartupSummary("stopped", "cursor_unavailable",
                                        tuple(buckets))
        if not camera.isOpened():
            return CameraStartupSummary("stopped", "camera_unavailable",
                                        tuple(buckets))
        frame = None
        for _ in range(MAX_READ_ATTEMPTS):
            ok, candidate = camera.read()
            if ok and candidate is not None:
                frame = candidate
                break
        d = cursor.position()
        buckets[2] = _safe_bucket(c, d)
        if buckets[2] == "unknown":
            return CameraStartupSummary("stopped", "cursor_unavailable",
                                        tuple(buckets))
        if frame is None:
            return CameraStartupSummary("stopped", "camera_read_failed",
                                        tuple(buckets))
        # Show a completely black placeholder, never the camera image.
        black = frame * 0
        cv.imshow(WINDOW_TITLE, black)
        window_created = True
        cv.waitKey(1)
        e = cursor.position()
        buckets[3] = _safe_bucket(d, e)
        if buckets[3] == "unknown":
            return CameraStartupSummary("stopped", "cursor_unavailable",
                                        tuple(buckets))
        return CameraStartupSummary("completed", "sampled", tuple(buckets))
    except (OSError, ValueError, TypeError, AttributeError, ImportError,
            KeyboardInterrupt):
        return CameraStartupSummary("stopped", "diagnostic_unavailable",
                                    tuple(buckets))
    finally:
        if camera is not None:
            try:
                camera.release()
            except Exception:
                pass
        if window_created:
            try:
                cv.destroyWindow(WINDOW_TITLE)
            except Exception:
                pass


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args != ["--camera-startup"]:
        print("Usage: python -m satou.control.gesture_camera_startup_drift_g6_3b43 --camera-startup")
        print("[C16-G6.3B.4.3] Camera OFF; cursor not accessed.")
        return 2
    print("[C16-G6.3B.4.3] Local camera briefly opens; black preview only.")
    print("[C16-G6.3B.4.3] No finger control, real cursor movement, clicks, saved frames or cloud.")
    print("[C16-G6.3B.4.3] Reports only coarse cursor drift buckets for four startup phases.")
    try:
        answer = input("Ketik IZINKAN KAMERA READ ONLY G6.3B.4.3: ")
    except (KeyboardInterrupt, EOFError):
        print("[C16-G6.3B.4.3] Cancelled.")
        return 1
    if answer != APPROVAL:
        print("[C16-G6.3B.4.3] Cancelled.")
        return 1
    result = inspect_startup(approved=True)
    print(f"[C16-G6.3B.4.3] {result.status}: {result.reason}; "
          + "; ".join(f"{key}={bucket}" for key, bucket in zip(PHASES, result.buckets))
          + "; moves=0; clicks=0; cloud=OFF.")
    return 0 if result.status == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
