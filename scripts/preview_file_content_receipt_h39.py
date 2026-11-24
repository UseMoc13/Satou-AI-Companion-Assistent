"""H39-C2a: real legacy local file read of a SYNTHETIC temporary text file.

No user workspace, no AI model, no memory, no screenshot, no network,
no cloud; the file contents are not printed or persisted.
"""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from satou.core.trusted_file_content_receipt_h39 import execute_approved_content_read
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry


def main(*, emit=print) -> int:
    emit("[H39-C2a] OFFLINE read-only temporary fixture, no AI, no cloud.")
    with TemporaryDirectory() as temp:
        workspace = Path(temp)
        (workspace / "demo.txt").write_text(
            "PUBLIC SYNTHETIC CONTENT\nAnother line.\n", encoding="utf-8",
        )
        registry = SafeToolRegistry(workspace)
        gateway = ToolPermissionGateway(
            registry, "read_workspace_file", {"path": "demo.txt"},
            available=lambda: True,
        )
        preview = gateway.preview
        consent = gateway.approve(preview, terminal_accepted=True)
        result = execute_approved_content_read(
            gateway, preview,
            scope=EvidenceScope("synthetic-session", "synthetic-turn", "satou"),
        )
        checks = (
            consent,
            result.outcome == "succeeded",
            result.bytes_read == len(
                "PUBLIC SYNTHETIC CONTENT\nAnother line.\n".encode("utf-8")
            ),
            result.lines_read == 2,
            result.read_receipt_during_turn and not result.read_receipt_after_turn,
            result.read_action_claim_supported
            and not result.semantic_contents_verified,
        )
        for i, passed in enumerate(checks, 1):
            emit(f"[H39-C2a] check={i} passed={str(passed).lower()}")
        passed = sum(checks)
        emit(f"[H39-C2a] checks={passed}/{len(checks)}; "
             "content not printed; revoked after turn; no cloud upload.")
        return int(passed != len(checks))


if __name__ == "__main__":
    raise SystemExit(main())
