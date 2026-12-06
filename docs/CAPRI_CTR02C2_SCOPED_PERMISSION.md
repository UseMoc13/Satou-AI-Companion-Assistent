# CTR-02C2 — Scoped permission evaluation

Status: evaluator and regression tests added; not connected to desktop dispatch.

## Evaluation sequence

1. Resolve a known canonical tool ID from the immutable CTR-02C1 catalog.
2. Require an allowed source and a syntactically valid request ID.
3. Require literal-true live consent, a legacy grant bound to the exact policy
   group, and a command grant bound to the exact deterministic command key and
   policy version. A grant for a neighboring command cannot be reused.
4. Require a trusted `ValidatedScope` whose category matches policy and whose
   key is bounded, lowercase-normalized, and rejects traversal-like segments.
5. For one-shot, plan, and fresh actions, require approval evidence bound to
   the same request ID, tool ID, scope key, policy version, approval mode and
   an unexpired deadline.

All unknown, missing, mismatched, revoked, stale, expired, malformed,
non-finite-clock or non-literal-true evidence fails closed.

## Trust boundaries

- `ValidatedScope` must be produced by a local trusted adapter after validating
  the registered target. Never construct it from model-generated text alone.
- `ApprovalEvidence` is a validation shape, not an approval UI or a durable
  receipt. CTR-02C3 must mint it only after explicit local user approval,
  persist/consume it safely, bind it to a request, and prevent replay.
- Existing `capri_local_tool_consent_h36c7b.py` remains the authority for live
  consent/revocation. This module receives its evaluated result; it does not
  replace or shadow the existing consent store.
- Command grants are represented as separate evidence from legacy group grants.
  Their Settings/.env storage and migration are deliberately not added here.
- A successful decision is not a durable authorization. Runtime integration
  must re-evaluate immediately before dispatch and before each workflow step.

## Runtime status

No execution path calls this evaluator yet. No desktop actions or existing
consent semantics change in CTR-02C2. CTR-02D will carry the original envelope
and request identity through runtime adapters before the evaluator is enforced.
