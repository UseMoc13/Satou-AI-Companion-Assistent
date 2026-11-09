"""Satou Voice v3.4: stream Ollama tokens into a two-stage Piper audio queue.

Ollama tokens are buffered into utterances. A single producer synthesizes
the next utterance on CPU while the caller plays the previous WAV. The full
LLM response does not need to be available before speech starts.
"""
from __future__ import annotations

from pathlib import Path
import queue
import re
import tempfile
import threading
import time

from satou.voice.text_cleaner import speech_text


_END = object()
_SENTENCE = re.compile(r"(?<=[.!?。！？])\s+")


class SentenceAccumulator:
    """Incrementally construct speakable phrases while retaining token order."""

    def __init__(self, max_chars: int = 145):
        if not 30 <= max_chars <= 500:
            raise ValueError("SATOU_TTS_CHUNK_CHARS must be 30..500")
        self.max_chars = max_chars
        self.buffer = ""

    def feed(self, token: str) -> list[str]:
        self.buffer += token
        ready = []
        while True:
            boundary = _SENTENCE.search(self.buffer)
            if boundary is not None:
                cut = boundary.end()
            elif len(self.buffer) > self.max_chars:
                cut = self.buffer.rfind(" ", 0, self.max_chars + 1)
                if cut < 20:
                    # A long unbroken word should be spoken as a whole.
                    break
                cut += 1
            else:
                break
            candidate = speech_text(self.buffer[:cut])
            if candidate:
                ready.append(candidate)
            self.buffer = self.buffer[cut:]
        return ready

    def finish(self) -> list[str]:
        final = speech_text(self.buffer)
        self.buffer = ""
        return [final] if final else []


def speak_token_stream(tokens, settings, cancel: threading.Event,
                       on_speaking=None, *, engine=None, player=None):
    """Return metrics and full raw response after Ollama + TTS finish.

    On ESC, stop playback and close the token generator. Running Piper ONNX
    inference cannot be killed safely; let its current chunk complete.
    """
    from satou.voice.piper_backend import PIPER_ENGINE
    from satou.voice.tts import _play_file

    engine = engine or PIPER_ENGINE
    player = player or _play_file
    profile = bool(getattr(settings, "profile", False))
    accumulator = SentenceAccumulator(int(getattr(settings, "tts_chunk_chars", 145)))
    speed = float(getattr(settings, "piper_speed", 1.0))
    pending: queue.Queue = queue.Queue(maxsize=2)
    errors: list[Exception] = []
    answer_parts: list[str] = []
    totals = {"synthesis": 0.0, "playback": 0.0}
    produced = 0
    played = 0
    first_audio = None  # legacy metric: WAV queued -> player dispatch (NOT audible)
    first_playback_start = None  # event callback after pygame music.play()
    complete = False
    # Differentiate LLM stream exhaustion from uninterrupted TTS playback.
    # The entire answer may already exist when ESC stops a later WAV chunk.
    generation_complete = False
    started = time.perf_counter()

    def offer(value):
        while not cancel.is_set():
            try:
                pending.put(value, timeout=0.05)
                return True
            except queue.Full:
                continue
        return False

    with tempfile.TemporaryDirectory(prefix="satou-live-tts-") as folder:
        def producer():
            nonlocal produced, complete, generation_complete
            try:
                def synth_phrase(phrase):
                    nonlocal produced
                    if not phrase or cancel.is_set():
                        return
                    idx = produced
                    wav = Path(folder) / f"live_{idx:04d}.wav"
                    duration = engine.synthesize(phrase, wav, cancel, speed=speed)
                    totals["synthesis"] += duration
                    if cancel.is_set():
                        return
                    if not wav.is_file() or wav.stat().st_size <= 44:
                        raise RuntimeError(f"Audio Piper kosong pada chunk {idx + 1}")
                    produced += 1
                    offer((idx, wav, duration))

                for token in tokens:
                    if cancel.is_set():
                        break
                    answer_parts.append(token)
                    for phrase in accumulator.feed(token):
                        if cancel.is_set():
                            break
                        synth_phrase(phrase)
                else:
                    if not cancel.is_set():
                        # End-of-stream happened even if subsequent TTS audio
                        # playback is interrupted by ESC.
                        generation_complete = True
                        for phrase in accumulator.finish():
                            synth_phrase(phrase)
                        complete = not cancel.is_set()
            except Exception as exc:
                errors.append(exc)
            finally:
                close = getattr(tokens, "close", None)
                if close is not None:
                    try:
                        close()
                    except Exception as exc:
                        if not cancel.is_set():
                            errors.append(exc)
                offer(_END)

        worker = threading.Thread(target=producer, name="satou-ollama-piper", daemon=True)
        worker.start()
        try:
            while not cancel.is_set():
                try:
                    item = pending.get(timeout=0.05)
                except queue.Empty:
                    if not worker.is_alive() and pending.empty():
                        break
                    continue
                if item is _END:
                    break
                idx, audio, synth_time = item
                if first_audio is None:
                    first_audio = time.perf_counter() - started
                    if profile:
                        print(f"[Profile] Ollama-to-Piper first audio: {first_audio:.2f}s "
                              "(WAV dispatch, before player init; NOT audible TTFA)")

                def first_playback_callback() -> None:
                    nonlocal first_playback_start
                    if first_playback_start is None:
                        first_playback_start = time.perf_counter() - started
                        if profile:
                            print("[Profile] First playback-start callback: "
                                  f"{first_playback_start:.2f}s "
                                  "(after music.play request, NOT acoustic onset)")
                    if on_speaking is not None:
                        on_speaking()

                duration = player(
                    audio, cancel, first_playback_callback if idx == 0 else None
                )
                totals["playback"] += duration
                played += 1
                if profile:
                    print(f"[Profile] Live TTS chunk {idx + 1}: "
                          f"synth={synth_time:.2f}s, playback={duration:.2f}s")
        except BaseException:
            cancel.set()
            raise
        finally:
            # On cancellation drain the bounded queue; producer can then exit.
            if cancel.is_set():
                while worker.is_alive():
                    try:
                        pending.get(timeout=0.05)
                    except queue.Empty:
                        pass
            worker.join()
        if errors and not cancel.is_set():
            raise RuntimeError(f"Live voice streaming gagal: {errors[0]}") from errors[0]

    if profile:
        print(f"[Profile] Live TTS chunks: {played}/{produced}")
        print(f"[Profile] Live TTS elapsed: {time.perf_counter()-started:.2f}s")
    return {
        "answer": "".join(answer_parts),
        "complete": complete and not cancel.is_set(),
        "generation_complete": generation_complete,
        "chunks": played,
        "first_audio": first_audio,  # backwards-compatible dispatch time
        "first_playback_start": first_playback_start,
        **totals,
    }
