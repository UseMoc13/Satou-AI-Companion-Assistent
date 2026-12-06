"""Satou Voice Engine v3: one keyboard listener, one recorder, one active turn.

Windows desktop mode. Microphone and cloud TTS are opt-in via --voice.
No automatic PC action execution occurs from transcribed speech.
"""
from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Callable
import os
import queue
import tempfile
import threading
import time
import wave
import uuid

from satou.core.character_session import chat_model_for


SAMPLE_RATE = 16000


class VoicePhase(str, Enum):
    IDLE = "idle"
    RECORDING = "recording"
    PROCESSING = "processing"
    SPEAKING = "speaking"
    CONFIRMING = "confirming"


def pcm_duration(data: bytes, sample_rate: int = SAMPLE_RATE) -> float:
    """16-bit mono PCM duration, in seconds."""
    return len(data) / (sample_rate * 2)


def join_segments(segments) -> str:
    return " ".join(segment.text.strip() for segment in segments if segment.text.strip()).strip()


class VoiceEngine:
    """State changes and audio device operations happen on the main thread.

    The keyboard callback only queues messages, so it cannot race the microphone
    stream's start/stop logic. The worker owns transcription, inference and TTS.
    """

    def __init__(self, assistant, *, max_seconds: int = 60,
                 phase_listener: Callable[[VoicePhase], None] | None = None,
                 visual_feed=None):
        self.assistant = assistant
        self.settings = assistant.settings
        self.max_seconds = max_seconds
        self._phase_listener = phase_listener
        self._visual_feed = visual_feed
        self._phase = VoicePhase.IDLE
        self._voice_ready = False
        self._last_gui_mic_request_id: str | None = None
        self._desktop_groq_turn: str | None = None
        # One-shot per-chat fixed-enum scene; never part of cloud context.
        self._capri_avatar_scene_pending = None
        self._capri_avatar_last_reply_at = -1.0
        # H39-NE1F.7: one short-lived, RAM-only guided spoken-answer turn.
        self._capri_guided_speech_pending = None
        self._capri_guided_offer_id = None
        self._notify_phase(VoicePhase.IDLE)
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self._chunks: list[bytes] = []
        self._frames = 0
        self._stream = None
        self._gui_mic_capture = False
        # G23.3c: owner-loop-only, unregistered, disabled by default.
        # GUI/camera transport has no path to this capability.
        from satou.voice.gesture_mic_engine_adapter_g233b import RecorderBoundMicAdapter
        from satou.desktop_bridge.gesture_session_g233i import ManagedGestureSessionGuard
        self._managed_gesture_session = ManagedGestureSessionGuard()
        from satou.desktop_bridge.pc_session_h36c2 import PcSessionOwner
        self._pc_session = PcSessionOwner()
        # C3B action state lives ONLY on the trusted Python owner loop.
        # A separate worker prevents a slow focus command from blocking STOP.
        self._pc_action_preparing = None
        self._pc_action_pending = None
        self._pc_action_running = None
        # H36-C5: Python owner-only, ephemeral voice tool selection; never
        # a Groq/Qwen tool call or desktop action authorization.
        self._capri_voice_tool_mode = None
        self._capri_voice_tool_delivery = None
        # H36-C6C: independent, owner-bound GUI cloud review + result.
        # Never an action permission; all outstanding state lives in RAM.
        self._planner_gui_review = None
        self._planner_gui_running = None
        self._planner_gui_delivery = None
        self._planner_auto_running = None
        self._cloud_tool_auto_runs = 0
        self._cloud_tool_last_run = -1e9
        self._gesture_mic_seen_signals: set[str] = set()
        self._gesture_mic_started_ms: int | None = None
        self._gesture_mic_owner_key = object()
        self._gesture_mic_adapter = RecorderBoundMicAdapter(
            phase=lambda: self.phase.value,
            stream_active=lambda: bool(self._stream is not None and
                                       getattr(self._stream, "active", False)),
            start_recording=self._start_recording,
            stop_recording=self._stop_gesture_recording,
        )
        from satou.voice.gesture_dictation_owner_cui import DictationOwner
        from satou.control.gesture_dictation_windows_cui import focused_edit_target, submit_literal
        self._gesture_dictation = DictationOwner(self, probe=focused_edit_target, insert=submit_literal)
        self._mic_silence_policy = None
        self._model = None
        self._whisper_lock = threading.RLock()
        self._whisper_last_activity = time.monotonic()
        self._cancel = threading.Event()
        self._worker: threading.Thread | None = None
        self._pressed: set[str] = set()
        self._pending_transcript: str | None = None
        self._gui_confirmation_id: str | None = None
        self._review_sequence = 0
        self._pending_correction = None
        self._last_stt_score: float | None = None
        self._last_stt_language_uncertain: bool = False
        self._confirmation_cancel = threading.Event()
        self._confirmation_worker: threading.Thread | None = None
        self._terminal_editing = False
        self._avatar_tool = None
        self._capri_command_approval_bridge = None
        self._capri_command_launch_pending = None
        self._capri_command_launch_decision_pending = None
        self._capri_command_launch_begin_request = None
        approval_root = getattr(visual_feed, "project_root", None)
        if visual_feed is not None and isinstance(approval_root, (str, os.PathLike)):
            from satou.tools.capri_command_approval_bridge_ctr02 import (
                CapriCommandApprovalBridge,
            )
            approval_settings = self.settings

            def approval_available() -> bool:
                return (
                    self._visual_feed is visual_feed
                    and getattr(visual_feed, "_closed", True) is False
                    and self.settings is approval_settings
                    and getattr(self.settings, "character_id", "") == "capri"
                    and getattr(self.settings, "assistant_enabled", False) is True
                    and (
                        (self.phase == VoicePhase.IDLE
                         and (self._worker is None or not self._worker.is_alive()))
                        or (
                            type(getattr(self, "_capri_command_launch_begin_request", None)) is str
                            and self._capri_command_launch_begin_request.startswith("chat-")
                            and self.phase == VoicePhase.PROCESSING
                            and self._worker is not None
                            and self._worker.is_alive()
                        )
                    )
                    and not self._cancel.is_set()
                )

            self._capri_command_approval_bridge = CapriCommandApprovalBridge(
                root=approval_root, feed=visual_feed,
                available=approval_available,
            )
        self._confirmation_prompt_started: float | None = None

    @property
    def phase(self) -> VoicePhase:
        return self._phase

    @phase.setter
    def phase(self, value: VoicePhase) -> None:
        if self._phase == value:
            return
        self._phase = value
        self._notify_phase(value)

    def _notify_phase(self, phase: VoicePhase) -> None:
        """Optional visual observer, never an authority over voice or tools."""
        listener = self._phase_listener
        if listener is None:
            return
        try:
            listener(phase)
        except Exception:
            # A disconnected/buggy UI cannot break microphone or approval flow.
            pass

    def _record_callback(self, indata, frames, _time_info, status) -> None:
        if status:
            self.events.put(("warning", f"Audio device: {status}"))
        chunk = indata.tobytes()
        self._chunks.append(chunk)
        self._frames += frames
        if self._frames >= self.max_seconds * SAMPLE_RATE:
            self.events.put(("max_recording", None))
        # GUI Mic uses near-field speech evidence, not raw loudness. No STT
        # or device stop in the PortAudio callback. Even if FFT features fail,
        # the conservative timeout remains armed and fails closed.
        policy = self._mic_silence_policy
        if policy is not None:
            now = time.monotonic()
            try:
                timeout = policy.observe_pcm(now, chunk)
            except Exception:
                # Keep raw PCM envelope evidence when FFT feature extraction
                # fails (including unusual audio buffers); otherwise that
                # error path would still discard real speech at 8 seconds.
                from satou.voice.mic_silence_policy import sampled_pcm_rms
                level = sampled_pcm_rms(chunk)
                policy._observe_acoustic(now, level)
                timeout = policy.observe(now, level, voiced=False)
            if timeout is not None:
                self.events.put(("mic_silence_timeout", (policy, timeout)))

    def _start_recording(self) -> None:
        try:
            import sounddevice as sd
        except ImportError as exc:
            raise RuntimeError("Install requirements-voice.txt terlebih dahulu") from exc
        self._chunks = []
        self._frames = 0
        if (self._gui_mic_capture and
                getattr(self.settings, "mic_auto_stop_experimental", False)):
            from satou.voice.mic_silence_policy import MicSilencePolicy
            self._mic_silence_policy = MicSilencePolicy(time.monotonic())
        else:
            # Manual GUI Mic still uses the SAME F9 recorder and submit path.
            # No automatic discard/verify/stop can interrupt a long sentence.
            self._mic_silence_policy = None
        selected = getattr(self.settings, "mic_device", "")
        device = int(selected) if selected.isdecimal() else (selected or None)
        stream = sd.InputStream(
            device=device,
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="int16",
            callback=self._record_callback,
            blocksize=2048,
        )
        stream.start()
        self._stream = stream
        self.phase = VoicePhase.RECORDING
        print("[Satou] Merekam... tekan F9 lagi untuk kirim, ESC untuk batal.")

    def _close_recording(self) -> bytes:
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
            finally:
                stream.close()
        audio = b"".join(self._chunks)
        self._chunks.clear()
        return audio

    def _stop_recording(self, *, discard: bool,
                        require_voice_review: bool = False) -> None:
        self._mic_silence_policy = None
        self._gui_mic_capture = False
        audio = self._close_recording()
        self.phase = VoicePhase.IDLE
        if discard:
            print("[Satou] Rekaman dibatalkan.")
            return
        if pcm_duration(audio) < 0.35:
            print("[Satou] Rekaman terlalu singkat.")
            return
        self._cancel = threading.Event()
        self.phase = VoicePhase.PROCESSING
        self._worker = threading.Thread(
            target=self._process_turn, args=(audio, self._cancel),
            kwargs=({"require_voice_review": True}
                    if require_voice_review else {}),
            daemon=True
        )
        self._worker.start()
        print("[Satou] Memproses suara... (ESC untuk membatalkan respons)")

    def _stop_gesture_recording(self, discard):
        owner = getattr(self, "_gesture_dictation", None)
        if owner is not None and owner.token is not None:
            owner.stop_recording(discard)
        else:
            self._stop_recording(discard=discard)

    def _load_whisper_model(self, *, local_files_only=False):
        from faster_whisper import WhisperModel

        return WhisperModel(
            self.settings.stt_model, device=self.settings.stt_device,
            compute_type=self.settings.stt_compute, local_files_only=local_files_only,
        )

    def _release_whisper_if_idle(self, seconds, *, idle, now=None):
        if not 30 <= seconds <= 3600 or not self._whisper_lock.acquire(blocking=False):
            return False
        try:
            now = time.monotonic() if now is None else now
            if not idle:
                self._whisper_last_activity = now
                return False
            if self._model is None or now - self._whisper_last_activity < seconds:
                return False
            self._model = None
            print("[Whisper] model dilepas setelah idle; transkripsi berikutnya akan memuat ulang.", flush=True)
            return True
        finally:
            self._whisper_lock.release()

    def _transcribe_dictation_local(self, audio: bytes) -> str:
        # No new model download, conversation correction, memory or TTS.
        with self._whisper_lock:
            if self._model is None:
                self._model = self._load_whisper_model(local_files_only=True)
            text = self._transcribe(audio)
            score = self._last_stt_score
            if (self._last_stt_language_uncertain or
                    (score is not None and score < getattr(self.settings, "stt_min_logprob", -1.2))):
                return ""
            return text

    def _transcribe(self, audio: bytes) -> str:
        with self._whisper_lock:
            try:
                return self._transcribe_locked(audio)
            finally:
                self._whisper_last_activity = time.monotonic()

    def _transcribe_locked(self, audio: bytes) -> str:
        from satou.voice.audio_quality import prepare_pcm, confidence_score

        self._last_stt_score = None
        self._last_stt_language_uncertain = False
        audio, quality = prepare_pcm(
            audio, enabled=getattr(self.settings, "stt_normalize", True)
        )
        if getattr(self.settings, "profile", False):
            print(f"[Mic] RMS={quality['rms']:.3f}, peak={quality['peak']:.3f}, "
                  f"gain={quality['gain']:.2f}x")
        if quality["rms"] < 0.003:
            print("[Satou] Input mikrofon terlalu pelan. Periksa perangkat/volume mic.")
            return ""
        if quality["peak"] > 0.995:
            print("[Satou] Input mikrofon mungkin clipping. Turunkan mic boost.")

        if self._model is None:
            model_start = time.perf_counter()
            self._model = self._load_whisper_model()
            if self.settings.profile:
                print(f"[Profile] Whisper load: {time.perf_counter()-model_start:.2f}s")
        with tempfile.TemporaryDirectory(prefix="satou-stt-") as folder:
            path = Path(folder) / "input.wav"
            with wave.open(str(path), "wb") as writer:
                writer.setnchannels(1)
                writer.setsampwidth(2)
                writer.setframerate(SAMPLE_RATE)
                writer.writeframes(audio)
            from satou.voice.vocabulary import load_vocabulary, whisper_hotwords

            hotwords = (
                whisper_hotwords(load_vocabulary())
                if getattr(self.settings, "stt_vocabulary_enabled", True)
                else ""
            )
            from satou.voice.stt_language import language_plan, detection_summary
            plan = language_plan(
                getattr(self.settings, "stt_language_mode", "fixed"),
                self.settings.language,
            )
            segments, info = self._model.transcribe(
                str(path),
                hotwords=hotwords or None,
                language=plan.whisper_language,
                vad_filter=True,
                beam_size=self.settings.stt_beam,
                condition_on_previous_text=False,
                initial_prompt=self.settings.stt_prompt or None,
            )
            segments = list(segments)
            from satou.voice.language_reliability import needs_language_confirmation
            self._last_stt_language_uncertain = needs_language_confirmation(
                plan.mode,
                getattr(info, "language", None),
                getattr(info, "language_probability", None),
                enabled=(getattr(self.settings, "stt_auto_language_confirmation", True)
                         and getattr(self.settings, "voice_confirmation", True)),
            )
            if getattr(self.settings, "profile", False):
                print("[Profile] STT " + detection_summary(info, mode=plan.mode))
            score = confidence_score(segments)
            self._last_stt_score = score
            if getattr(self.settings, "profile", False) and score is not None:
                print(f"[Profile] Whisper confidence (avg logprob): {score:.2f}")
            threshold = getattr(self.settings, "stt_min_logprob", -1.2)
            if score is not None and score < threshold and not getattr(self.settings, "voice_confirmation", True):
                print("[Satou] Ucapan kurang jelas; coba ulangi perlahan.")
                return ""
            return join_segments(segments)

    def _speak(self, text: str, cancel: threading.Event,
               *, settings_override=None) -> None:
        from satou.voice.tts import speak

        caption_sent = False
        def on_speaking():
            nonlocal caption_sent
            if not caption_sent and not cancel.is_set() and getattr(self.settings, "character_id", "") == "capri":
                caption_sent = True
                try:
                    from satou.voice.text_cleaner import speech_text
                    self._visual("publish_face_caption", speech_text(text))
                except Exception:
                    pass
            self.events.put(("speaking", None))

        audio_settings = self.settings if settings_override is None else settings_override
        backend = speak(text, audio_settings, cancel, on_speaking)
        if getattr(audio_settings, "profile", False) and not cancel.is_set():
            print(f"[Profile] TTS backend: {backend}")

    def _visual(self, method, *args, **kwargs):
        # Display-only observer; never affect the voice or permission path.
        if getattr(self, "_visual_feed", None) is not None:
            try:
                getattr(self._visual_feed, method)(*args, **kwargs)
            except Exception:
                pass

    def _process_turn(self, audio: bytes | None, cancel: threading.Event,
                      confirmed_text: str | None = None,
                      require_voice_review: bool = False) -> None:
        visual_id = None
        visual_final = False
        visual_parts = []
        workspace_candidate = None

        def visual_answer(answer, *, guided_replay=False):
            nonlocal visual_final
            if visual_id is not None:
                self._visual("publish_result", visual_id, answer,
                             guided_replay=guided_replay)
                visual_final = True

        def visual_chunk(piece):
            if visual_id is not None and not cancel.is_set():
                visual_parts.append(piece)
                self._visual("publish_voice_text", "voice.partial", visual_id,
                             " ".join(visual_parts))

        try:
            if confirmed_text is not None:
                transcript = confirmed_text
            else:
                started = time.perf_counter()
                transcript = self._transcribe(audio)
                if self.settings.profile:
                    print(f'[Profile] STT: {time.perf_counter()-started:.2f}s')
            if cancel.is_set():
                return
            if not transcript:
                print("[Satou] Ucapan tidak terdeteksi.")
                if (confirmed_text is None and self._visual_feed is not None
                        and getattr(self.settings, "voice_confirmation", True)):
                    self.events.put(("confirm_required", ""))
                return
            print(f"\nKamu (mic) > {transcript}" if confirmed_text is None
                  else f"\nKamu (confirmed) > {transcript}")
            from satou.voice.transcript_correction import normalize_transcript
            corrected, changed = normalize_transcript(
                transcript, enabled=getattr(self.settings, "stt_phrase_correction", True)
            )
            if changed:
                print(f"[Satou] Koreksi transkrip: {transcript!r} -> {corrected!r}")
                transcript = corrected
            # H36-C5 exact opt-in trigger / second-turn selection. A
            # confirmed F8 transcript ONLY chooses a known tool for the
            # existing local GUI consent flow, never grants execution.
            # Intercept before web, model and generic voice tool routing:
            # recognized voice-tool requests must never fall into Groq.
            from satou.voice.capri_tool_voice_h36c5 import (
                is_trigger as is_capri_tool_trigger, classify as classify_capri_tool,
                offered_ids as capri_voice_offered_ids,
            )
            tool_session = getattr(self, "_capri_voice_tool_mode", None)
            if (getattr(self.settings, "character_id", "") == "capri"
                    and self._visual_feed is not None
                    and (tool_session is not None or
                         is_capri_tool_trigger(transcript))):
                if (getattr(self.settings, "capri_voice_tool_selection_enabled",
                            False) is not True or
                        getattr(self.settings, "voice_confirmation", True)
                            is not True or
                        getattr(self.settings, "assistant_enabled", True)
                            is not True):
                    print("[H36-C5] Capri tool belum diaktifkan di Settings "
                          "atau konfirmasi F8 tidak tersedia. Tidak ada aksi.")
                    return
                if confirmed_text is None:
                    # Even a very confident STT transcript cannot enter the
                    # mode or select a tool without existing F8 review.
                    self.events.put(("confirm_required", transcript))
                    return
                from satou.tools.registry import SafeToolRegistry
                from satou.tools.agent_desktop_readonly_h36 import (
                    capri_agent_desktop_enabled,
                )
                agent_opt_in = capri_agent_desktop_enabled(self.settings)
                registry = SafeToolRegistry(
                    self.settings.workspace, enable_agent_desktop=agent_opt_in)
                allowed = capri_voice_offered_ids(
                    agent_opt_in=agent_opt_in,
                    permitted_read_tools={
                        spec.name for spec in registry.list_tools()
                        if spec.read_only
                    })
                result = classify_capri_tool(
                    transcript, session=tool_session,
                    now=time.monotonic(), allowed=allowed)
                if result is not None and not cancel.is_set():
                    stage, target_id = result
                    previous_token = (tool_session.token
                        if tool_session is not None else "")
                    self.events.put(("capri_voice_tool_intent",
                                     (cancel, stage, target_id,
                                      previous_token)))
                return
            # ACE-01: only the human-reviewed transcript can request an avatar
            # action; this path does not use a model, tools, or Groq.
            if (getattr(self.settings, "character_id", "") == "capri"
                    and self._visual_feed is not None):
                from satou.voice.capri_avatar_command_ace01 import (
                    resolve_avatar_intent, recognize_living_control,
                )
                reviewed = confirmed_text if confirmed_text is not None else transcript
                living_control = recognize_living_control(reviewed)
                if living_control is not None:
                    if confirmed_text is None:
                        if getattr(self.settings, "voice_confirmation", True):
                            self.events.put(("confirm_required", transcript))
                        else:
                            print("[LIVING] Aktifkan review transkrip F8; tidak ada perubahan timer.")
                        return
                    if not cancel.is_set():
                        self._visual("publish_reviewed_avatar_command",
                                     "ace-" + uuid.uuid4().hex, living_control)
                        print("[LIVING] Kontrol jeda diteruskan ke UI lokal; timer belum diverifikasi.")
                    return
                avatar_action = resolve_avatar_intent(reviewed)
                if avatar_action is not None:
                    if confirmed_text is None:
                        if getattr(self.settings, "voice_confirmation", True):
                            self.events.put(("confirm_required", transcript))
                        else:
                            print("[ACE-01] Aktifkan review transkrip F8; tidak ada aksi avatar.")
                        return
                    if not cancel.is_set():
                        self._visual("publish_reviewed_avatar_command",
                                     "ace-" + uuid.uuid4().hex, avatar_action)
                        print("[ACE-01] Perintah avatar diteruskan ke UI lokal; hasil belum diverifikasi.")
                    return
            # H36 suite: exact local capability/suggestion/operation intents
            # are intercepted before web/model routes. The existing owner
            # supplies confirmed_text only after human transcript review.
            if getattr(self.settings, "character_id", "") == "capri" and self._visual_feed is not None:
                from satou.voice.capri_desktop_suite_voice_h36 import recognize, respond
                from satou.tools.ciae_working_context import current as current_context
                task_context = current_context(self)
                reviewed = confirmed_text if confirmed_text is not None else transcript
                recognized = (recognize(self.settings, reviewed, context=task_context)
                              if task_context is not None else recognize(self.settings, reviewed))
                if confirmed_text is not None or not getattr(self.settings,"voice_confirmation",True):
                    self._ciae_context=None
                if recognized is not None:
                    if confirmed_text is None:
                        if getattr(self.settings, "voice_confirmation", True):
                            self.events.put(("confirm_required", transcript))
                        else:
                            print("[H36-SUITE] Aktifkan review transkrip F8 untuk tool suara.")
                        return
                    kind, item = recognized
                    task_display = (kind == "intent_review" or
                                    getattr(item,"tool_id",None) == "agent_desktop_task_plan")
                    visual_id = "chat-voice-" + uuid.uuid4().hex[:24]
                    if task_display:
                        from satou.voice.ciae_task_status import progress_message
                        self._visual("publish_voice_text","voice.question",visual_id,transcript)
                        self._visual("publish_chat_backend",visual_id,"local")
                        def task_progress(index,total,step):
                            msg=progress_message(index,total,step)
                            if msg and not cancel.is_set() and self._cancel is cancel:
                                self._visual("publish_voice_text","voice.partial",visual_id,msg)
                        if kind=="intent_review":
                            self._visual("publish_voice_text","voice.partial",visual_id,"Capri sedang memahami perintah...")
                        voice_reply=respond(self,recognized,cancel,confirmed=True,
                                            feed=self._visual_feed,progress=task_progress)
                    else:
                        voice_reply=respond(self,recognized,cancel,confirmed=True,feed=self._visual_feed)
                    if voice_reply is not None and not cancel.is_set():
                        answer, spoken = voice_reply
                        if not task_display:
                            self._visual("publish_voice_text", "voice.question", visual_id, transcript)
                        self._visual("publish_chat_backend", visual_id, "local")
                        visual_answer(answer)
                        if self._await_confirmation_audio_idle():
                            from satou.voice.ciae_action_audio import speak_action
                            kind,item=recognized
                            tool=getattr(item,"tool_id",None) if kind in ("run","adaptive_run","context_run") else None
                            if not speak_action(tool,spoken,self.settings,cancel,
                                                on_speaking=lambda:self.events.put(("speaking",None))):
                                self._speak_gui_answer(visual_id, spoken, cancel, self._visual_feed,
                                                       force_full=True)
                    return
            web_chat = getattr(self, "_capri_web_chat", None)
            if (web_chat is not None and web_chat.pending is not None
                    and self._visual_feed is not None
                    and getattr(self.settings, "character_id", "") == "capri"):
                voice_review = getattr(self.settings, "voice_confirmation", True)
                if confirmed_text is None and voice_review:
                    self.events.put(("confirm_required", transcript))
                    return
                if not voice_review:
                    web_chat.pending = None
                else:
                    web_id = "chat-voice-" + uuid.uuid4().hex[:24]
                    # Evidence is already summarized locally; no extra
                    # Qwen cold start or Groq call for a web result.
                    web_reply = web_chat.reply(
                        self.settings, web_id, confirmed_text, cancel,
                        source="f9", transcript_confirmed=True,
                    )
                    if web_reply is not None:
                        if getattr(web_chat, "recent", None) is not None:
                            assistant = getattr(self, "assistant", None)
                            if assistant is not None:
                                from satou.core.groq_chat_gateway_h39 import (
                                    clear_history_after_external_answer,
                                )
                                clear_history_after_external_answer(assistant)
                        if not cancel.is_set():
                            visual_id = web_id
                            self._visual("publish_voice_text", "voice.question",
                                         visual_id, transcript)
                            visual_answer(str(web_reply))
                            if self._await_confirmation_audio_idle():
                                self._speak_gui_answer(
                                    web_id, getattr(web_reply, "spoken", str(web_reply)),
                                    cancel, self._visual_feed,
                                    user_text=transcript, force_full=True,
                                )
                        return
            # Never treat an unconfirmed F9 web phrase as ordinary model
            # chat: a model could falsely claim it searched. Require the
            # existing F8 transcript review, even with high STT confidence.
            if (confirmed_text is None
                    and getattr(self.settings, "character_id", "") == "capri"
                    and not cancel.is_set()):
                from satou.voice.capri_web_voice_guard_h39ne1f14a import (
                    is_explicit_web_request,
                )
                if is_explicit_web_request(transcript):
                    if getattr(self.settings, "voice_confirmation", True):
                        self.events.put(("confirm_required", transcript))
                    else:
                        notice = (
                            "Untuk pencarian web lewat suara, aktifkan "
                            "konfirmasi transkrip F8, atau tulis di chat."
                        )
                        visual_id = "chat-voice-" + uuid.uuid4().hex[:24]
                        self._visual("publish_voice_text", "voice.question",
                                     visual_id, transcript)
                        visual_answer(notice)
                        if self._visual_feed is not None:
                            self._speak_gui_answer(
                                visual_id, notice, cancel, self._visual_feed,
                                user_text=transcript, force_full=True,
                            )
                    return
            # A newly requested public search via F9 must first pass F8
            # transcript confirmation; that deliberate utterance is the
            # request itself, not a reason to ask another permission question.
            if (confirmed_text is not None
                    and getattr(self.settings, "character_id", "") == "capri"
                    and self._visual_feed is not None and not cancel.is_set()):
                from satou.voice.capri_web_voice_guard_h39ne1f14a import (
                    is_explicit_web_request,
                )
                if is_explicit_web_request(transcript):
                    from satou.tools.capri_web_chat_h39ne1f14b import CapriWebChat
                    web_chat = getattr(self, "_capri_web_chat", None)
                    if web_chat is None:
                        web_chat = CapriWebChat()
                        self._capri_web_chat = web_chat
                    web_id = "chat-voice-" + uuid.uuid4().hex[:24]
                    web_reply = web_chat.reply(
                        self.settings, web_id, transcript, cancel,
                        source="f9", transcript_confirmed=True,
                    )
                    if web_reply is not None:
                        if getattr(web_chat, "recent", None) is not None:
                            assistant = getattr(self, "assistant", None)
                            if assistant is not None:
                                from satou.core.groq_chat_gateway_h39 import (
                                    clear_history_after_external_answer,
                                )
                                clear_history_after_external_answer(assistant)
                        if not cancel.is_set():
                            visual_id = web_id
                            self._visual("publish_voice_text", "voice.question",
                                         visual_id, transcript)
                            visual_answer(str(web_reply))
                            if self._await_confirmation_audio_idle():
                                self._speak_gui_answer(
                                    web_id,
                                    getattr(web_reply, "spoken", str(web_reply)),
                                    cancel, self._visual_feed,
                                    user_text=transcript, force_full=True,
                                )
                        return
            # A recording salvaged from uncertain acoustic activity is NOT
            # automatically a trusted human command or even a real spoken
            # sentence. Whisper already filters silence; any text it returns
            # MUST be confirmed by F8 before any chat/intent/tool routing.
            if require_voice_review and confirmed_text is None:
                if getattr(self.settings, "voice_confirmation", True):
                    print("[Satou] Audio belum pasti; cek transkrip sebelum F8.")
                    self.events.put(("confirm_required", transcript))
                else:
                    print("[Satou] Audio belum pasti; nyalakan konfirmasi suara "
                          "atau ulangi dengan F9. Tidak menjalankan perintah.")
                return
            if confirmed_text is None and getattr(self.settings, "stt_contextual_correction", True):
                from satou.voice.contextual_corrector import propose_correction
                from satou.voice.vocabulary import load_personal_vocabulary
                proposal = propose_correction(transcript, load_personal_vocabulary())
                if proposal is not None and getattr(self.settings, "voice_confirmation", True):
                    self.events.put(("correction_required", proposal))
                    return
            if confirmed_text is None:
                from satou.voice.confirmation import needs_confirmation
                if (getattr(self.settings, "voice_review_all", False) and
                        getattr(self.settings, "voice_confirmation", True)) or self._last_stt_language_uncertain or needs_confirmation(transcript, self._last_stt_score,
                        enabled=getattr(self.settings, "voice_confirmation", True),
                        threshold=getattr(self.settings, "voice_confirm_logprob", -0.85)):
                    self.events.put(("confirm_required", transcript))
                    return
            if (getattr(self.settings, "character_id", "") == "capri"
                    and self._visual_feed is not None and not cancel.is_set()):
                from satou.voice.capri_living_conversation import consume
                living_reply = consume(self, transcript, time.monotonic())
                if living_reply is not None:
                    visual_id = "chat-voice-" + uuid.uuid4().hex[:24]
                    self._visual("publish_voice_text", "voice.question", visual_id, transcript)
                    visual_answer(living_reply)
                    if not cancel.is_set() and self._await_confirmation_audio_idle():
                        self._speak_gui_answer(visual_id, living_reply, cancel, self._visual_feed,
                                               user_text=transcript, force_full=True)
                    return
            # Exact short human responses to an existing guided speech offer
            # may use F9 too, after the established Whisper/confirmation gates.
            # Choices never become tools or provider prompts. An unrelated
            # utterance dismisses the offer and follows the original route.
            if (getattr(self.settings, "character_id", "") == "capri"
                    and getattr(self, "_visual_feed", None) is not None
                    and not cancel.is_set()):
                from satou.voice.capri_guided_speech_h39ne1f7 import (
                    resolve_guided_speech,
                )
                resolved = resolve_guided_speech(
                    self.settings,
                    getattr(self, "_capri_guided_speech_pending", None),
                    transcript, now=time.monotonic(),
                )
                self._capri_guided_speech_pending = (
                    resolved.next_session if resolved is not None else None)
                if resolved is None:
                    self._publish_guided_options()
                    from satou.voice.capri_guided_speech_h39ne1f7 import (
                        contextless_guided_followup,
                    )
                    missing = contextless_guided_followup(
                        self.settings, transcript)
                    if missing:
                        visual_id = "chat-voice-" + uuid.uuid4().hex[:24]
                        self._visual("publish_voice_text", "voice.question",
                                     visual_id, transcript)
                        visual_answer(missing)
                        if not cancel.is_set() and self._await_confirmation_audio_idle():
                            self._speak_gui_answer(
                                visual_id, missing, cancel, self._visual_feed,
                                user_text=transcript, force_full=True)
                        return
                if resolved is not None:
                    visual_id = "chat-voice-" + uuid.uuid4().hex[:24]
                    self._publish_guided_options(
                        visual_id, resolved.next_session)
                    self._visual("publish_voice_text", "voice.question",
                                 visual_id, transcript)
                    visual_answer(
                        resolved.displayed, guided_replay=resolved.choice == "full")
                    if getattr(self.settings, "profile", False) is True:
                        print("[H39-NE1F7] Capri spoken choice=" + resolved.choice)
                    if (not cancel.is_set()
                            and self._await_confirmation_audio_idle()):
                        self._speak_gui_answer(
                            visual_id, resolved.spoken, cancel,
                            self._visual_feed, user_text=transcript,
                            force_full=True,
                        )
                    return
            # S10.4: microphone text MUST be confirmed with F8 before
            # requesting even a local model tool proposal. All permissions
            # are separately typed on the main voice event thread.
            assistant_enabled = getattr(self.settings, "assistant_enabled", True)
            if assistant_enabled and self._visual_feed is not None:
                from satou.productivity.intent import workspace_intent
                candidate = workspace_intent(transcript)
                if candidate:
                    if confirmed_text is None:
                        if getattr(self.settings, "voice_confirmation", True):
                            self.events.put(("confirm_required", transcript))
                        else:
                            print("[Satou] Gunakan Workspace atau chat untuk perubahan lokal.")
                        return
                    workspace_candidate = candidate
                    return
            voice_router = bool(
                assistant_enabled
                and getattr(self.settings, "voice_structured_router_enabled", False)
                and getattr(self.settings, "structured_tool_router_enabled", False)
                and getattr(self.settings, "voice_confirmation", True)
            )
            if voice_router:
                from satou.tools.structured_router_s10 import (
                    route_candidate, propose_structured_route,
                )
                from satou.tools.screen_followup_s10 import assistant_screen_context
                screen_context = assistant_screen_context(self.assistant)
                route_kind = route_candidate(
                    transcript, allow_followup=screen_context is not None
                )
                # S10.5-C optional: an ungrounded screen target must be
                # corrected by the human, not guessed from noisy Whisper.
                clarity_guard = bool(getattr(
                    self.settings, "voice_intent_clarity_guard_enabled", False
                ))
                if clarity_guard and route_kind == "screen":
                    from satou.voice.intent_clarity_s10 import (
                        needs_screen_target_review, target_named_in_transcript,
                    )
                    if needs_screen_target_review(transcript):
                        if confirmed_text is None and not cancel.is_set():
                            self.events.put(("confirm_required", transcript))
                        elif not cancel.is_set():
                            print("[Satou] S10.5-C: label layar belum cukup jelas "
                                  "dalam transkripsi. Tidak mengusulkan tool. "
                                  "Rekam ulang dengan F9 dan sebutkan target "
                                  "teks secara eksplisit.")
                        return
                # Referent may be expired/missing: still confirm transcript
                # before failing closed, never give it to ordinary chat.
                if route_kind is not None:
                    if confirmed_text is None:
                        if not cancel.is_set():
                            self.events.put(("confirm_required", transcript))
                        return
                    from satou.tools.registry import SafeToolRegistry
                    route_started = time.perf_counter()
                    try:
                        plan = propose_structured_route(
                            self.assistant.local,
                            getattr(self.settings, "screen_intent_model", "qwen3.5:2b"),
                            transcript, SafeToolRegistry(self.settings.workspace),
                            num_ctx=getattr(self.settings, "num_ctx", 4096),
                            keep_alive=getattr(self.settings, "keep_alive", "30m"),
                            **({"screen_context": screen_context}
                               if screen_context is not None else {}),
                        )
                    except (ValueError, RuntimeError, OSError):
                        plan = None
                    if (clarity_guard and getattr(self.settings, "profile", False)
                            and not cancel.is_set()):
                        print(f"[Profile] S10.5-C route proposal: "
                              f"{time.perf_counter()-route_started:.3f}s")
                    if not cancel.is_set():
                        if plan is not None:
                            # Never let a model or malformed planner change
                            # the requested category of tool after F8.
                            if ((route_kind in ("screen", "screen_followup")
                                 and plan.tool != "screen_find")
                                    or (route_kind == "local_read"
                                        and plan.tool not in (
                                            "system_status", "workspace_files",
                                            "read_workspace_file",
                                        ))):
                                print("[Satou] S10.5-C: kategori tool tidak "
                                      "sesuai intent. Tidak ada tindakan.")
                                return
                            if (clarity_guard and route_kind == "screen"
                                    and plan.tool == "screen_find"
                                    and not target_named_in_transcript(
                                        transcript, plan.arguments.get("query")
                                    )):
                                print("[Satou] S10.5-C: target usulan model tidak "
                                      "disebutkan dalam transkripsi. Tidak ada "
                                      "akses layar. Rekam ulang atau koreksi "
                                      "transkripsi sebelum F8.")
                                return
                            if getattr(self.settings, "read_file_provenance_guard_enabled", False):
                                # Carry the F8-confirmed transcript for the optional
                                # source check. This is not a trusted identity token.
                                self.events.put(("voice_structured_approval",
                                                 (cancel, plan, transcript)))
                            else:
                                self.events.put(("voice_structured_approval", (cancel, plan)))
                        else:
                            if route_kind == "screen_followup":
                                print("[Satou] S10.5: tidak ada target pencarian "
                                      "terbaru yang masih berlaku. Sebutkan teks "
                                      "secara eksplisit; layar tidak dibaca.")
                            else:
                                print("[Satou] S10.4 tidak menemukan proposal tool aman; "
                                      "tidak ada tindakan komputer dijalankan.")
                    return
            # S7.2: two explicit read-only intents. Preview remains non-executing.
            # Voice/F8 are NEVER approval; actual execution requires typed YA.
            tool_execution = bool(getattr(self.settings, "voice_tool_execute", False))
            if assistant_enabled and (getattr(self.settings, "voice_tool_preview", False) or tool_execution):
                from satou.tools.registry import SafeToolRegistry
                from satou.voice.action_preview import (
                    preview_voice_tool, preview_message,
                    needs_voice_tool_retry, retry_voice_tool_message,
                )
                registry = SafeToolRegistry(self.settings.workspace)
                planned = preview_voice_tool(transcript, registry)
                if planned is not None:
                    if not cancel.is_set():
                        if tool_execution:
                            self.events.put(("voice_tool_approval", (cancel, planned)))
                        else:
                            print(preview_message(planned))
                    return
                if needs_voice_tool_retry(transcript):
                    # Never let the LLM claim an unperformed system check succeeded.
                    if not cancel.is_set():
                        print(retry_voice_tool_message())
                    return
            # Transcribed audio remains chat input, never executable CLI.
            if getattr(self, "_visual_feed", None) is not None and not cancel.is_set():
                visual_id = "chat-voice-" + uuid.uuid4().hex[:24]
                self._visual("publish_voice_text", "voice.question", visual_id, transcript)
            # Ordinary accepted Mic transcripts follow the same managed
            # Capri conversation route, only after local tool/review handling.
            if (getattr(self.settings, "character_id", "") == "capri"
                    and visual_id is not None and not cancel.is_set()):
                from satou.core.groq_chat_gateway_h39 import (
                    managed_mic_route, process_typed_turn, process_local_only_turn,
                )
                route = managed_mic_route(self.assistant, self.settings, managed=True)
                voice_cloud = route == "groq"
                if voice_cloud or route == "local":
                    if voice_cloud:
                        self._desktop_groq_turn = visual_id
                    try:
                        answer, backend = (
                            process_typed_turn(self.assistant, transcript, cancel=cancel)
                            if voice_cloud else process_local_only_turn(
                                self.assistant, transcript, cancel=cancel))
                        if cancel.is_set() or backend == "cancelled" or not answer.strip():
                            return
                        from satou.core.capri_technical_prose_h39ne1f12 import prose_for_capri_technical_answer
                        from satou.core.capri_companion_compact_c1 import compact_companion_reply
                        answer = compact_companion_reply(transcript,
                            prose_for_capri_technical_answer(self.settings, transcript, answer),
                            character_id="capri")
                        print("[DOCK-06] Mic Capri reply backend=" + backend)
                        self._visual("publish_chat_backend", visual_id, backend)
                        visual_answer(answer)
                        self._capri_recent_model_answer = (None if backend=="local-capri-memory"
                                                           else (answer,time.monotonic()))
                        if not cancel.is_set() and self._await_confirmation_audio_idle():
                            self._speak_gui_answer(visual_id, answer, cancel, self._visual_feed,
                                                   user_text=transcript, reply_backend=backend)
                    finally:
                        if getattr(self, "_desktop_groq_turn", None) == visual_id:
                            self._desktop_groq_turn = None
                    return
                if route == "voice_consent_required":
                    print("[Capri] Mic memakai model lokal. Untuk Groq Mic, buka "
                          "Settings > AI Models, pilih Groq, tekan Terapkan, lalu setujui izin transkrip.")
                print("[DOCK-06] Mic Capri reply route=legacy_local")
                self._visual("publish_chat_backend", visual_id, "local")
            from satou.voice.tts import tts_backend
            from satou.voice.voice_profiles import selected_piper_model
            active_piper_model = selected_piper_model(self.settings)
            streaming = bool(getattr(self.settings, "llm_streaming", False))
            from satou.core.capri_technical_prose_h39ne1f12 import (
                technical_prose_required, prose_for_capri_technical_answer,
            )
            # A requested table must be rendered for Chat but narrated for
            # TTS; never start token-to-audio streaming before seeing it.
            from satou.core.capri_technical_style_h39ne1f5 import technical_turn_kind
            requires_prose = (technical_prose_required(self.settings, transcript)
                              or (getattr(self.settings, "character_id", None) == "capri"
                                  and bool(technical_turn_kind(transcript))))
            is_piper = tts_backend(self.settings.tts_backend, active_piper_model) == "piper"
            # Technical F9 replies must be complete BEFORE the first TTS
            # chunk, or model-emitted pipe tables would already be spoken.
            if (streaming and not requires_prose and is_piper and
                    bool(getattr(self.settings, "tts_chunked", True))):
                from satou.voice.live_stream import speak_token_stream
                from satou.voice.piper_backend import PIPER_ENGINE

                def on_speaking():
                    self.events.put(("speaking", None))

                started = time.perf_counter()
                PIPER_ENGINE.load(active_piper_model)
                concise = bool(getattr(self.settings, "voice_concise", False))
                tokens = (
                    self.assistant.reply_stream(
                        transcript, cancel=cancel, voice_concise=True,
                    ) if concise else self.assistant.reply_stream(transcript, cancel=cancel)
                )
                result = speak_token_stream(
                    tokens, self.settings, cancel, on_speaking=on_speaking,
                    **({"on_chunk": visual_chunk} if visual_id else {}),
                )
                if result["complete"] and result["answer"]:
                    print(f"\n{self.settings.name} [stream] > {result['answer']}")
                    visual_answer(result['answer'])
                if self.settings.profile:
                    print(f"[Profile] Live response + TTS: {time.perf_counter()-started:.2f}s")
                return

            # S8.3-E: opt-in streaming for Supertonic (leave Piper unchanged).
            backend_name = tts_backend(self.settings.tts_backend, active_piper_model)
            if (streaming and not requires_prose and backend_name == "supertonic"
                    and bool(getattr(self.settings, "supertonic_live_stream", False))):
                from satou.voice.supertonic_live import speak_supertonic_stream

                def on_speaking():
                    self.events.put(("speaking", None))

                started = time.perf_counter()
                concise = bool(getattr(self.settings, "voice_concise", False))
                tokens = (
                    self.assistant.reply_stream(
                        transcript, cancel=cancel, voice_concise=True,
                    ) if concise else self.assistant.reply_stream(transcript, cancel=cancel)
                )
                from satou.voice.emotional_delivery_h39ne1f3 import delivery_plan
                speech_settings, _ = delivery_plan(self.settings, transcript)
                result = speak_supertonic_stream(
                    tokens, speech_settings, cancel, on_speaking=on_speaking,
                    **({"on_chunk": visual_chunk} if visual_id else {}),
                )
                if result["complete"] and result["answer"]:
                    print(f"\\n{self.settings.name} [supertonic-stream] > {result['answer']}")
                    visual_answer(result['answer'])
                if self.settings.profile:
                    print(f"[Profile] Live Supertonic response + TTS: "
                          f"{time.perf_counter()-started:.2f}s")
                return

            # v3 fallback for non-Piper backends or disabled streaming.
            started = time.perf_counter()
            reply, backend = self.assistant.reply(transcript)
            if not cancel.is_set():
                reply = prose_for_capri_technical_answer(
                    self.settings, transcript, reply)
            if self.settings.profile:
                print(f'[Profile] AI end-to-end: {time.perf_counter()-started:.2f}s')
            if cancel.is_set():
                return
            print(f"\n{self.settings.name} [{backend}] > {reply}")
            visual_answer(reply)
            started = time.perf_counter()
            from satou.voice.emotional_delivery_h39ne1f3 import delivery_plan
            speech_settings, _ = delivery_plan(self.settings, transcript)
            if speech_settings is self.settings:
                self._speak(reply, cancel)
            else:
                self._speak(reply, cancel, settings_override=speech_settings)
            if self.settings.profile:
                print(f'[Profile] TTS synthesis + playback: {time.perf_counter()-started:.2f}s')
        except Exception as exc:
            self.events.put(("warning", f"Voice error: {exc}"))
        finally:
            if visual_id is not None and not visual_final:
                # Partial streamed speech is visible, but not represented as a completed answer.
                partial = " ".join(visual_parts)
                self._visual("publish_result", visual_id,
                             (partial + "\n\n" if partial else "") +
                             ("[Dihentikan]" if cancel.is_set() else "[Respons tidak selesai]"),
                             error=True)
            self.events.put(("done", cancel))
            if workspace_candidate is not None:
                self.events.put(("workspace_voice", (cancel, workspace_candidate)))

    def _await_confirmation_audio_idle(self, timeout: float = 12.0) -> bool:
        """Make terminal approval exclusive of an old spoken confirmation.

        F8 only sets the cancellation flag; the Supertonic synthesizer can
        still be winding down on its separate thread. Do not display an
        interactive permission prompt while that thread is alive: it may
        interleave console output and confuse the operator.
        """
        worker = self._confirmation_worker
        if worker is None:
            return True
        if worker is threading.current_thread():
            return False
        if worker.is_alive():
            worker.join(timeout=timeout)
        return not worker.is_alive()

    def _stop_confirmation_audio(self) -> None:
        """Cancel the separate confirmation prompt without touching the AI turn."""
        self._confirmation_cancel.set()

    def _start_confirmation_audio(self, transcript: str,
                                  *, capri_review_text: str | None = None) -> None:
        """Speak review through existing local TTS worker, not the AI turn.

        Managed Capri: only the bounded natural bubble dialogue is spoken.
        Terminal-only clients retain their legacy optional instructions.
        Confirmation phase remains CONFIRMING throughout playback.
        """
        if not getattr(self.settings, "voice_spoken_confirmation", False):
            return
        managed_capri = (self._visual_feed is not None and
                         getattr(self.settings, "character_id", "") == "capri")
        if managed_capri:
            if not capri_review_text:
                return  # Never read legacy F7/F8 instructions to Capri.
            prompt = capri_review_text
        else:
            from satou.voice.confirmation import spoken_confirmation_prompt
            prompt = spoken_confirmation_prompt(
                transcript, compact=getattr(self.settings, "voice_compact_confirmation", False)
            )
        # Stop any prior review before initiating a new one; cancellation
        # always targets review TTS and never the main model-answer worker.
        self._stop_confirmation_audio()
        cancel = threading.Event()
        self._confirmation_cancel = cancel

        def play_prompt() -> None:
            try:
                if managed_capri:
                    from satou.voice.confirmation_cache import speak_capri_review
                    speak_capri_review(prompt, transcript, self.settings, cancel)
                else:
                    from satou.voice.tts import speak
                    speak(prompt, self.settings, cancel)
            except Exception as exc:
                if not cancel.is_set():
                    self.events.put(("warning", f"Audio konfirmasi gagal: {exc}"))

        self._confirmation_worker = threading.Thread(
            target=play_prompt, daemon=True, name="satou-confirmation-audio"
        )
        self._confirmation_worker.start()

    def _approve_voice_structured_tool(self, cancel: threading.Event, plan,
                                       source_request: str | None = None) -> None:
        """S10.4: F8 confirms words, never tool permissions.

        Runs only from the main event thread and revalidates all parameters.
        A screen route requires a separate TARGET followed by the existing
        /screen find YA. Other allowed read-only routes require typed YA.
        """
        from satou.tools.structured_router_s10 import StructuredRoute
        from satou.tools.permission_gateway import ToolPermissionGateway
        from satou.tools.registry import SafeToolRegistry, ToolValidationError
        if (cancel is not self._cancel or cancel.is_set()
                or not getattr(self.settings, "assistant_enabled", True)
                or not getattr(self.settings, "voice_structured_router_enabled", False)
                or not getattr(self.settings, "structured_tool_router_enabled", False)):
            return
        if type(plan) is not StructuredRoute:
            print("[Satou] Proposal suara tidak valid.")
            return
        # Voice confirmation audio runs on another thread. F8 cancels it,
        # but cancellation is not instant during synthesis/playback.
        # No terminal input (and therefore no tool access) while TTS is alive.
        self._stop_confirmation_audio()
        if not self._await_confirmation_audio_idle():
            print("[Satou] Audio konfirmasi belum berhenti. "
                  "Permintaan tool dibatalkan; coba rekam ulang.")
            return
        if cancel.is_set():
            return
        registry = SafeToolRegistry(self.settings.workspace)
        if plan.tool == "screen_find":
            from satou.tools.ui_accessibility import validate_ui_query
            try:
                if type(plan.arguments) is not dict or set(plan.arguments) != {"query"}:
                    raise ValueError("bad query arguments")
                raw = plan.arguments["query"]
                if (type(raw) is not str or any(ord(c) < 32 for c in raw)
                        or '"' in raw or "\\" in raw):
                    raise ValueError("bad query")
                query = validate_ui_query(raw)
            except (ValueError, TypeError):
                print("[Satou] Target layar ditolak.")
                return
            print(f"[Satou] S10.4 usulan dari suara: screen_find, target={query!r}")
            if plan.inferred:
                print("[Satou] Target disimpulkan model; periksa sebelum menyetujui.")
            print("[Satou] F8 bukan izin layar. Ketik TARGET untuk menerima target.")
            self._terminal_editing = True
            try:
                answer = input("[Satou] Setujui target? ketik TARGET > ")
            except (EOFError, OSError, KeyboardInterrupt):
                answer = ""
            finally:
                self._terminal_editing = False
            if answer != "TARGET" or cancel.is_set():
                print("[Satou] Dibatalkan, tidak membaca layar.")
                return
            # Do not feed untrusted speech into arbitrary slash command.
            # This exact, validated command invokes its own independent YA.
            from satou.cli import handle_command
            self._terminal_editing = True
            try:
                handle_command('/screen find "' + query + '"', self.assistant)
            finally:
                self._terminal_editing = False
            return
        if plan.tool not in ("system_status", "workspace_files", "read_workspace_file"):
            print("[Satou] Tool suara di luar allowlist.")
            return
        def available() -> bool:
            return (cancel is self._cancel and not cancel.is_set()
                    and getattr(self.settings, "assistant_enabled", True)
                    and getattr(self.settings, "voice_structured_router_enabled", False)
                    and getattr(self.settings, "structured_tool_router_enabled", False))

        try:
            if type(plan.arguments) is not dict:
                raise ToolValidationError("Invalid arguments")
            gateway = ToolPermissionGateway(registry, plan.tool, plan.arguments, available=available)
            preview = gateway.preview
        except (ValueError, TypeError):
            print("[Satou] Parameter tool tidak diizinkan.")
            return
        if (preview.tool == "read_workspace_file"
                and getattr(self.settings, "read_file_provenance_guard_enabled", False)):
            from satou.tools.file_provenance_s16 import allow_file_proposal
            grounding = allow_file_proposal(source_request, preview.tool, preview.arguments)
            if not grounding.accepted:
                print("[Satou] H16: path dalam rencana suara tidak disebutkan "
                      "jelas pada transkrip yang dikonfirmasi. Tool dibatalkan.")
                return
        print(f"[Satou] S10.4 usulan tool baca-saja: {preview.tool}")
        print(f"[Satou] Parameter: {preview.arguments!r}")
        print("[Satou] F8 atau ucapan YA tidak memberikan izin eksekusi.")
        self._terminal_editing = True
        try:
            answer = input("[Satou] Izinkan satu eksekusi? ketik YA > ")
        except (EOFError, OSError, KeyboardInterrupt):
            answer = ""
        finally:
            self._terminal_editing = False
        if not gateway.approve(preview, terminal_accepted=type(answer) is str and answer == "YA"):
            self.assistant.memory.audit_tool(preview.tool, "denied")
            print("[Satou] Tool dibatalkan.")
            return
        # Validate again inside registry.execute; no model text used as code.
        self.assistant.memory.audit_tool(preview.tool, "approved")
        try:
            result = gateway.execute(preview)
        except (ToolValidationError, ValueError, OSError, UnicodeError):
            self.assistant.memory.audit_tool(preview.tool, "failed")
            print("[Satou] Tool gagal dijalankan.")
            return
        self.assistant.memory.audit_tool(preview.tool, "completed")
        import json
        print("[Satou] Hasil tool nyata:")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    def _approve_voice_readonly_tool(self, cancel: threading.Event, plan) -> None:
        """Request terminal-only approval for a single read-only tool.

        Never accept a voice utterance or F8 as execution authorization.
        Keep approval on the main input thread; the microphone listener is
        ignored while terminal typing is active.
        """
        from satou.tools.permission_gateway import ToolPermissionGateway
        from satou.tools.registry import SafeToolRegistry, ToolValidationError
        if cancel is not self._cancel or cancel.is_set():
            return
        if (not getattr(self.settings, "assistant_enabled", True)
                or not getattr(self.settings, "voice_tool_execute", False)):
            return
        registry = SafeToolRegistry(self.settings.workspace)
        # Defense in depth: only the two original no-argument read-only tools.
        if (getattr(plan, "tool", None) not in ("system_status", "workspace_files") or
                getattr(plan, "arguments", None) != {} or
                not isinstance(getattr(plan, "description", None), str)):
            print("[Satou] Perintah tool tidak diizinkan pada S7.2.")
            return
        def available() -> bool:
            return (cancel is self._cancel and not cancel.is_set()
                    and getattr(self.settings, "assistant_enabled", True)
                    and getattr(self.settings, "voice_tool_execute", False))

        try:
            gateway = ToolPermissionGateway(registry, plan.tool, {}, available=available)
            preview = gateway.preview
        except ToolValidationError:
            print("[Satou] Parameter tool ditolak.")
            return
        print(f"[Satou] S7.2 rencana tool: {preview.tool} — {plan.description}")
        print("[Satou] BELUM dijalankan. Persetujuan hanya berlaku untuk permintaan ini.")
        print("[Satou] S7.2 persetujuan eksekusi baca-saja: ketik YA lalu Enter.")
        print("[Satou] F8, ucapan 'ya', dan gestur BUKAN persetujuan tool.")
        self._terminal_editing = True
        try:
            answer = input("[Satou] Eksekusi tool ini? YA / lainnya untuk batal > ")
        except (EOFError, OSError, KeyboardInterrupt):
            answer = ""
        finally:
            self._terminal_editing = False
        memory = getattr(self.assistant, "memory", None)
        def audit(decision: str) -> None:
            if memory is not None and hasattr(memory, "audit_tool"):
                try:
                    memory.audit_tool(preview.tool, decision)
                except Exception:
                    pass  # Audit errors must not change approval decisions.
        if not gateway.approve(preview, terminal_accepted=type(answer) is str and answer == "YA"):
            audit("denied")
            print("[Satou] Eksekusi tool dibatalkan; tidak ada tindakan.")
            return
        audit("approved")
        try:
            # Recheck after consent; never pass untrusted extra arguments.
            result = gateway.execute(preview)
        except Exception as exc:
            audit("failed")
            print(f"[Satou] Tool gagal: {type(exc).__name__}.")
            return
        audit("completed")
        if preview.tool == "system_status":
            print("[Satou] Status komputer (hasil tool nyata):")
            for field in ("os", "release", "python", "architecture"):
                value = result.get(field, "-")
                print(f"  {field}: {value}")
        else:
            print("[Satou] File workspace yang diizinkan:")
            names = result.get("files", [])
            for name in names:
                print(f"  - {name}")
            if not names:
                print("  (tidak ada file yang sesuai)")
            if result.get("truncated"):
                print("  (daftar dibatasi 100 file)")
        print("[Satou] S7.2 selesai: tool baca-saja dijalankan.")

    def _publish_guided_options(self, request_id=None, session=None, feed=None):
        """Fixed UI stage only. Text, cached answer and consent never cross IPC."""
        target = feed if feed is not None else getattr(self, "_visual_feed", None)
        sender = getattr(target, "publish_guided_options", None)
        old_id = getattr(self, "_capri_guided_offer_id", None)
        if session is None:
            self._capri_guided_offer_id = None
            if (old_id and callable(sender) and
                    getattr(self.settings, "capri_explanation_buttons", True) is True):
                sender(old_id, "off")
            return
        if type(request_id) is not str or session.stage not in {"choose", "full_offer"}:
            return
        self._capri_guided_offer_id = request_id
        # Display toggles must NEVER disable the underlying Guided session.
        # Users may still type an answer or confirm a F9 transcript.
        if (callable(sender) and
                getattr(self.settings, "capri_explanation_buttons", True) is True):
            sender(request_id, session.stage)

    def _speak_gui_answer(self, request_id, answer, cancel, feed,
                          *, user_text=None, reply_backend=None,
                          force_full=False):
        # ChatPanel has already received the FULL original answer.
        # force_full is ONLY for a locally resolved user choice: never
        # generate another model answer or start another guided question.
        if force_full:
            spoken, applied_mode = answer, "full"
        else:
            from satou.voice.capri_chat_speech_h39ne1f6 import plan_capri_chat_speech
            spoken, applied_mode = plan_capri_chat_speech(self.settings, answer)
            # Only a genuine managed typed-chat answer can open the pending
            # offer, not a workspace reply, F9 response, or tool/status message.
            if (feed is getattr(self, "_visual_feed", None)
                    and type(request_id) is str
                    and request_id.startswith("chat-")
                    and not request_id.startswith(("chat-ws-", "chat-voice-"))
                    and not cancel.is_set()):
                from satou.voice.capri_guided_speech_h39ne1f7 import (
                    start_guided_speech,
                )
                prepared = start_guided_speech(
                    self.settings, answer, now=time.monotonic(),
                    user_text=user_text)
                if prepared is not None:
                    spoken, self._capri_guided_speech_pending = prepared
                    self._publish_guided_options(
                        request_id, self._capri_guided_speech_pending, feed)
                    applied_mode = "guided"
            if (applied_mode in ("smart_summary", "chat_only", "guided")
                    and getattr(self.settings, "profile", False) is True):
                print("[H39-NE1F7] Capri typed chat speech=" + applied_mode)
        if not spoken or cancel.is_set():
            return
        answer = spoken
        # Already-generated text remains authoritative; only the supported
        # Supertonic speed is adjusted in a per-turn read-only overlay.
        from satou.voice.tts import tts_backend
        from satou.voice.voice_profiles import selected_piper_model
        audio_settings = self.settings
        if user_text is not None:
            from satou.voice.emotional_delivery_h39ne1f3 import delivery_plan
            audio_settings, cue = delivery_plan(self.settings, user_text)
            if cue not in ("neutral", "off") and getattr(self.settings, "profile", False):
                print("[H39-NE1F3] Capri speech delivery cue=" + cue)
        if reply_backend is not None:
            # This is a text-preserving, per-turn-only overlay for
            # unusually long Qwen privacy-local replies; never applied to
            # Groq, Satou, system confirmation, or short social chat.
            from satou.voice.local_reply_audio_pacing_h39ne1f4b import (
                smooth_local_capri_audio,
            )
            smoothed = smooth_local_capri_audio(
                audio_settings, reply_backend, answer)
            if smoothed is not audio_settings and getattr(self.settings, "profile", False):
                print("[H39-NE1F4B] Long local Capri audio: short chunks coalesced")
            audio_settings = smoothed
        backend = tts_backend(getattr(audio_settings, "tts_backend", "auto"),
                              selected_piper_model(audio_settings))
        if (getattr(self.settings, "character_id", "") == "capri"
                and backend == "supertonic" and reply_backend == "groq"
                and getattr(self.settings, "supertonic_cuda_python", "")):
            from satou.voice.runtime_style import voice_settings
            audio_settings = voice_settings(audio_settings, None, supertonic_use_cuda=True)
        live_supertonic = backend == "supertonic" and getattr(self.settings, "supertonic_live_stream", False)
        capri_audio = live_supertonic and getattr(self.settings, "character_id", "") == "capri"
        if not getattr(audio_settings, "llm_streaming", False) and not capri_audio:
            if audio_settings is self.settings:
                self._speak(answer, cancel)
            else:
                self._speak(answer, cancel, settings_override=audio_settings)
            return
        stream = None
        if live_supertonic:
            from satou.voice.supertonic_live import speak_supertonic_stream
            stream = speak_supertonic_stream
        elif backend == "piper" and getattr(self.settings, "tts_chunked", True):
            from satou.voice.live_stream import speak_token_stream
            from satou.voice.piper_backend import PIPER_ENGINE
            PIPER_ENGINE.load(selected_piper_model(self.settings))
            stream = speak_token_stream
        if stream is None:
            if audio_settings is self.settings:
                self._speak(answer, cancel)
            else:
                self._speak(answer, cancel, settings_override=audio_settings)
            return
        parts = []
        def on_chunk(piece):
            parts.append(piece)
            try:
                feed.publish_voice_text("voice.partial", request_id, " ".join(parts))
            except Exception:
                pass
        # Streaming TTS skips tts.speak/text_cleaner; normalize here too.
        # ChatPanel/Guided still own the original Markdown source.
        from satou.voice.markdown_speech_h39ne1f13 import (
            markdown_to_speech, needs_markdown_narration,
        )
        import re
        spoken_text = (markdown_to_speech(answer)
                       if needs_markdown_narration(answer) else answer)
        tokens = iter((spoken_text,)) if capri_audio else iter(re.findall(r"\S+\s*|\s+", spoken_text))
        stream(tokens, audio_settings, cancel,
               on_speaking=lambda: self.events.put(("speaking", None)),
               on_chunk=on_chunk, **({"completed_reply": True} if capri_audio else {}))

    def _process_gui_chat(self, request_id: str, text: str, cancel: threading.Event,
                          feed, *, avatar_scene=None, living_reply=None) -> None:
        """Run normal local text Q&A, with shared voice/GUI turn exclusion.

        Typed prompts never call the voice tool planner or command dispatcher.
        GUI validation forbids bang/slash overrides, so the default route
        remains local and deterministic clock/arithmetic answers still work.
        """
        try:
            if living_reply is not None:
                if cancel.is_set():
                    feed.publish_result(request_id, "Percakapan dibatalkan.", error=True)
                else:
                    feed.publish_chat_backend(request_id, "local")
                    feed.publish_result(request_id, living_reply)
                    try:
                        if self._await_confirmation_audio_idle() and not cancel.is_set():
                            self._speak_gui_answer(request_id, living_reply, cancel, feed,
                                                   user_text=text, force_full=True)
                    except Exception as exc:
                        if not cancel.is_set():
                            self.events.put(("warning", "TTS Living Companion gagal: " + type(exc).__name__))
                return
            if (getattr(self.settings, "character_id", "") == "capri"
                    and feed is not None and feed is self._visual_feed
                    and not request_id.startswith(("chat-ws-", "chat-voice-"))
                    and not cancel.is_set()):
                from satou.tools.capri_web_chat_h39ne1f14b import CapriWebChat

                if not hasattr(self, "_capri_web_chat"):
                    self._capri_web_chat = CapriWebChat()
                # The grounded extractor already generates the final text.
                # Avoid a second local Qwen inference (can cold-start slowly).
                web_reply = self._capri_web_chat.reply(
                    self.settings, request_id, text, cancel)
                if web_reply is not None:
                    # This web/tool reply never entered the consented Groq
                    # history. Clear older cloud dialogue so a later vague
                    # follow-up cannot resume an unrelated earlier topic.
                    if getattr(self._capri_web_chat, "recent", None) is not None:
                        from satou.core.groq_chat_gateway_h39 import (
                            clear_history_after_external_answer,
                        )
                        assistant = getattr(self, "assistant", None)
                        if assistant is not None:
                            clear_history_after_external_answer(assistant)
                    self._desktop_groq_turn = None
                    self._capri_recent_model_answer = None
                    self._capri_guided_speech_pending = None
                    self._publish_guided_options(feed=feed)
                    print("[H39-NE1F14B] Capri web turn handled")
                    feed.publish_result(
                        request_id,
                        ("Pencarian dibatalkan." if cancel.is_set()
                         else str(web_reply)),
                        error=cancel.is_set(),
                    )
                    try:
                        if not cancel.is_set() and self._await_confirmation_audio_idle():
                            self._speak_gui_answer(
                                request_id,
                                getattr(web_reply, "spoken", str(web_reply)),
                                cancel, feed, user_text=text, force_full=True,
                            )
                    except Exception as exc:
                        if not cancel.is_set():
                            self.events.put((
                                "warning", "TTS respons web Capri gagal: "
                                + type(exc).__name__))
                    return
            # Human follow-up to an outstanding guided spoken-answer offer.
            # It is resolved locally BEFORE avatar, Groq or Ollama routing.
            # Unrecognized text clears the offer and proceeds as new chat.
            if (getattr(self.settings, "character_id", "") == "capri"
                    and feed is self._visual_feed
                    and not request_id.startswith("chat-ws-")
                    and not cancel.is_set()):
                from satou.voice.capri_guided_speech_h39ne1f7 import (
                    resolve_guided_speech,
                )
                resolved = resolve_guided_speech(
                    self.settings,
                    getattr(self, "_capri_guided_speech_pending", None),
                    text, now=time.monotonic(),
                )
                self._capri_guided_speech_pending = (
                    resolved.next_session if resolved is not None else None)
                if resolved is None:
                    self._publish_guided_options(feed=feed)
                    from satou.voice.capri_guided_speech_h39ne1f7 import (
                        contextless_guided_followup,
                    )
                    missing = contextless_guided_followup(self.settings, text)
                    if missing:
                        feed.publish_chat_backend(request_id, "local-guided")
                        feed.publish_result(request_id, missing)
                        if not cancel.is_set() and self._await_confirmation_audio_idle():
                            self._speak_gui_answer(
                                request_id, missing, cancel, feed,
                                user_text=text, force_full=True)
                        return
                if resolved is not None:
                    self._publish_guided_options(
                        request_id, resolved.next_session, feed)
                    feed.publish_chat_backend(request_id, "local-guided")
                    feed.publish_result(
                        request_id, resolved.displayed,
                        guided_replay=resolved.choice == "full")
                    if getattr(self.settings, "profile", False) is True:
                        print("[H39-NE1F7] Capri spoken choice=" + resolved.choice)
                    try:
                        if (not cancel.is_set()
                                and self._await_confirmation_audio_idle()):
                            if not cancel.is_set():
                                self._speak_gui_answer(
                                    request_id, resolved.spoken, cancel, feed,
                                    user_text=text, force_full=True,
                                )
                    except Exception as exc:
                        if not cancel.is_set():
                            self.events.put((
                                "warning", "TTS pilihan Capri gagal: "
                                + type(exc).__name__))
                    return
            else:
                self._capri_guided_speech_pending = None
                self._publish_guided_options(feed=feed)
            # "Kesimpulannya" should answer from the immediately preceding
            # model reply, without another LLM call or an extra offer.
            if (getattr(self.settings, "character_id", "") == "capri"
                    and feed is getattr(self, "_visual_feed", None)
                    and not cancel.is_set()):
                prior = getattr(self, "_capri_recent_model_answer", None)
                norm = " ".join(text.strip(" \t\r\n.,!?").casefold().split())
                requested_summary = norm in {
                    "kesimpulannya", "kesimpulan", "ringkasnya", "singkatnya",
                    "intinya", "simpulkan", "jadi kesimpulannya",
                    "hasilnya", "apa hasilnya",
                }
                if requested_summary and isinstance(prior, tuple) and len(prior) == 2:
                    answer_text, at = prior
                    if 0 <= time.monotonic() - at <= 300.0:
                        from satou.voice.capri_guided_speech_h39ne1f7 import (
                            extract_companion_conclusion,
                        )
                        concise = extract_companion_conclusion(answer_text)
                        if concise:
                            feed.publish_chat_backend(request_id, "local-conclusion")
                            feed.publish_result(request_id, concise)
                            if (not cancel.is_set()
                                    and self._await_confirmation_audio_idle()):
                                self._speak_gui_answer(
                                    request_id, concise, cancel, feed,
                                    user_text=text, force_full=True)
                            return
                self._capri_recent_model_answer = None
            from satou.core.groq_chat_gateway_h39 import (
                state as groq_state, process_typed_turn, process_local_only_turn,
                cloud_text_allowed,
            )
            session = groq_state(self.assistant)
            cloud_activity = ""
            activity_backup = None
            # Positions stay local. In Groq mode, activity chat sends the
            # user message through the normal opt-in gateway without the snapshot.
            if (getattr(self.settings, "character_id", "") == "capri"
                    and feed is self._visual_feed and
                    not cancel.is_set()):
                from satou.core.capri_avatar_presence_h39ne1f2 import (
                    ACTIVITY_PROGRESSION, activity_fallback, activity_followup,
                    continues_activity, grounded_avatar_reply, is_repeated_activity,
                    question_type,
                )
                previous_at = getattr(
                    self, "_capri_avatar_last_reply_at", -1.0)
                recent = (0 <= previous_at and
                          time.monotonic() - previous_at <= 90.0)
                kind = question_type(text, recent_presence=recent)
                followup = activity_followup(text) if not kind else ""
                previous_kind = getattr(self, "_capri_avatar_last_kind", "") if recent else ""
                if continues_activity(followup, previous_kind):
                    kind = followup
                elif kind == "activity" and is_repeated_activity(previous_kind):
                    kind = "repeat_activity"
                conversational = kind in ACTIVITY_PROGRESSION or kind in (
                    "activity", "dock_enjoyment", "enjoyment", "agreement", "skeptical")
                if (conversational and session.active and cloud_text_allowed(text)
                        and not request_id.startswith("chat-ws-")):
                    recent_cloud = session.history[-2:]
                    previous_cloud = recent_cloud[0]["content"] if len(recent_cloud) == 2 else ""
                    cloud_kind = question_type(previous_cloud) or activity_followup(previous_cloud)
                    if continues_activity(kind, cloud_kind):
                        cloud_activity = kind
                previous_reply = getattr(self, "_capri_avatar_last_reply", None)
                local_answer = None
                if kind not in ACTIVITY_PROGRESSION:
                    local_answer = grounded_avatar_reply(
                        text, avatar_scene, request_id=request_id,
                        recent_presence=recent,
                        previous_reply=previous_reply,
                    )
                if conversational and local_answer is None:
                    fallback_kind = kind
                    if kind == "enjoyment" and avatar_scene == ("seated", "dock"):
                        fallback_kind = "dock_short"
                    local_answer = activity_fallback(fallback_kind, previous_reply=previous_reply)
                if cloud_activity:
                    activity_backup = local_answer
                elif local_answer:
                    self._capri_avatar_last_reply_at = time.monotonic()
                    self._capri_avatar_last_kind = kind
                    if cancel.is_set():
                        feed.publish_result(request_id, "Balasan dibatalkan.", error=True)
                        return
                    from satou.core.groq_chat_gateway_h39 import (
                        clear_history_after_external_answer,
                    )
                    clear_history_after_external_answer(self.assistant)
                    self._capri_avatar_last_reply = local_answer
                    feed.publish_chat_backend(request_id, "local-avatar")
                    feed.publish_result(request_id, local_answer)
                    try:
                        if (not cancel.is_set()
                                and self._await_confirmation_audio_idle()):
                            if not cancel.is_set():
                                self._speak_gui_answer(
                                    request_id, local_answer, cancel, feed,
                                    user_text=text)
                    except Exception:
                        if not cancel.is_set():
                            self.events.put((
                                "warning", "TTS avatar lokal tidak tersedia."))
                    return
                if not cloud_activity:
                    self._capri_avatar_last_reply_at = -1.0

                # The user's standalone dock statement is a social remark,
                # not an OS/location question. A fixed LOCAL acknowledgement
                # avoids prompt-only reliability problems; it never claims to
                # see the avatar or know any screen/app/window content.
                from satou.core.capri_dock_ack_h39ne1f4c import local_dock_ack
                dock_ack = local_dock_ack(text, request_id)
                if dock_ack:
                    if cancel.is_set():
                        feed.publish_result(
                            request_id, "Balasan dibatalkan.", error=True)
                        return
                    from satou.core.groq_chat_gateway_h39 import (
                        clear_history_after_external_answer,
                    )
                    clear_history_after_external_answer(self.assistant)
                    print("[H39-NE1F4C] typed Capri dock acknowledgement backend=local")
                    feed.publish_chat_backend(request_id, "local")
                    feed.publish_result(request_id, dock_ack)
                    try:
                        if (not cancel.is_set()
                                and self._await_confirmation_audio_idle()):
                            if not cancel.is_set():
                                self._speak_gui_answer(
                                    request_id, dock_ack, cancel, feed,
                                    user_text=text)
                    except Exception:
                        if not cancel.is_set():
                            self.events.put((
                                "warning", "TTS respons dock lokal tidak tersedia."))
                    return

            # GUI text uses the owner-confirmed route. Consented Mic transcripts
            # use the same privacy gateway after local handling; tools and research stay local.
            if getattr(self.settings, "character_id", "") == "capri":
                print("[H39-NE1D.1] typed Capri route: " +
                      ("groq_active" if session.active else
                       "qwen_local_only" if session.local_only else "legacy_ollama"))
            if activity_backup is not None and (cancel.is_set() or not session.active):
                feed.publish_result(request_id, "Balasan dibatalkan.", error=True)
                return
            if (getattr(self.settings, "character_id", "") == "capri"
                    and not request_id.startswith("chat-ws-")
                    and (session.active or session.local_only)):
                from satou.core.capri_technical_prose_h39ne1f12 import (
                    prose_for_capri_technical_answer,
                )
                if activity_backup is not None:
                    answer, backend = process_typed_turn(
                        self.assistant, text, cancel=cancel,
                        unavailable_reply=activity_backup)
                else:
                    answer, backend = (
                        process_typed_turn(self.assistant, text, cancel=cancel)
                        if session.active else
                        process_local_only_turn(self.assistant, text, cancel=cancel)
                    )
                if cancel.is_set() or backend == "cancelled":
                    feed.publish_result(request_id, "Balasan dibatalkan.", error=True)
                    return
                if not answer.strip():
                    feed.publish_result(request_id, "Respons kosong.", error=True)
                    return
                answer = prose_for_capri_technical_answer(
                    self.settings, text, answer)
                from satou.core.capri_companion_compact_c1 import compact_companion_reply
                answer = compact_companion_reply(
                    text, answer, character_id="capri")
                if cloud_activity:
                    self._capri_avatar_last_reply_at = time.monotonic()
                    self._capri_avatar_last_kind = cloud_activity
                    self._capri_avatar_last_reply = answer
                print("[H39-NE1D.1] typed Capri reply backend=" + backend)
                feed.publish_chat_backend(request_id, backend)
                feed.publish_result(request_id, answer)
                # Explicit database recall is not a model answer and must
                # not survive as a stale summary after a correction.
                self._capri_recent_model_answer = (
                    None if backend in ("local-capri-memory", "local-avatar")
                    else (answer, time.monotonic()))
                try:
                    if not cancel.is_set() and self._await_confirmation_audio_idle():
                        if not cancel.is_set():
                            self._speak_gui_answer(request_id, answer, cancel, feed,
                                                   user_text=text, reply_backend=backend)
                except Exception as exc:
                    if not cancel.is_set():
                        self.events.put(("warning", "TTS chat Groq gagal: "
                                         + type(exc).__name__))
                return
            # Guided mode must first obtain the COMPLETE visible answer
            # before offering a choice. Retain the existing live model/audio
            # streaming path for all other modes.
            from satou.voice.capri_guided_speech_h39ne1f7 import guided_enabled
            from satou.core.capri_technical_prose_h39ne1f12 import (
                technical_prose_required, prose_for_capri_technical_answer,
            )
            if (not technical_prose_required(self.settings, text)
                    and not guided_enabled(self.settings)
                    # Capri's concise presentation pass requires the completed
                    # answer; retain early streaming for Satou only.
                    and getattr(self.settings, "character_id", "") == "satou"
                    and getattr(self.settings, "tts_backend", "") == "supertonic"
                    and getattr(self.settings, "llm_streaming", False)
                    and getattr(self.settings, "supertonic_live_stream", False)
                    and not cancel.is_set()
                    and self._await_confirmation_audio_idle()):
                from satou.voice.gui_stream import run_gui_stream
                spoken = []
                def on_chunk(piece):
                    spoken.append(piece)
                    try:
                        feed.publish_voice_text("voice.partial", request_id, " ".join(spoken))
                    except Exception:
                        pass
                run_gui_stream(
                    self.assistant, text, self.settings, cancel,
                    lambda answer, **kw: feed.publish_result(request_id, answer, **kw),
                    lambda: self.events.put(("speaking", None)),
                    on_chunk, lambda message: self.events.put(("warning", message)))
                return
            chunks = self.assistant.reply_stream(
                text, cancel=cancel,
                voice_concise=(
                    getattr(self.settings, "character_id", "") == "capri"),
            )
            answer = "".join(chunks)
            if not cancel.is_set():
                answer = prose_for_capri_technical_answer(
                    self.settings, text, answer)
                if getattr(self.settings, "character_id", "") == "capri":
                    from satou.core.capri_companion_compact_c1 import (
                        compact_companion_reply,
                    )
                    answer = compact_companion_reply(
                        text, answer, character_id="capri")
            if cancel.is_set():
                feed.publish_result(request_id, "Pertanyaan teks dibatalkan.", error=True)
            elif answer.strip():
                # The visible answer is final independently of audio. Deliver it
                # before synthesis, and keep the same active turn until playback
                # completes (or ESC cancels it). Never run the model twice.
                feed.publish_result(request_id, answer)
                if getattr(self.settings, "character_id", "") == "capri":
                    self._capri_recent_model_answer = (answer, time.monotonic())
                try:
                    if not cancel.is_set() and self._await_confirmation_audio_idle():
                        if not cancel.is_set():
                            self._speak_gui_answer(request_id, answer, cancel, feed, user_text=text)
                    elif not cancel.is_set():
                        self.events.put(("warning", "Audio konfirmasi masih aktif; "
                                         "jawaban teks tidak dibacakan."))
                except Exception as exc:
                    # Audio failure must not overwrite a valid chat.result or
                    # turn it into a second, contradictory chat.error.
                    if not cancel.is_set():
                        self.events.put(("warning", "TTS chat teks gagal: " +
                                         type(exc).__name__))
            else:
                feed.publish_result(request_id, "Respons model kosong.", error=True)
        except Exception as exc:
            if cancel.is_set():
                feed.publish_result(request_id, "Pertanyaan teks dibatalkan.", error=True)
            else:
                feed.publish_result(request_id, "Model belum dapat menjawab: " +
                                    type(exc).__name__, error=True)
        finally:
            # Only an in-flight Groq/Capri typed turn may be cancelled by
            # Groq OFF; never retain a stale marker into later F9 voice or
            # Workspace work.
            if getattr(self, "_desktop_groq_turn", None) == request_id:
                self._desktop_groq_turn = None
            self.events.put(("done", cancel))

    def _process_gui_research(self, request_id, question, cancel, feed):
        from satou.tools.web_manager import search_with_consent

        try:
            notices = []
            if cancel.is_set():
                return
            results = search_with_consent(
                question, self.settings, exact_query=True,
                approve=lambda _: "YA" if not cancel.is_set() else "",
                emit=notices.append,
            )
            if cancel.is_set():
                return
            if not results:
                feed.publish_result(request_id, notices[-1] if notices else
                                    "Hasil web yang relevan belum ditemukan.", error=True)
                return
            answer = self.assistant.reply_with_web(question, results, cancel=cancel)
            if not cancel.is_set():
                sources = "\n".join(f"[{index}] {row.url}" for index, row in enumerate(results, 1))
                feed.publish_result(request_id, f"{answer}\n\nSumber yang ditemukan\n{sources}")
        except Exception as exc:
            if not cancel.is_set():
                feed.publish_result(request_id, f"Riset web gagal: {type(exc).__name__}.", error=True)
        finally:
            if cancel.is_set():
                feed.publish_result(request_id, "Riset dibatalkan.", error=True)
            self.events.put(("done", cancel))

    def _handle_character_switch(self, payload):
        # The UI can request identity only; the main loop decides. No tool
        # approval, model reload, inference, or speech starts on this path.
        if not isinstance(payload, tuple) or len(payload) != 4:
            return
        ident, current, target, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        import json
        from satou.desktop_bridge.voice_feed import validate_character_request
        try:
            valid = validate_character_request(json.dumps({
                "version": 1, "type": "character.switch", "request_id": ident,
                "payload": {"from_character": current, "target": target},
            }))
        except (TypeError, ValueError):
            return
        if valid != (ident, current, target):
            return
        active = getattr(self.settings, "character_id", "")
        if active not in {"satou", "capri"}:
            return

        def result(ok, character, message):
            return feed.publish_character_result(ident, character, ok, message)

        if current != active:
            result(False, active, "Karakter sesi sudah berubah.")
            return
        if (self.phase != VoicePhase.IDLE or self._terminal_editing
                or self._pending_transcript is not None or self._pending_correction is not None
                or (self._worker is not None and self._worker.is_alive())
                or (self._confirmation_worker is not None and self._confirmation_worker.is_alive())):
            result(False, active, "Karakter belum dapat diganti. Selesaikan respons atau tekan ESC dahulu.")
            return
        if target == active:
            result(True, active, "Karakter sudah aktif.")
            return
        try:
            prepared = self.assistant.prepare_character_switch(target)
        except Exception as exc:
            print(f"[Satou] Character switch gagal ({type(exc).__name__}).")
            result(False, active, "Profil karakter tidak dapat dibuka.")
            return
        # Queue acceptance before committing. The authoritative event loop
        # cannot process a new GUI chat or mic event between these steps.
        if not result(True, target, "Karakter berhasil diganti."):
            return
        # Consent is scoped to one character session. Never carry a Groq
        # session/history into Satou or back to Capri without a fresh click.
        from satou.core.groq_chat_gateway_h39 import reset as reset_groq
        reset_groq(self.assistant)
        self.settings = self.assistant.activate_character(prepared)
        self._capri_guided_speech_pending = None
        self._capri_recent_model_answer = None
        self._publish_guided_options()
        self._cancel = threading.Event()
        self._pending_transcript = None
        self._pending_correction = None
        self._confirmation_prompt_started = None
        print(f"[Satou] Active character: {self.settings.name} | Supertonic | preset={target}")

    def _handle_facts(self, payload):
        if not isinstance(payload, tuple) or len(payload) != 3:
            return
        ident, data, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        import json
        import sqlite3
        from satou.memory.legacy_facts_admin import validate_facts_request
        try:
            request = validate_facts_request(json.dumps({
                "version": 1, "type": "facts.request",
                "request_id": ident, "payload": data,
            }, ensure_ascii=False))
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return
        if request is None or getattr(self.settings, "character_id", "") not in {"satou", "capri"}:
            return

        def respond(ok, message, profile=None):
            try:
                feed.publish_facts_result(ident, data["character"], data["owner"],
                                          ok, message, profile)
            except Exception:
                pass

        if (self.phase != VoicePhase.IDLE or self._terminal_editing
                or self._pending_transcript is not None or self._pending_correction is not None
                or (self._worker is not None and self._worker.is_alive())
                or (self._confirmation_worker is not None and self._confirmation_worker.is_alive())):
            respond(False, "Selesaikan respons terlebih dahulu atau tekan ESC.")
            return
        try:
            profile = self.assistant.manage_legacy_facts(data)
        except (ValueError, sqlite3.Error, OSError) as exc:
            respond(False, str(exc)[:150] if isinstance(exc, ValueError)
                    else "Database fakta lama tidak tersedia.")
            return
        respond(True, {"list": "Daftar fakta diperbarui.",
                       "edit": "Fakta lama berhasil diperbarui.",
                       "delete": "Fakta lama berhasil dihapus."}[data["action"]], profile)

    def _workspace_idle(self):
        return (self.phase == VoicePhase.IDLE and not self._terminal_editing
                and self._pending_transcript is None
                and self._pending_correction is None
                and (self._worker is None or not self._worker.is_alive())
                and (self._confirmation_worker is None
                     or not self._confirmation_worker.is_alive()))

    def _offer_workspace_intent(self, data, feed, chat_id=None):
        from uuid import uuid4
        if feed is None or feed is not self._visual_feed or not self._workspace_idle():
            return False
        action = data["action"]
        if action == "help":
            message = ("Buka Workspace untuk memilih item atau masukkan satu judul. "
                       "Agenda/pengingat memakai 'pada YYYY-MM-DD HH:MM'; "
                       "agenda juga memakai 'sampai YYYY-MM-DD HH:MM'.")
        else:
            message = ("Membuka Workspace." if action == "open"
                       else "Tinjau perubahan di pratinjau Workspace.")
        if chat_id:
            feed.publish_result(chat_id, message)
        else:
            print(f"[Satou] {message}")
        ident = "productivity-" + uuid4().hex
        if action == "open":
            feed.publish_productivity_result(ident, True, message,
                                             {"open_category": data["category"]})
        elif action == "create":
            self._handle_workspace_change((ident, data, feed), offer=True)
        return True

    def _handle_reminder_delivery(self, ident, data, feed):
        import os
        import sqlite3
        from satou.productivity.notifications import ReminderDelivery

        if (os.getenv("SATOU_REMINDER_NOTIFICATIONS") != "1"
                or not getattr(self.settings, "assistant_enabled", True)):
            feed.publish_productivity_result(ident, False, "Notifikasi nonaktif.")
            return
        if getattr(self, "_reminder_delivery", None) is None:
            self._reminder_delivery = ReminderDelivery(self.settings.data_dir)
        try:
            if data["action"] == "notification.poll":
                result = self._reminder_delivery.poll() if self._workspace_idle() else {}
            else:
                result = self._reminder_delivery.shown(data["ticket"])
        except (ValueError, OSError, sqlite3.Error):
            feed.publish_productivity_result(ident, False, "Notifikasi tidak dapat dikonfirmasi.")
            return
        feed.publish_productivity_result(ident, True, "", result)

    def _handle_workspace_change(self, payload, *, offer=False):
        import sqlite3
        from satou.productivity.workspace import WorkspaceChanges

        ident, data, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        if data["action"] in ("notification.poll", "notification.shown"):
            self._handle_reminder_delivery(ident, data, feed)
            return
        if not getattr(self.settings, "assistant_enabled", True) or not self._workspace_idle():
            if getattr(self, "_workspace_changes", None):
                self._workspace_changes.clear()
            feed.publish_productivity_result(ident, False, "Workspace sedang tidak tersedia.")
            return
        if getattr(self, "_workspace_changes", None) is None:
            self._workspace_changes = WorkspaceChanges(self.settings.data_dir)
        try:
            result = self._workspace_changes.handle(data)
        except (ValueError, OverflowError, OSError, sqlite3.Error) as exc:
            message = str(exc) if isinstance(exc, ValueError) else "Perubahan tidak dapat disimpan."
            if offer:
                feed.publish_productivity_result(ident, True, message, {"offer_error": True})
            else:
                feed.publish_productivity_result(ident, False, message)
            return
        if offer:
            result["offer"] = True
        message = ("Perubahan disimpan." if result["saved"] else "Perubahan dibatalkan."
                   ) if "saved" in result else "Tinjau perubahan."
        feed.publish_productivity_result(ident, True, message, result)

    def _handle_productivity_request(self, payload):
        """H35-E: explicitly requested, read-only desktop list while idle."""
        if not isinstance(payload, tuple) or len(payload) != 5:
            return
        ident, category, offset, month_delta, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        from satou.productivity.desktop_read import (
            REQUEST_ID, CATEGORIES, snapshot,
        )
        if (type(ident) is not str or not REQUEST_ID.fullmatch(ident)
                or type(category) is not str or category not in CATEGORIES
                or type(offset) is not int or not 0 <= offset <= 10000
                or type(month_delta) is not int or not -12 <= month_delta <= 12
                or (category != "calendar" and month_delta != 0)):
            return

        def respond(ok, message, data=None):
            try:
                feed.publish_productivity_result(ident, ok, message, data)
            except Exception:
                pass

        if not getattr(self.settings, "assistant_enabled", True):
            respond(False, "Mode Assistant nonaktif.")
            return
        if not self._workspace_idle():
            respond(False, "Selesaikan respons suara terlebih dahulu.")
            return
        import sqlite3
        try:
            data = snapshot(self.settings.data_dir, category,
                            offset=offset, month_delta=month_delta)
        except (ValueError, sqlite3.Error, OSError) as exc:
            respond(False, str(exc)[:160] if isinstance(exc, ValueError)
                    else "Database Productivity tidak dapat dibaca.")
            return
        respond(True, "Data lokal ditampilkan (baca-saja).", data)

    def _handle_suggestions(self, payload):
        """Single authoritative idle-only GUI memory review operation."""
        if not isinstance(payload, tuple) or len(payload) != 3:
            return
        ident, data, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        import json
        import sqlite3
        from satou.memory.suggestions_gui import validate_suggestions_request
        try:
            valid = validate_suggestions_request(json.dumps({
                "version": 1, "type": "suggestions.request",
                "request_id": ident, "payload": data,
            }, ensure_ascii=False))
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return
        if valid is None or getattr(self.settings, "character_id", "") not in {"satou", "capri"}:
            return

        def respond(ok, message, profile=None):
            try:
                feed.publish_suggestions_result(
                    ident, data["character"], ok, message, profile)
            except Exception:
                pass

        if (self.phase != VoicePhase.IDLE or self._terminal_editing
                or self._pending_transcript is not None or self._pending_correction is not None
                or (self._worker is not None and self._worker.is_alive())
                or (self._confirmation_worker is not None and self._confirmation_worker.is_alive())):
            respond(False, "Selesaikan respons terlebih dahulu atau tekan ESC.")
            return
        try:
            profile = self.assistant.manage_memory_suggestions_gui(data)
        except (ValueError, sqlite3.Error, OSError) as exc:
            respond(False, str(exc)[:180] if isinstance(exc, ValueError)
                    else "Database usulan memori tidak tersedia.")
            return
        respond(True, {"list": "Daftar usulan memori diperbarui.",
                       "approve": "Usulan disimpan di Shared Memory Library.",
                       "dismiss": "Usulan ditolak dan tidak akan muncul kembali."}[data["action"]], profile)

    def _handle_perception(self, payload):
        """Review a tentative perception only while runtime is idle."""
        if not isinstance(payload, tuple) or len(payload) != 3:
            return
        ident, data, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        import json
        import sqlite3
        from satou.memory.perception_gui import validate_perception_request
        try:
            valid = validate_perception_request(json.dumps({
                "version": 1, "type": "perception.request",
                "request_id": ident, "payload": data,
            }, ensure_ascii=False))
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return
        if (valid is None or
                getattr(self.settings, "character_id", "") not in {"satou", "capri"}):
            return

        def respond(ok, message, profile=None):
            try:
                feed.publish_perception_result(
                    ident, data["character"], ok, message, profile)
            except Exception:
                pass

        if (self.phase != VoicePhase.IDLE or self._terminal_editing
                or self._pending_transcript is not None
                or self._pending_correction is not None
                or (self._worker is not None and self._worker.is_alive())
                or (self._confirmation_worker is not None and
                    self._confirmation_worker.is_alive())):
            respond(False, "Selesaikan respons dahulu atau tekan ESC.")
            return
        try:
            profile = self.assistant.manage_perception_review_gui(data)
        except (ValueError, sqlite3.Error, OSError) as exc:
            respond(False, str(exc)[:180] if isinstance(exc, ValueError)
                    else "Perception Ledger tidak tersedia.")
            return
        respond(True, "Daftar dugaan sementara diperbarui."
                if data["action"] == "list" else
                "Persepsi terpilih telah ditolak.", profile)

    def _handle_capri_manual_memory(self, payload):
        """One managed, idle GUI action; not accessible via model/tool/chat."""
        if not isinstance(payload, tuple) or len(payload) != 3:
            return
        ident, data, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        import json
        import sqlite3
        from satou.memory.capri_manual_consent_h39ne1e7k import (
            CapriMemoryConsent, validate_capri_memory_request,
        )
        try:
            valid = validate_capri_memory_request(json.dumps({
                "version": 1, "type": "caprimem.request",
                "request_id": ident, "payload": data,
            }, ensure_ascii=False))
        except (TypeError, ValueError, UnicodeError):
            return
        if valid is None or getattr(self.settings, "character_id", "") != "capri":
            # Never acknowledge as successful when an identity or schema
            # check fails. No payload content is logged.
            print("[H39-CAPRI-MEM] request_rejected=invalid_schema_or_character",
                  flush=True)
            return

        def respond(ok, message, profile=None):
            # Request ID and status only: never log fact, secret, token or
            # confirmation challenge. This diagnostic locates missing ACKs.
            stage = profile.get("stage", "none") if type(profile) is dict else "none"
            result = "accepted" if ok else "rejected"
            try:
                delivered = feed.publish_capri_memory_result(
                    ident, ok, message, profile,
                )
                print("[H39-CAPRI-MEM] action=" + data["action"]
                      + " stage=" + str(stage) + " result=" + result
                      + " ack=" + ("queued" if delivered else "unavailable"),
                      flush=True)
            except Exception:
                print("[H39-CAPRI-MEM] result=ack_failed", flush=True)

        if data["action"] == "cancel":
            controller = getattr(self, "_capri_manual_memory_ui", None)
            if controller is not None:
                controller.clear()
            respond(True, "Ulasan dibatalkan.", {"stage": "cancelled"})
            return

        if (self.phase != VoicePhase.IDLE or self._terminal_editing
                or self._pending_transcript is not None
                or self._pending_correction is not None
                or (self._worker is not None and self._worker.is_alive())
                or (self._confirmation_worker is not None and
                    self._confirmation_worker.is_alive())):
            controller = getattr(self, "_capri_manual_memory_ui", None)
            if controller is not None:
                controller.clear()
            respond(False, "Capri sedang sibuk; tunggu sesi selesai.")
            return

        try:
            controller = getattr(self, "_capri_manual_memory_ui", None)
            if data["action"] == "audit" and controller is None:
                # A first-time owner audit is strictly read-only: unlike
                # CapriMemoryConsent.__init__, it must not CREATE the manual
                # SQLite file or run schema initialization implicitly.
                from satou.memory.capri_memory_audit_c3c import (
                    audit_capri_memory_sources,
                )
                profile = audit_capri_memory_sources(self.settings.data_dir)
            else:
                if controller is None:
                    controller = CapriMemoryConsent(
                        self.settings.data_dir / "capri_manual_context.db"
                    )
                    self._capri_manual_memory_ui = controller
                profile = controller.handle(data, character="capri")
        except (ValueError, PermissionError, TypeError, KeyError,
                sqlite3.Error, OSError) as exc:
            controller = getattr(self, "_capri_manual_memory_ui", None)
            if controller is not None:
                controller.clear()
            from satou.memory.capri_memory_messages_c3b import (
                memory_error_message,
            )
            code = str(exc) if type(exc) is ValueError else ""
            respond(False, memory_error_message(code))
            return
        respond(True, "Keputusan lokal Capri diperbarui.", profile)

    def _handle_desktop_correction(self, payload):
        """Owner-only, idle, one-shot Memory Library correction review.

        This is a *local GUI* operation, never an AI tool, voice command,
        cloud request or automatic update to the real memory retrieval path.
        """
        if not isinstance(payload, tuple) or len(payload) != 3:
            return
        ident, data, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        import json
        import sqlite3
        from satou.memory.desktop_correction_h39ne1e6b import (
            validate_correction_request, DesktopCorrectionController,
        )
        from satou.memory.trusted_correction_h39ne1e6a import LocalCorrectionLedger
        try:
            valid = validate_correction_request(json.dumps({
                "version": 1, "type": "correction.request",
                "request_id": ident, "payload": data,
            }, ensure_ascii=False))
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
            return
        current = getattr(self.settings, "character_id", "")
        if (valid is None or current not in {"satou", "capri"}
                or data["character"] != current):
            return

        def respond(ok, message, profile=None):
            try:
                feed.publish_correction_result(ident, current, ok, message, profile)
            except Exception:
                pass

        # Cancellation can invalidate a pending human challenge even during
        # a voice interruption. It never touches SQLite.
        if data["action"] == "cancel":
            controller = getattr(self, "_desktop_correction_ui", None)
            if controller is not None:
                controller.clear()
            respond(True, "Ulasan dibatalkan.", {"stage": "cancelled"})
            return
        if (self.phase != VoicePhase.IDLE or self._terminal_editing
                or self._pending_transcript is not None or self._pending_correction is not None
                or (self._worker is not None and self._worker.is_alive())
                or (self._confirmation_worker is not None and
                    self._confirmation_worker.is_alive())):
            controller = getattr(self, "_desktop_correction_ui", None)
            if controller is not None:
                controller.clear()
            respond(False, "Selesaikan respons terlebih dahulu atau tekan ESC.")
            return
        try:
            controller = getattr(self, "_desktop_correction_ui", None)
            if controller is None:
                controller = DesktopCorrectionController(
                    LocalCorrectionLedger(self.assistant.memory.path))
                self._desktop_correction_ui = controller
            profile = controller.handle(data, character=current)
        except (ValueError, TypeError, KeyError, sqlite3.Error, OSError):
            controller = getattr(self, "_desktop_correction_ui", None)
            if controller is not None:
                controller.clear()
            respond(False, "Ulasan ditolak atau catatan berubah. Muat ulang.")
            return
        respond(True, "Data lokal diperbarui.", profile)

    def _handle_library(self, payload):
        if not isinstance(payload, tuple) or len(payload) != 3:
            return
        ident, data, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        import json
        import sqlite3
        from satou.memory.structured_memory import validate_library_request
        try:
            valid = validate_library_request(json.dumps({
                "version": 1, "type": "library.request", "request_id": ident,
                "payload": data,
            }, ensure_ascii=False))
        except (TypeError, ValueError, OverflowError, RecursionError):
            return
        if valid is None or getattr(self.settings, "character_id", "") not in {"satou", "capri"}:
            return

        def respond(ok, message, profile=None):
            try:
                feed.publish_library_result(
                    ident, data["character"], data["scope"], ok, message, profile)
            except Exception:
                pass

        if (self.phase != VoicePhase.IDLE or self._terminal_editing
                or self._pending_transcript is not None or self._pending_correction is not None
                or (self._worker is not None and self._worker.is_alive())
                or (self._confirmation_worker is not None and self._confirmation_worker.is_alive())):
            respond(False, "Selesaikan respons terlebih dahulu atau tekan ESC.")
            return
        try:
            profile = self.assistant.manage_structured_memory(data)
        except (ValueError, sqlite3.Error, OSError) as exc:
            if isinstance(exc, ValueError):
                respond(False, str(exc)[:150])
            else:
                respond(False, "Database memori tidak tersedia.")
            return
        messages = {"list": "Daftar memori diperbarui.",
                    "add": "Memori disimpan.",
                    "edit": "Memori diperbarui.",
                    "delete": "Memori dihapus."}
        respond(True, messages[data["action"]], profile)

    def _handle_memory(self, payload):
        if not isinstance(payload, tuple) or len(payload) != 3:
            return
        ident, data, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        import json
        import sqlite3
        from satou.memory.character_context import validate_memory_request
        try:
            valid = validate_memory_request(json.dumps({
                "version": 1, "type": "memory.request", "request_id": ident,
                "payload": data,
            }))
        except (TypeError, ValueError, OverflowError, RecursionError):
            return
        if valid is None or getattr(self.settings, "character_id", "") not in {"satou", "capri"}:
            return

        def respond(ok, message, profile=None):
            try:
                feed.publish_memory_result(ident, data["character"], ok, message, profile)
            except Exception:
                pass

        if (self.phase != VoicePhase.IDLE or self._terminal_editing
                or self._pending_transcript is not None or self._pending_correction is not None
                or (self._worker is not None and self._worker.is_alive())
                or (self._confirmation_worker is not None and self._confirmation_worker.is_alive())):
            respond(False, "Selesaikan respons atau tekan ESC dahulu.")
            return
        try:
            profile = self.assistant.manage_character_context(data["character"], data["action"])
        except (ValueError, OSError, sqlite3.Error):
            respond(False, "Penyimpanan konteks tidak tersedia.")
            return
        message = {"load": "Konteks dimuat.", "enable": "Penyimpanan dimulai dari respons berikutnya.",
                   "disable": "Penyimpanan nonaktif dan konteks dihapus.",
                   "clear": "Konteks percakapan dihapus."}[data["action"]]
        respond(True, message, profile)

    def _handle_personality(self, payload):
        if not isinstance(payload, tuple) or len(payload) != 3:
            return
        ident, data, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        import json
        from satou.core.personality_profiles import (
            validate_personality_request, personality_path, process_personality,
        )
        try:
            valid = validate_personality_request(json.dumps({
                "version": 1, "type": "persona.request", "request_id": ident,
                "payload": data,
            }))
        except (TypeError, ValueError, OverflowError, RecursionError):
            return
        if valid is None or getattr(self.settings, "character_id", "") not in {"satou", "capri"}:
            return

        def respond(ok, message, profile=None):
            try:
                feed.publish_personality_result(ident, data["character"], ok, message, profile)
            except Exception:
                pass

        if (self.phase != VoicePhase.IDLE or self._terminal_editing
                or self._pending_transcript is not None or self._pending_correction is not None
                or (self._worker is not None and self._worker.is_alive())
                or (self._confirmation_worker is not None and self._confirmation_worker.is_alive())):
            respond(False, "Selesaikan respons atau tekan ESC dahulu.")
            return
        try:
            profile = process_personality(personality_path(), data)
        except (ValueError, TypeError, OSError, RecursionError) as exc:
            respond(False, f"Personality tidak dapat diproses ({type(exc).__name__}).")
            return
        message = {"load": "Personality dimuat.",
                   "save": "Personality disimpan. Berlaku pada respons berikutnya.",
                   "reset": "Personality kembali ke gaya bawaan."}[data["action"]]
        respond(True, message, profile)

    def _handle_studio(self, payload):
        if not isinstance(payload, tuple) or len(payload) != 3:
            return
        ident, data, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        import json
        from satou.voice.studio_control import validate_studio_request, process_preset, studio_path
        try:
            valid = validate_studio_request(json.dumps({
                "version": 1, "type": "studio.request", "request_id": ident,
                "payload": data,
            }))
        except (TypeError, ValueError):
            return
        if valid is None or getattr(self.settings, "character_id", "") not in {"satou", "capri"}:
            return
        character = data["character"]
        if data["action"].startswith("bank-"):
            self._handle_audio_bank(ident, data, feed)
            return

        def respond(ok, message, profile=None):
            try:
                feed.publish_studio_result(ident, character, ok, message, profile)
            except Exception:
                pass

        if (self.phase != VoicePhase.IDLE or self._terminal_editing
                or self._pending_transcript is not None or self._pending_correction is not None
                or (self._worker is not None and self._worker.is_alive())
                or (self._confirmation_worker is not None and self._confirmation_worker.is_alive())):
            respond(False, "Selesaikan respons atau tekan ESC dahulu.")
            return
        try:
            profile = process_preset(studio_path(), data)
        except (ValueError, TypeError, OSError) as exc:
            respond(False, f"Preset tidak dapat diproses ({type(exc).__name__}).")
            return
        if data["action"] != "preview":
            respond(True, "Preset disimpan. Berlaku pada respons berikutnya."
                    if data["action"] == "save" else "Preset dimuat.", profile)
            return

        settings = self.settings
        cancel = threading.Event()
        self._cancel = cancel
        self.phase = VoicePhase.PROCESSING

        def work():
            from satou.voice.studio_control import preview_voice
            try:
                played = preview_voice(settings, character, data["language"], data["dry"],
                    profile, cancel, lambda: self.events.put(("speaking", None)))
                respond(played, "Preview selesai." if played else
                        "Preview dibatalkan." if cancel.is_set() else "Audio preview tidak tersedia.")
            except Exception as exc:
                respond(False, f"Preview gagal ({type(exc).__name__}).")
            finally:
                self.events.put(("done", cancel))
        self._worker = threading.Thread(target=work, daemon=True, name="satou-studio-preview")
        self._worker.start()

    def _handle_audio_bank(self, ident, data, feed):
        from satou.voice import audio_bank_manager as bank

        def respond(ok, message, rows=None):
            try:
                feed.publish_studio_result(ident, "capri", ok, message, bank=rows)
            except Exception:
                pass

        pc_state = self._pc_session.state
        if (not self._voice_ready or not self._workspace_idle()
                or getattr(self.settings, "character_id", "") != "capri"
                or getattr(self.settings, "tts_backend", "") != "supertonic"
                or self._gesture_mic_adapter.owner is not None
                or pc_state != "off"
                or any(getattr(self, key, None) is not None for key in (
                    "_avatar_tool", "_pc_action_preparing", "_pc_action_pending",
                    "_pc_action_running", "_planner_gui_review", "_planner_gui_running",
                    "_planner_auto_running", "_capri_local_tool_pending",
                    "_capri_voice_tool_mode"))):
            respond(False, "Audio Bank memerlukan Capri idle; selesaikan aktivitas dahulu.")
            return
        action = data["action"]
        try:
            if action == "bank-list":
                respond(True, "Daftar cache lokal.", bank.list_entries(self.settings, data["offset"], query=data.get("query", ""), kind=data.get("kind", "all")))
                return
            if action == "bank-delete":
                bank.delete_entry(data["entry"])
                respond(True, "Audio dihapus. Cache dapat dibuat lagi saat digunakan.")
                return
        except (OSError, ValueError) as exc:
            respond(False, "Audio tidak tersedia atau tidak aman (" + type(exc).__name__ + ").")
            return
        self._cancel = cancel = threading.Event()
        settings = self.settings
        self.phase = VoicePhase.PROCESSING

        def work():
            try:
                def ready():
                    if not cancel.is_set():
                        self.events.put(("speaking", None))
                if action == "bank-play":
                    ok = bank.play_entry(data["entry"], cancel, ready)
                elif action == "bank-generate":
                    ok = bank.generate_cue(data["cue"], settings, cancel, ready)
                else:
                    ok = bank.regenerate_entry(data["entry"], settings, cancel, ready)
                respond(ok, "Audio selesai." if ok else
                        "Audio dibatalkan atau tidak tersedia; muat ulang daftar.")
            except Exception as exc:
                respond(False, "Audio gagal (" + type(exc).__name__ + "); muat ulang daftar.")
            finally:
                self.events.put(("done", cancel))
        self._worker = threading.Thread(target=work, daemon=True, name="satou-audio-bank")
        self._worker.start()

    def _prepare_gui_tool(self, payload) -> None:
        from satou.tools.permission_gateway import ToolPermissionGateway
        from satou.tools.registry import SafeToolRegistry
        from satou.tools.agent_desktop_readonly_h36 import capri_agent_desktop_enabled

        if not isinstance(payload, tuple) or len(payload) != 5:
            return
        request_id, tool, arguments, feed, requested_at = payload
        if feed is None or feed is not self._visual_feed:
            return
        deadline = requested_at + 90
        settings = self.settings
        turn = self._cancel

        def available() -> bool:
            return (self.settings is settings and self._cancel is turn
                    and feed is self._visual_feed
                    and getattr(settings, "assistant_enabled", True)
                    and self.phase == VoicePhase.IDLE
                    and (self._worker is None or not self._worker.is_alive())
                    and time.monotonic() < deadline)

        if not available():
            feed.publish_result(request_id, "Tool tidak tersedia pada sesi ini.", error=True)
            return
        try:
            gateway = ToolPermissionGateway(
                SafeToolRegistry(
                    settings.workspace,
                    enable_agent_desktop=capri_agent_desktop_enabled(settings)),
                tool, arguments, available=available)
        except (ValueError, TypeError):
            feed.publish_result(request_id, "Tool atau parameter tidak valid.", error=True)
            return
        preview = gateway.preview
        # A missing/old audit allowlist must fail closed, never crash the
        # entire voice/event runtime or leave an unrecorded pending tool.
        import sqlite3
        try:
            self.assistant.memory.audit_tool(preview.tool, "proposed")
        except (ValueError, OSError, sqlite3.Error):
            feed.publish_result(
                request_id, "Audit izin tool tidak tersedia; tidak ada aksi dijalankan.",
                error=True)
            return
        token = uuid.uuid4().hex
        self._avatar_tool = (request_id, token, gateway)
        feed.publish_tool_preview(request_id, token, preview.tool, preview.arguments)

    def _decide_gui_tool(self, payload) -> None:
        import json
        from satou.desktop_bridge.voice_feed import MAX_GUI_RESULT_CHARS

        if not isinstance(payload, tuple) or len(payload) != 4:
            return
        request_id, token, accepted, feed = payload
        pending = self._avatar_tool
        if (feed is None or feed is not self._visual_feed or pending is None
                or pending[:2] != (request_id, token)):
            return
        self._avatar_tool = None
        gateway = pending[2]
        preview = gateway.preview
        audit = self.assistant.memory.audit_tool
        import sqlite3

        def record(decision: str) -> bool:
            try:
                audit(preview.tool, decision)
                return True
            except (ValueError, OSError, sqlite3.Error):
                return False

        if not gateway.approve_avatar(preview, accepted=accepted):
            record("denied")
            message = "Izin kedaluwarsa atau tool tidak tersedia." if accepted else "Tool dibatalkan."
            feed.publish_result(request_id, message, error=True)
            return
        if not record("approved"):
            feed.publish_result(
                request_id, "Audit izin gagal; tidak ada aksi dijalankan.", error=True)
            return
        try:
            result = gateway.execute(preview)
        except (ValueError, OSError):
            record("failed")
            feed.publish_result(request_id, "Tool gagal. Periksa izin dan parameter lokal.", error=True)
            return
        if not record("completed"):
            feed.publish_result(
                request_id, "Tool telah dieksekusi, tetapi audit penyelesaian gagal.",
                error=True)
            return
        text = json.dumps(result, ensure_ascii=False, indent=2)
        if len(text) > MAX_GUI_RESULT_CHARS:
            note = "\n\n[Hasil dipotong. Gunakan CLI untuk melihat hasil lengkap.]"
            text = text[:MAX_GUI_RESULT_CHARS - len(note)] + note
        feed.publish_result(request_id, text)

    def _begin_capri_command_approval(self, *, request_id: str, tool_id: str,
                                      scope, ttl_seconds: int = 30) -> str | None:
        """Create a local approval prompt from owner-validated command data only."""
        bridge = getattr(self, "_capri_command_approval_bridge", None)
        if bridge is None:
            return None
        return bridge.begin(
            request_id=request_id, tool_id=tool_id, scope=scope,
            ttl_seconds=ttl_seconds,
        )

    def _take_capri_command_approval(self, request_id: str):
        """Transfer a minted opaque handle to a future pre-dispatch runtime."""
        bridge = getattr(self, "_capri_command_approval_bridge", None)
        return None if bridge is None else bridge.take_handle(request_id)

    def _cancel_capri_command_approval(self, request_id: str) -> bool:
        bridge = getattr(self, "_capri_command_approval_bridge", None)
        return False if bridge is None else bridge.cancel(request_id)

    def _revoke_capri_command_approvals(self) -> None:
        from satou.voice.capri_command_launch_chat_ctr02 import revoke_chat_launch
        revoke_chat_launch(self)
        bridge = getattr(self, "_capri_command_approval_bridge", None)
        if bridge is not None:
            bridge.clear()

    def _revoke_pc_action(self) -> None:
        """Owner STOP/PAUSE/disconnect/gesture/character change burns consent."""
        pending = getattr(self, "_pc_action_pending", None)
        self._pc_action_pending = None
        if pending is not None:
            pending[1].cancel()
        preparing = getattr(self, "_pc_action_preparing", None)
        if preparing is not None:
            preparing[1].set()
        running = getattr(self, "_pc_action_running", None)
        if running is not None:
            running[1].set()

    def _handle_gui_pc_action(self, payload) -> None:
        """Only the managed Capri child may request a Notepad focus proposal."""
        from satou.desktop_bridge.pc_action_wire_h36c3b import PcActionEvent
        from satou.control.pc_action_gateway_h36c3a import PcActionGateway
        from satou.control.agent_desktop_window_focus_h36c import focus_notepad_once

        if (type(payload) is not tuple or len(payload) != 2):
            return
        event, feed = payload
        if (type(event) is not PcActionEvent or feed is not self._visual_feed
                or feed is None):
            return

        def connected():
            return (feed is self._visual_feed
                    and getattr(feed, "_closed", True) is False
                    and getattr(feed, "_process", None) is not None
                    and feed._process.poll() is None)

        def gesture_running():
            return (self._managed_gesture_session.session_id is not None
                    or self._gesture_mic_adapter.owner is not None)

        def idle():
            return (self.phase == VoicePhase.IDLE
                    and (self._worker is None or not self._worker.is_alive())
                    and self._avatar_tool is None)

        if (getattr(self.settings, "character_id", "") != "capri"
                or getattr(self.settings, "capri_agent_desktop_tools_enabled", False) is not True
                or not connected()
                or self._pc_session.lease(now=time.monotonic()) !=
                (event.session_id, event.generation)):
            feed.publish_pc_action_result(event.request_id, False,
                                          "pc_session_unavailable")
            return
        running = self._pc_action_running
        if event.kind == "prepare":
            preparing = getattr(self, "_pc_action_preparing", None)
            if (preparing is not None or self._pc_action_pending is not None
                    or running is not None):
                feed.publish_pc_action_result(event.request_id, False, "busy")
                return
            revoked = threading.Event()
            proposal = None

            def guarded_focus(target, *, confirmed):
                return focus_notepad_once(
                    target, confirmed=confirmed,
                    # Rechecked inside the G7 lock directly before OS focus.
                    authorized=lambda: (not revoked.is_set()
                        and gateway._lease() == proposal._session_key))

            gateway = PcActionGateway(
                self._pc_session, connected=connected,
                gesture_running=gesture_running, owner_idle=idle,
                focus=guarded_focus)

            def work_preflight():
                nonlocal proposal
                from satou.control.pc_action_gateway_h36c3a import PcActionResult
                try:
                    # Preflight can take several seconds. Never block owner
                    # heartbeat, STOP or Gesture handoff while it runs.
                    proposal, result = gateway.prepare(
                        action="focus_notepad", arguments={})
                except Exception:
                    result = PcActionResult(False, "preflight_failed")
                    proposal = None
                self.events.put(("gui_pc_action_prepared", (
                    event.request_id, gateway, proposal, result, feed,
                    revoked)))

            worker = threading.Thread(target=work_preflight, daemon=True,
                                      name="capri-pc-notepad-preflight")
            self._pc_action_preparing = (event.request_id, revoked, worker, feed)
            worker.start()
            return

        if event.kind != "decision":
            return
        pending = self._pc_action_pending
        if pending is None or pending[0] != event.request_id or pending[4] is not feed:
            feed.publish_pc_action_result(event.request_id, False, "not_pending")
            return
        _, gateway, proposal, revoked, _ = pending
        self._pc_action_pending = None
        approval = gateway.decide(proposal, token=event.token,
                                  accepted=event.accepted)
        if not approval.ok:
            feed.publish_pc_action_result(event.request_id, False, "denied")
            return

        def work():
            try:
                result = gateway.execute(proposal)
            except Exception:
                from satou.control.pc_action_gateway_h36c3a import PcActionResult
                result = PcActionResult(False, "operation_failed")
            self.events.put(("gui_pc_action_complete", (
                event.request_id, result, feed, revoked,
                proposal._session_key)))

        worker = threading.Thread(target=work, daemon=True,
                                  name="capri-pc-notepad-once")
        self._pc_action_running = (event.request_id, revoked, worker, feed)
        worker.start()

    def _gesture_mic_owner_event(self, payload) -> bool:
        """G23.3c internal owner-loop hook, disabled in normal production.

        A future UI bridge must never receive or supply the private key.
        Consent is not inferred from existing gesture permissions, F9, or
        settings stored by older versions.
        """
        if (type(payload) is not tuple or len(payload) != 3 or
                payload[0] is not self._gesture_mic_owner_key):
            return False
        action, args = payload[1:]
        if (action not in ("begin", "finish", "abort", "interrupt") or
                type(args) is not dict):
            return False
        try:
            if action == "interrupt":
                from satou.voice.gesture_mic_interrupt_g233f import validate_owner_interrupt
                request = validate_owner_interrupt(args)
                if request is None:
                    return False
                # Cancel only the exact currently owned session. The
                # generic F9/ESC paths are never used for this action.
                return self._gesture_mic_adapter.cancel_owned(
                    session_id=request.session_id)
            if action == "abort":
                return self._gesture_mic_adapter.cancel_owned(**args)
            if action == "begin":
                return self._gesture_mic_adapter.begin(**args) is not None
            return self._gesture_mic_adapter.finish(**args) is not None
        except (TypeError, ValueError):
            # Even malformed internal synthetic requests must not crash voice.
            return False

    def _cancel_gesture_owned(self) -> bool:
        """Cancel an owner-scoped recording; never submit on interruption.

        Returns True whenever an owner was present, including on failed
        close, so generic F9/ESC handlers cannot toggle that recorder.
        """
        owner = self._gesture_mic_adapter.owner
        if owner is None:
            return False
        if not self._gesture_mic_adapter.cancel_owned(session_id=owner.session_id):
            print("[Satou] Gesture mic: penutupan belum terkonfirmasi; mode gesture diblokir.")
        self._visual("publish_gesture_mic_state", "cancelled")
        self._gesture_mic_started_ms = None
        return True

    def _handle_gui_groq_control(self, payload) -> None:
        """Authoritative event-loop decision; no model/tool command can enable."""
        if type(payload) is not tuple or len(payload) != 4:
            return
        ident, command, confirmed, feed = payload
        if feed is None or feed is not self._visual_feed:
            return
        from satou.desktop_bridge.voice_feed import validate_gui_groq_control
        import json
        try:
            packet = json.dumps({
                "version": 1, "type": "groq.control", "request_id": ident,
                "payload": {"action": command, "character": "capri",
                            "confirmed": confirmed},
            })
        except (TypeError, ValueError):
            return
        if validate_gui_groq_control(packet) != (ident, command, confirmed):
            return
        from satou.core.groq_chat_gateway_h39 import (
            state as groq_state, start as start_groq, stop as stop_groq,
            select_desktop_local,
        )
        session = groq_state(self.assistant)
        if command in {"on", "off"}:
            # An explicit route switch invalidates an outstanding guided
            # answer; no data survives a changed cloud-consent boundary.
            self._capri_guided_speech_pending = None
            self._publish_guided_options(feed=feed)
        # OFF must remain available even during a pending network response.
        # A request already sent cannot be unsent; epoch/cancel suppresses its
        # response and prevents old remote history from being resurrected.
        if command == "off":
            previous = session.active
            select_desktop_local(self.assistant)
            if (previous and self._desktop_groq_turn is not None
                    and self._worker is not None and self._worker.is_alive()):
                self._cancel.set()
            feed.publish_groq_control_result(
                ident, active=False, reason="disabled" if previous else "already_off")
            return
        if command == "status":
            feed.publish_groq_control_result(
                ident, active=session.active, reason="status")
            return
        # The user may have just saved their masked key/route in Settings.
        # Only the Python owner reads .env (no secret-bearing IPC packets).
        from satou.core.desktop_cloud_config_h39ne1b2 import (
            refresh_groq_owner_settings,
        )
        try:
            self.settings = refresh_groq_owner_settings(
                self.settings, self.assistant)
        except (ValueError, OSError):
            if session.active:
                select_desktop_local(self.assistant)
                if self._desktop_groq_turn is not None:
                    self._cancel.set()
            feed.publish_groq_control_result(
                ident, active=False, reason="not_configured")
            return
        if session.active:
            if getattr(self.settings, "groq_chat_enabled", False) is not True:
                select_desktop_local(self.assistant)
                if self._desktop_groq_turn is not None:
                    self._cancel.set()
                feed.publish_groq_control_result(ident, active=False, reason="not_configured")
                return
            feed.publish_groq_control_result(ident, active=True, reason="enabled")
            return
        from satou.core.groq_desktop_preflight_h39ne1 import (
            GroqDesktopSnapshot, evaluate_groq_desktop_preflight,
        )
        decision = evaluate_groq_desktop_preflight(GroqDesktopSnapshot(
            action="on", owner_ui_click=True,
            connected_managed_session=self._voice_ready,
            explicit_confirmation=confirmed,
            feature_enabled=getattr(self.settings, "groq_chat_enabled", False) is True,
            character=getattr(self.settings, "character_id", ""),
            interaction_mode="companion" if getattr(
                self.settings, "companion_enabled", False) is True else "assistant",
            voice_phase=self.phase.value,
            request_pending=not self._workspace_idle(),
            tool_approval_pending=self._avatar_tool is not None,
            gesture_active=(self._managed_gesture_session.session_id is not None
                            or self._gesture_mic_adapter.owner is not None),
        ))
        if not decision.candidate:
            reason = ("not_configured" if decision.reason == "feature_disabled"
                      else "busy" if decision.reason in
                      {"session_busy", "interruption_guard"}
                      else "not_allowed")
            feed.publish_groq_control_result(ident, active=False, reason=reason)
            return
        try:
            start_groq(self.assistant)
        except ValueError:
            feed.publish_groq_control_result(ident, active=False, reason="not_configured")
            return
        except Exception as exc:
            print("[Satou] Desktop Groq enable error: " + type(exc).__name__)
            feed.publish_groq_control_result(ident, active=False, reason="error")
            return
        print("[H39-NE1D.1] Groq desktop control: enabled, ACK pending")
        if not feed.publish_groq_control_result(ident, active=True, reason="enabled"):
            # Never use cloud if its activation cannot be acknowledged to GUI.
            stop_groq(self.assistant)

    def _handle_capri_voice_tool_intent(self, payload) -> None:
        """Owner loop applies exact voice mode / choice AFTER F8 transcript."""
        if (type(payload) is not tuple or len(payload) != 4 or
                payload[0] is not self._cancel or self._cancel.is_set() or
                self.phase != VoicePhase.PROCESSING or
                getattr(self.settings, "character_id", "") != "capri" or
                getattr(self.settings, "capri_voice_tool_selection_enabled",
                        False) is not True or
                getattr(self.settings, "voice_confirmation", True) is not True or
                getattr(self.settings, "assistant_enabled", True) is not True or
                self._visual_feed is None or
                getattr(self._visual_feed, "_closed", True) or
                getattr(getattr(self, "_managed_gesture_session", None),
                        "session_id", None) is not None or
                getattr(getattr(self, "_gesture_mic_adapter", None),
                        "owner", None) is not None):
            return
        from satou.voice.capri_tool_voice_h36c5 import (
            VoiceToolSession, offered_ids, SELECTABLE_TOOLS,
        )
        stage, tool_id, old_token = payload[1:]
        if (type(stage) is not str or type(tool_id) is not str or
                type(old_token) is not str):
            return
        now = time.monotonic()
        existing = getattr(self, "_capri_voice_tool_mode", None)
        if stage == "start":
            if tool_id or (existing is None and old_token):
                return
            # The trigger does NOT approve any tool; it only creates a
            # fresh, expiring choice window bound to this voice owner loop.
            self._capri_voice_tool_mode = VoiceToolSession(
                uuid.uuid4().hex, now + 30.0)
            self._capri_voice_tool_delivery = ("choose", "")
            return
        if (existing is None or existing.token != old_token or
                not existing.active(now=now)):
            self._capri_voice_tool_mode = None
            self._capri_voice_tool_delivery = ("expired", "")
            return
        self._capri_voice_tool_mode = None  # consume on every outcome
        if stage != "select":
            self._capri_voice_tool_delivery = (
                stage if stage in {"cancel", "expired", "unknown", "blocked"}
                else "off", "")
            return
        if tool_id not in SELECTABLE_TOOLS:
            self._capri_voice_tool_delivery = ("blocked", "")
            return
        # Re-evaluate the current local registry and opt-in, not an old
        # planner/model proposal or cached display catalog.
        from satou.tools.registry import SafeToolRegistry
        from satou.tools.agent_desktop_readonly_h36 import (
            capri_agent_desktop_enabled,
        )
        agent = capri_agent_desktop_enabled(self.settings)
        available = offered_ids(
            agent_opt_in=agent,
            permitted_read_tools={
                spec.name for spec in SafeToolRegistry(
                    self.settings.workspace,
                    enable_agent_desktop=agent).list_tools()
                if spec.read_only
            })
        self._capri_voice_tool_delivery = (
            ("selected", tool_id) if tool_id in available
            else ("blocked", ""))

    def _start_ace_action_voice(self, payload, *, living_preview=None) -> None:
        from satou.voice.ace_action_audio import (
            PHRASES, PC_RESULT_CUES, pc_result_voice_allowed, valid_id,
            speak_action_feedback)
        if type(payload) is not tuple or len(payload) != 4:
            return
        ident, cue, stamp, feed = payload
        now = time.monotonic()
        pc_state = self._pc_session.state
        pc_action_idle = all(getattr(self, key, None) is None for key in (
            "_pc_action_preparing", "_pc_action_pending", "_pc_action_running"))
        pc_connected = (feed is self._visual_feed and feed is not None
                        and getattr(feed, "_closed", True) is False
                        and getattr(feed, "_process", None) is not None
                        and feed._process.poll() is None)
        pc_lease_valid = (self._pc_session.lease(now=now, connected=pc_connected)
                          is not None) if pc_state == "read_only" else False
        pc_result_voice = (type(cue) is str and cue in PC_RESULT_CUES and pc_result_voice_allowed(
            cue, session_state=pc_state, lease_valid=pc_lease_valid,
            action_idle=pc_action_idle))
        if (feed is None or feed is not self._visual_feed or getattr(feed, "_closed", True)
                or not valid_id(ident) or type(cue) is not str or cue not in PHRASES
                or type(stamp) not in (float, int) or not 0 <= now-stamp <= 2.0
                or not self._voice_ready or not self._workspace_idle()
                or getattr(self.settings, "character_id", "") != "capri"
                or getattr(self.settings, "tts_backend", "") != "supertonic"
                or not getattr(self.settings, "companion_enabled", False)
                or self._gesture_mic_adapter.owner is not None
                or (cue.startswith("living-") and (
                    type(living_preview) is not bool or
                    self._managed_gesture_session.session_id is not None or
                    getattr(self, "_cui_screen_active", None) is not None or
                    getattr(self, "_capri_guided_speech_pending", None) is not None or
                    getattr(self, "_living_voice_owner", None) is not None))
                or (pc_state != "off" and not pc_result_voice)
                or any(getattr(self, key, None) is not None for key in (
                    "_avatar_tool", "_pc_action_preparing", "_pc_action_pending",
                    "_pc_action_running", "_planner_gui_review", "_planner_gui_running",
                    "_planner_auto_running", "_capri_local_tool_pending",
                    "_capri_voice_tool_mode"))):
            if feed is self._visual_feed and feed is not None and valid_id(ident):
                feed.publish_ace_action_voice_result(ident, "rejected")
            return
        seen = getattr(self, "_ace_voice_seen", [])
        if ident in seen:
            return
        self._ace_voice_seen = (seen + [ident])[-64:]
        self._cancel = cancel = threading.Event()
        settings = self.settings
        if cue.startswith("living-"):
            self._living_invitation = None
            self._living_voice_owner = (ident, cue, living_preview, cancel)
            source = "preview" if living_preview else ("startup" if cue.startswith("living-start-") else "random")
            print(f"[LIVING-AUDIO] source={source} cue={cue} state=accepted")
        def run():
            started = False
            outcome = "failed"
            try:
                def ready():
                    nonlocal started
                    if not cancel.is_set():
                        started = True
                        self.events.put(("speaking", None))
                ok = speak_action_feedback(cue, settings, cancel, on_speaking=ready)
                if started and ok and not cancel.is_set():
                    outcome = "completed"
            except Exception as exc:
                print("[ACE-AUDIO] unavailable: " + type(exc).__name__)
            finally:
                self.events.put(("done", cancel))
                self.events.put(("ace_action_voice_done", (ident, outcome, cancel, feed)))
        self.phase = VoicePhase.PROCESSING
        self._worker = threading.Thread(target=run, daemon=True, name="satou-ace-action-voice")
        self._worker.start()

    def _start_headpat_voice(self, payload) -> None:
        from satou.voice.aie_headpat_audio import mode_allows, read_mode, speak_reaction, valid_id
        if type(payload) is not tuple or len(payload) != 4:
            return
        ident, cue, timestamp, feed = payload
        now = time.monotonic()
        if (feed is None or feed is not self._visual_feed or getattr(feed, "_closed", True)
                or not valid_id(ident) or type(timestamp) not in (int, float)
                or not 0 <= now - timestamp <= 1.0
                or now - getattr(self, "_headpat_voice_at", -1e9) < 2.0
                or ident == getattr(self, "_headpat_voice_id", None)
                or not self._voice_ready or not self._workspace_idle()
                or getattr(self.settings, "character_id", "") != "capri"
                or getattr(self.settings, "tts_backend", "") != "supertonic"
                or getattr(self.settings, "companion_enabled", False) is not True
                or self._managed_gesture_session.session_id is not None
                or self._gesture_mic_adapter.owner is not None
                or self._pc_session.state != "off"
                or any(getattr(self, key, None) is not None for key in (
                    "_avatar_tool", "_pc_action_preparing", "_pc_action_pending",
                    "_pc_action_running", "_planner_gui_review", "_planner_gui_running",
                    "_planner_auto_running", "_capri_local_tool_pending",
                    "_capri_guided_speech_pending", "_capri_voice_tool_mode"))
                or not mode_allows(read_mode(), cue)):
            return
        self._headpat_voice_at = now
        self._headpat_voice_id = ident
        self._headpat_voice_cue = cue
        self._cancel = cancel = threading.Event()
        self._headpat_voice_cancel = cancel
        settings = self.settings
        def run():
            try:
                speak_reaction(cue, settings, cancel,
                               on_speaking=lambda: self.events.put(("headpat_voice_speaking", cancel)))
            except Exception as exc:
                print("[AIE-AUDIO] reaction unavailable: " + type(exc).__name__)
            finally:
                self.events.put(("headpat_voice_done", cancel))
        publish = getattr(feed, "publish_headpat_voice_state", None)
        if callable(publish):
            publish(ident, "started")
        self.phase = VoicePhase.PROCESSING
        self._worker = threading.Thread(target=run, daemon=True, name="satou-headpat-voice")
        self._worker.start()

    def _handle(self, action: str, payload: object = None) -> bool:
        if action == "gui_capri_exit":
            if (payload is None or payload is not self._visual_feed
                    or (getattr(self.settings, "character_id", "") != "capri"
                        and os.getenv("SATOU_CAPRI_WINDOWED_LAUNCH") != "1")):
                return True
            action, payload = "quit", None
        from satou.voice.capri_living_conversation import (
            cancel_owned as cancel_living, passive_reminder_event)
        if action in {
            "esc", "quit", "character_switch", "f9", "gui_chat",
            "gui_voice_control", "gui_groq_control", "gui_gesture_session",
            "gui_gesture_disconnect", "gui_pc_session", "gui_pc_action",
            "gui_pc_disconnect", "gui_tool_prepare", "gui_tool_decision",
            "gui_planner", "studio_request", "workspace_change",
            "gui_capri_screen", "gui_research",
        }:
            self._revoke_capri_command_approvals()
        # Timer polling / delivery receipts are not user interruptions.
        # Reuse the existing owner handler (including its idle and opt-in checks).
        if passive_reminder_event(action, payload, getattr(self, "_visual_feed", None)):
            self._handle_workspace_change(payload)
            return True
        if action == "gui_living_voice":
            if type(payload) is tuple and len(payload) == 6:
                ident, command, cue, preview, stamp, feed = payload
                if (feed is self._visual_feed and feed is not None and
                        not getattr(feed, "_closed", True) and
                        type(stamp) in (int,float) and 0 <= time.monotonic()-stamp <= 2):
                    if command == "cancel":
                        from satou.voice.ace_action_audio import valid_id
                        if valid_id(ident):
                            cancel_living(self, ident, reason="desktop_scoped")
                    elif command == "play" and type(preview) is bool and type(cue) is str and cue.startswith("living-"):
                        self._start_ace_action_voice((ident,cue,stamp,feed), living_preview=preview)
            return True
        # Clear completed invitations on independent lifecycle/tool paths.
        # F9/chat preserve a completed invitation until the real text is known.
        if action in ("esc","quit","character_switch","gui_gesture_session",
                      "gui_gesture_disconnect","gui_pc_session","gui_pc_action",
                      "gui_pc_disconnect","gui_tool_prepare","gui_tool_decision",
                      "gui_planner","gui_groq_control","studio_request",
                      "workspace_change","gui_capri_screen","gui_research"):
            cancel_living(self, reason=action)
        elif action in ("f9","gui_voice_control","gui_chat"):
            current = getattr(self, "_living_voice_owner", None)
            if current is not None:
                cancel_living(self, current[0], reason=action)
        from satou.voice.capri_screen_owner_cui import handle_screen_event
        if handle_screen_event(self, action, payload):
            return True
        dictation = getattr(self, "_gesture_dictation", None)
        if action == "gesture_dictation_complete":
            if dictation is not None:
                dictation.complete(payload)
            return True
        if dictation is not None and (dictation.token is not None or dictation.job is not None):
            if action in ("esc", "f9", "f12", "max_recording", "mic_silence_timeout"):
                dictation.cancel()
                return True
            if action in ("quit", "character_switch", "gui_gesture_disconnect",
                          "gui_chat", "gui_voice_control", "gui_tool_prepare", "workspace_change"):
                dictation.cancel()
            if action in ("f7", "f8"):
                return True  # never submit dictation to the conversation pipeline
        if action == "f12":
            return True
        if action == "gui_ace_action_voice":
            self._start_ace_action_voice(payload)
            return True
        if action == "gui_headpat_voice":
            self._start_headpat_voice(payload)
            return True
        if action == "headpat_voice_speaking":
            if (payload is not None and payload is getattr(self, "_headpat_voice_cancel", None)
                    and payload is self._cancel and not payload.is_set()
                    and self.phase == VoicePhase.PROCESSING):
                publish = getattr(self._visual_feed, "publish_headpat_voice_state", None)
                if callable(publish):
                    publish(self._headpat_voice_id, "speaking")
                from satou.voice.aie_headpat_audio import PHRASES, phrase_for
                cue = getattr(self, "_headpat_voice_cue", "")
                self._visual("publish_face_caption", phrase_for(cue) if cue in PHRASES else "")
                self.phase = VoicePhase.SPEAKING
            return True
        if action == "headpat_voice_done":
            if (payload is not None and payload is getattr(self, "_headpat_voice_cancel", None)
                    and payload is self._cancel):
                self._headpat_voice_cancel = None
                publish = getattr(self._visual_feed, "publish_headpat_voice_state", None)
                if callable(publish):
                    publish(self._headpat_voice_id, "cancelled" if payload.is_set() else "done")
                if self.phase in (VoicePhase.PROCESSING, VoicePhase.SPEAKING):
                    self._worker = None
                    self.phase = VoicePhase.IDLE
            return True
        reaction_cancel = getattr(self, "_headpat_voice_cancel", None)
        if reaction_cancel is not None and action in {
            "esc", "quit", "f9", "gui_chat", "gui_research", "gui_voice_control",
            "gui_gesture_session", "gui_gesture_disconnect", "gui_pc_session",
            "gui_pc_action", "gui_pc_disconnect", "gui_tool_prepare",
            "gui_tool_decision", "gui_planner", "gui_groq_control", "character_switch",
            "studio_request", "workspace_change", "productivity_request",
        }:
            reaction_cancel.set()
            publish = getattr(self._visual_feed, "publish_headpat_voice_state", None)
            if callable(publish):
                publish(self._headpat_voice_id, "cancelled")
            # Existing busy-state guards stay authoritative; no deferred mic or
            # chat retry is created automatically while audio winds down.

        from satou.voice.capri_planner_gui_h36c6c import (
            handle_gui_planner, finish_gui_planner, revoke_gui_planner,
        )
        from satou.voice.capri_standing_auto_h36c6d import (
            finish_auto_read, revoke_auto_read,
        )
        from satou.voice.capri_local_tool_routing_h36c7b import (
            finish as finish_local_tool, revoke as revoke_local_tool,
        )
        if action == "capri_local_tool_complete":
            finish_local_tool(self, payload)
            return True
        if action == "gui_planner_auto_complete":
            finish_auto_read(self, payload)
            return True
        if action == "gui_planner":
            handle_gui_planner(self, payload)
            return True
        if action == "gui_planner_complete":
            finish_gui_planner(self, payload)
            return True
        if action in {
            "character_switch", "quit", "esc", "f9",
            "gui_chat", "gui_research", "gui_tool_prepare",
            "gui_tool_decision", "gui_voice_control", "gui_groq_control",
            "gui_gesture_session", "gui_gesture_disconnect",
            "gui_pc_action", "gui_pc_disconnect", "workspace_change",
            "productivity_request",
        }:
            revoke_gui_planner(self)
            revoke_auto_read(self)
            if action in ("gui_chat","f9"):
                revoke_local_tool(self,preserve_context=True)
            else:
                revoke_local_tool(self)
        if action == "gui_pc_session" and type(payload) is tuple and len(payload) == 2:
            event = payload[0]
            if getattr(event, "action", "") in ("start", "resume", "pause", "stop"):
                revoke_gui_planner(self)
                revoke_auto_read(self)
                revoke_local_tool(self)
        # Voice tool choice never outlives explicit interruption, identity
        # change, another GUI conversation or an independent control path.
        if action in {"character_switch", "quit", "esc", "gui_chat",
                      "gui_tool_prepare", "gui_gesture_session",
                      "gui_pc_disconnect", "gui_groq_control"}:
            self._capri_voice_tool_mode = None
            self._capri_voice_tool_delivery = None
        if action == "capri_voice_tool_intent":
            self._handle_capri_voice_tool_intent(payload)
            return True
        if action in {"character_switch", "quit", "gui_gesture_disconnect",
                      "gui_chat", "gui_tool_prepare", "gui_voice_control",
                      "gui_groq_control", "f9", "esc", "gui_pc_disconnect"}:
            self._revoke_pc_action()
        if action == "gui_pc_action":
            self._handle_gui_pc_action(payload)
            return True
        if action == "gui_pc_action_prepared":
            if type(payload) is tuple and len(payload) == 6:
                ident, gateway, proposal, result, feed, revoked = payload
                preparing = getattr(self, "_pc_action_preparing", None)
                if (preparing is not None and preparing[0] == ident
                        and preparing[1] is revoked and preparing[3] is feed):
                    self._pc_action_preparing = None
                    if revoked.is_set() or proposal is None or not result.ok:
                        gateway.cancel()
                        feed.publish_pc_action_result(
                            ident, False, "cancelled" if revoked.is_set()
                            else result.reason)
                    elif (feed is not self._visual_feed or
                          getattr(feed, "_closed", True) or
                          self._pc_session.lease(now=time.monotonic()) !=
                          proposal._session_key):
                        gateway.cancel()
                        feed.publish_pc_action_result(
                            ident, False, "session_changed")
                    else:
                        self._pc_action_pending = (ident, gateway, proposal,
                                                   revoked, feed)
                        if not feed.publish_pc_action_preview(
                                ident, proposal.token, proposal.description):
                            self._revoke_pc_action()
            return True
        if action == "gui_pc_action_complete":
            if type(payload) is tuple and len(payload) == 5:
                ident, result, feed, revoked, original_lease = payload
                running = self._pc_action_running
                if running is not None and running[0] == ident and (
                        running[1] is revoked and running[3] is feed):
                    self._pc_action_running = None
                    still_valid = (not revoked.is_set()
                        and self._pc_session.lease(now=time.monotonic(),
                            connected=feed is self._visual_feed and
                            not getattr(feed, "_closed", True)) == original_lease)
                    ok = result.ok is True and still_valid
                    feed.publish_pc_action_result(
                        ident, ok, result.reason if still_valid else "cancelled")
            return True
        web_chat = getattr(self, "_capri_web_chat", None)
        if action in {"character_switch", "quit"}:
            self._capri_recent_model_answer = None
        if web_chat is not None:
            if action in {"character_switch", "quit"}:
                web_chat.clear_context()
            elif action in {"esc", "gui_research", "workspace_voice"}:
                web_chat.pending = None
        # A manual memory-correction challenge is valid only while the
        # original idle review remains uninterrupted. Voice, chat, tools
        # and active desktop operations revoke it immediately.
        if action in {"gui_groq_control", "gui_voice_control", "gui_chat",
                      "gui_research", "f9", "gui_tool_prepare",
                      "gui_tool_decision", "workspace_change",
                      "productivity_request", "character_switch", "quit"}:
            review = getattr(self, "_desktop_correction_ui", None)
            if review is not None:
                review.clear()
            memory_review = getattr(self, "_capri_manual_memory_ui", None)
            if memory_review is not None:
                memory_review.clear()
        if action in ("gui_research", "gui_tool_prepare", "gui_tool_decision",
                      "workspace_change", "productivity_request",
                      "studio_request"):
            # A different privileged/local workflow terminates the guided
            # playback-only offer; never let a later yes refer to stale chat.
            self._capri_guided_speech_pending = None
            self._publish_guided_options()
        if action in ("character_switch", "quit", "f9",
                      "gui_voice_control", "gui_groq_control"):
            self._capri_avatar_scene_pending = None
            self._capri_avatar_last_reply_at = -1.0
        if action == "gui_avatar_scene":
            # Same managed GUI pipe as chat.submit, one request ID only.
            # Strict recheck prevents model text or unrelated event handlers
            # from setting state or authorizing desktop access.
            if (type(payload) is tuple and len(payload) == 4):
                ident, pose, surface, feed = payload
                if (feed is self._visual_feed and
                        getattr(self.settings, "character_id", "") == "capri"):
                    import json
                    from satou.core.capri_avatar_presence_h39ne1f2 import (
                        validate_avatar_scene_packet,
                    )
                    raw = json.dumps({
                        "version": 1, "type": "avatar.scene",
                        "request_id": ident,
                        "payload": {
                            "character": "capri", "pose": pose,
                            "surface": surface,
                        },
                    }, separators=(",", ":"))
                    if validate_avatar_scene_packet(raw) == (
                            ident, pose, surface):
                        self._capri_avatar_scene_pending = (
                            ident, pose, surface, time.monotonic(), feed)
            return True
        if action == "gui_groq_control":
            self._handle_gui_groq_control(payload)
            return True
        if action == "gui_pc_disconnect":
            if (type(payload) is tuple and len(payload) == 2
                    and payload[1] is self._visual_feed):
                self._pc_session.revoke()
            return True
        if action == "gui_pc_session":
            if (type(payload) is tuple and len(payload) == 2 and
                    payload[1] is self._visual_feed and
                    self._visual_feed is not None and
                    getattr(self.settings, "character_id", "") == "capri" and
                    getattr(self.settings, "capri_agent_desktop_tools_enabled",
                            False) is True):
                from satou.desktop_bridge.pc_session_h36c2 import PcSessionEvent
                event = payload[0]
                if isinstance(event, PcSessionEvent):
                    if event.action in ("pause", "stop"):
                        self._capri_voice_tool_mode = None
                        self._capri_voice_tool_delivery = None
                    accepted = self._pc_session.accept(
                        event, now=time.monotonic(),
                        gesture_running=self._managed_gesture_session.session_id is not None)
                    # Heartbeats do not need replies; only transitions
                    # receive an ACK correlated by unpredictable request ID.
                    if event.action != "heartbeat" or not accepted:
                        self._revoke_pc_action()
                    if event.action != "heartbeat":
                        self._visual("publish_pc_session_result",
                                     event.request_id, accepted,
                                     self._pc_session.state, event.generation,
                                     event.sequence)
            return True
        if action == "gui_gesture_disconnect":
            if (type(payload) is tuple and len(payload) == 2 and
                    payload[1] is self._visual_feed and
                    self._visual_feed is not None):
                active = self._managed_gesture_session.session_id
                if active is not None:
                    if dictation is not None:
                        dictation.revoke(active)
                    if self._gesture_mic_adapter.cancel_owned(
                            session_id=active):
                        self._visual("publish_gesture_mic_state", "cancelled")
                    # A failed close remains blocked and owned in the
                    # recorder adapter; the GUI session is no longer live.
                    self._managed_gesture_session.session_id = None
                    self._managed_gesture_session.mic_allowed = False
                    self._managed_gesture_session.hold_pose = ""
                    self._managed_gesture_session.dictation_pose = ""
                    self._managed_gesture_session.dictation_review = False
                    self._gesture_mic_adapter.disable()
                    self._gesture_mic_started_ms = None
            return True
        if action == "gui_gesture_session":
            if (type(payload) is tuple and len(payload) == 2 and
                    payload[1] is self._visual_feed and
                    self._visual_feed is not None):
                from satou.desktop_bridge.gesture_session_g233i import (
                    ManagedGestureLifecycle,
                )
                event = payload[0]
                if isinstance(event, ManagedGestureLifecycle):
                    # Only the trusted managed desktop parent may announce
                    # its process lifetime. This never enables recording.
                    status = self._managed_gesture_session.handle(event)
                    if status == "start":
                        # Gesture takes precedence; PC session never inherits
                        # a camera pose or resumes after the gesture exits.
                        self._pc_session.revoke()
                        self._revoke_pc_action()
                        self._gesture_mic_seen_signals.clear()
                        if (event.dictation_pose and dictation is not None and self._voice_ready and
                                getattr(self.settings, "character_id", "") == "capri"):
                            dictation.enable(event.session_id, review=event.dictation_review)
                        if ((event.mic_allowed or event.dictation_pose) and self._voice_ready and
                                getattr(self.settings, "character_id", "") == "capri"):
                            # Independent camera and mic opt-ins were both
                            # explicitly granted in the local Capri GUI.
                            self._gesture_mic_adapter.enable(True, True)
                    elif status == "exit":
                        if dictation is not None:
                            dictation.revoke(event.session_id)
                        if self._gesture_mic_adapter.cancel_owned(
                                session_id=event.session_id):
                            self._visual("publish_gesture_mic_state", "cancelled")
                        self._gesture_mic_adapter.disable()
                        self._gesture_mic_started_ms = None
            return True
        if action == "gui_gesture_mic_signal":
            if (type(payload) is not tuple or len(payload) != 2 or
                    payload[1] is not self._visual_feed or
                    self._visual_feed is None):
                return True
            from satou.desktop_bridge.gesture_session_g233i import (
                ManagedGestureMicSignal,
            )
            signal = payload[0]
            managed = self._managed_gesture_session
            if (not isinstance(signal, ManagedGestureMicSignal) or
                    managed.session_id is None or
                    (signal.purpose == "assistant" and not managed.mic_allowed) or
                    (signal.purpose == "dictation" and not managed.dictation_pose) or
                    signal.purpose not in ("assistant", "dictation") or
                    signal.session_id != managed.session_id or
                    not self._voice_ready or
                    getattr(self.settings, "character_id", "") != "capri" or
                    signal.request_id in self._gesture_mic_seen_signals or
                    len(self._gesture_mic_seen_signals) >= 128):
                return True
            self._gesture_mic_seen_signals.add(signal.request_id)
            now_ms = int(time.monotonic() * 1000)
            adapter = self._gesture_mic_adapter
            if signal.purpose == "dictation":
                if dictation is None or dictation.session != signal.session_id:
                    return True
                if signal.action == "hold":
                    if not dictation.begin(signal):
                        if (dictation.token is None and dictation.job is None
                                or dictation.request_id != signal.request_id):
                            self._visual("publish_gesture_dictation_state",
                                         signal.session_id, signal.request_id, "blocked")
                elif signal.action == "release":
                    dictation.release(signal)
                elif signal.action == "cancel":
                    dictation.cancel()
                return True
            # Neither purpose can release or cancel the other's recorder.
            if dictation is not None and (dictation.token is not None or dictation.job is not None):
                return True
            if signal.action == "hold":
                if (self._terminal_editing or
                        self._pending_transcript is not None or
                        self._pending_correction is not None or
                        (self._worker is not None and self._worker.is_alive())):
                    return True
                ack = adapter.begin(
                    session_id=signal.session_id,
                    request_id=signal.request_id, now_ms=now_ms,
                    pose_stable_ms=300, exact_hold_only=True,
                    managed_capri=True, voice_ready=self._voice_ready,
                    bridge_connected=True)
                if ack is not None:
                    self._gesture_mic_started_ms = now_ms
                    self._visual("publish_gesture_mic_state", "started")
                else:
                    self._visual("publish_gesture_mic_state", "failed")
            elif signal.action == "release":
                result = adapter.finish(
                    session_id=signal.session_id,
                    request_id=signal.request_id, now_ms=now_ms,
                    pose_released=True, emergency_stop=False,
                    bridge_connected=True)
                if result is not None:
                    self._gesture_mic_started_ms = None
                    self._visual("publish_gesture_mic_state", "ended"
                                 if result == "submit" else "cancelled")
            elif signal.action == "cancel":
                if adapter.cancel_owned(session_id=signal.session_id):
                    self._visual("publish_gesture_mic_state", "cancelled")
                self._gesture_mic_started_ms = None
            return True
        if action == "gesture_runtime_exit_internal":
            # Only the trusted local parent, on this owner loop, may supply
            # its per-instance key and authenticated process session ID.
            # Raw child stdout, camera data and GUI lines are NOT accepted.
            if (type(payload) is tuple and len(payload) == 3 and
                    payload[0] is self._gesture_mic_owner_key):
                from satou.control.gesture_mic_runtime_exit_g233g import (
                    translate_trusted_runtime_exit,
                )
                translated = translate_trusted_runtime_exit(
                    payload[1], payload[2])
                if translated is not None:
                    self._gesture_mic_adapter.cancel_owned(
                        session_id=translated.session_id)
            return True
        if action == "gesture_mic_owner_internal":
            # Only the main _handle loop can own this recorder transition.
            # No CLI, gesture, IPC or GUI callback enqueues this action.
            self._gesture_mic_owner_event(payload)
            return True
        if action == "mic_silence_timeout":
            # Late GUI silence signals must never submit gesture-owned audio.
            if self._cancel_gesture_owned():
                return True
            # The callback can only queue a timeout. The owning event loop
            # stops the SAME recorder and ignores stale queued audio events.
            if (self.phase == VoicePhase.RECORDING and
                    isinstance(payload, tuple) and len(payload) == 2 and
                    payload[0] is self._mic_silence_policy and
                    payload[1] in ("submit", "discard", "verify")):
                if payload[1] == "submit":
                    if getattr(payload[0], "heard_speech", False):
                        print("[Satou] Mic otomatis berhenti setelah hening.")
                    else:
                        print("[Satou] Mic: indikasi ucapan lemah; "
                              "periksa dengan Whisper sebelum menjawab.")
                elif payload[1] == "verify":
                    print("[Satou] Mic: ada perubahan audio tetapi VAD belum "
                          "yakin; periksa dengan Whisper dan konfirmasi F8.")
                else:
                    print("[Satou] Mic timeout: tidak ada indikasi ucapan.")
                if getattr(self.settings, "profile", False):
                    policy = payload[0]
                    print(
                        f"[MicAudit] decision={payload[1]} "
                        f"frames={policy.observed_audio_frames} "
                        f"peak_rms_pcm={policy.max_input_rms} "
                        f"modulated_windows={policy.modulated_windows} "
                        f"fft_strong={policy.heard_speech} "
                        f"fft_possible={policy.possible_speech}"
                    )
                try:
                    if payload[1] == "verify":
                        self._stop_recording(discard=False,
                                             require_voice_review=True)
                    else:
                        self._stop_recording(discard=payload[1] == "discard")
                except Exception as exc:
                    # Sounddevice can fail during stop/close too. A timer
                    # event must not terminate the authoritative voice loop.
                    self._mic_silence_policy = None
                    self._gui_mic_capture = False
                    try:
                        self._close_recording()
                    except Exception:
                        pass
                    self.phase = VoicePhase.IDLE
                    print(f"[Satou] Mic auto-stop gagal: {type(exc).__name__}")
            return True
        if action == "gui_voice_control":
            if self._gesture_mic_adapter.owner is not None:
                # The toolbar never toggles or submits gesture-owned audio.
                if (isinstance(payload, tuple) and len(payload) == 3 and
                        payload[2] is self._visual_feed and
                        self._visual_feed is not None):
                    ident = payload[0]
                    from satou.desktop_bridge.voice_feed import _MIC_ID
                    if type(ident) is str and _MIC_ID.fullmatch(ident):
                        self._visual_feed.publish_voice_control_result(
                            ident, False, self.phase.value, "busy")
                return True
            # The child desktop process is allowed to REQUEST a microphone
            # toggle, never approve a tool or open its own recorder. The same
            # F9 state machine remains the only recording authority.
            if not isinstance(payload, tuple) or len(payload) != 3:
                return True
            ident, command, feed = payload
            if feed is None or feed is not self._visual_feed:
                return True
            from satou.desktop_bridge.voice_feed import _MIC_ID
            if (type(ident) is not str or _MIC_ID.fullmatch(ident) is None
                    or command != "toggle"):
                return True
            # A repeated request ID must never toggle recording twice.
            if ident == self._last_gui_mic_request_id:
                feed.publish_voice_control_result(
                    ident, False, self.phase.value, "busy")
                return True
            self._last_gui_mic_request_id = ident
            ready = (
                getattr(self.settings, "character_id", "") == "capri"
                and self._voice_ready
                and not self._terminal_editing
                and self._pending_transcript is None
                and self._pending_correction is None
                and self.phase in (VoicePhase.IDLE, VoicePhase.RECORDING)
                and not (self._worker is not None and self._worker.is_alive())
            )
            if not ready:
                feed.publish_voice_control_result(
                    ident, False, self.phase.value, "busy")
                return True
            previous = self.phase
            if previous == VoicePhase.IDLE:
                self._gui_mic_capture = True
            try:
                self._handle("f9")
            except Exception as exc:
                # A failed microphone device does not crash the voice event
                # loop. Never echo private device or error text to the UI.
                try:
                    self._close_recording()
                except Exception:
                    pass
                self._mic_silence_policy = None
                self._gui_mic_capture = False
                self.phase = VoicePhase.IDLE
                feed.publish_voice_control_result(ident, False,
                                                  self.phase.value, "error")
                print(f"[Satou] Tombol Mic gagal: {type(exc).__name__}")
                return True
            reason = "started" if previous == VoicePhase.IDLE else "stopped"
            feed.publish_voice_control_result(ident, True,
                                              self.phase.value, reason)
            return True
        if action == "gui_voice_confirmation":
            if not isinstance(payload, tuple) or len(payload) != 4:
                return True
            ident, command, text, feed = payload
            if (feed is not self._visual_feed or
                    self.phase != VoicePhase.CONFIRMING or
                    ident != self._gui_confirmation_id or
                    not getattr(self.settings, "voice_confirmation", True) or
                    getattr(self.settings, "character_id", "") != "capri" or
                    self._terminal_editing):
                return True
            if command == "pause":
                # Starting the existing mini transcript editor is not an
                # approval: stop review TTS, keep pending text/phase intact.
                self._stop_confirmation_audio()
                return True
            if command == "cancel":
                self._gui_confirmation_id = None
                return self._handle("esc")
            if command == "retry":
                self._gui_confirmation_id = None
                self._gui_mic_capture = True
                try:
                    return self._handle("f9")
                except Exception as exc:
                    # A GUI device failure must never tear down the owner's
                    # VoiceEngine event loop or silently execute anything.
                    self._gui_mic_capture = False
                    self._mic_silence_policy = None
                    self._pending_transcript = None
                    self._pending_correction = None
                    self.phase = VoicePhase.IDLE
                    print(f"[Satou] Bicara Lagi gagal: {type(exc).__name__}")
                    return True
            if command == "accept":
                if self._pending_transcript:
                    self._gui_confirmation_id = None
                    return self._handle("f8")
                return True
            if command == "edit":
                from satou.voice.transcript_editor import validate_edited_transcript
                validated = validate_edited_transcript(text)
                if validated is not None:
                    self._stop_confirmation_audio()
                    self._pending_transcript = validated
                    self._pending_correction = None
                    self._visual("publish_voice_text", "voice.preview",
                                 "voice-preview", validated)
                return True
            return True
        if action == "gui_tool_prepare":
            self._prepare_gui_tool(payload)
            return True
        if action == "gui_tool_decision":
            self._decide_gui_tool(payload)
            return True
        if action == "gui_command_approval_decision":
            if type(payload) is tuple and len(payload) == 2:
                decision, feed = payload
                if feed is getattr(self, "_visual_feed", None):
                    from satou.voice.capri_command_launch_chat_ctr02 import handle_approval_decision
                    handle_approval_decision(self, decision, feed)
            return True
        if action == "facts_request":
            self._handle_facts(payload)
            return True
        if action == "workspace_voice":
            cancel, data = payload
            if (cancel is self._cancel and not cancel.is_set()
                    and getattr(self.settings, "assistant_enabled", True)):
                self._offer_workspace_intent(data, self._visual_feed)
            return True
        if action == "workspace_change":
            self._handle_workspace_change(payload)
            return True
        if action == "productivity_request":
            self._handle_productivity_request(payload)
            return True
        if action == "suggestions_request":
            self._handle_suggestions(payload)
            return True
        if action == "perception_request":
            self._handle_perception(payload)
            return True
        if action == "capri_memory_request":
            self._handle_capri_manual_memory(payload)
            return True
        if action == "correction_request":
            self._handle_desktop_correction(payload)
            return True
        if action == "library_request":
            self._handle_library(payload)
            return True
        if action == "memory_request":
            self._handle_memory(payload)
            return True
        if action == "personality_request":
            self._handle_personality(payload)
            return True
        if action == "studio_request":
            self._handle_studio(payload)
            return True
        if action == "character_switch":
            controller = getattr(self, "_desktop_correction_ui", None)
            if controller is not None:
                controller.clear()
            if getattr(self, "_workspace_changes", None):
                self._workspace_changes.clear()
            self._handle_character_switch(payload)
            return True
        if action == "quit":
            self._capri_guided_speech_pending = None
            self._publish_guided_options()
            controller = getattr(self, "_desktop_correction_ui", None)
            if controller is not None:
                controller.clear()
            owned_at_quit = self._cancel_gesture_owned()
            self._confirmation_prompt_started = None
            self._stop_confirmation_audio()
            self._pending_transcript = None
            self._pending_correction = None
            if not owned_at_quit and self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=True)
            self._cancel.set()
            return False
        if action == "gui_catalog":
            from satou.desktop_bridge.voice_feed import GUI_CATALOG_COMMANDS, MAX_GUI_RESULT_CHARS
            from satou.tools.catalog import format_tool_catalog
            from satou.tools.registry import SafeToolRegistry
            from satou.tools.agent_desktop_readonly_h36 import capri_agent_desktop_enabled

            if not isinstance(payload, tuple) or len(payload) != 3:
                return True
            request_id, command, feed = payload
            if feed is None or feed is not self._visual_feed or command not in GUI_CATALOG_COMMANDS:
                return True
            if not getattr(self.settings, "assistant_enabled", True):
                feed.publish_result(request_id, "Mode Assistant nonaktif.", error=True)
            elif self.phase != VoicePhase.IDLE or (self._worker is not None and self._worker.is_alive()):
                feed.publish_result(request_id, "Selesaikan percakapan yang sedang berlangsung.", error=True)
            else:
                catalog = format_tool_catalog(
                    SafeToolRegistry(
                        self.settings.workspace,
                        enable_agent_desktop=capri_agent_desktop_enabled(self.settings)),
                    as_json=command == "/tools --json")
                if len(catalog) > MAX_GUI_RESULT_CHARS:
                    feed.publish_result(request_id, "Katalog terlalu panjang. Buka katalog lewat CLI.", error=True)
                else:
                    feed.publish_result(request_id, catalog)
            return True
        if action in ("gui_chat", "gui_research"):
            # Only the Windows stdout reader can submit a validated tuple.
            research = action == "gui_research"
            if not isinstance(payload, tuple) or len(payload) != (4 if research else 3):
                return True
            request_id, text, *extra, feed = payload
            avatar_scene = None
            pending = getattr(self, "_capri_avatar_scene_pending", None)
            self._capri_avatar_scene_pending = None  # consumed, not cached
            if (not research and type(pending) is tuple and len(pending) == 5
                    and pending[0] == request_id
                    and pending[4] is feed and feed is self._visual_feed
                    and getattr(self.settings, "character_id", "") == "capri"
                    and time.monotonic() - pending[3] <= 5.0):
                avatar_scene = (pending[1], pending[2])
            if research and (feed is None or feed is not self._visual_feed):
                return True
            from satou.desktop_bridge.voice_feed import validate_gui_chat, validate_gui_research
            import json
            data = {"text": text, "provider": extra[0]} if research else {"text": text}
            line = json.dumps({
                "version": 1, "type": "web.research" if research else "chat.submit",
                "request_id": request_id, "payload": data,
            }, ensure_ascii=False)
            validate = validate_gui_research if research else validate_gui_chat
            if validate(line) != (request_id, text, *extra):
                return True
            if research and (not getattr(self.settings, "assistant_enabled", True)
                             or getattr(self.settings, "web_search_mode", "off") != "manual"
                             or extra[0] != getattr(self.settings, "search_provider", "")):
                feed.publish_result(request_id, "Riset web tidak tersedia pada sesi ini.", error=True)
                return True
            from satou.voice.ciae_task_status import is_stop
            if (not research and feed is self._visual_feed and
                    getattr(self.settings,"character_id","")=="capri" and is_stop(text)):
                if self.phase in (VoicePhase.PROCESSING,VoicePhase.SPEAKING):
                    self._cancel.set()
                    message="Penghentian diminta. Aksi yang sudah terkirim mungkin telah terjadi."
                else:
                    message="Tidak ada tugas aktif yang perlu dihentikan."
                feed.publish_chat_backend(request_id,"local")
                feed.publish_result(request_id,message)
                return True
            if self.phase != VoicePhase.IDLE or (
                    self._worker is not None and self._worker.is_alive()):
                feed.publish_result(request_id,
                                    f"{getattr(self.settings, 'name', 'Satou')} sedang sibuk; selesaikan voice terlebih dahulu.",
                                    error=True)
                return True
            if not research and feed is self._visual_feed and feed is not None:
                from satou.voice.capri_living_conversation import consume
                living_reply = consume(self, text, time.monotonic())
                if living_reply is not None:
                    self._cancel = threading.Event()
                    self.phase = VoicePhase.PROCESSING
                    self._worker = threading.Thread(
                        target=self._process_gui_chat,
                        args=(request_id,text,self._cancel,feed),
                        kwargs={"living_reply":living_reply},
                        daemon=True,name="capri-living-reply")
                    self._worker.start()
                    return True
            # C7A.1 answers capability questions from local contract metadata,
            # independently of the C7A preview flag; no worker or model call.
            from satou.tools.capri_tool_capability_h36c7a1 import capability_answer
            capability = capability_answer(
                self.settings, request_id, text,
                trusted_gui=(feed is not None and feed is self._visual_feed
                             and getattr(feed, "_closed", True) is False),
                research=research,
            )
            if capability is not None:
                self._ciae_context=None
                self._capri_recent_model_answer = None
                self._capri_guided_speech_pending = None
                self._desktop_groq_turn = None
                self._publish_guided_options(feed=feed)
                feed.publish_chat_backend(request_id, "local")
                feed.publish_result(request_id, capability)
                print("[H36-C7A.1] local tool capability answer")
                return True
            # C7B: only the trusted typed owner path may propose/dispatch
            # a bounded local read; never pass a recognized intent to Groq.
            from satou.voice.capri_local_tool_routing_h36c7b import try_route
            if try_route(self, request_id, text, feed, research=research):
                return True
            # C7A local typed preview: this branch deliberately returns before
            # any model, workspace intent, worker, registry or planner call.
            from satou.tools.capri_natural_intent_h36c7a import (
                preview_for_typed_chat, preview_receipt,
            )
            shadow = preview_for_typed_chat(
                self.settings, request_id, text,
                trusted_gui=(feed is not None and feed is self._visual_feed
                             and getattr(feed, "_closed", True) is False),
                research=research,
            )
            if shadow is not None:
                self._capri_recent_model_answer = None
                self._capri_guided_speech_pending = None
                self._desktop_groq_turn = None
                self._publish_guided_options(feed=feed)
                feed.publish_chat_backend(request_id, "local")
                feed.publish_result(request_id, preview_receipt(shadow))
                print("[H36-C7A] local intent preview=" + shadow.intent)
                return True
            # Location and pose follow-ups bypass the cloud even in Groq mode.
            local_avatar_turn = False
            if (not research and avatar_scene is not None and
                    getattr(self.settings, "character_id", "") == "capri"):
                from satou.core.capri_avatar_presence_h39ne1f2 import question_type
                previously = getattr(self, "_capri_avatar_last_reply_at", -1.0)
                recent = previously >= 0 and time.monotonic() - previously <= 90.0
                local_avatar_turn = question_type(
                    text, recent_presence=recent) in ("location", "followup")
            # Fixed local dock acknowledgements also bypass Groq and must
            # never be mislabeled as an active cloud request by owner events.
            local_dock_turn = False
            if (not research and feed is self._visual_feed
                    and getattr(self.settings, "character_id", "") == "capri"):
                from satou.core.capri_dock_ack_h39ne1f4c import local_dock_ack
                local_dock_turn = local_dock_ack(text, request_id) is not None
            from satou.core.groq_chat_gateway_h39 import state as groq_state
            cloud_active = (not research and not local_avatar_turn and not local_dock_turn
                            and not request_id.startswith("chat-ws-")
                            and getattr(self.settings, "character_id", "") == "capri"
                            and groq_state(self.assistant).active)
            # Local Workspace intents retain their prior approved path even
            # when Groq text chat is ON; never upload a tool-like request.
            if (not research and feed is self._visual_feed
                    and getattr(self.settings, "assistant_enabled", True)):
                from satou.productivity.intent import workspace_intent
                candidate = workspace_intent(text)
                if candidate:
                    if not self._offer_workspace_intent(candidate, feed, request_id):
                        feed.publish_result(request_id, "Workspace sedang tidak tersedia.", error=True)
                    return True
            self._cancel = threading.Event()
            self._desktop_groq_turn = request_id if cloud_active else None
            self.phase = VoicePhase.PROCESSING
            self._worker = threading.Thread(
                target=self._process_gui_research if research else self._process_gui_chat,
                args=(request_id, text, self._cancel, feed),
                kwargs={} if research else {"avatar_scene": avatar_scene},
                daemon=True, name="satou-avatar-typed-chat",
            )
            self._worker.start()
            return True
        if action == "warning":
            print(f"[Satou] {payload}")
        elif action == "voice_structured_approval":
            if (self.phase == VoicePhase.PROCESSING
                    and getattr(self.settings, "voice_structured_router_enabled", False)
                    and isinstance(payload, tuple) and len(payload) in (2, 3)
                    and payload[0] is self._cancel and not self._cancel.is_set()):
                if len(payload) == 2:
                    # Preserve legacy callback signature when guard is OFF.
                    self._approve_voice_structured_tool(payload[0], payload[1])
                else:
                    self._approve_voice_structured_tool(
                        payload[0], payload[1], payload[2]
                    )
        elif action == "voice_tool_approval":
            if (self.phase == VoicePhase.PROCESSING and
                    isinstance(payload, tuple) and len(payload) == 2 and
                    payload[0] is self._cancel and not self._cancel.is_set()):
                self._approve_voice_readonly_tool(payload[0], payload[1])
        elif action == "max_recording":
            if self._cancel_gesture_owned():
                return True
            if self.phase == VoicePhase.RECORDING:
                print("[Satou] Durasi maksimum tercapai.")
                self._stop_recording(discard=False)
        elif action == "correction_required":
            if self.phase == VoicePhase.PROCESSING and not self._cancel.is_set():
                from satou.voice.contextual_corrector import CorrectionProposal, proposal_prompt
                if isinstance(payload, CorrectionProposal):
                    self._pending_transcript = payload.proposed
                    self._gui_confirmation_id = "confirm-" + uuid.uuid4().hex
                    self._visual("publish_voice_text", "voice.preview", "voice-preview", payload.proposed)
                    from satou.voice.confirmation_style import (
                        review_message, review_display_text,
                    )
                    self._review_sequence += 1
                    msg = review_message("capri", "correction",
                                         self._pending_transcript,
                                         self._review_sequence)
                    self._visual("publish_voice_confirmation", self._gui_confirmation_id,
                                 self._pending_transcript,
                                 review_display_text(msg, self._pending_transcript))
                    self._pending_correction = payload
                    self.phase = VoicePhase.CONFIRMING
                    self._confirmation_prompt_started = time.perf_counter()
                    if self._visual_feed is not None and getattr(self.settings, "character_id", "") == "capri":
                        print("[Satou] Konfirmasi suara Capri tersedia di popup (F7/F8/F9/ESC tetap aktif).")
                        self._start_confirmation_audio(
                            payload.proposed,
                            capri_review_text=msg)
                    else:
                        print("[Satou] " + proposal_prompt(payload))
                        self._start_confirmation_audio(payload.proposed)
        elif action == "confirm_required":
            if self.phase == VoicePhase.PROCESSING and not self._cancel.is_set():
                from satou.voice.confirmation import confirmation_prompt
                self._pending_correction = None
                self._pending_transcript = str(payload)
                self._gui_confirmation_id = "confirm-" + uuid.uuid4().hex
                self._visual("publish_voice_text", "voice.preview", "voice-preview", self._pending_transcript)
                from satou.voice.confirmation_style import (
                    review_message, review_display_text,
                )
                self._review_sequence += 1
                msg = review_message("capri",
                                     "empty" if not self._pending_transcript else "uncertain",
                                     self._pending_transcript, self._review_sequence)
                self._visual("publish_voice_confirmation", self._gui_confirmation_id,
                             self._pending_transcript,
                             review_display_text(msg, self._pending_transcript))
                self.phase = VoicePhase.CONFIRMING
                self._confirmation_prompt_started = time.perf_counter()
                if self._visual_feed is not None and getattr(self.settings, "character_id", "") == "capri":
                    print("[Satou] Konfirmasi suara Capri tersedia di popup (F7/F8/F9/ESC tetap aktif).")
                else:
                    print("[Satou] " + confirmation_prompt(self._pending_transcript))
                if (getattr(self.settings, "assistant_enabled", True)
                        and getattr(self.settings, "voice_intent_clarity_guard_enabled", False)):
                    from satou.voice.intent_clarity_s10 import needs_screen_target_review
                    if needs_screen_target_review(self._pending_transcript):
                        print("[Satou] S10.5-C: label pencarian layar tidak jelas. "
                              "Gunakan F7 untuk memperbaiki kalimat atau F9 untuk "
                              "rekam ulang. F8 saja tidak menjalankan pencarian.")
                if self._visual_feed is not None and getattr(self.settings, "character_id", "") == "capri":
                    self._start_confirmation_audio(
                        self._pending_transcript,
                        capri_review_text=msg)
                else:
                    self._start_confirmation_audio(self._pending_transcript)
        elif action == "f7":
            if self.phase != VoicePhase.CONFIRMING:
                print("[Satou] F7 hanya tersedia saat menunggu konfirmasi transkrip.")
            elif os.getenv("SATOU_CAPRI_WINDOWED_LAUNCH") == "1":
                if (getattr(self.settings, "character_id", "") == "capri"
                        and self._gui_confirmation_id and self._pending_transcript):
                    self._visual("publish_voice_confirmation", self._gui_confirmation_id,
                                 self._pending_transcript, "Periksa transkrip sebelum mengirim.",
                                 open_editor=True)
                return True
            else:
                from satou.voice.transcript_editor import edit_pending_transcript
                self._stop_confirmation_audio()
                # TTS is asynchronous; never show F7 input while the
                # confirmation voice is still printing/playback-running.
                if not self._await_confirmation_audio_idle():
                    print("[Satou] Audio konfirmasi masih aktif; "
                          "koreksi terminal belum dibuka. Coba F7 lagi.")
                    return True
                self._terminal_editing = True
                try:
                    edited = edit_pending_transcript(self._pending_transcript)
                except KeyboardInterrupt:
                    # Propagate Ctrl+C to VoiceEngine.run for orderly shutdown.
                    raise
                except Exception as exc:
                    print(f"[Satou] Koreksi terminal tidak tersedia: {type(exc).__name__}.")
                    edited = None
                finally:
                    self._terminal_editing = False
                if edited is not None:
                    from satou.voice.transcript_editor import validate_edited_transcript
                    validated = validate_edited_transcript(edited)
                    if validated is None:
                        print("[Satou] Koreksi tidak valid; transkrip lama dipertahankan.")
                    else:
                        if validated != self._pending_transcript:
                            self._pending_transcript = validated
                            # Manual edits never constitute approval of a suggested alias.
                            self._pending_correction = None
                        self._visual("publish_voice_text", "voice.preview", "voice-preview", self._pending_transcript)
                        print(f"[Satou] Teks siap: {self._pending_transcript!r}. Tekan F8 untuk mengirim, F9 untuk merekam ulang, ESC untuk batal.")
                else:
                    print("[Satou] Koreksi dibatalkan; transkrip lama tetap ada.")
        elif action == "f8":
            if self.phase == VoicePhase.CONFIRMING and self._pending_transcript:
                self._gui_confirmation_id = None
                confirmed = self._pending_transcript
                proposal = self._pending_correction
                if (getattr(self.settings, "voice_intent_clarity_guard_enabled", False)
                        and getattr(self.settings, "profile", False)
                        and self._confirmation_prompt_started is not None):
                    print("[Profile] S10.5-C transcript review (incl. F7): "
                          f"{time.perf_counter()-self._confirmation_prompt_started:.3f}s")
                self._confirmation_prompt_started = None
                self._pending_correction = None
                self._stop_confirmation_audio()
                if proposal is not None and getattr(self.settings, "stt_vocabulary_learning", False):
                    from satou.voice.contextual_corrector import CorrectionProposal
                    if isinstance(proposal, CorrectionProposal):
                        from satou.voice.vocabulary import load_vocabulary
                        from satou.voice.vocabulary_learning import save_approved_alias
                        stored = save_approved_alias(
                            proposal.heard, proposal.canonical,
                            catalog=load_vocabulary(),
                        )
                        if stored:
                            print("[Satou] Alias koreksi disimpan secara lokal.")
                        else:
                            print("[Satou] Alias tidak tersimpan; koreksi F8 tetap digunakan.")
                self._pending_transcript = None
                self._cancel = threading.Event()
                self.phase = VoicePhase.PROCESSING
                self._worker = threading.Thread(
                    target=self._process_turn,
                    args=(None, self._cancel, confirmed),
                    daemon=True,
                )
                self._worker.start()
                print("[Satou] Transkripsi dikonfirmasi, memproses permintaan...")
        elif action == "f9":
            if self._cancel_gesture_owned():
                return True
            if self.phase == VoicePhase.CONFIRMING:
                self._gui_confirmation_id = None
                self._confirmation_prompt_started = None
                self._stop_confirmation_audio()
                self._pending_transcript = None
                self._pending_correction = None
                self._start_recording()
            elif self.phase == VoicePhase.IDLE:
                self._start_recording()
            elif self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=False)
            else:
                print("[Satou] Masih memproses; gunakan ESC untuk membatalkan.")
        elif action == "esc":
            self._capri_guided_speech_pending = None
            self._publish_guided_options()
            if self._cancel_gesture_owned():
                return True
            if self.phase == VoicePhase.CONFIRMING:
                self._gui_confirmation_id = None
                self._confirmation_prompt_started = None
                self._stop_confirmation_audio()
                self._pending_transcript = None
                self._pending_correction = None
                self.phase = VoicePhase.IDLE
                print("[Satou] Transkripsi dibatalkan; tidak dikirim ke AI.")
            elif self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=True)
            elif self.phase in (VoicePhase.PROCESSING, VoicePhase.SPEAKING):
                self._cancel.set()
                print("[Satou] Interupsi diminta. Respons akan diabaikan bila masih diproses.")
        elif action == "speaking":
            if self.phase == VoicePhase.PROCESSING and not self._cancel.is_set():
                self.phase = VoicePhase.SPEAKING
        elif action == "ace_action_voice_done":
            ident, outcome, cancel, feed = payload
            if feed is self._visual_feed:
                # This event follows the worker's done event. Never report
                # success for a superseded or interrupted voice session.
                if cancel.is_set() or cancel is not self._cancel or self.phase != VoicePhase.IDLE:
                    outcome = "cancelled"
                current = getattr(self, "_living_voice_owner", None)
                if current is not None and current[0] == ident and current[3] is cancel:
                    self._living_voice_owner = None
                    source = "preview" if current[2] else ("startup" if current[1].startswith("living-start-") else "random")
                    print(f"[LIVING-AUDIO] source={source} cue={current[1]} state={outcome}")
                    from satou.voice.capri_living_conversation import completed_invitation
                    self._living_invitation = completed_invitation(
                        ident, current[1], current[2], outcome, time.monotonic())
                feed.publish_ace_action_voice_result(ident, outcome)
            else:
                current = getattr(self, "_living_voice_owner", None)
                if current is not None and current[0] == ident and current[3] is cancel:
                    self._living_voice_owner = None
                    self._living_invitation = None
        elif action == "done":
            # A previous worker may finish after F9 has already opened a new
            # recording, or while the user reviews a pending transcript.
            # Neither event may knock the main thread out of its new phase.
            if payload is not None and payload is not self._cancel:
                return True
            if self.phase == VoicePhase.CONFIRMING:
                self._worker = None
                return True
            if self.phase not in (VoicePhase.PROCESSING, VoicePhase.SPEAKING):
                return True
            self._worker = None
            self.phase = VoicePhase.IDLE
            from satou.voice.capri_planner_gui_h36c6c import deliver_gui_planner
            deliver_gui_planner(self)
            pending_voice_tool = getattr(self, "_capri_voice_tool_delivery", None)
            self._capri_voice_tool_delivery = None
            if pending_voice_tool is not None and not self._cancel.is_set():
                stage, target = pending_voice_tool
                # FIFO after voice.phase=idle; WinForms independently
                # validates tool IDs against its local read-only catalog.
                self._visual("publish_capri_voice_tool",
                             "vtool-" + uuid.uuid4().hex,
                             "off" if stage == "cancel" else stage, target)
            from satou.voice.capri_command_launch_chat_ctr02 import finish_deferred_decision
            finish_deferred_decision(self)
            print("[Satou] Siap. F9 untuk bicara.")
        return True

    def warmup(self) -> None:
        """Warm STT/TTS; avoid irrelevant legacy LLM loads on Capri desktop."""
        if not self.settings.warmup_voice:
            return
        print("[Satou] Menyiapkan STT/TTS (cold start)...")
        # Capri desktop starts in a local-safe state; typed Groq needs a
        # fresh owner approval, and local Qwen is loaded on first use.
        # Preloading chat_model_for here would warm legacy Gemma even when
        # neither the desktop Cloud route nor its Qwen fallback uses it.
        capri_desktop = (getattr(self.settings, "character_id", "") == "capri"
                         and self._visual_feed is not None)
        if capri_desktop:
            if self.settings.profile:
                print("[Profile] Ollama preload: skipped (Capri desktop; lazy local Qwen)")
        else:
            start = time.perf_counter()
            try:
                stats = self.assistant.local.preload(
                    chat_model_for(self.settings), keep_alive=self.settings.keep_alive,
                    num_ctx=self.settings.num_ctx,
                )
                if self.settings.profile:
                    print(f"[Profile] Ollama preload: {time.perf_counter()-start:.2f}s; "
                          f"load_duration={stats.get('load_duration', 0)/1e9:.2f}s")
            except Exception as exc:
                print(f"[Satou] Preload Ollama dilewati: {exc}")
        try:
            start = time.perf_counter()
            with self._whisper_lock:
                if self._model is None:
                    self._model = self._load_whisper_model()
                self._whisper_last_activity = time.monotonic()
            if self.settings.profile:
                print(f"[Profile] Whisper preload: {time.perf_counter()-start:.2f}s")
        except Exception as exc:
            print(f"[Satou] Preload Whisper dilewati: {exc}")
        try:
            from satou.voice.tts import warmup_piper, tts_backend
            from satou.voice.voice_profiles import selected_piper_model
            backend = tts_backend(self.settings.tts_backend, selected_piper_model(self.settings))
            print(f"[Satou] TTS backend: {backend}")
            piper_time = warmup_piper(self.settings)
            if piper_time is not None and self.settings.profile:
                print(f"[Profile] Piper preload: {piper_time:.2f}s (CPU)")
            elif backend in {"supertonic", "hybrid"}:
                from satou.voice.supertonic_backend import warmup_supertonic
                from satou.voice.runtime_style import preset_for, voice_settings
                voice_config = voice_settings(self.settings, preset_for(self.settings, backend))
                if backend == "hybrid":
                    print("[Satou] Hybrid: Indonesia=Supertonic, English=Kokoro (lazy CPU load).")
                load_seconds = warmup_supertonic(voice_config)
                if self.settings.profile:
                    print(f"[Profile] Supertonic preload: {load_seconds:.2f}s (CPU)")
            elif backend == "kokoro":
                from satou.voice.kokoro_backend import WORKER
                print("[Satou] Kokoro English voice pack (CPU). Indonesian speech is not supported by this pack.")
                from satou.voice.runtime_style import preset_for, voice_settings
                seconds = WORKER.warmup(voice_settings(self.settings, preset_for(self.settings, backend)))
                if self.settings.profile:
                    print(f"[Profile] Kokoro preload: {seconds:.2f}s (CPU)")
            elif backend == "windows":
                print("[Satou] Piper belum dikonfigurasi. Memakai Windows Speech.")
        except Exception as exc:
            print(f"[Satou] Peringatan TTS: {exc}")
            print("[Satou] Periksa konfigurasi backend TTS dan jalur model pada .env")
        print("[Satou] Persiapan selesai. Siap menerima input F9.")

    def run(self) -> None:
        try:
            from pynput import keyboard
        except ImportError as exc:
            raise RuntimeError("Install requirements-voice.txt terlebih dahulu") from exc

        from satou.settings import ROOT
        from satou.voice.keyboard_shortcuts import load, VoiceShortcuts, virtual_key, capture_window_active
        mapping,shortcut_source=load(ROOT)
        shortcuts=VoiceShortcuts(mapping)

        def on_press(key):
            vk=virtual_key(key)
            capturing=(self._visual_feed is not None and vk in shortcuts.watched and capture_window_active())
            name=shortcuts.press(vk,enabled=not self._terminal_editing,capturing=capturing)
            if name:
                self.events.put((name,None))

        def on_release(key):
            shortcuts.release(virtual_key(key))

        listener = None
        started = False
        try:
            self.warmup()
            print(f"{getattr(self.settings, 'name', 'Satou')} Voice v6 S6c | {mapping['mic'] or 'OFF'}: rekam / ulang | {mapping['confirm'] or 'OFF'}: konfirmasi | {mapping['edit'] or 'OFF'}: edit di terminal | ESC: batal / stop | F12: STOP Gesture | Ctrl+C: keluar")
            print("[KEYBOARD-SHORTCUTS] source="+shortcut_source)
            from satou.voice.intent_clarity_s10 import voice_clarity_status
            print(voice_clarity_status(self.settings))
            print("Catatan: ESC menghentikan playback. Streaming Ollama berhenti pada token berikutnya.")
            listener = keyboard.Listener(on_press=on_press, on_release=on_release)
            listener.start()
            started = True
            self._voice_ready = True
            self._visual("publish_voice_ready")
            while True:
                self._gesture_dictation.tick()
                settings = self.settings
                if getattr(settings, "character_id", "") == "capri":
                    whisper_idle = getattr(settings, "whisper_idle_seconds", 0)
                    supertonic_idle = getattr(settings, "supertonic_idle_seconds", 0)
                    if whisper_idle or supertonic_idle:
                        idle = self._workspace_idle()
                        if whisper_idle:
                            self._release_whisper_if_idle(whisper_idle, idle=idle)
                        if supertonic_idle and getattr(settings, "tts_backend", "") in {"supertonic", "hybrid"}:
                            from satou.voice.supertonic_backend import WORKER
                            WORKER.reap_if_idle(supertonic_idle, idle=idle)
                reaction_cancel = getattr(self, "_headpat_voice_cancel", None)
                if reaction_cancel is not None and not reaction_cancel.is_set():
                    from satou.voice.aie_headpat_audio import mode_allows, read_mode
                    if not mode_allows(read_mode(), getattr(self, "_headpat_voice_cue", None)):
                        reaction_cancel.set()
                        publish = getattr(self._visual_feed, "publish_headpat_voice_state", None)
                        if callable(publish):
                            publish(self._headpat_voice_id, "cancelled")
                try:
                    action, payload = self.events.get(timeout=0.1)
                    if not self._handle(action, payload):
                        break
                except queue.Empty:
                    # PC bridge heartbeat expires without any implicit rearm
                    # even if the avatar silently freezes or loses IPC.
                    self._pc_session.fresh(now=time.monotonic(),
                                           connected=self._visual_feed is not None
                                           and not getattr(self._visual_feed, "_closed", False))
                    pending = getattr(self, "_pc_action_pending", None)
                    if (pending is not None and
                            time.monotonic() - pending[2]._issued_at > 30):
                        self._revoke_pc_action()
                    # Hard 20s cap for a gesture-owned recorder, even if
                    # the pose or camera process stops reporting edges.
                    started = self._gesture_mic_started_ms
                    if (started is not None and
                            int(time.monotonic()*1000) - started >= 20000):
                        self._cancel_gesture_owned()
                        self._gesture_mic_started_ms = None
                    # Guarantee expiry even if a stalled audio driver stops
                    # calling PortAudio: never keep GUI Mic open indefinitely.
                    policy = self._mic_silence_policy
                    if policy is not None and self.phase == VoicePhase.RECORDING:
                        timeout = policy.deadline(time.monotonic())
                        if timeout is not None:
                            self._handle("mic_silence_timeout", (policy, timeout))
                    continue
        except KeyboardInterrupt:
            if started:
                print("\n[Satou] Menutup voice mode...")
            else:
                print("\n[Satou] Startup dibatalkan. Menutup voice mode...")
        finally:
            self._voice_ready = False
            self._gesture_dictation.cancel()
            self._revoke_pc_action()
            owned_at_shutdown = self._cancel_gesture_owned()
            self._cancel.set()
            self._stop_confirmation_audio()
            if not owned_at_shutdown and self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=True)
            if listener is not None:
                listener.stop()
            if self._worker is not None:
                self._worker.join(timeout=2.0)
            # Release the external ONNX process on voice mode shutdown.
            if getattr(self.settings, "tts_backend", "").strip().lower() in {"supertonic", "hybrid"}:
                from satou.voice.supertonic_backend import WORKER
                WORKER.close()
            if getattr(self.settings, "tts_backend", "").strip().lower() in {"kokoro", "hybrid"}:
                from satou.voice.kokoro_backend import WORKER
                WORKER.close()
