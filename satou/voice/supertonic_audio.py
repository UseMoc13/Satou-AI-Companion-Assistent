"""Supertonic streaming audio utilities.

Keep language/synthesis independent of pygame. The audio session holds one
mixer initialization per reply and always releases it on exit.
"""
from __future__ import annotations

from contextlib import contextmanager
import time
import wave
from pathlib import Path

from satou.voice.live_stream import SentenceAccumulator


class CoalescingAccumulator:
    """Join very short utterances before synthesis to reduce chunk overhead.

    No words are changed, and all remaining text is flushed at completion.
    A short opening will be held until additional tokens arrive, so this is
    an optional tradeoff between first-audio latency and sound continuity.
    """

    def __init__(self, max_chars: int = 145, min_chars: int = 35):
        if not 0 <= min_chars <= max_chars:
            raise ValueError("Invalid minimum Supertonic streaming chunk size")
        self.sentences = SentenceAccumulator(max_chars)
        self.max_chars = max_chars
        self.min_chars = min_chars
        self.pending = ""

    def _collect(self, phrase: str) -> list[str]:
        if not phrase:
            return []
        ready = []
        if self.pending and len(self.pending) + 1 + len(phrase) > self.max_chars:
            ready.append(self.pending)
            self.pending = ""
        if not self.pending:
            self.pending = phrase
        else:
            self.pending += " " + phrase
        if len(self.pending) >= self.min_chars:
            ready.append(self.pending)
            self.pending = ""
        return ready

    def feed(self, token: str) -> list[str]:
        result = []
        for part in self.sentences.feed(token):
            result.extend(self._collect(part))
        return result

    def finish(self) -> list[str]:
        result = []
        for part in self.sentences.finish():
            result.extend(self._collect(part))
        if self.pending:
            result.append(self.pending)
            self.pending = ""
        return result



def add_wav_edge_padding(path: Path, *, lead_ms: int = 0, tail_ms: int = 0) -> None:
    """Add silence without altering or trimming any generated speech samples.

    Guards playback start/stop at chunk boundaries. It cannot recreate phonemes
    missing from the synthesis output itself.
    """
    if not (0 <= lead_ms <= 500 and 0 <= tail_ms <= 500):
        raise ValueError("Audio edge padding must be between 0 and 500 ms")
    if not (lead_ms or tail_ms):
        return
    with wave.open(str(path), "rb") as source:
        params = source.getparams()
        if params.comptype != "NONE":
            raise ValueError("Only uncompressed PCM WAV is supported")
        data = source.readframes(params.nframes)
    frame_bytes = params.nchannels * params.sampwidth
    # bytes(n) creates n actual zero bytes. The earlier b"\\\\x00" was
    # four ASCII bytes per sample and produced loud clicks and oversized WAVs.
    start = bytes(round(params.framerate * lead_ms / 1000) * frame_bytes)
    end = bytes(round(params.framerate * tail_ms / 1000) * frame_bytes)
    with wave.open(str(path), "wb") as destination:
        destination.setparams(params)
        destination.writeframes(start + data + end)


@contextmanager
def persistent_wav_player():
    """Return an interruptible WAV player with one pygame mixer session.

    Only used in the Supertonic live pathway. Its owner must not run another
    pygame mixer client simultaneously.
    """
    import pygame

    pygame.mixer.init()
    try:
        def play(path, cancel, on_speaking=None):
            start = time.perf_counter()
            if cancel.is_set():
                return 0.0
            pygame.mixer.music.load(str(path))
            if cancel.is_set():
                pygame.mixer.music.unload()
                return 0.0
            if on_speaking:
                on_speaking()
            pygame.mixer.music.play()
            try:
                while pygame.mixer.music.get_busy():
                    if cancel.is_set():
                        pygame.mixer.music.stop()
                        break
                    time.sleep(0.02)
            finally:
                pygame.mixer.music.stop()
                try:
                    pygame.mixer.music.unload()
                except (AttributeError, pygame.error):
                    pass
            return time.perf_counter() - start

        yield play
    finally:
        pygame.mixer.music.stop()
        pygame.mixer.quit()
