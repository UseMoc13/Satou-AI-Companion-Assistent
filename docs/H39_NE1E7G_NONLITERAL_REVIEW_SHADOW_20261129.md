# H39-NE1E.7G — Explicit Nonliteral Context Review (SHADOW ONLY)

Date: 2026-11-29
Branch: feature/h39-ne1e7g-nonliteral-review-shadow
Base: feature/h39-ne1e7f-generalization-necessity-audit
Status: OWNER WINDOWS QA ACCEPTED; FIXED-CORPUS REGRESSION PASSED; INDEPENDENT GENERALIZATION NOT ESTABLISHED

## 7F Windows evidence accepted

Source: Pasted text(20261128-182509).txt (2,105 lines), owner QA from the 7F branch.

- Focused 7F: **33/33 tests OK**.
- All H39: **1,029 tests OK (1 skipped)**.
- Full Python suite: **5,482 tests OK (6 skipped)**.
- Desktop .NET build succeeded, with pre-existing CS0649 warning (SettingsForm.receiveFacts).
- Original 7F Python-only synthetic 66: positives 30, negatives 36, strict_correct **18/30**, missed_positive **12**, false_positive **12/36**, correct_negative **24/36**.
- LIVE LOCAL Qwen V3 on these SAME 66: strict_correct **18/30**, missed_positive **12**, false_positive **10/36**, correct_negative **26/36**. Qwen abstained in t07 (fictional account) and t12 (dream).
- All 12 previously eligible negative traps received Python proposals; Qwen stopped only **2/12** while the remaining 10/12 were still proposed as untrusted personal facts.
- Exactly **31** model-attempt paths; false_positives_vetoed_by_hybrid **2**, correct_positives_lost_to_hybrid **0**.
- 24 other negatives were already stopped by the deterministic 7D review gate (12) or preflight (12); those do NOT measure Qwen semantic skill.
- The prior 25/25 synthetic V3 success did not generalize to these tricky negatives or novel grammar.

**Decision:** 7F passed as a diagnostic benchmark, but neither local Qwen V3 nor deterministic Python-only can safely approve general personal memory automatically on current evidence.

## 7G owner Windows acceptance (Pasted text(20261128-183920).txt)

- Focused 7G 33/33 OK; H39 **1,062 OK (1 skipped)**; full Python **5,515 OK (6 skipped)**.
- Desktop .NET build succeeded with the inherited CS0649 warning.
- Fixed 90-example Python baseline 24 false positives, 30/42 strict positives and 12 misses.
- New 7G deterministic context guard withheld all 24 flagged examples, retaining 30/42 strict positives, yielding 0 false positives on this curated fixed corpus. 24 additional negative holds, **0 additional positive holds**.
- REAL LOCAL V3 Qwen after 7G: same 30/42 strict positives, same 0 false positives, **0 additional Qwen vetoes** and **0 lost correct positives**. This does NOT mean Qwen became unnecessary for every future natural-language input.
- Guard code and 24 custom counterexamples were developed together, so this is a regression acceptance, **not an unbiased unseen false-positive evaluation**.
- H39-NE1E.7H now supplies 60 different adversarial sentences to expose boundary failures without tuning this 7G guard. See docs/H39_NE1E7H_ADVERSARIAL_SAFETY_RECALL_20261129.md. Do not infer production safety from a green fixed-fixture benchmark.

## 7G objective: avoid obvious fictional/counterfactual memory contamination

New satou/memory/nonliteral_review_shadow_h39ne1e7g.py is a *separate, shadow-only* conservative review layer. It is not a change to the existing 7D review gate, V3 classifier, memory writers, desktop code, tools, cloud or settings.

- First run the existing privacy and 7D review gate and preserve any original deny/hold reason.
- Only on otherwise eligible statements, identify **explicit context qualifiers**: afterthoughts after a comma ("bercanda kok", "itu cuma simulasi", "pura-pura saja", "itu adegan drama", "eits bohong", "ceritanya begitu") and terminal context frames ("dalam roleplay ini", "di dunia khayalanku", "di dalam mimpi").
- Return reason semantic_review_required, category nonliteral_context, before any model call. This is a conceptual **hold**, NOT a stored review queue item or proof the claim is false.
- A bare subject/title word "Mimpi", "Roleplay", "Skenario", "Simulasi" is deliberately NOT itself a hold; actual topic preferences should not be lost merely due to a keyword in a title.
- All other statements pass through the **unchanged** V3 classifier and Python subject extractor; model outputs remain untrusted. Unknown grammar remains unsupported rather than guessed.
- The guard is a limited phrase-based heuristic: it cannot understand every kind of irony, hidden quotation, multiple topics or multi-turn correction.
- No personal memory, documents, screen, voice recordings, SQLite, real conversation, network provider or UI is ever accessed by this milestone. Optional Qwen calls only fixed synthetic test sentences on localhost.

## Evaluation and limitations

New scripts/evaluate_memory_nonliteral_h39ne1e7g.py has three comparisons on identical fixed synthetic inputs:
1. OLD Python-only (7F unchanged).
2. 7G context review + Python-only.
3. Optional 7G context review + local Qwen V3 with --live-local.

The data:
- regression7f: **66 old 7F cases**, containing 30 positive / 36 negative; 12 known nonliteral traps are *post hoc* regression, NOT a new held-out result.
- counterexamples: **24 7G cases** built alongside this policy, 12 clean positive subject/title examples plus 12 explicitly nonliteral qualifiers. Useful for regression, but NOT an independently blinded sample.
- all: **90 cases**, 42 positive / 48 negative.

The report includes original strict_correct, false_positive, missed_positive, preflight_blocked and semantic_review_required. It ALSO separately prints:
- additional_review_holds and whether the original label was positive or negative;
- false_positives_withheld_by_guard (only deterministic holds);
- strict_positives_withheld_by_guard (legitimate positives lost);
- hybrid_false_positives_vetoed and hybrid_correct_positives_lost (only local model incremental impact).

**Fixed-corpus regression targets, still to verify on Windows**:
- For 7F alone, the 12 formerly surviving nonliteral traps should now be held while the original 18 supported positives remain; the 12 novel syntax positives are still missed.
- For new 7G counterexamples, 12 nonliteral inputs should be held while the 12 keyword-as-title positives remain eligible.
- On all 90, Python baseline is expected to show 24 false positives and 30 strict positives; 7G guarded Python is intended to hold 24 more negative proposals with 0 lost strict positives on THIS chosen corpus. This is a deterministic policy assertion, **NOT a generalizable safety guarantee or improvement to Qwen intelligence**.
- Do not claim automatic user memory approval or saved facts: shadow remains untrusted and disconnected.

## Windows PowerShell QA

From the repository root:

    git fetch origin
    git switch --track origin/feature/h39-ne1e7g-nonliteral-review-shadow

    python -m unittest discover -s tests -p "test_h39ne1e7g_nonliteral_review_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39ne1e7f_generalization_necessity_audit.py" -v
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

The next commands are OFFLINE / 0 model calls:

    python -m scripts.evaluate_memory_nonliteral_h39ne1e7g --corpus regression7f --diagnostics
    python -m scripts.evaluate_memory_nonliteral_h39ne1e7g --corpus counterexamples --diagnostics
    python -m scripts.evaluate_memory_nonliteral_h39ne1e7g --corpus all --diagnostics

Optional REAL LOCAL Qwen on FIXED synthetic sentences only:

    python -m scripts.evaluate_memory_nonliteral_h39ne1e7g --live-local --corpus regression7f --diagnostics
    python -m scripts.evaluate_memory_nonliteral_h39ne1e7g --live-local --corpus counterexamples --diagnostics

Or complete:

    python -m scripts.evaluate_memory_nonliteral_h39ne1e7g --live-local --model qwen3.5:4b-q4_K_M --diagnostics

Review additional_review_holds_negative, additional_review_holds_positive, false_positives_withheld_by_guard, strict_positives_withheld_by_guard, hybrid_false_positives_vetoed, hybrid_correct_positives_lost, missed_positive, false_positive separately; do not mistake a pre-model hold for model semantic success.

The default command is offline; it never calls Ollama. Diagnostics print fixed IDs and allowlisted reason codes, not raw texts, model outputs, subject names or secrets. There is no write path into production memory.

## What next

7G needs independent owner Windows QA and repeated truly new tests written without consulting this implementation. For real users, a review/confirmation flow with provenance is ultimately more robust than adding endless regexes. Extending Python syntax to the 12 novel 7F positives must separately measure recall against negative safety, and cannot silently lower the guard or privacy threshold just to reach 100%.

Native NE1E.6B manual Windows correction UI acceptance remains pending, independently of these synthetic memory classifiers.
