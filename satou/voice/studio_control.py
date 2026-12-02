"""Managed desktop Voice Studio requests; no file paths, tools or user text."""
from dataclasses import asdict, replace
import json
import re

from satou.voice.studio_profiles import StudioProfile, load_profile, save_profile

REQUEST_ID = re.compile(r"^studio-[A-Za-z0-9_-]{1,40}$")
FIELDS = frozenset(asdict(StudioProfile())) - {"kokoro_speaker"}
ACTIONS = frozenset({"load", "save", "preview"})
CHARACTERS = frozenset({"satou", "capri"})


def validate_studio_request(line):
    if type(line) is not str or len(line.encode("utf-8")) > 1800:
        return None
    try:
        body = json.loads(line)
        if type(body) is not dict or set(body) != {"version", "type", "request_id", "payload"}:
            return None
        if type(body["version"]) is not int or body["version"] != 1 or body["type"] != "studio.request":
            return None
        ident, p = body["request_id"], body["payload"]
        if type(ident) is not str or not REQUEST_ID.fullmatch(ident) or type(p) is not dict:
            return None
        action, character = p.get("action"), p.get("character")
        from satou.voice.audio_bank_manager import ACTIONS as BANK_ACTIONS, valid_payload
        if type(action) is str and action in BANK_ACTIONS:
            return (ident, p) if valid_payload(p) else None
        if type(action) is not str or action not in ACTIONS or type(character) is not str or character not in CHARACTERS:
            return None
        keys = {"action", "character"} | ({"preset"} if action != "load" else set())
        if action == "preview":
            keys |= {"language", "dry"}
        if set(p) != keys:
            return None
        if action != "load":
            values = p["preset"]
            if type(values) is not dict or set(values) != FIELDS:
                return None
            # Explicit schema (including integer delays) before calling DSP.
            for key in ("delay1", "delay2", "delay3", "delay4"):
                if type(values[key]) is not int:
                    return None
            StudioProfile(**values).validate()
        if action == "preview" and (p["language"] not in ("id", "en") or type(p["dry"]) is not bool):
            return None
        return ident, p
    except (ValueError, TypeError, OverflowError):
        return None


def studio_path():
    from satou.settings import ROOT
    return ROOT / "workspace/voice/studio-presets.json"


def public_profile(profile):
    return {k: v for k, v in asdict(profile).items() if k in FIELDS}


def process_preset(path, payload):
    """Preserve hidden legacy metadata and other character's saved preset."""
    old = load_profile(path, payload["character"])
    if payload["action"] == "load":
        return old
    profile = replace(old, **payload["preset"]).validate()
    if payload["action"] == "save":
        save_profile(path, payload["character"], profile)
    return profile


def preview_voice(settings, character, language, dry, profile, cancel, on_speaking):
    """Reuse existing Supertonic worker and DSP, never call the LLM or log a turn."""
    from satou.voice.runtime_style import voice_settings, styled_player
    from satou.voice.supertonic_backend import speak_supertonic
    from satou.voice.tts import _play_file
    if cancel.is_set():
        return False
    if dry:
        profile = replace(profile, enabled=False, main_pitch=0, speed=100,
                          warmth_db=0, brightness_db=0, output_db=0, robot=0, glitch=0)
    config = voice_settings(settings, profile, supertonic_language=language)
    name = character.title()
    sample = (f"Halo, aku {name}. Senang bisa menemanimu hari ini." if language == "id"
              else f"Hello, I'm {name}. I'm happy to keep you company today.")
    played = False

    def started():
        nonlocal played
        played = True
        on_speaking()

    speak_supertonic(sample, config, cancel, on_speaking=started,
                     player=styled_player(config, "supertonic", _play_file, preset=profile))
    return played and not cancel.is_set()
