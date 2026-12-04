"""Opt-in local Supertonic backend, isolated in its own Python environment.

The persistent worker owns ONNX models and RAM; Satou's environment needs no
onnxruntime or Supertonic dependencies. No network, shell, or global installs.
"""
from __future__ import annotations

import json
from array import array
import sys
from pathlib import Path
import queue
import subprocess
import tempfile
import textwrap
import threading
import time
import wave

from satou.voice.supertonic_languages import segment_languages


REQUIRED_ONNX = (
    "duration_predictor.onnx", "text_encoder.onnx",
    "vector_estimator.onnx", "vocoder.onnx", "tts.json", "unicode_indexer.json",
)


def configuration(settings) -> tuple[Path, Path, Path, str]:
    from satou.settings import ROOT
    def local_path(key):
        candidate = Path(getattr(settings, key, "") or "").expanduser()
        return candidate if candidate.is_absolute() else ROOT / candidate
    python = local_path("supertonic_python")
    source = local_path("supertonic_source")
    assets = local_path("supertonic_assets")
    voice = getattr(settings, "supertonic_voice", "F1")
    if not all(str(getattr(settings, n, "")).strip() for n in ("supertonic_python", "supertonic_source", "supertonic_assets")):
        raise ValueError("Set SATOU_SUPERTONIC_PYTHON, SATOU_SUPERTONIC_SOURCE, SATOU_SUPERTONIC_ASSETS.")
    if voice not in {"F1", "F2", "F3", "F4", "F5"}:
        raise ValueError("Supertonic voice must be F1-F5")
    for path in (python, source / "py" / "helper.py", assets / "voice_styles" / (voice + ".json")):
        if not path.is_file():
            raise FileNotFoundError(f"Supertonic missing file: {path}")
    for filename in REQUIRED_ONNX:
        if not (assets / "onnx" / filename).is_file():
            raise FileNotFoundError(f"Supertonic missing ONNX asset: {filename}")
    return python.resolve(), source.resolve(), assets.resolve(), voice


class _Worker:
    def __init__(self):
        self._lock = threading.RLock()
        self._proc = None
        self._responses = None
        self._reader = None
        self._identity = None
        self._device = None
        self._cuda_retry_at = 0.0
        self._last_activity = time.monotonic()
        self._idle_stop_requested = False
        self._next_idle_check = 0.0

    def _stop(self):
        proc = self._proc
        self._identity = None
        if proc is not None:
            try:
                proc.kill()
            except OSError:
                pass
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                # Retain ownership so later cleanup can retry this same process.
                return False
            if proc.stdin:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
            if self._reader is not None:
                self._reader.join(timeout=0.3)
                if self._reader.is_alive():
                    return False
            self._clear_stopped(proc)
        return True

    def _clear_stopped(self, proc):
        self._proc = self._identity = self._responses = self._reader = None
        self._device = None
        self._idle_stop_requested = False
        for stream in (proc.stdin, proc.stdout):
            if stream:
                try:
                    stream.close()
                except OSError:
                    pass

    def _finish_idle_stop(self, proc):
        code = proc.poll()
        if code is None or (self._reader is not None and self._reader.is_alive()):
            return False
        try:
            receipt = self._responses.get(timeout=0.2)
        except queue.Empty:
            receipt = {}
        self._clear_stopped(proc)
        if not isinstance(receipt, dict):
            receipt = {}
        pid = receipt.get("pid")
        working_set = receipt.get("working_set_bytes")
        if code == 0 and receipt.get("stopping") is True and type(pid) is int and pid > 0:
            readable = (f"{working_set / (1024 * 1024):.1f} MiB"
                        if type(working_set) is int and working_set > 0 else "unavailable")
            print(f"[Supertonic] idle worker exited pid={pid}; working_set_before_exit={readable}", flush=True)
        else:
            print("[Supertonic] Proses peluncur berhenti tanpa konfirmasi worker.")
        return True

    def reap_if_idle(self, seconds, *, idle, now=None):
        if not 30 <= seconds <= 3600:
            return False
        now = time.monotonic() if now is None else now
        if now < self._next_idle_check:
            return False
        self._next_idle_check = now + 1.0
        if not self._lock.acquire(blocking=False):
            return False
        try:
            proc = self._proc
            if proc is None:
                return False
            if self._idle_stop_requested:
                return self._finish_idle_stop(proc)
            if not idle:
                self._last_activity = now
                return False
            if now - self._last_activity < seconds:
                return False
            self._idle_stop_requested = True
            try:
                proc.stdin.write('{"action":"shutdown"}\n')
                proc.stdin.flush()
            except (OSError, ValueError):
                pass
            return self._finish_idle_stop(proc)
        finally:
            self._lock.release()

    def close(self):
        with self._lock:
            self._stop()

    def release_cuda(self):
        with self._lock:
            if self._device == "cuda" and not self._stop():
                print("[Supertonic] CUDA worker still shutting down.", flush=True)

    @staticmethod
    def _read_responses(proc, result_queue):
        try:
            for line in proc.stdout:
                try:
                    result_queue.put(json.loads(line))
                except json.JSONDecodeError:
                    result_queue.put({"ok": False, "error": "ProtocolError"})
        finally:
            result_queue.put({"ok": False, "error": "WorkerExited"})

    def _await(self, cancel, timeout):
        until = time.monotonic() + timeout
        while True:
            if cancel.is_set():
                self._stop()
                return None
            if self._proc is None or self._proc.poll() is not None:
                self._stop()
                raise RuntimeError("Supertonic worker exited")
            try:
                result = self._responses.get(timeout=min(0.1, max(0.01, until - time.monotonic())))
                return result
            except queue.Empty:
                if time.monotonic() >= until:
                    self._stop()
                    raise TimeoutError("Supertonic inference timed out")

    def _start(self, settings, cancel, timeout, *, device="cpu"):
        python, source, assets, voice = configuration(settings)
        if device == "cuda":
            python = Path(settings.supertonic_cuda_python).expanduser()
            if not python.is_absolute() or not python.is_file():
                raise FileNotFoundError("Configure an absolute CUDA Python executable")
            python = python.resolve()
        identity = (str(python), str(source), str(assets), voice, device)
        if self._idle_stop_requested:
            proc = self._proc
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError("Supertonic worker is still shutting down") from exc
            self._reader.join(timeout=0.2)
            if not self._finish_idle_stop(proc):
                raise RuntimeError("Supertonic worker output is still open")
        if self._proc is not None and self._proc.poll() is None and self._identity == identity:
            return
        if not self._stop():
            raise RuntimeError("Previous Supertonic worker did not exit")
        worker_file = Path(__file__).with_name("supertonic_worker.py")
        proc = subprocess.Popen(
            [str(python), "-u", str(worker_file), "--source", str(source),
             "--assets", str(assets), "--voice", voice, "--device", device],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", bufsize=1,
            cwd=str(source / "py"),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self._proc = proc
        self._identity = identity
        self._device = device
        self._responses = queue.Queue()
        self._reader = threading.Thread(
            target=self._read_responses, args=(proc, self._responses),
            name="satou-supertonic-ipc-reader", daemon=True)
        self._reader.start()
        response = self._await(cancel, timeout)
        if response is None:
            return
        if response.get("ready") is not True or (
                device == "cuda" and response.get("device") != "cuda"):
            self._stop()
            raise RuntimeError("Supertonic failed to initialize: " + str(response.get("error", "UnknownError")))
        if getattr(settings, "profile", False) or device == "cuda":
            print(f"[Supertonic] worker ready device={device}", flush=True)
        self._last_activity = time.monotonic()

    def synthesize(self, text, lang, output, settings, cancel):
        timeout = int(getattr(settings, "supertonic_timeout", 90))
        with self._lock:
            if cancel.is_set():
                return False
            if (getattr(settings, "supertonic_use_cuda", False) is True
                    and getattr(settings, "supertonic_cuda_python", "")
                    and time.monotonic() >= self._cuda_retry_at):
                try:
                    return self._synthesize_once(
                        text, lang, output, settings, cancel, min(20, timeout), device="cuda")
                except (OSError, RuntimeError) as exc:
                    if cancel.is_set():
                        return False
                    self._cuda_retry_at = time.monotonic() + 300
                    print(f"[Supertonic] CUDA unavailable; retrying on CPU ({type(exc).__name__}).",
                          flush=True)
            return self._synthesize_once(text, lang, output, settings, cancel, timeout)

    def _synthesize_once(self, text, lang, output, settings, cancel, timeout, *, device="cpu"):
        if cancel.is_set():
            return False
        self._start(settings, cancel, timeout, device=device)
        if cancel.is_set() or self._proc is None:
            return False
        from satou.voice.supertonic_step_experiment_c53 import select_supertonic_steps
        steps = select_supertonic_steps(settings)
        speed = float(getattr(settings, "supertonic_speed", 1.05))
        if (bool(getattr(settings, "profile", False))
                and getattr(settings, "character_id", "") == "capri"):
            print(f"[Profile] C5.3 Capri Supertonic inference steps: {steps}; device={device}")
        request = {"action": "synthesize", "text": text, "lang": lang,
                   "output": str(output), "steps": steps, "speed": speed}
        try:
            self._proc.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
            self._proc.stdin.flush()
        except (BrokenPipeError, OSError):
            self._stop()
            raise RuntimeError("Supertonic worker communication failed")
        response = self._await(cancel, timeout)
        if response is None:
            return False
        if response.get("ok") is not True:
            self._stop()
            raise RuntimeError("Supertonic synthesis failed: " + str(response.get("error", "UnknownError")))
        self._last_activity = time.monotonic()
        return True


WORKER = _Worker()


def warmup_supertonic(settings, cancel=None) -> float:
    """Preload Supertonic once, no synthesis or playback; caller controls startup."""
    if cancel is None:
        cancel = threading.Event()
    start = time.perf_counter()
    with WORKER._lock:
        if cancel.is_set():
            return 0.0
        WORKER._start(settings, cancel, int(getattr(settings, "supertonic_timeout", 90)))
    return time.perf_counter() - start


def _assemble_wav(paths, destination, pause_ms=90):
    """Join mono PCM16 WAV segments, preserving original samples."""
    fmt = None
    pieces = []
    for path in paths:
        with wave.open(str(path), "rb") as reader:
            current = (reader.getnchannels(), reader.getsampwidth(), reader.getframerate())
            if current[0] != 1 or current[1] != 2:
                raise ValueError("Expected mono 16-bit PCM WAV")
            if fmt is not None and current != fmt:
                raise ValueError("Supertonic segment format mismatch")
            fmt = current
            pieces.append(reader.readframes(reader.getnframes()))
    if not pieces:
        raise ValueError("No Supertonic audio segments")
    silence = b"\x00\x00" * round(fmt[2] * pause_ms / 1000)
    with wave.open(str(destination), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(fmt[2])
        out.writeframes(silence.join(pieces))


def _boost_wav(path: Path, gain: float) -> float:
    """Safely amplify PCM16 speech, limiting gain to avoid clipping.

    Returns effective gain. No change to sample rate, pitch or duration.
    """
    if not 1.0 <= gain <= 3.0:
        raise ValueError("Supertonic volume gain must be 1.0 to 3.0")
    if gain == 1.0:
        return 1.0
    with wave.open(str(path), "rb") as audio:
        params = audio.getparams()
        if params.nchannels != 1 or params.sampwidth != 2 or params.comptype != "NONE":
            raise ValueError("Supertonic boost requires mono PCM16")
        samples = array("h")
        samples.frombytes(audio.readframes(params.nframes))
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples:
        return 1.0
    peak = max(abs(value) for value in samples)
    if peak <= 0:
        return 1.0
    applied = min(gain, (0.95 * 32767) / peak)
    if applied <= 1.0:
        return 1.0
    for index, value in enumerate(samples):
        samples[index] = max(-32768, min(32767, round(value * applied)))
    if sys.byteorder != "little":
        samples.byteswap()
    with wave.open(str(path), "wb") as output:
        output.setparams(params)
        output.writeframes(samples.tobytes())
    return applied


def _split_synthesis_segments(segments):
    """Keep each worker request within its 500-character input limit."""
    return [
        (lang, chunk)
        for lang, phrase in segments
        for chunk in ((phrase,) if len(phrase) <= 500 else
                      textwrap.wrap(phrase, width=500, break_on_hyphens=False))
    ]


def speak_supertonic(text, settings, cancel, on_speaking=None, player=None,
                     progressive_override=None):
    """Local synthesis with optional progressive per-language-segment playback.

    In progressive mode the first segment can play before later segments are
    synthesized, but this version still waits for the full LLM text response.
    """
    mode = getattr(settings, "supertonic_language", "auto")
    default = getattr(settings, "language", "id")
    if default not in ("id", "en"):
        default = "id"
    segments = segment_languages(text, mode=mode, default=default)
    if not segments or cancel.is_set():
        return
    segments = _split_synthesis_segments(segments)
    if len(segments) > 10:
        raise ValueError("Too many multilingual TTS segments")
    if player is None:
        from satou.voice.tts import _play_file
        player = _play_file
    progressive = (bool(getattr(settings, "supertonic_progressive", False))
                   if progressive_override is None
                   else bool(progressive_override))
    volume_gain = float(getattr(settings, "supertonic_volume_gain", 1.0))
    if not 1.0 <= volume_gain <= 3.0:
        raise ValueError("Supertonic volume gain must be 1.0..3.0")
    profile = bool(getattr(settings, "profile", False))
    start = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="satou-supertonic-") as folder:
        paths = []
        first_audio = None
        def play(path, first):
            nonlocal first_audio
            if cancel.is_set():
                return
            if first_audio is None:
                first_audio = time.perf_counter() - start
                if profile:
                    print(f"[Profile] Supertonic time-to-first-playback: {first_audio:.2f}s")
            player(path, cancel, on_speaking if first else None)

        for index, (lang, phrase) in enumerate(segments):
            if cancel.is_set():
                WORKER.close()
                return
            path = Path(folder) / f"segment-{index}.wav"
            synth_started = time.perf_counter()
            from satou.voice.supertonic_pronunciation import pronunciation_text
            if not WORKER.synthesize(pronunciation_text(phrase, lang, settings), lang, path, settings, cancel):
                return
            if not path.is_file() or path.stat().st_size <= 44:
                raise RuntimeError("Supertonic produced no audio file")
            applied_gain = _boost_wav(path, volume_gain)
            if profile:
                print(f"[Profile] Supertonic segment {index + 1}/{len(segments)} "
                      f"lang={lang} synth={time.perf_counter()-synth_started:.2f}s "
                      f"gain={applied_gain:.2f}x")
            paths.append(path)
            if progressive:
                play(path, index == 0)
                if cancel.is_set():
                    return
        if cancel.is_set():
            return
        if not progressive:
            merged = Path(folder) / "speech.wav"
            _assemble_wav(paths, merged)
            play(merged, True)
