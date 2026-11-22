"""S13-D2D3E: minimal, non-persistent naturalness cues for local Qwen.

A previous answer's presence of a question and an exact repeated user
activity are reduced to two booleans. The model never receives the old
reply or older project names from this feature. Prompts remain advisory;
the provider is still free to answer naturally.
"""
from __future__ import annotations

import re

from satou.memory.activity_grounding import needs_current_activity_scope
from satou.memory.natural_initiative import is_eligible_local_utterance
from satou.memory.topic_engagement import is_safe_activity_utterance


def _same_last_utterance(prompt: str, history) -> tuple[bool, bool]:
    """Return (exact-repeat, prior-reply-asked) without exposing the text."""
    if type(history) not in (list, tuple) or len(history) < 2:
        return False, False
    user, answer = history[-2:]
    if type(user) is not dict or type(answer) is not dict:
        return False, False
    if (user.get("role") != "user" or answer.get("role") != "assistant"
            or type(user.get("content")) is not str
            or type(answer.get("content")) is not str):
        return False, False
    previous = user["content"]
    # Only compare a safe bounded activity with an exact prior matching
    # message. Never pull old or unrelated dialogue into the prompt.
    if (not is_safe_activity_utterance(previous) or len(previous) > 280
            or " ".join(previous.casefold().split())
            != " ".join(prompt.casefold().split())):
        return False, False
    return True, bool(re.search(r"[?？]", answer["content"]))


# An intentionally narrow, local-only diagnostic. Never copy old replies
# into a prompt. This is NOT a semantic model or a reply rewriter.
_RECENT_HELP_OFFER = re.compile(
    r"\\b(?:kalau|jika)\\s+(?:kamu\\s+)?(?:butuh|perlu)\\s+"
    r"(?:bantuan|ide|saran|referensi|inspirasi)"
    r"|\\b(?:mau|boleh)\\s+aku\\s+bantu\\b"
    r"|\\baku\\s+(?:siap|bisa)\\s+(?:bantu|membantu)\\b"
    r"|\\b(?:atau\\s+)?butuh\\s+bantuan\\b"
    r"|\\bada\\s+.{0,35}\\b(?:bisa|ingin)\\s+(?:aku\\s+)?bantu\\b",
    re.I,
)


def _repeated_activity_help_offer(prompt: str, history) -> bool:
    """Only flag explicit offers after the *same* completed activity turn."""
    repeat, _asked = _same_last_utterance(prompt, history)
    if not repeat:
        return False
    previous_answer = history[-1]["content"]
    return (0 < len(previous_answer) <= 1500
            and bool(_RECENT_HELP_OFFER.search(previous_answer)))


def natural_activity_guidance(prompt, history=(), *, hint_offered=False):
    """System guidance for ordinary, opt-in, local first-person updates.

    Returns an empty string for questions, technical help, private,
    sensitive, quoted, unsafe, or non-activity content. Caller must also
    gate this on opt-in initiative mode and ordinary local-chat routing.
    This function has no DB, file, network, or LLM side effects.
    """
    if (type(prompt) is not str or not 1 <= len(prompt) <= 280
            or not is_safe_activity_utterance(prompt)):
        return ""
    eligible = bool(is_eligible_local_utterance(prompt))
    scoped_update = bool(needs_current_activity_scope(prompt))
    if not eligible and not scoped_update:
        return ""
    # These are constrained user status updates, not instructions to
    # initiate a coaching session, infer enjoyment, or invent specifics.
    guide = (
        "\nGAYA DIALOG NATURAL (aktivitas pengguna): "
        "Ini laporan aktivitas/keadaan, BUKAN otomatis permintaan bantuan. "
        "Akui secara wajar dalam satu-dua kalimat; jangan selalu memuji "
        "berlebihan ('Hebat sekali!', 'Fantastik!', 'Gampang!'), "
        "mengulang tawaran coding/debug, atau memberi daftar opsi. "
        "Bedakan laporan aktivitas dari permintaan bantuan: bila pengguna "
        "hanya bercerita, tanggapi isi ceritanya secara santai, bukan "
        "sebagai tiket debugging atau sesi coaching. Jangan menawarkan "
        "bantuan coding, library, ide fitur, atau daftar layanan kecuali "
        "pengguna memintanya secara jelas. Jangan mengarang riwayat: "
        "hindari klaim 'sering dengar', 'beberapa hari terakhir', "
        "'kamu biasanya', atau nama proyek tertentu kecuali ada "
        "bukti eksplisit yang benar-benar tersedia di konteks saat ini. "
        "Jangan menyimpulkan pengguna sibuk, senang, stres, atau suka "
        "suatu topik hanya karena sedang mengerjakannya. Gunakan "
        "bahasa Indonesia sederhana, sudut pandang 'aku' untuk asisten "
        "dan 'kamu' untuk pengguna; hindari kalimat janggal atau "
        "memaksakan emoji. Boleh menjawab TANPA pertanyaan. Jika benar "
        "perlu bertanya, MAKSIMAL SATU pertanyaan total dalam seluruh "
        "jawaban, tanpa opsi pertanyaan kedua."
    )
    if hint_offered:
        guide += (
            " Hint inisiatif boleh dipakai atau diabaikan; "
            "jangan menganggap topik yang sering dibahas adalah kesukaan."
        )
    else:
        guide += (
            " Tidak ada kesempatan inisiatif baru di giliran ini; "
            "jangan memulai pertanyaan proaktif untuk mempertahankan obrolan. "
            "Tidak perlu menawarkan bantuan lagi atau mengakhiri setiap "
            "balasan dengan ajakan 'kalau butuh bantuan'. Klarifikasi "
            "singkat hanya jika pesan benar-benar ambigu."
        )
    repeated, last_question = _same_last_utterance(prompt, history)
    if repeated:
        if _repeated_activity_help_offer(prompt, history):
            guide += (
                " Tawaran bantuan SUDAH muncul pada jawaban sebelumnya. "
                "Jangan menawarkan bantuan lagi, termasuk dalam bentuk "
                "parafrasa, pertanyaan, atau ajakan untuk membahas coding. "
                "Tanggapi laporan pengguna tanpa membuka sesi bantuan baru."
            )
        guide += (
            " Pesan pengguna SAMA dengan giliran sebelumnya. "
            "Jangan mengulang respons/tawaran yang sama, termasuk "
            "parafrasa 'aku bisa bantu coding/debug/library'. "
            "Utamakan pengakuan singkat yang berbeda, tanpa ajakan "
            "atau pertanyaan baru."
        )
        if last_question:
            guide += (
                " Respons asisten sebelumnya SUDAH mengandung pertanyaan. "
                "Jangan mengajukan ulang pertanyaan tersebut atau parafrasenya; "
                "tanggapi singkat TANPA pertanyaan baru kecuali ada kebutuhan "
                "klarifikasi keselamatan yang nyata."
            )
    return guide
