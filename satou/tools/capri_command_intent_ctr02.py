"""CTR-02B: deterministic Capri command aliases over existing local intents.

Alias resolution is pure and side-effect-free. It never grants permission,
chooses arbitrary targets, or dispatches an OS action. Unknown/ambiguous,
negated, conditional and question-form input abstains.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from satou.tools.capri_command_envelope_ctr02 import CommandEnvelope


@dataclass(frozen=True)
class IntentResolution:
    status: str
    intent: object | None = None
    canonical_text: str | None = None
    reason: str | None = None


# Explicitly bounded aliases. Every rewrite must preserve the user's target
# and map to an existing canonical parser; no fuzzy matching is performed.
_ALIASES = (
    (re.compile(r"^(?:daftar|tampilkan|perlihatkan) aplikasi(?: yang)? (?:sedang )?terbuka$", re.I),
     "aplikasi apa saja yang sedang terbuka"),
    (re.compile(r"^(?:tampilkan|perlihatkan) (?:daftar )?jendela(?: yang)? (?:sedang )?terbuka$", re.I),
     "tampilkan daftar jendela"),
    (re.compile(r"^(?:jendela|window) apa yang (?:sedang )?aktif$", re.I),
     "jendela apa yang sedang aktif"),
    (re.compile(r"^(?:cek|periksa) jumlah monitor$", re.I),
     "berapa monitor yang terdeteksi"),
    (re.compile(r"^(?:buka|jalankan) aplikasi (.+)$", re.I),
     None),
    (re.compile(r"^(?:kecilkan|perkecil) jendela (.+)$", re.I),
     None),
    (re.compile(r"^(?:besarkan|perbesar) jendela (.+)$", re.I),
     None),
    (re.compile(r"^(?:fokuskan|alihkan fokus) ke (?:jendela )?(.+)$", re.I),
     None),
    (re.compile(r"^(?:pulihkan|kembalikan) jendela (.+)$", re.I),
     None),
    (re.compile(r"^tutup aplikasi (.+)$", re.I),
     None),
    (re.compile(r"^(?:ambil )?screenshot (?:jendela )?(.+)$", re.I),
     None),
)


def _rewrite(text: str) -> str:
    for pattern, replacement in _ALIASES:
        match = pattern.fullmatch(text)
        if match is None:
            continue
        if replacement is not None:
            return replacement
        target = match.group(1).strip()
        if not target or len(target) > 100:
            return text
        if pattern.pattern.startswith("^buka|"):  # reserved; kept explicit below
            return "buka " + target
        if "aplikasi (.+)" in pattern.pattern and pattern.pattern.startswith("^(?:buka"):
            return "buka " + target
        if "kecilkan" in pattern.pattern or "perkecil" in pattern.pattern:
            return "minimize " + target
        if "besarkan" in pattern.pattern or "perbesar" in pattern.pattern:
            return "maximize " + target
        if "fokuskan" in pattern.pattern or "alihkan fokus" in pattern.pattern:
            return "fokus ke " + target
        if "pulihkan" in pattern.pattern or "kembalikan" in pattern.pattern:
            return "restore " + target
        if pattern.pattern.startswith("^tutup aplikasi"):
            return "tutup " + target
        if "screenshot" in pattern.pattern:
            return "screenshot " + target
        # Generic read wording is intentionally NOT mapped to OCR: reading
        # text from a window requires an explicit supported OCR command.
        return text
    # Additional narrowly scoped OCR aliases.
    match = re.fullmatch(r"(?:baca|lihat|kenali) tulisan (?:di|pada) (.+)", text, re.I)
    if match:
        target = match.group(1).strip()
        if target.casefold() in {"layar", "screen", "monitor", "desktop", "tampilan", "seluruh layar", "semua layar"}:
            return text
        return "ocr " + target
    match = re.fullmatch(r"(?:lakukan )?ocr (?:pada|untuk) (.+)", text, re.I)
    if match:
        target = match.group(1).strip()
        if target.casefold() in {"layar", "screen", "monitor", "desktop", "tampilan", "seluruh layar", "semua layar"}:
            return text
        return "ocr " + target
    return text


def _expand_in_plan_reference(text: str) -> str:
    """Resolve only an explicit same-command 'jendelanya' reference.

    The preceding application name is copied literally; no active-window or
    conversation context is consulted.
    """
    match = re.fullmatch(
        r"(?:buka|jalankan) ([A-Za-z0-9][A-Za-z0-9 _.-]{0,79}) "
        r"(?:lalu|kemudian) (kecilkan|perkecil|besarkan|perbesar|minimize|maximize|"
        r"restore|pulihkan|kembalikan|fokuskan|fokus) jendelanya",
        text,
        re.I,
    )
    if match is None:
        return text
    app = match.group(1).strip()
    verb = match.group(2).casefold()
    canonical_verb = {
        "kecilkan": "minimize", "perkecil": "minimize",
        "besarkan": "maximize", "perbesar": "maximize",
        "pulihkan": "restore", "kembalikan": "restore",
        "fokuskan": "fokus ke", "fokus": "fokus ke",
    }.get(verb, verb)
    return f"buka {app} lalu {canonical_verb} {app}"


def resolve_text(text: object) -> IntentResolution:
    """Resolve explicit command body into an existing canonical local intent."""
    if type(text) is not str or not 1 <= len(text) <= 640:
        return IntentResolution("abstained", reason="invalid_text")
    candidate = " ".join(text.split())
    if not candidate or any(ord(ch) < 32 or ord(ch) == 127 for ch in candidate):
        return IntentResolution("abstained", reason="invalid_text")
    if candidate.endswith("?"):
        return IntentResolution("abstained", reason="question_not_command")
    if re.search(r"\b(jangan|jgn|batal|batalkan|tidak usah|nggak usah|kalau|jika|apabila|seandainya|mungkin)\b", candidate, re.I):
        return IntentResolution("abstained", reason="negated_or_conditional")
    if re.search(r"\b(setelah itu|lalu|kemudian)\b", candidate, re.I):
        # Compound instructions must be compiled by the existing bounded
        # task planner; do not split or partially execute them here.
        from satou.tools.ciae_task_plan import classify_plan
        planned_text = _expand_in_plan_reference(candidate)
        intent = classify_plan(planned_text)
        if intent is None:
            return IntentResolution("abstained", reason="unsupported_or_ambiguous_sequence")
        return IntentResolution("resolved", intent, candidate, "bounded_task_plan")

    canonical = _rewrite(candidate)
    # Never let the legacy OCR parser reinterpret screen-wide wording as an
    # application target. OCR in CTR-02B is strictly window/app scoped.
    screen_wide_ocr = re.fullmatch(
        r"(?:ocr\s+(?:(?:pada|untuk|di)\s+)?|"
        r"(?:baca|lihat|kenali) tulisan (?:di|pada) )"
        r"(?:layar|screen|monitor|desktop|tampilan|seluruh layar|"
        r"semua layar|seluruh monitor|semua monitor)",
        canonical,
        re.I,
    )
    if screen_wide_ocr:
        return IntentResolution("abstained", reason="screen_wide_ocr_not_supported")
    try:
        from satou.tools.agent_desktop_suite_catalog_h36 import (
            classify, classify_browser, classify_registered, classify_registered_window,
        )
        # Registered-window controls must win over legacy H36 aliases so
        # they retain the dedicated registered-app approval boundary.
        intent = (classify_registered_window(canonical) or classify(canonical)
                  or classify_browser(canonical) or classify_registered(canonical))
    except (ValueError, TypeError, AttributeError):
        intent = None
    if intent is None:
        return IntentResolution("abstained", reason="no_registered_intent")
    return IntentResolution("resolved", intent, canonical, "deterministic_alias_or_exact")


def resolve_envelope(envelope: object) -> IntentResolution:
    """Resolve text envelopes only; gesture IDs require a separate fixed map."""
    if not isinstance(envelope, CommandEnvelope):
        return IntentResolution("abstained", reason="invalid_envelope")
    if envelope.source == "gesture":
        return IntentResolution("abstained", reason="gesture_map_not_connected")
    if envelope.source not in {"voice", "text", "dock"} or envelope.command_text is None:
        return IntentResolution("abstained", reason="invalid_envelope")
    return resolve_text(envelope.command_text)
