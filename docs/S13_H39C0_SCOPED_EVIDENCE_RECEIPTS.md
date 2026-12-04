# H39-C0 — Scoped Evidence Provenance Contract

## Baseline and rationale

Verified Windows baseline (24 Nov 2026): H39-B3.28d offline preview **4/4**, focused **10/10**, H39 **340/340**, H21 full **2731 with 2 skipped**, all PASS. In the controlled Qwen A/B test, `SATOU_QWEN_DEVICE_GROUNDING_ENABLED=true` led Satou to state that it had no direct access to the user's screen, whereas grounding OFF omitted that limit. Qwen still mentioned mobile screenshot key combinations/notification controls without a known device type. The local diagnostic returned `qwen_grounding_flags=none`; this is a heuristic result, not a proof of truth.

Existing `satou/evaluation/evidence_boundaries_h39.py` provides **7 evidence categories** and useful read-only regex flags. Its legacy `Evidence(kind, text, source_id, verified)` is valuable for older tests, but a string source ID plus a caller-set `verified=True` is not a secure runtime receipt, lacks explicit session/turn/character boundaries, and can confuse one tool kind with another in a multi-tool workflow. Keep its legacy behavior unchanged for backward compatibility.

## New module

`satou/evaluation/scoped_evidence_receipts_h39.py` adds a **one-active-turn in-memory ledger** with:

| Contract | Meaning |
| --- | --- |
| `EvidenceScope` | Bounded opaque `session_id`, `turn_id`, and exact managed `character_id` (`satou` / `capri`) |
| `EvidenceDomain` | Six distinct sources: `screen`, `camera`, `file`, `web`, `audio`, `avatar` |
| `PendingOperation` | One tracked runtime operation, with an opaque correlation `approval_id` |
| `ExecutionStatus` | `succeeded`, `failed`, or `cancelled` (pending operations are not receipts) |
| `RuntimeReceipt` | Immutable metadata for operation outcome, source kind, scope, and source reference |
| `ReceiptLedger` | Single-turn registry, object identity checks, success/failure handling, duplicate/replay protection, revoke-on-turn-close, reset and bounded capacity |
| `review_scoped_operation_claims` | Read-only comparison of detected *action claims* against same-turn, same-domain success receipts |

Receipt `source_ref` must have the matching source-kind prefix and a bounded opaque identifier, e.g. `screen:synthetic-0001`. It cannot contain file paths, URLs, screenshots, images, OCR, web snippets, transcripts, user preferences or result bodies. Only anonymous counts are exposed by `stats()`. The ledger retains no user-visible content. It creates no lasting database records.

### Threat model and trust limits — essential

1. **Not a tool executor or permission gateway.** Neither `begin_operation()` nor `finish_operation()` invokes a tool. An `approval_id` is a correlation key, **NOT cryptographic proof that the user approved**. A future trusted adapter must check the real permission decision before invoking these APIs.
2. **A model-generated receipt is not evidence.** Dictionaries, arbitrary text, cloned receipt dataclasses and legacy `Evidence(..., verified=True)` do not establish issuance by the new ledger. `supports_operation` requires an identical immutable receipt object registered in the same live ledger, or an existing registered success in that exact scope.
3. **One ledger belongs to one active turn and one character.** It rejects registration for another scope until explicitly reset; `end_turn` permanently closes that turn until reset and discards pending/completed records. Reuse of the same receipt object on another ledger, another turn, character, or session never supports a claim.
4. **Correct domain matters.** A screen capture is not a web search; a web receipt is not proof of camera or file access; an avatar state is not evidence of audio capture. A failed/cancelled operation, incomplete request, or mismatched source reference never supports a claim.
5. **Operation receipt is not content verification.** A success receipt can at most indicate that the trusted runtime reported an operation as completed. It does NOT prove the pixel content, file content, publisher accuracy, a user's preferences, or any statement the assistant makes about that content. Content-to-claim linkage and an actual trusted executor are planned for H39-C1/C2.
6. **Python-process trust remains a boundary.** Any Python code with full application privileges could call a public method or manufacture a synthetic test operation. The ledger is designed to reject model-supplied JSON/prose accidentally treated as a receipt; it is not a security sandbox against arbitrary malicious Python running inside the trusted host. Future runtime wiring must be private to validated executors and not expose `finish_operation` as a model tool.
7. **No automatic response rewrite.** `review_scoped_operation_claims` returns fixed diagnostic categories only. No tool access, cloud upload, consent, response generation, memory, idle/background work or desktop UI is affected by this prototype.

### Example timeline (illustrative only; no device execution)

1. The trusted host begins a new `ReceiptLedger` for session S, turn T, character Satou.
2. A separate permissions subsystem actually validates user approval for a tool action; only then a trusted executor calls `begin_operation(scope, domain, approval_id=...)`.
3. The trusted executor performs the action and **after checking its own real outcome** calls `finish_operation(operation, status=..., source_ref=...)`. Failed/cancelled outcomes remain unsupported.
4. The local claim reviewer receives the exact active scope and live ledger; it can distinguish whether an operation occurred in that turn, not whether a description of its contents is factually correct.
5. On end of turn/character/session change, the host invokes `end_turn`/`reset` to revoke ephemeral receipt state. Integration of this timeline into real CLI/voice/desktop tools is intentionally **NOT** part of C0.

## Offline verification on Windows

~~~powershell
git fetch origin
git switch feature/s13-h39c0-scoped-evidence-receipts
git pull --ff-only origin feature/s13-h39c0-scoped-evidence-receipts

python -m scripts.preview_scoped_evidence_receipts_h39
python -m unittest discover -s tests -p "test_h39c0*.py" -v
python -m unittest discover -s tests -p "test_h39b38*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

**Expected preview:** `checks=5/5` and an unsupported web claim despite a synthetic same-turn screen receipt. No actual screen/camera/web access is attempted, and no Groq key or running model is needed. Tests intentionally use synthetic fixtures with opaque IDs, including fake `verified=True` and replayed receipts to prove those do not confer authority.

## Acceptance and next stage

- C0 acceptance requires the offline preview, focused unit tests, old H39-B3.8 tests, full H39 tests and H21 full suite to pass on Windows. The new branch has not yet been owner-tested; no real tool has emitted a receipt.
- H39-C1 should connect **one existing read-only tool** (for example, explicit screen capture or runtime avatar state) to this contract via a trusted executor and actual permission checks, then prove that cancelled, stale, cross-turn or missing results never produce an observed-device claim.
- H39-C2 can connect the **content evidence handle** and source-specific validators without storing screenshots or memory in cloud history. Later Knowledge Store / Evidence Review may use cited, source-linked records for factual verification, but do not equate claim-entailment with publisher truth.
- Keep A/current as default Groq personality and Qwen device grounding as opt-in until separate human quality review shows a reliable improvement. Do not add more social keyword prohibitions as a substitute for evidence provenance.
