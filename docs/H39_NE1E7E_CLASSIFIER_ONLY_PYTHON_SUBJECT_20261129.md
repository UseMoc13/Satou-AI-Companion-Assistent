# H39-NE1E.7E — Classifier-Only Qwen + Python Source Subject (Shadow)

Date: 2026-11-29
Branch: feature/h39-ne1e7e-classifier-python-subject-shadow
Base: feature/h39-ne1e7d-semantic-review-gate-shadow
Status: OWNER WINDOWS QA ACCEPTED; 25/25 ORIGINAL SYNTHETIC POSITIVES LIVE LOCAL; GENERALIZATION PENDING IN 7F

## 7D owner QA accepted (Pasted text(20261128-180420).txt)

- 7D focused: 30/30 OK. 7C focused: 35/35 OK.
- All H39: 964 OK (1 skipped).
- Full Python: 5,417 OK (6 skipped).
- dotnet build successful; one pre-existing CS0649 warning (SettingsForm.receiveFacts).
- Baseline V2 live Qwen on ambiguous_neg: 12/17 false positives; 5/17 abstained/rejected.
- V2 + review_gate: 17/17 held before model calls; 0 false positive proposals *in this fixed corpus*. These 17 are pipeline heuristic holds, **not** evidence that Qwen's semantic judgment improved.
- 7D complex_pos: 5/11 strict correct, 2 wrong subjects, 4 unsupported subjects. 7D gate does not change Qwen's source extraction on eligible complex positives.
- 7D offline 60 synthetic challenge: 25 eligible positives, 17 held negatives, 18 preflight-blocked negatives. Model calls occur only with explicit --live-local.
- NOTE: this log did NOT include a live model run for simple_pos (14 cases). Do not infer its result.

## Accepted 7E Windows results (Pasted text(20261128-181527).txt)

- Focused V3: **32/32 OK**; 7D regression: **30/30 OK**.
- H39 tests **996 OK (1 skipped)**; full Python **5,449 OK (6 skipped)**.
- Desktop .NET build succeeded; inherited CS0649 warning.
- LIVE LOCAL Qwen V3 strict_correct: **11/11** complex positive + **14/14** simple positive, totaling **25/25** original positive synthetic fixtures.
- Review gate held **17/17** original ambiguous negatives before model calls, and 18 original preflight negatives were blocked earlier; these results do NOT measure Qwen's ability to reject ambiguous otherwise-eligible assertions.
- Because the Python template already selects both class and subject, V3's perfect original score does not establish that model inference is necessary. H39-NE1E.7F adds 66 new examples and direct Python-only vs V3 Hybrid comparisons, with deliberately exposed semantic traps. See docs/H39_NE1E7F_GENERALIZATION_NECESSITY_AUDIT_20261129.md.

## Problem and 7E approach

The two most important remaining failure modes are:
1. Qwen returns a subject span that is source-supported but not the preferred complete canonical subject (2/11);
2. Qwen proposes paraphrased subject strings that don't appear verbatim in the user's source, causing the validator to fail closed (4/11).

7E experiments with an intentionally smaller LLM role:
- Python checks the unchanged 7D review gate first, then matches only a small set of anchored first-person present-tense syntactic templates (project, preference and activity).
- Python derives subject directly from the caller's original source string; this is not a model field.
- Qwen receives the source and chooses ONE enum: none, project, preference or activity, structured in a one-field strict JSON object.
- A mismatch between model category and local template category fails closed; Qwen cannot invent, change, replace, truncate or extend the Python-owned subject.
- An unknown grammar yields unsupported_python_template without any model call. The goal is conservative, not comprehensive, coverage.
- Output remains ShadowVerdict (untrusted_proposal or failure reason); no automatic memory write or consent.
- No new tools, file scanning, SQLite, cloud, persistent history, profile retrieval, UI or personal-data handling.

Files:
- NEW satou/memory/classifier_python_subject_shadow_h39ne1e7e.py
- UPDATED scripts/evaluate_memory_challenge_h39ne1e7c.py: adds third --policy classifier_v3 (default is still baseline V2, existing review_gate unchanged).
- NEW tests/test_h39ne1e7e_classifier_python_subject_shadow.py
- NEW docs/H39_NE1E7E_CLASSIFIER_ONLY_PYTHON_SUBJECT_20261129.md
- UPDATED docs/H39_NE1E7D_SEMANTIC_REVIEW_GATE_20261129.md to record accepted Windows 7D QA.

## Interpretation and evaluation fairness

- A unit test using a fake perfect model verifies that the Python parser can construct expected subjects in **25/25 fixed synthetic positives**, not that real Qwen can classify them or the parser generalizes across natural Indonesian.
- V3 cannot be credited with 25/25 model accuracy until owner runs real local Qwen.
- The 17 ambiguous negatives are held by the 7D pre-model guard, so any decrease in false positives belongs to that deterministic policy. V3 does NOT teach Qwen to understand ambiguity.
- Scoring is unchanged: strict_correct requires category and full subject; a wrong category is a miss, and a held expected-positive is a miss. No hidden successes.
- A narrow Python grammar may exclude many genuinely useful user facts. Future work requires additional out-of-sample data, explicit consent/review, and context-aware corrections.
- Keep the 7A opt-in *deterministic* auto-save unchanged. None of V2/V3/7D adds model-driven production memory approval.

## QA in owner Windows PowerShell

    git fetch origin
    git switch --track origin/feature/h39-ne1e7e-classifier-python-subject-shadow

    python -m unittest discover -s tests -p "test_h39ne1e7e_classifier_python_subject_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39ne1e7d_semantic_review_gate.py" -v
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

    python -m scripts.evaluate_memory_challenge_h39ne1e7c --policy classifier_v3 --diagnostics

The last command is OFFLINE by default: expect 60 total fixed synthetics, Python coverage project=8 preference=8 activity=9, but NO model accuracy. Before accepting the milestone, run actual LOCAL Qwen:

    python -m scripts.evaluate_memory_challenge_h39ne1e7c --policy review_gate --live-local --group complex_pos --diagnostics
    python -m scripts.evaluate_memory_challenge_h39ne1e7c --policy classifier_v3 --live-local --group complex_pos --diagnostics
    python -m scripts.evaluate_memory_challenge_h39ne1e7c --policy classifier_v3 --live-local --group simple_pos --diagnostics
    python -m scripts.evaluate_memory_challenge_h39ne1e7c --policy classifier_v3 --live-local --group ambiguous_neg --diagnostics

For a complete synthetic report:

    python -m scripts.evaluate_memory_challenge_h39ne1e7c --policy classifier_v3 --live-local --model qwen3.5:4b-q4_K_M --diagnostics

This evaluation uses only fixture utterances and the loopback Ollama endpoint. Inspect strict_correct, wrong_category, unsupported_python_template, semantic_category_mismatch, model_abstained, missed_positive, false_positive, and review_required_negative, separately by group.

## Acceptance gate for next milestone

Do not connect V3 to any real user utterance or automatic memory writer without independent robustness/false-positive evaluation, user consent, explicit provenance, review controls, and rollback. Next step after owner QA is expand unseen Indonesian negative/positive paraphrase tests; if classification accuracy remains poor, compare prompts or classifier-only alternative but never sacrifice privacy gating to inflate scores. Native Windows correction UI acceptance for NE1E.6B remains pending independently.
