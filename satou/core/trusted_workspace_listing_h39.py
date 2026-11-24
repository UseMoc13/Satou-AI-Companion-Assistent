"""H39-C1 — One explicitly approved workspace listing with a scoped receipt.

This is an opt-in terminal-only adapter for the ALREADY EXISTING read-only
workspace_files tool. No cloud, LLM, screenshots, file contents, user memory,
new tool permissions, persistence or automatic background processing.

A receipt proves ONLY that the trusted local ToolPermissionGateway executed
the listing successfully during this one turn. It does not prove contents of
any file, nor that every listed path is safe, accurate or a regular file.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from secrets import token_urlsafe

from satou.evaluation.scoped_evidence_receipts_h39 import (
    EvidenceDomain, EvidenceScope, ExecutionStatus, ReceiptLedger,
    review_scoped_operation_claims,
)
from satou.tools.permission_gateway import ToolPermissionGateway, ToolPreview
from satou.tools.registry import SafeToolRegistry, ToolValidationError

_COMMAND = "/tool-receipt workspace_files"
_TERMINAL_RECEIPT_SCOPE = ContextVar("satou_trusted_workspace_receipt_terminal", default=False)


@contextmanager
def trusted_receipt_terminal_turn():
    """Only the real CLI input branch enters this one-turn source scope."""
    token = _TERMINAL_RECEIPT_SCOPE.set(True)
    try:
        yield
    finally:
        _TERMINAL_RECEIPT_SCOPE.reset(token)


def in_trusted_receipt_terminal_turn() -> bool:
    return _TERMINAL_RECEIPT_SCOPE.get() is True


@dataclass(frozen=True)
class ListingReceiptSummary:
    outcome: str   # succeeded | failed
    file_count: int
    truncated: bool
    verified_this_turn: bool
    verified_after_turn: bool
    contents_claim_supported: bool


def _count_listing(result: object) -> tuple[int, bool]:
    """Check result contract without echoing names or result payloads."""
    if type(result) is not dict or set(result) not in (
        {"files"}, {"files", "truncated"},
    ):
        raise ValueError("Invalid workspace listing result")
    names = result["files"]
    if type(names) is not list or len(names) > 100:
        raise ValueError("Invalid listing data")
    for name in names:
        if (type(name) is not str or not 1 <= len(name) <= 255
                or name in {".", ".."}
                or "/" in name or "\\" in name
                or any(ord(ch) < 32 for ch in name)):
            raise ValueError("Invalid filename")
    truncated = result.get("truncated", False)
    if type(truncated) is not bool:
        raise ValueError("Invalid truncated field")
    return len(names), truncated


def execute_approved_workspace_listing(
    gateway: ToolPermissionGateway, preview: ToolPreview, *,
    scope: EvidenceScope,
) -> ListingReceiptSummary:
    """The gateway's already-approved immutable preview must be consumed.

    Call only after an explicit terminal decision has been applied to
    gateway.approve(). A plain bool, a model claim, or an approval_id alone
    cannot cause execution because gateway.execute() rechecks consent.
    """
    if (type(gateway) is not ToolPermissionGateway
            or type(preview) is not ToolPreview
            or gateway.preview is not preview
            or type(scope) is not EvidenceScope
            or preview.tool != "workspace_files"
            or preview.arguments != {}):
        raise ValueError("Only the approved workspace_files preview is supported")
    ledger = ReceiptLedger()
    operation = ledger.begin_operation(
        scope, EvidenceDomain.FILE, approval_id="terminal-" + token_urlsafe(12),
        tool_id="workspace_files",
    )
    outcome = "failed"
    count = 0
    truncated = False
    before = False
    content_supported = False
    try:
        try:
            # This is the REAL allowlisted local tool, through the existing
            # one-use consent gateway, not a fake receipt or model-generated act.
            result = gateway.execute(preview)
            count, truncated = _count_listing(result)
        except (ToolValidationError, ValueError, TypeError, OSError,
                UnicodeError, RuntimeError):
            ledger.finish_operation(
                operation, status=ExecutionStatus.FAILED,
            )
        else:
            receipt = ledger.finish_operation(
                operation, status=ExecutionStatus.SUCCEEDED,
                source_ref="file:" + token_urlsafe(16),
            )
            outcome = "succeeded"
            before = ledger.supports_operation(
                scope, EvidenceDomain.FILE, tool_id="workspace_files",
                receipt=receipt,
            )
            # This is the critical proof distinction: listing names does
            # not support the claim that Satou has read any file *contents*.
            content_supported = (
                "possible_file_claim_without_receipt"
                not in review_scoped_operation_claims(
                    "Aku sudah membaca isi file kamu.", ledger, scope,
                )
            )
    finally:
        ledger.end_turn(scope)
    return ListingReceiptSummary(
        outcome=outcome, file_count=count, truncated=truncated,
        verified_this_turn=before,
        verified_after_turn=ledger.supports_operation(
            scope, EvidenceDomain.FILE, tool_id="workspace_files",
        ),
        contents_claim_supported=content_supported,
    )


def handle_workspace_receipt_command(command: str, ai, *, emit=print) -> bool:
    """Only the trusted typed-CLI dispatcher should call this handler."""
    if not (command == "/tool-receipt"
            or command.startswith("/tool-receipt ")):
        return False
    if command != _COMMAND:
        emit("[Satou] Format: /tool-receipt workspace_files")
        return True
    if not in_trusted_receipt_terminal_turn():
        emit("[Satou] H39-C1 hanya untuk perintah langsung di terminal.")
        return True
    settings = getattr(ai, "settings", None)
    if settings is None or getattr(settings, "workspace_receipts_enabled", False) is not True:
        emit("[Satou] H39-C1 nonaktif. Set SATOU_WORKSPACE_RECEIPTS_ENABLED=true.")
        return True
    if getattr(settings, "assistant_enabled", False) is not True:
        emit("[Satou] Mode Assistant nonaktif. Tool tidak dijalankan.")
        return True
    character_id = getattr(settings, "character_id", "")
    if character_id not in ("satou", "capri"):
        emit("[Satou] Karakter tidak dikenal. Tool tidak dijalankan.")
        return True
    registry = SafeToolRegistry(settings.workspace)
    try:
        gateway = ToolPermissionGateway(
            registry, "workspace_files", {},
            available=lambda: getattr(settings, "assistant_enabled", False) is True,
        )
    except (ToolValidationError, ValueError, TypeError):
        emit("[Satou] Tool tidak tersedia; tidak dijalankan.")
        return True
    preview = gateway.preview
    emit("[Satou] Permintaan baca-saja: daftar nama file workspace. "
         "Receipt hanya menyimpan status dan ID acak, bukan nama/isi file. "
         "Tidak ada data dikirim ke Groq.")
    from satou.tools.terminal_confirmation_s15 import require_exact_terminal_token
    accepted = require_exact_terminal_token(
        "Setujui workspace_files untuk giliran ini? ketik YA: "
    )
    if not gateway.approve(preview, terminal_accepted=accepted):
        emit("[Satou] Tidak disetujui; tidak ada tool atau receipt yang dijalankan.")
        return True

    scope = EvidenceScope(
        session_id="session-" + token_urlsafe(12),
        turn_id="turn-" + token_urlsafe(12),
        character_id=character_id,
    )
    summary = execute_approved_workspace_listing(
        gateway, preview, scope=scope,
    )
    emit(
        "[Satou] H39-C1 workspace_files: outcome=" + summary.outcome
        + "; files=" + str(summary.file_count)
        + "; truncated=" + str(summary.truncated).lower()
        + "; scoped_receipt=" + str(summary.verified_this_turn).lower()
        + "; after_turn=" + str(summary.verified_after_turn).lower()
        + "; file_contents_supported="
        + str(summary.contents_claim_supported).lower()
        + "; no cloud upload."
    )
    return True
