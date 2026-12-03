"""C16 G14: explicitly approved local full-desktop three-gesture trial.

FIST = four-way bounded wheel scroll, THUMB+INDEX = sustained LEFT hold,
PEACE = sustained RIGHT hold. OPEN PALM freezes the cursor and releases
held buttons. Other visible poses move-only. No hand freezes.
F12, real mouse takeover,
window close, ESC/Q, camera/lease errors and a 10-minute hard backup stop
the experiment; a held left button is released during ALL shutdown paths.
Never launched from companion cloud, status polling, chat, docks or startup.
"""
from __future__ import annotations

from dataclasses import dataclass
import contextlib
import importlib
import os
from pathlib import Path
import sys
import time
import threading
import queue

from satou.control.exclusive_modes_c16 import (
    ControlMode, ExclusiveControl, NextStep,
)
from satou.control.desktop_input_lock_g7 import (
    InputLockDenied, run_with_input_lock,
)
from satou.control.gesture_camera_g6_1 import (
    MODEL_RELATIVE, _model_ready, _hand_points,
)
from satou.control.gesture_finger_states_g12 import UNKNOWN
from satou.control.gesture_palm_deadzone_g141 import (
    classify_g14_fingers, draw_palm_deadzone, thumb_inside_palm,
)
from satou.control.gesture_finger_skeleton_g123 import FingerSkeletonPreview
from satou.control.gesture_prearm_stability_g6_3b44 import CursorPrearmStability
from satou.control.gesture_three_modes_g14 import (
    ThreeGestureGate, MAX_FRAMES, MAX_SESSION_MS, SPEEDS,
)
from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect
from satou.control.gesture_finger_move_gate_g6_3b import _require_gesture
from satou.control.gesture_windows_input_g14 import GestureWindowsCursor
from satou.control.gesture_mapping_profile_g193 import (
    MappingSnapshot, parse_mapping_snapshot,
)
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_preview_pacing_g194 import (
    PreviewPacer, FramePerformance, preview_is_minimized,
)
from satou.control.gesture_latest_frame_g196 import (
    LatestFrameCapture, FRAME_STALE_SECONDS, FRAME_STALL_SECONDS,
    FRAME_STARTUP_SECONDS,
)
from satou.control.gesture_tuning_g15 import (
    GestureTuning, parse_capri_args, CONSENT as CAPRI_APPROVAL,
    CONSENT_G20 as CAPRI_G20_APPROVAL,
)

APPROVAL = "IZINKAN KONTROL GESTUR DESKTOP G14.4"
WINDOW_TITLE = "CAPRI G14.4 - FULL DESKTOP - F12 STOP"
MAX_FAILED_READS = 3


class _StartupCancelled(Exception):
    """A cooperative Stop before frame processing / synthetic input."""


def _capri_phase(tuning: GestureTuning | None, phase: str) -> None:
    """Emit one fixed local-only progress token; no camera or private data."""
    if tuning is not None:
        print(f"[C16-G172] phase={phase}", flush=True)


def _abort_requested(stop_requested) -> None:
    if stop_requested is not None and stop_requested.is_set():
        raise _StartupCancelled()


def _capri_preload_dependencies(tuning: GestureTuning, *, importer=None):
    """Load native libraries only AFTER manual G15 consent and BEFORE the
    STOP-reader thread and desktop input lock exist.

    These imports never open a webcam or inject input. The G17.6 managed
    doctor confirmed this same ordering succeeds while Capri Voice runs.
    Only fixed phase markers may be emitted to WinForms; third-party Python
    stdout/stderr are suppressed to avoid blocking or corrupting the pipe.
    """
    if not isinstance(tuning, GestureTuning):
        raise ValueError("invalid_capri_tuning")
    load = importlib.import_module if importer is None else importer
    with open(os.devnull, "w", encoding="utf-8") as sink:
        _capri_phase(tuning, "preloading_opencv")
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            cv2 = load("cv2")
        _capri_phase(tuning, "opencv_preloaded")
        _capri_phase(tuning, "preloading_mediapipe")
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            mp = load("mediapipe")
        _capri_phase(tuning, "mediapipe_preloaded")
    return cv2, mp


@dataclass(frozen=True)
class G14Result:
    status: str
    reason: str
    frames: int = 0
    moves: int = 0
    left_clicks: int = 0
    right_clicks: int = 0
    drags: int = 0
    scrolls: int = 0


def run_g14(*, control, lease, approved: bool = False,
            speed: str = "fast", model_path: Path | None = None,
            cv2_module=None, mp_module=None, cursor_factory=None,
            clock=time.monotonic, tuning: GestureTuning | None = None,
            stop_requested=None,
            mapping: MappingSnapshot | None = None,
            dictation_acks=None) -> G14Result:
    _require_gesture(control, lease)
    if approved is not True:
        return G14Result("blocked", "explicit_approval_required")
    if type(speed) is not str or speed not in SPEEDS:
        return G14Result("blocked", "invalid_speed_profile")
    if tuning is not None and (
            not isinstance(tuning, GestureTuning) or tuning.speed != speed):
        return G14Result("blocked", "invalid_gesture_tuning")
    if mapping is not None and (
            not isinstance(mapping, MappingSnapshot) or tuning is None):
        return G14Result("blocked", "invalid_mapping_snapshot")
    if stop_requested is not None and stop_requested.is_set():
        return G14Result("stopped", "operator_stop")
    _capri_phase(tuning, "validating_model")
    model = Path.cwd() / MODEL_RELATIVE if model_path is None else model_path
    if not isinstance(model, Path) or not _model_ready(model):
        return G14Result("blocked", "model_missing_or_invalid")
    if stop_requested is not None and stop_requested.is_set():
        return G14Result("stopped", "operator_stop")
    _capri_phase(tuning, "loading_dependencies")
    try:
        # Each import may spend significant time in its own native DLLs
        # (especially on Windows). Never say "camera active" during import.
        # Stage markers contain no local paths, exception text or metadata.
        _abort_requested(stop_requested)
        _capri_phase(tuning, "importing_opencv")
        cv2 = cv2_module if cv2_module is not None else importlib.import_module("cv2")
        _abort_requested(stop_requested)
        _capri_phase(tuning, "opencv_ready")
        _capri_phase(tuning, "importing_mediapipe")
        mp = mp_module if mp_module is not None else importlib.import_module("mediapipe")
        _abort_requested(stop_requested)
        _capri_phase(tuning, "mediapipe_ready")
    except _StartupCancelled:
        return G14Result("stopped", "operator_stop")
    except (ImportError, ModuleNotFoundError, OSError):
        return G14Result("blocked", "dependencies_unavailable")

    # G19.4 explicit session configuration: 0 = manual until Stop/F12.
    # This NEVER weakens lease, camera failures, button release, takeover
    # or individual action safety limits.
    session_limit_ms = (
        MAX_SESSION_MS if tuning is None else
        None if tuning.session_minutes == 0 else
        tuning.session_minutes * 60_000)
    # G24.3: preview is presentation only. Hide/Off NEVER affects
    # camera capture, MediaPipe inference, mouse/keyboard or F12.
    preview_mode = (
        tuning.preview_mode if tuning is not None else "shown")
    if tuning is not None and not tuning.preview_enabled and preview_mode == "shown":
        preview_mode = "off"  # legacy G15 PreviewEnabled=False
    preview_enabled = preview_mode == "shown"
    from satou.control.gesture_preview_window_g243 import (
        PreviewWindow, valid_parent_pid,
    )
    # G24.4 renderer is PURELY a presentation path used on paint_due.
    # HIDE/OFF must not import/render any image styling work per frame.
    from satou.control.gesture_preview_themes_g244 import render_preview
    preview_window = (
        PreviewWindow(
            WINDOW_TITLE, preview_mode, tuning.preview_size,
            tuning.preview_position, tuning.preview_topmost,
            valid_parent_pid(os.environ.get("SATOU_GESTURE_CAPRI_PID", "")),
            theme=tuning.preview_theme)
        if tuning is not None else None)
    preview_attempted = False
    # Explicitly timed G15 sessions use the TIME limit, not the old
    # 120k-frame budget which could stop a 60min session early at high FPS.
    # Unmanaged historical G14 still retains its original hard cap.
    max_frames = MAX_FRAMES if tuning is None else None
    preview_pacer = PreviewPacer(enabled=preview_enabled)
    loop_metrics = FramePerformance()
    preview_minimized = False
    last_perf_report_ms = 0
    # G22.4: at most one sanitized rate-denial diagnostic per second.
    # No frame, coordinates, window title, files, cursor or user content.
    last_rate_denial_report_ms = -1000
    frames = 0
    cap = None
    capture_worker = None
    gate = None
    window_created = False
    preview_suspended = False
    reason = "frame_limit"
    # Fixed non-sensitive breadcrumbs for native app-switch failures.
    # No window names, HWNDs, cursor positions, frames or audio.
    runtime_stage = "preparing"
    skeleton = FingerSkeletonPreview()
    # G23.3k: ONLY an explicit per-launch, parent-allowlisted pose
    # enables fixed hold/release markers. No audio device in camera child.
    from satou.control.gesture_mic_pose_edges_g233k import (
        HoldToTalkPoseEdges, POSES,
    )
    chosen_mic_pose = (os.environ.get("SATOU_GESTURE_MIC_POSE", "")
                       if tuning is not None else "")
    mic_edges = (HoldToTalkPoseEdges(chosen_mic_pose)
                 if chosen_mic_pose in POSES else None)
    dual_mic = None
    dictation_pose = (os.environ.get("SATOU_GESTURE_DICTATION_POSE", "")
                      if tuning is not None and dictation_acks is not None else "")
    if dictation_pose:
        from satou.control.gesture_camera_dictation_cui import CameraDictationGate
        try:
            dual_mic = CameraDictationGate(chosen_mic_pose, dictation_pose,
                                          lambda line: print(line, flush=True))
        except ValueError:
            return G14Result("blocked", "invalid_dual_mic_poses")
        mic_edges = dual_mic
    last_mic_pose_report_ms = -2000
    last_gate_report_ms = -1500
    # G24.5b: display-only fixed vocabulary, no extra device operation.
    from satou.control.gesture_state_feedback_g245b import (
        StateFeedbackPulse, state_for_decision,
    )
    from satou.control.gesture_live_gate_pulse_g233w import mapping_mode
    state_feedback = StateFeedbackPulse()
    handoff_event_count = 0

    def report_handoff(cause: str) -> None:
        """Status-only: no permission, injection or control-flow changes."""
        nonlocal handoff_event_count
        if not cross_app_enabled:
            return
        from satou.control.gesture_handoff_diagnostics_g233z import (
            CAUSES, CLIP_STATES, handoff_pulse,
        )
        if cause not in CAUSES:
            return
        # A mocked or unavailable cursor has no authority to report a
        # confinement state. This call never moves/releases the pointer.
        clip = "unknown"
        reader = getattr(cursor, "clip_status", None)
        if callable(reader):
            try:
                value = reader()
                if type(value) is str and value in CLIP_STATES:
                    clip = value
            except (OSError, ValueError, TypeError, AttributeError):
                pass
        handoff_event_count = min(999999, handoff_event_count + 1)
        line = handoff_pulse(cause, clip, handoff_event_count)
        if line is not None:
            print(line, flush=True)

    try:
        _abort_requested(stop_requested)
        _capri_phase(tuning, "initializing_landmarker")
        runtime_stage = "landmarker"
        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=2)
        with mp.tasks.vision.HandLandmarker.create_from_options(options) as tracker:
            _require_gesture(control, lease)
            # The model can be slow to initialize on an actual Windows PC.
            # STOP during initialization must not open VideoCapture once
            # create_from_options eventually returns.
            _abort_requested(stop_requested)
            _capri_phase(tuning, "opening_camera")
            _abort_requested(stop_requested)
            backend = (getattr(cv2, "CAP_DSHOW", 0) if sys.platform == "win32"
                       else getattr(cv2, "CAP_ANY", 0))
            runtime_stage = "camera_open"
            cap = cv2.VideoCapture(0, backend)
            _abort_requested(stop_requested)
            if not cap.isOpened():
                reason = "camera_unavailable"
            else:
                if tuning is not None:
                    print("[C16-G15] camera_active", flush=True)
                cursor = (GestureWindowsCursor(
                    scroll_units=tuning.scroll_units if tuning else 240)
                    if cursor_factory is None else cursor_factory())
                bounds = cursor.bounds()
                if not isinstance(bounds, ScreenRect):
                    reason = "screen_unavailable"
                else:
                    _abort_requested(stop_requested)
                    _capri_phase(tuning, "prearm")
                    prearm = CursorPrearmStability(bounds)
                    start = clock()
                    last_camera_frame_at = start
                    last_ts = -1
                    failed = 0
                    # Cross-app continuation is opt-in via the existing
                    # human-approved Capri native Windows session only.
                    # Mocked/synthetic and legacy G14 sessions retain their
                    # historical physical-button and window-close stops.
                    cross_app_enabled = (
                        tuning is not None and sys.platform == "win32"
                        and cursor_factory is None and clock is time.monotonic)
                    # A second native pointer method is available only
                    # for an explicitly approved Capri desktop session.
                    # Normal SetCursorPos stays the first and only call
                    # on windows where it works.
                    # The module constructor is patched in older synthetic
                    # camera tests. isinstance(..., patched_constructor)
                    # raised TypeError and aborted the simulated camera.
                    # Check a fixed capability on the ACTUAL cursor type.
                    if (cross_app_enabled and
                            getattr(type(cursor),
                                    "native_move_fallback_capable",
                                    False) is True):
                        cursor.allow_restricted_move_fallback = True
                    external_mouse_handoff = False
                    current_foreground = (cursor.foreground_identity()
                        if cross_app_enabled and callable(
                            getattr(cursor, "foreground_identity", None))
                        else None)
                    neutral_rearm_after_handoff = False
                    neutral_rearm_since = None
                    # Only native, separately consented G15 Capri sessions
                    # use the single-slot reader. Mock sessions keep their
                    # exact historical synchronous camera contract.
                    # The reader owns ONLY camera.read, never mouse/MP/UI.
                    if (tuning is not None and sys.platform == "win32"
                            and cursor_factory is None
                            and clock is time.monotonic):
                        capture_worker = LatestFrameCapture(cap)
                        capture_worker.start()
                    runtime_stage = "owner_loop"
                    while max_frames is None or frames < max_frames:
                        _require_gesture(control, lease)
                        if stop_requested is not None and stop_requested.is_set():
                            reason = "operator_stop"
                            break
                        if cursor.f12_pressed():
                            reason = "emergency_f12"
                            break
                        if dual_mic is not None:
                            while True:
                                try:
                                    if dual_mic.acknowledge(dictation_acks.get_nowait()):
                                        # The matching owner receipt permits
                                        # rearm, never immediate mapped clicks.
                                        neutral_rearm_after_handoff = True
                                        neutral_rearm_since = None
                                except queue.Empty:
                                    break
                            if dual_mic.expired(max(0, int((clock() - start) * 1000))):
                                reason = "dictation_owner_timeout"
                                break
                        # A foreground change is a cross-application handoff,
                        # not permission to quit the camera or inject clicks.
                        # Never log an HWND, window title or process metadata.
                        if (cross_app_enabled and callable(
                                getattr(cursor, "foreground_identity", None))):
                            foreground = cursor.foreground_identity()
                            from satou.control.gesture_focus_observer_g233r import (
                                foreground_changed,
                            )
                            if foreground_changed(current_foreground, foreground):
                                # Focus changes can be CAUSED by an
                                # authorized gesture click, Alt+Tab or
                                # normal window UI. They must NOT reset
                                # a healthy armed cursor. Only actual
                                # physical takeover / pointer displacement
                                # requires an explicit neutral rearm.
                                print("[C16-G23O] app_focus_changed",
                                      flush=True)
                            if foreground is not None:
                                current_foreground = foreground
                        if cursor.buttons_pressed():
                            if not cross_app_enabled:
                                reason = "mouse_button_held"
                                break
                            if (session_limit_ms is not None and
                                    (clock() - start) * 1000 >=
                                    session_limit_ms):
                                reason = "session_limit"
                                break
                            # G23.3o: a physical mouse press used to change
                            # apps is a temporary user takeover, NOT camera
                            # session revocation. No gesture OS actions while
                            # the button is down; F12/STOP remain immediate.
                            if gate is not None and not gate._release():
                                reason = "drag_release_failed"
                                break
                            if mic_edges is not None:
                                if mic_edges.abort() == "cancel":
                                    print("[C16-G23MIC] cancel", flush=True)
                            if not external_mouse_handoff:
                                report_handoff("physical_button")
                                print("[C16-G23O] external_mouse_pause",
                                      flush=True)
                            external_mouse_handoff = True
                            time.sleep(0.015)
                            continue
                        now = clock()
                        if external_mouse_handoff:
                            ts_resume = max(0, int((now - start)*1000))
                            if gate is None:
                                prearm = CursorPrearmStability(bounds)
                            elif not gate.resume_after_external_pointer(
                                    ts_resume):
                                # A new physical click can begin between the
                                # outer-loop button sample and the rebase.
                                # Wait for release, never treat this as a
                                # camera/session STOP or inject OS inputs.
                                if (cross_app_enabled and
                                        not cursor.f12_pressed() and
                                        cursor.buttons_pressed()):
                                    time.sleep(0.015)
                                    continue
                                reason = "pointer_rearm_failed"
                                break
                            external_mouse_handoff = False
                            neutral_rearm_after_handoff = True
                            neutral_rearm_since = None
                            print("[C16-G23O] external_mouse_rearmed",
                                  flush=True)
                        if now < start:
                            reason = "clock_invalid"
                            break
                        if (session_limit_ms is not None and
                                (now - start) * 1000 >= session_limit_ms):
                            reason = "session_limit"
                            break
                        if capture_worker is None:
                            # Legacy and mocked session behavior unchanged.
                            read_start = time.perf_counter()
                            ok, frame = cap.read()
                            read_ms = max(
                                0.0, (time.perf_counter() - read_start) * 1000)
                        else:
                            # Wait at most 20ms: F12/Stop/takeover and
                            # camera stall are still checked on the OWNER
                            # thread, not inside the capture worker.
                            sample = capture_worker.take(0.02)
                            now = clock()
                            if sample is None:
                                if capture_worker.failed:
                                    # Some Windows DirectShow drivers reject
                                    # reads from a different thread. A
                                    # fallback is permitted ONLY before
                                    # the gate is armed (no OS input yet).
                                    # Never switch capture modes mid-hold.
                                    if gate is None and capture_worker.stop():
                                        capture_worker = None
                                        continue
                                    reason = "camera_read_failed"
                                    break
                                if (now - last_camera_frame_at >=
                                        (FRAME_STARTUP_SECONDS if frames == 0
                                         else FRAME_STALL_SECONDS)):
                                    reason = "camera_frame_stalled"
                                    break
                                continue
                            # Never perform desktop actions from an old
                            # frame after UI or inference was delayed.
                            # Newer samples can overwrite this one.
                            if (now - sample.captured_at >
                                    FRAME_STALE_SECONDS):
                                if (now - last_camera_frame_at >=
                                        (FRAME_STARTUP_SECONDS if frames == 0
                                         else FRAME_STALL_SECONDS)):
                                    reason = "camera_frame_stalled"
                                    break
                                continue
                            if (session_limit_ms is not None and
                                    (now - start) * 1000 >= session_limit_ms):
                                reason = "session_limit"
                                break
                            if cursor.f12_pressed():
                                reason = "emergency_f12"
                                break
                            ok, frame = True, sample.image
                            read_ms = sample.read_ms
                        if not ok or frame is None:
                            failed += 1
                            if failed >= MAX_FAILED_READS:
                                reason = "camera_read_failed"
                                break
                            continue
                        failed = 0
                        last_camera_frame_at = now
                        ts = int((now - start) * 1000)
                        if ts <= last_ts:
                            ts = last_ts + 1
                        last_ts = ts
                        flipped = cv2.flip(frame, 1)
                        frames += 1
                        state = "prearm"
                        pose_label = "NEUTRAL"
                        hand = None
                        hands = []
                        pattern = UNKNOWN
                        infer_start = time.perf_counter()
                        infer_ms = 0.0
                        runtime_stage = "prearm" if gate is None else "inference"
                        if gate is None:
                            ob = prearm.observe(
                                cursor.position(), ts,
                                f12=cursor.f12_pressed(),
                                buttons_held=cursor.buttons_pressed())
                            if ob.state == "stopped":
                                if (cross_app_enabled and ob.reason in (
                                        "startup_unstable",
                                        "manual_pointer_takeover")):
                                    # A native Settings click/mouse movement
                                    # BEFORE first camera input arms must not
                                    # kill the already consented session.
                                    # Restart stability without issuing OS
                                    # input. Emergency/invalid positions
                                    # retain their original fail-closed stop.
                                    prearm = CursorPrearmStability(bounds)
                                    continue
                                reason = ob.reason
                                break
                            if ob.state == "ready":
                                # Center ONCE only after manual G14.4 consent,
                                # camera startup and stable non-physical
                                # pointer prearm. Do not center during scroll,
                                # after mouse takeover, or during a held key.
                                _require_gesture(control, lease)
                                if cursor.f12_pressed():
                                    reason = "emergency_f12"
                                    break
                                if cursor.buttons_pressed():
                                    if not cross_app_enabled:
                                        reason = "mouse_button_held"
                                        break
                                    prearm = CursorPrearmStability(bounds)
                                    external_mouse_handoff = True
                                    continue
                                if cursor.position() != ob.origin:
                                    if cross_app_enabled:
                                        prearm = CursorPrearmStability(bounds)
                                        continue
                                    reason = "manual_pointer_takeover"
                                    break
                                center_method = getattr(
                                    cursor, "primary_screen_center", None)
                                center = (center_method() if callable(center_method)
                                          else (bounds.left + bounds.width // 2,
                                                bounds.top + bounds.height // 2))
                                if (not isinstance(center, tuple)
                                        or len(center) != 2
                                        or any(type(v) is not int for v in center)
                                        or not (bounds.left <= center[0] <
                                                bounds.left + bounds.width)
                                        or not (bounds.top <= center[1] <
                                                bounds.top + bounds.height)):
                                    reason = "invalid_screen_center"
                                    break
                                if cursor.position() != ob.origin:
                                    if cross_app_enabled:
                                        prearm = CursorPrearmStability(bounds)
                                        continue
                                    reason = "manual_pointer_takeover"
                                    break
                                if stop_requested is not None and stop_requested.is_set():
                                    reason = "operator_stop"
                                    break
                                if not cursor.move(*center):
                                    reason = "cursor_center_failed"
                                    break
                                # A display/driver refusing SetCursorPos must
                                # fail closed, not create a gate whose expected
                                # position does not match the actual pointer.
                                if cursor.position() != center:
                                    reason = "cursor_center_unconfirmed"
                                    break
                                gate = (MappedGestureGate(
                                    bounds, cursor, speed=speed,
                                    tuning=tuning, mapping=mapping,
                                    session_limit_ms=session_limit_ms)
                                    if mapping is not None else ThreeGestureGate(
                                        bounds, cursor, speed=speed,
                                        tuning=tuning,
                                        session_limit_ms=session_limit_ms))
                                # Native Capri only: retain ownership of
                                # the camera and session when external app
                                # input races with the mapped gate's checks.
                                gate.external_handoff_enabled = cross_app_enabled
                                if tuning is not None:
                                    print("[C16-G15] input_armed", flush=True)
                                    if mapping is not None:
                                        print("[C16-G224] ACTIVE_RATE "
                                              + gate.active_rate_profile(),
                                              flush=True)
                                state = "centered_neutral_to_arm"
                        else:
                            rgb = cv2.cvtColor(flipped, cv2.COLOR_BGR2RGB)
                            image = mp.Image(
                                image_format=mp.ImageFormat.SRGB, data=rgb)
                            hands = _hand_points(
                                tracker.detect_for_video(image, ts))
                            if len(hands) == 1:
                                hand = hands[0]
                                pattern = classify_g14_fingers(
                                    hand,
                                    tuning.thumb_deadzone_percent
                                    if tuning else 100,
                                    tuning.thumb_deadzone_height_percent
                                    if tuning else 100)
                            else:
                                hand = None
                            from satou.control.gesture_pose_catalog_g18 import (
                                recognize_pose,
                            )
                            exact_mic_pose = recognize_pose(hand, pattern)
                            raw_mic_pose = exact_mic_pose
                            tuned_mic_pose = exact_mic_pose
                            if mic_edges is not None and hand is not None:
                                from satou.control.gesture_finger_states_g12 import (
                                    classify_fingers,
                                )
                                from satou.control.gesture_mic_pose_match_g233n import (
                                    resolve_mic_pose,
                                )
                                raw_pattern = classify_fingers(hand)
                                raw_mic_pose = recognize_pose(
                                    hand, raw_pattern)
                                exact_mic_pose = resolve_mic_pose(
                                    chosen_mic_pose, exact_mic_pose,
                                    raw_mic_pose)
                                if (chosen_mic_pose == "shaka" and
                                        exact_mic_pose != "shaka"):
                                    from satou.control.gesture_mic_pose_match_g233n import (
                                        strong_shaka_thumb_geometry,
                                    )
                                    if strong_shaka_thumb_geometry(
                                            hand, raw_pattern):
                                        exact_mic_pose = "shaka"
                            if dual_mic is not None:
                                # Exact single-finger raw evidence; ambiguous
                                # classifications cannot trigger another mic.
                                exact_mic_pose = (raw_mic_pose if
                                    hand is not None and raw_mic_pose in dual_mic.reserved and
                                    resolve_mic_pose(raw_mic_pose, tuned_mic_pose, raw_mic_pose) == raw_mic_pose
                                    else tuned_mic_pose if tuned_mic_pose == raw_mic_pose
                                    else "neutral_none")
                            # Fullscreen apps can legitimately warp the OS
                            # cursor on foreground takeover. Never treat an
                            # invalid native reading as permission to rebase.
                            # A confirmed displacement uses the same safe
                            # one-time rearm path as physical mouse handoff.
                            if (cross_app_enabled and
                                    gate._input_safe() == "manual_pointer_takeover"):
                                if mic_edges is not None:
                                    if mic_edges.abort() == "cancel":
                                        print("[C16-G23MIC] cancel", flush=True)
                                if not gate.resume_after_external_pointer(ts):
                                    reason = "pointer_rearm_failed"
                                    break
                                neutral_rearm_after_handoff = True
                                neutral_rearm_since = None
                                report_handoff("physical_displacement")
                                print("[C16-G23O] pointer_takeover_pause",
                                      flush=True)
                            # After physical mouse handoff require an
                            # explicit 150ms open-palm neutral before gesture
                            # may move/click/scroll or re-open microphone.
                            if neutral_rearm_after_handoff:
                                if exact_mic_pose == "open_palm":
                                    if neutral_rearm_since is None:
                                        neutral_rearm_since = ts
                                    elif ts - neutral_rearm_since >= 150:
                                        neutral_rearm_after_handoff = False
                                        neutral_rearm_since = None
                                        print("[C16-G23O] neutral_rearmed",
                                              flush=True)
                                else:
                                    neutral_rearm_since = None
                            # A selected Mic pose must never ALSO move the
                            # pointer or fire mapped mouse/scroll actions.
                            # Give the existing G14 gate a safe no-hand
                            # frame (release/freeze), while the separate
                            # mic edge detector sees only exact finger pose.
                            mic_is_selected = (mic_edges is not None and
                                               exact_mic_pose == chosen_mic_pose)
                            if dual_mic is not None:
                                mic_is_selected = (dual_mic.freeze or
                                    exact_mic_pose in dual_mic.reserved or
                                    raw_mic_pose in dual_mic.reserved or
                                    tuned_mic_pose in dual_mic.reserved)
                            # Open Palm is a protected no-action pose and
                            # MUST reach the mapping gate to establish its
                            # own 150ms rearm. Passing UNKNOWN here leaves
                            # the cursor permanently unarmed after a switch.
                            from satou.control.gesture_handoff_gate_g233p import (
                                allow_gate_pose_during_handoff,
                            )
                            safe_pause = not allow_gate_pose_during_handoff(
                                exact_mic_pose, mic_selected=mic_is_selected,
                                rearm_pending=neutral_rearm_after_handoff)
                            # Physical click may begin during frame inference
                            # after the outer loop's earlier button check.
                            # Never inject or terminate on that frame:
                            # defer until the next owner-loop handoff.
                            if cross_app_enabled and cursor.buttons_pressed():
                                if mic_edges is not None and mic_edges.abort() == "cancel":
                                    print("[C16-G23MIC] cancel", flush=True)
                                if not gate._release():
                                    reason = "drag_release_failed"
                                    break
                                report_handoff("button_race")
                                external_mouse_handoff = True
                                neutral_rearm_after_handoff = True
                                neutral_rearm_since = None
                                continue
                            runtime_stage = "input_gate"
                            decision = gate.tick(
                                None if safe_pause else hand,
                                UNKNOWN if safe_pause else pattern, ts,
                                control=control, lease=lease)
                            infer_ms = max(
                                0.0, (time.perf_counter() - infer_start) * 1000)
                            state = decision.reason
                            pose_label = decision.pose
                            # G24.5b: state feedback is COSMETIC and
                            # measured from the real mapped gate decision.
                            # Even HIDE/OFF camera preview still emits it;
                            # no coordinates, raw images or app identity.
                            if mapping is not None and cross_app_enabled:
                                handoff_pending = (
                                    neutral_rearm_after_handoff and safe_pause)
                                feedback_mode = mapping_mode(
                                    mapping,
                                    exact_mic_pose if handoff_pending
                                    else pose_label)
                                cue = state_for_decision(
                                    state, feedback_mode,
                                    handoff=handoff_pending)
                                feedback_line = state_feedback.update(cue, ts)
                                if feedback_line is not None:
                                    print(feedback_line, flush=True)
                            # G24.2: fixed status-only keyboard acknowledgement.
                            # SendInput submission is NOT proof that the
                            # foreground application responded to a shortcut.
                            if (decision.state == "triggered" and
                                    state in (
                                        "mapped_keyboard_slot_1",
                                        "mapped_keyboard_slot_2",
                                        "mapped_keyboard_slot_3",
                                        "mapped_keyboard_slot_4",
                                        "mapped_keyboard_slot_5")):
                                print("[C16-G24K] slot=" + state[-1] +
                                      " result=submitted", flush=True)
                            # G23.3w: one sampled, fixed local policy
                            # decision. ACTIVE does not imply that a pose
                            # is mapped, armed, or accepted by Windows.
                            # Never include cursor coordinates, frames,
                            # window identities or raw stdout.
                            if (cross_app_enabled and
                                    ts - last_gate_report_ms >= 1500):
                                from satou.control.gesture_live_gate_pulse_g233w import (
                                    gate_pulse,
                                )
                                print(gate_pulse(
                                    pose_label, decision.reason,
                                    decision.state, gate.ready,
                                    neutral_rearm_after_handoff,
                                    gate.moves, mapping,
                                    observed_pose=exact_mic_pose,
                                    handoff_suppressed=(
                                        neutral_rearm_after_handoff and
                                        safe_pause)), flush=True)
                                last_gate_report_ms = ts
                            if mic_edges is not None:
                                # Report only bounded pose names, no landmarks
                                # or images, at most once every 2 seconds.
                                if dual_mic is None and ts - last_mic_pose_report_ms >= 2000:
                                    print("[C16-G23MIC] pose selected=" +
                                          chosen_mic_pose + " observed=" +
                                          exact_mic_pose, flush=True)
                                    last_mic_pose_report_ms = ts
                                # Fixed owner-parent status tokens only, never
                                # raw landmarks, microphone or camera frames.
                                # Exact pose is classified separately from
                                # the safe pause/release input gate above.
                                edge = mic_edges.observe(
                                    ("neutral_none" if neutral_rearm_after_handoff
                                     else exact_mic_pose), ts,
                                    buttons_held=cursor.buttons_pressed())
                                if edge is not None:
                                    print("[C16-G23MIC] " + edge, flush=True)
                            if (mapping is not None and state in (
                                    "mapped_action_rate_limit",
                                    "mapped_drag_rate_limit",
                                    "mapped_scroll_rate_limit") and
                                    ts - last_rate_denial_report_ms >= 1000):
                                print("[C16-G224] TRUE_RATE_DENIAL "
                                      + state + " "
                                      + gate.live_rate_summary(ts),
                                      flush=True)
                                last_rate_denial_report_ms = ts
                            if decision.reason in (
                                    "cursor_output_blocked",
                                    "cursor_output_constrained"):
                                # SetCursorPos can fail OR report success
                                # while the foreground app clips/repositions
                                # the cursor. Both mean an OS input refusal,
                                # NOT revocation of camera consent. No mouse
                                # injection on this frame or silent retry.
                                if (mic_edges is not None and
                                        mic_edges.abort() == "cancel"):
                                    print("[C16-G23MIC] cancel", flush=True)
                                external_mouse_handoff = True
                                neutral_rearm_after_handoff = True
                                neutral_rearm_since = None
                                report_handoff(
                                    "output_constrained"
                                    if decision.reason ==
                                    "cursor_output_constrained"
                                    else "move_denied")
                                print(("[C16-G23V] cursor_output_constrained"
                                       if decision.reason ==
                                       "cursor_output_constrained"
                                       else "[C16-G23T] cursor_output_blocked"),
                                      flush=True)
                                continue
                            if decision.reason == "external_pointer_handoff":
                                # Gate released its synthetic holds and
                                # explicitly returned PAUSED, not STOPPED.
                                # Wait for mouse release, then read new cursor
                                # origin and the required neutral Open Palm.
                                external_mouse_handoff = True
                                neutral_rearm_after_handoff = True
                                neutral_rearm_since = None
                                if mic_edges is not None and mic_edges.abort() == "cancel":
                                    print("[C16-G23MIC] cancel", flush=True)
                                report_handoff("gate_handoff")
                                print("[C16-G23O] external_mouse_pause", flush=True)
                                continue
                            if decision.state == "stopped":
                                reason = decision.reason
                                break
                        runtime_stage = "preview"
                        # HIDE creates an allocated (SW_HIDE) preview HWND
                        # exactly once, without imshow/redraw/event pump.
                        # OFF never creates it. Both keep inference active.
                        if (preview_mode == "hidden" and
                                preview_window is not None and
                                not preview_attempted):
                            preview_attempted = True
                            window_created = preview_window.prepare(cv2)
                            preview_suspended = True
                            if not window_created and cross_app_enabled:
                                print("[C16-G243] preview_hidden_fallback_off",
                                      flush=True)
                        # Minimized OpenCV windows are UI only. Gesture
                        # detection/input never depend on preview visibility.
                        # On Windows, IsIconic checks only our owned title.
                        paint_due = (not preview_suspended and
                                     preview_pacer.should_draw(
                                         ts, minimized=preview_minimized))
                        if (preview_enabled and window_created and
                                not preview_suspended and
                                (paint_due or preview_pacer.should_probe(ts))):
                            preview_minimized = preview_is_minimized(WINDOW_TITLE)
                            if (not preview_minimized and
                                    hasattr(cv2, "getWindowProperty")):
                                try:
                                    preview_visibility = cv2.getWindowProperty(
                                        WINDOW_TITLE, cv2.WND_PROP_VISIBLE)
                                except Exception:
                                    if not cross_app_enabled:
                                        raise
                                    preview_visibility = -1
                                if preview_visibility < 1:
                                    # Fullscreen may hide or destroy the
                                    # preview HWND without closing camera.
                                    # Do not re-open it over another app.
                                    if cross_app_enabled:
                                        preview_minimized = True
                                        preview_suspended = True
                                        print("[C16-G23O] preview_hidden",
                                              flush=True)
                                    else:
                                        reason = "window_closed"
                                        break
                        ui_start = time.perf_counter()
                        if paint_due and not preview_minimized:
                            if gate is not None:
                                skeleton.draw(cv2, flipped, hands, pattern)
                                if hand is not None:
                                    draw_palm_deadzone(
                                        cv2, flipped, hand,
                                        tuning.thumb_deadzone_percent
                                        if tuning else 100,
                                        tuning.thumb_deadzone_height_percent
                                        if tuning else 100)
                            # G24.4: keep the skeleton/deadzone overlay
                            # on the LOCAL frame, but replace the obsolete
                            # 15-line raw diagnostics with either Night City
                            # or Modern Black themed HUD. HIDE/OFF never
                            # enters this branch or allocates a HUD canvas.
                            active_action = "cursor"
                            if mapping is not None:
                                active_rule = mapping.for_pose(pose_label)
                                active_action = (
                                    active_rule.action if (
                                        active_rule is not None and
                                        active_rule.enabled) else "disabled")
                            elif gate is not None:
                                active_action = gate.hold_button or "cursor"
                            rate_summary = (
                                gate.live_rate_summary(ts)
                                if gate is not None and mapping is not None
                                else "")
                            live_hint = (
                                gate.action_hint(state, ts)
                                if gate is not None and mapping is not None
                                else "OPEN PALM RELEASE / REARM")
                            try:
                                if preview_window is not None and not preview_attempted:
                                    preview_attempted = True
                                    if not preview_window.prepare(cv2):
                                        preview_suspended = True
                                        if cross_app_enabled:
                                            print("[C16-G23O] preview_hidden",
                                                  flush=True)
                                if not preview_suspended:
                                    if tuning is not None:
                                        preview_frame = render_preview(
                                            cv2, flipped,
                                            theme=tuning.preview_theme,
                                            size=tuning.preview_size,
                                            pose=pose_label,
                                            state=state,
                                            action=active_action,
                                            mapping_active=mapping is not None,
                                            cursor_landmark=(
                                                gate.cursor_landmark
                                                if gate is not None else
                                                tuning.cursor_landmark),
                                            moves=gate.moves if gate else 0,
                                            left_clicks=(
                                                gate.left_clicks if gate else 0),
                                            right_clicks=(
                                                gate.right_clicks if gate else 0),
                                            scrolls=gate.scrolls if gate else 0,
                                            rate=rate_summary,
                                            hint=live_hint)
                                    else:
                                        # Historical direct G14 runs retain
                                        # the raw diagnostic preview path.
                                        preview_frame = flipped
                                        cv2.putText(
                                            preview_frame,
                                            "G14.4 DESKTOP | F12 STOP",
                                            (12, 28), cv2.FONT_HERSHEY_SIMPLEX,
                                            .55, (0, 255, 255), 2)
                                    if preview_window is not None:
                                        preview_frame = (
                                            preview_window.draw_hover_controls(
                                                cv2, preview_frame))
                                    cv2.imshow(WINDOW_TITLE, preview_frame)
                                    window_created = True
                                    if preview_window is not None:
                                        # Does not move or promote avatar HWND;
                                        # parents are read only and never logged.
                                        preview_window.ensure_layout(ts)
                            except Exception:
                                if not cross_app_enabled:
                                    raise
                                preview_suspended = True
                                preview_minimized = True
                                print("[C16-G23O] preview_hidden",
                                      flush=True)
                        if (preview_enabled and window_created and
                                not preview_suspended and
                                preview_pacer.should_pump(
                                    ts, minimized=preview_minimized)):
                            try:
                                key = cv2.waitKey(1) & 0xFF
                            except Exception:
                                if not cross_app_enabled:
                                    raise
                                preview_suspended = True
                                preview_minimized = True
                                print("[C16-G23O] preview_hidden",
                                      flush=True)
                                key = -1
                            if key in (27, ord("q"), ord("Q")):
                                reason = "user_stop"
                                break
                            # Mouse callback only queues a button intent.
                            # Dispatch on this owner thread, then CLOSE
                            # follows the same F12/window-stop release.
                            if (preview_window is not None and
                                    preview_window.apply_hover_action()):
                                reason = "window_closed"
                                break
                        runtime_stage = "owner_loop"
                        ui_ms = max(
                            0.0, (time.perf_counter() - ui_start) * 1000)
                        loop_metrics.record(
                            ts, infer_ms, ui_ms, read_ms,
                            dropped_frames=(capture_worker.dropped
                                            if capture_worker else None))
                        if tuning is not None and (
                                ts - last_perf_report_ms >= 10_000):
                            last_perf_report_ms = ts
                            mode = ("hidden" if preview_mode == "hidden"
                                    else "off" if preview_mode == "off"
                                    else "hidden" if preview_suspended
                                    else "minimized" if preview_minimized
                                    else "shown")
                            # Numbers & a fixed enum only; never frame/pose,
                            # cursor coordinates, paths or user content.
                            print("[C16-G194] perf " +
                                  loop_metrics.status(mode), flush=True)
    except _StartupCancelled:
        reason = "operator_stop"
    except PermissionError:
        reason = "lease_revoked"
    except KeyboardInterrupt:
        reason = "console_interrupt"
    except Exception as exc:
        # Never log exception messages, user filenames or application data.
        if tuning is not None:
            from satou.control.gesture_failure_breadcrumb_g233s import (
                failure_breadcrumb,
            )
            print(failure_breadcrumb(runtime_stage, exc), flush=True)
        reason = "session_runtime_failed"
    finally:
        if mic_edges is not None and mic_edges.abort() == "cancel":
            print("[C16-G23MIC] cancel", flush=True)
        if gate is not None:
            # Bounded UP-only recovery (at most three attempts), even after
            # F12, camera failure or manual takeover. Never retry DOWN.
            released = False
            for _ in range(3):
                if gate.stop() is True:
                    released = True
                    break
            if not released:
                reason = "drag_release_failed"
        skeleton.reset()
        camera_joined = (capture_worker.stop()
                         if capture_worker is not None else True)
        if cap is not None and camera_joined:
            try:
                cap.release()
            except Exception:
                reason = "camera_release_failed"
        elif not camera_joined:
            # Avoid calling cap.release() concurrently with a stuck
            # native read(). A daemon reader cannot keep the separately
            # consented gesture subprocess alive after main exits.
            reason = "camera_worker_join_timeout"
        if window_created:
            try:
                cv2.destroyWindow(WINDOW_TITLE)
            except Exception:
                reason = "preview_cleanup_failed"

    if gate is not None:
        # G17: operator-visible, fixed-field diagnostics only. No raw frame,
        # landmark, cursor coordinates, window names, timestamps or paths.
        # Existing Capri UI may display these counters on the OFF status.
        print(
            "[C16-G17] input_audit "
            f"move_denied={getattr(gate, 'move_denied', 0)} "
            f"readback_mismatch={getattr(gate, 'move_readback_mismatch', 0)} "
            f"os_adjusted={getattr(gate, 'move_os_adjusted', 0)} "
            f"takeover={getattr(gate, 'takeover_detected', 0)} "
            f"scroll_attempted={getattr(gate, 'scroll_attempted', 0)} "
            f"scroll_denied={getattr(gate, 'scroll_denied', 0)}",
            flush=True)

    return G14Result(
        "stopped", reason, frames,
        0 if gate is None else gate.moves,
        0 if gate is None else gate.left_clicks,
        0 if gate is None else gate.right_clicks,
        0 if gate is None else gate.drags,
        0 if gate is None else gate.scrolls)


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    profiles = {
        ("--three-gesture-fast",): "fast",
        ("--three-gesture-balanced",): "balanced",
    }
    # Explicit opt-in suffix is only accepted after Capri's exact G15
    # positional tuning. No user-supplied path and no mid-session reload.
    raw_args = args
    mapping = None
    capri_mode = bool(args and args[0] in
                      ("--capri-gesture-g15", "--capri-gesture-g20"))
    if (capri_mode and len(args) in (
            12, 13, 14, 15, 16, 17, 20, 21, 23, 27, 28)
            and args[-2] == "--mapping-g193"):
        raw_args = args[:-2]
        # A mapping snapshot can never authorize microphone operation.
        # The standalone G23 pose detector is owned by Gesture Control.
        mapping = parse_mapping_snapshot(args[-1])
        if mapping is None:
            print("[C16-G193] invalid mapping snapshot; camera=OFF; input=OFF.")
            return 2
    tuning = parse_capri_args(raw_args) if capri_mode else None
    if capri_mode and tuning is None:
        print("[C16-G15] invalid UI settings; camera=OFF; mouse=OFF.")
        return 2
    speed = tuning.speed if tuning else profiles.get(tuple(args))
    if speed is None:
        print("Usage: python -m satou.control.gesture_runtime_g14 "
              "[--three-gesture-fast | --three-gesture-balanced]")
        print("[C16-G14] Camera=OFF; desktop input=OFF.")
        return 2
    print("[C16-G14] PERINGATAN: aksi NYATA terhadap Windows.")
    if tuning is not None:
        duration = ("manual_stop" if tuning.session_minutes == 0 else
                    str(tuning.session_minutes) + "min")
        preview = ("off" if (tuning.preview_mode == "shown" and
                             not tuning.preview_enabled)
                   else tuning.preview_mode)
        print(f"[C16-G194] session duration={duration} preview={preview} "
              "F12=STOP camera_failure=STOP cloud=OFF", flush=True)
    if mapping is not None:
        print("[C16-G193] Opt-in mapping mouse/scroll: profile snapshot "
              "locked to this session; F12/STOP releases mouse; "
              "keyboard=approved_presets; mic=BLOCKED; "
              "nav=foreground-allowlisted; cloud=OFF.",
              flush=True)
    if mapping is None:
        print("[C16-G14.4] FIST=SCROLL atas/bawah/kiri/kanan, "
              "cursor tetap diam.")
        print("[C16-G14.4] Scroll lebih mudah dipicu, 2 wheel notch/tick; "
              "horizontal tergantung aplikasi.")
        print("[C16-G14.4] JEMPOL+TELUNJUK=HOLD KIRI; PEACE=HOLD KANAN.")
        print("[C16-G14.4] TELAPAK TERBUKA=cursor diam, release mouse hold.")
        print("[C16-G14.4] Pose lain=CURSOR ONLY; tangan hilang=freeze.")
    else:
        print("[C16-G193] Pose/aksi mengikuti snapshot G19.3, "
              "bukan mapping G15 lama.")
        print("[C16-G193] OPEN PALM=release; nonaction/no-hand=freeze; "
              "Trigger sekali dan Hold berbatas. F12/STOP=release.")
    print("[C16-G14.4] Slow pointer subpixel accumulator, jitter filter.")
    print("[C16-G14.4] Saat kamera siap dan prearm stabil, "
          "cursor ke tengah layar utama SEKALI; scroll tidak memindah cursor.")
    print("[C16-G14.4] Neutral gesture ready=150ms; "
          "F12/ESC/Q/manual takeover=STOP.")
    if mapping is None:
        print("[C16-G14.4] Scroll maksimal 100 command, interval >=85ms.")
    else:
        print("[C16-G224] Live scroll cap dan window mengikuti "
              "Gesture Control; nilai ACTIVE_RATE muncul setelah izin.", flush=True)
    print("[C16-G14.4] Hold maksimum 15 detik; cloud OFF.")
    print("[C16-G14] Hindari Explorer/file penting saat uji pertama.")
    required = (CAPRI_G20_APPROVAL if capri_mode and
                args[0] == "--capri-gesture-g20" else
                CAPRI_APPROVAL if tuning else APPROVAL)
    if tuning:
        print("[C16-G15] Kontrol dari Capri; kamera tidak otomatis aktif. "
              "Tombol STOP Capri atau F12 menghentikan sesi.", flush=True)
    _capri_phase(tuning, "awaiting_consent")
    try:
        if tuning is not None:
            # With redirected stdout, Python input(prompt) prints no line
            # ending; always print a separate line before reading the
            # local, bounded per-session approval from Capri's stdin.
            if args[0] == "--capri-gesture-g20":
                # G20.2: user clicked Mulai on the trusted local GUI.
                # This is an INTERNAL C#->Python protocol token, not a
                # second human text field. Python validates it BEFORE any
                # native camera imports, locks or desktop input.
                print("[C16-G202] Menunggu konfirmasi tombol Mulai "
                      "dari Capri; camera=OFF; input=OFF.", flush=True)
            else:
                print(f"Ketik {required} untuk SATU sesi: ", flush=True)
            answer = input()
        else:
            answer = input(f"Ketik {required} untuk SATU sesi: ")
    except (EOFError, KeyboardInterrupt):
        print("[C16-G14] Dibatalkan; camera=OFF; input=OFF.")
        return 1
    if answer != required:
        print("[C16-G14] Izin salah; camera=OFF; input=OFF.")
        return 1

    preloaded = (None, None)
    if tuning is not None:
        # Consent is checked BEFORE native loading. No desktop input lock,
        # webcam or STOP-reader thread is active during this preload.
        _capri_phase(tuning, "consent_accepted")
        try:
            preloaded = _capri_preload_dependencies(tuning)
        except Exception:
            # Never log raw native DLL errors, local paths or private data.
            _capri_phase(tuning, "preload_failed")
            print("[C16-G178] blocked: dependency_preload_failed; "
                  "camera=OFF; input=OFF.", flush=True)
            # This fixed G14 stop line is recognized by the existing
            # WinForms OFF-reason parser; no private stderr is forwarded.
            print("[C16-G14] stopped: dependency_preload_failed; "
                  "frames=0; camera=OFF; input=OFF; cloud=OFF.", flush=True)
            return 1
        _capri_phase(tuning, "dependencies_preloaded")

    stop_event = threading.Event() if tuning else None
    dictation_acks = queue.Queue(maxsize=8) if tuning else None
    if stop_event is not None:
        # Private redirected pipe. An EOF (Capri exit) requests the same
        # graceful cleanup as the explicit Stop button.
        def _listen_for_capri_stop():
            try:
                for line in sys.stdin:
                    command = line.strip()
                    if command == "STOP GESTURE G15":
                        stop_event.set()
                        return
                    if command.startswith("CUI DICTATION DONE ") and dictation_acks is not None:
                        suffix = command[len("CUI DICTATION DONE "):]
                        if suffix.isascii() and suffix.isdecimal() and 1 <= len(suffix) <= 3:
                            try:
                                dictation_acks.put_nowait(int(suffix))
                            except queue.Full:
                                stop_event.set()
                                return
                stop_event.set()
            except (OSError, UnicodeError, ValueError):
                stop_event.set()
        threading.Thread(target=_listen_for_capri_stop,
                         daemon=True, name="capri-gesture-stop").start()
        _capri_phase(tuning, "stop_listener_ready")
        # A STOP sent while native preload was running is buffered by the
        # redirected stdin pipe. Give the new listener one bounded chance
        # to consume it BEFORE acquiring any desktop input lock.
        if stop_event.wait(0.05):
            print("[C16-G14] stopped: operator_stop; frames=0; "
                  "moves=0; left=0; right=0; scrolls=0; "
                  "drags=0; cloud=OFF.", flush=True)
            return 0

    def one_session():
        _capri_phase(tuning, "lock_acquired")
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        try:
            return run_g14(
                control=owner, lease=lease, approved=True, speed=speed,
                tuning=tuning, stop_requested=stop_event,
                cv2_module=preloaded[0], mp_module=preloaded[1],
                mapping=mapping, dictation_acks=dictation_acks)
        finally:
            if owner.fail_closed() is NextStep.STOP_OLD:
                owner.acknowledge_stopped(ControlMode.GESTURE)

    try:
        _capri_phase(tuning, "waiting_input_lock")
        result = run_with_input_lock(one_session)
    except InputLockDenied:
        print("[C16-G14] blocked: desktop_input_busy_or_unavailable; "
              "camera=OFF; input=OFF.")
        return 1
    print(f"[C16-G14] stopped: {result.reason}; frames={result.frames}; "
          f"moves={result.moves}; left={result.left_clicks}; "
          f"right={result.right_clicks}; scrolls={result.scrolls}; "
          "drags=0; cloud=OFF.")
    return 0 if result.reason in (
        "emergency_f12", "user_stop", "window_closed",
        "session_limit", "frame_limit", "manual_pointer_takeover",
        "operator_stop") else 1


if __name__ == "__main__":
    raise SystemExit(main())
