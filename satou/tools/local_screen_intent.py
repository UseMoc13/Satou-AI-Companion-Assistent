"""S10.2: local-only, tightly bounded screen-search intent proposals.

This module does not inspect screens or execute tools. The local LLM is
only a classifier/parameter suggester after a deterministic screen-context
gate. Two *independent* human steps follow any model proposal: explicit
target acceptance and fresh /screen find YA approval.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re

from satou.tools.ui_accessibility import validate_ui_query
from satou.tools.natural_screen_intent import _COMPOUND

_SCREEN = re.compile(
    r"\b(?:layar|screen|jendela|window|tombol|button|menu|"
    r"aplikasi\s+ini|di\s+mana|dimana)\b", re.I
)
_FIND = re.compile(
    r"\b(?:cari|carikan|temukan|menemukan|mencari|find|locate|"
    r"tunjuk(?:kan)?|tunjukin|lihat|letak|posisi|where|"
    r"ada\s+di\s+mana|di\s+mana|dimana|nggak\s+(?:bisa|ketemu))\b", re.I
)
_QUESTION = re.compile(r"\b(?:apa\s+itu|jelaskan|mengapa|kenapa|bagaimana\s+cara|tutorial|cara\s+membuat)\b", re.I)
_RISK = re.compile(
    r"\b(?:klik|click|hapus|delete|kirim|send|upload|"
    r"jalankan|execute|ketik|type|ubah|edit|pindahkan|"
    r"copy|salin|paste|buka\s+aplikasi|lalu|kemudian|"
    r"setelah\s+itu)\b", re.I
)

# Prefer a literal UI label supplied by the user over model paraphrases.
# This is a grounding rule, NOT authorization and NOT a model prediction.
_EXPLICIT_AFTER = re.compile(
    r"\b(?:tombol|button|menu|label|teks|text|tulisan)\s+"
    r"(?P<label>.+?)(?=\s+(?:di|pada|dalam|on|in)\s+(?:the\s+)?"
    r"(?:layar|screen|aplikasi|jendela|window)\b|[?.!,;]|$)", re.I
)
_EXPLICIT_BEFORE = re.compile(
    r"\b(?P<label>[A-Za-z][A-Za-z0-9_-]{1,39})\s+(?:button|menu)\b", re.I
)
_META_LABEL = re.compile(
    r"\b(?:untuk|yang|ini|itu|tersebut|lokasi|location|where|"
    r"di\s+mana|on\s+screen|find|cari|tolong|bantu)\b", re.I
)


def explicit_user_label(text: str) -> str | None:
    """Extract only a short, clearly named UI label from the user message.

    Does not guess translations or recover semantic labels from long prose.
    Conservative extraction prevents accidental search for whole instructions.
    """
    if not may_request_screen_search(text):
        return None
    for pattern in (_EXPLICIT_BEFORE, _EXPLICIT_AFTER):
        match = pattern.search(text)
        if not match:
            continue
        candidate = match.group("label").strip().strip(" '")
        if (not candidate or len(candidate.split()) > 4
                or _META_LABEL.search(candidate)
                or _RISK.search(candidate) or _COMPOUND.search(candidate)):
            continue
        try:
            return validate_ui_query(candidate)
        except ValueError:
            continue
    return None


_INTENT_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": ["none", "screen_search"]},
        "target": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["intent", "target", "reason"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class ScreenIntentProposal:
    target: str
    inferred: bool
    reason: str


def may_request_screen_search(text: str) -> bool:
    """Bounded keyword gate, not authorization and not model classification."""
    if not isinstance(text, str) or not 8 <= len(text) <= 220:
        return False
    if text.lstrip().startswith(("/", "!")) or "\n" in text or "\r" in text:
        return False
    if _COMPOUND.search(text) or _RISK.search(text) or _QUESTION.search(text):
        return False
    # Require a visual target/context AND a request to locate something.
    return bool(_SCREEN.search(text) and _FIND.search(text))


def validate_screen_intent(payload, original: str) -> ScreenIntentProposal | None:
    """Closed schema, untrusted model text, no commands as search targets."""
    if not isinstance(payload, dict) or set(payload) != {"intent", "target", "reason"}:
        raise ValueError("Schema intent lokal tidak valid.")
    intent, target, reason = payload["intent"], payload["target"], payload["reason"]
    if (intent not in ("none", "screen_search") or type(target) is not str
            or type(reason) is not str or len(reason) > 180):
        raise ValueError("Field intent tidak valid.")
    if intent == "none":
        if target:
            raise ValueError("Intent none tidak boleh mengusulkan target.")
        return None
    if any(ord(ch) < 32 for ch in target):
        raise ValueError("Usulan target berisi karakter kontrol.")
    target = validate_ui_query(target)
    if (_RISK.search(target) or _COMPOUND.search(target)
            or target.casefold() in {"itu", "ini", "di sana", "yang itu"}
            or "\n" in target or '"' in target):
        raise ValueError("Usulan target tidak aman.")
    # Ground explicit user labels in their actual words, not an LLM
    # interpretation such as "Save button location on screen".
    literal = explicit_user_label(original)
    if literal is not None:
        return ScreenIntentProposal(literal, False, reason)
    # In inferred-target cases reject generic instructions rather than
    # treating them as literal text that must exist on the screen.
    if _META_LABEL.search(target) or len(target.split()) > 4:
        raise ValueError("Model tidak mengusulkan label layar yang spesifik.")
    inferred = target.casefold() not in original.casefold()
    return ScreenIntentProposal(target, inferred, reason)


def propose_screen_intent(local, model: str, text: str, *,
                          num_ctx: int = 4096, keep_alive: str = "30m"
                          ) -> ScreenIntentProposal | None:
    """At most one local Ollama call; never automatically runs a screen tool."""
    if not may_request_screen_search(text):
        return None
    messages = [
        {"role": "system", "content": (
            "Kamu classifier lokal untuk rencana mencari TEKS atau label UI di "
            "layar Windows. Kamu tidak boleh menjalankan tool. "
            "Jika pengguna meminta penjelasan, internet, klik, buka aplikasi, "
            "hapus, penulisan, tindakan gabungan atau objek gambar, jawab none. "
            "Jika pengguna sungguh ingin MENEMUKAN teks/tombol/menu di layar, "
            "jawab screen_search dan target berupa teks singkat yang akan dicari. "
            "Jangan mengarang konten layar. Tebakan/terjemahan target harus "
            "dikonfirmasi manusia. Untuk kalimat di mana tombol Save, "
            "target harus persis Save (BUKAN Save button location on screen). "
            "Target bukan instruksi, kalimat penjelasan atau lokasi. "
            "Jawab JSON persis intent,target,reason."
        )},
        {"role": "user", "content": text},
    ]
    raw = local._post("/api/chat", {
        "model": model, "stream": False, "think": False,
        "format": _INTENT_SCHEMA, "keep_alive": keep_alive,
        "options": {"num_ctx": min(4096, max(512, num_ctx)),
                    "num_predict": 120, "temperature": 0},
        "messages": messages,
    })
    try:
        answer = raw["message"]["content"]
        if type(answer) is not str or len(answer) > 1200:
            return None
        return validate_screen_intent(json.loads(answer), text)
    except (ValueError, TypeError, KeyError, AttributeError):
        return None
