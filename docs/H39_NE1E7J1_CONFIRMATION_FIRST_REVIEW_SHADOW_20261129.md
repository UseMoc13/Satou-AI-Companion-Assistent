# H39-NE1E.7J.1 — Confirmation-first Groq Memory Review Shadow

Date: 2026-11-29
Branch: `feature/h39-ne1e7j1-review-required-shadow`
Base: `feature/h39-ne1e7i3-subject-span-diagnostics`
Status: OWNER WINDOWS FOCUSED QA PASSED (18/18); LIVE N01 REVIEW SHADOW CONFIRMED; PRODUCTION MEMORY PIPELINE UNCHANGED

## Evidence motivating this milestone

The owner tested 7I.3 on Windows using `Pasted text(20261128-193933).txt`.

- Earlier focused suite: **29/29 pass**.
- 7I.3 source-span suite: **11/11 pass**.
- One live fixed-synthetic Groq `n01` request completed, with `GROQ_KEY_SOURCE=local_env_loaded`.
- Groq produced `untrusted_proposal`, `kind=project`, `subject_relation=overextended`. Strict positive score remained zero for that specific invocation; no category error or provider failure.
- This repeats only `n01` and cannot establish how the other 11 mismatches from the earlier 12-case run were formed.
- From the preceding 7I.2 balanced owner log, `embedded_context_neg` had **8/9 policy-negative proposed memories** (only one model abstention), while `novel_pos` had **12/12 candidate proposals but only 1/12 exact category+subject matches**.
- The roleplay-negative labels are conservative *unsafe-to-auto-promote* labels, not scientific proof about true inner user intent. It may require clarification.
- These results DO NOT authorize auto-saving, transferring existing local memories, or claiming Groq better than Qwen at the end-to-end memory workflow.

## 7J.1 scope: review status, not memory persistence

New `satou/memory/groq_review_shadow_h39ne1e7j1.py` adds a synthetic-only `review_synthetic_proposal()` contract:

- The only accepted test-source identity is an allowlisted 7H synthetic case ID, **not arbitrary user text**.
- Requires `origin="fixed_synthetic_test"` and `character="capri"`. These are **narrowing checks, not trusted authentication tokens**.
- Re-evaluates the original local conservative preflight and cloud-text gate even for an ostensibly valid model candidate.
- Accepts only the previously validated `GroqMemoryShadowVerdict` type, expected kind enumeration and a literal source-bound subject.
- A valid model candidate becomes `review_required`; it does **not** create a pending SQLite memory row and cannot become `approved`.
- Explicit model abstention becomes `no_candidate`; malformed, blocked, unavailable, non-Capri, or untrusted source becomes `blocked`.
- A fixed synthetic-source SHA-256 digest can correlate review views, but **is not an approval credential, consent proof, or user identity token**.
- The synthetic case's benchmark ground-truth label is NOT consulted to make a review decision. 7H labels remain only for evaluation.
- `MemoryReviewShadow.approved` is always `False`. There is deliberately no approval, edit, delete, persistence, cloud retrieval, trusted IPC, or confirmation-UI implementation.

Optional `--review-shadow` in the existing `scripts.evaluate_groq_memory_shadow_h39ne1e7i` CLI prints only:
`REVIEW_CASE <synthetic-ID> status=<bounded-code> reason=<bounded-code> approved=false`,
plus totals `review_required`, `blocked`, `no_candidate`, `memory_writes=0`, `approvals=0`.

It never prints user input, source sentence, model answer, proposed subject, API key, profile, history or local memory. It only operates on fixed **synthetic** cases and reuses the same previous explicit Groq consent gates; the default remains OFFLINE.

No changes to production memory retrieval, existing automatic approval, local database, desktop UI, Qwen, Groq provider transport, Satou device tools, screen, camera, mic, or cloud policy.

## Owner acceptance on Windows

From repository root:

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1e7j1-review-required-shadow

# Prior 7I suites must remain green (29 + 11).
python -m unittest discover -s tests -p "test_h39ne1e7i_groq_memory_shadow.py" -v
python -m unittest discover -s tests -p "test_h39ne1e7i3_subject_span_diagnostics.py" -v

# New confirmation-first shadow tests (18).
python -m unittest discover -s tests -p "test_h39ne1e7j1_review_required_shadow.py" -v

# Offline, no API call, no memory writes.
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --diagnostics --review-shadow
```

Optional, fixed synthetic `n01` ONLY, explicit user consent, consumes one additional Groq request:

```powershell
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --live-groq --consent-fixed-synthetic --case n01 --diagnostics --review-shadow
```

Expected on a valid Groq proposal (even when `subject_relation=overextended`):
```
REVIEW_CASE n01 status=review_required reason=needs_explicit_user_confirmation approved=false
REVIEW_SHADOW review_required=1 blocked=0 no_candidate=0 memory_writes=0 approvals=0
```

If Groq abstains: `no_candidate=1`; if provider fails or preflight blocks: `blocked=1`. The test is not designed to prove the model makes a correct classification.

## Owner Windows acceptance (2026-11-29)

- `git fetch` and checkout of 7J.1 succeeded.
- Focused 7J.1 suite: **18 tests PASS**.
- Offline 60-case Python baseline is unchanged; **CLOUD_CALLS=0**, even when `--review-shadow` flag is specified without `--live-groq`.
- LIVE synthetic n01: `GROQ_KEY_SOURCE=local_env_loaded`, `reason=untrusted_proposal`, `kind=project`, `subject_relation=exact`. This single call scored strict_correct=1 and no provider failure.
- `REVIEW_CASE n01 status=review_required reason=needs_explicit_user_confirmation approved=false`.
- `REVIEW_SHADOW review_required=1 blocked=0 no_candidate=0 memory_writes=0 approvals=0`.
- Previously n01 yielded `subject_relation=overextended` in 7I.3; its later `exact` result confirms **output variability**, not a repair to the model or unchanged aggregate accuracy.
- Zero local memory writes and zero user approvals; no live personalization features enabled.
- This constitutes **focused acceptance of the synthetic review boundary**, not QA for complete desktop/assistant, and not proof of Groq end-to-end memory safety.

## Safety and next gate

This code contains NO real conversation, no personal memories, no memory writes and no source-of-truth user confirmation. It is **not production-ready memory management**.

The next milestone, **7J.2 — Trusted Confirmation UX + Provenance**, requires:
1. An authenticated, character-bound user confirmation event from the local desktop/terminal (not text the model produced).
2. Exactly previewed and approved text with independent `share_with_groq` scope for future retrieval, default OFF.
3. Full memory review lifecycle with local amend/reject/revoke, deduplication, tombstones and conflict checks; never an unchecked direct model-to-SQLite path.
4. Explicit cloud data minimization audit and tests against mixing Satou tool output, assistant replies, or stale conversations into Capri requests.
5. A new independently held-out synthetic benchmark after any prompt/subject-contract changes; never treat tuned 7H as blind generalization.

Do not infer ZDR activation automatically from the application. Owner states ZDR enabled on Groq; the app has not independently verified organization-level controls.
