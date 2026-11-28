# H39-NE1E.2 — Synthetic Memory Conflict & Consolidation Evaluation
Date: 2026-11-28
Branch: feature/h39-ne1e2-memory-evidence-evaluation
Base: feature/h39-ne1e1-memory-evidence-shadow

## Accepted Windows baseline (owner log 2026-11-28)

The owner verified the previous NE1E.1 branch on Windows:

- NE1E.1 focused: **19 tests OK**.
- H39 regression: **663 tests OK (1 skipped)**.
- Full Python regression: **5,116 tests OK (6 skipped)**.
- .NET desktop build: **succeeded with one existing CS0649 warning**
  (SettingsForm.receiveFacts never assigned).

This demonstrates regression health, not live memory-quality acceptance.
The previous shadow is default OFF, read-only, and is not used to
select memories or responses. A live local shadow diagnostic has not
been captured by the owner.

## NE1E.2 scope and motivation

A detector that marks everything suspicious could have high apparent
coverage without being useful. The NE1E.1 19 tests checked individual
behaviors, but did not measure precision/recall on difficult examples.
NE1E.2 adds an **independent, hand-labeled synthetic evaluation corpus**
and a **direct recall source-priority audit**.

New files:
- satou/memory/evidence_eval_h39ne1e.py
- tests/test_h39ne1e2_memory_evidence_evaluation.py
- docs/H39_NE1E2_MEMORY_CONFLICT_EVALUATION_20261128.md

The evaluator is offline and uses hardcoded synthetic statements only;
no SQLite, personal history, .env, model, cloud, screenshots, tools or GUI.
It invokes the existing NE1E.1 inspect_local_memory function without
changing the detector, and returns aggregate counters and fixed case IDs.

## Measured scenarios

24 pre-labeled two-memory examples:

1. Possible conflicts for the same named project (active vs completed)
   and same named preference (like vs dislike).
2. Negative controls: two liked games, playing a game without disliking
   another, unrelated projects, categories that should remain distinct.
3. Historical transitions: a statement from the past that is not
   necessarily inconsistent with a newer/current status.
4. Differing capitalization of project names and paraphrased dislikes.
5. Exact duplicate controls across legacy and curated records.

### Known baseline limitations to measure (not conceal)

The test corpus explicitly expects detector errors:

- Potential **false positives** P04, P06, G06: transitions over time
  naively mistaken for simultaneous contradictions.
- Potential **false negatives** P05, G07: differing name casing and
  phrasing not reliably detected by the narrow regex.
- Predicted 24-case detector confusion matrix:
  **TP=8, FP=3, FN=2, TN=11**; precision ~=0.727, recall =0.800.
- Predicted duplicate matrix: **2 TP, 0 FP, 0 FN, 22 TN**.

These numbers are predictions from static review, not a verified
Windows evaluation. Eight added tests explicitly check the proposed
baseline so a mismatch is visible, not silently declared success.

A "possible conflict" is a request for review, not proof of what
the user actually likes or whether a project is currently active.
Real-world context, corrections, dates and provenance are required
for much stronger conclusions.

## Direct recall coverage gap

Local Assistant._direct_reply uses this priority:

    identity
    -> StructuredMemory.direct_recall
    -> memory_recall_reply (legacy, conditional)
    -> dialogue_recall_reply

This prioritizes curated notes for the broad curated-recall patterns,
but the handlers have separate question patterns and do not reconcile
information across sources. The NE1E.1 shadow runs only in the
local model-context path, not on deterministic direct replies.

The new tests characterize a synthetic example:

- Curated Memory Library: Atlas — Proyek Atlas sudah selesai.
- Legacy facts: user.project — Proyek Atlas masih dikerjakan.

Asking a broad curated question chooses the curated record.
But asking "Proyek apa yang sedang saya kerjakan?" invokes a strict
legacy direct-recall pattern and can return "masih dikerjakan" even
when the curated record describes a completed project. This is a
**known undesirable reliability risk**, not a correct answer to ship.
The tests observe current behavior so a later change is deliberate.

Do not assume a new record always supersedes an old one without
explicit user correction, status evidence or temporal provenance.
The safe future result may be a qualified answer or abstention.

## Windows QA

Close the app first, then from repository root:

    git fetch origin
    git switch --track origin/feature/h39-ne1e2-memory-evidence-evaluation

    python -m satou.memory.evidence_eval_h39ne1e
    python -m unittest discover -s tests -p "test_h39ne1e2_memory_evidence_evaluation.py" -v
    python -m unittest discover -s tests -p "test_h39ne1e1_memory_evidence_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

Expected evaluation line prefix:

    H39-NE1E.2 synthetic-only memory shadow evaluation cases=24 ...

The eight added tests validate the evaluation and its honesty, not
whether memory accuracy is sufficiently high for production.

## Next roadmap step

H39-NE1E.3: improve temporal and language-variant detectors, first
within the shadow and against both fixed and additional untouched
synthetic holdouts. Then reconcile direct-recall routing with explicit
provenance, confidence and a unified context budget in a separately
gated production milestone. Never silently migrate or erase old
SQLite data. Preserve Groq isolation and user consent.

**No Windows NE1E.2 test or desktop build is yet verified.**
