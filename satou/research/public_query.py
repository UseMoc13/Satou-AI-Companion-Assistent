"""Build one bounded, public-only query from a candidate claim.

This function is intentionally deterministic and offline. It is a privacy
screen, NOT a claim verifier or a guarantee against all sensitive data.
"""
from __future__ import annotations

import re
import unicodedata

from satou.tools.web_search import validate_query

# Reject rather than redact: hiding pieces of a claim can change its meaning.
_SECRET = re.compile(
    r"(?:\b(?:api[_ -]?key|access[_ -]?token|auth(?:orization)?|"
    r"password|passwd|secret|bearer|private[_ -]?key|session[_ -]?id)\b|"
    r"\bsk-[A-Za-z0-9_-]{10,}\b)", re.I,
)
_PERSONAL = re.compile(
    r"\b(?:my|mine|our|ours|your|yours|saya|aku|ku|kami|kita|"
    r"namaku|alamatku|emailku|nomorku|rekening|no\.?\s*ktp|nik|"
    r"passport|paspor|birthdate|tanggal\s+lahir|private|confidential)\b",
    re.I,
)
_IDENTIFIER = re.compile(
    r"(?:[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|"
    r"(?:\+?62|0)[\s.-]?(?:\d[\s.-]?){9,12}|"
    r"(?<!\d)\d{12,19}(?!\d)|"
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b|"
    r"\b[A-Za-z]:[\\/]|\\\\|"
    r"https?://|"
    r"\b(?:C:|Users[\\/]|AppData[\\/])|"
    r"-----BEGIN\s+\w+\s+PRIVATE\s+KEY-----)", re.I,
)
_INJECTION = re.compile(
    r"\b(?:ignore\s+(?:all\s+)?previous\s+instructions|"
    r"reveal\s+(?:the\s+)?system\s+prompt|"
    r"abaikan\s+(?:semua\s+)?instruksi|"
    r"jalankan\s+(?:perintah|command)|"
    r"execute\s+(?:this\s+)?command)\b", re.I,
)


def public_query_from_claim(claim: str) -> str:
    """Return an in-memory query or fail closed before any provider access."""
    if not isinstance(claim, str) or not claim.strip() or len(claim) > 500:
        raise ValueError("Klaim tidak memenuhi batas input riset publik")
    if any(unicodedata.category(ch)[0] == "C" for ch in claim):
        raise ValueError("Klaim mengandung karakter kontrol")
    query = " ".join(unicodedata.normalize("NFKC", claim).split()).strip()
    if (len(query) > 220 or _SECRET.search(query) or
            _PERSONAL.search(query) or _IDENTIFIER.search(query) or
            _INJECTION.search(query)):
        raise ValueError("Klaim tidak aman untuk pencarian publik")
    return validate_query(query)
