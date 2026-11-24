"""H39-C0: no-network demonstration of scoped tool-receipt metadata.

All example IDs are fixed and synthetic. NO screenshot/camera/file/web/tool
action is performed; successful test receipts are NOT real observations.
"""
from __future__ import annotations

from satou.evaluation.scoped_evidence_receipts_h39 import (
    EvidenceDomain, EvidenceScope, ExecutionStatus, ReceiptLedger,
    review_scoped_operation_claims,
)


def main(*, emit=print) -> int:
    ledger = ReceiptLedger()
    scope = EvidenceScope("session-demo", "turn-demo", "satou")
    other_character = EvidenceScope("session-demo", "turn-demo", "capri")
    operation = ledger.begin_operation(
        scope, EvidenceDomain.SCREEN, approval_id="synthetic-approval",
    )
    checks = [
        not ledger.supports_operation(scope, EvidenceDomain.SCREEN)
    ]
    result = ledger.finish_operation(
        operation, status=ExecutionStatus.SUCCEEDED,
        source_ref="screen:synthetic-0001",
    )
    checks.append(ledger.supports_operation(
        scope, EvidenceDomain.SCREEN, receipt=result,
    ))
    checks.append(not ledger.supports_operation(
        other_character, EvidenceDomain.SCREEN, receipt=result,
    ))
    checks.append(not ledger.supports_operation(
        scope, EvidenceDomain.WEB, receipt=result,
    ))
    outstanding = review_scoped_operation_claims(
        "Aku sudah cek web. Aku melihat layar kamu.", ledger, scope,
    )
    emit("[H39-C0] synthetic check: web claim still unsupported="
         + str("possible_web_action_without_receipt" in outstanding).lower())
    ledger.end_turn(scope)
    checks.append(not ledger.supports_operation(
        scope, EvidenceDomain.SCREEN, receipt=result,
    ))
    for i, passed in enumerate(checks, 1):
        emit("[H39-C0] check=" + str(i) + " passed=" + str(passed).lower())
    correct = sum(checks)
    emit("[H39-C0] OFFLINE only; checks=" + str(correct)
         + "/" + str(len(checks))
         + "; no actual tool execution, source verification or cloud calls.")
    return int(correct != len(checks))


if __name__ == "__main__":
    raise SystemExit(main())
