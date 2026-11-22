"""Local per-character Voice Studio presets (no executable paths in JSON)."""
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import tempfile
from satou.core.characters import character_profile
from satou.voice.voice_layers import Layer, VoiceLayers


@dataclass(frozen=True)
class StudioProfile:
    enabled: bool = False
    main_pitch: float = 0.
    speed: int = 100
    pitch1: float = 2.
    pitch2: float = -2.5
    delay1: int = 25
    delay2: int = 25
    gain1: float = .4
    gain2: float = .4
    engine: str = "native"
    robot: int = 0
    glitch: int = 0
    supertonic_voice: str = "inherit"
    kokoro_speaker: int = -1
    pitch3: float = .5
    pitch4: float = -.5
    delay3: int = 12
    delay4: int = 40
    gain3: float = 0.
    gain4: float = 0.
    warmth_db: float = 0.
    brightness_db: float = 0.
    output_db: float = 0.

    def layers(self):
        return VoiceLayers(self.enabled, Layer(self.pitch1, self.delay1, self.gain1),
                           Layer(self.pitch2, self.delay2, self.gain2), self.engine,
                           (Layer(self.pitch3, self.delay3, self.gain3),
                            Layer(self.pitch4, self.delay4, self.gain4)))

    def validate(self):
        if type(self.enabled) is not bool or self.engine not in {"native", "rubberband", "builtin"}:
            raise ValueError("Invalid preset")
        if type(self.speed) is not int or not 70 <= self.speed <= 150:
            raise ValueError("Speed: 70..150")
        if type(self.main_pitch) not in (int, float) or not math.isfinite(self.main_pitch) or not -6 <= self.main_pitch <= 6:
            raise ValueError("Main pitch: -6..6")
        for value in (self.pitch1, self.pitch2, self.pitch3, self.pitch4,
                      self.gain1, self.gain2, self.gain3, self.gain4):
            if type(value) not in (int, float):
                raise ValueError("Invalid layer number")
        for amount in (self.robot, self.glitch):
            if type(amount) is not int or not 0 <= amount <= 100:
                raise ValueError("Effects must be 0..100")
        if self.supertonic_voice not in {"inherit", "F1", "F2", "F3", "F4", "F5"}:
            raise ValueError("Unknown Supertonic voice")
        if type(self.kokoro_speaker) is not int or self.kokoro_speaker not in {-1, 53, 2, 6, 21}:
            raise ValueError("Unknown Capri speaker")
        for db in (self.warmth_db, self.brightness_db, self.output_db):
            if type(db) not in (int, float) or not math.isfinite(db) or not -6 <= db <= 6:
                raise ValueError("Tone and output: -6..6 dB")
        self.layers().validate()
        return self


def defaults(kind="capri"):
    if kind == "capri":
        return StudioProfile()
    if kind == "soft":
        return StudioProfile(True, pitch1=.5, pitch2=-.5, delay1=10, delay2=20,
                             gain1=.15, gain2=.15)
    if kind == "natural":
        return StudioProfile(True, pitch1=.5, pitch2=-.5, delay1=12, delay2=22,
                             gain1=.12, gain2=.12, warmth_db=1.5, brightness_db=1.)
    if kind == "four_layers":
        return StudioProfile(True, pitch1=1., pitch2=-1., delay1=15, delay2=25,
                             gain1=.15, gain2=.15, pitch3=.5, pitch4=-.5,
                             delay3=35, delay4=45, gain3=.08, gain4=.08,
                             brightness_db=1.)
    raise ValueError("Unknown preset")


def load_profile(path, character):
    character_profile(character)
    path = Path(path)
    if not path.exists():
        return defaults()
    if path.stat().st_size > 16384:
        raise ValueError("Voice preset file too large")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("characters"), dict):
        raise ValueError("Invalid voice preset file")
    values = data["characters"].get(character)
    if values is None:
        return defaults()
    if not isinstance(values, dict):
        raise ValueError("Invalid character preset")
    try:
        return StudioProfile(**values).validate()
    except TypeError as exc:
        raise ValueError("Invalid character preset fields") from exc


def save_profile(path, character, profile):
    character_profile(character)
    profile.validate()
    path = Path(path)
    # Revalidate the other profile, never carry arbitrary extra JSON forward.
    entries = {name: asdict(load_profile(path, name)) for name in ("satou", "capri")}
    entries[character] = asdict(profile)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".voice-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"schema": 1, "characters": entries}, f, indent=2)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)
