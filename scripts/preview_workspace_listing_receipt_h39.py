"""H39-C1: preview real existing workspace_files tool on synthetic tempfiles.

Does not read the user's actual workspace, invoke a model, use the web,
access screen/camera/memory, or contact cloud providers. Writes ONLY a
throwaway two-file workspace via TemporaryDirectory.
"""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from satou.core.trusted_workspace_listing_h39 import (
    execute_approved_workspace_listing,
)
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry


def main(*, emit=print) -> int:
    emit("[H39-C1] OFFLINE synthetic workspace; no real workspace/cloud/tool escalation.")
    with TemporaryDirectory() as directory:
        workspace = Path(directory)
        (workspace / "demo.txt").write_text("Synthetic test content", encoding="utf-8")
        (workspace / "other.py").write_text("print(42)", encoding="utf-8")
        registry = SafeToolRegistry(workspace)
        gateway = ToolPermissionGateway(
            registry, "workspace_files", {},
            available=lambda: True,
        )
        preview = gateway.preview
        approval = gateway.approve(preview, terminal_accepted=True)
        summary = execute_approved_workspace_listing(
            gateway, preview,
            scope=EvidenceScope("synthetic-session", "synthetic-turn", "satou"),
        )
        checks = [
            approval,
            summary.outcome == "succeeded",
            summary.file_count == 2,
            summary.verified_this_turn and not summary.verified_after_turn,
            not summary.contents_claim_supported,
        ]
        for number, passed in enumerate(checks, 1):
            emit("[H39-C1] check=" + str(number)
                 + " passed=" + str(passed).lower())
        matched = sum(checks)
        emit("[H39-C1] checks=" + str(matched) + "/" + str(len(checks))
             + "; receipt immediately revoked; names/contents never exported.")
        return int(matched != len(checks))


if __name__ == "__main__":
    raise SystemExit(main())
