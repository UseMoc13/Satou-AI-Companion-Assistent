"""Noise-resilient local voice activity timeout for Capri's GUI Mic.

This is deliberately a *heuristic*, not speaker identification or a neural
VAD. Noise that contains intelligible human speech cannot be reliably
distinguished from the user's speech by PCM alone. A strict wall-clock cap
ensures the microphone still stops even in that environment.

Only audio already captured by the existing VoiceEngine is inspected. No
network, speech transcription, new recorder, or permission changes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from math import isqrt

import numpy as np


SAMPLE_RATE = 16000
SPEECH_RMS_THRESHOLD = 460
MIN_SPEECH_SECONDS = 0.18
SILENCE_STOP_SECONDS = 3.0
NO_SPEECH_TIMEOUT_SECONDS = 8.0
MAX_GUI_RECORD_SECONDS = 20.0

# Short ambient-noise calibration before a Mic-started conversation.
NOISE_CALIBRATION_SECONDS = 0.48
# "Strong" speech is for fast auto-stop; a separate lower-confidence
# *possible speech* signal must never be thrown away without Whisper STT.
# The prior 1.85x + 60% gate repeatedly rejected genuine owner speech.
MIN_DYNAMIC_SNR = 1.28
MIN_SPEECH_BAND_RATIO = 0.46
MAX_SPECTRAL_FLATNESS = 0.86
MIN_CANDIDATE_SECONDS = 0.24
MIN_ENERGY_VARIATION = 1.10
MIN_SPECTRAL_VARIATION = 0.045
# Noise-only broadband hiss/traffic can have ~43-46% voice-band power
# and moderate RMS variation, so a permissive band fraction alone causes
# false positive Whisper submissions. Require both a stronger band share and
# lower spectral flatness for the fallback speech evidence.
POSSIBLE_SPEECH_BAND_RATIO = 0.48
POSSIBLE_SPEECH_FLATNESS = 0.50
MIN_POSSIBLE_SPEECH_RMS = 320

# C6.7.2: the spectral VAD is advisory only. Record envelope modulation
# independently so a voice that fails voice-band/flatness tests cannot be
# destroyed at the fixed 8-second deadline. The threshold is for audible
# variation, NOT for deciding that speech is genuine.
MIN_AUDIBLE_RMS = 220
MIN_ACOUSTIC_MODULATION = 1.14


def sampled_pcm_rms(pcm: bytes) -> int:
    """Cheap PCM16 level retained for old callers and offline diagnostics."""
    if not pcm or len(pcm) & 1:
        return 0
    samples = memoryview(pcm).cast("h")[::4]
    return isqrt(sum(int(v) * int(v) for v in samples) //
                  len(samples)) if len(samples) else 0


@lru_cache(maxsize=4)
def _spectral_masks(size: int):
    freqs = np.fft.rfftfreq(size, 1.0 / SAMPLE_RATE)
    return (np.hanning(size).astype(np.float32),
            (freqs >= 80) & (freqs <= 7500),
            (freqs >= 180) & (freqs <= 3400))


def pcm_speech_features(pcm: bytes) -> tuple[int, float, float]:
    """Return (raw RMS, speech-band share, spectral flatness).

    Cheap fixed-size FFT (~2048 PCM samples each 128 ms); not STT. The
    low-rumble / high-hiss rejection is independent of signal loudness.
    """
    if not pcm or len(pcm) % 2 or len(pcm) < 512:
        return (0, 0.0, 1.0)
    audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
    rms = int(np.sqrt(np.mean(audio * audio, dtype=np.float64)))
    if rms < 40:
        return (rms, 0.0, 1.0)
    audio -= float(np.mean(audio))
    taper, useful, band = _spectral_masks(len(audio))
    power = np.abs(np.fft.rfft(audio * taper)) ** 2
    total = float(np.sum(power[useful], dtype=np.float64))
    if total <= 0:
        return (rms, 0.0, 1.0)
    speech_power = power[band]
    ratio = float(np.sum(speech_power, dtype=np.float64)) / total
    # Geometric / arithmetic mean: tonal human voice is typically less
    # flat than broadband background hiss. Not a standalone VAD decision.
    spectral = speech_power + 1e-8
    flatness = float(np.exp(np.mean(np.log(spectral))) /
                     np.mean(spectral))
    return rms, ratio, flatness


@dataclass
class MicSilencePolicy:
    started_at: float
    heard_speech: bool = False
    # True when multiple changing speech-band frames suggest someone spoke,
    # even if microphone gain/initial calibration defeats the strong gate.
    # A possible utterance is sent through the existing Whisper VAD rather
    # than discarded. Silence/noise alone still goes straight to discard.
    possible_speech: bool = False
    last_possible_at: float | None = None
    loud_since: float | None = None
    last_voiced_at: float | None = None
    timed_out: bool = False
    noise_floor: float | None = None
    candidate_since: float | None = None
    recent_candidates: list[tuple[int, float]] = field(default_factory=list)
    # A separate, intentionally permissive, audio-activity lane:
    # raw short-term envelope may indicate a Whisper-readable utterance
    # even when the spectral speech classifier reports nothing.
    acoustic_levels: list[int] = field(default_factory=list)
    acoustic_evidence: bool = False
    last_acoustic_at: float | None = None
    # Aggregate, privacy-preserving diagnostics: no raw audio, transcript,
    # screen data, device IDs, or waveform samples are stored here.
    observed_audio_frames: int = 0
    max_input_rms: int = 0
    modulated_windows: int = 0

    def _observe_acoustic(self, now: float, rms: int) -> None:
        self.observed_audio_frames += 1
        self.max_input_rms = max(self.max_input_rms, rms)
        if rms < MIN_AUDIBLE_RMS:
            self.acoustic_levels.clear()
            return
        self.acoustic_levels.append(rms)
        if len(self.acoustic_levels) > 6:
            self.acoustic_levels.pop(0)
        # One slammed door / a single motor-on transient can create a
        # large max/min ratio without being a spoken phrase. Require at
        # least THREE separate adjacent energy changes in recent frames.
        # Speech has a syllabic envelope; constant fan/hiss normally does not.
        changes = sum(
            1 for before, after in zip(
                self.acoustic_levels, self.acoustic_levels[1:])
            if max(before, after) / max(1, min(before, after))
            >= MIN_ACOUSTIC_MODULATION
        )
        if changes >= 3:
            self.modulated_windows += 1
            self.acoustic_evidence = True
            self.last_acoustic_at = now

    def deadline(self, now: float) -> str | None:
        """Wall-clock limit also usable when the audio callback stops firing."""
        if self.timed_out:
            return None
        elapsed = now - self.started_at
        action = None
        if elapsed >= MAX_GUI_RECORD_SECONDS:
            if self.heard_speech or self.possible_speech:
                action = "submit"
            else:
                action = "verify" if self.acoustic_evidence else "discard"
        elif (self.heard_speech and self.last_voiced_at is not None and
              now - self.last_voiced_at >= SILENCE_STOP_SECONDS):
            action = "submit"
        elif (self.possible_speech and self.last_possible_at is not None and
              now - self.last_possible_at >= SILENCE_STOP_SECONDS):
            action = "submit"
        elif (not self.heard_speech and not self.possible_speech and
              self.acoustic_evidence and self.last_acoustic_at is not None and
              now - self.last_acoustic_at >= SILENCE_STOP_SECONDS):
            # C6.7.3: a short, FFT-rejected utterance must finish after its
            # last observed modulation + silence, not wait until 8 seconds.
            # This is only an acoustic cue: send to Whisper with mandatory
            # F8 review, never directly to the assistant or tools.
            action = "verify"
        elif not self.heard_speech and not self.possible_speech and (
            elapsed >= NO_SPEECH_TIMEOUT_SECONDS
        ):
            # Never let the 8-second *no speech* timer cut off an audibly
            # evolving sentence merely because the FFT/VAD is too strict.
            # After 3 seconds without acoustic variation, finish and let the
            # existing Whisper VAD verify uncertain audio. Constant ambient
            # hum / pure silence with no such evidence still discards.
            if (self.acoustic_evidence and self.last_acoustic_at is not None
                    and now - self.last_acoustic_at < SILENCE_STOP_SECONDS):
                return None
            action = "verify" if self.acoustic_evidence else "discard"
        if action is not None:
            self.timed_out = True
        return action

    def observe(self, now: float, rms: int, *,
                voiced: bool | None = None) -> str | None:
        """Apply timing. Optional voiced is supplied by spectral noise gate.

        The original rms-only form stays available for deterministic legacy
        policy tests; VoiceEngine now calls observe_pcm() in production.
        """
        expiry = self.deadline(now)
        if expiry is not None or self.timed_out:
            return expiry
        loud = rms >= SPEECH_RMS_THRESHOLD if voiced is None else voiced
        if loud:
            if self.loud_since is None:
                self.loud_since = now
            if now - self.loud_since >= MIN_SPEECH_SECONDS:
                self.heard_speech = True
                self.last_voiced_at = now
        else:
            self.loud_since = None

        return self.deadline(now)

    def observe_pcm(self, now: float, pcm: bytes) -> str | None:
        """Require near-field, speech-like *changes*, not raw noise volume.

        The initial profile adapts to a noisy room. Later, a candidate must
        exceed that profile and have voiced spectral content with natural
        temporal variation. Constant hum, road rumble and broadband hiss
        should not continually reset the 3-second silence timer.
        """
        if self.timed_out:
            return None
        # Even malformed/empty buffers still advance wall-clock deadlines.
        rms, band, flatness = pcm_speech_features(pcm)
        self._observe_acoustic(now, rms)
        if self.noise_floor is None:
            # Never seed the noise floor with the full loudness of the very
            # first voice frame. The owner can start speaking immediately,
            # and a high AGC-scaled initial sample is not evidence of noise.
            # Later calibration frames adapt to sustained room noise.
            self.noise_floor = float(max(80, min(rms, 800)))
        if now - self.started_at < NOISE_CALIBRATION_SECONDS:
            # Learn rising background slowly, to avoid calibrating away an
            # utterance that begins in the first half-second.
            gain = 0.09 if rms > self.noise_floor else 0.28
            self.noise_floor = (1 - gain) * self.noise_floor + gain * rms
            return self.observe(now, rms, voiced=False)

        threshold = max(SPEECH_RMS_THRESHOLD,
                        self.noise_floor * MIN_DYNAMIC_SNR)
        # Track *plausible* speech before applying the stricter strong gate.
        # The initial 0.48s may contain the owner's own voice (AGC + headset
        # microphones), so do not require the later signal to be 1.85x that
        # already-high reference. Constant fan and vehicle rumble still fail
        # the frequency + recent-modulation combination.
        candidate = (rms >= max(MIN_POSSIBLE_SPEECH_RMS,
                                self.noise_floor * 0.75) and
                     band >= POSSIBLE_SPEECH_BAND_RATIO and
                     flatness <= POSSIBLE_SPEECH_FLATNESS)
        voiced = False
        if candidate:
            if self.candidate_since is None:
                self.candidate_since = now
                self.recent_candidates.clear()
            self.recent_candidates.append((rms, band))
            if len(self.recent_candidates) > 6:
                self.recent_candidates.pop(0)
            values = [v for v, _ in self.recent_candidates]
            bands = [b for _, b in self.recent_candidates]
            modulated = (max(values) / max(1, min(values)) >=
                         MIN_ENERGY_VARIATION or
                         max(bands) - min(bands) >= MIN_SPECTRAL_VARIATION)
            has_phrase_shape = (now - self.candidate_since >=
                                MIN_CANDIDATE_SECONDS and modulated)
            if has_phrase_shape:
                self.possible_speech = True
                self.last_possible_at = now
                # Strong speech follows the normal 3-second after-last-word
                # timer. A very clear, modulated speech spectrum counts even
                # with AGC compression that levels the ambient energy.
                voiced = (rms >= threshold and
                          band >= MIN_SPEECH_BAND_RATIO and
                          flatness <= MAX_SPECTRAL_FLATNESS) or (
                          band >= 0.60 and flatness <= 0.74)
            if not has_phrase_shape and now - self.candidate_since > 0.7:
                # Continually loud, non-varying motor noise must not keep
                # updating either the strong or possible speech timestamp.
                self.noise_floor = 0.985 * self.noise_floor + 0.015 * rms
        else:
            self.candidate_since = None
            self.recent_candidates.clear()
            alpha = 0.06 if rms <= self.noise_floor else 0.02
            self.noise_floor = max(
                80.0, (1 - alpha) * self.noise_floor + alpha * rms)
        return self.observe(now, rms, voiced=voiced)
