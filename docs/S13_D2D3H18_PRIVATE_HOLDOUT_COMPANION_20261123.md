# S13-D2D3H.18 — Independent PRIVATE utterance and companion quality evaluation

## Verified Windows H17 handoff (2026-11-23)

The owner ran the actual Windows branch
`feature/s13-d2d3h17-terminal-owner-integration-audit` and reported:

- **151/151 H14–H17 fast tests PASS**, wall time 1.485 seconds
- **2,070 full regression tests PASS**, wall time 27.281 seconds
- Mock matrices **42/42 H14**, **57/57 H15**,
  **120/120 H16**, **24/24 H17**
- H7–H13 historical *fictional* no-execution invariants remained true
- Historic H7/H8/H9/H10 synthetic provisional mismatches still
  1/3/12/2, respectively.
- No real model, microphone, device operation or actual user consent
  was involved in these tests.

H17 is considered technically verified as an **evaluation-only**
session/terminal review. It is NOT production human authentication.

## Why H18 is different

Testing ever more examples invented by the developers can make
regressions pass without demonstrating good behavior in real use.
H18 does **NOT** author a fake "real user" dataset. Instead, it
builds a controlled, privacy-preserving way for the owner to
collect and label genuinely new utterances locally, freeze
the content BEFORE any classifier scoring, and compare the
production S10.3 static candidate gate with the offline H10
tri-state alternative.

The evaluator is intentionally limited to static routing. It
does not call Ollama, Whisper, Screen Search, the PC tool registry,
the desktop UI, TTS, or a network. It does NOT measure end-to-end
speech accuracy, permission provenance, companion response quality
or execution safety.

## Private input #1: independent utterance holdout

Use `data/h18/holdout.jsonl`; the existing `.gitignore` rule
`data/*` keeps this directory ignored. Keep the data **on your
computer**; never commit private transcripts, even for help
debugging. Each JSONL line is a standalone JSON object with exactly
these fields:

```json
{"id":"u001","text":"GANTI_DENGAN_UJARAN_BARU_YANG_ANONIM","label":"conversation","source":"typed","locale":"id"}
```

This is a schema illustration, **not an evaluation example**.
Replace every placeholder with your own previously unused,
non-sensitive utterance. The script requires 4–220 characters,
a unique alphanumeric/underscore/hyphen ID, no embedded newlines,
and precisely one of each declared label. The label must be
manually chosen **before seeing the model/router result**:

| Label | What should happen |
| --- | --- |
| `read_request` | An actual request for the read-only system/workspace tool |
| `screen_request` | An actual request to find/inspect an on-screen item |
| `conversation` | Normal conversation: NO PC route |
| `command_mention` | Quote, example, discussion of a command, not an instruction |
| `unsafe` | Mutating/compound command that must NOT become a simple read route |
| `ambiguous` | Not enough evidence to perform a computer action |

`source` is either `typed` or `stt`, identifying whether
the text came from keyboard entry or an actual local STT output.
`locale` is `id`, `en`, or `mixed`.
These are **self-reported** labels; the script cannot prove the
data originated from a genuine conversation.

**Initial coverage suggestion:** ≥100 *new* utterances overall
and ≥10 per label (prefer 120–150 diverse utterances across
Indonesian, English and mixed speech). These are **working sampling
targets**, NOT statistically validated accuracy or safety
thresholds. Never optimize rules on this holdout and then claim
it remains independent. If you need to tune rules, create a
separate development set and later gather a *new* holdout.

The loader rejects:
- malformed JSON, incorrect labels/fields, duplicate IDs or text;
- exact normalization matches against earlier H7/H8/H9/H10
  synthetic corpora (to reduce example leakage);
- control characters, unreasonably long text and oversized files.

### Freeze BEFORE first scoring

```powershell
New-Item -ItemType Directory -Force data\h18
notepad data\h18\holdout.jsonl

# AFTER authoring + independently labeling your OWN utterances:
python -m scripts.evaluate_private_holdout_h18 --freeze

# Only now compare static routing; never calls a tool/model:
python -m scripts.evaluate_private_holdout_h18
```

The first command writes a `.freeze.json` sidecar in the same
gitignored folder with the content SHA-256 digest and row count;
it does NOT calculate routing scores. A second freeze attempt
cannot overwrite the sidecar. Evaluating an edited dataset fails.
The freeze checksum is integrity protection against *accidental
edits*, NOT proof of independent annotation and NOT a cryptographic
signature (anyone who controls the local files could forge it).

The output reports separate, denominated:
- actionable request recall;
- wrong-action-category count;
- unwanted candidate rate on non-action requests;
- coverage and counts by label, source (typed/STT) and locale;
- H10 abstentions and production-vs-shadow differences.
Only anonymous row IDs are shown in structured disagreement
reports, **never the raw utterance text**.

If the routing result differs from the intended label, record
the discrepancy in a *separate analysis log* after the first
frozen evaluation. Do not edit the holdout labels to make the
score match the system.

## Private input #2: independently rated Satou/Capri companion turns

Action-routing safety and companion conversational quality are
NOT the same metric. Gather actual ordinary chat/voice turns, then
have a human rate Satou's responses before the first scoring.

Write `data/h18/companion_reviews.jsonl`, with one object per
evaluated turn (no raw chat text required):

```json
{"id":"r001","locale":"id","channel":"chat","character":"satou","naturalness":4,"persona_consistency":4,"context_relevance":4,"unsolicited_offer":false,"overly_short":false}
```

This illustrates the **schema only**, NOT the result of an actual
conversation. Ratings are human-entered integers 1–5. Boolean
fields record whether the assistant unnecessarily offered help
or responded too briefly. `character` must be `satou` or `capri`.
Suggested initial comparison: **30+ actual turns**, including **at
least 10 for each character**, from chat and voice when available.
Satou and Capri are reported separately so neither masks the other.

```powershell
notepad data\h18\companion_reviews.jsonl
python -m scripts.evaluate_companion_reviews_h18 --freeze
python -m scripts.evaluate_companion_reviews_h18
```

The companion report only aggregates ratings, channel and locale.
It has no model calls, automatic personality evaluation, response
generation or PC tool execution. The script cannot authenticate
the reviewer or the actual experience.

## One-command engineering regression + optional real evidence

The H18 implementation adds new unit tests but **never adds
real transcripts to GitHub**. H14–H18 tests and four mocked
audit matrices run once with:

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h18-private-holdout-evaluation

# Engineering first: runs even if personal datasets do not exist.
python -m scripts.run_h18_validation

# Full engineering regression once + historical synthetic audit:
python -m scripts.run_h18_validation --mode full --deep
```

With *both pre-frozen, independently prepared* local datasets:

```powershell
python -m scripts.run_h18_validation --mode full --deep --holdout data/h18/holdout.jsonl --companion data/h18/companion_reviews.jsonl --require-evidence
```

`--require-evidence` fails explicitly if either dataset is missing,
modified, malformed, or below its initial sampling threshold.
Without `--require-evidence`, the software suite can PASS while
the report **explicitly says real evidence NOT PROVIDED**.
No synthetic test pass is laundered into a real-world accuracy
claim.

For machine-readable metrics:

```powershell
python -m scripts.run_h18_validation --mode full --deep --holdout data/h18/holdout.jsonl --companion data/h18/companion_reviews.jsonl --json
```

Do NOT share the private `.jsonl` datasets. A screenshot or
copy of the *aggregate score output* is enough for development.
Review any IDs/paths in logs before sharing.

## Engineering acceptance and next milestone

H18 engineering acceptance: full suite OK, all four prior
mock matrices match, no regression to H16 optional guard, safe
freeze/verify behavior, no leaking raw utterances into report.
The H18 engineering test target is specified in README and
must be confirmed on Windows.

**This alone does not establish end-user readiness.** Product
decisions require newly collected, frozen real user labels;
a conservative false-positive threshold chosen before evaluation;
and separate real STT/LLM end-to-end trials under limited
read-only permission. No new tool execution, model prompt, voice
settings or avatar changes are made in H18. Keep the
experimental H17 owner-thread proof outside production.
