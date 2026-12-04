"""C1: concise Capri companion replies; local presentation only.

No LLM calls, network, memory, content classification by another model, or
tool permission changes. Only ordinary, short typed requests are shortened.
Explicit in-depth requests, code, structured lists and safety/support responses,
including recognized celebration and comfort turns, are kept intact. Model output remains untrusted; brevity is not factuality.
"""
from __future__ import annotations

import re

_EXPLICIT_DEPTH = re.compile(
    r"\b(?:detail|rinci|mendalam|terperinci|lengkap|selengkapnya|"
    r"panjang|langkah(?:[- ]demi[- ]langkah)?|step[- ]by[- ]step|"
    r"contoh kode|buatkan|tuliskan|susun|analisis|evaluasi|"
    r"bandingkan|perbandingan|tutorial|jelaskan lebih|"
    r"tabel|table|daftar|list|poin)\b", re.I,
)
_EMOTIONAL = re.compile(
    r"\b(?:putus asa|bunuh diri|menyakiti diri|tidak aman|"
    r"darurat|krisis|trauma|panik|cemas berat)\b", re.I,
)
_SOCIAL = re.compile(
    r"^(?:hai|halo|hei|pagi|siang|sore|malam|lagi apa|"
    r"sedang apa|apa kabar|makasih|terima kasih|oke|ok)"
    r"(?:[!?. ]*)$", re.I,
)
_CONCLUSION = re.compile(
    r"^(?:kesimpulannya|kesimpulan|intinya|ringkasnya|singkatnya)"
    r"[!?. ]*$", re.I,
)
_CODE = re.compile(r"(?m)^\s*(?:\x60{3}|>>>|SELECT\s+|INSERT\s+|def\s+|class\s+)")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_MARKDOWN = re.compile(r"(?m)^\s*(?:[-*+]\s+|\d{1,2}[.)]\s+|#{1,6}\s+)")
_CAPRI_INTRO = re.compile(
    r"^\s*Aku Capri(?:, AI companion Indonesia| di sini)[.!]\s+(?=\S)", re.I,
)
_IDENTITY_REQUEST = re.compile(
    r"\b(?:perkenal\w*|kenalkan|kenalin|siapa\s+kamu|namamu|nama\s+kamu)\b", re.I,
)
_MAX_INPUT = 600
_MAX_ANSWER = 12000


def compact_companion_reply(user_text: str, answer: str, *, character_id: str = "capri") -> str:
    """Return an existing complete short extract, or original on uncertainty.

    Never rewrite numeric claims. For ordinary explanations, use at most the
    first 1-2 complete sentences. Never cut explicit detailed/code requests.
    """
    if (character_id != "capri" or type(user_text) is not str
            or type(answer) is not str or not answer.strip()
            or len(user_text) > _MAX_INPUT or len(answer) > _MAX_ANSWER):
        return answer
    if (_EXPLICIT_DEPTH.search(user_text) or _EMOTIONAL.search(user_text)
            or _MARKDOWN.search(user_text)
            or "\x60" in user_text):
        return answer
    # NE1F already guides emotional social replies during generation.
    # Do not discard their supportive or celebratory context after generation.
    # Apply the same rule in gateway, GUI presentation, and local history.
    from satou.core.capri_conversation_pacing_h39ne1f4 import conversation_mode
    from satou.core.social_turn_policy_h39 import capri_review_hint
    mode = conversation_mode(user_text)
    if (not _IDENTITY_REQUEST.search(user_text)
            and (mode in ("celebration", "comfort") or capri_review_hint(user_text))):
        answer = _CAPRI_INTRO.sub("", answer, count=1)
    if mode in ("celebration", "comfort"):
        return answer
    max_chars = 180 if _SOCIAL.fullmatch(user_text.strip()) else 390
    if _CONCLUSION.fullmatch(user_text.strip()):
        max_chars = 210
    if len(answer.strip()) <= max_chars:
        return answer
    # Avoid repeating lengthy headings, lists or Markdown tables out loud.
    # Extract only narrative sentences already present in the answer.
    paragraphs = []
    fenced_code = False
    for line in answer.splitlines():
        row = line.strip()
        if row.startswith(("\x60\x60\x60", "~~~")):
            fenced_code = not fenced_code
            continue
        if (fenced_code or not row or
                row.startswith(("#", "|", "---", "SELECT ", "INSERT ",
                                "UPDATE ", "DELETE ", ">>>", "def ", "class "))
                or _MARKDOWN.match(row)):
            continue
        paragraphs.append(row)
    if not paragraphs:
        return answer
    prose = " ".join(paragraphs)
    sentences = _SENTENCE.split(prose)
    chosen = []
    for sent in sentences:
        clean = sent.strip()
        if not clean:
            continue
        candidate = " ".join(chosen + [clean])
        if len(candidate) > max_chars:
            break
        chosen.append(clean)
        if len(chosen) >= 2:
            break
    selected = " ".join(chosen).strip()
    if selected and len(selected) >= 40 and selected[-1] in ".!?":
        return selected
    # A model may emit a huge paragraph without punctuation. Avoid turning
    # it into misleading half-sentence text or destroying technical content.
    return answer
