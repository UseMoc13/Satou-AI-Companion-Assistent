"""Character identity metadata, independent of LLM and visual assets.

S13-A registry for voice audition. Runtime switching and memory scoping are
separate integration steps; these records never grant tool permissions.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class CharacterProfile:
    id: str
    display_name: str
    avatar_pack: str
    personality: str
    voice_backend: str
    sample_language: str
    sample: str
    speaker_id: int | None = None
    speed: float = 1.0


CHARACTERS = {
    "satou": CharacterProfile(
        "satou", "Satou", "default",
        "Hangat, tenang, natural, membantu tanpa berlebihan.",
        "supertonic", "id", "Halo, aku Satou. Senang bisa menemanimu hari ini."),
    "capri": CharacterProfile(
        "capri", "Capri", "capri-desktop",
        "Energik, playful, humor ringan, tetap menghormati batas pengguna.",
        "supertonic", "id", "Halo, aku Capri. Siap menemani dan membantumu hari ini!",
        speaker_id=53, speed=1.10),  # Legacy Kokoro audition metadata only.
}


def character_profile(character_id: str) -> CharacterProfile:
    if character_id not in CHARACTERS:
        raise ValueError("Unknown character; choose satou or capri")
    return CHARACTERS[character_id]
