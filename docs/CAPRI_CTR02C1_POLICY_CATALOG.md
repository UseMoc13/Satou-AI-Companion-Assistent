# CTR-02C1 — Per-command policy catalog

Status: implemented as metadata and unit-test foundation; not wired into runtime dispatch.

## Purpose

CTR-02C1 introduces a canonical policy record for every registered suite tool
and the legacy local read tools. It defines:

- canonical tool ID;
- risk tier: read-only, reversible, sensitive;
- allowed input sources (voice, text, dock);
- existing consent group that remains a prerequisite;
- deterministic command-specific grant key and policy version;
- parameter-scope category;
- approval mode: standing grant, one-shot, plan, or fresh.

The catalog is immutable at runtime. Unknown tool IDs and unsupported sources
fail closed in the policy lookup/check.

## Important boundary

This increment does **not** grant permissions, persist new receipts, display an
approval dialog, or change execution. `check_source()` only confirms that a
known command and input source are represented in policy metadata. It does not
mean that consent or approval has been granted.

The existing `capri_local_tool_consent_h36c7b.py` implementation remains the
source of current versioned local consent and revocation state. Its group grant
is retained as a prerequisite; it must not be treated as sufficient for final
authorization once CTR-02C2 is integrated.

## Risk distinctions

- Reversible window presentation controls (focus, minimize, maximize, restore)
  remain distinct canonical commands even though the legacy consent group is
  shared.
- App launch and close-app are explicitly marked one-shot and sensitive.
- Screenshot/OCR, clipboard, app-content/UI observation, notifications,
  physical interaction and browser navigation are marked one-shot.
- Bounded workflows use plan approval metadata.
- Unknown future groups default to sensitive/fresh rather than inheriting a
  permissive policy.

## Source policy

Voice, text and dock are represented as explicit supported text sources.
Gesture is intentionally not accepted: CTR-02B still abstains for gesture
envelopes until a fixed gesture-to-command registry is separately audited.
Voice transcript confirmation is not execution approval.

## Not yet delivered

1. CTR-02C2: scoped evaluation combining policy metadata with live existing
   consent, command-specific grants, validated target scope and revocation.
2. CTR-02C3: local one-shot approval records/dialogs with expiry and request
   binding; plan preview approval for bounded workflows.
3. CTR-02D: carry CommandEnvelope source and request identity through each
   runtime adapter and enforce the policy before dispatch.
4. Native Windows acceptance after owner pulls and runs the full regression
   suite.

No existing execution path is changed by CTR-02C1.
