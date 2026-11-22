"""S13-D2D3A: keep ambiguous CURRENT activity replies free of stale project names.

Legacy and curated memory may describe older projects. An unnamed recent
activity must not be silently identified with an older named project just
because both messages contain 'proyek', 'kuliah' or 'Laravel'. This module
does not infer preferences, confirm facts, save memory or query a model.
"""
from __future__ import annotations
import re

from satou.memory.memory_consent import no_memory_requested

_SELF = re.compile(r"\b(?:aku|saya|gue|gw)\b", re.I)
_CURRENT = re.compile(
    r"\b(?:sedang|lagi|masih|sekarang|saat\s+ini|"
    r"baru\s+(?:mulai|ngerjain|mengerjakan)|sudah|udah|"
    r"sibuk|mengerjakan|ngerjain|kerjain|memperbaiki|mengembangkan)\b", re.I
)
_ACTIVITY = re.compile(
    r"\b(?:(?:proyek|projek|project)(?:ku|nya)?|"
    r"(?:tugas\s+kuliah|tugas\s+kampus|skripsi)|"
    r"(?:sibuk|kesibukan|banyak\s+kerjaan))\b", re.I
)
_NOT_CURRENT = re.compile(
    r"\b(?:dulu|kemarin|sebelumnya|pernah|misalnya|contohnya|"
    r"andaikan|katanya|suka)\b", re.I
)
_QUESTION = re.compile(
    r"^\s*(?:apa(?:kah)?|siapa|kapan|bagaimana|gimana|kenapa|"
    r"mengapa|berapa|di\s+mana|tolong|bantu|jelaskan|"
    r"what|why|how|who|where)\b", re.I
)
_REFERS_TO_OLDER = re.compile(
    r"\b(?:proyek|projek|project)(?:ku|nya)?\s+"
    r"(?:tadi|sebelumnya|yang\s+(?:kita|kamu)\s+(?:bahas|ingat)|"
    r"lama|itu)\b", re.I
)
_EXPLICIT_PROJECT_NAME = re.compile(
    r"\b(?:proyek|projek|project)(?:ku|nya)?\s+"
    r"(?:(?:yang\s+)?(?:bernama|berjudul|namanya|judulnya|disebut)\s+)?"
    r"([A-Z][A-Za-z0-9_-]{2,})\b"
)
_TECH_OR_GENERIC = frozenset("""
python laravel java javascript typescript sql php html css react vue angular
nextjs node nodejs django flask fastapi spring flutter android ios postgres
postgresql mysql sqlite mongodb docker github gitlab git aws api ai ui ux
web desktop backend frontend aplikasi app tugas kuliah kampus studi baru ini
itu tersebut tadi untuk dengan dari yang pada masih sedang
""".split())

CURRENT_ACTIVITY_GUIDANCE = (
    "\nATURAN GROUNDING AKTIVITAS SAAT INI: Pesan pengguna saat ini "
    "menyebut kegiatan/proyek atau keadaan sibuk tanpa bukti identitas "
    "proyek spesifik. Aplikasi sengaja tidak menyertakan riwayat dan "
    "memori proyek lama pada giliran ini. Jangan menebak nama proyek "
    "seperti nama yang mungkin pernah dibahas; jangan menghubungkan "
    "proyek, kuliah dan pekerjaan yang berbeda sebagai satu proyek, "
    "atau mengklaim satu-satunya proyek. Gunakan HANYA pernyataan "
    "pengguna saat ini; tanggapi secara alami, singkat, dan relevan. "
    "Tidak perlu selalu bertanya. Jika benar-benar perlu tahu, "
    "tanyakan identitas proyek secara netral dan tidak memaksakan."
)


def _explicit_named_or_linked_project(text: str) -> bool:
    if _REFERS_TO_OLDER.search(text):
        return True
    for m in _EXPLICIT_PROJECT_NAME.finditer(text):
        if m.group(1).casefold() not in _TECH_OR_GENERIC:
            return True
    return False


def needs_current_activity_scope(prompt: str) -> bool:
    """True only for a direct, present-tense unnamed user activity statement.

    This restricts *reading* old context for a single model invocation.
    It does not turn off user's existing storage/retention preferences.
    """
    if (type(prompt) is not str or not 1 <= len(prompt) <= 400
            or no_memory_requested(prompt) or "?" in prompt
            or any(c in prompt for c in ('"', "'", "\n", "\r"))
            or _QUESTION.search(prompt)
            or not _SELF.search(prompt)
            or not _CURRENT.search(prompt)
            or not _ACTIVITY.search(prompt)
            or _NOT_CURRENT.search(prompt)
            or _explicit_named_or_linked_project(prompt)):
        return False
    return True
