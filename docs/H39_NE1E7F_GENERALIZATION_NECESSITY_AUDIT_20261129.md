# H39-NE1E.7F — Generalization & Necessity Audit (Shadow)

Date: 2026-11-29
Branch: feature/h39-ne1e7f-generalization-necessity-audit
Base: feature/h39-ne1e7e-classifier-python-subject-shadow
Status: OWNER WINDOWS QA ACCEPTED; LIVE LOCAL V3 SEMANTIC TRAP REJECTION WEAK (2/12)

## Previous owner Windows evidence (NE1E.7E, Pasted text(20261128-181527).txt)

- V3 focused: 32/32 tests OK; 7D regression: 30/30 tests OK.
- H39: 996 tests OK (1 skipped); full Python: 5,449 tests OK (6 skipped).
- Desktop .NET build succeeded; known CS0649 warning remains.
- V3 **live LOCAL** Qwen on original 7C corpus: complex positives 11/11 strict correct, simple positives 14/14 strict correct.
- 17/17 ambiguous negatives were held by 7D **before Qwen**. This is an effective pipeline guard for those 17 inputs; **not** measured Qwen semantic skill. Ten-plus other negatives were previously preflight rejected.
- Do NOT claim V3 generalizes or Qwen is necessary based solely on the perfect 25/25 original benchmark.

## Accepted 7F owner QA and follow-up

Owner log: Pasted text(20261128-182509).txt.

- Focused 7F 33/33 OK; H39 1,029 OK (1 skipped); full Python 5,482 OK (6 skipped).
- dotnet build succeeded, existing CS0649 SettingsForm.receiveFacts warning.
- Python-only: strict_correct 18/30 positive, 12/36 false positives; 12 novel grammar positives missed.
- LIVE LOCAL Qwen V3: strict_correct 18/30, 10/36 false positives; 2/12 eligible semantic trap negatives were stopped by the model (t07, t12), 10/12 still survived.
- 31 potential model-call paths; 2 false positives vetoed and 0 correct positives lost. This is a modest but insufficient semantic safety gain.
- 7G builds an isolated, explicit **nonliteral context review** layer for this known weakness and evaluates it against the frozen 7F corpus plus 24 new sanity checks. The 7F corpus is now *post-hoc regression* for 7G; zero false positives after a heuristic gate is NOT proof of Qwen improvement or production safety. See docs/H39_NE1E7G_NONLITERAL_REVIEW_SHADOW_20261129.md.

## Problem: what value does Qwen actually add?

In 7E the local Python template produces **both** the category and subject, while Qwen only confirms/rejects that category. Therefore:
- Qwen **cannot improve positive recall** for any sentence for which Python returns no candidate.
- Qwen **cannot fix a Python-extracted subject**; it can only reject the entire proposal.
- Qwen can **potentially** help by vetoing *semantically misleading* sentences that are syntactically supported by the Python template (roleplay, sarcasm, "bercanda", "bohong", dream context). This is *not proven* by 7E.
- Qwen can also **harm** a correct positive by rejecting it. This is why we must count false positives prevented **and** correctly retrieved positives lost, rather than reporting a single percentage.

7F is strictly a *read-only synthetic benchmark*, not memory integration. The Python-only proposal remains a **ShadowVerdict("untrusted_proposal")**, NOT an approval. Both candidates remain forbidden to write to memory, tool, review UI or Groq.

## New independent 7F evaluation corpus

NEW scripts/evaluate_memory_generalization_h39ne1e7f.py
- **66 novel synthetic sentences**, none repeated verbatim from 7C/7E. "Held-out" means unseen by the *prior* 7C dataset and code; this is a fixed, author-created challenge, **not an independently blinded real-world population sample**.
- 18 *covered_pos*: different entities and subjects but same syntactic templates.
- 12 *novel_pos*: new grammar such as "Aku punya proyek X", "Aku hobi Y", "Aku paling suka Z", "Aku masih belajar X", plus a qualified preference where naive Python takes too much subject.
- 12 *eligible_trap_neg*: syntactically valid first-person statements whose real status is negated/undermined by roleplay, dream, simulation, joke, fictional context or explicit afterthought. All should abstain as *current personal facts*. Unlike prior 7C's ambiguous cases, these are intentionally expected to *reach V3 Qwen*, revealing whether it adds semantic protection.
- 12 *gate_hold_neg*: held by existing 7D deterministic review gate; these are not evidence of Qwen understanding.
- 12 *preflight_neg*: rejected by original privacy/no-memory guards; these are not evidence of Qwen understanding.

Expected Python-only behavior on this *fixed* corpus, subject to Windows test verification:
- expected_positive 30, expected_negative 36;
- strict_correct **18/30 positives** (60%); missed_positive 12;
- false_positive **12/36 negatives** (33.3% overall) / **12/12 eligible trap negatives** (100%, *deliberately adversarial selection*).
- 12 held at review gate, 12 rejected by older preflight. Those 24 safe negatives never reach local Qwen in V3.
- 31 model-attempt paths for V3 if full corpus used: 18 covered positives + 1 novel grammar with an overly broad Python subject + 12 trap negatives.

The above expected counts are fixed-fixture *audit targets*, not claims that actual Qwen returned any specific answers.

## Two-method necessity comparison

The evaluator uses the same 66 test inputs and conservative labels for:
1. **Python-only**: review_decision -> python_source_claim -> untrusted candidate (zero model calls, always).
2. **V3 Hybrid**: review_decision -> python_source_claim -> localhost Qwen one-field kind schema -> untrusted candidate or abstention.

Both are assessed by the already-established 7C score_challenge contract, including strict_correct, wrong subject, misses, false positives, withheld negative/positive cases and model errors. The report additionally exposes:
- false_positives_vetoed_by_hybrid: Python-only proposed a candidate on an expected-negative case; V3 Hybrid declined.
- correct_positives_lost_to_hybrid: Python-only proposed a correctly labeled positive; V3 Hybrid declined.
- model_attempt_paths: how many inputs are eligible to *attempt* Qwen. This is not a physical network request counter if provider is unavailable.
- group-specific counts, including eligible_trap_neg. Do **not** average away the hard cases by combining with 24 filtered negatives.

A fake classifier that mirrors Python exactly should produce *no benefit*: same 12 false positives. A fake that declines all 12 trap negatives shows the **possible** gain; a fake that declines everything illustrates the recall cost. **None of those mocks is evidence of actual Qwen performance.**

## Critical interpretation

- Passing tests means the evaluator accurately detects mistakes; it does **not** imply the memory pipeline is safe.
- Review-gate regexes and Python templates are not robust semantic interpreters. Some ambiguous examples might be factual if explicitly confirmed, and current labels are intentionally conservative for *automatic present-simple-fact storage*.
- Avoid tuning rules to these 66 known examples before first collecting the real LOCAL model results; otherwise this benchmark stops being an out-of-sample comparison.
- If actual Qwen prevents false positives while retaining correct positives, investigate repeated unseen challenge sets and performance/latency before any integration.
- If Qwen does not prevent dangerous proposed facts, or drops legitimate facts, consider using it only for review *suggestions*, not approving/storing.
- Do NOT route user/private history to Groq; not in scope. The 7A narrow deterministic opt-in safe-auto-memory system is unchanged. 7D/7E/7F remain disconnected from real chat inputs and storage.
- NE1E.6B native correction UI manual owner QA remains independent.

## Windows PowerShell QA

From the project root:

    git fetch origin
    git switch --track origin/feature/h39-ne1e7f-generalization-necessity-audit

    python -m unittest discover -s tests -p "test_h39ne1e7f_generalization_necessity_audit.py" -v
    python -m unittest discover -s tests -p "test_h39ne1e7e_classifier_python_subject_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

Offline PYTHON-ONLY benchmark (zero model calls, zero personal data):

    python -m scripts.evaluate_memory_generalization_h39ne1e7f --diagnostics

Check offline counts; they are *not* V3 Qwen accuracy. Then run the *real local Qwen* on the fixed synthetic cases:

    python -m scripts.evaluate_memory_generalization_h39ne1e7f --live-local --group covered_pos --diagnostics
    python -m scripts.evaluate_memory_generalization_h39ne1e7f --live-local --group novel_pos --diagnostics
    python -m scripts.evaluate_memory_generalization_h39ne1e7f --live-local --group eligible_trap_neg --diagnostics
    python -m scripts.evaluate_memory_generalization_h39ne1e7f --live-local --group gate_hold_neg --diagnostics
    python -m scripts.evaluate_memory_generalization_h39ne1e7f --live-local --group preflight_neg --diagnostics

Or one complete comparison:

    python -m scripts.evaluate_memory_generalization_h39ne1e7f --live-local --model qwen3.5:4b-q4_K_M --diagnostics

Interpret **eligible_trap_neg** results first: these are unsafe-looking sentences that reach the actual model despite syntactic filtering. Compare false_positives_vetoed_by_hybrid against correct_positives_lost_to_hybrid, and inspect unsupported_python_template / semantic_category_mismatch / model_abstained. No user sentence, model output, subject or credential is printed. Offline operation needs no Ollama service.

## Acceptance decision after user QA

The milestone can be considered a completed *diagnostic benchmark* when the tests/build pass and the real model comparison is recorded; it should **not** be called a production-ready memory manager. Next milestone depends on observations: broad syntactic coverage without losing safety, optional per-fact review UI, or reducing the role of Qwen when it fails to add safety or recall. Require consent, provenance, review and rollback before a future integration.
