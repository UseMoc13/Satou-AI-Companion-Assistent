"""Opt-in local Supertonic backend, isolated in its own Python environment.

The persistent worker owns ONNX models and RAM; Satou's environment needs no
onnxruntime or Supertonic dependencies. No network, shell, or global installs.
"""
from __future__ import annotations

import json
import os
import shutil
from array import array
import sys
from pathlib import Path
import queue
import subprocess
import tempfile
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
        self._identity = None

    def _stop(self):
        proc = self._proc
        self._proc = None
        self._identity = None
        self._responses = None
        if proc is not None:
            try:
                proc.kill()
            except OSError:
                pass
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
            for stream in (proc.stdin, proc.stdout):
                if stream:
                    stream.close()

    def close(self):
        with self._lock:
            self._stop()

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

    def _start(self, settings, cancel, timeout):
        python, source, assets, voice = configuration(settings)
        identity = (str(python), str(source), str(assets), voice)
        if self._proc is not None and self._proc.poll() is None and self._identity == identity:
            return
        self._stop()
        worker_file = Path(__file__).with_name("supertonic_worker.py")
        proc = subprocess.Popen(
            [str(python), "-u", str(worker_file), "--source", str(source),
             "--assets", str(assets), "--voice", voice],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", bufsize=1,
            cwd=str(source / "py"),
        )
        self._proc = proc
        self._identity = identity
        self._responses = queue.Queue()
        threading.Thread(target=self._read_responses, args=(proc, self._responses),
                         name="satou-supertonic-ipc-reader", daemon=True).start()
        response = self._await(cancel, timeout)
        if response is None:
            return
        if response.get("ready") is not True:
            self._stop()
            raise RuntimeError("Supertonic failed to initialize: " + str(response.get("error", "UnknownError")))

    def synthesize(self, text, lang, output, settings, cancel):
        timeout = int(getattr(settings, "supertonic_timeout", 90))
        with self._lock:
            if cancel.is_set():
                return False
            self._start(settings, cancel, timeout)
            if cancel.is_set() or self._proc is None:
                return False
            steps = int(getattr(settings, "supertonic_steps", 8))
            speed = float(getattr(settings, "supertonic_speed", 1.05))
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


def speak_supertonic(text, settings, cancel, on_speaking=None, player=None,
                     review_cache_path: Path | None = None):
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
    if len(segments) > 10:
        raise ValueError("Too many multilingual TTS segments")
    for lang, phrase in segments:
        if len(phrase) > 500:
            raise ValueError("Supertonic segment exceeds 500 characters")
    if player is None:
        from satou.voice.tts import _play_file
        player = _play_file
    progressive = bool(getattr(settings, "supertonic_progressive", False))
    volume_gain = float(getattr(settings, "supertonic_volume_gain", 1.0))
    if not 1.0 <= volume_gain <= 3.0:
        raise ValueError("Supertonic volume gain must be 1.0..3.0")
    profile = bool(getattr(settings, "profile", False))
    start = time.perf_counter()
    # Cache is an explicit, review-only caller opt-in, not generic text TTS.
    # Preserve Voice Studio effects by invoking the existing styled player.
    if review_cache_path is not None and not progressive and not cancel.is_set():
        try:
            if (review_cache_path.is_file() and not review_cache_path.is_symlink()
                    and review_cache_path.stat().st_size > 44):
                with wave.open(str(review_cache_path), "rb") as cached:
                    valid = (cached.getnchannels() == 1 and
                             cached.getsampwidth() == 2 and
                             cached.getnframes() > 0 and
                             cached.getcomptype() == "NONE")
                if valid:
                    if profile:
                        print("[Profile] Capri review TTS cache HIT")
                    player(review_cache_path, cancel, on_speaking)
                    return
        except (OSError, ValueError, wave.Error):
            pass  # Damaged/unreadable cache: simply synthesize normally.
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
            if review_cache_path is not None and not cancel.is_set():
                # Cache only a completed raw WAV. Atomic replacement means a
                # cancelled/failed synth can never produce a partial hit.
                temp_cache = None
                try:
                    review_cache_path.parent.mkdir(parents=True, exist_ok=True)
                    with tempfile.NamedTemporaryFile(
                            prefix=".new-review-", suffix=".wav",
                            dir=review_cache_path.parent, delete=False) as handle:
                        temp_cache = Path(handle.name)
                        with merged.open("rb") as source:
                            shutil.copyfileobj(source, handle)
                    if not cancel.is_set():
                        os.replace(temp_cache, review_cache_path)
                        temp_cache = None
                        from satou.voice.review_audio_cache import prune_template_cache
                        prune_template_cache(review_cache_path.parent)
                        if profile:
                            print("[Profile] Capri review TTS cache MISS (stored)")
                except OSError:
                    pass  # Cache is an optimization, never required for TTS.
                finally:
                    if temp_cache is not None:
                        temp_cache.unlink(missing_ok=True)
            play(merged, True)
