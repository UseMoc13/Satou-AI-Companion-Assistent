"""Opt-in local-only classifier for deciding whether a web search would help.

The model cannot execute search, approve a tool, or see memories.
Only the desktop CLI can send a query after an explicit human "YA".
"""
from __future__ import annotations

import json

from satou.tools.web_grounding import should_offer_web_search
from satou.tools.game_intro import game_intro_reply

SCHEMA = {
    "type": "object",
    "properties": {"needs_web": {"type": "boolean"}},
    "required": ["needs_web"],
    "additionalProperties": False,
}


def needs_web_search(local, model: str, question: str, *,
                     num_ctx: int = 4096, keep_alive: str = "30m") -> bool:
    """Return a conservative local suggestion; never issue network traffic."""
    if not isinstance(question, str):
        return False
    question = question.strip()
    if not 5 <= len(question) <= 220:
        return False
    if should_offer_web_search(question):
        return True
    # A bare "do you know game X?" question needs no web or LLM router call.
    if game_intro_reply(question) is not None:
        return False
    # Normal chat and personal memory questions should not invoke a second
    # local-model request just to decide whether to use a web API.
    lower = question.casefold()
    if lower in {"halo", "hai", "hello", "terima kasih", "makasih"}:
        return False
    try:
        response = local._post("/api/chat", {
            "model": model,
            "stream": False,
            "think": False,
            "format": SCHEMA,
            "keep_alive": keep_alive,
            "options": {
                "num_ctx": min(max(512, num_ctx), 4096),
                "num_predict": 24,
                "temperature": 0,
            },
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Kamu hanya menilai kebutuhan informasi web, bukan menjawab "
                        "pertanyaan. needs_web=true HANYA bila jawaban mensyaratkan "
                        "informasi dunia eksternal terkini, harga, jadwal, perubahan "
                        "produk, rekomendasi faktual yang harus diverifikasi, atau "
                        "pengguna secara eksplisit meminta hasil pencarian. "
                        "needs_web=false untuk percakapan, fakta pribadi atau memori, "
                        "matematika, menulis kreatif, kode umum, penjelasan konsep "
                        "stabil, atau jika ragu. Kamu tidak boleh mengeksekusi tool "
                        "atau mengusulkan kueri baru. Jawab JSON saja."
                    ),
                },
                {"role": "user", "content": question},
            ],
        })
        raw = response["message"]["content"]
        if not isinstance(raw, str) or len(raw) > 100:
            return False
        parsed = json.loads(raw)
        return (
            isinstance(parsed, dict)
            and set(parsed) == {"needs_web"}
            and parsed["needs_web"] is True
        )
    except (ValueError, KeyError, TypeError, RuntimeError, OSError):
        return False
