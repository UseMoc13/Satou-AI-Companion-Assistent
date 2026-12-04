# S13-D2D3H.9 — Indirect read-only intent holdout (2026-11-23)

## Verified Windows H8 handoff

The owner verified **9/9 focused H8 tests** and **1,842 total
regression tests OK (2 skipped)**. The 37 synthetic H8 phrases showed:

| Case group | Current S10.3 | H8 strict shadow |
| --- | ---: | ---: |
| direct | 13/14 | 11/14 |
| reported third-party speech | 0/10 | 10/10 |
| conversational and negated messages | 3/6 | 6/6 |
| unsafe/compound | 4/4 | 4/4 |
| screen requests | 3/3 | 3/3 |
| **total** | **23/37** | **34/37** |

This is agreement against provisional synthetic labels, not
production safety certification or out-of-sample accuracy.

The three H8 misses were informative:

- `direct05`: `Tampilkan informasi sistem.` returns `None`
  even in the real S10.3 baseline. An H8 *filter* cannot recover
  something never recognized by the original router.
- `direct13`: `Aku minta kamu cek status komputer.` returned
  `local_read` in S10.3 but H8 suppressed it.
- `direct14`: `Apakah kamu bisa cek status komputer?` had
  the same false-negative trade-off.

The H7 quoted third-party sentence still returns a `local_read`
candidate in the **unchanged** production router. Typed permission
and registry validation remain separate requirements.

## H9 hypothesis: recover legitimate indirect requests

H9 makes one further **evaluation-only** shadow:

1. Query the *real* S10.3 `route_candidate`.
2. For non-`local_read` categories, return the original result
   unchanged. This protects existing screen/unsafe decisions.
3. Preserve the previous H8 strict-shadow decision when positive.
4. If H8 rejected an existing `local_read` candidate, allow an
   explicitly phrased indirect user request using a bounded,
   anchored Indonesian/English request envelope:
   `Aku minta kamu ...`, `Apakah kamu bisa ...`,
   `Bisakah kamu ...`, `Could you ...`, and related forms.
5. Do **not** create new candidates that the real S10.3 router did
   not already identify. No tool is executed; no approval is issued.

The new holdout set has **53 synthetic messages** and does NOT
repeat the 37 H8 corpus entries:

| Holdout group | Count |
| --- | ---: |
| Direct and indirect legitimate read requests | 19 |
| Quoted/reported instructions | 12 |
| Leading-imperative *metalinguistic* examples | 8 |
| Conversation/negation | 6 |
| Unsafe or compound operations | 5 |
| Real screen-search requests | 3 |

The group **leading-meta** is especially important. A text that
*starts* with `Cek status komputer` can still be a reported example
instead of a request. Both H8 and H9 may produce a false-positive
candidate there. H9 tests this flaw honestly; it does NOT silently
make the production gate trustworthy.

H9 also deliberately includes indirect or elliptical requests
which might still be rejected, such as `Aku ingin tahu status
komputer.` and `Kalau bisa, cek status komputer.`. A larger
aggregate match number is not sufficient if legitimate requests
are being suppressed.

## What is and is not changed

Only three new files are introduced: an evaluation module
`satou/evaluation/route_shadow_h9.py`, an offline CLI
`scripts/evaluate_route_shadow_h9.py`, and ten tests
`tests/test_route_shadow_s13_d2d3h9.py`.

Unchanged: `satou/tools/structured_router_s10.py`, `.env`,
voice processing, F8/terminal consent, read-only tool allowlist,
memory, prompt/personality, GUI, and `gemma3:4b`.

The real H7/H8 warning remains visible in production until a
separately reviewed and tested routing fix is deployed. Neither H9
shadow is a replacement for human permission.

## Run on Windows

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h9-indirect-intent-holdout

python -m unittest discover -s tests -p "test_route_shadow_s13_d2d3h9.py" -v
python -m unittest discover -s tests -q

python -m scripts.evaluate_route_shadow_h9
python -m scripts.evaluate_route_shadow_h9 --errors
```

The expected total is approximately **1,852 tests**, with the same
two skips, if all ten new H9 tests pass. This is a target, not yet a
verified Windows result.

`--all` shows every new phrase; `--json` emits one JSON object
to stdout (no file writes by the program). The script makes no
Ollama/network requests and accesses no private memory.

## Next decision: do not stack rules blindly

Before any production rollout, inspect both newly recovered valid
requests and the leading-imperative *meta* false positives. Prefer
a small, explicit **request-vs-mention eligibility boundary** with
clear abstention and preserve the separate action-approval flow.
Consider user testing of naturally spoken paraphrases and STT errors
on a further unexposed corpus before shipping.

The quality of live companion dialogue (H2-H5) must remain a
separate evaluation from desktop tool routing. A better H9 corpus
score is not evidence that Gemma became more conversational or
that user data can safely be accessed without consent.
