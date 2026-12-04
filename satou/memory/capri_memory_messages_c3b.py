"""C3.2: safe owner-facing messages for Capri manual memory validation.

Only fixed backend error codes map to these static UI strings. No raw fact,
password, token, SQL query, exception trace or personal history is reflected.
"""
from __future__ import annotations

_MEMORY_MESSAGES = {
    "memory_audit_unavailable": (
        "Audit memori lokal tidak bisa dibaca dengan aman. "
        "Tidak ada catatan yang diubah. Periksa database dan coba lagi."
    ),
    "memory_review_uncertain_claim": (
        "Kalimat ini masih berupa dugaan. Tulis fakta yang sudah pasti, "
        "lalu tinjau dan konfirmasi lagi."
    ),
    "memory_review_ephemeral_fact": (
        "Informasi ini mudah berubah, jadi tidak disimpan sebagai memori "
        "permanen. Gunakan chat untuk informasi sementara."
    ),
    "memory_review_preference_conflict": (
        "Preferensi baru bertentangan dengan catatan yang sudah ada. "
        "Pilih catatan lama, lalu gunakan 'Koreksi memori terpilih' "
        "agar perubahan diperiksa dan dikonfirmasi."
    ),
    "stale_memory_preview": (
        "Daftar memori sudah berubah. Muat ulang daftar sebelum mengedit."
    ),
    "stale_memory_revision": (
        "Memori terpilih berubah sejak ditinjau. Muat ulang dan periksa kembali."
    ),
    "invalid_or_expired_confirmation": (
        "Waktu konfirmasi habis atau ulasan tidak cocok. "
        "Buka ulasan baru; belum ada perubahan."
    ),
    "invalid_replacement_subject": (
        "Tulis teks pengganti yang berbeda dan valid sebelum meninjau koreksi."
    ),
    "duplicate_memory": (
        "Memori dengan isi yang sama sudah ada; tidak disimpan ulang."
    ),
    "previously_deleted_memory": (
        "Memori ini pernah dihapus. Tidak ada penyimpanan otomatis."
    ),
    "capri_memory_full": (
        "Daftar memori penuh. Hapus catatan yang tidak diperlukan secara manual."
    ),
    "already_shared": "Izin Groq untuk catatan ini sudah aktif.",
    "not_shared": "Izin Groq untuk catatan ini sudah nonaktif.",
}

_GENERIC = "Operasi memori tidak dapat diproses. Muat ulang daftar dan tinjau lagi."


def memory_error_message(code: str) -> str:
    """Never expose unrecognized runtime exception payloads to the UI."""
    if type(code) is not str:
        return _GENERIC
    return _MEMORY_MESSAGES.get(code, _GENERIC)
