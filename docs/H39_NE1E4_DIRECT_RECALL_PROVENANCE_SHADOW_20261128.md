# H39-NE1E.4 — Local Direct Recall Provenance Shadow
Date: 2026-11-28
Base: feature/h39-ne1e3a-exact-subject-hotfix
Branch: feature/h39-ne1e4-provenance-direct-recall-shadow

## Verified Windows baseline from owner

H39-NE1E.3a passed on Windows:
- Frozen v1 synthetic baseline: TP=8 FP=3 FN=2 TN=11 (24).
- v2 fixed 24: TP=10 FP=0 FN=0 TN=14.
- v2 challenge 18: TP=7 FP=0 FN=0 TN=11.
- Focused tests: 16/16 OK.
- H39 regression: 687 tests OK (1 skipped).
- Full Python: 5,140 tests OK (6 skipped).
- Desktop .NET build succeeded; existing warning CS0649.

These small synthetic scores are NOT real memory accuracy estimates.

## Purpose

A legitimate legacy fact can be out of step with a later,
user-curated note. Existing deterministic direct recall routes have
different strict question patterns:

- "Proyek apa yang sedang saya kerjakan?" reads Legacy Facts.
- "Apa yang kamu ingat tentang proyek?" reads Structured Memory.

For example, synthetic Atlas legacy can say "masih dikerjakan" while
the curated note says "sudah selesai". The answer is taken from only
one of those sources. The v2 local model-context shadow does NOT cover
the deterministic direct-memory reply path.

H39-NE1E.4 adds read-only local observability *after* successful
direct-memory replies, on both text and streaming paths, under
the existing SATOU_MEMORY_SHADOW_ENABLED opt-in flag.
No change is made to answer selection, cloud routing or SQLite data.

## Files

- satou/memory/direct_recall_shadow_h39ne1e4.py
  Standalone bounded local reader and pure provenance comparator.
- satou/core/assistant.py
  Observe only successful local direct-memory answers; cloud, ordinary
  non-direct turns and disabled shadow do NOT read stores for this audit.
- tests/test_h39ne1e4_direct_recall_provenance_shadow.py
  Temporary-directory synthetic SQLite testing, not live user memory.
- docs/H39_NE1E4_DIRECT_RECALL_PROVENANCE_SHADOW_20261128.md

## Read boundaries

- Only owner="user" Legacy Facts, through list_fact_details(),
  max 60 records (three 20-item pages). If more records exist,
  explicitly set legacy_truncated, not a false exhaustiveness claim.
- Only scope="shared" Structured Memory via list_entries(), max
  24 records by the existing store quota.
- Compare project with project, preference with preference.
  Unrelated notes are ignored, not an error.
- Never read character experiences, assistant-owned facts, generic
  memories, screenshots, personal files, history, perception, web
  evidence or cloud messages.
- Existing companion-memory source reply remains exactly unchanged.

The detector builds a temporary in-function pair comparison; the
returned immutable report stores only categories, route pattern
enum, bounded counters, edited-time relationship counts, and
the truncated Boolean. No names, record IDs, actual timestamps,
content, paths or exact queries are held in the report.
Profile logs are fixed anonymous aggregate summaries only.

## Provenance and time meaning

For each *possible* cross-source contradiction, compare updated_at
timestamps if BOTH parse as timezone-aware ISO strings.

- curated_edited_later: edited timestamp of curated record is later.
- legacy_edited_later: edited timestamp of legacy record is later.
- same_or_unknown_time: equal or insufficient/invalid time data.

Timestamps do NOT verify truth, represent effective validity dates,
or authorize overwriting older facts. Even if curated is more
recent, it could be a typo or an unrelated edit. Real reconciliation
needs explicit user corrections or verified temporal provenance.
Historical statements and project-stage distinctions remain
conservatively excluded by the previous NE1E.3a detector.

## Quality and security boundaries

- No migration, deletion, overwriting, prompt mutation, re-ranking,
  cloud upload, permission grant, new model, or external library.
- Off by default, same prior flag. An exception in optional audit
  is nonfatal to the existing answer.
- The existing character-specific and cloud isolation remain.
- No real memory should be uploaded as part of QA.
- A zero-conflict counter is not proof all personal facts agree;
  only explicitly matched named candidates are inspected.
- The 60-record legacy cap may omit older records and is clearly
  disclosed in the report.
- The old source precedence flaw is *observed*, NOT fixed yet.

## Windows QA

Close Satou/Capri first. From repository root:

    git fetch origin
    git switch --track origin/feature/h39-ne1e4-provenance-direct-recall-shadow

    python -m unittest discover -s tests -p "test_h39ne1e4_direct_recall_provenance_shadow.py" -v
    python -m satou.memory.evidence_eval_v2_h39ne1e
    python -m unittest discover -s tests -p "test_h39ne1e3_temporal_memory_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

Optional: enable SATOU_MEMORY_SHADOW_ENABLED=true and
SATOU_PROFILE=true in the LOCAL Python runtime and restart.
Run a local direct-memory question and check for anonymous
[H39-NE1E.4] counters. Disable the flag again if not required.
Do not share private raw memory/database/text logs.

## Next milestone

After Windows validation, H39-NE1E.5 should design, simulate and
test a conservative source-selection policy with user-confirmed
supersession (corrected facts), unknown/abstention cases, explicit
owner scope, effective time and rollback. Keep it shadow-only
until the user approves a separate production migration.

**Status (2026-11-28 owner Windows checkpoint): VERIFIED.** Focused 19/19 OK; H39 706 tests OK (1 skipped); full Python 5,159 tests OK (6 skipped); desktop .NET build succeeded with pre-existing CS0649 warning. v2 synthetic fixed/holdout scores remain 100% on only 42 labelled examples; this does not prove real-world accuracy. H39-NE1E.5 has moved to a separate experimental branch and remains shadow-only.
