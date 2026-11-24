"""H39-C3c offline preview: real synthetic read, two MOCK local Qwen calls.

No actual model, cloud provider, user files, history, memory or network.
A second untrusted verdict can never override C3b's safe extractive guard.
"""
from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from satou.core.trusted_file_evidence_reply_h39 import execute_approved_evidence_reply
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.providers.ollama import Ollama
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry


def main(*, emit=print) -> int:
    emit("[H39-C3c] OFFLINE synthetic file and two mocked Qwen calls; no cloud.")
    with TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "demo.txt").write_bytes(
            b"\xef\xbb\xbf"
            + b"Alpha beta gamma.\r\nPRIVATE-SECOND-LINE\r\n"
        )
        gateway = ToolPermissionGateway(
            SafeToolRegistry(root), "read_workspace_file",
            {"path": "demo.txt"}, available=lambda: True,
        )
        preview = gateway.preview
        approved = gateway.approve(preview, terminal_accepted=True)
        local = Ollama("http://127.0.0.1:11434")
        calls = []
        responses = iter([
            "Kutipan menyatakan tiga huruf Yunani pertama.",
            json.dumps({
                "claim": "tiga huruf Yunani pertama",
                # Deliberately optimistic model judge: cannot release it.
                "verdict": "supported", "source_line": 1,
            }),
        ])

        def fake_chat(model, messages, **opts):
            calls.append((model, messages, opts))
            return next(responses)

        with patch.object(local, "chat", side_effect=fake_chat):
            result = execute_approved_evidence_reply(
                gateway, preview,
                scope=EvidenceScope("synthetic-session", "synthetic-turn", "satou"),
                quote="Alpha beta", question="Apa yang tertulis?", local=local,
                strict_grounding=True, shadow_claim_review=True,
            )
        checks = [
            approved,
            result.status == "succeeded",
            result.matching_line == 1 and result.excerpt == "Alpha beta gamma.",
            result.receipt_during_turn and not result.receipt_after_turn,
            result.grounding_status == "fallback_unsupported",
            result.candidate_suppressed and result.local_interpretation == "",
            result.shadow_review_status == "proposed",
            result.shadow_verdict_proposal == "supported" and result.shadow_local_call,
            len(calls) == 2 and "format_schema" in calls[1][2],
            not result.semantic_truth_verified
                and "Yunani" not in str(result)
                and "PRIVATE-SECOND-LINE" not in str(calls),
        ]
        for i, ok in enumerate(checks, 1):
            emit(f"[H39-C3c] check={i} passed={str(ok).lower()}")
        passed = sum(checks)
        emit(f"[H39-C3c] checks={passed}/{len(checks)}; "
             "model proposal untrusted; C3b fallback unchanged; receipt revoked.")
        return int(passed != len(checks))


if __name__ == "__main__":
    raise SystemExit(main())
