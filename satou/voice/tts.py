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
    if choice not in {"auto", "piper", "windows", "edge", "supertonic", "kokoro", "hybrid"}:
        raise ValueError("SATOU_TTS_BACKEND must be auto, piper, windows, edge, supertonic, kokoro, or hybrid")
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
        # C5.1: do not report speaking if the sound device could
        # not actually start; default (non-persistent) playback uses
        # the same interrupt responsiveness as the reusable mixer.
        pygame.mixer.music.play()
        if on_speaking:
            on_speaking()
        while pygame.mixer.music.get_busy():
            if cancel.is_set():
                break
            time.sleep(0.01)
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
    from satou.voice.voice_profiles import selected_piper_model
    model = selected_piper_model(settings)
    backend = tts_backend(getattr(settings, "tts_backend", "auto"), model)
    if backend != "piper":
        return None
    from satou.voice.piper_backend import PIPER_ENGINE
    return PIPER_ENGINE.load(model)


def speak(text: str, settings, cancel, on_speaking=None, *, cache_path=None, sfx_event="before-speech") -> str:
    """Speak one response and return the actual backend used."""
    from satou.voice.text_cleaner import speech_text
    text = speech_text(text)
    if not text or cancel.is_set():
        return "none"

    from satou.voice.voice_profiles import selected_piper_model
    model = selected_piper_model(settings)
    preference = getattr(settings, "tts_backend", "auto")
    backend = tts_backend(preference, model)
    profile = getattr(settings, "profile", False)

    if backend == "hybrid":
        from satou.voice.hybrid_backend import speak_hybrid
        speak_hybrid(text, settings, cancel, on_speaking=on_speaking, player=_play_file)
        return backend

    if backend == "kokoro":
        from satou.voice.kokoro_backend import speak_kokoro
        speak_kokoro(text, settings, cancel, on_speaking=on_speaking, player=_play_file)
        return backend

    if backend == "supertonic":
        from satou.voice.supertonic_backend import speak_supertonic
        from satou.voice.runtime_style import styled_player, preset_for, voice_settings
        preset = preset_for(settings, backend)
        settings = voice_settings(settings, preset)
        started = time.perf_counter()
        # Only an explicitly supplied fixed confirmation phrase may use
        # persistent audio. Cached WAVs already contain the final voice
        # studio effects, so cache hits skip synthesis AND styling.
        from satou.voice.capri_sfx import speech_player
        player = speech_player(_play_file, settings, sfx_event)
        if cache_path is not None:
            from satou.voice.audio_cache_store import valid_wav, store_if_valid
            target = Path(cache_path)
            if not cancel.is_set() and valid_wav(target):
                player(target, cancel, on_speaking)
                if profile:
                    print("[Profile] Capri confirmation audio cache: HIT")
                return backend
            cached_player = player
            def save_and_play(source, stopped, on_start=None):
                if stopped.is_set():
                    return 0.0
                # Head Pat fixed reactions opt into a short final tail
                # AFTER studio DSP, before cache storage or playback.
                # No changes to the ordinary confirmation/CIAE/LLM path.
                pad = getattr(settings, "headpat_tail_pad_ms", 0)
                if type(pad) is int and 0 < pad <= 500:
                    from satou.voice.supertonic_audio import add_wav_edge_padding
                    add_wav_edge_padding(Path(source), tail_ms=pad)
                if stopped.is_set():
                    return 0.0
                stored = store_if_valid(Path(source), target, stopped)
                return cached_player(target if stored else Path(source),
                                  stopped, on_start)
            player = save_and_play
            if profile:
                print("[Profile] Capri confirmation audio cache: MISS")
        speak_supertonic(text, settings, cancel, on_speaking=on_speaking,
                         player=styled_player(settings, backend, player, preset=preset),
                         progressive_override=False if cache_path is not None else None)
        if profile:
            print(f"[Profile] Supertonic synthesis + playback: {time.perf_counter()-started:.2f}s")
        return backend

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
            if bool(getattr(settings, "tts_chunked", True)):
                from satou.voice.chunked import stream_piper
                stream_piper(
                    text, settings, cancel, on_speaking=on_speaking,
                    engine=PIPER_ENGINE, player=_play_file,
                )
                return backend
            path = Path(folder) / "speech.wav"
            duration = PIPER_ENGINE.synthesize(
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
