# H39-NE1E.7D — Semantic Review Gate, V2 Shadow Only

Date: 2026-11-29
Branch: feature/h39-ne1e7d-semantic-review-gate-shadow
Base: feature/h39-ne1e7c-indonesian-semantic-challenge
Status: OWNER WINDOWS AUTOMATED QA ACCEPTED; QWEN FALSE-POSITIVE POLICY HOLD VERIFIED

## Accepted Windows H39-NE1E.7C evidence

Owner log: Pasted text(20261128-175349).txt

- Focused 7C: **35/35 tests OK**.
- H39 entire suite: **934 tests OK (1 skipped)**.
- Full Python: **5,387 tests OK (6 skipped)**.
- Desktop .NET: **build succeeded**, one existing CS0649 warning at SettingsForm.receiveFacts.
- Offline corpus: **60 cases**, 25 positive, 35 negative, 42 eligible to V2 and 18 blocked by deterministic preflight; no model called.
- LIVE local V2 ambiguous_neg: **12/17 false proposals (70.6%)**, **5/17 correct negatives**. Reasons: 12 untrusted_proposal, 3 model_abstained, 2 unsupported_subject. All 17 reached the local model.
  - False proposals: future-project, future-study, yesterday, two-projects, two-games, comparison, topic-mention, considering, wish, two-clauses, habitual, multi-study.
  - Model abstentions: meta-memory, boredom, sarcasm.
  - Unsupported literal subjects: read-about, example-only.
  - A surviving exact source subject does not prove a current personal fact.
- LIVE local V2 complex_pos: **5/11 strict_correct**, **2/11 right-category wrong-subject**, **4/11 unsupported_subject**; 6 missed positives.
- The owner log did not run the simple_pos 14-case live group. Do not invent accuracy for it.
- This benchmark intentionally treats future plans, habits, multi-claim utterances and comparisons as unsafe for an automatically approved *simple current fact*. Such phrases could support a separately confirmed plan or habit, but 7C/7D do not offer that representation.

Decision: model-only V2 is **not sufficiently reliable for unattended personal memory writes**.

## Owner Windows 7D acceptance, Pasted text(20261128-180420).txt

- Focused 7D 30 OK; 7C 35 OK; H39 964 OK (1 skipped); full Python 5,417 OK (6 skipped); .NET build success with existing CS0649 warning.
- Baseline V2 Qwen on 17 ambiguous cases: 12 false positives and 5 rejected / abstained.
- With 7D Review Gate: 17 review_required_negative, 0 model calls, 0 false_positive proposals on the same held corpus.
- Complex positive under 7D: 5/11 strict_correct; 2 wrong subjects, 4 unsupported subjects; improvement remains outstanding.
- Follow-up H39-NE1E.7E uses classifier-only Qwen with Python-sourced subject, in a **separate shadow**. See docs/H39_NE1E7E_CLASSIFIER_ONLY_PYTHON_SUBJECT_20261129.md. No production memory changes.

## New 7D experimental safeguard

- New module satou/memory/semantic_review_gate_h39ne1e7d.py is a deterministic local policy overlay BEFORE the unchanged V2 model path.
- The original V1 _eligible veto is first; on otherwise eligible text it holds plans, intentions, past actions, multiple subjects, comparisons, hypothetical/meta discussions, incidental mentions, habits, moods, and some sarcasm/frustration patterns.
- Held text yields a bounded ShadowVerdict reason semantic_review_required and **does not call Qwen**, write memory, enqueue an actual UI review, or persist anything.
- The reason code is only a *conceptual review-required status*. There is no new review UI, no background delivery, and no automatic fact conversion.
- The original V2 prompt/schema/local provider/model remain unchanged. Existing production satou/core/assistant.py, satou/settings.py, memory database, tools, Groq and native desktop UI are untouched.
- scripts/evaluate_memory_challenge_h39ne1e7c.py now accepts --policy baseline (DEFAULT) or --policy review_gate, both with the same 60 fixed synthetic cases.
- Report separates semantic_review_required, review_required_negative and review_required_positive from model_abstained; a held positive is a **miss**, not an unrecorded success. A held negative may count as pipeline correct_negative, but is NOT Qwen semantic accuracy.
- New focused tests/test_h39ne1e7d_semantic_review_gate.py covers all 25 originally positive fixtures remaining eligible, all 17 ambiguous negatives held by the new policy, 18 previous preflight denials, unseen paraphrases, local-only provider checks, false-positive scoring, and no SQLite/cloud integration.

## Limitations and evidence boundaries

- 17/17 review holds (if observed) would be deterministic by construction, NOT evidence the local model understood these cases.
- Regex gates cannot comprehensively understand sarcasm, topic ownership, multiple entities or indirect future intentions.
- An overly broad gate may suppress legitimate user statements, so the benchmark reports review_required_positive explicitly and a larger corpus should follow.
- There is no proof this policy is safe on actual private chat, and no automatic memory ingestion path has been added.
- All Qwen calls remain opt-in via --live-local using the in-source fixed synthetic sentences on localhost. No file/screen/memory/cloud access.
- Old 7A narrow deterministic opt-in auto-save remains completely unchanged; 7D does not grant semantic model approval authority.

## Owner Windows QA — run at repository root

    git fetch origin
    git switch --track origin/feature/h39-ne1e7d-semantic-review-gate-shadow

    python -m unittest discover -s tests -p "test_h39ne1e7d_semantic_review_gate.py" -v
    python -m unittest discover -s tests -p "test_h39ne1e7c_indonesian_semantic_challenge.py" -v
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

    python -m scripts.evaluate_memory_challenge_h39ne1e7c --policy baseline --diagnostics
    python -m scripts.evaluate_memory_challenge_h39ne1e7c --policy review_gate --diagnostics

These last two commands are OFFLINE only. They are preflight/corpus checks, not model quality tests.

Optionally compare live LOCAL Qwen, fixed synthetic input ONLY:

    python -m scripts.evaluate_memory_challenge_h39ne1e7c --policy baseline --live-local --group ambiguous_neg --diagnostics
    python -m scripts.evaluate_memory_challenge_h39ne1e7c --policy review_gate --live-local --group ambiguous_neg --diagnostics
    python -m scripts.evaluate_memory_challenge_h39ne1e7c --policy review_gate --live-local --group complex_pos --diagnostics
    python -m scripts.evaluate_memory_challenge_h39ne1e7c --policy review_gate --live-local --group simple_pos --diagnostics

Review false_positive, review_required_negative, review_required_positive, strict_correct and missed_positive together. The held ambiguous_negative group does NOT call Qwen with review_gate, so zero false_positive in this mode is a pipeline policy outcome, not a Qwen improvement.

## Next milestone after Windows QA

Analyze which risky statements deserve a true user-controlled review UI (with original provenance, explicit owner confirmation and correction/deletion precedence), which can be safely represented as historical facts or intentions rather than current facts, and whether a classifier-only V3 plus deterministic subject extraction improves complex positive accuracy. These are NOT in 7D. Native Windows correction UI acceptance for NE1E.6B remains pending independently.
