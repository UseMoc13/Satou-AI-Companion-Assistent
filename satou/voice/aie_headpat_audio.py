"""AIE-02D: fixed local reaction phrases, never a conversation or tool."""
from __future__ import annotations

import json
import re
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
_SPEED = {"warning-0": .94, "warning-1": .97, "warning-2": 1.055,
          "reject-0": 1.04, "reject-1": 1.07, "reject-2": 1.05, "reject-3": .94}

def reaction_settings(cue, settings):
    import math
    if (type(cue) is not str or cue not in _SPEED
            or getattr(settings, "character_id", None) != "capri"
            or getattr(settings, "tts_backend", None) != "supertonic"
            or getattr(settings, "capri_emotional_voice_mode", "subtle") not in ("subtle", "expressive")):
        return settings
    speed = getattr(settings, "supertonic_speed", 1.05)
    if type(speed) not in (int, float) or not math.isfinite(speed) or not .7 <= speed <= 1.5:
        return settings
    from satou.voice.runtime_style import voice_settings
    return voice_settings(settings, None, supertonic_speed=round(max(.7, min(1.5, speed * _SPEED[cue])), 4))

def cache_path(cue, settings, *, root=None):
    if type(cue) is not str or cue not in PHRASES:
        return None
    from satou.voice.confirmation_cache import cache_path_for
    from satou.voice.runtime_style import preset_for
    if root is None:
        from satou.settings import ROOT
        root = ROOT / "workspace" / "audio_cache" / "headpat" / "capri" / "v2"
    effective = reaction_settings(cue, settings)
    return cache_path_for(PHRASES[cue], effective, preset_for(effective, "supertonic"), root=Path(root))

def speak_reaction(cue, settings, cancel, on_speaking=None):
    if cancel.is_set() or not mode_allows(read_mode(), cue):
        return False
    path = cache_path(cue, settings)
    if path is None:
        return False
    from satou.voice.audio_cache_store import valid_wav
    from satou.voice.tts import speak
    print("[AIE-AUDIO] headpat cache=" + ("HIT" if valid_wav(path) else "MISS"))
    if cancel.is_set() or not mode_allows(read_mode(), cue):
        return False
    speak(PHRASES[cue], reaction_settings(cue, settings), cancel, on_speaking=on_speaking, cache_path=path)
    return True
