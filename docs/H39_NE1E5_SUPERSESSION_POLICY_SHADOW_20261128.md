# H39-NE1E.5 — Explicit Supersession Policy (Synthetic Shadow)

Date: 2026-11-28
Base checkpoint: feature/h39-ne1e4-provenance-direct-recall-shadow
Branch: feature/h39-ne1e5-supersession-policy-shadow
Production rollout: **NOT ENABLED**

## Accepted Windows checkpoint for H39-NE1E.4

Owner-provided Windows logs on 2026-11-28 confirm:

| Verification | Result |
| --- | --- |
| Focused H39-NE1E.4 | 19 tests passed |
| H39 regression | 706 tests passed, 1 skipped |
| Entire Python regression | 5,159 tests passed, 6 skipped |
| Desktop .NET 10 build | Passed, pre-existing CS0649 warning |
| v2 24 fixed synthetic cases | TP=10 FP=0 FN=0 TN=14 |
| v2 18 holdout synthetic cases | TP=7 FP=0 FN=0 TN=11 |

The 100% precision/recall values are measured only against fixed synthetic
cases. They do not demonstrate real-world or user-personalized accuracy.
Warnings from deliberate negative-path tests are not production incident evidence.

## Why not select the newest record automatically?

The audit can detect two different claims about the *same* project or
preference, but a database edit timestamp is not the user's declaration of
current truth. Even a manually curated record can be out of date or wrong.

If Legacy Facts says "Proyek Atlas masih dikerjakan" while Structured Memory
says "Proyek Atlas sudah selesai", four possibilities must remain distinguishable:

1. An actual user correction of a formerly incorrect legacy fact.
2. A genuine progression of the same project over time.
3. Two different stages or names that only appear similar.
4. An unresolved contradiction requiring the user's clarification.

NE1E.5 adds an offline, deterministic, testable *policy simulation* that
requires a synthetic explicitly confirmed correction, exact source version
binding, a timezone-aware effective date and an optional revocation date.
No production input path provides such a confirmation yet.

## Changes

- satou/memory/supersession_policy_shadow_h39ne1e5.py
  Pure bounded policy and anonymous status report. No database, files,
  provider, cloud, network or runtime answer integration.
- tests/test_h39ne1e5_supersession_policy_shadow.py
  Synthetic policy scenarios covering:
  unconfirmed contradictions, trusted-origin *fixture only*,
  matching subjects, record IDs/versions, future effective dates,
  rollback, equivalent statements, historical facts, different
  stages and projects, preference conflicts, hostile inputs,
  overflow, scope and safe diagnostic output.
- This document.

**No changes to satou/core/assistant.py in NE1E.5.** Existing direct recall
and memory retrieval remain exactly as they were after NE1E.4.

## Contract — fail closed

Inputs are supplied programmatically as synthetic MemoryClaimFixture
instances. All claims must be:
- user-owned, shared-scope, character-independent;
- from exactly legacy_fact or curated; category project/preference only;
- exactly subject-labelled in the evidence text/title;
- separately identified by opaque ref and bound to a version token;
- at most 8 candidate claims for the pure function, and this first
  checkpoint will only consider an exact pair of 2.

For an evaluated pair, it must concern the same explicit complete subject
(including full multi-word names), same category, different sources and
opposing CURRENT statuses. Ambiguous or historical cases *abstain*.

A synthetic correction fixture must bind:
- old and new record ref plus each record version;
- exact category and named subject;
- actor=user, confirmed=True and fixed origin enum
  synthetic_trusted_ui_fixture;
- a timezone-aware confirmation time;
- a timezone-aware effective time;
- optionally a later revocation time.

**The origin enum is a synthetic test fixture, not an authentication
mechanism.** There is no trusted UI interaction, cryptographic receipt,
token signing or valid production user confirmation in this milestone.
The application MUST NOT accept these fixture objects as permission
to overwrite user data or select a truth.

Outcomes (all anonymous enums):

- insufficient_or_ambiguous_evidence
- unrelated_or_uncertain_scope
- no_current_conflict
- needs_explicit_confirmation
- ambiguous_confirmations
- stale_or_wrong_confirmation
- confirmation_not_yet_effective
- confirmation_revoked
- confirmed_supersession_preview

Even the last status is a **nonbinding preview**:
can_change_reply=False, can_write_memory=False. This does NOT change
the response rendered in ChatGPT, Satou, Capri, console or voice.

### Temporal behavior

The policy compares confirmation and explicitly provided effective
instant against an as_of query instant. Different timezone offsets are
compared by actual instant. The old and new records' updated_at
metadata are validated if provided but intentionally **never used as
truth/precedence**.

If a synthetic confirmation is revoked at time R:
- as_of < R can show the earlier historical preview status;
- as_of >= R shows confirmation_revoked;
- no record is changed or deleted by either action.

This is only a temporal simulation. Genuine version history and
time-accurate truth need a future audited migration.

## Privacy and memory boundary

- No live SQLite read/write in this milestone. Only test-generated data.
- No extra Groq/Ollama request, cloud payload, tools or device access.
- Character-specific experiences are not candidates.
- Synthetic approval fixtures cannot come from natural language,
  model replies, voice recognition or untrusted prompts.
- All exposed reports include only static status/category labels
  and counts; no private content, identifiers, timestamps or titles.
- The whole project remains on the existing off-by-default
  SATOU_MEMORY_SHADOW_ENABLED flag for prior NE1E.4 diagnostics;
  NE1E.5 does not modify flags or production behavior.

## H39-NE1E.5 hotfix after owner Windows QA (2026-11-28)

The first NE1E.5 Windows run was **FAILED**: 39 focused tests, 26
errors; full Python had 5,198 tests with the same 26 errors (6 skipped).
The previous NE1E.4 focused 19 tests and desktop .NET build were green.
This was not a successful NE1E.5 checkpoint.

All 26 reported errors had the same traceback at
`_check_claim(): ValueError("Explicit subject missing from evidence")`.
Root cause: the pre-existing `_has_phrase` helper casefolded the
**evidence text** but expected its **phrase argument already casefolded**.
NE1E.5 mistakenly passed `claim.subject` as-is, so mixed-case names like
`Atlas` would be compared against lowercase evidence and falsely rejected.

Fix confined to NE1E.5: pass `claim.subject.casefold()` to the helper,
without changing the legacy v2 detector. Two new regression tests verify
case-insensitive named subject matching and that prefix collisions like
`Atlas` versus `AtlasII` remain rejected. This changes the focused
count from 39 to **41**, anticipated H39 747 and full Python 5,200.
**Those are targets, not verified passing results.**

Because the user's current branch already tracks the remote branch,
get this hotfix with `git pull --ff-only` instead of re-running
`git switch --track`. Do NOT proceed to NE1E.6 or merge NE1E.5 until
Windows QA confirms the fix.

## Windows verification for this branch

Close the desktop app before switching branches. At repo root:

    git fetch origin
    git pull --ff-only  # already on this tracking branch

    python -m unittest discover -s tests -p "test_h39ne1e5_supersession_policy_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39ne1e4_direct_recall_provenance_shadow.py" -v
    python -m satou.memory.evidence_eval_v2_h39ne1e
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

These newly committed tests have **NOT yet been executed on the owner's
Windows machine**, and no success should be inferred from the commit alone.
The earlier NE1E.4 results above were observed directly from owner logs.

## What NE1E.6 must require before production

1. Design a genuine, local, explicit user-correction UI with auditable
   consent receipts that are not constructible by LLM text.
2. Introduce source version signatures bound to the exact DB rows with
   optimistic concurrency, while keeping SQLite transactions atomic.
3. Preserve superseded records as tombstoned/history versions, not silent
   deletion. Provide explicit rollback and review of the old/new values.
4. Account for *real* life-event progression and as-of validity, not
   merely updated_at timestamps. Ask for clarification where needed.
5. Perform adversarial tests (cross-character, cross-owner, forged
   approvals, race, stale version, cloud fallback, cancellation).
6. Run shadow evaluations with private memory staying entirely on the
   user's device. Do not change direct recall until quality and consent
   are accepted.

Status (2026-11-28 owner Windows retest): **VERIFIED.** Casefold hotfix accepted; NE1E.5 41/41 tests OK; H39 747 tests OK (1 skipped); full Python 5,200 tests OK (6 skipped). The 26 errors described above are retained for postmortem, not current failures. The NEXT experimental milestone is H39-NE1E.6A on a separate branch; no production memory answer changes.
