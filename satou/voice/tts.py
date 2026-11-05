"""Offline-first speech: Piper model -> Windows SAPI; Edge only by explicit choice.

Audio playback and speech subprocesses obey a cancellation event.
Piper requires piper-tts package and both .onnx and .onnx.json voice files.
"""
from __future__ import annotations

import asyncio
import base64
import os
from pathlib import Path
import subprocess
import sys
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


def _execute(cmd: list[str], cancel, *, text: str | None = None) -> None:
    """Run a child program without blocking cancellation forever."""
    proc = subprocess.Popen(
        cmd, stdin=subprocess.PIPE if text is not None else subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    try:
        if text is not None:
            assert proc.stdin is not None
            proc.stdin.write(text.encode("utf-8"))
            proc.stdin.close()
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
            raise RuntimeError(f"TTS subprocess failed ({proc.returncode}): {detail[-500:]}")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        if proc.stderr is not None:
            proc.stderr.close()


def _play_file(path: Path, cancel, on_speaking=None) -> None:
    import pygame
    pygame.mixer.init()
    try:
        pygame.mixer.music.load(str(path))
        if cancel.is_set():
            return
        if on_speaking:
            on_speaking()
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


async def _edge_generate(text: str, voice: str, path: Path):
    import edge_tts
    await edge_tts.Communicate(text, voice).save(str(path))


def speak(text: str, settings, cancel, on_speaking=None) -> str:
    """Speak a single response; returns actual backend used."""
    if not text or cancel.is_set():
        return "none"
    model = getattr(settings, "piper_model", "")
    backend = tts_backend(getattr(settings, "tts_backend", "auto"), model)
    if backend == "windows":
        if os.name != "nt":
            raise RuntimeError("Windows SAPI is available only on Windows")
        # Encode text, never interpolate raw user/LLM text into PowerShell.
        encoded_text = base64.b64encode(text.encode("utf-8")).decode("ascii")
        script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.Speak([Text.Encoding]::UTF8.GetString("
            f"[Convert]::FromBase64String('{encoded_text}')));"
        )
        encoded_script = base64.b64encode(script.encode("utf-16le")).decode("ascii")
        if on_speaking:
            on_speaking()
        _execute(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded_script], cancel)
        return backend
    with tempfile.TemporaryDirectory(prefix="satou-tts-") as folder:
        if backend == "piper":
            if not model or not Path(model).is_file() or not Path(str(model) + ".json").is_file():
                raise FileNotFoundError("Piper needs a .onnx model and its .onnx.json config; set SATOU_PIPER_MODEL")
            path = Path(folder) / "speech.wav"
            cmd = [sys.executable, "-m", "piper", "--model", str(model), "--output_file", str(path)]
            _execute(cmd, cancel, text=text)
        else:
            path = Path(folder) / "speech.mp3"
            asyncio.run(_edge_generate(text, settings.tts_voice, path))
        if not cancel.is_set():
            _play_file(path, cancel, on_speaking)
    return backend
