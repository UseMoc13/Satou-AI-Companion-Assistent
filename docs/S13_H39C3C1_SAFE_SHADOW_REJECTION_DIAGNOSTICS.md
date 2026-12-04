# H39-C3c1 — Private-safe shadow review rejection diagnostics

## Verified owner Windows baseline (2026-11-24)

After switching to `feature/s13-h39c3c-local-claim-provenance-shadow`, the owner reported:

- Offline synthetic preview: **10/10**.
- H39-C3c focused: **19 passed**; H39-C3b **25 passed**; H39-C3a **7 passed**.
- Full H39: **499 tests, 1 skipped, 0 failed**.
- H21 full: **2890 tests, 3 skipped, 0 failures**. H14–H17 mock audits passed; H7–H13 no-execution invariants true.
- Live Satou terminal, synthetic `evidence_demo_c3.txt`: two user approvals `YA`; file line 1 contained `Alpha beta gamma.`; C3b rejected the local model's candidate. The optional C3c reviewer ran and reported `shadow_review=invalid_response; shadow_verdict_proposal=unknown; shadow_local_call=true; after_turn=false; semantic_truth_verified=false`.

These results prove the *safe fallback and permission boundaries worked in that test*. They do **not** identify the cause of C3c review rejection. The previous implementation reduced all parser failure types to `invalid_response`, deliberately retaining no raw output. Do not conclude the model returned malformed JSON, a wrong source line, or a non-substring claim without diagnostic evidence.

## Change and safety contract

Branch: `feature/s13-h39c3c1-shadow-rejection-diagnostics`.

This branch makes **no change** to Qwen prompts, Ollama JSON schema, automatic retries, model endpoint, file permissions, model-call count or the C3b extractive release boundary. Instead, it classifies only why the **already untrusted reviewer output failed structural checking**, using static labels:

| `shadow_invalid_reason` | Meaning |
|---|---|
| `response_format` | Empty/non-JSON-looking/oversized/non-string response |
| `invalid_json` | JSON parsing failed, including duplicate properties |
| `schema_keys` | Missing or additional fields in the JSON object |
| `source_line_type` | Source line is not a plain integer |
| `source_line_mismatch` | Model's source line differs from trusted tool source line |
| `invalid_verdict` | Verdict not one of four enumerated categories |
| `invalid_claim` | Extracted claim is empty/unsafe/too long |
| `claim_not_in_candidate` | Claim is not a byte-exact substring of rejected candidate |

Successful structured proposal uses `shadow_invalid_reason=none` internally, and CLI prints the diagnostic field only when `shadow_review=invalid_response`. When Ollama fails, `shadow_review=unavailable`; there is no format classification. Neither case can release a rejected C3b candidate.

The statuses are deliberately coarse and **cannot include** the original candidate, rejected claim, raw JSON, exception messages, token usage, file text, full path, or model prompt. This avoids broadening local terminal logs. They are **format/consistency diagnostics only**, not independent entailment checks or factual verification.

All existing protections remain: OFF-by-default shadow flag, C3b as a prerequisite, two explicit terminal `YA` grants, bounded approved workspace read, strict unique literal quote, scoped end-of-turn receipt revocation, fixed local Qwen at `http://127.0.0.1:11434`, no cloud fallback, no memories/history writes, no other tools.

## Windows tests

~~~powershell
git status --short
git fetch origin
git switch feature/s13-h39c3c1-shadow-rejection-diagnostics
git pull --ff-only origin feature/s13-h39c3c1-shadow-rejection-diagnostics

python -m scripts.preview_claim_shadow_diagnostics_h39
python -m unittest discover -s tests -p "test_h39c3c1*.py" -v
python -m scripts.preview_claim_provenance_shadow_h39
python -m unittest discover -s tests -p "test_h39c3c*.py" -v
python -m unittest discover -s tests -p "test_h39c3b*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

Expected new offline preview: **`checks=8/8`**, with only temporary synthetic file data and two **mock** Ollama calls. Re-run the same live synthetic `reply_file_quote` command with the shadow flags. If the Qwen reviewer still responds invalidly, terminal now provides a static category such as `shadow_invalid_reason=claim_not_in_candidate` rather than raw reviewer text.

**The new branch is not yet validated on Windows and its test output should not be marked green until inspected.**

## What to do after diagnosis

Use the observed category to design a targeted C3c2 response. For example, if `claim_not_in_candidate` dominates, consider an exact span/offset schema and independent validation; if `invalid_json` dominates, investigate local structured-output compatibility and token length using **synthetic text only**; if `source_line_mismatch` dominates, keep the strict trusted tool line and investigate the model instruction. Do not relax schema checks, print the raw candidate, add unsupervised retry loops, or treat a single reviewer vote of `supported` as truth.
