"""Satou Voice Engine v3: one keyboard listener, one recorder, one active turn.

Windows desktop mode. Microphone and cloud TTS are opt-in via --voice.
No automatic PC action execution occurs from transcribed speech.
"""
from __future__ import annotations

from enum import Enum
from pathlib import Path
import queue
import tempfile
import threading
import time
import wave

from satou.voice.nro_progress import VoiceProgressGate
from satou.voice.contextual_stt import SessionSTTHints, selective_review_reason
from satou.voice.entity_review import entity_review_reason
from satou.voice.typed_correction import TypedCorrectionBuffer, validate_typed_correction


SAMPLE_RATE = 16000


class VoicePhase(str, Enum):
    IDLE = "idle"
    RECORDING = "recording"
    PROCESSING = "processing"
    SPEAKING = "speaking"
    CONFIRMING = "confirming"
    TYPING_CORRECTION = "typing_correction"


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

    def __init__(self, assistant, *, max_seconds: int = 60):
        self.assistant = assistant
        self.settings = assistant.settings
        self.max_seconds = max_seconds
        self.phase = VoicePhase.IDLE
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self._chunks: list[bytes] = []
        self._frames = 0
        self._stream = None
        self._model = None
        self._cancel = threading.Event()
        self._worker: threading.Thread | None = None
        self._pressed: set[str] = set()
        self._pending_transcript: str | None = None
        self._typed_buffer = TypedCorrectionBuffer()
        self._console_extended_key = False
        # Console input is not global: pynput can see F7 even when the
        # terminal itself has no keyboard focus. Show a single local hint
        # if no character is received, without recording keys elsewhere.
        self._typed_input_started = 0.0
        self._typed_focus_reminded = False
        self._last_stt_score: float | None = None
        # E5g-d2: ephemeral topic ONLY from explicitly F7/F8-approved text.
        # No transcript text, alias, or personal vocabulary is retained here.
        self._stt_hints = SessionSTTHints(
            enabled=getattr(self.settings, "stt_context_hints_enabled", False),
            topic=getattr(self.settings, "stt_context_topic", "auto"),
        )
        self._confirmation_cancel = threading.Event()
        self._confirmation_worker: threading.Thread | None = None
        # E5g-a: no worker/timer; only this existing voice UI event loop
        # may print a small, opt-in, once-per-turn nonverbal status.
        self._nro_progress = VoiceProgressGate.from_settings(self.settings)

    def _nro_tick(self) -> None:
        status = self._nro_progress.maybe_status(
            now=time.perf_counter(), turn=self._cancel,
            processing=self.phase == VoicePhase.PROCESSING,
            cancelled=self._cancel.is_set(),
        )
        if status is not None:
            print(status)

    def _record_callback(self, indata, frames, _time_info, status) -> None:
        if status:
            self.events.put(("warning", f"Audio device: {status}"))
        self._chunks.append(indata.tobytes())
        self._frames += frames
        if self._frames >= self.max_seconds * SAMPLE_RATE:
            self.events.put(("max_recording", None))

    def _start_recording(self) -> None:
        self._typed_buffer.clear()
        self._console_extended_key = False
        try:
            import sounddevice as sd
        except ImportError as exc:
            raise RuntimeError("Install requirements-voice.txt terlebih dahulu") from exc
        self._nro_progress.clear()
        self._chunks = []
        self._frames = 0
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

    def _stop_recording(self, *, discard: bool) -> None:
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
            target=self._process_turn, args=(audio, self._cancel), daemon=True
        )
        self._worker.start()
        print("[Satou] Memproses suara... (ESC untuk membatalkan respons)")

    def _transcribe(self, audio: bytes) -> str:
        from faster_whisper import WhisperModel
        from satou.voice.audio_quality import prepare_pcm, confidence_score

        self._last_stt_score = None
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
            self._model = WhisperModel(
                self.settings.stt_model,
                device=self.settings.stt_device,
                compute_type=self.settings.stt_compute,
            )
            if self.settings.profile:
                print(f"[Profile] Whisper load: {time.perf_counter()-model_start:.2f}s")
        with tempfile.TemporaryDirectory(prefix="satou-stt-") as folder:
            path = Path(folder) / "input.wav"
            with wave.open(str(path), "wb") as writer:
                writer.setnchannels(1)
                writer.setsampwidth(2)
                writer.setframerate(SAMPLE_RATE)
                writer.writeframes(audio)
            segments, _ = self._model.transcribe(
                str(path),
                language=self.settings.language,
                vad_filter=True,
                beam_size=self.settings.stt_beam,
                condition_on_previous_text=False,
                initial_prompt=(
                    self._stt_hints.prompt_for_next_utterance(
                        self.settings.stt_prompt or ""
                    ) or None
                ),
            )
            segments = list(segments)
            score = confidence_score(segments)
            self._last_stt_score = score
            if getattr(self.settings, "profile", False) and score is not None:
                print(f"[Profile] Whisper confidence (avg logprob): {score:.2f}")
            threshold = getattr(self.settings, "stt_min_logprob", -1.2)
            if score is not None and score < threshold and not getattr(self.settings, "voice_confirmation", True):
                print("[Satou] Ucapan kurang jelas; coba ulangi perlahan.")
                return ""
            return join_segments(segments)

    def _speak(self, text: str, cancel: threading.Event) -> None:
        from satou.voice.tts import speak

        def on_speaking():
            self.events.put(("speaking", None))

        backend = speak(text, self.settings, cancel, on_speaking)
        if self.settings.profile and not cancel.is_set():
            print(f"[Profile] TTS backend: {backend}")

    def _process_turn(self, audio: bytes | None, cancel: threading.Event,
                      confirmed_text: str | None = None) -> None:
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
                return
            print(f"\nKamu (mic) > {transcript}" if confirmed_text is None
                  else f"\nKamu (confirmed) > {transcript}")
            from satou.voice.transcript_correction import normalize_transcript
            # A literal user-typed or F8-confirmed transcript is authoritative
            # for THIS turn. Do not apply guessed phrase rewrites to it.
            corrected, changed = normalize_transcript(
                transcript, enabled=(
                    confirmed_text is None and
                    getattr(self.settings, "stt_phrase_correction", True)
                )
            )
            if changed:
                print(f"[Satou] Koreksi transkrip: {transcript!r} -> {corrected!r}")
                transcript = corrected
            if confirmed_text is None:
                from satou.voice.confirmation import needs_confirmation
                if (getattr(self.settings, "voice_confirmation", True) and
                        (getattr(self.settings, "voice_review_all", False) or
                         needs_confirmation(
                             transcript, self._last_stt_score,
                             enabled=True,
                             threshold=getattr(self.settings, "voice_confirm_logprob", -0.85)
                         ) or (
                             getattr(self.settings, "stt_selective_review_enabled", False)
                             and selective_review_reason(transcript) is not None
                         ) or (
                             getattr(self.settings, "stt_entity_review_enabled", False)
                             and entity_review_reason(transcript) is not None
                         ))):
                    self.events.put(("confirm_required", transcript))
                    return
            # E5g-a starts only after transcription and any required
            # confirmation. No reading/printing of the transcript by NRO.
            if self._nro_progress.enabled:
                self.events.put(("nro_begin", (cancel, time.perf_counter())))
            # Transcribed audio remains chat input, never executable CLI.
            from satou.voice.tts import tts_backend
            streaming = bool(getattr(self.settings, "llm_streaming", False))
            is_piper = tts_backend(self.settings.tts_backend, self.settings.piper_model) == "piper"
            if streaming and is_piper and bool(getattr(self.settings, "tts_chunked", True)):
                from satou.voice.live_stream import speak_token_stream
                from satou.voice.piper_backend import PIPER_ENGINE

                def on_speaking():
                    self.events.put(("speaking", None))

                started = time.perf_counter()
                PIPER_ENGINE.load(self.settings.piper_model)
                # E5g-b: optional on-demand English voice for clearly
                # English speech phrases. No secondary voice is loaded at
                # startup or if it has not been explicitly configured.
                synth_kwargs = {}
                if getattr(self.settings, "piper_english_enabled", False):
                    from satou.voice.phrase_voice import routed_piper_engine
                    routed = routed_piper_engine(
                        self.settings, primary=PIPER_ENGINE
                    )
                    if routed is not PIPER_ENGINE:
                        synth_kwargs["engine"] = routed
                stream = self.assistant.reply_stream(transcript, cancel=cancel)
                if self._nro_progress.enabled:
                    # Keep single producer, no extra thread/model and no
                    # additional buffering; the first received token stops
                    # the "thinking" phase. Closing this wrapper closes
                    # the underlying model generator on ESC.
                    def watch_first_token(source):
                        notified = False
                        try:
                            for token in source:
                                if not notified and token and not cancel.is_set():
                                    notified = True
                                    self.events.put(("nro_first_token", cancel))
                                yield token
                        finally:
                            close = getattr(source, "close", None)
                            if callable(close):
                                close()
                    stream = watch_first_token(stream)
                result = speak_token_stream(
                    stream, self.settings, cancel, on_speaking=on_speaking,
                    **synth_kwargs,
                )
                if result["complete"] and result["answer"]:
                    print(f"\n{self.settings.name} [stream] > {result['answer']}")
                elif (cancel.is_set() and
                      getattr(self.settings, "voice_show_interrupted_text", False)):
                    # ESC stops speech; optionally show only text that the LLM
                    # had ALREADY produced. Never resume or write partial
                    # answers to any new storage/history here.
                    from satou.voice.interrupted_reply import interrupted_reply_line
                    preview = interrupted_reply_line(
                        result.get("answer"),
                        generation_complete=result.get("generation_complete") is True,
                        assistant_name=getattr(self.settings, "name", "Satou"),
                    )
                    if preview is not None:
                        print(preview)
                if self.settings.profile:
                    print(f"[Profile] Live response + TTS: {time.perf_counter()-started:.2f}s")
                return

            # v3 fallback for non-Piper backends or disabled streaming.
            started = time.perf_counter()
            reply, backend = self.assistant.reply(transcript)
            if self.settings.profile:
                print(f'[Profile] AI end-to-end: {time.perf_counter()-started:.2f}s')
            if cancel.is_set():
                return
            print(f"\n{self.settings.name} [{backend}] > {reply}")
            started = time.perf_counter()
            self._speak(reply, cancel)
            if self.settings.profile:
                print(f'[Profile] TTS synthesis + playback: {time.perf_counter()-started:.2f}s')
        except Exception as exc:
            self.events.put(("warning", f"Voice error: {exc}"))
        finally:
            self.events.put(("done", cancel))

    def _stop_confirmation_audio(self) -> None:
        """Cancel the separate confirmation prompt without touching the AI turn."""
        self._confirmation_cancel.set()

    def _start_confirmation_audio(self, transcript: str) -> None:
        """Speak an interruptible prompt, independent of LLM and its history."""
        if not getattr(self.settings, "voice_spoken_confirmation", False):
            return
        from satou.voice.confirmation import spoken_confirmation_prompt
        cancel = threading.Event()
        self._confirmation_cancel = cancel
        prompt = spoken_confirmation_prompt(
            transcript,
            typed_enabled=getattr(self.settings, "voice_typed_correction_enabled", False),
        )

        def play_prompt() -> None:
            try:
                from satou.voice.tts import speak
                speak(prompt, self.settings, cancel)
            except Exception as exc:
                if not cancel.is_set():
                    self.events.put(("warning", f"Audio konfirmasi gagal: {exc}"))

        self._confirmation_worker = threading.Thread(
            target=play_prompt, daemon=True, name="satou-confirmation-audio"
        )
        self._confirmation_worker.start()

    def _accept_confirmed_transcript(self, transcript: str, *, typed: bool) -> None:
        """One user-approved utterance, never a CLI/tool command or vocab write."""
        self._stop_confirmation_audio()
        # Only a real F8/F7 confirmation updates the *ephemeral topic*.
        # Never learn an alias or store the typed utterance in a lexicon.
        self._stt_hints.note_confirmed(transcript)
        self._pending_transcript = None
        self._typed_buffer.clear()
        self._console_extended_key = False
        self._cancel = threading.Event()
        self.phase = VoicePhase.PROCESSING
        self._worker = threading.Thread(
            target=self._process_turn,
            args=(None, self._cancel, transcript),
            daemon=True,
        )
        self._worker.start()
        if typed:
            print("[Satou] Koreksi ketikan diterima hanya untuk giliran ini; "
                  "tidak otomatis disimpan ke kamus.")
        else:
            print("[Satou] Transkripsi dikonfirmasi, memproses permintaan...")

    def _poll_typed_correction(self) -> None:
        """Read ONLY the local Windows console while F7 edit mode is active.

        No global character keyboard hook, blocking input() thread, background
        listener, shell execution, or persistent transcript collection.
        """
        if self.phase != VoicePhase.TYPING_CORRECTION:
            return
        try:
            import msvcrt
            # Unlike the global F7/F8/F9 hook, msvcrt only reads input
            # delivered to Satou's own Windows console. A user may have
            # pressed F7 while another app/terminal pane had focus.
            if (not self._typed_focus_reminded and
                    not self._typed_buffer.text and
                    self._typed_input_started > 0.0 and
                    time.monotonic() - self._typed_input_started >= 5.0 and
                    not msvcrt.kbhit()):
                self._typed_focus_reminded = True
                print("\n[Satou] Belum ada ketikan masuk. Klik jendela "
                      "PowerShell/terminal yang menjalankan Satou, "
                      "lalu ketik dan tekan Enter. F7 dapat terdeteksi "
                      "meskipun terminal belum fokus. ESC: batal.\n"
                      "Koreksi > ", end="", flush=True)
            for _ in range(64):
                if self.phase != VoicePhase.TYPING_CORRECTION or not msvcrt.kbhit():
                    break
                char = msvcrt.getwch()
                # Windows console function keys arrive as 2-byte sequences.
                if self._console_extended_key:
                    self._console_extended_key = False
                    continue
                if char in ("\x00", "\xe0"):
                    self._console_extended_key = True
                    continue
                result, value = self._typed_buffer.feed(char)
                if result == "echo":
                    self._typed_focus_reminded = True
                    print(value, end="", flush=True)
                elif result == "backspace":
                    print("\b \b", end="", flush=True)
                elif result == "cancel":
                    print()
                    self._handle("esc")
                    break
                elif result == "invalid":
                    self._typed_buffer.clear()
                    print("\n[Satou] Koreksi kosong/tidak valid. "
                          "Ketik satu baris yang benar, lalu Enter: ", end="", flush=True)
                elif result == "limit":
                    # Silent cap; no unbounded allocation or repeated warning.
                    continue
                elif result == "submit":
                    print()
                    self._handle("typed_correction", value)
                    break
        except (ImportError, OSError):
            self._typed_buffer.clear()
            self._console_extended_key = False
            self.phase = VoicePhase.CONFIRMING
            print("[Satou] Input ketikan melalui console Windows tidak tersedia. "
                  "Gunakan F8, F9, atau ESC.")

    def _handle(self, action: str, payload: object = None) -> bool:
        if action == "quit":
            self._nro_progress.clear()
            self._stop_confirmation_audio()
            self._pending_transcript = None
            self._typed_buffer.clear()
            self._console_extended_key = False
            if self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=True)
            self._cancel.set()
            return False
        if action == "nro_begin":
            # Ignore stale workers, confirmation prompts and canceled turns.
            if (self.phase == VoicePhase.PROCESSING and
                    isinstance(payload, tuple) and len(payload) == 2 and
                    payload[0] is self._cancel and not self._cancel.is_set()):
                self._nro_progress.begin(payload[0], now=payload[1])
        elif action == "nro_first_token":
            if (self.phase == VoicePhase.PROCESSING and
                    payload is self._cancel and not self._cancel.is_set()):
                self._nro_progress.first_token(payload)
        elif action == "warning":
            print(f"[Satou] {payload}")
        elif action == "max_recording":
            if self.phase == VoicePhase.RECORDING:
                print("[Satou] Durasi maksimum tercapai.")
                self._stop_recording(discard=False)
        elif action == "confirm_required":
            if self.phase == VoicePhase.PROCESSING and not self._cancel.is_set():
                from satou.voice.confirmation import confirmation_prompt
                self._pending_transcript = str(payload)
                self.phase = VoicePhase.CONFIRMING
                print("[Satou] " + confirmation_prompt(
                    self._pending_transcript,
                    typed_enabled=getattr(self.settings, "voice_typed_correction_enabled", False)
                ))
                self._start_confirmation_audio(self._pending_transcript)
        elif action == "f7":
            if (self.phase == VoicePhase.CONFIRMING and self._pending_transcript and
                    getattr(self.settings, "voice_typed_correction_enabled", False)):
                self._stop_confirmation_audio()
                self._typed_buffer.clear()
                self._console_extended_key = False
                self.phase = VoicePhase.TYPING_CORRECTION
                self._typed_input_started = time.monotonic()
                self._typed_focus_reminded = False
                print("[Satou] Ketik kalimat yang benar lalu Enter (maks. 500 karakter). "
                      "Pastikan jendela PowerShell/terminal Satou aktif. "
                      "F9: rekam ulang; ESC: batal.\nKoreksi > ", end="", flush=True)
        elif action == "typed_correction":
            if self.phase == VoicePhase.TYPING_CORRECTION:
                corrected = validate_typed_correction(payload)
                if corrected is None:
                    self._typed_buffer.clear()
                    print("[Satou] Koreksi ketikan tidak valid. Masukkan satu baris saja.")
                else:
                    self._accept_confirmed_transcript(corrected, typed=True)
        elif action == "f8":
            if self.phase == VoicePhase.CONFIRMING and self._pending_transcript:
                self._accept_confirmed_transcript(self._pending_transcript, typed=False)
        elif action == "f9":
            if self.phase in (VoicePhase.CONFIRMING, VoicePhase.TYPING_CORRECTION):
                self._stop_confirmation_audio()
                self._pending_transcript = None
                self._typed_buffer.clear()
                self._start_recording()
            elif self.phase == VoicePhase.IDLE:
                self._start_recording()
            elif self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=False)
            else:
                print("[Satou] Masih memproses; gunakan ESC untuk membatalkan.")
        elif action == "esc":
            if self.phase in (VoicePhase.CONFIRMING, VoicePhase.TYPING_CORRECTION):
                self._stop_confirmation_audio()
                self._pending_transcript = None
                self._typed_buffer.clear()
                self._console_extended_key = False
                self.phase = VoicePhase.IDLE
                print("[Satou] Transkripsi dibatalkan (ESC diterima); tidak dikirim ke AI.")
            elif self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=True)
            elif self.phase in (VoicePhase.PROCESSING, VoicePhase.SPEAKING):
                self._cancel.set()
                self._nro_progress.finish(self._cancel)
                print("[Satou] Interupsi diminta. Respons akan diabaikan bila masih diproses.")
        elif action == "speaking":
            if self.phase == VoicePhase.PROCESSING and not self._cancel.is_set():
                self._nro_progress.finish(self._cancel)
                self.phase = VoicePhase.SPEAKING
        elif action == "done":
            # A previous worker may finish after F9 has already opened a new
            # recording, or while the user reviews a pending transcript.
            # Neither event may knock the main thread out of its new phase.
            if payload is not None and payload is not self._cancel:
                return True
            self._nro_progress.finish(self._cancel)
            if self.phase in (VoicePhase.CONFIRMING, VoicePhase.TYPING_CORRECTION):
                self._worker = None
                return True
            if self.phase not in (VoicePhase.PROCESSING, VoicePhase.SPEAKING):
                return True
            self._worker = None
            self.phase = VoicePhase.IDLE
            print("[Satou] Siap. F9 untuk bicara.")
        return True

    def warmup(self) -> None:
        """Pay initial load cost at startup rather than after the first recording."""
        if not self.settings.warmup_voice:
            return
        print("[Satou] Menyiapkan model AI dan STT (cold start)...")
        start = time.perf_counter()
        try:
            # A guarded voice session must not preload a hot GPU.
            from contextlib import nullcontext
            guard = getattr(self.assistant, "_thermal_guard", None)
            with guard.admission() if guard is not None else nullcontext():
                # E5e-b: with a single-primary policy, warm up the same
                # chat model and TTL that subsequent direct turns will use.
                # Legacy voice warmup is byte-for-byte equivalent when OFF.
                warmup_model = getattr(
                    self.assistant, "preferred_voice_warmup_model", None
                )
                warmup_ttl = getattr(
                    self.assistant, "preferred_voice_warmup_keep_alive", None
                )
                stats = self.assistant.local.preload(
                    warmup_model() if callable(warmup_model)
                    else self.settings.chat_model,
                    keep_alive=warmup_ttl() if callable(warmup_ttl)
                    else self.settings.keep_alive,
                    num_ctx=self.settings.num_ctx,
                )
            if self.settings.profile:
                print(f"[Profile] Ollama preload: {time.perf_counter()-start:.2f}s; "
                      f"load_duration={stats.get('load_duration', 0)/1e9:.2f}s")
        except Exception as exc:
            print(f"[Satou] Preload Ollama dilewati: {exc}")
        try:
            from faster_whisper import WhisperModel
            start = time.perf_counter()
            self._model = WhisperModel(
                self.settings.stt_model,
                device=self.settings.stt_device,
                compute_type=self.settings.stt_compute,
            )
            if self.settings.profile:
                print(f"[Profile] Whisper preload: {time.perf_counter()-start:.2f}s")
        except Exception as exc:
            print(f"[Satou] Preload Whisper dilewati: {exc}")
        try:
            from satou.voice.tts import warmup_piper, tts_backend
            backend = tts_backend(self.settings.tts_backend, self.settings.piper_model)
            print(f"[Satou] TTS backend: {backend}")
            piper_time = warmup_piper(self.settings)
            if piper_time is not None and self.settings.profile:
                print(f"[Profile] Piper preload: {piper_time:.2f}s (CPU)")
            if backend == "piper" and getattr(
                    self.settings, "piper_english_enabled", False):
                from satou.voice.phrase_voice import english_model_ready
                if english_model_ready(self.settings):
                    print("[Satou] Piper English lokal: tersedia untuk "
                          "frasa Inggris; dimuat hanya saat dibutuhkan.")
                else:
                    print("[Satou] Piper English lokal belum siap; "
                          "suara utama tetap digunakan.")
            if backend == "piper" and getattr(
                    self.settings, "piper_prime_enabled", False):
                # E5f-a: explicit opt-in only. The sample WAV is never
                # played; it is deleted by prime_piper on completion.
                from satou.voice.tts import prime_piper
                try:
                    primer_elapsed = prime_piper(self.settings)
                    if primer_elapsed is not None and self.settings.profile:
                        print(f"[Profile] Piper silent prime: "
                              f"{primer_elapsed:.2f}s (CPU, no playback)")
                except Exception:
                    # Priming is optional; do not break subsequent normal
                    # speech or expose file paths from the Piper library.
                    print("[Satou] Silent Piper priming dilewati; "
                          "TTS utama tetap tersedia.")
            elif backend == "windows":
                print("[Satou] Piper belum dikonfigurasi. Memakai Windows Speech.")
        except Exception as exc:
            print(f"[Satou] Peringatan TTS: {exc}")
            print("[Satou] Periksa SATOU_PIPER_MODEL atau ubah SATOU_TTS_BACKEND=windows")
        print("[Satou] Persiapan selesai. Siap menerima input F9.")

    def run(self) -> None:
        try:
            from pynput import keyboard
        except ImportError as exc:
            raise RuntimeError("Install requirements-voice.txt terlebih dahulu") from exc

        def name_of(key):
            if key == keyboard.Key.f9:
                return "f9"
            if key == keyboard.Key.f8:
                return "f8"
            if key == keyboard.Key.f7:
                return "f7"
            if key == keyboard.Key.esc:
                return "esc"
            return None

        def on_press(key):
            name = name_of(key)
            if name and name not in self._pressed:
                self._pressed.add(name)
                self.events.put((name, None))

        def on_release(key):
            name = name_of(key)
            if name:
                self._pressed.discard(name)

        self.warmup()
        print("Satou Voice v4.3 | F9: rekam / ulang | F8: konfirmasi | ESC: batal / stop | Ctrl+C: keluar")
        if getattr(self.settings, "voice_typed_correction_enabled", False):
            print("[Satou] F7: ketik koreksi saat konfirmasi STT.")
        print("Catatan: ESC menghentikan playback. Streaming Ollama berhenti pada token berikutnya.")
        listener = keyboard.Listener(on_press=on_press, on_release=on_release)
        listener.start()
        try:
            while True:
                try:
                    action, payload = self.events.get(timeout=0.1)
                    if not self._handle(action, payload):
                        break
                except queue.Empty:
                    # Existing 100ms local console polling, no new worker.
                    self._poll_typed_correction()
                    self._nro_tick()
                    continue
                # Also poll after HANDLED events: a busy event queue must not
                # starve console letters while an F7 edit is pending.
                self._poll_typed_correction()
        except KeyboardInterrupt:
            print("\n[Satou] Menutup voice mode...")
        finally:
            self._nro_progress.clear()
            self._stop_confirmation_audio()
            self._typed_buffer.clear()
            self._cancel.set()
            if self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=True)
            listener.stop()
            if self._worker is not None:
                self._worker.join(timeout=2.0)
