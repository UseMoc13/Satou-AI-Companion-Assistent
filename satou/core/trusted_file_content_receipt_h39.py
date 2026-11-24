"""H39-C2a: bounded read_workspace_file -> ephemeral operation receipt.

Explicit opt-in, direct CLI origin, exact one-use ToolPermissionGateway grant.
No content or path is stored in the ledger, history, SQLite or cloud messages.
The text exists transiently as the legacy SafeToolRegistry result and is
discarded after its size/shape are checked. Python does not guarantee
in-memory zeroization. A receipt proves an authorized read operation only,
NOT truth, semantic entailment, or authorization to disclose file text.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from secrets import token_urlsafe

from satou.core.trusted_workspace_listing_h39 import in_trusted_receipt_terminal_turn
from satou.evaluation.scoped_evidence_receipts_h39 import (
    EvidenceDomain, EvidenceScope, ExecutionStatus, ReceiptLedger,
    review_scoped_operation_claims,
)
from satou.tools.permission_gateway import ToolPermissionGateway, ToolPreview
from satou.tools.registry import SafeToolRegistry, ToolValidationError
from satou.tools.terminal_confirmation_s15 import require_exact_terminal_token

_PREFIX = "/tool-receipt read_workspace_file "
_COMMAND_NAME = "/tool-receipt read_workspace_file"
_MAX_COMMAND_CHARS = 512
_MAX_CONTENT_BYTES = 16 * 1024
_MAX_LINES = 400
_SUFFIXES = frozenset({".txt", ".md", ".py", ".json", ".csv", ".log"})


@dataclass(frozen=True)
class FileReadReceiptSummary:
    outcome: str  # succeeded | failed
    bytes_read: int
    lines_read: int
    read_receipt_during_turn: bool
    read_receipt_after_turn: bool
    read_action_claim_supported: bool
    semantic_contents_verified: bool = False


def _object_no_duplicates(pairs):
    data = {}
    for name, value in pairs:
        if name in data:
            raise ValueError("duplicate parameter")
        data[name] = value
    return data


def parse_read_receipt_command(command: str) -> dict:
    """Only accept one bounded JSON path argument; fail closed otherwise."""
    if (type(command) is not str
            or not command.startswith(_PREFIX)
            or not len(_PREFIX) < len(command) <= _MAX_COMMAND_CHARS
            or command != command.strip()
            or any(ord(ch) < 32 for ch in command)):
        raise ValueError("invalid receipt command")
    raw = command[len(_PREFIX):]
    try:
        args = json.loads(raw, object_pairs_hook=_object_no_duplicates)
    except (ValueError, TypeError, RecursionError) as exc:
        raise ValueError("invalid read parameters") from exc
    if type(args) is not dict or set(args) != {"path"}:
        raise ValueError("only path parameter is supported")
    path = args["path"]
    if (type(path) is not str or not 1 <= len(path) <= 240
            or path != path.strip()
            or any(ord(ch) < 32 for ch in path)):
        raise ValueError("invalid path")
    return {"path": path}


def _preflight_bounded_file(registry: SafeToolRegistry, path: str) -> None:
    """Additional narrow restrictions; legacy reader still revalidates.

    This metadata check occurs only *after* explicit approval. Reject
    symlinks, absolute/escaped paths, nonregular files and large files.
    Another local process may alter files between stat and read; the legacy
    reader independently repeats confinement and the returned size is
    checked again before a success receipt is ever issued.
    """
    base = registry.workspace
    candidate = base / path
    if not candidate.resolve().is_relative_to(base):
        raise ValueError("outside workspace")
    current: Path = base
    for part in candidate.relative_to(base).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("symlink not allowed")
    if (not candidate.is_file() or candidate.suffix.lower() not in _SUFFIXES
            or candidate.stat().st_size > _MAX_CONTENT_BYTES):
        raise ValueError("unsupported or oversized file")


def _read_metadata(result: object, path: str) -> tuple[int, int]:
    """Do not return or persist content; validate actual bytes and lines."""
    if type(result) is not dict or set(result) != {"path", "content"}:
        raise ValueError("unexpected reader response")
    if result["path"] != path or type(result["content"]) is not str:
        raise ValueError("reader provenance mismatch")
    text = result["content"]
    if "\x00" in text:
        raise ValueError("binary-like response")
    size = len(text.encode("utf-8"))
    if size > _MAX_CONTENT_BYTES:
        raise ValueError("returned content exceeds evidence limit")
    lines = text.count("\n") + int(bool(text) and not text.endswith("\n"))
    if lines > _MAX_LINES:
        raise ValueError("too many lines")
    return size, lines


def execute_approved_content_read(
    gateway: ToolPermissionGateway, preview: ToolPreview, *,
    scope: EvidenceScope,
) -> FileReadReceiptSummary:
    """Use previously authorized gateway; exact immutable preview required.

    Caller must use separate terminal approval. A bare approval_id or a
    caller-constructed receipt is not proof of consent or execution.
    """
    if (type(gateway) is not ToolPermissionGateway
            or type(preview) is not ToolPreview
            or gateway.preview is not preview
            or type(scope) is not EvidenceScope
            or preview.tool != "read_workspace_file"):
        raise ValueError("invalid trusted content-read boundary")
    args = preview.arguments
    if (type(args) is not dict or set(args) != {"path"}
            or type(args["path"]) is not str):
        raise ValueError("wrong reader parameters")
    ledger = ReceiptLedger()
    operation = ledger.begin_operation(
        scope, EvidenceDomain.FILE,
        approval_id="terminal-" + token_urlsafe(12),
        tool_id="read_workspace_file",
    )
    size = lines = 0
    during = claim_supported = False
    outcome = "failed"
    try:
        try:
            _preflight_bounded_file(gateway._registry, args["path"])
            result = gateway.execute(preview)
            size, lines = _read_metadata(result, args["path"])
        except (ToolValidationError, TypeError, ValueError, OSError,
                UnicodeError, RuntimeError, OverflowError):
            ledger.finish_operation(operation, status=ExecutionStatus.FAILED)
            size = lines = 0
        else:
            receipt = ledger.finish_operation(
                operation, status=ExecutionStatus.SUCCEEDED,
                source_ref="file:" + token_urlsafe(16),
            )
            outcome = "succeeded"
            during = ledger.supports_operation(
                scope, EvidenceDomain.FILE,
                receipt=receipt, tool_id="read_workspace_file",
            )
            # Verifies only a reading ACTION, not the semantics of contents.
            claim_supported = (
                "possible_file_claim_without_receipt"
                not in review_scoped_operation_claims(
                    "Aku sudah membaca isi file kamu.", ledger, scope,
                )
            )
        finally:
            # Do not retain file result beyond local validation. Python may
            # leave copies in memory; this is NOT guaranteed sanitization.
            pass
    finally:
        ledger.end_turn(scope)
    return FileReadReceiptSummary(
        outcome=outcome, bytes_read=size, lines_read=lines,
        read_receipt_during_turn=during,
        read_receipt_after_turn=ledger.supports_operation(
            scope, EvidenceDomain.FILE, tool_id="read_workspace_file",
        ),
        read_action_claim_supported=claim_supported,
    )


def handle_content_receipt_command(command: str, ai, *, emit=print) -> bool:
    """Direct terminal command only, no autonomous or model-driven calls."""
    if not (command == _COMMAND_NAME or command.startswith(_COMMAND_NAME + " ")):
        return False
    if not in_trusted_receipt_terminal_turn():
        emit("[Satou] H39-C2a hanya untuk input langsung di terminal.")
        return True
    settings = getattr(ai, "settings", None)
    if (settings is None
            or getattr(settings, "file_content_receipts_enabled", False) is not True):
        emit("[Satou] H39-C2a nonaktif. Set SATOU_FILE_CONTENT_RECEIPTS_ENABLED=true.")
        return True
    if getattr(settings, "assistant_enabled", False) is not True:
        emit("[Satou] Mode Assistant nonaktif. Tool tidak dijalankan.")
        return True
    character = getattr(settings, "character_id", "")
    if character not in ("satou", "capri"):
        emit("[Satou] Karakter tidak valid. Tool tidak dijalankan.")
        return True
    try:
        args = parse_read_receipt_command(command)
        registry = SafeToolRegistry(settings.workspace)
        gateway = ToolPermissionGateway(
            registry, "read_workspace_file", args,
            available=lambda: getattr(settings, "assistant_enabled", False) is True,
        )
        preview = gateway.preview
    except (ToolValidationError, ValueError, TypeError, OSError):
        emit('[Satou] Format: /tool-receipt read_workspace_file {"path":"notes.txt"}')
        return True

    # Preview an escaped path BEFORE asking YA, so approval isn't blind.
    # Do not copy path into receipt, result status or chat history.
    emit("[Satou] Target file relatif: " + json.dumps(
        preview.arguments["path"], ensure_ascii=True,
    ))
    emit("[Satou] Akan membaca isi file lokal (maksimal 16 KiB / 400 baris). "
         "Receipt hanya merekam ukuran, jumlah baris dan keberhasilan operasi. "
         "Isi file tidak ditampilkan atau dikirim ke AI/cloud.")
    accepted = require_exact_terminal_token(
        "Setujui read_workspace_file untuk satu giliran ini? ketik YA: "
    )
    if not gateway.approve(preview, terminal_accepted=accepted):
        emit("[Satou] Tidak disetujui; file tidak dibaca.")
        return True

    scope = EvidenceScope(
        session_id="session-" + token_urlsafe(12),
        turn_id="turn-" + token_urlsafe(12),
        character_id=character,
    )
    summary = execute_approved_content_read(gateway, preview, scope=scope)
    emit(
        "[Satou] H39-C2a read_workspace_file: outcome=" + summary.outcome
        + "; bytes=" + str(summary.bytes_read)
        + "; lines=" + str(summary.lines_read)
        + "; scoped_receipt=" + str(summary.read_receipt_during_turn).lower()
        + "; after_turn=" + str(summary.read_receipt_after_turn).lower()
        + "; read_action_supported="
        + str(summary.read_action_claim_supported).lower()
        + "; semantic_contents_verified="
        + str(summary.semantic_contents_verified).lower()
        + "; no cloud upload."
    )
    return True
