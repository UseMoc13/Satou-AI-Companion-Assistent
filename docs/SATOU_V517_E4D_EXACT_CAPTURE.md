# Satou v5.17-E4d — exact public response capture

E4d repairs the E4c workflow's dependency on **PowerShell Transcript**
for human review. It **does not** rate models automatically, verify facts,
alter local model routing, modify private memory, or retrofit prior runs.

## Scope and trust boundary

- Source: only pinned PUBLIC fixtures from the committed E4 plan (14 cases).
- Target: existing E4 metadata-only scorecard PLUS a new, local, Git-ignored
  JSON response file under benchmarks/e4_captures/.
- Explicit flags: --run --save --save-answers --case-id, all required together.
- Models: LOCAL Ollama, 127.0.0.1:11434 only; no model pull/stop/cloud/web.
- Text captured from the exact normalized Ollama response used to compute
  response_sha256_prefix, not from PowerShell or a copied terminal log.
- One file per scorecard/case, never overwritten; new trials need new scorecards.
- Human verdict remains unreviewed until a person inspects the actual output,
  enters their own ratings and explicitly confirms every save.
- Truncated cases may have diagnostic answer captures but **cannot be rated**.
- Capture files are ignored by Git and must not be uploaded or committed.
  Although fixture prompts are public, model-generated responses are still
  local and may contain unexpected text. Examine before sharing.

## Windows focused tests

    git fetch origin
    git switch --track origin/feature/v5-17-e4d-exact-response-capture
    python -m unittest discover -s tests -p "test_v517_e4d_exact_capture.py" -v
    python -m unittest discover -s tests -p "test_v517_e4c_quick_review.py" -v
    python -m unittest discover -s tests -v

Full Windows regression tests and actual-Ollama smoke test are PENDING until
run by the user; no completion claim is made in the PR.

## One-case independent 384-token smoke test

Keep ALL 256-token scorecards unchanged. For example, first confirm the
installed local Ollama model tag/digest, then create a **new** scorecard.
This one-liner refuses to overwrite an existing 384 scorecard:

    python -c "import json; from pathlib import Path; from scripts.e4_human_review import template; p=Path('benchmarks/e4_reviews/e4_review_llama32_3b_384.json'); assert not p.exists(), 'Scorecard already exists'; p.write_text(json.dumps(template('llama3.2:3b', digest='a80c4f17acd5', max_tokens=384), ensure_ascii=False, indent=2), encoding='utf-8'); print(p)"

Run exactly one case:

    python -m scripts.e4_exact_capture --scorecard e4_review_llama32_3b_384.json --case-id fact_unknown_game --run --save --save-answers

Then use **direct JSON-backed manual review** (no PowerShell Transcript):

    python -m scripts.e4_quick_review --scorecard e4_review_llama32_3b_384.json --captures

Check metadata and capture status:

    python -m scripts.e4_human_review --compare e4_review_qwen35_2b.json e4_review_qwen35_4b_q4km.json

The last command is only an example of reading previously completed 256
scorecards, not a 384 cross-run comparison.

## More cases and cross-family comparisons

A comprehensive 384-token comparison requires a **NEW independent 384 scorecard
for EACH model**, the same fixture/seed/context/sampling profile, verified
installed model tags and digests, and new actual model runs/reviews. Do not
compare a 384-token trial against 256-token scorecards as if sampling matched.
E4 validation rejects mismatched profiles. Never edit or discard existing
256-token reports to conceal truncation/missing reviews.

## Recovery and safety

- If an inference fails, no response file or scorecard metadata is written.
- On saving, the local response capture is written first; if the metadata
  scorecard is stale, it is rolled back. A case is never overwritten.
- The JSON reader checks the fixed allowed file path, schema, model metadata,
  fixture SHA, profile, case ID, status, all turn indexes, and final response
  SHA. Missing/corrupted/mismatched answers are skipped without scoring.
- Direct JSON capture solves the terminal-format issue for **future** runs.
  It cannot reconstruct an old original response with a mismatching SHA.
- E4c --log remains available for legacy transcripts; --captures is opt-in.
- E4d does not alter the independent deterministic permission guard.

Draft stacked on E4c PR #33; do not merge without user authorization.
