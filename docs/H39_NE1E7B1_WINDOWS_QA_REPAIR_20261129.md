# H39-NE1E.7B.1 — Windows QA regression repair and Qwen diagnostics

Date: 2026-11-29
Branch: feature/h39-ne1e7b1-windows-qa-repair
Base: feature/h39-ne1e7b-local-memory-extraction-shadow
Status: WINDOWS AUTOMATED QA ACCEPTED (owner log Pasted text(20261128-173025).txt); manual Windows correction UI 6B QA still PENDING

## Evidence: owner Windows log

Source: Pasted text(20261128-172423).txt.

- Focused H39-NE1E.7B: 29 tests OK.
- Entire H39: 871 tests, OK (1 skipped).
- Full Python: 5,324 tests, FAILED (failures=5, skipped=6).
- .NET: build succeeded with one existing CS0649 warning in SettingsForm.receiveFacts.
- Offline evaluator: 16 synthetic cases; 6 supported proposals, zero misses. This is a validator preview, not live model accuracy.
- Live local Qwen: 16 synthetic cases, 0 supported positives, 6 positive misses, 10 correct negative cases, 15 invalid_or_blocked. Note: ten of those 15 are expected preflight exclusions of negative cases, not ten model failures. The aggregated original output cannot identify the exact causes for the other five; one of six positives was not counted invalid (possibly a valid abstention).
- The original interactive ollama run prompt was given a Python command as conversational input once; this was not executing Python. The later correct PowerShell Python invocation reproduced the zero-positive result.

## Windows owner acceptance for this repair (2026-11-28 log)

From Pasted text(20261128-173025).txt:
- Focused V1 semantic-shadow: **32/32 OK** (0.046s).
- Legacy Memory Suggestions: **22/22 OK** (0.617s).
- Legacy natural game follow-up: **13/13 OK** (0.365s).
- Legacy no-save/privacy: **13/13 OK** (0.286s).
- Full Python: **5,327 tests, OK (6 skipped)** (43.491s). All five previous regressions disappeared.
- Desktop .NET: **build succeeded** (1 existing CS0649 warning on SettingsForm.receiveFacts).
- Live local Qwen, 16 fixed synthetic cases: supported_proposals=0, missed_proposals=6, abstained_correctly=10, invalid_or_blocked=15.
- Diagnostic reason histogram: **source_mismatch=5**, **model_abstained=1**, **unsafe_or_unqualified_input=10**. The ten negative controls were rejected before any model call. All five source mismatches are among the six positive cases; the remaining positive case is a valid abstention. No evidence in this log identifies the *exact* text transformations that caused source mismatch (diagnostics intentionally suppress raw Qwen output).
- This is a V1 protocol problem requiring model to echo a complete sentence EXACTLY; it does not by itself prove Qwen understands or fails to understand project/preference/activity semantics. Do not loosen privacy filters to improve metrics.

The subsequent **NE1E.7B.2 source-bound V2** experiment isolates that full-echo bottleneck. Its results are **not yet validated by the owner**. Compare V1 and V2 on the same synthetic cases without writing memories.

## Five full-suite regressions

1. test_live_followup_grounding_s13_d2c3b1 — Hollow Knight pending proposal disappeared.
2. test_memory_suggestions_s13_d2c1 — three tests expecting a review queue of one instead found zero, both in completed text/stream and across character switch.
3. test_privacy_ack_s13_d2d1 — one test expected zero curated memories, but an older conversation statement had already been auto-promoted before the no-save turn.

LIKELY cause (the owner's .env has not been inspected): the tests built Settings with memory_suggest_enabled=True without explicitly setting new memory_safe_auto_approve_enabled=False. The new flag loads from SATOU_MEMORY_SAFE_AUTO_APPROVE_ENABLED in the process environment or .env. If this flag is true, formerly review-only test fixtures now silently auto-approve candidates, exactly matching the five assertions.

Repair: add explicit memory_safe_auto_approve_enabled=False to only the three affected legacy test fixtures. No production code changed for auto approval, suggestion capture, privacy, cloud, memory stores or recall; NE1E.7A opt-in tests remain separate and valid. Tests must not inherit unrelated owner .env flags when asserting review-only contracts.

## Safe diagnostic repair

- scripts/evaluate_memory_shadow_h39ne1e7b.py now supports --diagnostics.
- This option prints a histogram of static Python validator reason codes and each FIXED SYNTHETIC case ID with reason and category; never prints source sentence, Qwen response, subject, provider exception text or personal memory.
- It distinguishes model_unavailable, invalid_model_output, invalid_schema, source_mismatch, unsupported_subject, model_abstained and normal preflight exclusion.
- Three added focused tests assert redaction, provider-failure diagnostics and offline-only behavior, bringing the focused 7B suite from 29 to 32 test methods.
- This is a diagnostic, not a relaxed policy or a guarantee that the model will be accurate.

## Windows owner acceptance commands

Run from repo root:

    git fetch origin
    git switch --track origin/feature/h39-ne1e7b1-windows-qa-repair
    python -m unittest discover -s tests -p "test_h39ne1e7b_local_memory_shadow.py" -v
    python -m unittest discover -s tests -p "test_memory_suggestions_s13_d2c1.py" -v
    python -m unittest discover -s tests -p "test_live_followup_grounding_s13_d2c3b1.py" -v
    python -m unittest discover -s tests -p "test_privacy_ack_s13_d2d1.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

Optional explicit LOCAL Qwen synthetic-only diagnosis:

    python -m scripts.evaluate_memory_shadow_h39ne1e7b --live-local --model qwen3.5:4b-q4_K_M --diagnostics

To challenge environment isolation without changing persisted settings, run in PowerShell:

    $old = [Environment]::GetEnvironmentVariable("SATOU_MEMORY_SAFE_AUTO_APPROVE_ENABLED", "Process")
    try {
      $env:SATOU_MEMORY_SAFE_AUTO_APPROVE_ENABLED = "true"
      python -m unittest discover -s tests -p "test_memory_suggestions_s13_d2c1.py" -v
      python -m unittest discover -s tests -p "test_live_followup_grounding_s13_d2c3b1.py" -v
      python -m unittest discover -s tests -p "test_privacy_ack_s13_d2d1.py" -v
    } finally {
      [Environment]::SetEnvironmentVariable("SATOU_MEMORY_SAFE_AUTO_APPROVE_ENABLED", $old, "Process")
    }

## Safety and acceptance boundary

NE1E.7B remains proposal-only shadow with no SQLite write, cloud upload, automatic memory correction or live-user ingestion. Its default CLI preview is offline. Qwen showed 0/6 positive in this live synthetic session; do not trust it for automated management. Keep all production auto-memory switches optional and use synthetic profile for runtime tests. NE1E.6B manual Windows desktop correction UI QA remains a separate pending gate. After the new diagnostic run, fix the evidenced local provider/schema/prompt issue rather than weakening filters blindly.
