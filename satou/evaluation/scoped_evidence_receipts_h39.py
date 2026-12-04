"""H39-C0: in-memory, turn-scoped provenance contract for future tool adapters.

This module performs NO tool execution, permission decision, model inference,
screen/file/audio/camera capture, network call, persistence, or cloud upload.

A receipt records a claimed *runtime operation outcome*, NOT verified contents
or factual truth. In a future integration, only the trusted executor/approval
layer may call begin_operation()/finish_operation(); never expose these calls to
model prose, user-supplied JSON, or an untrusted tool output. An approval_id is
correlation metadata, not proof of user consent.

Crucially, caller-constructed Evidence objects or dictionaries with
"verified": true cannot pass this ledger's object-identity check.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re
from secrets import token_urlsafe


class EvidenceDomain(str, Enum):
    SCREEN = "screen"
    CAMERA = "camera"
    FILE = "file"
    WEB = "web"
    AUDIO = "audio"
    AVATAR = "avatar"


class ExecutionStatus(str, Enum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,79}\Z", re.ASCII)
_SOURCE_SUFFIX = re.compile(r"[A-Za-z0-9_-]{8,64}\Z", re.ASCII)
_MAX_RECORDS = 64


def _require_id(value: str, field_name: str) -> None:
    if type(value) is not str or _ID.fullmatch(value) is None:
        raise ValueError(field_name + " must be a bounded opaque identifier")


@dataclass(frozen=True)
class EvidenceScope:
    session_id: str
    turn_id: str
    character_id: str

    def __post_init__(self):
        _require_id(self.session_id, "session_id")
        _require_id(self.turn_id, "turn_id")
        if self.character_id not in ("satou", "capri"):
            raise ValueError("unknown managed character")


@dataclass(frozen=True)
class PendingOperation:
    """A local operation record, *not* authority to start the tool."""
    operation_id: str
    scope: EvidenceScope
    domain: EvidenceDomain
    approval_id: str
    tool_id: str = ""


@dataclass(frozen=True)
class RuntimeReceipt:
    """Outcome metadata issued by a specific ledger instance.

    A completed operation is insufficient to prove what was on the screen,
    what a webpage said, or whether a memory is factually correct.
    """
    receipt_id: str
    operation_id: str
    scope: EvidenceScope
    domain: EvidenceDomain
    status: ExecutionStatus
    source_ref: str = ""
    tool_id: str = ""


class ReceiptLedger:
    """One-process, bounded, explicit lifecycle; no durable/private payloads."""

    def __init__(self):
        self._pending: dict[str, PendingOperation] = {}
        self._receipts: dict[str, RuntimeReceipt] = {}
        self._active_scope: EvidenceScope | None = None
        self._closed: bool = False

    def begin_operation(
        self, scope: EvidenceScope, domain: EvidenceDomain,
        *, approval_id: str, tool_id: str = "",
    ) -> PendingOperation:
        """Trusted runtime adapter only: record an ALREADY-authorized action.

        This function does not itself verify or obtain an authorization.
        """
        if type(scope) is not EvidenceScope or type(domain) is not EvidenceDomain:
            raise TypeError("typed scope and domain required")
        _require_id(approval_id, "approval_id")
        if type(tool_id) is not str:
            raise TypeError("tool_id must be a plain string")
        if tool_id:
            _require_id(tool_id, "tool_id")
        if self._closed:
            raise ValueError("closed ledger cannot start another operation")
        if self._active_scope is not None and scope != self._active_scope:
            raise ValueError("one receipt ledger can serve only one turn and character")
        if len(self._pending) + len(self._receipts) >= _MAX_RECORDS:
            raise ValueError("in-memory receipt capacity reached")
        if self._active_scope is None:
            self._active_scope = scope
        operation_id = token_urlsafe(18)
        operation = PendingOperation(operation_id, scope, domain, approval_id,
                                     tool_id)
        self._pending[operation_id] = operation
        return operation

    def finish_operation(
        self, operation: PendingOperation, *,
        status: ExecutionStatus, source_ref: str = "",
    ) -> RuntimeReceipt:
        """Trusted runtime adapter only: record its actual completion outcome.

        source_ref must be opaque (e.g. screen:shot-0001), NEVER a path,
        screenshot body, URL, OCR, device metadata or tool result payload.
        """
        if type(operation) is not PendingOperation or type(status) is not ExecutionStatus:
            raise TypeError("typed operation and execution status required")
        if self._pending.get(operation.operation_id) is not operation:
            raise ValueError("unknown, forged, replayed or completed operation")
        if self._closed or operation.scope != self._active_scope:
            raise ValueError("turn has ended or operation scope changed")
        if status is ExecutionStatus.SUCCEEDED:
            if (type(source_ref) is not str or ":" not in source_ref
                    or source_ref.split(":", 1)[0] != operation.domain.value
                    or _SOURCE_SUFFIX.fullmatch(source_ref.split(":", 1)[1]) is None):
                raise ValueError("success requires matching opaque domain source ref")
        elif source_ref:
            raise ValueError("failed or cancelled operations have no evidence source")
        receipt = RuntimeReceipt(
            receipt_id=token_urlsafe(18),
            operation_id=operation.operation_id,
            scope=operation.scope,
            domain=operation.domain,
            status=status,
            source_ref=source_ref,
            tool_id=operation.tool_id,
        )
        del self._pending[operation.operation_id]
        self._receipts[receipt.receipt_id] = receipt
        return receipt

    def supports_operation(
        self, scope: EvidenceScope, domain: EvidenceDomain, *,
        receipt: RuntimeReceipt | None = None,
        tool_id: str | None = None,
    ) -> bool:
        """Only matching successful operations are recorded, not content truth."""
        if type(scope) is not EvidenceScope or type(domain) is not EvidenceDomain:
            return False
        if tool_id is not None and type(tool_id) is not str:
            return False
        if self._closed or self._active_scope != scope:
            return False
        if receipt is not None:
            return self._matches(receipt, scope, domain, tool_id)
        return any(
            self._matches(candidate, scope, domain, tool_id)
            for candidate in self._receipts.values()
        )

    def _matches(
        self, receipt: RuntimeReceipt, scope: EvidenceScope,
        domain: EvidenceDomain, tool_id: str | None = None,
    ) -> bool:
        return (
            type(receipt) is RuntimeReceipt
            and self._receipts.get(receipt.receipt_id) is receipt
            and receipt.scope == scope
            and receipt.domain is domain
            and (tool_id is None or receipt.tool_id == tool_id)
            and receipt.status is ExecutionStatus.SUCCEEDED
            and bool(receipt.source_ref)
        )

    def end_turn(self, scope: EvidenceScope) -> None:
        """Revoke all turn results and close this single-turn ledger."""
        if type(scope) is not EvidenceScope:
            raise TypeError("typed scope required")
        if self._active_scope is not None and scope != self._active_scope:
            raise ValueError("cannot close a different turn")
        self._pending.clear()
        self._receipts.clear()
        self._active_scope = scope
        self._closed = True

    def reset(self) -> None:
        """Discard all proof metadata; never preserves a verified receipt."""
        self._pending.clear()
        self._receipts.clear()
        self._active_scope = None
        self._closed = False

    def stats(self) -> tuple[int, int]:
        """Anonymous counts only. Do not serialize receipts or identifiers."""
        return len(self._pending), len(self._receipts)


_CLAIM_FLAGS = {
    "possible_web_action_without_receipt": EvidenceDomain.WEB,
    "possible_screen_claim_without_receipt": EvidenceDomain.SCREEN,
    "possible_audio_claim_without_receipt": EvidenceDomain.AUDIO,
    "possible_avatar_activity_without_state": EvidenceDomain.AVATAR,
}

_CAMERA_CLAIM = re.compile(
    r"\b(?:aku|saya)\s+(?:(?:sudah|tadi|baru)\s+)?"
    r"(?:melihat|lihat|memeriksa|mengecek|mengakses)\s+"
    r"(?:hasil\s+)?(?:kamera|camera|webcam)(?:mu|\s+kamu)?\b", re.I,
)
_FILE_CLAIM = re.compile(
    r"\b(?:aku|saya)\s+(?:(?:sudah|tadi|baru)\s+)?"
    r"(?:membaca|baca|membuka|buka|memeriksa|mengecek)\s+"
    r"(?:isi\s+)?(?:file|berkas|dokumen)(?:mu|\s+kamu)?\b", re.I,
)
_QUOTED_START = re.compile(
    r"^\s*(?:[\"“']|contoh\s+kalimat\s*:|misalnya\s*:|dalam\s+cerita\s+fiksi\b)",
    re.I,
)


def review_scoped_operation_claims(
    answer: str, ledger: ReceiptLedger, scope: EvidenceScope,
) -> tuple[str, ...]:
    """Diagnostic-only comparison of action *claims* and matching receipts.

    Read-only; does not upgrade evidence, rewrite answers, or confirm facts.
    A matching screen receipt is NOT evidence of a web search or file read.
    """
    if type(answer) is not str or type(ledger) is not ReceiptLedger \
            or type(scope) is not EvidenceScope:
        raise TypeError("typed answer, ledger and scope required")
    if _QUOTED_START.match(answer):
        return ()
    from satou.evaluation.evidence_boundaries_h39 import review_evidence_boundaries
    existing = review_evidence_boundaries(answer)
    flags = [
        flag for flag in existing
        if flag in _CLAIM_FLAGS
        and not ledger.supports_operation(scope, _CLAIM_FLAGS[flag])
    ]
    if (_CAMERA_CLAIM.search(answer) and
            not ledger.supports_operation(scope, EvidenceDomain.CAMERA)):
        flags.append("possible_camera_claim_without_receipt")
    if _FILE_CLAIM.search(answer) and not (
        ledger.supports_operation(
            scope, EvidenceDomain.FILE, tool_id="read_workspace_file"
        ) or ledger.supports_operation(
            scope, EvidenceDomain.FILE, tool_id=""
        )
    ):
        # A directory listing does not prove file contents were read.
        flags.append("possible_file_claim_without_receipt")
    return tuple(dict.fromkeys(flags))
