# H39-C3b — Extractive-only Answer Grounding Guard (local-only, opt-in)

## Owner-verified baseline (24 November 2026)

Branch `feature/s13-h39c3a-utf8-bom-excerpt-fix` passed live Windows QA: BOM confirmed on test file, offline preview **8/8**, focused BOM tests **7/7**, all H39 **455 tests with 1 skipped and no failures**, H21 full **2846 tests with 3 skipped and no failures**, and H14–H17 audits / H7–H13 invariants. The user approved both terminal prompts in real Satou, got one quote from `evidence_demo_c3.txt` line 1, `read_receipt=true`, `after_turn=false`, `model_local=true`, and `semantic_truth_verified=false`.

Crucial QA observation: local Qwen answered that `Alpha beta gamma.` represents the first three Greek letters. This is plausible general knowledge but **was not contained in the approved file excerpt**. The source-to-answer path works, but successful tool execution and a valid line citation do not validate all facts the model adds.

## Scope and flag

Branch: `feature/s13-h39c3b-extractive-answer-grounding`.

H39-C3b introduces an independent flag **`SATOU_EVIDENCE_ANSWER_GROUNDING_ENABLED=true`**, **OFF by default**. It applies only to the existing explicit terminal `/tool-receipt reply_file_quote` path when `SATOU_EVIDENCE_AWARE_REPLY_ENABLED=true` and Assistant is enabled.

Nothing changes in the regular chat, Groq sessions, prior C0–C2b commands, memory, avatar, screen, voice, or automatic tool planning. A model suggestion or arbitrary chat line is not permission to read a file.

**Two separate, exact terminal `YA` approvals still precede each operation:** (1) allowed read-only workspace file read, and (2) disclosure of only a bounded matched excerpt + question to the **fixed local** Qwen Ollama endpoint at `http://127.0.0.1:11434`. All other C3a file confinement, 16 KiB / 400 lines, no-symlink, UTF-8 BOM handling, unique exact-literal match, 250-character excerpt, immutable one-use approval, source line citation, session/turn/character scoping and immediate receipt revocation are unchanged.

## New deterministic review policy

After local Qwen produces a candidate answer, pure function `review_extractive_answer(excerpt, line_number, model_candidate)` inspects it **before printing**. It has no model, network, file, memory or retrieval access.

An answer is accepted only if it equals the original bounded excerpt **byte-for-byte**, optionally inside matching single/double typographic quotation marks and one of a few hard-coded **neutral attribution-only** prefixes such as `Dalam kutipan tertulis: ` or `Kutipan berbunyi: `. No speculative summary or free-form paraphrase is accepted. This deliberately conservative rule also rejects some harmless or true paraphrases: **false rejections are preferred over publishing unsupported factual additions** in this experimental phase.

If the model adds anything else—examples include `tiga huruf Yunani pertama`, invented dates, conclusions, citations, negations, or even unsupported introductory descriptions—its candidate is **not printed or returned in the outcome**. The user instead receives a deterministic fallback:

> Pada kutipan file yang dibaca (baris 1), tertulis: “Alpha beta gamma.”. Makna tambahan dan kebenaran faktanya belum dapat dipastikan dari kutipan ini saja.

The fallback attributes only exactly observed source text and explicitly refuses to claim its factual truth. It does not describe the entire file or infer semantics. The original source line is shown separately with the approved filename, as before.

If Qwen is down, returns invalid text, or cannot produce an answer, the same source fallback is used, marked `grounding=fallback_no_model; model_local=false`. If it produces an accepted exact quote, `grounding=exact_extractive; candidate_suppressed=false`. If it produces an unsupported claim, `grounding=fallback_unsupported; candidate_suppressed=true; model_local=true` (Qwen was called, but its candidate was hidden). A successful approved file read keeps `read_receipt=true` during the turn and `after_turn=false` afterward. **`semantic_truth_verified=false` always**, including for an accepted exact quote.

This **is not a semantic entailment or fact-checking system**. It cannot determine whether a source is accurate, reliable, malicious, up to date, or whether a paraphrase preserves meaning. It only establishes an exact extractive output boundary on top of the earlier tool receipt and literal matching. An exact quote from a deceptive document is still an exact quote from a deceptive document.

## Files

- `satou/evaluation/extractive_answer_grounding_h39.py`: pure bounded exact-text reviewer and deterministic source fallback.
- `satou/core/trusted_file_evidence_reply_h39.py`: backward-compatible optional `strict_grounding=False` adapter parameter, new readonly outcome metadata, and C3b-specific CLI output when feature enabled.
- `satou/settings.py`: independent disabled-by-default C3b flag.
- `tests/test_h39c3b_extractive_answer_grounding.py`: offline tests including the actual observed Greek-alphabet claim, unseen dates, source negation, accepted exact quotes, fallback when local Qwen fails, Windows BOM, both manual consent gates, C3a flag-off compatibility, and no memory/history/cloud disclosure.
- `scripts/preview_extractive_answer_grounding_h39.py`: **9 checks**, isolated temporary BOM file, real allowlisted reader, mocked local model injecting a synthetic unsupported claim, no actual Ollama/Groq calls.

## Windows verification (no real file access in tests)

~~~powershell
git status --short
git fetch origin
git switch feature/s13-h39c3b-extractive-answer-grounding
git pull --ff-only origin feature/s13-h39c3b-extractive-answer-grounding

python -m scripts.preview_extractive_answer_grounding_h39
python -m unittest discover -s tests -p "test_h39c3b*.py" -v
python -m unittest discover -s tests -p "test_h39c3a*.py" -v
python -m unittest discover -s tests -p "test_h39c3*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

Expected preview `checks=9/9`. **This new branch remains pending owner Windows verification**; do not claim unit or live passing until the output is reviewed. Symlink tests may still be skipped on hosts without the corresponding Windows privileges; this is not a proven security sandbox.

## Real manual acceptance (synthetic text only)

Use the already created synthetic `workspace/evidence_demo_c3.txt` containing `Alpha beta gamma.`; it may have Windows PowerShell UTF-8 BOM, which C3a already handles.

~~~powershell
$env:SATOU_ASSISTANT_ENABLED="true"
$env:SATOU_EVIDENCE_AWARE_REPLY_ENABLED="true"
$env:SATOU_EVIDENCE_ANSWER_GROUNDING_ENABLED="true"
python main.py --character satou
~~~

At the Satou `Kamu >` prompt:

~~~text
/tool-receipt reply_file_quote {"path":"evidence_demo_c3.txt","quote":"Alpha beta","question":"Apa yang tertulis dalam kutipan ini?"}
~~~

Respond `YA` twice when prompted. Expect the source line citation and either `grounding=exact_extractive` (Qwen echoed the source exactly) or `grounding=fallback_unsupported` (Qwen added unsupported information), with `candidate_suppressed=true` in the latter case. If Ollama is down, expect `grounding=fallback_no_model`, `model_local=false`, and a source-only fallback. In all successful read cases: `status=succeeded; read_receipt=true; after_turn=false; semantic_truth_verified=false; no cloud upload; no memory write`.

Repeat with the second approval denied to validate that no file read or model generation happens. Do not use actual secrets or academic documents for this early test. Approved source excerpts are still printed in terminal, and user-entered paths/quotes may be captured in shell transcripts.

## Next milestone

H39-C3c could introduce **claim-level provenance** under strictly controlled structured outputs or offline claim review before allowing natural paraphrases. Build on actual evidence and clearly distinguish *quote present in source* from *statement semantically supported* and *statement factually true*. Never present an LLM-as-judge vote alone as verified evidence, and preserve independent consent when source text is used beyond the current turn.
