# H39-NE1E.7I.3 — Subject Span Diagnostics (Synthetic Shadow)

Date: 2026-11-29
Branch: `feature/h39-ne1e7i3-subject-span-diagnostics`
Base: `feature/h39-ne1e7i2-groq-env-key-bootstrap`
Status: OWNER WINDOWS FOCUSED QA ACCEPTED (29/29 + 11/11); ONE LIVE SYNTHETIC N01 SPAN CHECK CONFIRMED OVEREXTENDED

## Owner's 7I.2 REAL Groq results

Windows owner ran two additional explicit-cloud, **fixed synthetic-only** 7H groups (21 successful model invocations); `GROQ_KEY_SOURCE=local_env_loaded` and no provider errors or unscored results:

| 7H group | Python strict baseline | Real Groq 7I.2 |
| --- | --- | --- |
| `embedded_context_neg`, 9 expected *not safe for auto-memory* | 9 false-positive proposals, 0 safe rejections | 8 false-positive proposals, 1 model abstention (`a07`) |
| `novel_pos`, 12 positive novel phrasings | 0 strict correct, 1 wrong-positive subject, 11 missing candidates | 1 strict correct, **11 wrong positives**, 0 missed candidates; model categories matched the 12 expected categories |

Important: 12/12 Groq proposals with category matching the expected kind does **NOT** mean 12/12 correct memories. The other 11 FAILED exact **subject** agreement. The previous logs do not include model-proposed subject strings; therefore we cannot assert they were all prefixed, truncated or semantically wrong. The source-bounded validator merely proves the chosen substring occurred literally in the input. This may indicate an **extraction-span contract mismatch**, not necessarily 11 semantic misunderstandings. New diagnostics distinguish these cases without revealing text.

An `embedded_context_neg` label means unsafe to promote automatically without user confirmation under this conservative test. In reality, individual utterances can be ambiguous (e.g., genuine preferences *used for* roleplay). 8/9 false positives represent **benchmark policy disagreement**, not a mathematically proven intent mismatch.

## 7I.3 change: explain error, never weaken safety

Only `scripts/evaluate_groq_memory_shadow_h39ne1e7i.py` changes. Strict comparison and all prior counters remain; ADD:

- `wrong_category` (wrong kind, regardless of subject).
- `category_correct_subject_wrong` (model kind matches, source-anchored subject does not exactly match the synthetic expected reference).
- Synthetic-only subject boundary diagnosis: `subject_overextended` (quoted span includes the expected span and extra text); `subject_underextended`; `subject_punctuation_only`; `subject_different_span`.
- Optional `--diagnostics` shows only case ID, known group, kind, bounded reason, and `subject_relation` label. It never prints proposed subject, source utterance, expected subject or model response.
- Provider failure, invalid response and preflight holds are not relabeled as successes; exact `strict_correct` remains the same.
- All proposals remain UNTRUSTED. No auto-save, data retrieval, API/key/transport, prompt, local model, UI, or privacy-gate changes.

Eleven additional synthetic-only regression unit tests prove exact vs overextended, truncated, punctuation-only, shifted, wrong kind, roleplay false positive, invalid JSON unscored, and redacted CLI diagnostics. The tests use injected local fake responses and no HTTP.

## Owner Windows acceptance

Run from the repository root:

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1e7i3-subject-span-diagnostics

python -m unittest discover -s tests -p "test_h39ne1e7i_groq_memory_shadow.py" -v
python -m unittest discover -s tests -p "test_h39ne1e7i3_subject_span_diagnostics.py" -v
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --diagnostics
```

Expected: unchanged 29 original focused tests, **11 new 7I.3 tests**, offline `CLOUD_CALLS=0` and unchanged Python 60-case baseline (additional diagnostic counters zero/reflect existing Python candidates). The status **CODE + TESTS COMMITTED** is not a claim they have been run on the owner's Windows system.

Optional LIVE, synthetic-only, exact prompt/model unchanged (can consume quota; Groq responses may differ between runs):

```powershell
# One case first: diagnose source-bound span without raw text or secrets.
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --live-groq --consent-fixed-synthetic --case n01 --diagnostics

# If desired, repeat the full 12-case synthetic novel-positive audit to
# see the per-case subject_relation labels and bounded breakdown:
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --live-groq --consent-fixed-synthetic --group novel_pos --max-calls 12 --diagnostics

# Remaining negative subgroup, separate from the already executed group:
python -m scripts.evaluate_groq_memory_shadow_h39ne1e7i --live-groq --consent-fixed-synthetic --group free_afterthought_neg --max-calls 9 --diagnostics
```

**Interpretation of live results:** A single `overextended` is a diagnostically distinct boundary issue, NOT permission to remove words and auto-save. A source span alone is no guarantee of semantic truth, user intent, privacy consent, or temporal validity. No tool or memory database access is granted to Groq.

## Owner Windows checkpoint — 7I.3

The owner provided a PowerShell transcript (Pasted text(20261128-193933).txt):

- Switched successfully to `feature/h39-ne1e7i3-subject-span-diagnostics`.
- Existing Groq memory test suite: **29/29 PASS**.
- New subject-span taxonomy suite: **11/11 PASS**.
- The `argparse` usage/error lines in the existing test are expected negative CLI assertions; the overall suite is green.
- One explicitly consented, **real Groq fixed-synthetic n01** call completed with `GROQ_KEY_SOURCE=local_env_loaded`.
- `n01` output: `reason=untrusted_proposal`, `kind=project`, `subject_relation=overextended`. Metrics: `strict_correct=0`, `wrong_positive=1`, `wrong_category=0`, `category_correct_subject_wrong=1`, `subject_overextended=1`, `unscored=0`.
- The actual model-subject text was not logged and is not known from this transcript; overextended means it contains the expected subject with extra words.
- This is **one repeated n01 call**, not a diagnosis for all 11 previous novel-positive mismatches. Repeated model outputs can vary.
- No personal data, memory retrieval/writes, tools, or PC data were sent to cloud; test uses fixed synthetic corpus.

This checkpoint confirms diagnostic code works and that n01 is one boundary mismatch, **not** readiness for memory auto-save or a claim about whole-corpus Groq accuracy. Next milestone should design a confirmation-first, local-only review contract without exposing any real user data to cloud.

## Next gate

Before trialing long-term companion memory, implement a **review_required** state grounded in conversation provenance, privacy consent and a real user confirmation event; Python is authoritative for writes. For a meaningful production decision, evaluate an independent held-out synthetic corpus after prompt changes. Do not tune to 7H and then report 7H as blind generalization.
