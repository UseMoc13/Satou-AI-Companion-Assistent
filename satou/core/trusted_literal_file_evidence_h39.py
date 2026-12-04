"""H39-C2b: approved local read + exact literal occurrence evidence (OFF).

An exact substring match is only an occurrence check, not semantic
entailment, authorship, factual truth, user memory or permission to quote
a file to an LLM. File bytes and the searched literal never leave the
local trusted adapter. No provider, history, SQLite or automatic tool calls.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from secrets import token_urlsafe

from satou.core.trusted_file_content_receipt_h39 import (
    _MAX_CONTENT_BYTES, _MAX_LINES, _object_no_duplicates,
    _preflight_bounded_file, _read_metadata,
)
from satou.core.trusted_workspace_listing_h39 import in_trusted_receipt_terminal_turn
from satou.evaluation.scoped_evidence_receipts_h39 import (
    EvidenceDomain, EvidenceScope, ExecutionStatus, ReceiptLedger,
)
from satou.tools.permission_gateway import ToolPermissionGateway, ToolPreview
from satou.tools.registry import SafeToolRegistry, ToolValidationError
from satou.tools.terminal_confirmation_s15 import require_exact_terminal_token

_PREFIX = "/tool-receipt match_file_quote "
_MAX_COMMAND = 550
_MAX_LITERAL_CHARS = 120
_MAX_LITERAL_BYTES = 240
_MAX_MATCHES = 999


@dataclass(frozen=True)
class LiteralEvidenceSummary:
    outcome: str                    # succeeded / failed
    bytes_read: int
    lines_read: int
    literal_occurrences: int
    first_matching_line: int        # 1-indexed, 0 when absent/failure
    read_receipt_during_turn: bool
    literal_supported_during_turn: bool
    receipt_after_turn: bool
    semantic_truth_verified: bool = False


def _validate_literal(quote: str) -> str:
    if (type(quote) is not str or not 1 <= len(quote) <= _MAX_LITERAL_CHARS
            or quote != quote.strip() or len(quote.splitlines()) != 1
            or any(ord(c) < 32 or ord(c) == 127 for c in quote)):
        raise ValueError("invalid literal")
    try:
        if len(quote.encode("utf-8")) > _MAX_LITERAL_BYTES:
            raise ValueError("literal too long")
    except UnicodeError as exc:
        raise ValueError("invalid unicode") from exc
    return quote


def parse_literal_command(command: str) -> dict[str, str]:
    """Exact source path + literal in one bounded, duplicate-free JSON."""
    if (type(command) is not str or not command.startswith(_PREFIX)
            or not len(_PREFIX) < len(command) <= _MAX_COMMAND
            or command != command.strip()
            or any(ord(ch) < 32 for ch in command)):
        raise ValueError("invalid literal evidence command")
    try:
        args = json.loads(
            command[len(_PREFIX):], object_pairs_hook=_object_no_duplicates,
        )
    except (ValueError, TypeError, RecursionError) as exc:
        raise ValueError("invalid JSON") from exc
    if type(args) is not dict or set(args) != {"path", "quote"}:
        raise ValueError("expected a path and a literal quote")
    path, quote = args["path"], args["quote"]
    if (type(path) is not str or not 1 <= len(path) <= 240
            or path != path.strip()
            or any(ord(c) < 32 for c in path)):
        raise ValueError("invalid relative path")
    return {"path": path, "quote": _validate_literal(quote)}


def _literal_metadata(content: str, literal: str) -> tuple[int, int]:
    """Exact, case-sensitive, single-line match; no normalization/fuzziness."""
    matches = 0
    first_line = 0
    for line_number, line in enumerate(content.splitlines(), 1):
        count = line.count(literal)
        if count and not first_line:
            first_line = line_number
        matches += count
        if matches > _MAX_MATCHES:
            raise ValueError("too many occurrences to cite")
    return matches, first_line


def execute_approved_literal_check(
    gateway: ToolPermissionGateway, preview: ToolPreview, *,
    scope: EvidenceScope, literal: str,
) -> LiteralEvidenceSummary:
    """One approved real read and an ephemeral same-turn occurrence check."""
    if (type(gateway) is not ToolPermissionGateway
            or type(preview) is not ToolPreview
            or gateway.preview is not preview
            or type(scope) is not EvidenceScope
            or preview.tool != "read_workspace_file"):
        raise ValueError("invalid trusted gateway or tool")
    args = preview.arguments
    if (type(args) is not dict or set(args) != {"path"}
            or type(args["path"]) is not str):
        raise ValueError("unexpected read parameters")
    # Validate the literal directly, avoiding JSON re-encoding of Unicode.
    # The approved immutable preview remains authoritative for the path.
    literal = _validate_literal(literal)

    ledger = ReceiptLedger()
    operation = ledger.begin_operation(
        scope, EvidenceDomain.FILE,
        approval_id="terminal-" + token_urlsafe(12),
        tool_id="read_workspace_file",
    )
    outcome = "failed"
    size = lines = matches = first_line = 0
    read_supported = literal_supported = False
    try:
        try:
            _preflight_bounded_file(gateway._registry, args["path"])
            result = gateway.execute(preview)
            size, lines = _read_metadata(result, args["path"])
            matches, first_line = _literal_metadata(result["content"], literal)
        except (ToolValidationError, ValueError, TypeError, OSError,
                UnicodeError, RuntimeError, OverflowError):
            ledger.finish_operation(operation, status=ExecutionStatus.FAILED)
            size = lines = matches = first_line = 0
        else:
            receipt = ledger.finish_operation(
                operation, status=ExecutionStatus.SUCCEEDED,
                source_ref="file:" + token_urlsafe(16),
            )
            outcome = "succeeded"
            read_supported = ledger.supports_operation(
                scope, EvidenceDomain.FILE,
                tool_id="read_workspace_file", receipt=receipt,
            )
            # Only one exact occurrence is an unambiguous literal span.
            # Never convert this boolean into a claim of factual truth.
            literal_supported = read_supported and matches == 1
    finally:
        ledger.end_turn(scope)

    return LiteralEvidenceSummary(
        outcome=outcome, bytes_read=size, lines_read=lines,
        literal_occurrences=matches, first_matching_line=first_line,
        read_receipt_during_turn=read_supported,
        literal_supported_during_turn=literal_supported,
        receipt_after_turn=ledger.supports_operation(
            scope, EvidenceDomain.FILE, tool_id="read_workspace_file",
        ),
    )


def handle_literal_file_evidence_command(command: str, ai, *, emit=print) -> bool:
    """Direct terminal-only slash command. Never available as a model tool."""
    if not command.startswith("/tool-receipt match_file_quote"):
        return False
    if not command.startswith(_PREFIX):
        emit('[Satou] Format: /tool-receipt match_file_quote {"path":"notes.txt","quote":"teks"}')
        return True
    if not in_trusted_receipt_terminal_turn():
        emit("[Satou] H39-C2b hanya untuk input langsung di terminal.")
        return True
    settings = getattr(ai, "settings", None)
    if (settings is None
            or getattr(settings, "literal_file_evidence_enabled", False) is not True):
        emit("[Satou] H39-C2b nonaktif. Set SATOU_LITERAL_FILE_EVIDENCE_ENABLED=true.")
        return True
    if getattr(settings, "assistant_enabled", False) is not True:
        emit("[Satou] Mode Assistant nonaktif; tidak ada file yang dibaca.")
        return True
    character = getattr(settings, "character_id", "")
    if character not in ("satou", "capri"):
        emit("[Satou] Karakter tidak didukung.")
        return True
    try:
        args = parse_literal_command(command)
        registry = SafeToolRegistry(settings.workspace)
        gateway = ToolPermissionGateway(
            registry, "read_workspace_file", {"path": args["path"]},
            available=lambda: getattr(settings, "assistant_enabled", False) is True,
        )
        preview = gateway.preview
    except (ToolValidationError, ValueError, TypeError, OSError):
        emit('[Satou] Format: /tool-receipt match_file_quote {"path":"notes.txt","quote":"teks"}')
        return True
    emit("[Satou] Periksa kemunculan teks persis dalam file: "
         + json.dumps(args["path"], ensure_ascii=True))
    emit("[Satou] Pembacaan lokal maksimum "
         + str(_MAX_CONTENT_BYTES // 1024) + " KiB / " + str(_MAX_LINES)
         + " baris. Teks pencarian dan isi file tidak ditampilkan, tidak "
         "disimpan ke memori Satou, dan tidak dikirim ke Groq.")
    accepted = require_exact_terminal_token(
        "Setujui baca file dan pencocokan literal satu kali ini? ketik YA: "
    )
    if not gateway.approve(preview, terminal_accepted=accepted):
        emit("[Satou] Tidak disetujui; file tidak dibaca.")
        return True

    scope = EvidenceScope(
        session_id="session-" + token_urlsafe(12),
        turn_id="turn-" + token_urlsafe(12),
        character_id=character,
    )
    summary = execute_approved_literal_check(
        gateway, preview, scope=scope, literal=args["quote"],
    )
    emit(
        "[Satou] H39-C2b literal evidence: outcome=" + summary.outcome
        + "; bytes=" + str(summary.bytes_read)
        + "; lines=" + str(summary.lines_read)
        + "; literal_occurrences=" + str(summary.literal_occurrences)
        + "; first_matching_line=" + str(summary.first_matching_line)
        + "; exact_unique_span="
        + str(summary.literal_supported_during_turn).lower()
        + "; read_receipt=" + str(summary.read_receipt_during_turn).lower()
        + "; after_turn=" + str(summary.receipt_after_turn).lower()
        + "; semantic_truth_verified="
        + str(summary.semantic_truth_verified).lower()
        + "; no cloud upload."
    )
    return True
