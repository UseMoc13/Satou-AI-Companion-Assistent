"""H39-C2b: offline literal evidence preview, synthetic temporary workspace.

Executes one real existing read_workspace_file tool under an in-process
synthetic approval. Does not read the user's workspace, contact LLM/cloud,
retain/print file content, or grant tool permissions to the model.
"""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from satou.core.trusted_literal_file_evidence_h39 import execute_approved_literal_check
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry


def main(*, emit=print) -> int:
    emit("[H39-C2b] OFFLINE synthetic local-only literal matching; no cloud.")
    with TemporaryDirectory() as temp:
        workspace = Path(temp)
        (workspace / "demo.txt").write_text(
            "Alpha beta gamma.\nSecond sample line.\n", encoding="utf-8",
        )
        registry = SafeToolRegistry(workspace)
        gateway = ToolPermissionGateway(
            registry, "read_workspace_file", {"path": "demo.txt"},
            available=lambda: True,
        )
        preview = gateway.preview
        approved = gateway.approve(preview, terminal_accepted=True)
        summary = execute_approved_literal_check(
            gateway, preview,
            scope=EvidenceScope("synthetic-session", "synthetic-turn", "satou"),
            literal="beta gamma",
        )
        checks = [
            approved,
            summary.outcome == "succeeded",
            summary.lines_read == 2,
            summary.literal_occurrences == 1,
            summary.first_matching_line == 1,
            summary.read_receipt_during_turn
                and summary.literal_supported_during_turn,
            not summary.receipt_after_turn and not summary.semantic_truth_verified,
        ]
        for index, passed in enumerate(checks, 1):
            emit(f"[H39-C2b] check={index} passed={str(passed).lower()}")
        total = sum(checks)
        emit(f"[H39-C2b] checks={total}/{len(checks)}; "
             "literal contents never printed; receipt revoked after turn.")
        return int(total != len(checks))


if __name__ == "__main__":
    raise SystemExit(main())
