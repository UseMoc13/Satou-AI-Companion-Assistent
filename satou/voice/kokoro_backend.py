"""Resident CPU Kokoro worker, opt-in; English voice pack, no network."""
from __future__ import annotations

import atexit
import json
from pathlib import Path
import queue
import subprocess
import threading
import time

from satou.voice.kokoro_audition_worker import validate_pack
from satou.voice.voice_layers import wav_info


def configuration(settings):
    from satou.settings import ROOT
    def local_path(value):
        p = Path(value).expanduser()
        return (p if p.is_absolute() else ROOT / p).resolve()
    python = local_path(getattr(settings, "kokoro_python", ".venv-kokoro/Scripts/python.exe"))
    speaker = getattr(settings, "kokoro_speaker", 53)
    folder = validate_pack(local_path(getattr(settings, "kokoro_model_dir",
        "workspace/voice/capri-voice-1")), speaker)
    speed = float(getattr(settings, "kokoro_speed", 1.1))
    threads = getattr(settings, "kokoro_threads", 4)
    timeout = float(getattr(settings, "kokoro_timeout", 90))
    if not python.is_file():
        raise FileNotFoundError("Kokoro Python runtime missing")
    if not .7 <= speed <= 1.5 or type(threads) is not int or not 1 <= threads <= 6:
        raise ValueError("Invalid Kokoro speed or threads")
    if not 5 <= timeout <= 120:
        raise ValueError("Kokoro timeout: 5..120 seconds")
    return python, folder, speaker, speed, threads, timeout


def split_phrases(text, limit=240):
    """Avoid overlong requests, including unbroken strings."""
    if not isinstance(text, str) or len(text) > 12000:
        raise ValueError("Kokoro text exceeds limit")
    if type(limit) is not int or not 30 <= limit <= 240:
        raise ValueError("Invalid chunk limit")
    remaining = text.strip()
    while remaining:
        if len(remaining) <= limit:
            yield remaining
            return
        cut = max(remaining.rfind(mark, 0, limit) + 1 for mark in (". ", "! ", "? "))
        if cut < 30:
            cut = remaining.rfind(" ", 0, limit + 1)
        if cut <= 0:
            cut = limit
        yield remaining[:cut].strip()
        remaining = remaining[cut:].strip()


class KokoroWorker:
    def __init__(self):
        self._lock = threading.RLock()
        self._proc = None
        self._identity = None
        self._queue = None
        self._reader = None

    @staticmethod
    def _read(proc, messages):
        try:
            while True:
                line = proc.stdout.readline(4097)
                if not line:
                    break
                if len(line) > 4096 or not line.endswith("\n"):
                    break
                value = json.loads(line)
                if not isinstance(value, dict):
                    break
                messages.put_nowait(value)
        except (OSError, ValueError, queue.Full):
            pass
        finally:
            try:
                messages.put_nowait({"exited": True})
            except queue.Full:
                pass

    def _stop(self):
        proc, reader = self._proc, self._reader
        self._proc = self._identity = self._queue = self._reader = None
        if proc is None:
            return
        if proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            # Do not block on inherited pipe handles if the process did not exit.
            return
        for pipe in (proc.stdin, proc.stdout):
            if pipe:
                pipe.close()
        if reader is not None:
            reader.join(timeout=.2)

    def close(self):
        with self._lock:
            self._stop()

    def _await(self, cancel, timeout):
        deadline = time.monotonic() + timeout
        while not cancel.is_set():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                self._stop()
                raise TimeoutError("Kokoro worker timed out")
            try:
                value = self._queue.get(timeout=min(.05, remaining))
            except queue.Empty:
                if self._proc.poll() is not None:
                    self._stop()
                    raise RuntimeError("Kokoro worker exited")
                continue
            if value.get("exited"):
                self._stop()
                raise RuntimeError("Kokoro worker exited or protocol invalid")
            if cancel.is_set():
                break
            return value
        self._stop()
        return None

    def _start(self, settings, cancel):
        if cancel.is_set():
            return False
        python, folder, speaker, speed, threads, timeout = configuration(settings)
        identity = (python, folder, speaker, speed, threads)
        if self._proc is not None and self._proc.poll() is None and self._identity == identity:
            return True
        self._stop()
        worker = Path(__file__).with_name("kokoro_audition_worker.py")
        self._proc = subprocess.Popen(
            [str(python), "-u", str(worker), "--serve", "--model-dir", str(folder),
             "--speaker", str(speaker), "--speed", str(speed), "--threads", str(threads)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", errors="replace", bufsize=1, shell=False,
        )
        self._identity = identity
        self._queue = queue.Queue(maxsize=8)
        self._reader = threading.Thread(target=self._read, args=(self._proc, self._queue),
                                        name="satou-kokoro-ipc", daemon=True)
        self._reader.start()
        value = self._await(cancel, timeout)
        if value is None:
            return False
        if value.get("ready") is not True:
            self._stop()
            raise RuntimeError("Kokoro failed to initialize")
        return True

    def warmup(self, settings, cancel=None):
        cancel = cancel or threading.Event()
        start = time.perf_counter()
        with self._lock:
            self._start(settings, cancel)
        return time.perf_counter() - start

    def synthesize(self, text, output, settings, cancel):
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 240:
            raise ValueError("Kokoro chunk must contain 1..240 characters")
        output = Path(output).resolve()
        if output.exists() or output.suffix.lower() != ".wav":
            raise ValueError("Choose an unused WAV")
        with self._lock:
            if not self._start(settings, cancel):
                return False
            try:
                if cancel.is_set():
                    self._stop()
                    return False
                request = json.dumps({"text": text, "output": str(output)}, ensure_ascii=True)
                if len(request) > 8191:
                    raise ValueError("Kokoro request exceeds limit")
                self._proc.stdin.write(request + "\n")
                self._proc.stdin.flush()
                value = self._await(cancel, float(getattr(settings, "kokoro_timeout", 90)))
                if value is None:
                    output.unlink(missing_ok=True)
                    return False
                if value.get("ok") is not True:
                    raise RuntimeError("Kokoro synthesis failed")
                wav_info(output)
                return True
            except Exception:
                self._stop()
                output.unlink(missing_ok=True)
                raise


WORKER = KokoroWorker()
atexit.register(WORKER.close)


def speak_kokoro(text, settings, cancel, on_speaking=None, player=None):
    import tempfile
    from satou.voice.runtime_style import styled_player, preset_for, voice_settings
    if player is None:
        from satou.voice.tts import _play_file
        player = _play_file
    preset = preset_for(settings, "kokoro")
    settings = voice_settings(settings, preset)
    play = styled_player(settings, "kokoro", player, preset=preset)
    chunks = split_phrases(text, min(240, max(30, int(getattr(settings, "tts_chunk_chars", 145)))))
    with tempfile.TemporaryDirectory(prefix="satou-kokoro-") as temp:
        for index, phrase in enumerate(chunks):
            if cancel.is_set():
                break
            wav = Path(temp) / f"chunk-{index}.wav"
            started = time.perf_counter()
            if not WORKER.synthesize(phrase, wav, settings, cancel):
                break
            if getattr(settings, "profile", False):
                print(f"[Profile] Kokoro chunk {index+1}: synth={time.perf_counter()-started:.2f}s (CPU)")
            if not cancel.is_set():
                play(wav, cancel, on_speaking if index == 0 else None)
            wav.unlink(missing_ok=True)
