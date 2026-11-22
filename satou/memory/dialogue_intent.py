"""S13-D2D3F.1: conservative local dialogue-intent gate.

Read-only, no model invocation and no storage. This is a pre-generation
policy, NOT response rewriting; it leaves streaming tokens untouched.
Only first-person, safe activity reports receive a response directive.
"""
from __future__ import annotations

import re

from satou.memory.natural_initiative import is_eligible_local_utterance
from satou.memory.topic_engagement import is_safe_activity_utterance
from satou.memory.activity_grounding import needs_current_activity_scope


_EXPLICIT_REQUEST = re.compile(
    r"\b(?:tolong|bantu(?:in)?|bantuan|bisa\s+(?:bantu|jelaskan|cek)|"
    r"mohon|buatkan|carikan|perbaiki|debug|atasi|solusi|saran|"
    r"bagaimana|gimana|kenapa|mengapa|apa\s+yang|apakah|"
    r"coba\s+(?:jelaskan|periksa)|help\s+me|please\s+help)\b",
    re.I,
)
_QUESTION = re.compile(r"[?？]")
_ACTIVITY = re.compile(
    r"\b(?:aku|saya|gue|gw)\b.{0,110}"
    r"\b(?:sedang|lagi|sekarang|masih|ngerjain|mengerjakan|"
    r"belajar|bermain|main|kuliah|kerja|bekerja|"
    r"mengembangkan|membuat|memperbaiki)\b",
    re.I,
)


def classify_dialogue_intent(prompt: str) -> str:
    """Conservative intent label: activity_update, explicit_request, or other.

    For ambiguous/multisentence input, return 'other'. Avoid potentially
    harmful false activity classifications and preserve standard Qwen routing.
    """
    if type(prompt) is not str or not 1 <= len(prompt) <= 280:
        return "other"
    if not is_safe_activity_utterance(prompt):
        return "other"
    if _QUESTION.search(prompt) or _EXPLICIT_REQUEST.search(prompt):
        return "explicit_request"
    if ("\n" in prompt or ";" in prompt or
            any(c in prompt for c in ('"', "'"))):
        return "other"
    if (bool(_ACTIVITY.search(prompt)) and
            (is_eligible_local_utterance(prompt) or
             needs_current_activity_scope(prompt))):
        return "activity_update"
    return "other"


def activity_response_policy(prompt: str) -> str:
    """Bounded instruction appended AFTER initiative hints, only for reports."""
    if classify_dialogue_intent(prompt) != "activity_update":
        return ""
    return (
        "\nKEBIJAKAN RESPONS AKTIVITAS (prioritas untuk pesan saat ini): "
        "Pengguna hanya MEMBERI KABAR, bukan meminta pertolongan. "
        "Tanggapi kabarnya dengan satu kalimat bahasa Indonesia yang wajar. "
        "JANGAN mengajukan pertanyaan, JANGAN menawarkan bantuan, ide, "
        "debugging, atau menyarankan fitur. Jangan mengasumsikan bahwa "
        "Python adalah bahasa favorit atau pengguna sedang kesulitan. "
        "Abaikan ajakan pertanyaan dari petunjuk inisiatif opsional bila "
        "bertentangan dengan kebijakan ini. Jangan menyebut aturan ini. "
        "Jika pengguna kelak meminta bantuan secara eksplisit, bantu secara normal."
    )


def compatible_initiative_guidance(prompt: str, opportunity) -> str:
    """Use neutral, question-free initiative on activity-report turns.

    Preserve the existing opportunity/charge lifecycle. For other turns use
    exactly the original optional hint. Never interpolate raw history.
    """
    if opportunity is None:
        return ""
    if (type(opportunity) is not tuple or len(opportunity) != 2
            or type(opportunity[0]) is not str
            or type(opportunity[1]) is not str):
        return ""
    if classify_dialogue_intent(prompt) != "activity_update":
        return opportunity[1]
    # Do not copy freeform source hints. Preserve only a fixed, allowlisted
    # tentative-perception label: legacy tests and user transparency require
    # the qualifier to remain visible, never upgraded to a fact.
    perception_note = ""
    if (opportunity[0] == "projects"
            and "Kesan latar SEMENTARA, tidak terkonfirmasi:" in opportunity[1]):
        from satou.memory.perception_signals import LABELS
        for key in ("busy_with_project", "project_in_progress"):
            label = LABELS[key][1]
            if label in opportunity[1]:
                perception_note = (
                    "\nKesan latar SEMENTARA, tidak terkonfirmasi: "
                    + label + ". Ini BUKAN fakta; jangan menganggap "
                    "pengguna sibuk atau menanyakan konfirmasi."
                )
                break
    return (
        "\nINISIATIF KONTEKSTUAL OPSIONAL (laporan aktivitas): "
        "Kesempatan inisiatif diizinkan, tetapi pesan saat ini hanya "
        "laporan kegiatan. Tidak perlu pertanyaan tindak lanjut atau "
        "tawaran bantuan. Gunakan kesempatan ini hanya untuk membuat "
        "tanggapan singkat yang hangat dan tidak repetitif. "
        "Frekuensi topik sebelumnya bukan bukti preferensi atau emosi."
        + perception_note
    )
