# H39-NE1E.3a — Exact Named-Subject Matching Hotfix
Date: 2026-11-28
Base: feature/h39-ne1e3-temporal-memory-shadow
Branch: feature/h39-ne1e3a-exact-subject-hotfix

## Owner's real Windows QA of NE1E.3

The user ran the complete NE1E.3 milestone on Windows and provided logs:

- Frozen v1 24-case baseline: TP=8 FP=3 FN=2 TN=11;
  precision=0.727, recall=0.800.
- v2 original 24 cases: TP=10 FP=0 FN=0 TN=14;
  precision=1.000, recall=1.000.
- v2 new 18-case holdout: TP=7 FP=1 FN=0 TN=10;
  precision=0.875, recall=1.000.
- The false positive is exactly case **H06** (Orion East / Orion West).
- NE1E.3 focused: 12 tests, **1 failure**.
- H39 suite: 683 tests, **1 failure, 1 skipped**.
- Full regression: 5,136 tests, **1 failure, 6 skipped**.
- Desktop .NET build: succeeded with **one known CS0649 warning**
  (SettingsForm.receiveFacts unused).

No other failures were indicated by these runs. All three unittest
commands failed because they included the same failing H06 test.
The previously claimed 100%-precision holdout outcome was a TARGET,
not achieved on Windows. This hotfix does not alter the hand-labeled
ground truth to make test results green.

## Root cause

The previous v2 proper-name regex limited the number of consecutive
capitalized words to four. On text formed from a curated title plus
body, e.g.:

    Orion West Proyek Orion West sudah selesai.

the regex could split the string into:

    Orion West Proyek Orion
    West

After splitting on the generic word "Proyek", the first segment could
yield two artificial names: "Orion West" and the fragment "Orion".
The substring-matching function then accepted "Orion" inside
"Orion East" as a shared subject. Opposite project statuses were
incorrectly marked contradictory.

This is a **named-entity extraction bug**, not a temporal status
or a contradictory fact.

## Fix

The only production-adjacent change is in:

    satou/memory/evidence_shadow_v2_h39ne1e.py

- Do not truncate a run of consecutive capitalized name words.
- Include short but meaningful final name tokens (e.g. Orion A,
  Orion B, Orion AI, Orion UI, Nebula One, Nebula Two).
- Split on generic context labels such as "Proyek" and retain
  complete proper-name spans; never keep an artificial fragment
  that was created by the old four-token limit.
- When BOTH memory items carry explicit proper names, require
  intersection of complete names, not a shared substring/prefix.
- When ONE item has no capitalized name (common in lowercase
  legacy facts), retain the existing conservative fallback:
  case-insensitive exact phrase checking against the known name.

Examples:
- Orion East (active) vs Orion West (completed): NO conflict.
- Orion East (active) vs Orion East (completed): possible conflict.
- proyek orion east (lowercase) vs Orion East (completed):
  possible conflict.
- Hollow Knight vs Hollow World: NO conflict.
- Orion A vs Orion B, Orion AI vs Orion UI: NO conflict.

This is still a *syntactic heuristic* and does not provide general
entity resolution or verified user truth. Some nicknames, aliases,
misspellings, ambiguous names and untyped passages will be missed.
A zero-conflict counter is NOT proof of memory accuracy.

## Additional regression tests

The previous test remains intact:

    test_additional_18_synthetic_challenges

The hotfix adds four focused tests:
- H06 exact two-project isolation and no truncated name fragments.
- Distinct same-prefix two-word names, both orders, including short
  A/B and AI/UI suffixes.
- Same full two-word name still reports a possible conflict.
- Lowercase legacy name still matches the correct curated subject.

No old expected metric was changed. In particular, holdout H06
still has expected_conflict=False.

## Security and architectural boundaries

- The feature remains the same opt-in, default-off local shadow.
  SATOU_MEMORY_SHADOW_ENABLED=false unless explicitly enabled.
- Only already-selected local snippets are inspected. No new
  database retrieval, write, migration, automatic merging,
  deletion, new external dependency or external network.
- Original memory context, prompt selection, user-facing answer,
  deterministic direct recall and response generation are unchanged.
- Managed Capri/Groq cloud messages never include personal local
  memory from this path.
- Diagnostics remain anonymous aggregate counters, not raw user data.
- The baseline v1, the fixed 24-case v2 suite and the 18-case
  additional challenge corpus remain unchanged and comparable.

## Windows validation (not yet re-run for the hotfix)

Close the app before switching branches. Run:

    git fetch origin
    git switch --track origin/feature/h39-ne1e3a-exact-subject-hotfix

    python -m satou.memory.evidence_eval_v2_h39ne1e
    python -m unittest discover -s tests -p "test_h39ne1e3_temporal_memory_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

Expected synthetic holdout if corrected:
    v2_holdout cases=18 TP=7 FP=0 FN=0 TN=11
    precision=1.000 recall=1.000 fp_ids=- fn_ids=-

Expected focused test count: 16 tests, no failures. Expected H39
suite: 687 tests (one skipped); full suite: 5,140 tests (six skipped).
These are counts inferred from the previous logs + four new tests;
the actual Windows command output is authoritative.

One build warning CS0649 is already known and unrelated to this fix.

## Next

After owner Windows QA passes, proceed to H39-NE1E.4 provenance
and direct-recall reconciliation **in non-destructive shadow mode**.
Do not auto-promote memory conflicts into actual answers, delete old
facts or send personal data to Groq.

**Checkpoint status**: code and documentation committed on GitHub.
Windows hotfix QA is pending; do not call it passed yet.
