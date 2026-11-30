"""H36-C6B terminal-owned privacy review and suggestion-only opt-in.

No GUI/voice/chat/model text can invoke this handler. The raw typed text is
NEVER forwarded, stored, logged or included in the transport payload.
Only reviewed source-owned canonical intent crosses the Groq boundary.
"""
from __future__ import annotations

from satou.tools.capri_reviewed_intent_h36c6b import (
    review_terminal_request, reviewed_messages,
    validate_reviewed_proposal, safe_reviewed_report,
)
from satou.tools.capri_groq_planner_shadow_h36c6a import synthetic_expected
from satou.providers.groq_preview_h39 import GroqPreviewError

_PREFIX = "/capri-review"
_CONFIRM = "KIRIM INTENT AMAN"


def _feature_state(settings) -> str:
    if getattr(settings, "character_id", "") != "capri":
        return "capri_only"
    if getattr(settings, "assistant_enabled", False) is not True:
        return "assistant_off"
    if getattr(settings, "capri_groq_planner_shadow_enabled", False) is not True:
        return "synthetic_shadow_off"
    if getattr(settings, "capri_groq_reviewed_shadow_enabled", False) is not True:
        return "reviewed_shadow_off"
    return "ready"


def handle_review_command(command: str, ai, *, approve=None,
                          emit=None, key=None, transport=None) -> bool:
    if type(command) is not str or (
        command != _PREFIX and not command.startswith(_PREFIX + " ")
    ):
        return False
    if emit is None:
        emit = print
    if approve is None:
        approve = input
    if command != command.strip() or len(command) > 157:
        emit("[H36-C6B] Perintah tidak valid. Tidak ada request Groq.")
        return True
    if command == _PREFIX + " status":
        status = _feature_state(ai.settings)
        emit("[H36-C6B] mode=reviewed_canonical_shadow; enabled=" +
             ("true" if status == "ready" else "false") +
             "; reason=" + status +
             "; raw_user_uploaded=false; executed=false")
        return True
    if command == _PREFIX + " examples":
        emit("[H36-C6B] Contoh: cek status komputer | " +
             "cek status agent desktop | hitung elemen ui notepad | " +
             "buka pengaturan pc control. Hanya input terminal, " +
             "cocokkan secara lokal, raw user tidak dikirim.")
        return True
    for mode in ("preview", "shadow"):
        prefix = _PREFIX + " " + mode + " "
        if command.startswith(prefix):
            return _handle_request(
                command[len(prefix):], mode=mode, settings=ai.settings,
                approve=approve, emit=emit, key=key, transport=transport)
    emit("[H36-C6B] Format: /capri-review status|examples|"
         "preview KALIMAT|shadow KALIMAT. Tidak ada request Groq.")
    return True


def _handle_request(text: str, *, mode: str, settings, approve, emit,
                    key=None, transport=None) -> bool:
    # Exact local grammar only. Arbitrary privacy-laden and ambiguous text
    # fails closed. No fallback to Groq chat/Qwen or generic tool parser.
    review = review_terminal_request(text, origin="terminal_typed")
    emit(review.diagnostic())
    if not review.accepted():
        emit("[H36-C6B] Kalimat belum didukung atau ambigu. " +
             "Tidak dikirim ke Groq, tidak dieksekusi.")
        return True
    # Both offline preview and live shadow display the exact canonical
    # public sentence that would be uploaded; original typed text stays local.
    messages = reviewed_messages(review)
    emit("[H36-C6B] Teks PUBLIK yang bisa dikirim (BUKAN teks asli): " +
         messages[-1]["content"])
    if mode == "preview":
        emit("[H36-C6B] Preview LOCAL ONLY; Groq tidak dipanggil; " +
             "raw_user_uploaded=false; executed=false.")
        return True
    state = _feature_state(settings)
    if state != "ready":
        emit("[H36-C6B] Planner belum aktif (" + state +
             "); no_request=true; executed=false.")
        return True
    # Independently re-evaluate read-only registry availability. No PC
    # action, window identity, target argument or approval token is created.
    from satou.core.capri_tool_shadow_cli_h36c6a import _catalog
    try:
        available = _catalog(settings)
    except (OSError, RuntimeError, ValueError, TypeError):
        emit("[H36-C6B] Katalog lokal tidak tersedia; no_request=true.")
        return True
    expected = synthetic_expected(review.intent)
    if expected not in available:
        emit("[H36-C6B] Tool tidak masuk izin lokal; no_request=true; " +
             "executed=false.")
        return True
    emit("[H36-C6B] Groq hanya menerima teks kanonik publik di atas " +
         "dan satu tool ID yang diizinkan. Tidak membaca desktop. " +
         "ZDR bukan izin otomatis. Tidak ada aksi komputer.")
    if approve("Ketik KIRIM INTENT AMAN untuk SATU request: ") != _CONFIRM:
        emit("[H36-C6B] Dibatalkan; no_request=true; executed=false.")
        return True
    # A second local permission check after human confirmation prevents a
    # changed settings or catalog from silently widening network scope.
    if _feature_state(settings) != "ready":
        emit("[H36-C6B] Izin berubah; no_request=true; executed=false.")
        return True
    try:
        if expected not in _catalog(settings):
            emit("[H36-C6B] Izin katalog berubah; no_request=true; executed=false.")
            return True
    except (OSError, RuntimeError, ValueError, TypeError):
        emit("[H36-C6B] Katalog tidak tersedia; no_request=true.")
        return True
    from satou.providers.groq_reviewed_shadow_h36c6b import request_reviewed_shadow
    try:
        response = request_reviewed_shadow(
            review, (expected,), feature_opt_in=True,
            per_request_consent=True, transport=transport, key=key)
        outcome, selected, reason = validate_reviewed_proposal(
            review, response, (expected,))
        emit(safe_reviewed_report(review, outcome, selected, reason))
    except GroqPreviewError as exc:
        # Never expose provider error body; only reviewed enum categories.
        safe_errors = frozenset({
            "missing_api_key", "authentication_failed",
            "model_or_account_forbidden", "rate_limited",
            "service_unavailable", "request_failed", "unexpected_status",
            "response_too_large", "network_unavailable", "invalid_response",
        })
        code = exc.category if exc.category in safe_errors else "provider_error"
        emit("[H36-C6B] Provider error=" + code +
             "; raw_user_uploaded=false; executed=false")
    except (PermissionError, TypeError, ValueError, OSError):
        emit("[H36-C6B] Request ditolak lokal; " +
             "raw_user_uploaded=false; executed=false.")
    return True
