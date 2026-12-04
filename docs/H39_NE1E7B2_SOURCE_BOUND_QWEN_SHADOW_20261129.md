# H39-NE1E.7B.2 — Source-bound Qwen semantic shadow, V1/V2 comparison

Date: 2026-11-29
Branch: feature/h39-ne1e7b2-source-bound-shadow
Base: feature/h39-ne1e7b1-windows-qa-repair
Status: WINDOWS AUTOMATED QA ACCEPTED (owner log Pasted text(20261128-174026).txt); model quality challenged further in NE1E.7C

## Accepted previous Windows checkpoint

Source: Pasted text(20261128-173025).txt.

- H39-NE1E.7B.1 focused: **32/32 OK**.
- Legacy review-only suggestions: **22/22 OK**.
- Live follow-up grounding: **13/13 OK**.
- Privacy/no-save scenarios: **13/13 OK**.
- Full Python suite: **5,327 tests, OK (6 skipped)**.
- Windows desktop .NET build: **succeeded**; pre-existing CS0649 warning on SettingsForm.receiveFacts.
- Local Qwen V1 shadow on 16 **synthetic** cases: 0/6 positive category proposals accepted; 5 rejected as source_mismatch and 1 model_abstained; 10/10 negative controls were prefiltered as unsafe_or_unqualified_input. All these results are source-bound to the owner's log, not newly rerun here.

The V1 weakness is asking a small local model to copy the *entire* user sentence exactly into the JSON "evidence" field. Any change in capitalization/punctuation/wording caused fail-closed source_mismatch. The exact transformed text is intentionally absent from diagnostics; this log does NOT establish whether the five rejected categories would otherwise have been correct.

## Owner acceptance, 2026-11-28 log

- V2 focused **25/25 OK**; V1 focused **32/32 OK**.
- H39 **899 OK (1 skipped)**; full Python **5,352 OK (6 skipped)**; .NET desktop build succeeded, with pre-existing CS0649 warning.
- V1 live local: **0/6** successful, five source_mismatch and one model_abstained.
- V2 live local: **6/6 strict_correct**, no wrong subjects/categories, six model-produced positive proposals accepted as *untrusted*, and ten negative preflight exclusions.
- The ten negatives never reached Qwen. This is NOT a claim that Qwen safely abstains on ambiguous eligible utterances.
- New **H39-NE1E.7C Indonesian Semantic Challenge** adds 60 independent synthetic cases to measure precisely that blind spot. See docs/H39_NE1E7C_INDONESIAN_SEMANTIC_CHALLENGE_20261129.md.

## V2 design and rationale

V2 removes the model-generated "evidence" field entirely.

- **Trusted caller** owns original complete source string. A future production integration must additionally prove this caller is a legitimate completed user turn; this milestone makes NO such connection.
- **Local model** returns only {"kind": "project|preference|activity|none", "subject": "exact phrase from source"}.
- **Python validator** checks the original source with the existing V1 eligibility/privacy veto, rejects duplicate/extra JSON keys and invalid types, and requires a whole-word subject span in the caller-supplied source. Every surviving result is labeled **untrusted_proposal**.
- **Evaluation** checks a fixed corpus of 16 synthetic Indonesian cases, with 6 positive expected labels and 10 negative controls. Separate metrics distinguish category accuracy from exact entity/topic accuracy. Neither evaluator nor proposal module opens SQLite or modifies memory, changes cloud policy, or accesses actual user transcripts.
- **No silent fallback** from V2 to V1. Both protocols are independently selectable, and V1 remains the default so existing tests and benchmarks are comparable and unchanged.

### Files

- NEW satou/memory/semantic_extraction_shadow_h39ne1e7b2.py
- UPDATED scripts/evaluate_memory_shadow_h39ne1e7b.py
- NEW tests/test_h39ne1e7b2_source_bound_shadow.py

There is **no modification** to satou/core/assistant.py, UI, settings, legacy automatic memory, store, recall, follow-up controller, database schema, Groq routing or user profile.

### Synthetic metrics

The V2 output reports:
- supported_proposals: category accepted by the source-span validator and matches synthetic expected category.
- false_proposals: any negative control got a proposal despite guard.
- wrong_category: source-supported candidate had a mismatched category.
- missed_proposals: expected positive was rejected, absent or had wrong category.
- subject_correct: model subject text matched the canonical synthetic target.
- subject_wrong: accepted subject span was NOT the expected target, e.g. "proyek" instead of "Atlas".
- subject_missing: no accepted candidate for a positive item.
- **strict_correct**: BOTH category and canonical subject matched. This is the important acceptance metric for V2; do not cite category-only success as end-to-end extraction success.
- invalid_or_blocked: combines validator failures and expected negative preflight rejections; inspect reason histogram with --diagnostics instead of assuming every blocked item is a model failure.

Offline preview uses hardcoded correct JSON as a **validator self-check, not a measurement of Qwen**. Live local tests with --live-local are explicit opt-in and use ONLY fixed synthetic messages.

## Windows QA acceptance

From the repository root:

    git fetch origin
    git switch --track origin/feature/h39-ne1e7b2-source-bound-shadow
    python -m unittest discover -s tests -p "test_h39ne1e7b2_source_bound_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39ne1e7b_local_memory_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    python -m scripts.evaluate_memory_shadow_h39ne1e7b --protocol v2 --diagnostics

Optional real Qwen evaluation, LOCAL ONLY, fixed 16 synthetic inputs:

    python -m scripts.evaluate_memory_shadow_h39ne1e7b --protocol v1 --live-local --model qwen3.5:4b-q4_K_M --diagnostics
    python -m scripts.evaluate_memory_shadow_h39ne1e7b --protocol v2 --live-local --model qwen3.5:4b-q4_K_M --diagnostics

The two calls are serial and explicit. Do not paste Python commands inside an interactive ollama run model session. If the actual installed tag differs, check ollama list from PowerShell. The output is aggregate counts and fixed synthetic case ID/reason strings, not raw responses, subjects or historical chat. Measure how many cases are **strict_correct** while false_proposals remains zero on a larger and more varied corpus before considering any live integration.

## Acceptance boundaries / next milestones

- V2 is not proof that Qwen understands or can be trusted with autonomous personal memory. A validated source span is a lexical provenance bound, not an independent semantic truth check.
- All real automatic extraction remains the narrow and opt-in deterministic NE1E.7A path. V2 is not connected to the user-chat pipeline, SQLite, memory correction, or cloud.
- The user remains reviewer/editor; explicit deletion must suppress future re-ingestion, and correction precedence/rollback must be based on human-confirmed evidence.
- Natural topical follow-up and occasional idle-initiated Capri conversation are still planned with cooldowns and opt-in controls; this milestone does NOT change these features.
- H39-NE1E.6B **manual native Windows Memory Correction UI acceptance** remains pending and is required before correction decisions alter actual direct recall.
- Future work: broaden adversarial/colloquial Indonesian synthetic corpus; check category+subject confusion, temporal changes, sarcasm, ownership and multiple topics; only then consider a provenance-aware runtime observation and a review UI. Do not integrate V2 for automatic writes without a separately tested independent semantic policy and human override.
