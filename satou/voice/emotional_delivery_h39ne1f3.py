"""H39-NE1F.3: bounded, offline, per-turn Supertonic delivery for Capri.

Supertonic's actual ONNX worker supports speech speed but no emotional
conditioning or independent pitch contour input. This policy only varies
its supported speed parameter subtly; it does NOT claim controllable joy,
sadness, emotion embeddings or human-like expressive intonation.

No LLM/HTTP/audio inspection, speech rewriting, persistence or tools.
Only the explicit user's latest accepted utterance is read locally.
"""
from __future__ import annotations

import math
import re

# Narrow Indonesian social cues, not a sentiment model. Private text is never
# logged, serialized into a prompt, or stored. Long/quoted/code text is inert.
_GENTLE = re.compile(
    r"\b(?:sedih|kecewa|cemas|takut|capek|lelah|stres|stress|"
    r"khawatir|kesepian|menangis|nangis|tertekan|marah|"
    r"lagi\s+down)\b", re.I)
_BRIGHT = re.compile(
    r"\b(?:berhasil|akhirnya\s+bisa|hore|yeay|yay|mantap|"
    r"senang|seneng|seru|keren|selesai|beres|sip|asik)\b", re.I)
_PLAYFUL = re.compile(
    r"\b(?:bosan|bosen|gabut|tebak.tebakan|bercanda|"
    r"bercanda|lucu|lawak|main\s+game|iseng)\b", re.I)
_REFLECTIVE = re.compile(
    r"\b(?:menurutku|menurut\s+(?:saya|aku)|sepertinya|"
    r"kayaknya|bagaimana|mengapa|kenapa|jelaskan|evaluasi|"
    r"analisis|pertimbangkan|risiko|perbandingan)\b", re.I)
_GREETING = re.compile(r"^(?:halo|hai|hei|pagi|malam|siang)[!?. ]*$", re.I)

# Explicit negation or hypothetical emotion is not a reliable user mood.
_NEGATED = re.compile(
    r"\b(?:tidak|gak|ga|nggak|ngga|belum|bukan|enggak)\s+"
    r"(?:(?:lagi|begitu|terlalu|merasa)\s+)?"
    r"(?:sedih|cemas|takut|capek|lelah|marah|senang|seneng|seru|"
    r"berhasil|bosan|bosen|gabut|lucu|asik)\b", re.I)
_HYPOTHETICAL = re.compile(
    r"^(?:kalau|misalnya|contoh|andaikan|bayangkan|seandainya)\b", re.I)
_REPORTED = re.compile(
    r"\b(?:dia|mereka|temanku|teman\s+saya|orang\s+lain|karakter)\s+"
    r"(?:(?:lagi|sedang|merasa)\s+)?"
    r"(?:sedih|senang|cemas|marah|bosan|berhasil|capek)\b", re.I)
_QUOTED = re.compile(r'["“][^"”]{1,200}["”]|\x60[^\x60]{1,200}\x60')
_MEANING = re.compile(r"^(?:apa arti|apa itu|apa makna|definisi)\b", re.I)

# True shape of Supertonic's available speed range is 0.7..1.5.
# These relative changes are small so a known voice identity is preserved.
_RATIOS = {
    "subtle": {"gentle": .97, "bright": 1.03,
               "playful": 1.025, "reflective": .985, "neutral": 1.},
    "expressive": {"gentle": .94, "bright": 1.07,
                   "playful": 1.055, "reflective": .965, "neutral": 1.},
}


def delivery_cue(user_text: str) -> str:
    """Minimal fixed social cue or neutral. Not a mental-health inference."""
    if type(user_text) is not str or not 1 <= len(user_text) <= 240:
        return "neutral"
    t = user_text.strip()
    if (not t or "\n" in t or "\r" in t or
            t.startswith(("/", "!", ">", "\"", "'", "`", "{", "["))):
        return "neutral"
    # Never turn a negated/hypothetical mood into an upbeat or soothing voice
    # based solely on keyword presence. Neutral is the safe fallback.
    if (_NEGATED.search(t) or _HYPOTHETICAL.match(t) or _REPORTED.search(t)
            or _QUOTED.search(t) or _MEANING.match(t)):
        return "neutral"
    # Supportive framing has priority over celebration.
    if _GENTLE.search(t):
        return "gentle"
    if _BRIGHT.search(t):
        return "bright"
    if _PLAYFUL.search(t) or _GREETING.fullmatch(t):
        return "playful"
    if _REFLECTIVE.search(t):
        return "reflective"
    return "neutral"


def delivery_plan(settings, user_text: str):
    """Return (read-only settings overlay, fixed cue), no state mutation.

    The opt-out is checked before any text processing. Only a managed Capri
    Supertonic voice gets an override. Invalid mode is fail-closed to OFF.
    """
    if (getattr(settings, "character_id", None) != "capri"
            or getattr(settings, "tts_backend", None) != "supertonic"):
        return settings, "off"
    mode = getattr(settings, "capri_emotional_voice_mode", "subtle")
    if type(mode) is not str or mode not in _RATIOS:
        return settings, "off"
    base = getattr(settings, "supertonic_speed", 1.05)
    if (type(base) not in (float, int) or not math.isfinite(base)
            or not .7 <= base <= 1.5):
        return settings, "off"
    cue = delivery_cue(user_text)
    factor = _RATIOS[mode][cue]
    if factor == 1:
        return settings, cue
    # Never exceed backend's actual allowable parameter range or replace the
    # user's chosen voice, custom preset, pitch, audio layers or volume.
    speed = round(max(.7, min(1.5, float(base) * factor)), 4)
    if speed == base:
        return settings, cue
    from satou.voice.runtime_style import voice_settings
    return voice_settings(settings, None, supertonic_speed=speed), cue
