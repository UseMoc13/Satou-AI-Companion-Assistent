"""H39-B3.26: deny-by-default cloud payload gate for Satou/Capri.

This stage supports ONLY synthetic public text fixtures, with explicit
per-request opt-in. Production memory, screens, cameras, files and tools are
deliberately not connected. A sanitized summary still needs a later verified
consent pathway; this gate does not pretend to classify arbitrary private text.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

_ALLOWED = {"public_synthetic"}
FIXTURE = "Jelaskan dalam satu kalimat mengapa langit tampak biru."
_SECRET = re.compile(
    r"(?i)(?:\b(?:sk[-_][a-z0-9_-]{12,}|gsk_[a-z0-9_-]{8,})\b"
    r"|\b(?:api[_ -]?key|password|passwd|token|authorization|secret|otp)\s*[:=]\s*\S+"
    r"|\bBearer\s+\S+)"
)


@dataclass(frozen=True)
class CloudContext:
    text: str
    origin: str
    explicit_cloud_consent: bool = False

    def __post_init__(self):
        if type(self.text) is not str or not 1 <= len(self.text) <= 600:
            raise ValueError("Invalid bounded synthetic cloud text")
        if type(self.origin) is not str:
            raise ValueError("Invalid provenance")
        if type(self.explicit_cloud_consent) is not bool:
            raise ValueError("Invalid consent metadata")


def authorize_cloud_text(item: CloudContext) -> str:
    """Fail closed: no arbitrary local content and no attempted redaction."""
    if not isinstance(item, CloudContext):
        raise TypeError("CloudContext required")
    if not item.explicit_cloud_consent:
        raise PermissionError("Explicit cloud consent required")
    if item.origin not in _ALLOWED or item.text != FIXTURE:
        raise PermissionError("Only exact fixed fixture allowed in H39-B3.26")
    if _SECRET.search(item.text):
        raise PermissionError("Possible credential in cloud payload")
    if any(ord(char) < 32 and char not in "\n\t" for char in item.text):
        raise PermissionError("Control characters in cloud payload")
    return item.text


def prepare_synthetic_messages(text: str, *, consent: bool) -> list[dict]:
    safe = authorize_cloud_text(CloudContext(
        text=text, origin="public_synthetic", explicit_cloud_consent=consent
    ))
    return [
        {"role": "system", "content":
         "Kamu adalah AI companion desktop untuk tes sintetis. "
         "Jawab pendek dalam bahasa Indonesia. "
         "Kamu tidak punya akses tool, file, kamera, layar, atau memori."},
        {"role": "user", "content": safe},
    ]
