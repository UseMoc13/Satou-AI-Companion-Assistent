"""S8.4-A: standalone offline RVC CLI adapter for *explicit* local audition.

This is deliberately NOT installed in Satou's live voice path. RVC model
loading per chunk can destroy streaming latency, especially on 4GB VRAM.
Only trusted locally provided RVC weights should be used (PyTorch .pth).
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import wave


@dataclass(frozen=True)
class RvcOfflineConfig:
    python: Path
    source: Path
    model: Path
    f0_method: str = "pm"
    pitch: int = 0
    index_rate: float = 0.0
    index: Path | None = None
    speaker_id: int | None = None
    timeout: float = 180.0

    def validate(self) -> None:
        if not self.python.is_file():
            raise ValueError("RVC Python runtime is missing")
        if not (self.source / "infer" / "cli.py").is_file():
            raise ValueError("RVC offline CLI is missing")
        if not self.model.is_file() or self.model.suffix.lower() != ".pth":
            raise ValueError("Trusted RVC .pth model is missing")
        if self.f0_method not in {"pm", "rmvpe"}:
            raise ValueError("Invalid RVC F0 method")
        if not -12 <= self.pitch <= 12:
            raise ValueError("RVC pitch must be -12..12 semitones")
        if not 0 <= self.index_rate <= 1:
            raise ValueError("RVC index rate must be 0..1")
        if self.index is not None and (not self.index.is_file() or self.index.suffix.lower() != ".index"):
            raise ValueError("RVC index file is missing or invalid")
        if self.index_rate > 0 and self.index is None:
            raise ValueError("RVC index path is required when index rate is positive")
        if self.speaker_id is not None and self.speaker_id < 0:
            raise ValueError("RVC speaker ID must be nonnegative")
        if not 1 <= self.timeout <= 600:
            raise ValueError("RVC timeout must be 1..600s")


def _verify_wav(path: Path) -> None:
    if not path.is_file():
        raise ValueError("RVC WAV file does not exist")
    with wave.open(str(path), "rb") as audio:
        if audio.getnframes() <= 0 or audio.getframerate() < 16000:
            raise ValueError("RVC WAV has invalid duration or sample rate")
        if audio.getnchannels() not in {1, 2}:
            raise ValueError("RVC WAV has unsupported channel count")


def build_rvc_command(config: RvcOfflineConfig, input_wav: Path, output_wav: Path) -> list[str]:
    config.validate()
    if input_wav.resolve() == output_wav.resolve():
        raise ValueError("RVC cannot overwrite the original TTS WAV")
    if output_wav.suffix.lower() != ".wav":
        raise ValueError("RVC audition output must be WAV")
    _verify_wav(input_wav)
    if output_wav.exists():
        raise FileExistsError("RVC destination exists; choose a fresh output path")
    command = [
        str(config.python.resolve()), "-m", "infer.cli",
        "--model", str(config.model.resolve()),
        "--input", str(input_wav.resolve()), "--output", str(output_wav.resolve()),
        "--pitch", str(config.pitch),
        "--f0-method", config.f0_method,
        "--index-rate", str(config.index_rate),
    ]
    if config.index is not None and config.index_rate > 0:
        command.extend(["--index", str(config.index.resolve())])
    if config.speaker_id is not None:
        command.extend(["--speaker-id", str(config.speaker_id)])
    return command


def convert_offline(input_wav: Path, output_wav: Path, config: RvcOfflineConfig,
                    cancel: threading.Event | None = None) -> float:
    """Convert one existing WAV, with bounded wait and no shell execution.

    On failure/cancel, remove incomplete destination; preserve input unchanged.
    No internet, training, automatic downloads or GPU selection are invoked here.
    """
    cancel = cancel or threading.Event()
    if cancel.is_set():
        return 0.0
    cmd = build_rvc_command(config, input_wav, output_wav)
    started = time.perf_counter()
    succeeded = False
    # Spool diagnostics to disk rather than PIPE: CLI may log extensively and
    # unconsumed pipes can deadlock long conversions. Never persist raw logs.
    with tempfile.TemporaryFile(mode="w+t", encoding="utf-8", errors="replace") as log:
        child_env = os.environ.copy()
        child_env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.Popen(
            cmd, cwd=str(config.source.resolve()), stdin=subprocess.DEVNULL,
            stdout=log, stderr=subprocess.STDOUT, env=child_env,
        )
        try:
            while proc.poll() is None:
                if cancel.is_set() or time.perf_counter() - started > config.timeout:
                    proc.terminate()
                    try:
                        proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                    if cancel.is_set():
                        return 0.0
                    raise TimeoutError("RVC offline conversion timed out")
                time.sleep(0.05)
            if cancel.is_set():
                return 0.0
            if proc.returncode != 0:
                log.flush()
                log.seek(0, 2)
                log.seek(max(0, log.tell() - 12000))
                excerpt = log.read().strip()
                # Show only a bounded trailing excerpt, never the entire process log.
                detail = excerpt[-2000:] if excerpt else "No CLI diagnostics were emitted."
                raise RuntimeError(f"RVC offline CLI failed (exit {proc.returncode}):\\n{detail}")
            _verify_wav(output_wav)
            succeeded = True
            return time.perf_counter() - started
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if not succeeded:
                output_wav.unlink(missing_ok=True)
