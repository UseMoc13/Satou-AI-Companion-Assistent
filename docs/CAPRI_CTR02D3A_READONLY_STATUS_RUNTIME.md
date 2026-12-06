# CTR-02D3A — bounded read-only status runtime adapter

## Scope

This slice introduces the first owner-side adapter for one canonical local
read-only command: `system_status`.

Accepted text must carry an explicit Capri prefix and exactly one allowlisted
phrase:
- `Capri, cek status sistem`
- `Capri, periksa status sistem`
- `Capri, cek kondisi sistem`

The adapter accepts only trusted source labels `voice`, `text`, or `dock`.
The source and request ID are supplied by the local owner adapter, not by an
LLM or by command text. Gesture input is rejected.

## Authorization sequence

1. Parse the explicit Capri command envelope.
2. Match the fixed phrase allowlist; all other intents abstain.
3. Resolve the immutable `system_status` policy and verify its expected
   no-scope, standing-grant classification.
4. Re-read local settings, live .env preferences, existing legacy
   `system_status` consent, and the exact CTR-02 command grant.
5. Call the CTR-02D pre-dispatch gate.
6. Immediately before local registry execution, re-read settings and recheck
   both legacy consent and the exact command grant.
7. Execute only the existing local `system_status` registry contract and
   return its sanitized result.

No approval dialog is needed for this read-only standing-grant policy. The
existing local mode, terms, category grant, and individual command grant are
all still required.

## Explicit non-goals

- This module is not yet wired to the chat, voice, or dock owner event loops.
- No Groq call, model-generated tool proposal, arbitrary target, path, URL,
  shell command, gesture mapping, or workflow is accepted.
- No Agent Desktop suite tool, screenshot, OCR, clipboard, notification,
  browser, app launch, window control, or physical interaction is dispatched.
- A `dispatched` receipt means the local executor returned; it is not proof
  of a verified system state.
- No grants are enabled by this change. Defaults remain OFF.

## Validation

The focused tests exercise explicit-prefix abstention, fixed allowlist,
source rejection, missing legacy consent, missing command grant, settings
provider failure, and a mocked successful local dispatch. CI is configured to
run the test on Windows and Ubuntu.
