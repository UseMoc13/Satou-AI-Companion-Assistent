"""H21 offline intent classifier. It returns a category and diagnostic code."""
from __future__ import annotations

from dataclasses import dataclass
import re

from satou.tools.file_provenance_s16 import check_explicit_read_path
from satou.tools.ui_accessibility import validate_ui_query


@dataclass(frozen=True)
class IntentDecision:
    route: str | None
    reason: str


# Remove only bounded forms of address/politeness before matching a whole
# request. Arbitrary introductory prose could report somebody else's command.
_ADDRESS = re.compile(r"^(?:(?:hey|hei|halo)\s+)?(?:satou|capri)\s*[,!:]\s*", re.I)
_REQUEST = re.compile(
    r"^(?:"
    r"(?:(?:apakah\s+)?kamu\s+bisa|(?:bisa(?:kah)?|boleh(?:kah)?)(?:\s+kamu)?|"
    r"(?:aku|saya)\s+(?:minta|meminta|mau|ingin)\s+kamu|"
    r"(?:can|could|would)\s+you)\s+(?:please\s+|tolong\s+)?"
    r"|(?:please|tolong|coba)\s+)", re.I,
)
_TAIL = re.compile(r"(?:\s*,?\s+(?:please|sekarang|now|ya))?[.!?]*$", re.I)

_STATUS_TARGET = (
    r"(?:status\s+(?:komputer|pc|sistem)|(?:the\s+)?(?:system|pc)\s+status|"
    r"informasi\s+sistem|(?:the\s+)?system\s+information|"
    r"versi\s+python|(?:the\s+)?python\s+version|"
    r"sistem\s+operasi|(?:the\s+)?operating\s+system)"
)
_STATUS = re.compile(
    rf"(?:cek|periksa|lihat|tampilkan|tunjukkan|check|show(?:\s+me)?)\s+{_STATUS_TARGET}"
    r"|what(?:\s+is|'s)\s+(?:my|the)\s+(?:python\s+version|operating\s+system|system\s+status)"
    r"|(?:what|which)\s+(?:python\s+version|operating\s+system)\s+"
    r"(?:am\s+i|is\s+(?:my|this)\s+(?:pc|computer|machine))\s+running"
    r"|(?:apa\s+versi\s+python|versi\s+python\s+berapa)(?:\s+yang\s+(?:saya|aku)\s+pakai)?"
    r"|apa\s+sistem\s+operasi\s+yang\s+(?:saya|aku)\s+pakai", re.I,
)

_WORKSPACE = r"(?:(?:the\s+|my\s+|project\s+)?workspace|ruang\s+kerja(?:\s+proyek)?)"
_LOCATION = rf"(?:di|dalam|di\s+dalam|pada|in|inside)\s+{_WORKSPACE}"
_WORKSPACE_LIST = re.compile(
    rf"(?:lihat|tampilkan|cek|periksa|tunjukkan|sebutkan|list|show(?:\s+me)?)\s+"
    rf"(?:(?:daftar|semua|the|all(?:\s+the)?)\s+)?(?:file|files|berkas)\s+"
    rf"(?:(?:yang\s+ada|apa\s+saja(?:\s+yang\s+ada)?)\s+)?{_LOCATION}"
    rf"|(?:(?:what|which)\s+files\s+are\s+(?:there\s+)?|"
    rf"(?:file|berkas)\s+apa\s+saja(?:\s+yang\s+ada)?\s+){_LOCATION}", re.I,
)

# Only explicit content reads with a simple, user-supplied text filename.
# H16 can reject paths or wording more narrowly. No filesystem inspection.
_PATH = r"(?:[a-z0-9_-]+[/\\])*[a-z0-9_-]+(?:\.[a-z0-9_-]+)*\.(?:txt|md|py|json|csv|log)"
_FILE_READ = re.compile(
    r"(?:baca(?:kan)?|(?:lihat|tampilkan|tunjukkan|periksa|cek)\s+isi|"
    r"read(?:\s+(?:the\s+)?contents?\s+of)?|show\s+(?:the\s+)?contents?\s+of)\s+"
    rf"(?:(?:the\s+)?(?:file|berkas)\s+)?"
    rf"(?P<quote>[\"']?)(?P<path>{_PATH})(?P=quote)(?:\s+{_LOCATION})?", re.I,
)

# Quotes are allowed only around a target in a complete search request.
_QUOTED_TARGET = r"""(?:"[^"]{1,80}"|'[^']{1,80}'|“[^“”]{1,80}”|‘[^‘’]{1,80}’)"""
# Leave optional syntax such as "ada di mana" outside the bare label.
_TARGET = rf"(?:{_QUOTED_TARGET}|[\w-]+(?:\s+[\w-]+){{0,4}}?)"
_UI_ELEMENT = r"(?:tombol|button|menu|label|ikon|icon)"
_UI_TEXT = rf"(?:{_UI_ELEMENT}|teks|text|tulisan|kata|word|frasa|pesan|message)"
_ELEMENT_TARGET = rf"(?:the\s+)?(?:{_UI_ELEMENT}\s+({_TARGET})|({_TARGET})\s+{_UI_ELEMENT})"
_SCOPED_TARGET = (
    rf"(?:(?:the|a|an)\s+)?(?:{_UI_TEXT}\s+({_TARGET})|({_TARGET})\s+{_UI_TEXT}|({_QUOTED_TARGET}))"
)
_SCREEN_SCOPE = (
    r"(?:di|pada|dalam|on|in)\s+(?:(?:the|my|this)\s+)?(?:(?:current|active)\s+)?"
    r"(?:(?:layar|screen|jendela|window)(?:\s+(?:ini|saya|aktif|utama))?|"
    r"aplikasi\s+(?:ini|aktif))"
)
_LEADING_SCOPE = re.compile(rf"^{_SCREEN_SCOPE}\s*,\s*", re.I)
_TRAILING_SCOPE = re.compile(rf"\s+{_SCREEN_SCOPE}$", re.I)
_FIND = r"(?:cari|carikan|temukan|find|locate)"
_LOCATION_QUESTION = (
    r"(?:(?:di\s+mana|dimana)(?:\s+(?:letak|posisi))?|"
    r"where(?:['’]s|\s+(?:is|are|(?:can|do)\s+i\s+(?:find|see))))"
)
_POINT_TO = r"(?:tunjuk(?:kan)?\s+(?:letak|posisi)|show\s+me\s+(?:the\s+)?location\s+of)"
_ELEMENT_SEARCH = (
    re.compile(rf"(?:{_FIND}|{_LOCATION_QUESTION}|{_POINT_TO})\s+{_ELEMENT_TARGET}", re.I),
    re.compile(rf"{_ELEMENT_TARGET}\s+(?:ada\s+)?(?:di\s+mana|dimana)", re.I),
)
_SCOPED_SEARCH = (
    re.compile(rf"(?:search\s+for|look\s+for|{_POINT_TO})\s+{_SCOPED_TARGET}", re.I),
    re.compile(rf"(?:apakah\s+ada|adakah|is\s+there|(?:do\s+you\s+)?see)\s+{_SCOPED_TARGET}", re.I),
    re.compile(
        rf"(?:(?:cek|periksa)\s+)?apakah\s+{_SCOPED_TARGET}\s+(?:terlihat|kelihatan|muncul)", re.I,
    ),
    re.compile(
        rf"(?:is\s+{_SCOPED_TARGET}\s+visible|"
        rf"check\s+(?:if|whether)\s+{_SCOPED_TARGET}\s+is\s+visible)", re.I,
    ),
    re.compile(rf"{_FIND}\s+(?:the\s+)?(?:{_UI_TEXT}\s+)?({_TARGET})", re.I),
    re.compile(rf"(?:cek|periksa|check)\s+(?:the\s+)?(?:{_UI_TEXT}\s+({_TARGET})|(error))", re.I),
)
_BARE_CLAUSE = re.compile(
    r"\b(?:dan|serta|and|or|atau|lalu|kemudian|then|terus|untuk|before|after|sambil|"
    r"klik|click|tekan|press|tap|hapus|delete|restart|kirim|send|upload|jalankan|execute|"
    r"jangan|tidak|nggak|gak|bukan|tanpa|not|never|without|tapi|but|"
    r"contoh|example|quoted|kutipan|layar|screen|jendela|window|yang|which|"
    r"apakah|if|whether|visible|terlihat|kelihatan|muncul)\b"
    r"|\b(?:open|close|toggle|switch|rename|save|buka|tutup|ubah|ganti|simpan)"
    r"\s+(?:it|this|that|ini|itu|tersebut)\b", re.I,
)
_UNGROUNDED = frozenset({
    "ini", "itu", "yang ini", "yang itu", "tersebut", "tadi", "sebelumnya",
    "di sana", "di situ", "it", "this",
    "that", "there", "this one", "that one", "the same one", "teks", "text",
    "tombol", "button", "menu", "label", "tulisan", "kata", "frasa", "pesan", "message",
    "ikon", "icon", "word",
    "the", "any", "some", "a", "an",
})
_REFERENTIAL_TARGET = re.compile(r"(?:(?:other|last|previous|usual|same)\s+)?one")


def _has_screen_target(token: str) -> bool:
    quoted = token[0] in "\"'“‘"
    if not quoted and _BARE_CLAUSE.search(token):
        return False
    try:
        label = validate_ui_query(token[1:-1] if quoted else token)
    except ValueError:
        return False
    if '"' in label or "\\" in label:
        return False
    if quoted:
        return True
    label = label.casefold().removeprefix("the ")
    return label not in _UNGROUNDED and _REFERENTIAL_TARGET.fullmatch(label) is None


def evaluate_intent_h21(text: str) -> IntentDecision:
    """Classify one standalone utterance without planning or dispatching."""
    if (type(text) is not str or not 4 <= len(text) <= 220
            or any(not char.isprintable() for char in text)):
        return IntentDecision(None, "invalid_input")

    phrase = text.strip()
    if phrase.startswith(("/", "!")):
        return IntentDecision(None, "explicit_command")
    phrase = _ADDRESS.sub("", phrase, count=1)
    phrase = _REQUEST.sub("", phrase, count=1)
    phrase = _TAIL.sub("", phrase, count=1).strip()

    if _STATUS.fullmatch(phrase):
        return IntentDecision("local_read", "system_query")
    if _WORKSPACE_LIST.fullmatch(phrase):
        return IntentDecision("local_read", "workspace_listing")

    read = _FILE_READ.fullmatch(phrase)
    if read is not None:
        if check_explicit_read_path(text, read["path"]).accepted:
            return IntentDecision("local_read", "grounded_file_read")
        return IntentDecision(None, "file_path_unconfirmed")

    leading_scope = _LEADING_SCOPE.match(phrase)
    if leading_scope is not None:
        phrase = _REQUEST.sub("", phrase[leading_scope.end():], count=1)
    trailing_scope = _TRAILING_SCOPE.search(phrase)
    if trailing_scope is not None:
        phrase = phrase[:trailing_scope.start()]
    patterns = _ELEMENT_SEARCH
    if leading_scope or trailing_scope:
        patterns += _SCOPED_SEARCH
    for pattern in patterns:
        match = pattern.fullmatch(phrase)
        if match is not None:
            target, = (group for group in match.groups() if group is not None)
            if _has_screen_target(target):
                return IntentDecision("screen", "grounded_screen_search")
            return IntentDecision(None, "screen_target_unclear")
    return IntentDecision(None, "no_standalone_request")
