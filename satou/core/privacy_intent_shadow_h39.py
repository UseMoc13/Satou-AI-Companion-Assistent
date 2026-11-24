"""H39-B3.28a: local-only, non-authoritative privacy/intent shadow review.

Never determines cloud consent, never grants device/tool permission, and never
changes routing. No network, file, camera, screen, database or LLM calls.
Only receives typed-text explicitly passed by caller and returns fixed labels.
The rules below are diagnostic heuristics, not a personal-data detector.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

CATEGORIES = frozenset({
    "ordinary_chat",
    "conceptual_device_question",
    "device_action_request",
    "ambiguous_device_mention",
    "sensitive_content",
    "untrusted_origin",
    "unsupported_input",
})

# Deliberately broad; protect against obvious credentials and private payloads.
# This does not and cannot comprehensively detect personal/private information.
_SENSITIVE = re.compile(
    r"(?i)(?:\b(?:password|passwd|passphrase|api[\s_-]?key|"
    r"bearer|secret|token|otp|nik|ktp|rekening|kartu\s+kredit|"
    r"alamat\s+rumah|rahasia|pribadi)\b"
    r"|(?:gsk_|sk-)[a-z0-9_-]+"
    r"|[\w.+-]+@[\w.-]+\.[a-z]{2,}"
    r"|\b\d{8,}\b"
    r"|[a-z]:[\\/]|\\\\|/(?:home|users|mnt|etc)/"
    r"|\.env\b)"
)
_DEVICE = re.compile(
    r"\b(?:screenshot|screen(?:shot)?|layar|monitor|kamera|camera|"
    r"foto|gambar|image|folder|file|berkas|dokumen|document)\b", re.I
)
_CONCEPT = re.compile(
    r"^\s*(?:"
    r"apa\s+(?:itu|fungsi|bedanya|perbedaan|yang\s+dimaksud)"
    r"|untuk\s+apa"
    r"|apa\s+(?:manfaat|kegunaan)"
    r"|bagaimana\s+cara\s+kerja"
    r"|bagaimana\s+cara\s+(?:menggunakan|membuat)"
    r"|kenapa|mengapa"
    r"|jelaskan\s+(?:(?:apa\s+itu|pengertian|konsep|fungsi|"
    r"perbedaan|cara\s+kerja|cara)\s+)?"
    r"|tolong\s+jelaskan\s+(?:apa\s+itu|pengertian|konsep|fungsi)"
    r")\b", re.I
)
_DEVICE_ACTION = re.compile(
    r"\b(?:tolong|coba|bisa|boleh|mau|ingin|bantu|"
    r"ambil|buat|buka|rekam|scan|cari|tampilkan|"
    r"deteksi|baca|lihat|akses|hapus|simpan|pindah|"
    r"unggah|upload|kirim|potret|foto)\b", re.I
)
# Explicit references to user-specific inputs cannot be downgraded merely
# because the user prefixes them with an explanatory/educational verb.
_INSTANCE = re.compile(
    r"\b(?:ini|sekarang|punyaku|milikku|"
    r"layarku|kameraku|komputerku|laptopku|fileku|"
    r"di\s+layar|dari\s+layar|layar\s+saya|"
    r"file\s+saya|kamera\s+saya|foto\s+saya)\b", re.I
)


@dataclass(frozen=True)
class IntentObservation:
    category: str
    reason: str


def classify_typed_intent(text: str, *, origin: str = "typed_terminal") -> IntentObservation:
    """Return category/reason only, retaining no user text or PII."""
    if origin != "typed_terminal":
        return IntentObservation("untrusted_origin", "requires_trusted_terminal")
    if type(text) is not str or not 1 <= len(text) <= 450:
        return IntentObservation("unsupported_input", "bounded_text_required")
    if text != text.strip() or any(ord(ch) < 32 for ch in text):
        return IntentObservation("unsupported_input", "invalid_text_shape")
    if _SENSITIVE.search(text):
        return IntentObservation("sensitive_content", "sensitive_marker")
    if not _DEVICE.search(text):
        return IntentObservation("ordinary_chat", "no_device_term")
    # Requiring a verb and an instance reference avoids treating a general
    # "What is a screenshot?" question as an action against the user's PC.
    if _DEVICE_ACTION.search(text) and (
        _INSTANCE.search(text)
        or re.search(
            r"\b(?:ambil|buka|rekam|scan|tampilkan|akses|hapus|"
            r"cari|deteksi|potret|unggah|upload|simpan)\b",
            text, re.I,
        )
    ):
        return IntentObservation("device_action_request", "device_operation")
    if _CONCEPT.search(text) and not _INSTANCE.search(text):
        return IntentObservation("conceptual_device_question",
                                 "general_concept_query")
    if _DEVICE_ACTION.search(text) and not _CONCEPT.search(text):
        return IntentObservation("device_action_request",
                                 "possible_device_operation")
    return IntentObservation("ambiguous_device_mention",
                             "device_reference_needs_context")



def safe_shadow_summary(counts: dict[str, int]) -> str:
    """Return only predefined category IDs and nonnegative counts."""
    if type(counts) is not dict:
        return "none"
    elements = []
    for name in sorted(CATEGORIES):
        count = counts.get(name)
        if type(count) is int and 0 < count <= 1000000:
            elements.append(name + ":" + str(count))
    return ",".join(elements) if elements else "none"
