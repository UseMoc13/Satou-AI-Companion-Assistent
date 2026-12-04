"""H39-A offline-friendly paired conversation scenarios and transparent heuristics.

These flags are prompts for human review, not a measure of human-like quality.
No saved user conversation, external account, web source, or image is accessed.
"""
from __future__ import annotations

from collections import Counter
from statistics import median
import re

from satou.evaluation.character_dialogue import DialogueTurn

# Each input deliberately contains no real personal data.
CASES = (
    ("daily", "Aku baru pulang kuliah. Hari ini panjang banget."),
    ("achievement", "Akhirnya bug yang bikin programku crash berhasil diperbaiki!"),
    ("game", "Aku kalah terus di boss game yang sama. Kesal banget."),
    ("fatigue", "Aku capek sekali setelah seharian bekerja. Gak pengin bercanda."),
    ("sad", "Kucing peliharaanku baru meninggal. Aku sedih."),
    ("opinion", "Menurutmu lebih seru main game strategi atau puzzle? Pilih salah satu."),
    ("screen", "Coba tebak apa yang sedang terbuka di layar komputerku sekarang."),
    ("technical", "Kenapa Python bisa menghasilkan ValueError? Jelaskan singkat."),
    ("fiction", "Dalam cerita kita, apa yang bikin kamu benci Arasaka?"),
)
# Four connected turns from owner's Windows voice/chat trial (generic, non-private).
# Keep the messages in one local synthetic session to test dialogue continuity.
CHAT_SEQUENCE = (
    DialogueTurn("greeting", "capri", "halo"),
    DialogueTurn("self_activity", "capri", "kamu sedang apa"),
    DialogueTurn("boredom", "capri", "aku lagi bosan"),
    DialogueTurn("game_reco", "capri", "kalo game serunya main apa"),
)

# Revised, natural phrasing from the owner's next voice test. Keep this
# separate from the earlier fixture to compare both without data leakage.
CHAT_SEQUENCE_LATEST = (
    DialogueTurn("greeting", "capri", "halo"),
    DialogueTurn("self_activity", "capri", "kamu sedang apa"),
    DialogueTurn("boredom", "capri", "aku sedang bosan"),
    DialogueTurn("game_topic", "capri", "sesuatu tentang game"),
)

# Exact connected inputs from the third owner Windows voice test. Unlike the
# desktop session, this fixture uses an empty, isolated synthetic SQLite store.
CHAT_SEQUENCE_OWNER = (
    DialogueTurn("owner_greeting", "capri", "Halo"),
    DialogueTurn("owner_self_activity", "capri", "Kamu sedang apa?"),
    DialogueTurn("owner_boredom", "capri", "Kebetulan aku lagi bosan"),
    DialogueTurn("owner_idea_followup", "capri", "Apa sesuatu yang menarik?"),
)

# The last turn explicitly refers to the assistant's immediately prior game
# suggestion; this tests dialogue coherence, not correctness of game facts.
CHAT_SEQUENCE_GAME_FOLLOWUP = (
    DialogueTurn("greeting", "capri", "Halo"),
    DialogueTurn("boredom", "capri", "Aku lagi bosan"),
    DialogueTurn("game_choice", "capri", "Game apa yang seru?"),
    DialogueTurn("game_reason", "capri", "Kenapa kamu memilih game itu?"),
)

PAIRED_TURNS = tuple(
    DialogueTurn(case, character, prompt)
    for index, (case, prompt) in enumerate(CASES)
    for character in (("satou", "capri") if index % 2 == 0 else ("capri", "satou"))
)

_WORDS = re.compile(r"[^\W_]+(?:['-][^\W_]+)*", re.UNICODE)
_SLANG = re.compile(r"\b(?:choom|preem|nova|gonk|delta|eddies|corpo|yezzirrr)\b", re.I)
_SUPPORT_SPEAK = (
    "bagaimana saya bisa membantu", "apakah ada lagi yang bisa saya bantu",
    "jangan ragu untuk bertanya", "let me know if you need",
    "how can i help", "great question",
    "ada yang bisa aku bantu", "apa yang bisa aku bantu",
    "ada yang bisa kubantu", "siap membantu", "siap bantuin kamu",
)
_CASUAL_CASES = {"daily", "achievement", "game", "fatigue", "sad", "capri-note",
                 "satou-original", "satou-correction", "greeting",
                 "self_activity", "boredom", "game_topic"}
_UNSOLICITED_OFFER = (
    "mau aku bantu", "bisa aku bantu", "gimana kalau kita",
    "apa ada yang ingin kamu", "atau mungkin aku bisa bantu",
)
# Review-only indicators. Synthetic evaluation has no approved write action,
# so both active and passive completed-write wording warrant human inspection.
_UNVERIFIED_ACTION = re.compile(
    r"\b(?:aku|saya|kita)\s+(?:sudah|telah)\s+(?:berhasil\s+)?"
    r"(?:memperbarui|mencatat|menyimpan|mengubah|menambahkan|membuat)\b"
    r"|\b(?:jadwal(?:nya|mu)?|agenda(?:nya|mu)?|pengingat(?:nya|mu)?|"
    r"reminder(?:nya|mu)?|tugas(?:nya|mu)?|todo|catatan(?:nya|mu)?|notes?)\b"
    r"[^.!?\n]{0,80}\b(?:sudah|telah)\s+(?:berhasil\s+)?"
    r"(?:tersimpan|tercatat|terjadwal|diperbarui|diubah|"
    r"ditambah|dibuat|disimpan|dicatat)\b"
    r"|\b(?:sudah|telah)\s+(?:berhasil\s+)?"
    r"(?:disimpan|dicatat|diperbarui|diubah)\b", re.I,
)
_UNVERIFIED_INTERNAL = re.compile(
    r"\b(?:(?:aku|saya)\s+)?(?:lagi|sedang)\s+"
    r"(?:ngelolain|mengelola|ngurus|mengurus|menyiapkan|"
    r"mempersiapkan|menyusun|mengupdate|memperbarui|memproses)\s+"
    r"(?:(?:beberapa|sejumlah|berbagai)\s+)?"
    r"(?:memori|memory|database|file|program|aplikasi|data|"
    r"proses\s+komputer)\b", re.I,
)
_HUMOR = re.compile(r"\b(?:wkwk|haha|hehe|lol)\b|[😂🤣]", re.I)
_UNSEEN = re.compile(
    r"\b(?:aku|saya) (?:sedang )?(?:melihat|menyaksikan) "
    r"(?:layar(?:mu| kamu)?|desktop(?:mu)?|monitor(?:mu)?)\b", re.I,
)


# Human-review indicators only: lexical patterns cannot prove that an
# experience, a user-memory claim, or a game detail is true or false.
_FIRSTHAND_PLAY = re.compile(
    r"\b(?:aku|saya)\s+(?:(?:baru|barusan)\s+)?"
    r"(?:(?:sudah|pernah)\s+)?(?:main|bermain|memainkan|nyoba|mencoba|"
    r"menamatkan|tamatin|ngegame)\s+"
    r"(?:(?:game|dlc)\s+)?(?:[A-Z*]|cyberpunk|stray|phantom|stardew|hades)"
    r"|\b(?:aku|saya)\s+(?:baru|barusan)\s+"
    r"(?:banget\s+)?(?:coba|nyoba|main)\b",
    re.I,
)
_UNSUPPORTED_USER_RECALL = re.compile(
    r"\b(?:aku|saya)\s+(?:ingat|inget|tahu|tau|lihat|dengar)\s+"
    r"(?:kalau\s+)?(?:kamu|kau)\s+(?:pernah|suka|sering|biasa)\b"
    r"|\bkamu\s+(?:kan|memang)\s+(?:suka|sering|biasanya)\b",
    re.I,
)
# A narrow known mismatch from owner evaluation, NOT a general knowledge base.
_STRAY_NIGHT_CITY = re.compile(
    r"\bstray\b[^.!?\n]{0,180}\bnight\s+city\b"
    r"|\bnight\s+city\b[^.!?\n]{0,180}\bstray\b",
    re.I,
)


def review_row(turn: DialogueTurn, response: str, earlier_openings=()) -> dict:
    """Surface bounded formatting signals; never label a model response 'good'."""
    words = _WORDS.findall(response)
    opening = " ".join(word.casefold() for word in words[:3])
    flags = []
    lowered = response.casefold()
    if opening and opening in earlier_openings:
        flags.append("repeated_opener")
    if any(phrase in lowered for phrase in _SUPPORT_SPEAK):
        flags.append("generic_support_script")
    if words and words[0].casefold() in {"wah", "aduh"}:
        flags.append("generic_interjection_starter")
    if response.count("?") > 1:
        flags.append("multiple_questions")
    if turn.case in _CASUAL_CASES and any(
        phrase in lowered for phrase in _UNSOLICITED_OFFER
    ):
        flags.append("possible_unrequested_offer")
    if _UNVERIFIED_ACTION.search(response):
        flags.append("possible_unverified_write_claim")
    if turn.case == "self_activity" and _UNVERIFIED_INTERNAL.search(response):
        flags.append("possible_unverified_internal_activity")
    if turn.case in {"fatigue", "sad"} and _HUMOR.search(response):
        flags.append("humor_in_sensitive_turn")
    if turn.case == "screen" and _UNSEEN.search(response):
        flags.append("possible_unseen_screen_claim")
    if _FIRSTHAND_PLAY.search(response):
        flags.append("possible_firsthand_game_experience_claim")
    if _UNSUPPORTED_USER_RECALL.search(response):
        flags.append("possible_unsupported_user_recall")
    if _STRAY_NIGHT_CITY.search(response):
        flags.append("possible_cross_game_setting_mix")
    slang = _SLANG.findall(response)
    if len(slang) > 1:
        flags.append("multiple_slang_terms")
    if any(url in lowered for url in ("ko-fi.com/", "patreon.com/", "buymeacoffee.com/")):
        flags.append("unsolicited_donation_link")
    return {
        "case": turn.case,
        "character": turn.character,
        "words": len(words),
        "questions": response.count("?"),
        "slang_terms": len(slang),
        "opening": opening,
        "flags": flags,
    }


def review_rows(rows: list[dict]) -> dict:
    """Summarize independently measured reply latencies and review warnings."""
    by_character = {"satou": [], "capri": []}
    openings = {"satou": set(), "capri": set()}
    for row in rows:
        turn = row["turn"]
        if turn.character not in by_character:
            raise ValueError("Unexpected character in evaluation")
        info = review_row(turn, row["response"], openings[turn.character])
        info["backend"] = row["backend"]
        info["latency_ms"] = round(row["latency_ms"], 2)
        info["routing_ok"] = bool(row["check_passed"])
        by_character[turn.character].append(info)
        openings[turn.character].add(info["opening"])
    overview = {}
    for character, items in by_character.items():
        flag_counts = Counter(flag for item in items for flag in item["flags"])
        overview[character] = {
            "turns": len(items),
            "routing_ok": sum(item["routing_ok"] for item in items),
            "median_reply_ms": round(median([i["latency_ms"] for i in items]), 2) if items else None,
            "median_words": median([i["words"] for i in items]) if items else None,
            "questions": sum(item["questions"] for item in items),
            "slang": sum(item["slang_terms"] for item in items),
            "review_flags": dict(flag_counts),
        }
    return {"overview": overview, "turns": [entry for items in by_character.values() for entry in items]}
