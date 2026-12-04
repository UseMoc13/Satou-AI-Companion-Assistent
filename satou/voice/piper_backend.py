"""Piper local speech engine: one ONNX model kept warm in the Python process.

Uses the maintained piper-tts Python API, never invokes a new Python CLI
process per response. CPU is intentional to reserve the 4 GB GPU for Ollama.
"""
from __future__ import annotations

from pathlib import Path
import threading
import time
import wave


class PiperEngine:
    """Reusable, single-threaded Piper voice. Load once, synthesize many times."""

    def __init__(self):
        self._voice = None
        self._path: Path | None = None
        self._lock = threading.Lock()

    @staticmethod
    def validate_model(model_path: str | Path) -> Path:
        if not str(model_path).strip():
            raise FileNotFoundError("SATOU_PIPER_MODEL belum diatur di .env")
        path = Path(model_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Model Piper tidak ditemukan: {path}")
        if not Path(str(path) + ".json").is_file():
            raise FileNotFoundError(f"Konfigurasi Piper tidak ditemukan: {path}.json")
        return path

    def load(self, model_path: str | Path) -> float:
        """Returns load duration in seconds; 0 if the same model is cached."""
        path = self.validate_model(model_path)
        with self._lock:
            if self._voice is not None and self._path == path:
                return 0.0
            try:
                from piper import PiperVoice
            except ImportError as exc:
                raise RuntimeError("Piper belum terpasang. Jalankan: python -m pip install piper-tts") from exc
            started = time.perf_counter()
            voice = PiperVoice.load(str(path), use_cuda=False)
            elapsed = time.perf_counter() - started
            self._voice = voice
            self._path = path
            return elapsed

    def synthesize(self, text: str, output: Path, cancel, speed: float = 1.0) -> float:
        """Synthesize WAV. Cancellation during ONNX inference is not supported.

        The output is never played if cancellation is requested before playback.
        Piper synthesis and subsequent playback are measured separately.
        """
        if cancel.is_set() or not text.strip():
            return 0.0
        if not 0.7 <= speed <= 1.5:
            raise ValueError("SATOU_PIPER_SPEED must be between 0.7 and 1.5")
        with self._lock:
            if self._voice is None:
                raise RuntimeError("Piper model belum dimuat.")
            from piper import SynthesisConfig
            started = time.perf_counter()
            output = Path(output)
            with wave.open(str(output), "wb") as writer:
                self._voice.synthesize_wav(
                    text, writer,
                    syn_config=SynthesisConfig(length_scale=speed),
                )
            return time.perf_counter() - started


PIPER_ENGINE = PiperEngine()
