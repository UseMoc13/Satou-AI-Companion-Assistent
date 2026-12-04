"""S10.1: deterministic natural-language screen-search intent, typed CLI only.

No LLM, STT, tool execution, screenshot, UIA or clipboard. Parsing alone
NEVER authorizes screen access. The CLI must route the validated query to
the pre-existing /screen find branch which requests fresh uppercase YA.
"""
from __future__ import annotations

import re

from satou.tools.ui_accessibility import validate_ui_query

# Match a limited set of explicit, direct phrases. Do not infer general
# questions, implicit deictic targets ("itu"), or destructive instructions.
_PREFIX = re.compile(
    r"^(?:(?:hei|hey|halo)\s+)?(?:satou\s*[,!:]?\s*)?"
    r"(?:(?:tolong|coba|bisa(?:kah)?|boleh)\s+)?"
    r"(?:cari|carikan|temukan|find|locate)\s+"
    r"(?:(?:tulisan|teks|text|kata|frasa|tombol|button|menu|label)\s+)",
    re.IGNORECASE,
)
# Observed S10.4 Windows utterance: "Cek error di layar" means locate
# the literal word Error, not perform a general error diagnosis.
# Keep this exception narrow; don't infer unseen screen content.
_OBSERVED_ERROR_FIND = re.compile(
    r"^(?:(?:hei|hey|halo)\s+)?(?:satou\s*[,!:]?\s*)?"
    r"(?:(?:tolong|coba|bisa(?:kah)?|boleh)\s+)?"
    r"(?:cek|periksa)\s+(?:(?:teks|text|tulisan|kata|pesan)\s+)?"
    r"(?P<label>error)\s+(?:di|pada|dalam|on)\s+"
    r"(?:layar|screen)(?:\s+(?:ini|saya))?\s*[.!?]*$",
    re.IGNORECASE,
)

_SUFFIX = re.compile(
    # English: "on the screen", "in the window"; Indonesian: "di layar".
    # Article "the" is context, never part of the literal OCR target.
    r"\s+(?:(?:di|pada|dalam)\s+|(?:on|in)\s+(?:the\s+)?)?"
    r"(?:layar(?:\s+(?:ini|saya))?|screen|"
    r"aplikasi\s+ini|jendela(?:\s+ini)?|window(?:\s+ini)?)\s*[.!?]*$",
    re.IGNORECASE,
)
# If the utterance contains another action, do not run even a read-only scan.
_COMPOUND = re.compile(
    r"\b(?:lalu|kemudian|setelah\s+itu|terus|dan\s+(?:klik|hapus|buka|"
    r"jalankan|ketik|kirim|ubah|simpan|pindahkan)|"
    r"klik|click|delete|hapus|execute|jalankan|"
    r"paste|salin|copy|kirim|send|upload)\b",
    re.IGNORECASE,
)


def natural_screen_query(text: str) -> str | None:
    """Return a safe explicit target for /screen find; None means no routing.

    Quoted target is allowed (e.g. 'Permission denied'); prose without a
    screen/window reference is intentionally not matched. The user still
    needs to approve *each* screen search at the separate terminal prompt.
    """
    if not isinstance(text, str) or len(text) > 220:
        return None
    phrase = " ".join(text.split()).strip()
    if not phrase or phrase.startswith(("/", "!")):
        return None
    # Only literal, bounded observed wording gets deterministic routing.
    # The caller still requests TARGET and separate YA; no screen read here.
    observed = _OBSERVED_ERROR_FIND.fullmatch(phrase)
    if observed is not None:
        return validate_ui_query(observed.group("label"))
    prefix = _PREFIX.match(phrase)
    if prefix is None:
        return None
    remainder = phrase[prefix.end():]
    suffix = _SUFFIX.search(remainder)
    if suffix is None:
        return None
    target = remainder[:suffix.start()].strip()
    if ((len(target) >= 2 and target[0] == target[-1]
         and target[0] in ('"', "'"))):
        target = target[1:-1].strip()
    if _COMPOUND.search(target):
        return None
    if not target or target.casefold() in {"ini", "itu", "tersebut", "yang ini"}:
        return None
    try:
        return validate_ui_query(target)
    except ValueError:
        return None
