"""Satou Voice Engine v2: one keyboard listener, one recorder, one active turn.

Windows desktop mode. Microphone and cloud TTS are opt-in via --voice.
No automatic PC action execution occurs from transcribed speech.
"""
from __future__ import annotations

import asyncio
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
        stream = sd.InputStream(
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

        if self._model is None:
            self._model = WhisperModel(
                self.settings.stt_model,
                device=self.settings.stt_device,
                compute_type=self.settings.stt_compute,
            )
        with tempfile.TemporaryDirectory(prefix="satou-stt-") as folder:
            path = Path(folder) / "input.wav"
            with wave.open(str(path), "wb") as writer:
                writer.setnchannels(1)
                writer.setsampwidth(2)
                writer.setframerate(SAMPLE_RATE)
                writer.writeframes(audio)
            segments, _ = self._model.transcribe(
                str(path), language=self.settings.language, vad_filter=True
            )
            return join_segments(segments)

    @staticmethod
    async def _generate_speech(text: str, voice: str, output: Path) -> None:
        import edge_tts
        await edge_tts.Communicate(text, voice).save(str(output))

    def _speak(self, text: str, cancel: threading.Event) -> None:
        if not text or cancel.is_set():
            return
        try:
            import pygame
        except ImportError as exc:
            raise RuntimeError("Install requirements-voice.txt terlebih dahulu") from exc
        with tempfile.TemporaryDirectory(prefix="satou-tts-") as folder:
            output = Path(folder) / "voice.mp3"
            # Edge-TTS requires the internet; synthesis may not be interruptible.
            asyncio.run(self._generate_speech(text, self.settings.tts_voice, output))
            if cancel.is_set():
                return
            pygame.mixer.init()
            try:
                pygame.mixer.music.load(str(output))
                if cancel.is_set():
                    return
                self.events.put(("speaking", None))
                pygame.mixer.music.play()
                while pygame.mixer.music.get_busy():
                    if cancel.is_set():
                        break
                    time.sleep(0.05)
            finally:
                pygame.mixer.music.stop()
                try:
                    pygame.mixer.music.unload()
                except (AttributeError, pygame.error):
                    pass
                pygame.mixer.quit()

    def _process_turn(self, audio: bytes, cancel: threading.Event) -> None:
        try:
            transcript = self._transcribe(audio)
            if cancel.is_set():
                return
            if not transcript:
                print("[Satou] Ucapan tidak terdeteksi.")
                return
            print(f"\nKamu (mic) > {transcript}")
            # Transcription remains chat input, not an executable slash command.
            reply, backend = self.assistant.reply(transcript)
            if cancel.is_set():
                return
            print(f"\n{self.settings.name} [{backend}] > {reply}")
            self._speak(reply, cancel)
        except Exception as exc:
            self.events.put(("warning", f"Voice error: {exc}"))
        finally:
            self.events.put(("done", None))

    def _handle(self, action: str, payload: object = None) -> bool:
        if action == "quit":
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
        elif action == "f9":
            if self.phase == VoicePhase.IDLE:
                self._start_recording()
            elif self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=False)
            else:
                print("[Satou] Masih memproses; gunakan ESC untuk membatalkan.")
        elif action == "esc":
            if self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=True)
            elif self.phase in (VoicePhase.PROCESSING, VoicePhase.SPEAKING):
                self._cancel.set()
                print("[Satou] Interupsi diminta. Respons akan diabaikan bila masih diproses.")
        elif action == "speaking":
            if self.phase == VoicePhase.PROCESSING and not self._cancel.is_set():
                self.phase = VoicePhase.SPEAKING
        elif action == "done":
            self.phase = VoicePhase.IDLE
            self._worker = None
            print("[Satou] Siap. F9 untuk bicara.")
        return True

    def run(self) -> None:
        try:
            from pynput import keyboard
        except ImportError as exc:
            raise RuntimeError("Install requirements-voice.txt terlebih dahulu") from exc

        def name_of(key):
            if key == keyboard.Key.f9:
                return "f9"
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

        print("Satou Voice v2 | F9: rekam / kirim | ESC: batal / stop | Ctrl+C: keluar")
        print("Catatan: ESC menghentikan playback, tetapi tidak membatalkan request Ollama yang sudah dikirim.")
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
            self._cancel.set()
            if self.phase == VoicePhase.RECORDING:
                self._stop_recording(discard=True)
            listener.stop()
            if self._worker is not None:
                self._worker.join(timeout=2.0)
