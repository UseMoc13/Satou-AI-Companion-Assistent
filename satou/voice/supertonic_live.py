"""Experimental S8.3-E: token streaming -> bilingual Supertonic -> queued WAV playback.

The bounded queue overlaps the single persistent CPU synthesis worker with
playback. The original non-streaming and Piper paths remain untouched.
"""
from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path
import queue
import tempfile
import threading
import time

from satou.voice.supertonic_audio import CoalescingAccumulator, persistent_wav_player, add_wav_edge_padding
from satou.voice.supertonic_backend import WORKER, _boost_wav
from satou.voice.supertonic_languages import segment_languages
from satou.voice.supertonic_speech_normalizer import speakable_code_symbols
from satou.voice.supertonic_silence import trim_excess_wav_silence
import wave


_END = object()


def speak_supertonic_stream(tokens, settings, cancel: threading.Event,
                            on_speaking=None, *, synth=None, player=None, on_chunk=None,
                            completed_reply=False):
    """Stream text and audio without saving a partial cancelled LLM turn.

    `synth` is injectable for offline tests; production uses the persistent
    Supertonic worker. Only one synthesis request runs at a time.
    """
    from satou.voice.runtime_style import style_renderer, preset_for, voice_settings
    preset = preset_for(settings, "supertonic")
    settings = voice_settings(settings, preset)
    production_worker = synth is None
    production_player = player is None
    if production_worker:
        synth = WORKER.synthesize
    reuse_device = bool(getattr(settings, "supertonic_reuse_audio_device", False))
    # Injected players bypass mixer management for deterministic unit tests.
    if player is None and reuse_device:
        playback_context = persistent_wav_player()
    else:
        if player is None:
            from satou.voice.tts import _play_file
            player = _play_file
        playback_context = nullcontext(player)
    max_chars = min(280, max(30, int(getattr(settings, "tts_chunk_chars", 145))))
    min_chars = int(getattr(settings, "supertonic_min_chunk_chars", 0))
    managed = getattr(settings, "character_id", "") in {"satou", "capri"}
    accumulator = CoalescingAccumulator(max_chars, min_chars, tail_aware=managed,
                                        fast_opening=managed, completed_reply=completed_reply)
    language = getattr(settings, "supertonic_language", "auto")
    default = getattr(settings, "language", "id")
    if default not in {"id", "en"}:
        default = "id"
    gain = float(getattr(settings, "supertonic_volume_gain", 1.0))
    if not 1.0 <= gain <= 3.0:
        raise ValueError("Supertonic gain must be 1..3")
    profile = bool(getattr(settings, "profile", False))
    normalize_symbols = bool(getattr(settings, "supertonic_speak_code_symbols", False))
    trim_edge_ms = int(getattr(settings, "supertonic_trim_edge_silence_ms", 0))
    if not 0 <= trim_edge_ms <= 250:
        raise ValueError("Invalid Supertonic silence trim target (0..250 ms)")
    lead_ms = int(getattr(settings, "supertonic_lead_pad_ms", 0))
    tail_ms = int(getattr(settings, "supertonic_tail_pad_ms", 0))
    if not (0 <= lead_ms <= 500 and 0 <= tail_ms <= 500):
        raise ValueError("Invalid Supertonic audio edge padding")
    pending = queue.Queue(maxsize=2)
    errors = []
    answer_parts = []
    stats = {"synthesis": 0.0, "playback": 0.0, "dsp": 0.0}
    produced = 0
    played = 0
    completed = False
    first_audio = None
    first_playback = None
    started = time.perf_counter()
    last_playback_end = None
    queue_wait_total_ms = 0.0
    queue_wait_peak_ms = 0.0
    queue_underruns = 0

    def offer(item):
        while not cancel.is_set():
            try:
                pending.put(item, timeout=0.05)
                return True
            except queue.Full:
                pass
        return False

    with playback_context as raw_play_audio, tempfile.TemporaryDirectory(prefix="satou-supertonic-live-") as folder:
        if production_player and production_worker:
            from satou.voice.capri_sfx import speech_player
            raw_play_audio = speech_player(raw_play_audio, settings, existing_mixer=reuse_device)
        prepare_audio = style_renderer(settings, preset)
        protect_edges = managed
        def producer():
            nonlocal produced, completed
            previous = default
            try:
                def synth_phrase(text):
                    nonlocal produced, previous
                    if cancel.is_set() or not text:
                        return
                    for lang, piece in segment_languages(text, mode=language, default=previous):
                        if cancel.is_set():
                            return
                        # Each text segment is limited by SentenceAccumulator.
                        if len(piece) > 300:
                            raise ValueError("Supertonic streaming phrase too long")
                        path = Path(folder) / f"chunk_{produced:04d}.wav"
                        t0 = time.perf_counter()
                        spoken_piece = speakable_code_symbols(piece, lang) if normalize_symbols else piece
                        from satou.voice.supertonic_pronunciation import pronunciation_text
                        spoken_piece = pronunciation_text(spoken_piece, lang, settings)
                        if profile and produced == 0:
                            print(f"[Profile] Supertonic first phrase ready: {(t0-started)*1000:.0f}ms; chars={len(spoken_piece)}")
                        synth_start = time.perf_counter()
                        success = synth(spoken_piece, lang, path, settings, cancel)
                        synth_elapsed = time.perf_counter() - synth_start
                        stats["synthesis"] += time.perf_counter() - t0
                        if profile and produced == 0:
                            print(f"[Profile] Supertonic first synthesis: {synth_elapsed*1000:.0f}ms")
                        if cancel.is_set():
                            return
                        if success is False:
                            raise RuntimeError("Supertonic synthesis returned no audio")
                        if not path.is_file() or path.stat().st_size <= 44:
                            raise RuntimeError("Supertonic streaming generated empty WAV")
                        # Inspect raw ONNX WAV before gain and deliberate edge padding.
                        # Trim is opt-in and cannot affect the original response text.
                        if profile or trim_edge_ms:
                            metric = (trim_excess_wav_silence(path, 0 if len(piece) <= 40 else trim_edge_ms, conservative=True)
                                      if protect_edges else trim_excess_wav_silence(path, trim_edge_ms))
                            if profile:
                                print(f"[Profile] Supertonic raw WAV {produced + 1}: "
                                      f"chars={len(piece)} duration={metric['duration_ms']}ms "
                                      f"lead={metric['lead_ms']}ms "
                                      f"tail={metric['tail_ms']}ms "
                                      f"trimmed={metric['removed_lead_ms']}/"
                                      f"{metric['removed_tail_ms']}ms")
                        _boost_wav(path, gain)
                        # Complete DSP in producer, before the WAV enters the playback queue.
                        effect_dir = Path(folder) / f"fx_{produced:04d}"
                        effect_dir.mkdir()
                        fx_start = time.perf_counter()
                        ready_path = prepare_audio(path, effect_dir, cancel)
                        stats["dsp"] += time.perf_counter() - fx_start
                        if cancel.is_set():
                            return
                        # Keep a short playback guard after DSP (not stretched or shifted).
                        add_wav_edge_padding(ready_path, lead_ms=lead_ms,
                                             tail_ms=max(tail_ms, 100) if protect_edges else tail_ms)
                        if profile:
                            with wave.open(str(ready_path), "rb") as ready:
                                duration = ready.getnframes() / ready.getframerate()
                            dsp_elapsed = time.perf_counter() - fx_start
                            print(f"[Profile] Supertonic ready WAV {produced + 1}: dsp={dsp_elapsed*1000:.0f}ms "
                                  f"audio={duration*1000:.0f}ms "
                                  f"prepare_rtf={(time.perf_counter()-t0)/max(duration, .001):.2f}")
                        previous = lang if lang in ("id", "en") else previous
                        index = produced
                        produced += 1
                        if not offer((index, ready_path, lang, piece)):
                            return

                for token in tokens:
                    if cancel.is_set():
                        break
                    answer_parts.append(token)
                    for phrase in accumulator.feed(token):
                        if cancel.is_set():
                            break
                        synth_phrase(phrase)
                else:
                    if not cancel.is_set():
                        for phrase in accumulator.finish():
                            synth_phrase(phrase)
                        completed = not cancel.is_set()
            except Exception as exc:
                errors.append(exc)
            finally:
                close = getattr(tokens, "close", None)
                if close is not None:
                    try:
                        close()
                    except Exception as exc:
                        if not cancel.is_set():
                            errors.append(exc)
                offer(_END)

        thread = threading.Thread(target=producer, name="satou-ollama-supertonic", daemon=True)
        thread.start()
        try:
            while not cancel.is_set():
                try:
                    item = pending.get(timeout=0.05)
                except queue.Empty:
                    if not thread.is_alive() and pending.empty():
                        break
                    continue
                if item is _END:
                    break
                index, wav, lang, piece = item
                if first_audio is None:
                    first_audio = time.perf_counter() - started
                    if profile:
                        print(f"[Profile] Ollama-to-Supertonic first audio: {first_audio:.2f}s")
                t0 = time.perf_counter()
                if last_playback_end is not None:
                    wait_ms = max(0.0, (t0 - last_playback_end) * 1000)
                    queue_wait_total_ms += wait_ms
                    queue_wait_peak_ms = max(queue_wait_peak_ms, wait_ms)
                    if wait_ms >= 1000:
                        queue_underruns += 1
                    if profile:
                        print(f"[Profile] Supertonic inter-chunk queue wait: {wait_ms:.0f}ms "
                              f"(chunk {index + 1}; excludes WAV edge padding)")
                notified = False
                def audio_started():
                    nonlocal first_playback, notified
                    if notified:
                        return
                    notified = True
                    # C5.1: distinct from queued/ready WAV timestamp.
                    # On the persistent player, this fires only after
                    # pygame.mixer.music.play() succeeded.
                    if first_playback is None:
                        first_playback = time.perf_counter() - started
                        if profile:
                            print(f"[Profile] Supertonic first playback callback: {first_playback:.2f}s")
                    if index == 0 and on_speaking:
                        on_speaking()
                    if on_chunk:
                        on_chunk(piece)
                # Preserve historical callbacks: without on_chunk,
                # callers receive at most the first spoken-start event.
                # The new playback timestamp is captured on chunk one.
                callback = audio_started if index == 0 or on_chunk else None
                raw_play_audio(wav, cancel, callback)
                last_playback_end = time.perf_counter()
                stats["playback"] += time.perf_counter() - t0
                played += 1
                if profile:
                    print(f"[Profile] Supertonic live chunk {index + 1}: lang={lang}")
        except BaseException:
            cancel.set()
            raise
        finally:
            if cancel.is_set():
                # Unblock producer's bounded queue without playing stale audio.
                while thread.is_alive():
                    try:
                        pending.get(timeout=0.05)
                    except queue.Empty:
                        pass
            thread.join()
            if cancel.is_set() and production_worker:
                WORKER.close()

    if errors and not cancel.is_set():
        raise RuntimeError(f"Supertonic live streaming failed: {type(errors[0]).__name__}: {errors[0]}") from errors[0]
    if profile:
        # A ratio > 1 means cumulative synthesis takes longer than the
        # actual playback budget; chunk merging cannot make inference
        # real-time. It does NOT prove CPU temperature, throttling or RAM
        # pressure, and silence padding/player latency affect the denominator.
        synth_to_playback = stats["synthesis"] / max(stats["playback"], .001)
        print(f"[Profile] Supertonic queue health: underruns_ge_1s={queue_underruns}; "
              f"peak_wait_ms={queue_wait_peak_ms:.0f}; "
              f"total_wait_ms={queue_wait_total_ms:.0f}; "
              f"synth_vs_playback={synth_to_playback:.2f}x")
        print(f"[Profile] Supertonic stream chunks: {played}/{produced}; "
              f"synth={stats['synthesis']:.2f}s; dsp={stats['dsp']:.2f}s; playback={stats['playback']:.2f}s; "
              f"elapsed={time.perf_counter()-started:.2f}s")
    return {"answer": "".join(answer_parts),
            "complete": completed and not cancel.is_set(),
            "chunks": played, "first_audio": first_audio,
            "first_playback": first_playback, **stats}
