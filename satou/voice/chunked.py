"""Piper TTS v3: synthesize the next phrase while the previous one plays.

The full LLM answer is still generated before TTS starts. This module only
pipelines speech synthesis and playback; it is not Ollama token streaming.
"""
from __future__ import annotations

from pathlib import Path
import queue
import re
import tempfile
import threading
import time


_END = object()


def split_speech(text: str, max_chars: int = 145, min_chars: int = 38) -> list[str]:
    """Split speech at sentence boundaries, then at words for long sentences.

    Keep punctuation with its phrase. Avoid synthesizing many tiny fragments.
    Empty or markdown-only input yields no speech.
    """
    if max_chars < 30 or min_chars < 1 or min_chars > max_chars:
        raise ValueError("Invalid speech chunk limits")
    # Remove visual Markdown, which otherwise gets pronounced as punctuation.
    cleaned = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", text)
    cleaned = re.sub(r"\*\*|__|[`*_]", "", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\((?:https?://|www\.)[^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return []
    # A boundary requires whitespace, to avoid breaking decimals and URLs.
    sentences = re.split(r"(?<=[.!?。！？])\s+", cleaned)
    pieces: list[str] = []
    for sentence in sentences:
        if not sentence:
            continue
        words = sentence.split()
        current = ""
        for word in words:
            if not current:
                current = word
            elif len(current) + len(word) + 1 <= max_chars:
                current += " " + word
            else:
                pieces.append(current)
                current = word
        if current:
            pieces.append(current)

    # Merge only very short adjacent fragments, without violating max_chars.
    result: list[str] = []
    for piece in pieces:
        if result and len(result[-1]) < min_chars and len(result[-1]) + len(piece) + 1 <= max_chars:
            result[-1] += " " + piece
        else:
            result.append(piece)
    return result


def stream_piper(
    text: str,
    settings,
    cancel: threading.Event,
    on_speaking=None,
    *,
    engine=None,
    player=None,
) -> dict:
    """Pipeline ONNX synthesis and pygame playback in separate threads.

    A queue of at most two chunks prevents uncontrolled memory use. The
    producer holds the Piper model's synthesis lock. ESC stops playback
    promptly, but a currently executing ONNX chunk must finish first.
    """
    from satou.voice.piper_backend import PIPER_ENGINE
    from satou.voice.tts import _play_file

    engine = engine or PIPER_ENGINE
    player = player or _play_file
    chunks = split_speech(
        text,
        max_chars=int(getattr(settings, "tts_chunk_chars", 145)),
    )
    if not chunks or cancel.is_set():
        return {"chunks": 0, "first_audio": 0.0, "synthesis": 0.0, "playback": 0.0}

    start = time.perf_counter()
    pending: queue.Queue = queue.Queue(maxsize=2)
    timings = {"synthesis": 0.0, "playback": 0.0}
    errors = []
    speed = float(getattr(settings, "piper_speed", 1.0))
    profile = bool(getattr(settings, "profile", False))
    first_audio = None
    played = 0

    def offer(value):
        while not cancel.is_set():
            try:
                pending.put(value, timeout=0.05)
                return
            except queue.Full:
                continue

    with tempfile.TemporaryDirectory(prefix="satou-piper-chunks-") as folder:
        def producer():
            try:
                for i, phrase in enumerate(chunks):
                    if cancel.is_set():
                        break
                    output = Path(folder) / f"chunk_{i:03d}.wav"
                    duration = engine.synthesize(phrase, output, cancel, speed=speed)
                    timings["synthesis"] += duration
                    if cancel.is_set():
                        break
                    if not output.is_file() or output.stat().st_size <= 44:
                        raise RuntimeError(f"Piper mengembalikan audio kosong untuk bagian {i+1}")
                    offer((i, output, duration))
            except Exception as exc:
                errors.append(exc)
            finally:
                offer(_END)

        worker = threading.Thread(target=producer, name="satou-piper-producer", daemon=True)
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
                i, audio, duration = item
                if first_audio is None:
                    first_audio = time.perf_counter() - start
                    if profile:
                        print(f"[Profile] Piper time-to-first-audio: {first_audio:.2f}s")
                playback = player(audio, cancel, on_speaking if i == 0 else None)
                timings["playback"] += playback
                played += 1
                if profile:
                    print(f"[Profile] Piper chunk {i+1}/{len(chunks)}: "
                          f"synth={duration:.2f}s, playback={playback:.2f}s")
        except BaseException:
            # Release a blocked producer if the playback device raises.
            cancel.set()
            raise
        finally:
            # Model inference currently cannot be forcibly interrupted. Wait
            # for it before deleting temporary WAVs to avoid Windows WinError 32.
            if cancel.is_set():
                while worker.is_alive():
                    try:
                        pending.get(timeout=0.05)
                    except queue.Empty:
                        pass
            worker.join()
        if errors and not cancel.is_set():
            raise RuntimeError(f"Piper chunk synthesis failed: {errors[0]}") from errors[0]

    if profile:
        print(f"[Profile] Piper chunks played: {played}/{len(chunks)}")
        print(f"[Profile] Piper synth cumulative: {timings['synthesis']:.2f}s")
        print(f"[Profile] Piper playback cumulative: {timings['playback']:.2f}s")
    return {
        "chunks": played,
        "first_audio": first_audio if first_audio is not None else 0.0,
        "synthesis": timings["synthesis"],
        "playback": timings["playback"],
    }
