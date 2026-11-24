"""H39-C3 offline preview: real read of synthetic temp file, FAKE Qwen output.

Never touches the user's workspace, history, memories, cloud or actual
Ollama server. Demonstrates the exact approved read-to-response path and
one-line grounded citation without printing test-file private tail.
"""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from satou.core.trusted_file_evidence_reply_h39 import (
    execute_approved_evidence_reply,
)
from satou.evaluation.scoped_evidence_receipts_h39 import EvidenceScope
from satou.providers.ollama import Ollama
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry


def main(*, emit=print) -> int:
    emit("[H39-C3] OFFLINE: synthetic workspace, mocked Ollama.chat; no cloud.")
    with TemporaryDirectory() as temp:
        workspace = Path(temp)
        # H39-C3a: deliberately mirror Windows PowerShell 5.1
        # Set-Content -Encoding UTF8 (UTF-8 BOM + CRLF), while keeping
        # all bytes synthetic and never opening the user's actual files.
        (workspace / "demo.txt").write_bytes(
            b"\xef\xbb\xbf" + "Alpha beta gamma.\r\nPRIVATE-DO-NOT-OUTPUT\r\n".encode("utf-8")
        )
        registry = SafeToolRegistry(workspace)
        gateway = ToolPermissionGateway(
            registry, "read_workspace_file", {"path": "demo.txt"},
            available=lambda: True,
        )
        preview = gateway.preview
        approval = gateway.approve(preview, terminal_accepted=True)
        local = Ollama("http://127.0.0.1:11434")
        captured = []
        def fake_local_chat(model, messages, **kwargs):
            captured.append((model, messages, kwargs))
            return "Dari kutipan tersebut, tampak tiga kata berurutan."

        with patch.object(local, "chat", side_effect=fake_local_chat):
            result = execute_approved_evidence_reply(
                gateway, preview,
                scope=EvidenceScope("synthetic-session", "synthetic-turn", "satou"),
                quote="Alpha beta", question="Apa yang tertulis?", local=local,
            )
        checks = [
            approval,
            result.status == "succeeded",
            result.matching_line == 1,
            result.occurrences == 1,
            result.excerpt == "Alpha beta gamma.",
            result.receipt_during_turn and not result.receipt_after_turn,
            result.local_model_used and not result.semantic_truth_verified,
            len(captured) == 1
                and "PRIVATE-DO-NOT-OUTPUT" not in str(captured),
        ]
        for index, passed in enumerate(checks, 1):
            emit(f"[H39-C3] check={index} passed={str(passed).lower()}")
        correct = sum(checks)
        emit(f"[H39-C3] checks={correct}/{len(checks)}; "
             "source was bounded; receipt revoked; model reply simulated.")
        return int(correct != len(checks))


if __name__ == "__main__":
    raise SystemExit(main())
