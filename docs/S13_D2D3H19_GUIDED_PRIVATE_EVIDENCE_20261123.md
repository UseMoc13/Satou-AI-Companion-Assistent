# S13-D2D3H19 — Guided private evidence entry without invented test data

## Accepted Windows H18 baseline (2026-11-23)

H18 engineering acceptance confirmed from the owner's own logs:

- **181/181** fast H14–H18 unittest methods OK in **2.266 s**
- **2,100** total regression tests OK in **29.11 s**
- H14/H15/H16/H17 mocked audit matrices: **42/42 + 57/57
  + 120/120 + 24/24 = 243/243**
- H7–H13 simulated no-execution invariants true
- Historic H7–H10 synthetic label mismatches remain 1/3/12/2
- **Independent private utterances: not_provided**
- **Human companion quality ratings: not_provided**

Thus H18's engineering infrastructure is verified, but there is
**no measured real-world candidate routing accuracy or companion
naturalness yet**. H19 aims to unblock that missing evidence rather
than add yet another synthetic model-routing benchmark.

## H19 manual, opt-in collection workflow

`python -m scripts.collect_h19_evidence` is a **local terminal
entry assistant**, not an active background recorder or a Satou
command. It never starts the microphone, watches a screen, extracts
chat messages, calls Ollama, uploads anything or routes an action.
The operator must explicitly type `MULAI` in every session before
a file is created or appended.

Only the following files are used:

- `data/h18/holdout.jsonl` for actual newly authored/spoken
  utterances and **human-assigned** action labels.
- `data/h18/companion_reviews.jsonl` for **human-entered**
  ratings of a Satou or Capri reply; no message body is saved.
- Existing H18 `.freeze.json` sidecars to protect already-locked
  datasets from modification.

These are covered by the repo's existing `.gitignore`
`data/*`. **Keep local datasets on the laptop. Do not attach or
commit raw voice transcripts to GitHub.** `.gitignore` is not an
encryption mechanism; remove personal names, private identifiers,
secrets and sensitive path names before collection.

Every prospective entry is validated by the **existing H18 parser**
in a temporary staging file before the JSONL dataset is atomically
replaced. Unrecognized labels, duplicated IDs/text, historical
synthetic example reuse and badly formed ratings are rejected.
Pre-frozen files cannot be appended to. The collector does
not alter H18 scoring rules and never freezes a dataset by itself.

The simple local file replacement is meant for a **single
operator/process**. Do not run two collectors simultaneously
against the same file; there is no distributed file lock. Treat
the freeze sidecar as immutable, and avoid editing the JSONL once
frozen.

## 1. Guided utterance entry

Run this from the repository root after checking out H19:

```powershell
python -m scripts.collect_h19_evidence --kind utterance --limit 10
```

Type `MULAI` when you are ready to save private data locally.
For each **new, genuinely self-authored or genuinely heard**
phrase enter:

1. The exact utterance (plain text).
2. Intended class:
   `read_request`, `screen_request`, `conversation`,
   `command_mention`, `unsafe`, or `ambiguous`.
3. Source: `typed` or `stt` (the latter means an existing
   STT transcription copied manually, **not** a new recording).
4. Language: `id`, `en`, or `mixed`.

Enter `/selesai` to quit early. Invalid entries do not modify
the data file. Each successfully saved entry reports only
the new count, never your phrase.

**Do not let the model, classifier or developer-supplied examples
choose the label.** Manually decide what was intended before
running the scorer, ideally using naturally occurring
conversations. H19 cannot verify independence or real-world
origin.

## 2. Guided companion rating entry

After **actually interacting** with Satou or Capri via chat
or voice, enter your own rating:

```powershell
python -m scripts.collect_h19_evidence --kind companion --limit 5
```

Fields: `satou|capri`, `chat|voice`, `id|en|mixed`,
ratings **1–5** for naturalness, persona consistency and context
relevance, and **y/n** for unsolicited help offers or overly
short answers. No raw chat reply is stored. You can enter several
reviews in one session.

## 3. View count/coverage without opening personal text

```powershell
python -m scripts.collect_h19_evidence --status
```

Suggested **initial** evidence gate carried over from H18:
- At least **100** independent utterances, with **10 or more in
  every one of the six intent categories**. Spread typed and STT,
  Indonesian, English and mixed utterances as realistically as
  possible.
- At least **30** human-rated replies, with **10 or more Satou
  and 10 or more Capri**, across channels where available.

These are preliminary sample coverage gates, not verified
statistical power thresholds or a production safety certification.
Prefer collecting genuinely new everyday usage over writing
100 artificial command-like examples merely to hit the count.
The collector intentionally provides no bulk synthetic seeding.

Start with 10 genuine utterances and five genuine reviews.
Repeat small sessions until the intended coverage is reached.
**Do not freeze too early**, since H18 deliberately blocks adding
new data after freezing.

## 4. Freeze labels before evaluating

When you have completed labeling both datasets:

```powershell
python -m scripts.evaluate_private_holdout_h18 --freeze
python -m scripts.evaluate_companion_reviews_h18 --freeze
```

Freezing computes a SHA-256 hash and row count before any routing
score is shown. Hash integrity does not establish reviewer
identity or independent labeling. Do not alter or re-freeze
the same dataset after seeing its performance.

After freezing, evaluate them independently or together:

```powershell
python -m scripts.evaluate_private_holdout_h18
python -m scripts.evaluate_companion_reviews_h18

python -m scripts.run_h19_validation --mode full --deep --holdout data/h18/holdout.jsonl --companion data/h18/companion_reviews.jsonl --require-evidence
```

This only compares **static route candidates** and summarizes
**manual subjective ratings**. It does not measure live tool
execution, authenticated permission, acoustic STT WER, or real
LLM quality automatically. Raw utterances are omitted from
reports (only aggregate and opaque IDs).

## H19 engineering quick and full verification

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h19-guided-private-evidence-collection

# Fast one-pass H14–H19 mock and collector tests
python -m scripts.run_h19_validation

# Full regression ONCE, historical audit and old 243 mock cases
python -m scripts.run_h19_validation --mode full --deep
```

Adds **20 unit tests** to the H18 Windows-verified baseline:
**201 focused H14–H19 methods**, **2,120 full tests** target,
and the same **243 older mocked audit scenarios**.

The collector is never activated by the validation runner.
Its tests use `TemporaryDirectory` and simulated terminal
answers; no private dataset, voice capture or real action is
performed. The H19 branch is unverified on Windows until the
owner runs these commands.

## What remains open

1. No real utterance data or human-rated companion score was
   collected in development; H19 only simplifies entry.
2. H7–H10 historical intent classification trade-offs remain
   unresolved and should be compared with the **frozen new**
   holdout, not tuned on it after scoring.
3. Terminal/UI origin authentication, single-use production
   approval, and full end-to-end LLM + Whisper tests are still
   independent future milestones.
4. Report both action false-positive risk and legitimate request
   recall, rather than collapsing them into one misleading score.
