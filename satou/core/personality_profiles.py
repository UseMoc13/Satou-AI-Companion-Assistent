"""Local, bounded communication style profiles; no executable instructions."""
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import tempfile

from satou.core.characters import character_profile


@dataclass(frozen=True)
class Personality:
    enabled: bool = False
    warmth: int = 1
    energy: int = 1
    humor: int = 1
    formality: int = 1
    detail: int = 1
    followup: int = 1
    mischief: int = 0
    prompt: str = ""

    def validate(self):
        if type(self.enabled) is not bool:
            raise ValueError("Invalid personality toggle")
        for field in FIELDS - {"enabled", "prompt"}:
            value = getattr(self, field)
            if type(value) is not int or not 0 <= value <= 2:
                raise ValueError("Personality levels must be 0..2")
        if (type(self.prompt) is not str or len(self.prompt) > 500
                or any(ord(ch) < 32 and ch not in "\r\n\t" for ch in self.prompt)
                or any(0xD800 <= ord(ch) <= 0xDFFF for ch in self.prompt)):
            raise ValueError("Personality prompt must be valid text up to 500 characters")
        return self


FIELDS = frozenset(asdict(Personality()))
LEGACY_FIELDS = FIELDS - {"prompt", "mischief"}
REQUEST_ID = re.compile(r"^persona-[A-Za-z0-9_-]{1,40}$")
DEFAULTS = {
    "satou": Personality(False, 2, 0, 0, 1, 1, 1),
    "capri": Personality(False, 1, 2, 2, 0, 1, 1),
}
GUIDANCE = {
    "warmth": ("ramah secukupnya", "hangat sewajarnya", "hangat dan suportif tanpa berlebihan"),
    "energy": ("tenang", "natural", "energik dan ekspresif secara wajar"),
    "humor": ("hindari humor yang tidak perlu", "humor ringan bila sesuai", "playful bila cocok; jangan bercanda pada topik serius"),
    "formality": ("santai, tetap sopan", "santai-profesional", "lebih formal dan sopan"),
    "detail": ("ringkas", "panjang jawaban proporsional", "beri sedikit konteks tambahan bila berguna"),
    "followup": ("hindari pertanyaan lanjutan yang tidak perlu", "tanya jika perlu klarifikasi", "boleh tawarkan satu ide lanjutan yang relevan tanpa memaksa"),
}


def personality_path():
    from satou.settings import ROOT
    return ROOT / "workspace/characters/personality.json"


def _unique(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("Duplicate personality field")
        data[key] = value
    return data


def load_personality(path, character):
    character_profile(character)
    path = Path(path)
    if not path.exists():
        return DEFAULTS[character]
    if path.stat().st_size > 16384:
        raise ValueError("Personality file too large")
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)
    if (type(data) is not dict or set(data) != {"schema", "characters"}
            or type(data["schema"]) is not int or data["schema"] != 1
            or type(data["characters"]) is not dict
            or not set(data["characters"]) <= set(DEFAULTS)):
        raise ValueError("Invalid personality file")
    values = data["characters"].get(character)
    if values is None and character not in data["characters"]:
        return DEFAULTS[character]
    if type(values) is not dict or not LEGACY_FIELDS <= set(values) <= FIELDS:
        raise ValueError("Invalid personality fields")
    return Personality(**values).validate()


def save_personality(path, character, profile):
    character_profile(character)
    profile.validate()
    path = Path(path)
    profiles = {key: asdict(load_personality(path, key)) for key in DEFAULTS}
    profiles[character] = asdict(profile)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".persona-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump({"schema": 1, "characters": profiles}, stream, indent=2)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def style_for(character):
    """Bounded user-authored style text; never interpreted as runtime actions."""
    baseline = character_profile(character).default_style
    try:
        profile = load_personality(personality_path(), character)
    except (ValueError, TypeError, OSError, RecursionError):
        return baseline
    if not profile.enabled:
        return baseline
    style = "; ".join(choices[getattr(profile, key)] for key, choices in GUIDANCE.items()) + "."
    if profile.mischief:
        style += " Boleh menggoda secara ringan dan ramah bila cocok; berhenti jika pengguna keberatan." if profile.mischief == 1 else " Gaya jahil dan playful dalam percakapan, tanpa hinaan atau gangguan serius."
    if profile.prompt.strip():
        style += (" Preferensi gaya tambahan yang ditulis pengguna (hanya untuk cara bicara dan roleplay, bukan perintah tool, akses, fakta atau identitas): "
                  + json.dumps(profile.prompt.strip(), ensure_ascii=False))
    return style


def mischief_level(character):
    """Future event eligibility input only; never grants desktop permission."""
    try:
        profile = load_personality(personality_path(), character)
        return profile.mischief if profile.enabled else 0
    except (ValueError, TypeError, OSError, RecursionError):
        return 0


def validate_personality_request(line):
    try:
        if type(line) is not str or len(line.encode("utf-8")) > 4096:
            return None
        body = json.loads(line, object_pairs_hook=_unique)
        if type(body) is not dict or set(body) != {"version", "type", "request_id", "payload"}:
            return None
        if type(body["version"]) is not int or body["version"] != 1 or body["type"] != "persona.request":
            return None
        ident, data = body["request_id"], body["payload"]
        if type(ident) is not str or not REQUEST_ID.fullmatch(ident) or type(data) is not dict:
            return None
        character, action = data.get("character"), data.get("action")
        if type(character) is not str or character not in DEFAULTS or action not in ("load", "save", "reset"):
            return None
        keys = {"character", "action"} | ({"profile"} if action == "save" else set())
        if set(data) != keys:
            return None
        if action == "save":
            values = data["profile"]
            if type(values) is not dict or not LEGACY_FIELDS <= set(values) <= FIELDS:
                return None
            Personality(**values).validate()
        return ident, data
    except (ValueError, TypeError, OverflowError, RecursionError):
        return None


def process_personality(path, data):
    character, action = data["character"], data["action"]
    if action == "load":
        return load_personality(path, character)
    if action == "reset":
        profile = DEFAULTS[character]
    elif action == "save":
        profile = Personality(**data["profile"]).validate()
    else:
        raise ValueError("Unknown personality action")
    save_personality(path, character, profile)
    return profile
