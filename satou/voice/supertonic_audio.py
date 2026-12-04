"""Supertonic streaming audio utilities.

Keep language/synthesis independent of pygame. The audio session holds one
mixer initialization per reply and always releases it on exit.
"""
from __future__ import annotations

from contextlib import contextmanager
import re
import time
import wave
from pathlib import Path

from satou.voice.live_stream import SentenceAccumulator
from satou.voice.text_cleaner import speech_text


class TailAwareSentenceAccumulator:
    """Bounded sentence-first streaming with room for a short sentence ending.

    The configured size is a soft target, not an immediate cut. Wait for a
    natural sentence end within a 40-character lookahead. For longer
    sentences, split on a word (prefer a clause) while reserving a useful
    continuation. No additional LLM call or rewritten text.
    """
    _boundary = re.compile(r"(?<=[.!?。！？])\s+")
    _clause = re.compile(r"(?<=[,;:])\s+")

    def __init__(self, max_chars=145, *, fast_opening=False, completed_reply=False):
        if not 30 <= max_chars <= 280:
            raise ValueError("Natural streaming target must be 30..280")
        self.max_chars = max_chars
        self.hard_chars = min(280, max_chars + 40)
        self.split_target = min(max_chars, self.hard_chars - 40)
        self.buffer = ""
        self.fast_opening = bool(fast_opening)
        self.completed_reply = completed_reply
        self.emitted = False

    def _opening_cut(self, boundary):
        """Release a useful first clause only with a substantial known tail.

        Never force a short opening at a word boundary. The remainder
        follows the existing tail-aware rules. Applies once per reply.
        """
        if not self.fast_opening or self.emitted or self.split_target < 100:
            return None
        sentence_end = boundary.start() if boundary else len(self.buffer)
        if sentence_end <= 110:
            return None
        min_chars = 40 if self.completed_reply else 55
        min_words = 5 if self.completed_reply else 7
        for match in self._clause.finditer(self.buffer[:sentence_end]):
            cut = match.start()
            if min_chars <= cut <= 90 and len(self.buffer[cut:sentence_end].strip()) >= 45:
                # Require meaningful text on both sides, not numbers,
                # a bare salutation, or a trailing one-word fragment.
                if (len(self.buffer[:cut].split()) >= min_words
                        and len(self.buffer[cut:sentence_end].split()) >= 5):
                    return cut
        return None

    def _drain(self, final=False):
        ready = []
        while self.buffer:
            self.buffer = self.buffer.lstrip()
            if not self.buffer:
                break
            boundary = self._boundary.search(self.buffer)
            opening = self._opening_cut(boundary)
            if opening is not None:
                cut = opening
            elif boundary and boundary.start() <= self.hard_chars:
                # Emit completed sentences immediately, as before.
                cut = boundary.end()
            elif len(self.buffer) <= self.hard_chars:
                if not final:
                    break
                cut = len(self.buffer)
            else:
                # The extra lookahead before a forced cut prevents leaving
                # one or two words as a separate final audio chunk.
                window = self.buffer[:self.split_target + 1]
                cuts = [m.start() for m in re.finditer(r"\s+", window)
                        if m.start() >= 20]
                clauses = [m.start() for m in self._clause.finditer(window)
                           if m.start() >= max(20, self.split_target * .65)]
                if clauses:
                    cut = clauses[-1]
                elif cuts:
                    cut = cuts[-1]
                else:
                    # A long individual word must not be sliced mid-word.
                    word_end = re.search(r"\s", self.buffer)
                    if word_end and word_end.start() <= 300:
                        cut = word_end.start()
                    elif len(self.buffer) <= 300:
                        if not final:
                            break
                        cut = len(self.buffer)
                    else:
                        raise ValueError("Unbroken speech token exceeds 300 characters")
            candidate = speech_text(self.buffer[:cut])
            self.buffer = self.buffer[cut:]
            if candidate:
                ready.append(candidate)
                self.emitted = True
        return ready

    def feed(self, token):
        self.buffer += token
        return self._drain()

    def finish(self):
        return self._drain(final=True)


class CoalescingAccumulator:
    """Join very short utterances before synthesis to reduce chunk overhead.

    No words are changed, and all remaining text is flushed at completion.
    A short opening will be held until additional tokens arrive, so this is
    an optional tradeoff between first-audio latency and sound continuity.
    """

    def __init__(self, max_chars: int = 145, min_chars: int = 35, *,
                 tail_aware=False, fast_opening=False, completed_reply=False):
        if not 0 <= min_chars <= max_chars:
            raise ValueError("Invalid minimum Supertonic streaming chunk size")
        self.sentences = (TailAwareSentenceAccumulator(
            max_chars, fast_opening=fast_opening, completed_reply=completed_reply) if tail_aware
                          else SentenceAccumulator(max_chars))
        self.max_chars = self.sentences.hard_chars if tail_aware else max_chars
        self.min_chars = min_chars
        self.pending = ""
        self.first = completed_reply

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
        useful_opening = (self.first and not ready and len(self.pending) >= 40
                          and len(self.pending.split()) >= 5)
        if len(self.pending) >= self.min_chars or useful_opening:
            ready.append(self.pending)
            self.pending = ""
        if ready:
            self.first = False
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
            try:
                if cancel.is_set():
                    return 0.0
                # C5.1: first-audio callback represents a successful
                # playback start, never merely an audio file being loaded.
                pygame.mixer.music.play()
                if on_speaking:
                    on_speaking()
                # A 10 ms interrupt poll (was 20 ms) reduces the
                # scheduling delay for ESC without touching synthesis,
                # waveform, phonemes or the persistent mixer session.
                while pygame.mixer.music.get_busy():
                    if cancel.is_set():
                        break
                    time.sleep(0.01)
                return time.perf_counter() - start
            finally:
                pygame.mixer.music.stop()
                try:
                    pygame.mixer.music.unload()
                except (AttributeError, pygame.error):
                    pass

        yield play
    finally:
        pygame.mixer.music.stop()
        pygame.mixer.quit()
