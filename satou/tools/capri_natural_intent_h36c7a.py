"""H36-C7A: bounded local natural-language intent preview, never a tool call.

This is a conservative whole-sentence grammar, not general NLP or a privacy
sanitizer. No model, provider, registry, screen, filesystem or tool imports.
Only a validated, current managed GUI typed turn can display a shadow receipt.
Unrecognized text keeps the existing chat route; no new authority is issued.
"""
from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class IntentPreview:
    intent: str
    tool_id: str
    description: str


_PREVIEWS = {
    "system": IntentPreview("system", "system_status", "cek status sistem lokal"),
    "agent": IntentPreview("agent", "agent_desktop_status", "cek kesiapan Agent Desktop"),
    "notepad": IntentPreview(
        "notepad", "agent_desktop_notepad_summary", "hitung elemen UI Notepad (bukan isi teks)"),
    "pc_settings": IntentPreview(
        "pc_settings", "pc_control", "buka pengaturan PC Control (bukan aksi PC)"),
}

# Explicit positive requests only; a complete alias must match. Do not add
# arbitrary arguments, targets, conjunctions, negations or substring matches.
_ALIASES = {
    "system": frozenset({
        "cek status komputer", "cek status komputerku", "cek status komputer saya",
        "cek status laptop", "cek status laptopku", "cek status laptop saya",
        "cek status sistem", "cek status sistem komputerku",
        "periksa status komputer", "periksa status komputerku",
        "periksa status sistem", "lihat status komputer", "tampilkan status sistem",
        "cek versi python", "periksa versi python", "cek versi python di komputerku",
        "check computer status", "check my computer status", "check python version",
    }),
    "agent": frozenset({
        "cek status agent desktop", "cek status agen desktop",
        "periksa status agent desktop", "cek kesiapan agent desktop",
        "lihat status agent desktop", "check agent desktop status",
    }),
    "notepad": frozenset({
        "hitung elemen ui notepad", "hitung jumlah elemen ui notepad",
        "cek jumlah elemen notepad", "lihat jumlah elemen notepad",
        "count notepad ui elements",
    }),
    "pc_settings": frozenset({
        "buka pengaturan pc control", "tampilkan pengaturan pc control",
        "open pc control settings",
    }),
}
_PREFIXES = ("tolong coba ", "tolong ", "coba ", "please ")
_REQUEST_ID = re.compile(r"chat-[A-Za-z0-9_-]{1,40}")


def classify_natural_intent(text: object) -> IntentPreview | None:
    """Return fixed source-owned labels or None, without retaining input."""
    if (type(text) is not str or not 8 <= len(text) <= 120
            or text != text.strip()
            or any(ord(ch) < 32 or ord(ch) > 126 for ch in text)):
        return None
    candidate = text.casefold()
    if candidate.endswith((".", "?", "!")):
        candidate = candidate[:-1]
    if candidate.startswith("capri, "):
        candidate = candidate[7:]
    elif candidate.startswith("capri "):
        candidate = candidate[6:]
    for prefix in _PREFIXES:
        if candidate.startswith(prefix):
            candidate = candidate[len(prefix):]
            break
    if re.fullmatch(r"[a-z]+(?: [a-z]+)*", candidate) is None:
        return None
    for intent, aliases in _ALIASES.items():
        if candidate in aliases:
            return _PREVIEWS[intent]
    return None


def preview_for_typed_chat(settings, request_id: object, text: object, *,
                           trusted_gui: bool, research: bool) -> IntentPreview | None:
    """A preview preference is not consent or a capability grant."""
    if (trusted_gui is not True or research is not False
            or getattr(settings, "character_id", "") != "capri"
            or getattr(settings, "assistant_enabled", False) is not True
            or getattr(settings, "capri_natural_intent_shadow_enabled", False) is not True
            or type(request_id) is not str
            or _REQUEST_ID.fullmatch(request_id) is None
            or request_id.startswith(("chat-ws-", "chat-voice-"))):
        return None
    return classify_natural_intent(text)


def preview_receipt(preview: IntentPreview) -> str:
    """Format only an exact known preview. This text is never a consent token."""
    if type(preview) is not IntentPreview or _PREVIEWS.get(preview.intent) != preview:
        raise ValueError("Unknown intent preview")
    return (
        "Aku mengenali permintaanmu untuk " + preview.description + ".\n"
        "Kandidat tool: `" + preview.tool_id + "`\n"
        "Mode uji intent lokal (C7A): belum menjalankan tool, "
        "belum membaca desktop, dan tidak mengirim permintaan ini ke Groq."
    )
