"""H39-C3b: OFFLINE strict evidence answer review on temporary test file.

One real approved read via existing SafeToolRegistry, mocked local Qwen.
Does not touch user workspace, network, cloud, saved memories, or history.
The model's invented Greek-alphabet claim must NOT reach the output.
"""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from satou.core.trusted_file_evidence_reply_h39 import execute_approved_evidence_reply
from satou.evaluation.extractive_answer_grounding_h39 import review_extractive_answer
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.providers.ollama import Ollama
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry


def main(*, emit=print) -> int:
    emit("[H39-C3b] OFFLINE synthetic approved read + fake local Qwen; no cloud.")
    with TemporaryDirectory() as tmp:
        workspace = Path(tmp)
        (workspace / "demo.txt").write_bytes(
            b"\xef\xbb\xbf"
            + "Alpha beta gamma.\r\nPRIVATE SECOND LINE\r\n".encode("utf-8")
        )
        registry = SafeToolRegistry(workspace)
        gateway = ToolPermissionGateway(
            registry, "read_workspace_file", {"path": "demo.txt"},
            available=lambda: True,
        )
        preview = gateway.preview
        approved = gateway.approve(preview, terminal_accepted=True)
        local = Ollama("http://127.0.0.1:11434")
        observed = []
        def fake_qwen(model, messages, **kwargs):
            observed.append(messages)
            return "Kutipan ini adalah tiga huruf Yunani pertama."
        with patch.object(local, "chat", side_effect=fake_qwen):
            result = execute_approved_evidence_reply(
                gateway, preview,
                scope=EvidenceScope("synthetic-session", "synthetic-turn", "satou"),
                quote="Alpha beta", question="Apa yang tertulis?", local=local,
                strict_grounding=True,
            )
        accepted = review_extractive_answer(
            excerpt="Alpha beta gamma.", line_number=1,
            model_candidate='Dalam kutipan tertulis: "Alpha beta gamma."',
        )
        checks = [
            approved,
            result.status == "succeeded",
            result.matching_line == 1 and result.excerpt == "Alpha beta gamma.",
            result.receipt_during_turn and not result.receipt_after_turn,
            result.local_model_used and result.candidate_suppressed,
            result.grounding_status == "fallback_unsupported",
            "Yunani" not in str(result) and "PRIVATE SECOND LINE" not in str(result),
            len(observed) == 1 and "PRIVATE SECOND LINE" not in str(observed),
            accepted.status == "exact_extractive"
                and not result.semantic_truth_verified,
        ]
        for index, passed in enumerate(checks, 1):
            emit(f"[H39-C3b] check={index} passed={str(passed).lower()}")
        matched = sum(checks)
        emit(f"[H39-C3b] checks={matched}/{len(checks)}; "
             "candidate suppressed; receipt revoked; model mocked.")
        return int(matched != len(checks))


if __name__ == "__main__":
    raise SystemExit(main())
