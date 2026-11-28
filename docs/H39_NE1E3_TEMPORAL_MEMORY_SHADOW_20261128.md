# H39-NE1E.3 — Temporal & Language-Aware Memory Shadow
Date: 2026-11-28
Base: feature/h39-ne1e2-memory-evidence-evaluation
Branch: feature/h39-ne1e3-temporal-memory-shadow

## Previous milestone, verified by owner on Windows

NE1E.2:
- 24 synthetic cases: TP=8, FP=3, FN=2, TN=11;
  precision=0.727, recall=0.800.
- NE1E.2 focused: 8 tests OK.
- H39 regression: 671 tests OK (one skipped).
- Full Python regression: 5,124 tests OK (six skipped).
- Desktop .NET build succeeded with existing CS0649 warning on
  SettingsForm.receiveFacts.

These results measure *synthetic detector quality*, not the accuracy of
Satou/Capri's real conversations.

## Reason for this change

The v1 shadow could confuse:
- a historical project state with a simultaneous contradiction,
- a previously liked game with the user's newer preference,
- two phases of the same project,
- a lower-case name with a differently capitalized proper name,
- "berhenti menyukai" with an ordinary positive preference.

H39-NE1E.3 adds an explicitly versioned conservative v2 so the
original v1 24-case benchmark remains fixed and comparable.

## Changes

- New satou/memory/evidence_shadow_v2_h39ne1e.py:
  wraps the old inspect_local_memory() and re-evaluates ONLY
  its anonymous "possible_conflicts" count.
- Original context character budgets, legacy/curated parsing,
  source selection, ranking, exact duplicate detection, and aggregation
  remain unchanged.
- Proper-name spans now match case-insensitively, without treating
  "Hollow Knight" as automatically identical to "Hollow World".
- Generic words in curated titles do not count as named subjects.
  Curated titles help *match* a subject, never prove fact content.
- Messages explicitly scoped to the past (e.g. "dulu", "sebelumnya",
  "pernah") are conservatively excluded from direct current conflict
  classification. A single memory describing BOTH past and present
  statuses is also excluded; the detector does not infer which
  information supersedes which.
- Different project phase labels ("tahap satu", "tahap dua") do not
  generate a conflict from opposite statuses.
- Negative preferences recognize additional forms such as
  "tidak lagi suka" and "berhenti menyukai".
- Existing SATOU_MEMORY_SHADOW_ENABLED remains default OFF. If opted in,
  Assistant._observe_memory_shadow uses the v2 detector, logs safe
  counters with [H39-NE1E.3], and still passes the ORIGINAL unmodified
  selected context to the local model.
- Managed Groq Capri typed chat, explicit cloud paths, and Qwen public
  session fallback never read these local personal-memory contexts.
- No schema/database migration, manual review bypass, new external
  dependency, new GUI, voice mutation, permission or tool execution.

## Evaluation and acceptance

New evaluator:
  satou/memory/evidence_eval_v2_h39ne1e.py

Runs the original fixed 24 cases with BOTH original v1 and new v2,
plus **18 additional synthetic challenge cases** (H01-H18).
It emits only aggregate TP/FP/FN/TN, duplicate metrics and fixed
synthetic case IDs. No personal memory text, database or model input
is needed. The holdouts are also authored synthetic examples; they
are NOT statistically representative of production conversations.

Targeted expected counts (must be confirmed by Windows QA):
- Frozen v1 24: TP=8 FP=3 FN=2 TN=11 (owner verified NE1E.2).
- V2 original 24: TP=10 FP=0 FN=0 TN=14.
- V2 challenge 18: TP=7 FP=0 FN=0 TN=11.
- Duplicate metrics unchanged (original two and challenge one).

Passing all tests means "fits these labeled small test cases";
it does NOT prove real world precision=100%. Names may be misspelled,
quotes may include other people's statements, meaning may be
ambiguous, and actual temporal evidence needs provenance and dates.

## Windows QA

Close application processes and run from repository root:

    git fetch origin
    git switch --track origin/feature/h39-ne1e3-temporal-memory-shadow

    python -m satou.memory.evidence_eval_v2_h39ne1e
    python -m unittest discover -s tests -p "test_h39ne1e3_temporal_memory_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39ne1e2_memory_evidence_evaluation.py" -v
    python -m unittest discover -s tests -p "test_h39ne1e1_memory_evidence_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

Optional, only for local chat-model-context inspection:

    SATOU_MEMORY_SHADOW_ENABLED=true
    SATOU_PROFILE=true

Then restart the Python runtime. Observe anonymous count-only lines
marked [H39-NE1E.3]. In this milestone, the flag does not affect
the text or audio responses, local SQLite, or Groq.
To stop, set SATOU_MEMORY_SHADOW_ENABLED=false and restart.

## Known remaining limits

1. The shadow only inspects memories already selected by the existing
   legacy and managed retrievers; it cannot measure recall of items
   that the old retrievers never returned.
2. Deterministic direct-memory replies use a separate precedence path,
   which may select an old Legacy Fact despite a conflicting curated
   project note. The NE1E.2 audit covers this failure on synthetic data.
3. There is no reliable per-fact time scope, explicit correction chain,
   source/user confirmation strength, semantic equivalence, global
   retrieval budget or model-level response fidelity evaluation.
4. v2 intentionally abstains on historical/status-mixed statements.
   This reduces false alerts on the fixed corpus but can miss true
   ambiguities in live memory. Avoid interpreting zero conflict count
   as validation of facts.
5. Memory privacy is unchanged: local DB is not shared to Groq, and
   companion cloud remains a separate publicly consented session.

## Proposed next milestone

H39-NE1E.4: design a local provenance-and-time scope policy and
*observe* deterministic direct recall against both sources on
temporary synthetic databases; eventually add a guarded option for
conservative disambiguation. Production changes require separate QA
and explicit approval. Do not silently overwrite or auto-delete
legacy/curated user records.

**Status:** Code committed to GitHub. Windows testing for this milestone
is pending owner results; do not claim pass before seeing the logs.
