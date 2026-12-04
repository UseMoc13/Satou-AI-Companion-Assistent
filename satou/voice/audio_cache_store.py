"""Atomic local WAV cache for preapproved fixed TTS phrases.

No transcript text, secrets, names, or recordings enter the cache key
except hardcoded review phrases chosen by the confirmation flow.
"""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import tempfile
import wave

MAX_WAV_BYTES = 8 * 1024 * 1024


def valid_wav(path: Path) -> bool:
    try:
        if path.is_symlink() or not path.is_file():
            return False
        size = path.stat().st_size
        if size <= 44 or size > MAX_WAV_BYTES:
            return False
        with wave.open(str(path), "rb") as sound:
            if sound.getnchannels() != 1 or sound.getsampwidth() != 2:
                return False
            if sound.getframerate() < 8000 or sound.getframerate() > 96000:
                return False
            return 0 < sound.getnframes() <= sound.getframerate() * 45
    except (OSError, EOFError, ValueError, wave.Error):
        return False


def store_if_valid(source: Path, destination: Path, cancel) -> bool:
    """Atomic best-effort copy; never store cancelled/partial synthesis."""
    if cancel.is_set() or not valid_wav(source):
        return False
    temporary = None
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
                prefix=".voice-review-", suffix=".tmp",
                dir=destination.parent, delete=False) as f:
            temporary = Path(f.name)
            with source.open("rb") as origin:
                shutil.copyfileobj(origin, f)
        if cancel.is_set() or not valid_wav(temporary):
            return False
        os.replace(temporary, destination)
        return True
    except (OSError, ValueError):
        return False
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
