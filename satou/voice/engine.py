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
        self._pending_correction = None
        self._last_stt_score: float | None = None
        self._last_stt_language_uncertain: bool = False
        self._confirmation_cancel = threading.Event()
        self._confirmation_worker: threading.Thread | None = None
        self._editor_worker: threading.Thread | None = None
        self._editor_cancel = threading.Event()
        self._editor_open = False
        self._editor_serial = 0

    def _record_callback(self, indata, frames, _time_info, status) -> None:
        if status:
            self.events.put(("warning", f"Audio device: {status}"))
        self._chunks.append(indata.tobytes())
        self._frames += frames
        if self._frames >= self.max_seconds * SAMPLE_RATE:
            self.events.put(("max_recording", None))

    def _start_recording(self) -> None:
        try:
            import sounddevice as sd
        except ImportError as exc:
            raise RuntimeError("Install requirements-voice.txt terlebih dahulu") from exc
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
            corrected, changed = normalize_transcript(
                transcript, enabled=getattr(self.settings, "stt_phrase_correction", True)
            )
            if changed:
                print(f"[Satou] Koreksi transkrip: {transcript!r} -> {corrected!r}")
                transcript = corrected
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
                concise = bool(getattr(self.settings, "voice_concise", False))
                tokens = (
                    self.assistant.reply_stream(
                        transcript, cancel=cancel, voice_concise=True,
                    ) if concise else self.assistant.reply_stream(transcript, cancel=cancel)
                )
                result = speak_token_stream(
                    tokens, self.settings, cancel, on_speaking=on_speaking,
                )
                if result["complete"] and result["answer"]:
                    print(f"\n{self.settings.name} [stream] > {result['answer']}")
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
        prompt = spoken_confirmation_prompt(transcript)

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

    def _handle(self, action: str, payload: object = None) -> bool:
        if action == "quit":
            self._editor_cancel.set()
            self._editor_serial += 1
            self._stop_confirmation_audio()
            self._pending_transcript = None
            self._pending_correction = None
            if self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=True)
            self._cancel.set()
            return False
        if action == "warning":
            print(f"[Satou] {payload}")
        elif action == "max_recording":
            if self.phase == VoicePhase.RECORDING:
                print("[Satou] Durasi maksimum tercapai.")
                self._stop_recording(discard=False)
        elif action == "correction_required":
            if self.phase == VoicePhase.PROCESSING and not self._cancel.is_set():
                from satou.voice.contextual_corrector import CorrectionProposal, proposal_prompt
                if isinstance(payload, CorrectionProposal):
                    self._pending_transcript = payload.proposed
                    self._pending_correction = payload
                    self.phase = VoicePhase.CONFIRMING
                    print("[Satou] " + proposal_prompt(payload))
                    self._start_confirmation_audio(payload.proposed)
        elif action == "confirm_required":
            if self.phase == VoicePhase.PROCESSING and not self._cancel.is_set():
                from satou.voice.confirmation import confirmation_prompt
                self._pending_correction = None
                self._pending_transcript = str(payload)
                self.phase = VoicePhase.CONFIRMING
                print("[Satou] " + confirmation_prompt(self._pending_transcript))
                self._start_confirmation_audio(self._pending_transcript)
        elif action == "f7":
            if self.phase != VoicePhase.CONFIRMING or not self._pending_transcript:
                print("[Satou] F7 hanya tersedia saat menunggu konfirmasi transkrip. Ketika suara diputar, gunakan ESC untuk menghentikannya.")
            elif self._editor_open:
                print("[Satou] Editor F7 sudah terbuka.")
            else:
                from satou.voice.transcript_editor import edit_pending_transcript
                self._stop_confirmation_audio()
                self._editor_cancel = threading.Event()
                self._editor_open = True
                self._editor_serial += 1
                serial = self._editor_serial
                original = self._pending_transcript

                def run_editor():
                    try:
                        edited = edit_pending_transcript(original, self._editor_cancel)
                        self.events.put(("editor_result", (serial, edited, None)))
                    except Exception as exc:
                        self.events.put(("editor_result", (serial, None, type(exc).__name__)))

                self._editor_worker = threading.Thread(
                    target=run_editor, name="satou-transcript-editor", daemon=True
                )
                self._editor_worker.start()
                print("[Satou] Editor F7 dibuka. Simpan atau batal di jendela editor; ESC di Satou membatalkan transkrip.")
        elif action == "editor_result":
            serial, edited, error = payload
            if serial != self._editor_serial:
                return True
            self._editor_open = False
            if self.phase != VoicePhase.CONFIRMING:
                return True
            if error:
                print(f"[Satou] Editor F7 tidak tersedia: {error}. Gunakan F9 untuk merekam ulang.")
            elif edited is None:
                print("[Satou] Editor dibatalkan; transkrip sebelumnya dipertahankan.")
            else:
                from satou.voice.transcript_editor import validate_edited_transcript
                validated = validate_edited_transcript(edited)
                if validated is None:
                    print("[Satou] Koreksi tidak valid; transkrip sebelumnya dipertahankan.")
                else:
                    if validated != self._pending_transcript:
                        self._pending_transcript = validated
                        self._pending_correction = None
                    print(f"[Satou] Hasil koreksi: {self._pending_transcript!r}. Tekan F8 untuk mengirim, F9 untuk merekam ulang, atau ESC membatalkan.")
        elif action == "f8":
            if self._editor_open:
                print("[Satou] Tutup editor F7 dulu; F8 belum mengirim apa pun.")
                return True
            if self.phase == VoicePhase.CONFIRMING and self._pending_transcript:
                confirmed = self._pending_transcript
                proposal = self._pending_correction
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
            if self._editor_open:
                print("[Satou] Tutup editor F7 dulu, atau tekan ESC untuk membatalkan.")
                return True
            if self.phase == VoicePhase.CONFIRMING:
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
            if self._editor_open:
                self._editor_cancel.set()
                self._editor_open = False
                self._editor_serial += 1
            if self.phase == VoicePhase.CONFIRMING:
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
            print("[Satou] Siap. F9 untuk bicara.")
        return True

    def warmup(self) -> None:
        """Pay initial load cost at startup rather than after the first recording."""
        if not self.settings.warmup_voice:
            return
        print("[Satou] Menyiapkan model AI dan STT (cold start)...")
        start = time.perf_counter()
        try:
            stats = self.assistant.local.preload(
                self.settings.chat_model, keep_alive=self.settings.keep_alive,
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
        print("Satou Voice v6 S6c | F9: rekam / ulang | F8: konfirmasi | F7: edit transkrip | ESC: batal / stop | Ctrl+C: keluar")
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
                    continue
        except KeyboardInterrupt:
            print("\n[Satou] Menutup voice mode...")
        finally:
            self._editor_cancel.set()
            self._stop_confirmation_audio()
            self._cancel.set()
            if self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=True)
            listener.stop()
            if self._worker is not None:
                self._worker.join(timeout=2.0)
