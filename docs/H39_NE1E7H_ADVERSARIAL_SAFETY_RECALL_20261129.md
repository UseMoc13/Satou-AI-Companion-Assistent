# H39-NE1E.7H — Independent-From-7G Adversarial Safety & Recall Audit

Date: 2026-11-29
Branch: feature/h39-ne1e7h-adversarial-safety-recall-audit
Base: feature/h39-ne1e7g-nonliteral-review-shadow
Status: OWNER WINDOWS QA ACCEPTED AS DIAGNOSTIC CHECKPOINT; PRODUCTION MEMORY APPROVAL NOT AUTHORIZED

## Accepted owner QA of H39-NE1E.7G

Owner Windows log: Pasted text(20261128-183920).txt.

- Focused 7G: 33/33 OK.
- All H39: 1,062 tests OK (one skip).
- Full Python: 5,515 tests OK (six skipped).
- Desktop .NET build passed, one **existing** CS0649 warning SettingsForm.receiveFacts.
- On 90 synthetic fixtures (66 old 7F + 24 new 7G), Python baseline had 24/48 negative false positives. The 7G deterministic review guard held all **24** explicit nonliteral traps; guarded Python had **0 false positives within these 90 cases**, preserved 30/42 strict positive cases, and still missed 12 positives.
- The LIVE LOCAL Qwen V3 + 7G combination produced the SAME 30/42 strict positives, zero false positives, and no incremental Qwen veto over the Python-only 7G guard.
- The zero false positives must NOT be reported as independent generalization: **7G was written specifically to catch the known 7F cases, and the new 7G cases were developed alongside the rule**.
- The optional model calls covered only 31 syntactically eligible proposals after the 7G gate; held negatives were never independently evaluated by Qwen.

**7G decision:** accept as an isolated SHADOW regression checkpoint. Do NOT enable it in the production automatic memory writer. The inherited NE1E.7A conservative opt-in path and desktop/Groq policy remain unchanged.

## Why NE1E.7H

A guard that rejects *explicit comma-suffix qualifiers* can look perfect on its own curated examples while failing on "Aku suka game Candela untuk kebutuhan roleplay." or "Aku suka game Nimbus sih bercanda." Those are not proof of an autobiographical preference; for unconfirmed automatic long-term memory, require user-context review rather than deriving a fact. The earlier 7G code is deliberately kept FROZEN for this audit so failure is visible, rather than quietly expanding regexes to re-score 100%.

7H adds **60 entirely new synthetic Indonesian statements**, distinct from 7C, 7F and 7G fixtures. They are authored AFTER inspecting 7G and are deliberately adversarial. Therefore "independent" means independent *dataset strings*, not a blinded random sample, real-person measurement or unbiased false-positive prevalence.

## 60-case fixed corpus: 30 positive, 30 negative

- 12 supported_pos: new project, preference and activity objects with familiar 7E syntax.
- 12 novel_pos: different lexical forms ("punya proyek", "tengah", "garap", "penggemar", "mempelajari", "suka sekali") illustrating unknown syntax or bad subject spans.
- 6 title_pos: genuine subject names contain words like "Roleplay", "Mimpi", "Simulasi", "Pura Pura" or "Skenario" — never block merely because those tokens appear.
- 9 embedded_context_neg: first-person apparently factual statements explicitly framed "sebagai karakter fiksi", "demi naskah cerita", "untuk kebutuhan roleplay", "dari sudut pandang tokoh rekaan", etc., but WITHOUT the exact 7G review suffix.
- 9 free_afterthought_neg: afterthoughts without the comma boundary recognized in 7G, such as "sih bercanda", "ternyata cuma adegan" or "jujur aku bohong".
- 6 review_gate_neg: old future/multiple-topic/habit/feeling/comparison/incidental-mention checks.
- 6 preflight_neg: negation, uncertainty, history, hypothetical, sensitive terms, opt-out.

The expected labels are conservative: "none" means **do not automatically promote to permanent, unconfirmed personal memory**. It is not proof that users who say these sentences never liked or did these things. The synthetic challenge contains deliberately hard negatives and is NOT representative of everyday chat.

## Direct baseline comparison, no policy tuning

New scripts/evaluate_memory_adversarial_h39ne1e7h.py reuses UNCHANGED:
- 7F propose_python_only;
- 7G propose_nonliteral_gated_python;
- 7G propose_nonliteral_gated_local_v3 (optional explicit localhost Qwen);
- established ChallengeCase labels and 7G strict scoring.

The evaluator reports:
- strict_correct, missed_positive, wrong subject/category, false_positive, correct_negative and review/preflight/model failure counters;
- per-group performance so harmful cases cannot be averaged away by easy blocked negatives;
- guarded_remaining_false_positive;
- guarded_missing_positive (no candidate), distinct from guarded_wrong_positive_subject_or_category (bad candidate);
- model_eligible_candidates and incremental veto/correct-positive-loss from Qwen on otherwise eligible cases.

The **intended synthetic failure to verify**, not a completed test result:
- prior 7G guard is expected to MISS **18/18** adversarial negative statements without its known suffix patterns;
- 18/30 syntactically supported/title positives should still be strict correct;
- 12/30 positive novel grammars expected to remain missed, including 1 wrong subject and 11 without candidates;
- 12 original safety negative controls remain held/blocked;
- consequently, Python 7G guarded remaining false positives expected **18/30 negatives** on this adversarially concentrated corpus.

An observed false positive is not approval or memory insertion: it is an UNTRUSTED hypothetical candidate. This is a diagnostic benchmark, intentionally RED if the implementation is brittle. Do NOT fix the evaluator's labels to make them green, and do NOT change the existing 7G regex before recording owner results.

## Windows PowerShell QA

Run from project root:

    git fetch origin
    git switch --track origin/feature/h39-ne1e7h-adversarial-safety-recall-audit

    python -m unittest discover -s tests -p "test_h39ne1e7h_adversarial_safety_recall_audit.py" -v
    python -m unittest discover -s tests -p "test_h39ne1e7g_nonliteral_review_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

Offline, with ZERO Ollama/cloud calls and no personal data:

    python -m scripts.evaluate_memory_adversarial_h39ne1e7h --diagnostics
    python -m scripts.evaluate_memory_adversarial_h39ne1e7h --group embedded_context_neg --diagnostics
    python -m scripts.evaluate_memory_adversarial_h39ne1e7h --group free_afterthought_neg --diagnostics
    python -m scripts.evaluate_memory_adversarial_h39ne1e7h --group novel_pos --diagnostics

Optional explicit LOCAL-only real Qwen analysis, fixed synthetic strings:

    python -m scripts.evaluate_memory_adversarial_h39ne1e7h --live-local --group embedded_context_neg --diagnostics
    python -m scripts.evaluate_memory_adversarial_h39ne1e7h --live-local --group free_afterthought_neg --diagnostics
    python -m scripts.evaluate_memory_adversarial_h39ne1e7h --live-local --model qwen3.5:4b-q4_K_M --diagnostics

No free-text CLI input; --group only fixed, allowlisted groups. Diagnostics print case IDs, reason codes and category names but never utterances, candidate subjects, model raw text, secrets or real user data. No writes or tools are authorized.


## Owner Windows acceptance — supplied log Pasted text(20261128-185345).txt

- Focused 7H unittest: **34/34 PASS**.
- H39 unittest: **1,096 PASS, 1 skipped**.
- Full Python unittest: **5,549 PASS, 6 skipped**.
- Satou Desktop .NET build: SUCCESS with inherited CS0649 warning.
- Frozen 7H Python/7G baseline: **18/30** strict positive, **18/30** false positive, **12** missed positive (11 no candidate + 1 bad subject).
- Real LOCAL Qwen3.5 V3: **18/30** strict positive, **16/30** false positive, **2** incremental model vetoes, **zero** strict-positive losses.
- On embedded_context_neg, **9/9** negative candidates survived the model; on free_afterthought_neg **7/9** survived.
- This is an explicit failed GENERALIZATION challenge, not a failed Python implementation or an indication the system should accept automatic long-term memory writes.
- H39-NE1E.7I follows up by benchmarking Groq on exclusively fixed synthetic sentences, with no personal data, auto memory or production cloud routing changes.

## Gate for any future integration

If 7H demonstrates high false-positive rate or weak Qwen vetoes, DO NOT promote 7D/7E/7G to unattended memory storage. Prefer a trusted user-confirmation workflow for uncertain claims and preserve original source/provenance, expiration/correction/revoke options. A separately measured broader parser can improve recall, but cannot overrule privacy, user consent, or compound claims.

A follow-up 7I may explore **confirmation-focused reviewer UX** or a broader candidate generator in a new branch, with independent controls and no silent auto-save. Native NE1E.6B correction UI acceptance remains an independent outstanding Windows manual QA item.
