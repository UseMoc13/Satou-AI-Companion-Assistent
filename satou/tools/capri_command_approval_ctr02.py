"""CTR-02C3: durable, request-bound, one-time local approval receipts.

This is a storage primitive, not a UI, consent store, or dispatcher. The trusted
local UI must call issue_approval only after the owner confirms the exact
request/tool/target shown on screen. Runtime integration consumes the opaque
handle once, then passes the returned ApprovalEvidence to CTR-02C2.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import math
from pathlib import Path
import re
import secrets
import sqlite3
import time

from satou.tools.capri_command_permission_ctr02 import (
    ApprovalEvidence, ValidatedScope,
)
from satou.tools.capri_command_policy_ctr02 import (
    POLICY_VERSION, policy_for,
)

STORE_FILENAME = "capri-command-approvals.sqlite3"
STORE_SCHEMA_VERSION = 1
MAX_PENDING = 2048
MAX_TTL_SECONDS = 120.0
DEFAULT_TTL_SECONDS = 30.0
_REQUEST_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\Z")
_SCOPE_KEY = re.compile(r"[a-z0-9][a-z0-9:._/-]{0,159}\Z")
_TOKEN = re.compile(r"[A-Za-z0-9_-]{40,100}\Z")
_APPROVAL_MODES = frozenset({"one_shot", "plan", "fresh"})


class ApprovalStoreError(RuntimeError):
    """The local approval ledger is unavailable or has an unsupported schema."""


@dataclass(frozen=True)
class ApprovalHandle:
    """Opaque bearer handle. Keep it in the local request context; never log it."""
    token: str = field(repr=False)


def _finite_number(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, TypeError, ValueError):
        return False


def _validated_binding(tool_id: object, request_id: object,
                       scope: object) -> tuple[object, str, str, str] | None:
    if type(tool_id) is not str or type(request_id) is not str:
        return None
    if not _REQUEST_ID.fullmatch(request_id):
        return None
    policy = policy_for(tool_id)
    if policy is None or policy.approval_mode not in _APPROVAL_MODES:
        return None
    if not isinstance(scope, ValidatedScope) or scope.validated is not True:
        return None
    if scope.kind != policy.scope_kind:
        return None
    if (type(scope.key) is not str or not _SCOPE_KEY.fullmatch(scope.key)
            or ".." in scope.key or "//" in scope.key):
        return None
    return policy, request_id, scope.key, policy.approval_mode


def _store_path(root: str | Path) -> Path:
    try:
        base = Path(root)
        data = base / "data"
        path = data / STORE_FILENAME
        if base.is_symlink() or data.is_symlink():
            raise ApprovalStoreError("approval_store_symlink")
        if path.is_symlink():
            raise ApprovalStoreError("approval_store_symlink")
        if path.exists() and not path.is_file():
            raise ApprovalStoreError("approval_store_not_file")
        return path
    except (OSError, TypeError, ValueError) as exc:
        if isinstance(exc, ApprovalStoreError):
            raise
        raise ApprovalStoreError("approval_store_path_invalid") from exc


def _connect(root: str | Path, *, create: bool) -> sqlite3.Connection:
    path = _store_path(root)
    connection: sqlite3.Connection | None = None
    try:
        if create:
            path.parent.mkdir(parents=True, exist_ok=True)
            path = _store_path(root)
        elif not path.is_file():
            raise ApprovalStoreError("approval_store_missing")
        connection = sqlite3.connect(str(path), timeout=1.0, isolation_level=None)
        connection.execute("PRAGMA busy_timeout=1000")
        connection.execute("PRAGMA journal_mode=DELETE")
        connection.execute("PRAGMA synchronous=FULL")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 0 and create:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS approvals (
                        token_hash TEXT PRIMARY KEY,
                        request_id TEXT NOT NULL,
                        tool_id TEXT NOT NULL,
                        scope_key TEXT NOT NULL,
                        policy_version TEXT NOT NULL,
                        approval_mode TEXT NOT NULL,
                        issued_at REAL NOT NULL,
                        expires_at REAL NOT NULL,
                        consumed_at REAL
                    )
                """)
                connection.execute("CREATE INDEX IF NOT EXISTS approvals_expiry ON approvals(expires_at)")
                connection.execute("PRAGMA user_version=1")
                connection.execute("COMMIT")
            except Exception:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                raise
        elif version != STORE_SCHEMA_VERSION:
            raise ApprovalStoreError("approval_store_schema_unsupported")
        return connection
    except ApprovalStoreError:
        if connection is not None:
            connection.close()
        raise
    except (OSError, sqlite3.Error, ValueError) as exc:
        if connection is not None:
            connection.close()
        raise ApprovalStoreError("approval_store_unavailable") from exc


def issue_approval(*, tool_id: str, request_id: str, scope: ValidatedScope,
                   confirmed: bool, root: str | Path, now: float | None = None,
                   ttl_seconds: float = DEFAULT_TTL_SECONDS) -> ApprovalHandle | None:
    """Mint only after trusted local UI confirmation of the exact displayed scope.

    confirmed must be literal True. This function does not display a prompt;
    callers must not derive confirmation from model output or a chat phrase.
    """
    if confirmed is not True:
        return None
    binding = _validated_binding(tool_id, request_id, scope)
    if binding is None or not _finite_number(ttl_seconds):
        return None
    policy, request_id, scope_key, approval_mode = binding
    issued_at = time.time() if now is None else now
    if not _finite_number(issued_at):
        return None
    ttl = float(ttl_seconds)
    if not 1.0 <= ttl <= MAX_TTL_SECONDS:
        return None
    issued = float(issued_at)
    expires = issued + ttl
    if not math.isfinite(expires):
        return None

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
    connection = _connect(root, create=True)
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "DELETE FROM approvals WHERE expires_at<=? OR consumed_at IS NOT NULL",
            (issued,),
        )
        count = connection.execute("SELECT COUNT(*) FROM approvals").fetchone()[0]
        if count >= MAX_PENDING:
            connection.execute("ROLLBACK")
            raise ApprovalStoreError("approval_store_capacity")
        connection.execute(
            """INSERT INTO approvals
               (token_hash,request_id,tool_id,scope_key,policy_version,
                approval_mode,issued_at,expires_at,consumed_at)
               VALUES (?,?,?,?,?,?,?,?,NULL)""",
            (token_hash, request_id, policy.tool_id, scope_key,
             POLICY_VERSION, approval_mode, issued, expires),
        )
        connection.execute("COMMIT")
        return ApprovalHandle(token)
    except ApprovalStoreError:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise
    except sqlite3.Error as exc:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise ApprovalStoreError("approval_issue_failed") from exc
    finally:
        connection.close()


def consume_approval(handle: ApprovalHandle, *, tool_id: str, request_id: str,
                     scope: ValidatedScope, root: str | Path,
                     now: float | None = None) -> ApprovalEvidence | None:
    """Atomically consume an exact unexpired handle once; never executes a tool.

    Wrong request/tool/scope attempts do not consume the rightful owner's
    handle. A successful consume is durable before evidence is returned.
    """
    if type(handle) is not ApprovalHandle or type(handle.token) is not str:
        return None
    if not _TOKEN.fullmatch(handle.token):
        return None
    binding = _validated_binding(tool_id, request_id, scope)
    if binding is None:
        return None
    policy, request_id, scope_key, approval_mode = binding
    instant = time.time() if now is None else now
    if not _finite_number(instant):
        return None
    instant = float(instant)
    token_hash = hashlib.sha256(handle.token.encode("ascii")).hexdigest()
    connection = _connect(root, create=False)
    try:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            """SELECT request_id,tool_id,scope_key,policy_version,
                      approval_mode,expires_at,consumed_at
               FROM approvals WHERE token_hash=?""",
            (token_hash,),
        ).fetchone()
        if row is None:
            connection.execute("ROLLBACK")
            return None
        saved_request, saved_tool, saved_scope, saved_policy, saved_mode, expiry, consumed = row
        if (consumed is not None or expiry <= instant
                or saved_request != request_id or saved_tool != policy.tool_id
                or saved_scope != scope_key or saved_policy != POLICY_VERSION
                or saved_mode != approval_mode):
            connection.execute("ROLLBACK")
            return None
        changed = connection.execute(
            """UPDATE approvals SET consumed_at=?
               WHERE token_hash=? AND consumed_at IS NULL AND expires_at>?""",
            (instant, token_hash, instant),
        ).rowcount
        if changed != 1:
            connection.execute("ROLLBACK")
            return None
        connection.execute("COMMIT")
        return ApprovalEvidence(
            accepted=True, request_id=request_id, tool_id=policy.tool_id,
            scope_key=scope_key, policy_version=POLICY_VERSION,
            approval_mode=approval_mode, expires_at=float(expiry),
        )
    except ApprovalStoreError:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise
    except (sqlite3.Error, TypeError, ValueError, OverflowError) as exc:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise ApprovalStoreError("approval_consume_failed") from exc
    finally:
        connection.close()


def revoke_approval(handle: ApprovalHandle, *, root: str | Path) -> bool:
    """Delete an unconsumed pending handle, e.g. when a local dialog is cancelled."""
    if type(handle) is not ApprovalHandle or type(handle.token) is not str:
        return False
    if not _TOKEN.fullmatch(handle.token):
        return False
    token_hash = hashlib.sha256(handle.token.encode("ascii")).hexdigest()
    connection = _connect(root, create=False)
    try:
        connection.execute("BEGIN IMMEDIATE")
        changed = connection.execute(
            "DELETE FROM approvals WHERE token_hash=? AND consumed_at IS NULL",
            (token_hash,),
        ).rowcount
        connection.execute("COMMIT")
        return changed == 1
    except (sqlite3.Error, ApprovalStoreError) as exc:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        if isinstance(exc, ApprovalStoreError):
            raise
        raise ApprovalStoreError("approval_revoke_failed") from exc
    finally:
        connection.close()
