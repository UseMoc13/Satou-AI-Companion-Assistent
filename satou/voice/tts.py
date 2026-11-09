"""Offline-first speech: persistent Piper -> Windows SAPI -> optional Edge.

Piper synthesis is CPU-only, leaving VRAM for Ollama. The timing of model
load, synthesis and playback is measured independently.
"""
from __future__ import annotations

import asyncio
import base64
import os
from pathlib import Path
import subprocess
import tempfile
import time


def tts_backend(preference: str, piper_model: str | Path | None, platform: str | None = None) -> str:
    platform = platform or os.name
    choice = (preference or "auto").strip().lower()
    if choice not in {"auto", "piper", "windows", "edge"}:
        raise ValueError("SATOU_TTS_BACKEND must be auto, piper, windows, or edge")
    if choice != "auto":
        return choice
    if piper_model and Path(piper_model).is_file() and Path(str(piper_model) + ".json").is_file():
        return "piper"
    return "windows" if platform == "nt" else "edge"


def _execute(cmd: list[str], cancel) -> None:
    """Windows Speech subprocess, stoppable with ESC."""
    proc = subprocess.Popen(
        cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    try:
        while proc.poll() is None:
            if cancel.is_set():
                proc.terminate()
                try:
                    proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                return
            time.sleep(0.05)
        if proc.returncode != 0:
            detail = (proc.stderr.read() if proc.stderr else b"").decode("utf-8", errors="replace")
            raise RuntimeError(f"Windows TTS gagal ({proc.returncode}): {detail[-500:]}")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        if proc.stderr is not None:
            proc.stderr.close()


def _play_file(path: Path, cancel, on_speaking=None) -> float:
    """Play an existing audio file and return playback duration."""
    import pygame

    started = time.perf_counter()
    pygame.mixer.init()
    try:
        pygame.mixer.music.load(str(path))
        if cancel.is_set():
            return 0.0
        # Mark speaking only once the playback request has been issued.
        # Previously the callback happened *before* music.play(), so
        # metrics could describe a pre-playback event as audio onset.
        pygame.mixer.music.play()
        if on_speaking:
            on_speaking()
        while pygame.mixer.music.get_busy():
            if cancel.is_set():
                break
            time.sleep(0.05)
        return time.perf_counter() - started
    finally:
        pygame.mixer.music.stop()
        try:
            pygame.mixer.music.unload()
        except (AttributeError, pygame.error):
            pass
        pygame.mixer.quit()


async def _edge_generate(text: str, voice: str, path: Path):
    import edge_tts
    await edge_tts.Communicate(text, voice).save(str(path))


def warmup_piper(settings) -> float | None:
    """Load configured Piper once at Satou startup, without any audio playback."""
    model = getattr(settings, "piper_model", "")
    backend = tts_backend(getattr(settings, "tts_backend", "auto"), model)
    if backend != "piper":
        return None
    from satou.voice.piper_backend import PIPER_ENGINE
    return PIPER_ENGINE.load(model)


def prime_piper(settings, *, engine=None) -> float | None:
    """Optional *silent* CPU synthesis to separate cold-TTS cost from turn 1.

    Caller must opt in and must have already loaded the Piper model.
    Produces one tiny fixed public WAV inside a temporary directory,
    discards it, and NEVER opens an audio output device or invokes Ollama.
    Returns measured engine synthesis seconds, None when disabled.
    """
    if not getattr(settings, "piper_prime_enabled", False):
        return None
    if tts_backend(getattr(settings, "tts_backend", "auto"),
                   getattr(settings, "piper_model", "")) != "piper":
        return None
    from satou.voice.piper_backend import PIPER_ENGINE
    import threading

    target = engine if engine is not None else PIPER_ENGINE
    speed = float(getattr(settings, "piper_speed", 1.0))
    if not 0.7 <= speed <= 1.5:
        raise ValueError("SATOU_PIPER_SPEED must be between 0.7 and 1.5")
    with tempfile.TemporaryDirectory(prefix="satou-prime-piper-") as folder:
        path = Path(folder) / "prime.wav"
        elapsed = target.synthesize("Halo.", path, threading.Event(), speed=speed)
        if not path.is_file() or path.stat().st_size <= 44:
            raise RuntimeError("Piper silent priming menghasilkan WAV kosong.")
        return elapsed


def speak(text: str, settings, cancel, on_speaking=None) -> str:
    """Speak one response and return the actual backend used."""
    from satou.voice.text_cleaner import speech_text
    text = speech_text(text)
    if not text or cancel.is_set():
        return "none"

    model = getattr(settings, "piper_model", "")
    preference = getattr(settings, "tts_backend", "auto")
    backend = tts_backend(preference, model)
    profile = getattr(settings, "profile", False)

    if backend == "windows":
        if os.name != "nt":
            raise RuntimeError("Windows SAPI hanya tersedia di Windows")
        encoded_text = base64.b64encode(text.encode("utf-8")).decode("ascii")
        script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "try { $s.Speak([Text.Encoding]::UTF8.GetString("
            f"[Convert]::FromBase64String('{encoded_text}'))) }}"
            " finally { $s.Dispose() }"
        )
        encoded_script = base64.b64encode(script.encode("utf-16le")).decode("ascii")
        if on_speaking:
            on_speaking()
        start = time.perf_counter()
        _execute(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded_script], cancel)
        if profile:
            print(f"[Profile] Windows TTS process + speech: {time.perf_counter()-start:.2f}s")
        return backend

    with tempfile.TemporaryDirectory(prefix="satou-tts-") as folder:
        if backend == "piper":
            from satou.voice.piper_backend import PIPER_ENGINE
            start = time.perf_counter()
            load_time = PIPER_ENGINE.load(model)
            if profile:
                print(f"[Profile] Piper model load: {load_time:.2f}s")
            if cancel.is_set():
                return backend
            # E5g-b: a second local English Piper is optional and only
            # routed for confidently English chunks. When OFF or missing,
            # this remains the original Indonesian engine instance.
            from satou.voice.phrase_voice import routed_piper_engine
            chosen_engine = routed_piper_engine(settings, primary=PIPER_ENGINE)
            if bool(getattr(settings, "tts_chunked", True)):
                from satou.voice.chunked import stream_piper
                stream_piper(
                    text, settings, cancel, on_speaking=on_speaking,
                    engine=chosen_engine, player=_play_file,
                )
                return backend
            path = Path(folder) / "speech.wav"
            duration = chosen_engine.synthesize(
                text, path, cancel, speed=float(getattr(settings, "piper_speed", 1.0))
            )
            if profile:
                print(f"[Profile] Piper synthesis: {duration:.2f}s")
        else:
            path = Path(folder) / "speech.mp3"
            start = time.perf_counter()
            asyncio.run(_edge_generate(text, settings.tts_voice, path))
            if profile:
                print(f"[Profile] Edge synthesis/network: {time.perf_counter()-start:.2f}s")

        if not cancel.is_set() and path.is_file() and path.stat().st_size > 44:
            played = _play_file(path, cancel, on_speaking)
            if profile:
                print(f"[Profile] Audio playback: {played:.2f}s")
    return backend
