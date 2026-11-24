"""H39-C3c1 offline preview: malformed second model response, no content logs.

Uses synthetic temp workspace, real permission gateway/registry, mocked
Ollama.chat only. No real network, memory or private file access.
"""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from satou.core.trusted_file_evidence_reply_h39 import execute_approved_evidence_reply
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.providers.ollama import Ollama
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry


def main(*, emit=print) -> int:
    emit("[H39-C3c1] OFFLINE private-safe shadow failure diagnostics; no network.")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "demo.txt").write_bytes(
            b"\xef\xbb\xbf" + b"Alpha beta gamma.\r\nPRIVATE-SECOND-LINE\r\n"
        )
        gateway = ToolPermissionGateway(
            SafeToolRegistry(root), "read_workspace_file",
            {"path": "demo.txt"}, available=lambda: True,
        )
        preview = gateway.preview
        approved = gateway.approve(preview, terminal_accepted=True)
        local = Ollama("http://127.0.0.1:11434")
        with patch.object(
            local, "chat",
            side_effect=[
                "Kutipan menjelaskan tiga huruf Yunani pertama.",
                '{"claim":"INVALID-SOURCE-CLAIM","verdict":"supported","source_line":1}',
            ],
        ) as model:
            result = execute_approved_evidence_reply(
                gateway, preview,
                scope=EvidenceScope("preview-session", "preview-turn", "satou"),
                quote="Alpha beta", question="Apa yang tertulis?", local=local,
                strict_grounding=True, shadow_claim_review=True,
            )
        checks = [
            approved,
            result.status == "succeeded" and result.matching_line == 1,
            result.excerpt == "Alpha beta gamma.",
            result.grounding_status == "fallback_unsupported",
            result.shadow_review_status == "invalid_response",
            result.shadow_invalid_reason == "claim_not_in_candidate",
            result.candidate_suppressed and result.local_interpretation == "",
            len(model.call_args_list) == 2
                and not result.receipt_after_turn
                and not result.semantic_truth_verified
                and "INVALID-SOURCE-CLAIM" not in str(result)
                and "PRIVATE-SECOND-LINE" not in str(result),
        ]
        for index, passed in enumerate(checks, 1):
            emit(f"[H39-C3c1] check={index} passed={str(passed).lower()}")
        passed = sum(checks)
        emit(f"[H39-C3c1] checks={passed}/{len(checks)}; "
             "reason-only diagnostics; fallback unchanged; receipt revoked.")
        return int(passed != len(checks))


if __name__ == "__main__":
    raise SystemExit(main())
