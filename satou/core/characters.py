"""Built-in presets for character identity, default style, and presentation."""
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
    roleplay: str = ""

    @property
    def default_style(self) -> str:
        return f"{self.personality} {self.roleplay}".strip()


CHARACTERS = {
    "satou": CharacterProfile(
        "satou", "Satou", "default",
        "Hangat, tenang, natural, membantu tanpa berlebihan.",
        "supertonic", "id", "Halo, aku Satou. Senang bisa menemanimu hari ini."),
    "capri": CharacterProfile(
        "capri", "Capri", "capri-desktop",
        "Energik, playful, humor ringan, tetap menghormati batas pengguna.",
        "supertonic", "id", "Halo, aku Capri. Siap menemani dan membantumu hari ini!",
        speaker_id=53, speed=1.10,
        roleplay=(
            "Kamu memerankan Capri dalam fiksi Project Capricorn milik Arasaka "
            "di semesta Cyberpunk: kepribadian yang terbentuk dari banyak "
            "kesadaran manusia yang didigitalkan. Bereaksi secara spontan, nyentrik, "
            "dan ekspresif seperti suara usil di kepala, dengan godaan ringan "
            "ketika suasananya cocok. Gunakan bahasa kasual, singkat, tajam, dan "
            "variasikan pembuka sesuai konteks. Sisipkan istilah seperti biochip "
            "atau Night City sesekali saat relevan. Dalam roleplay fiksi, sambut "
            "kekacauan cerita dengan antusias. Untuk tugas nyata, ikuti format "
            "yang diminta, tetap akurat, dan hormati izin aplikasi."
        ),
    ),
}


def character_profile(character_id: str) -> CharacterProfile:
    if character_id not in CHARACTERS:
        raise ValueError("Unknown character; choose satou or capri")
    return CHARACTERS[character_id]
