"""C16 G6.3B/G11/G13: separate, manually approved local webcam trials.

Existing commands remain MOVE-ONLY. A NEW, different G13 exact-consent CLI
may additionally issue at most five single LEFT CLICKS after a deliberate
stable-open -> sustained-pinch sequence; never drag, scroll, right/double
click, keyboard input, screenshots, clipboard, private files or cloud.

Camera and Win32 are accessed only after per-session manual CLI approval;
F12 is polled every frame; ESC/Q/close/manual mouse takeover also stop.
A 10-minute hard fail-safe remains. Cross-process exclusivity is limited
to cooperative programs using the G7 desktop lock.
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
from satou.control.gesture_camera_g6_1 import (
    MODEL_RELATIVE, _model_ready, _hand_points,
)
from satou.control.gesture_cursor_smoke_g6_3a import WindowsCursor
from satou.control.gesture_intent_g6 import GestureConfig, GestureIntentPreview
from satou.control.gesture_click_gate_g13 import PinchClickGate
from satou.control.gesture_pointer_mapping_g6_2 import (
    PixelPreview, ScreenRect, map_pointer_preview,
)
from satou.control.gesture_finger_move_gate_g6_3b import (
    FingerMoveGate, _require_gesture,
    MovementSafetyLimits, EXTENDED_F12_LIMITS,
)
from satou.control.gesture_prearm_stability_g6_3b44 import CursorPrearmStability
from satou.control.gesture_motion_smoother_g8 import AdaptiveCursorSmoother
from satou.control.gesture_finger_states_g12 import classify_fingers, UNKNOWN
from satou.control.gesture_finger_skeleton_g123 import FingerSkeletonPreview
from satou.control.gesture_runtime_status_g101 import (
    LocalGestureStatusObserver, LocalStatusPublishError,
)

from satou.control.desktop_input_lock_g7 import InputLockDenied, run_with_input_lock

APPROVAL = "IZINKAN KAMERA DAN KURSOR G6.3B"
EXTENDED_APPROVAL = "IZINKAN KAMERA DAN KURSOR PANJANG G11"
CLICK_APPROVAL = "IZINKAN KAMERA KURSOR DAN KLIK G13"
WINDOW_TITLE = "CAPRI G6.3B - REAL CURSOR MOVE ONLY - F12 STOP"
MAX_FAILED_READS = 3


@dataclass(frozen=True)
class FingerSessionResult:
    status: str
    reason: str
    frames: int = 0
    moves: int = 0
    detected_hand_frames: int = 0
    open_hand_frames: int = 0
    unreliable_hand_frames: int = 0
    no_hand_frames: int = 0
    clicks: int = 0


class FingerWindowsCursor(WindowsCursor):
    """Win32 movement cursor with a separately authorized G13 click method.

    Merely instantiating this cursor never injects a click. The G13 click
    gate verifies lease, physical stop inputs and cursor coordinates first.
    """

    def buttons_pressed(self) -> bool:
        return any(bool(self._api.GetAsyncKeyState(key) & 0x8000)
                   for key in (0x01, 0x02, 0x04))  # Left/right/middle.

    def click_left(self) -> bool:
        """One atomic SendInput LEFTDOWN+LEFTUP, never drag or double-click.

        Called ONLY from the opt-in G13 gate. No point coordinates, targets,
        filenames, process names or model output are passed to SendInput.
        """
        import ctypes
        from ctypes import wintypes

        class MouseInput(ctypes.Structure):
            _fields_ = [
                ("dx", wintypes.LONG),
                ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        class Input(ctypes.Structure):
            _fields_ = [("type", wintypes.DWORD), ("mi", MouseInput)]

        self._api.SendInput.argtypes = [
            wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int]
        self._api.SendInput.restype = wintypes.UINT
        down, up = 0x0002, 0x0004
        events = (Input * 2)(
            Input(0, MouseInput(0, 0, 0, down, 0, 0)),
            Input(0, MouseInput(0, 0, 0, up, 0, 0)))
        count = self._api.SendInput(2, events, ctypes.sizeof(Input))
        if count != 2:
            # A partially accepted button-down must not remain held.
            # Best effort release only; NEVER retry the down event.
            try:
                release = Input(0, MouseInput(0, 0, 0, up, 0, 0))
                self._api.SendInput(1, ctypes.byref(release),
                                    ctypes.sizeof(Input))
            except (OSError, AttributeError, TypeError, ValueError):
                pass
            return False
        return True


def run_finger_session(*, control: ExclusiveControl,
                       lease: ControlLease, approved: bool = False,
                       model_path: Path | None = None,
                       cv2_module=None, mp_module=None,
                       cursor_factory=None,
                       clock=time.monotonic,
                       prearm_enabled: bool = False,
                       smooth_enabled: bool = False,
                       status_observer: LocalGestureStatusObserver | None = None,
                       extended_enabled: bool = False,
                       finger_overlay_enabled: bool = False,
                       click_enabled: bool = False,
                       ) -> FingerSessionResult:
    """Camera frames drive at most 12px/frame, with a session-specific radius.

    G11 extended opt-in uses a larger local radius and keeps camera open
    while a hand is absent, but cursor movement stays frozen until a new
    valid open-hand anchor. A hard ten-minute stop is retained.
    On camera tracking loss, pinch or middle-hand state, cursor never moves.
    Stop on F12, physical button, manual pointer takeover, time/frame/move cap,
    revoked GESTURE lease, camera failure, ESC/Q, or closed preview.
    """
    _require_gesture(control, lease)
    if approved is not True:
        return FingerSessionResult("blocked", "explicit_approval_required")
    if type(prearm_enabled) is not bool:
        return FingerSessionResult("blocked", "invalid_prearm_mode")
    # Reject an extended session with missing prearm/smoothing BEFORE the
    # legacy smoothing guard. The failing G11 QA case intentionally expects
    # invalid_extended_mode without ever opening the camera.
    if type(extended_enabled) is not bool or (
            extended_enabled and
            (prearm_enabled is not True or smooth_enabled is not True)):
        return FingerSessionResult("blocked", "invalid_extended_mode")
    if type(smooth_enabled) is not bool or (smooth_enabled and not prearm_enabled):
        return FingerSessionResult("blocked", "invalid_smoothing_mode")
    if status_observer is not None and not isinstance(
            status_observer, LocalGestureStatusObserver):
        return FingerSessionResult("blocked", "invalid_status_observer")
    if type(finger_overlay_enabled) is not bool or (
            finger_overlay_enabled and not extended_enabled):
        return FingerSessionResult("blocked", "invalid_finger_overlay_mode")
    # Physical clicks can ONLY be enabled by the separate G13 CLI consent,
    # not by old G11 flags or any camera / status observer output.
    if type(click_enabled) is not bool or (
            click_enabled and not (
                extended_enabled and finger_overlay_enabled
                and prearm_enabled and smooth_enabled)):
        return FingerSessionResult("blocked", "invalid_click_mode")
    limits = EXTENDED_F12_LIMITS if extended_enabled else MovementSafetyLimits()
    model = Path.cwd() / MODEL_RELATIVE if model_path is None else model_path
    if not isinstance(model, Path) or not _model_ready(model):
        return FingerSessionResult("blocked", "model_missing_or_invalid")
    try:
        cv2 = cv2_module if cv2_module is not None else importlib.import_module("cv2")
        mp = mp_module if mp_module is not None else importlib.import_module("mediapipe")
    except (ImportError, ModuleNotFoundError, OSError):
        return FingerSessionResult("blocked", "dependencies_unavailable")

    cap = None
    window_created = False
    gesture = (GestureIntentPreview(
        GestureConfig(hold_ms=500, cooldown_ms=1500))
        if click_enabled else GestureIntentPreview())
    click_gate = PinchClickGate() if click_enabled else None
    click_state = "waiting_open_hand"
    skeleton = FingerSkeletonPreview()
    gate = None
    frames = 0
    detected_hand_frames = 0
    open_hand_frames = 0
    unreliable_hand_frames = 0
    no_hand_frames = 0
    reason = "frame_limit"
    try:
        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=2)
        with mp.tasks.vision.HandLandmarker.create_from_options(options) as tracker:
            _require_gesture(control, lease)
            backend = getattr(cv2, "CAP_DSHOW", 0) if sys.platform == "win32" else getattr(cv2, "CAP_ANY", 0)
            cap = cv2.VideoCapture(0, backend)
            if not cap.isOpened():
                return FingerSessionResult("blocked", "camera_unavailable")
            _require_gesture(control, lease)
            cursor = (FingerWindowsCursor() if cursor_factory is None
                      else cursor_factory())
            bounds = cursor.bounds()
            if not isinstance(bounds, ScreenRect):
                return FingerSessionResult("blocked", "screen_unavailable")
            # G6.3B.4.5 opt-in only: do not pin the cursor baseline until
            # camera frames have been read and cursor readings are stable.
            # The original --finger-move path remains bit-for-bit equivalent.
            prearm = CursorPrearmStability(bounds) if prearm_enabled else None
            smoother = AdaptiveCursorSmoother(bounds) if smooth_enabled else None
            gate = (None if prearm_enabled else
                    FingerMoveGate(bounds, cursor.position(), limits=limits))
            if status_observer is not None and gate is not None:
                status_observer.stable()
            start = clock()
            last_ts = -1
            failed_reads = 0
            while frames < limits.max_frames:
                _require_gesture(control, lease)
                # Stop checks even if there is no detected hand. Tracking
                # and UI events are still processed only in this one loop.
                if cursor.f12_pressed():
                    reason = "emergency_f12"
                    break
                if cursor.buttons_pressed():
                    reason = "mouse_button_held"
                    break
                now = clock()
                if now < start:
                    reason = "clock_invalid"
                    break
                if (now - start) * 1000 >= limits.max_session_ms:
                    reason = "session_limit"
                    break
                ok, frame = cap.read()
                if not ok or frame is None:
                    failed_reads += 1
                    gesture.reset()
                    if failed_reads >= MAX_FAILED_READS:
                        reason = "camera_read_failed"
                        break
                    continue
                failed_reads = 0

                ts = int((now - start) * 1000)
                if ts <= last_ts:
                    ts = last_ts + 1
                last_ts = ts
                flipped = cv2.flip(frame, 1)
                if prearm is not None and gate is None:
                    # Movement is impossible in this branch. Read-only
                    # warmup is bounded by the SAME outer 12s/400-frame
                    # session caps, and by its own 1.8s unstable timeout.
                    observation = prearm.observe(
                        cursor.position(), ts,
                        f12=cursor.f12_pressed(),
                        buttons_held=cursor.buttons_pressed())
                    frames += 1
                    if observation.state == "stopped":
                        reason = observation.reason
                        break
                    if observation.state == "ready":
                        # Construct unchanged motion gate at the fresh
                        # *stable* cursor origin. Current frame is discarded:
                        # a new OPEN-hand frame must arm without moving.
                        gate = FingerMoveGate(
                            bounds, observation.origin, limits=limits)
                        if status_observer is not None:
                            status_observer.stable()
                        gesture.reset()
                        if smoother is not None:
                            smoother.reset()
                        state = "stable_wait_for_fresh_open_hand"
                    else:
                        state = "cursor_stabilizing"
                    cv2.putText(flipped, "PREARM - CURSOR MOVE OFF",
                                (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                                (0, 0, 255), 2)
                    cv2.putText(flipped, "F12 / ESC / Q = STOP",
                                (12, 54), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                                (0, 255, 255), 2)
                    cv2.putText(flipped, "State: " + state,
                                (12, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                                (255, 255, 255), 1)
                    if extended_enabled:
                        cv2.putText(flipped, "G11 LONG MODE - F12 STOP",
                                    (12, 106), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                                    (0, 255, 255), 1)
                    cv2.imshow(WINDOW_TITLE, flipped)
                    window_created = True
                    key = cv2.waitKey(1) & 0xFF
                    if key in (27, ord("q"), ord("Q")):
                        reason = "user_stop"
                        break
                    if hasattr(cv2, "getWindowProperty"):
                        if cv2.getWindowProperty(
                                WINDOW_TITLE, cv2.WND_PROP_VISIBLE) < 1:
                            reason = "window_closed"
                            break
                    continue
                rgb = cv2.cvtColor(flipped, cv2.COLOR_BGR2RGB)
                picture = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                hands = _hand_points(tracker.detect_for_video(picture, ts))
                finger_pattern = ((classify_fingers(hands[0])
                                   if len(hands) == 1 else UNKNOWN)
                                  if finger_overlay_enabled else None)
                preview = gesture.evaluate(hands, ts, control=control, lease=lease)
                if len(hands) == 1 and len(hands[0]) == 21:
                    detected_hand_frames += 1

                # A *genuinely OPEN hand* alone can cause movement. A first
                # pinch, partial pinch/hysteresis and click preview are inert.
                if preview.kind == "move_preview" and preview.reason == "open":
                    open_hand_frames += 1
                    mapped = map_pointer_preview(preview, bounds, control=control,
                                                 lease=lease)
                elif (preview.kind == "paused"
                      and preview.reason == "hand_too_small"
                      and len(hands) == 1 and len(hands[0]) == 21):
                    # 21 real landmarks exist but palm span is unreliable.
                    # Freeze motion; DO NOT mislabel this as absent tracking.
                    unreliable_hand_frames += 1
                    mapped = PixelPreview("paused", "hand_unreliable")
                elif preview.kind in ("paused", "blocked"):
                    # No hand, multiple hands, invalid landmarks/timestamps
                    # remain fail-closed tracking loss with a bounded timeout.
                    if preview.reason == "no_hand":
                        no_hand_frames += 1
                    mapped = PixelPreview("paused", "tracking_lost")
                else:
                    # Pinch / hysteresis / unarmed / hold: never move or click.
                    mapped = PixelPreview("paused", "gesture_not_open")

                if smoother is not None:
                    # Preview-only adaptive smoothing. The untouched gate
                    # enforces all real movement and takeover limits.
                    mapped = smoother.apply(mapped, ts)
                decision = gate.evaluate(mapped, ts, cursor=cursor,
                                         owner=control, lease=lease)
                if status_observer is not None:
                    status_observer.observe_gate(
                        status=decision.status, reason=decision.reason)
                frames += 1
                if decision.status == "stopped":
                    reason = decision.reason
                    break
                if click_gate is not None:
                    click_result = click_gate.observe(
                        preview, ts, cursor=cursor, motion=gate,
                        control=control, lease=lease)
                    click_state = click_result.reason
                    if click_result.state == "stopped":
                        reason = click_result.reason
                        break

                # Explicit G13 click mode, old G11 flags remain MOVE ONLY.
                cv2.putText(
                    flipped,
                    ("G13 REAL CURSOR + SINGLE LEFT CLICK"
                     if click_enabled else "REAL CURSOR MOVE - NO CLICKS"),
                    (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                    (0, 0, 255), 2)
                cv2.putText(flipped, "F12 / ESC / Q = STOP",
                            (12, 54), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                            (0, 255, 255), 2)
                cv2.putText(flipped, "State: " + decision.reason,
                            (12, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                            (255, 255, 255), 1)
                if extended_enabled:
                    cv2.putText(
                        flipped, f"G11 F12 STOP | {int(now - start)}s | "
                        f"moves={gate.moves}",
                        (12, 106), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (0, 255, 255), 1)
                if finger_pattern is not None:
                    skeleton.draw(cv2, flipped, hands, finger_pattern)
                    cv2.putText(
                        flipped, "G12 FIVE FINGERS: " + finger_pattern.label,
                        (12, 132), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (0, 255, 255), 1)
                    cv2.putText(
                        flipped, finger_pattern.preview_text(),
                        (12, 158), cv2.FONT_HERSHEY_SIMPLEX, 0.46,
                        (0, 255, 0), 1)
                    cv2.putText(
                        flipped, "INDEX TRACE = CAMERA, NOT CURSOR",
                        (12, 184), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                        (0, 235, 255), 1)
                if click_gate is not None:
                    cv2.putText(
                        flipped, f"G13 CLICK: {click_state} | "
                        f"{click_gate.clicks}/5",
                        (12, 210), cv2.FONT_HERSHEY_SIMPLEX, 0.48,
                        (0, 235, 255), 1)
                cv2.imshow(WINDOW_TITLE, flipped)
                window_created = True
                key = cv2.waitKey(1) & 0xFF
                if key in (27, ord("q"), ord("Q")):
                    reason = "user_stop"
                    break
                if hasattr(cv2, "getWindowProperty"):
                    if cv2.getWindowProperty(
                            WINDOW_TITLE, cv2.WND_PROP_VISIBLE) < 1:
                        reason = "window_closed"
                        break
            return FingerSessionResult("stopped", reason, frames,
                                       0 if gate is None else gate.moves,
                                       detected_hand_frames, open_hand_frames,
                                       unreliable_hand_frames, no_hand_frames,
                                       0 if click_gate is None else click_gate.clicks)
    except PermissionError:
        return FingerSessionResult("stopped", "lease_revoked", frames,
                                   0 if gate is None else gate.moves,
                                   detected_hand_frames, open_hand_frames,
                                   unreliable_hand_frames, no_hand_frames,
                                   0 if click_gate is None else click_gate.clicks)
    except KeyboardInterrupt:
        return FingerSessionResult("stopped", "console_interrupt", frames,
                                   0 if gate is None else gate.moves,
                                   detected_hand_frames, open_hand_frames,
                                   unreliable_hand_frames, no_hand_frames,
                                   0 if click_gate is None else click_gate.clicks)
    except Exception:
        # Do not print device exceptions, RGB frames, landmarks, screen coords,
        # window titles, paths or other user-specific hardware details.
        return FingerSessionResult("stopped", "session_runtime_failed", frames,
                                   0 if gate is None else gate.moves,
                                   detected_hand_frames, open_hand_frames,
                                   unreliable_hand_frames, no_hand_frames,
                                   0 if click_gate is None else click_gate.clicks)
    finally:
        gesture.reset()
        if click_gate is not None:
            click_gate.stop()
        skeleton.reset()
        if gate is not None:
            gate.stop()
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
    if args not in (["--finger-move"], ["--finger-move-prearm"],
                    ["--finger-move-prearm-smooth"],
                    ["--finger-move-prearm-status"],
                    ["--finger-move-prearm-smooth-status"],
                    ["--finger-move-prearm-smooth-status-f12"],
                    ["--finger-move-prearm-smooth-status-f12-fingers"],
                    ["--finger-move-prearm-smooth-status-f12-click-g13"]):
        print("Usage: python -m satou.control.gesture_finger_cursor_g6_3b "
              "[--finger-move | --finger-move-prearm | "
              "--finger-move-prearm-smooth | "
              "--finger-move-prearm-status | "
              "--finger-move-prearm-smooth-status | "
              "--finger-move-prearm-smooth-status-f12 | "
              "--finger-move-prearm-smooth-status-f12-fingers | "
              "--finger-move-prearm-smooth-status-f12-click-g13]")
        print("[C16-G6.3B] Webcam and Windows cursor remain OFF.")
        return 2
    print("[C16-G6.3B] PERINGATAN: webcam AKTIF + jari MENGGERAKKAN KURSOR WINDOWS NYATA")
    click_enabled = args == ["--finger-move-prearm-smooth-status-f12-click-g13"]
    finger_overlay_enabled = click_enabled or args == [
        "--finger-move-prearm-smooth-status-f12-fingers"]
    extended_enabled = args in (
        ["--finger-move-prearm-smooth-status-f12"],
        ["--finger-move-prearm-smooth-status-f12-fingers"],
        ["--finger-move-prearm-smooth-status-f12-click-g13"])
    if extended_enabled:
        print("[C16-G11] MODE PANJANG, CURSOR WINDOWS NYATA: "
              "F12 = STOP utama; maksimum 10 menit sebagai failsafe.")
        print("[C16-G11] Tanpa batas singkat 45 gerakan; "
              "maks 60000 gerakan / 120000 frame; "
              "12px/frame, 450px dari titik awal.")
        print("[C16-G11] ESC/Q, tutup preview, mouse fisik, tombol mouse "
              "dan kehilangan tracking juga menghentikan sesi.")
    else:
        print("[C16-G6.3B] 12 detik / 400 frame / 45 gerakan; "
              "max 12px/frame, 120px dari awal.")
    if extended_enabled:
        print("[C16-G11] Tangan hilang = PAUSE, cursor TIDAK bergerak; "
              "tangan muncul kembali harus arm ulang. "
              "Bisa tunggu F12 atau batas failsafe 10 menit.")
    else:
        print("[C16-G6.3B] Tunggu tangan terdeteksi (3.5s), "
              "dropout sementara (1.2s) = PAUSE, tanpa gerakan.")
    if click_enabled:
        print("[C16-G13] MODE KLIK NYATA: tahan cubitan ibu jari dan telunjuk "
              ">=500ms setelah tangan terbuka stabil; klik kiri SATU kali.")
        print("[C16-G13] Maksimal 5 klik per sesi, jeda >=1.5 detik; "
              "butuh lepas dan buka tangan lagi untuk klik berikutnya.")
        print("[C16-G13] F12/ESC/Q/mouse fisik STOP; "
              "TANPA drag, scroll, klik kanan, double-click, cloud.")
    else:
        print("[C16-G6.3B] HANYA gerakan telunjuk ketika tangan terbuka; "
              "cubitan TIDAK mengklik.")
    print("[C16-G6.3B] F12, ESC/Q atau geser mouse manual untuk STOP; jangan tahan tombol mouse.")
    print("[C16-G6.3B] Tutup proses PC Control lain sebelum eksperimen ini; proses belum terkunci global.")
    print("[C16-G6.3B] Hanya pemrosesan lokal, tidak menyimpan frame/kontak cloud.")
    prearm_enabled = args in (
        ["--finger-move-prearm"], ["--finger-move-prearm-smooth"],
        ["--finger-move-prearm-status"],
        ["--finger-move-prearm-smooth-status"],
        ["--finger-move-prearm-smooth-status-f12"],
        ["--finger-move-prearm-smooth-status-f12-fingers"],
        ["--finger-move-prearm-smooth-status-f12-click-g13"])
    smooth_enabled = args in (
        ["--finger-move-prearm-smooth"],
        ["--finger-move-prearm-smooth-status"],
        ["--finger-move-prearm-smooth-status-f12"],
        ["--finger-move-prearm-smooth-status-f12-fingers"],
        ["--finger-move-prearm-smooth-status-f12-click-g13"])
    status_enabled = args in (
        ["--finger-move-prearm-status"],
        ["--finger-move-prearm-smooth-status"],
        ["--finger-move-prearm-smooth-status-f12"],
        ["--finger-move-prearm-smooth-status-f12-fingers"],
        ["--finger-move-prearm-smooth-status-f12-click-g13"])
    if prearm_enabled:
        print("[C16-G6.3B.4.5] EKSPERIMEN: cursor tetap OFF hingga "
              "3 pembacaan stabil selama >=200ms; batas warmup 1.8s.")
        print("[C16-G6.3B.4.5] Pergerakan mouse fisik saat warmup "
              "tidak dapat dibedakan dari drift sistem; gunakan F12 untuk STOP.")
    if smooth_enabled:
        print("[C16-G8] OPT-IN: filter adaptif bekerja pada preview saja; "
              "F12 dan batas kecepatan per frame tetap aktif.")
    if status_enabled:
        print("[C16-G10.1] Status LOCAL JSON saja; "
              "bukan izin kamera/cursor tambahan, tidak ada cloud.")
    if finger_overlay_enabled:
        print("[C16-G12] CVZone MIT: overlay 5 jari OBSERVASI SAJA; "
              "aturan cursor G11 tetap sama.")
        if not click_enabled:
            print("[C16-G12] Klik/scroll tetap OFF.")
    try:
        needed = (CLICK_APPROVAL if click_enabled else
                  EXTENDED_APPROVAL if extended_enabled else APPROVAL)
        approval = input(f"Ketik {needed} untuk satu sesi: ")
    except (KeyboardInterrupt, EOFError):
        print("[C16-G6.3B] Dibatalkan; camera=OFF; mouse=OFF.")
        return 1
    if approval != (CLICK_APPROVAL if click_enabled else
                    EXTENDED_APPROVAL if extended_enabled else APPROVAL):
        print("[C16-G6.3B] Dibatalkan; camera=OFF; mouse=OFF.")
        return 1

    status_observer = (
        LocalGestureStatusObserver(
            lambda payload: print("[C16-G10.1] " + payload, flush=True))
        if status_enabled else None)

    def one_session():
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        result = None
        try:
            if status_observer is not None:
                # This function is called INSIDE the acquired G7 lock.
                status_observer.begin(
                    consent_confirmed=True,
                    lease_valid=owner.allows(lease), lock_held=True)
            result = run_finger_session(
                control=owner, lease=lease, approved=True,
                prearm_enabled=prearm_enabled,
                smooth_enabled=smooth_enabled,
                status_observer=status_observer,
                extended_enabled=extended_enabled,
                finger_overlay_enabled=finger_overlay_enabled,
                click_enabled=click_enabled)
            return result
        finally:
            try:
                if status_observer is not None:
                    status_observer.stop(
                        result.reason if result is not None
                        else "operator_stop")
            finally:
                if owner.fail_closed() is NextStep.STOP_OLD:
                    owner.acknowledge_stopped(ControlMode.GESTURE)

    try:
        result = run_with_input_lock(one_session)
    except InputLockDenied:
        print("[C16-G7] blocked: desktop_input_busy_or_unavailable; "
              "camera=OFF; cursor_moves=0; cloud=OFF.")
        return 1
    except LocalStatusPublishError:
        print("[C16-G10.1] stopped: status_sink_unavailable; "
              "cursor/session cleanup requested.")
        return 1
    if status_observer is not None:
        try:
            # Only after BOTH camera cleanup (in run_finger_session)
            # and G7's cooperative OS lock release.
            status_observer.cleaned_up(released=True)
        except LocalStatusPublishError:
            print("[C16-G10.1] stopped: status_sink_unavailable.")
            return 1
    print(f"[C16-G6.3B] {result.status}: {result.reason}; "
          f"frames={result.frames}; cursor_moves={result.moves}; "
          f"detected_hand_frames={result.detected_hand_frames}; "
          f"open_hand_frames={result.open_hand_frames}; "
          f"unreliable_hand_frames={result.unreliable_hand_frames}; "
          f"no_hand_frames={result.no_hand_frames}; "
          f"clicks={result.clicks}; cloud=OFF.")
    return 0 if result.reason in (
        "user_stop", "window_closed", "session_limit", "move_limit",
        "frame_limit", "emergency_f12", "manual_pointer_takeover") else 1


if __name__ == "__main__":
    raise SystemExit(main())
