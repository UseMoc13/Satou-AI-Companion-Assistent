"""H39-NE1F.4C: narrow locally answered dock statement, not avatar sensing.

The cloud model may turn "sedang duduk di dock" into OS/location
interrogation. The deterministic social acknowledgement does not know
whether user or Capri is seated, never reads files, screens or memories,
never invokes tools or sends any content to a provider.
"""
from __future__ import annotations

import hashlib
import re

_ID = re.compile(r"^chat-[A-Za-z0-9_-]{1,40}$")
_DOCK = re.compile(
    r"^(?:(?:aku|saya|capri|kamu)\s+)?"
    r"(?:(?:lagi|sedang)\s+)?"
    r"(?:duduk|rebahan|nangkring|bertengger)\s+"
    r"(?:santai\s+)?di\s+(?:atas\s+)?dock"
    r"(?:\s+(?:desktop|aplikasi))?[.! ]*$",
    re.I,
)
# No OS/location questions; never falsely claims to observe an avatar.
_ACK = (
    "Oh, lagi santai di dock, ya. Nikmatin dulu saja, aku temenin. 😄",
    "Wah, lagi nangkring di dock rupanya. Lumayan buat rehat sebentar.",
    "Hehe, posisi santai di dock. Aku ikut nemenin ngobrol dari sini.",
    "Dock jadi tempat santai sekarang, ya. Nggak perlu buru-buru ngapa-ngapain.",
)


def local_dock_ack(text: str, request_id: str) -> str | None:
    """Ack only one narrowly scoped standalone statement, never a question."""
    if type(text) is not str or not 9 <= len(text) <= 85:
        return None
    if type(request_id) is not str or _ID.fullmatch(request_id) is None:
        return None
    if any(c in text for c in ("\n", "\r", "?", ":", "/", "\\", '"', "'", chr(96))):
        return None
    if _DOCK.fullmatch(text.strip()) is None:
        return None
    digest = hashlib.sha256(request_id.encode("ascii")).digest()
    return _ACK[digest[0] % len(_ACK)]
