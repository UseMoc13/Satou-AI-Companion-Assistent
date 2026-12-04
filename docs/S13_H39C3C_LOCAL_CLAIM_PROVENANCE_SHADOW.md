# H39-C3c — Local Claim-Provenance Shadow Review (not semantic verification)

## Baseline accepted by the owner — 24 November 2026

Branch `feature/s13-h39c3b-extractive-answer-grounding` passed Windows tests: local synthetic preview **9/9**, C3b focused **25/25**, C3a **7/7**, all H39 **480 total, 1 skipped, zero failures**, H21 full **2871 total, 3 skipped, zero failures**. H14–H17 audits passed and H7–H13 no-execution invariants were true. In the direct, two-approved-terminal test, the model was called and the C3b guard returned `status=succeeded; source_line=1; read_receipt=true; after_turn=false; model_local=true; grounding=fallback_unsupported; candidate_suppressed=true; semantic_truth_verified=false`. The model's ungrounded candidate was not displayed. Its actual text is not observable in that trace, only that it failed the strict extractive boundary.

## Why C3c is a shadow-only milestone

H39-C3b deliberately accepts **only exact source quotations**. It rejects even harmless paraphrases. It does not determine semantic equivalence, entailment, contradiction, source quality, or factual truth. C3c explores a second local model inference to **propose**, not establish, whether ONE short claim from a rejected local Qwen candidate is supported by the exact source excerpt.

Important: a model grading its own model-generated response is **not independent verification**. It can incorrectly mark invented facts as supported. Therefore the proposal **must never unblock** the suppressed answer, change C3b fallback, issue a verified semantic receipt, enter companion memory, or authorize further tools.

## Activation and unchanged permission boundaries

Branch: `feature/s13-h39c3c-local-claim-provenance-shadow`.

New flag **`SATOU_EVIDENCE_CLAIM_SHADOW_ENABLED=true`** is OFF by default and requires BOTH existing flags:

- `SATOU_EVIDENCE_AWARE_REPLY_ENABLED=true`
- `SATOU_EVIDENCE_ANSWER_GROUNDING_ENABLED=true`

Assistant must remain enabled and only Satou or Capri can use the existing **explicit terminal** `/tool-receipt reply_file_quote` route. The same two exact `YA` prompts remain required for *each* file. The second permission prompt is now preceded by a clear disclosure: up to two calls to the **same fixed local** Qwen at `http://127.0.0.1:11434`, one for the short answer, and one additional review call **only if C3b rejects the generated answer**. If the second permission is denied, no file read or model call is executed.

No Groq/Gemini, remote endpoint, web, plugins, background agent, screen, camera or memory access is introduced by C3c. All previously accepted path confinement, symlink, file size, 400 line, exact quote, first-line Windows BOM, 250-character excerpt, one-use approval, source line, scoped receipt and end-of-turn revocation remain intact. Both local requests receive only the one bounded excerpt, the user question for generation, and the short local candidate for review; not the rest of the file or prior chat history.

## Proposed verdict contract

Model output is requested using Ollama's **existing optional JSON schema** (`format_schema`) and a strict parser. The model is instructed to return exactly:

~~~json
{"claim":"tiga huruf Yunani pertama","verdict":"unsupported","source_line":1}
~~~

The possible categorical values are:

- `supported`: model **proposes** the claim is explicitly supported by the provided excerpt
- `unsupported`: model **proposes** there is added information not grounded in the excerpt
- `contradicted`: model **proposes** the excerpt explicitly opposes that claim
- `insufficient_evidence`: model **cannot decide** given the excerpt

None is a verified conclusion. The parser only validates a one-line short **literal substring of the already-rejected candidate**, a category from this fixed enumeration, a strict integer line number equal to the trusted tool's actual line, no duplicate JSON keys, no extra JSON properties, bounded lengths and printable characters. A well-formed model verdict can still be wrong. A wrong/empty/schema-breaking response becomes `invalid_response` + `unknown`; a local service error becomes `unavailable` + `unknown`. **Neither a parse-valid nor a supported proposal promotes text into the final answer.**

The CLI prints ONLY bounded status metadata, for example:

~~~text
status=succeeded; source_line=1; read_receipt=true; after_turn=false;
model_local=true; grounding=fallback_unsupported; candidate_suppressed=true;
shadow_review=proposed; shadow_verdict_proposal=unsupported;
shadow_local_call=true; shadow_semantic_verified=false;
semantic_truth_verified=false; no cloud upload; no memory write.
~~~

The actual short extracted claim, model's raw JSON, rationale, full rejected candidate and file lines not already expressly printed by C3b are never intentionally written to logs, model memory, or status. The same **deterministic C3b source-only answer** remains visible. Temporary Python strings and model-server internal state cannot be zeroized, so never test with secrets. Terminal history and OS/process monitoring can also see the explicitly typed path/quote/question and consented source excerpt.

## Activation and Windows tests

~~~powershell
git status --short
git fetch origin
git switch feature/s13-h39c3c-local-claim-provenance-shadow
git pull --ff-only origin feature/s13-h39c3c-local-claim-provenance-shadow

# Entirely offline: temp workspace and mocked Qwen
python -m scripts.preview_claim_provenance_shadow_h39
python -m unittest discover -s tests -p "test_h39c3c*.py" -v
python -m unittest discover -s tests -p "test_h39c3b*.py" -v
python -m unittest discover -s tests -p "test_h39c3a*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

Expected offline preview **`checks=10/10`**. This tests the real approved reader using only a synthetic temporary BOM file and returns two MOCK local model responses, including a deliberately *false* model reviewer verdict of `supported`. Both the real final answer and terminal source remain C3b's fixed extractive fallback. **C3c has NOT been executed on the owner's Windows machine yet and is not considered accepted.**

## Optional live QA, synthetic data only

Use an already existing, known synthetic `workspace/evidence_demo_c3.txt` containing `Alpha beta gamma.`:

~~~powershell
$env:SATOU_ASSISTANT_ENABLED="true"
$env:SATOU_EVIDENCE_AWARE_REPLY_ENABLED="true"
$env:SATOU_EVIDENCE_ANSWER_GROUNDING_ENABLED="true"
$env:SATOU_EVIDENCE_CLAIM_SHADOW_ENABLED="true"
python main.py --character satou
~~~

At `Kamu >`:

~~~text
/tool-receipt reply_file_quote {"path":"evidence_demo_c3.txt","quote":"Alpha beta","question":"Apa yang tertulis dalam kutipan ini?"}
~~~

Give the two independent exact `YA` permissions. After the source citation, the C3b fallback should still appear if Qwen adds information. If that happens and the local JSON review succeeds, the final status includes `shadow_review=proposed`, a **proposed** category and `shadow_semantic_verified=false`. The verdict depends on the model output; do not demand a particular verdict from a live model as an acceptance criterion. If the first candidate is exactly extractive, the second review is intentionally skipped (`shadow_review=disabled; shadow_local_call=false`). If the model returns invalid JSON, the shadow output is `invalid_response` but C3b remains intact. If first or second local generation fails, the fallback is source-only; there is no cloud fallback.

An interactive refusal of either permission should generate zero file reads and zero model calls. Earlier *automated* refusal tests passed but this user-facing denial case remains optional acceptance work.

## Next step after C3c

First collect a synthetic human-reviewed evaluation set containing paraphrase, negation, numerical changes, missing evidence, and prompt injection. Compare shadow proposals against *separate human annotations* before ever considering limited semantic-answer releases. H39-C3d should not silently treat a single Qwen reviewer vote as verified. Stronger future designs may use a purpose-trained local NLI model and human escalation but still require tool provenance and explicit local disclosure permission.

