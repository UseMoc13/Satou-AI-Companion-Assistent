"""AIE-02D: fixed local reaction phrases, never a conversation or tool."""
from __future__ import annotations

import json
import re
import wave
from pathlib import Path

PHRASES = {
    "warning-0": "Hei! Pelan-pelan, dong.",
    "warning-1": "Sudah hampir cukup.",
    "warning-2": "Hah, belum bosan juga?",
    "reject-0": "Tidak, nanti lagi!",
    "reject-1": "Sudah cukup!",
    "reject-2": "Hei, berhenti dulu!",
    "reject-3": "Aku istirahat dulu.",
}
_ID = re.compile(r"pat-[a-f0-9]{32}")

def valid_id(value):
    return type(value) is str and _ID.fullmatch(value) is not None

def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate")
        result[key] = value
    return result

def validate_packet(line):
    if type(line) is not str or len(line) > 512:
        return None
    try:
        data = json.loads(line, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return None
    if (type(data) is not dict or set(data) != {"version", "type", "request_id", "payload"}
            or type(data["version"]) is not int or data["version"] != 1
            or data["type"] != "avatar.headpat.voice"
            or not valid_id(data["request_id"])
            or type(data["payload"]) is not dict or set(data["payload"]) != {"cue"}):
        return None
    cue = data["payload"]["cue"]
    if type(cue) is not str or cue not in PHRASES:
        return None
    return data["request_id"], cue

def mode_allows(mode, cue):
    return (type(cue) is str and cue in PHRASES and
            (mode == "all" or (mode == "reject" and cue.startswith("reject-"))))

def read_mode(root=None):
    if root is None:
        from satou.settings import ROOT
        root = ROOT
    path = Path(root) / "workspace" / "avatar" / "capri-headpat-voice-v1.txt"
    try:
        # Fail closed on links and Windows reparse points.
        import stat
        for parent in (path, *path.parents):
            info = parent.lstat()
            if parent.is_symlink() or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024):
                return "off"
        with path.open("rb") as stream:
            data = stream.read(7)
        return {b"all": "all", b"reject": "reject"}.get(data, "off")
    except (OSError, ValueError):
        return "off"

# The local Supertonic backend supports speed, not independent emotional
# conditioning. Relative timing varies per cue; never mutate main settings.
_SPEED = {"warning-0": .94, "warning-1": .97, "warning-2": .94,
          "reject-0": 1.04, "reject-1": .94, "reject-2": 1.05, "reject-3": .94}

def reaction_settings(cue, settings):
    import math
    if (type(cue) is not str or cue not in _SPEED
            or getattr(settings, "character_id", None) != "capri"
            or getattr(settings, "tts_backend", None) != "supertonic"):
        return settings
    # Only these seven local reactions get a padded final waveform. The
    # user's main TTS settings and C5.3 experiment remain unchanged.
    overrides = {"headpat_tail_pad_ms": 250}
    speed = getattr(settings, "supertonic_speed", 1.05)
    if (getattr(settings, "capri_emotional_voice_mode", "subtle") in ("subtle", "expressive")
            and type(speed) in (int, float) and math.isfinite(speed) and .7 <= speed <= 1.5):
        overrides["supertonic_speed"] = round(max(.7, min(1.5, speed * _SPEED[cue])), 4)
    if (cue in ("reject-1", "warning-2") and getattr(settings, "supertonic_steps", 8) == 6
            and getattr(settings, "capri_supertonic_step_experiment", "off") == "off"):
        # The warning-2 owner log shows a full-length cached playback with
        # cancelled=False. Use a higher quality synthesis for this cue only.
        overrides["supertonic_steps"] = 8 if cue == "warning-2" else 7
    from satou.voice.runtime_style import voice_settings
    return voice_settings(settings, None, **overrides)

def phrase_for(cue, *, bank=None):
    from satou.voice.dialogue_bank import phrase
    return phrase("headpat." + cue, PHRASES[cue], bank=bank)


def cache_path(cue, settings, *, root=None, spoken=None):
    if type(cue) is not str or cue not in PHRASES:
        return None
    from satou.voice.confirmation_cache import cache_path_for
    from satou.voice.runtime_style import preset_for, voice_settings
    from satou.voice.supertonic_step_experiment_c53 import select_supertonic_steps
    if root is None:
        from satou.settings import ROOT
        # Invalidate only the reported bad warning; retain accepted V3 WAVs.
        root = ROOT / "workspace" / "audio_cache" / "headpat" / "capri" / (
            "v4" if cue == "warning-2" else "v3")
    effective = reaction_settings(cue, settings)
    try:
        # Hash the real worker step count, including a valid C5.3 experiment.
        actual_steps = select_supertonic_steps(effective)
    except ValueError:
        return None
    key_settings = voice_settings(effective, None, supertonic_steps=actual_steps)
    return cache_path_for(phrase_for(cue) if spoken is None else spoken,
                          key_settings, preset_for(effective, "supertonic"), root=Path(root))

def speak_reaction(cue, settings, cancel, on_speaking=None):
    if cancel.is_set() or not mode_allows(read_mode(), cue):
        return False
    spoken = phrase_for(cue)
    path = cache_path(cue, settings, spoken=spoken)
    if path is None:
        return False
    from satou.voice.audio_cache_store import valid_wav
    from satou.voice.tts import speak
    print("[AIE-AUDIO] headpat cache=" + ("HIT" if valid_wav(path) else "MISS") + " cue=" + cue)
    if cancel.is_set() or not mode_allows(read_mode(), cue):
        return False
    import time
    started = time.monotonic()
    speak(spoken, reaction_settings(cue, settings), cancel, on_speaking=on_speaking, cache_path=path)
    duration = "unknown"
    tail = "unknown"
    if valid_wav(path):
        try:
            from satou.voice.supertonic_silence import wav_edge_metrics
            metrics = wav_edge_metrics(path)
            duration = str(metrics["duration_ms"])
            tail = str(metrics["tail_ms"])
        except (OSError, ValueError, EOFError, wave.Error):
            pass
    print(f"[AIE-AUDIO] cue={cue} cancelled={cancel.is_set()} elapsed_ms={round((time.monotonic()-started)*1000)} wav_ms={duration} tail_ms={tail}")
    return not cancel.is_set()
