# S13-D2D3H4 — Intent-framed dialogue evaluation (2026-11-23)

## Windows H4 validation: observed result and regression follow-up

The developer ran the eight H4-focused tests successfully (8/8).
A full suite of 1,805 tests then ended with one failure (2 skipped).
**The failure was in a legacy H3 unit test**, which compared the three
explicitly selected CLI variants with the expanded global `VARIANTS`
tuple (now four). The test has been corrected on the H4 branch to assert
the three requested variants only, and still check they remain supported.
This fix needs a Windows rerun to confirm 1,805 tests OK.

Observed synthetic responses are not stable proof of naturalness:

- `activity-repeat` first two turns across two trials: `current`,
  `balanced-policy`, and `intent-framed` each asked 1/4 unwanted
  questions. H4 does not solve this class of issue.
- `project-correction` across both Satou/Capri and two trials:
  `balanced-policy` asked 4/4 initial activity questions;
  `intent-framed` asked 0/4. On the second correction turn,
  the framed responses had 0/4 questions while balanced had 3/4
  questions including a rhetorical question.
- On `holdout-study`, `intent-framed` handled correction and
  listening without questions, while `balanced-policy` asked
  questions on both correction turns (2/2).
- `intent-framed` still sometimes generated `Oke.`,
  `Sudah kudengar.`, vague praise or premature assumptions.
  One response says `aku catat`, which can imply a persistence
  action the evaluation did not perform.
- `Hari ini aku mencoba memahami bagian loop.` was classified
  `other`, not activity. `Aku menemukan error waktu menjalankan
  program.` was also `other`. Thus, the toy intent classifier's
  coverage is visibly incomplete.
- In `help-transition`, an initial activity report still triggered
  an uninvited question with `intent-framed`. Technical help was
  provided when explicitly requested, but factual accuracy and
  sufficiency of the explanations still need human evaluation.

**Decision:** Keep H4 entirely experimental. No production prompt,
voice, memory, permissions, or tooling changes. Do not bolt on more
narrow regex rules just to pass these exact synthetic examples.
A next research phase should calibrate intent labels and review
meaning/grounding on genuinely held-out, varied multi-turn cases.

### Corrected review metrics (H4 patch)

The older `activity_questions` metric only examines classified
activity statements, hiding questions on the second turn of a
correction/listening script. The updated **synthetic evaluator only**
now emits:

- `correction_questions=count/turns` for lexical questions on
  classifier-labeled corrections.
- `listening_questions=count/turns` for lexical questions on turns
  where the user explicitly wants to be heard.
- The preexisting `very_short` signal for empty-looking replies.

All counts are **manual-review cues**, not naturalness scores, and
can be incorrect for ambiguous or rhetorical punctuation.
No response is rewritten, retried, filtered, or saved to real memory.
Two new mocked offline tests verify that these review signals work
even for the legacy `balanced-policy` variant.

### Recheck legacy H3 regression after the test fix

```powershell
git pull
python -m unittest discover -s tests -p "test_balanced_prompt_s13_d2d3h3.py" -v
python -m unittest discover -s tests -q
```

## What the latest H3 Windows results actually show

The user verified **1,797 tests OK (2 skipped)**. The opt-in H3 test
produced 36 fictional responses across three scripts. It did **not**
establish that balanced prompting solved naturalness.

- `activity-repeat` (two trials, Satou, first two turns only):
  `current` 1/4 unwanted questions, `single-policy` 0/4,
  `balanced-policy` 2/4. The balanced variant was not reliably
  less intrusive than the production prompt.
- `project-correction` (two trials, two characters): balanced asked
  an uninvited question on **all four initial activity reports**;
  it often also prompted for project details on the subsequent
  explicit correction. The metric `activity_questions` did not
  capture those latter questions because the correction was
  classified as a different intent.
- `help-transition`: balanced was concise but provided a thinner
  answer about Python tracebacks than the current prompt. The
  experiment cannot sacrifice explicit technical help quality just
  to avoid questions on ordinary status updates.
- The original prompts were 5663+ characters, single-policy about
  1019, balanced about 1874-1888. Lower latency in shorter variants
  is consistent with reduced input/output, but does not isolate a
  causal contribution from prompt length.

## Why H4 is different

A fixed one-size-fits-all prompt has had to accommodate status reports,
corrections, listening, and explicit requests simultaneously. H4
evaluates **turn-level speech-act framing**:

1. Keep the existing experimental `balanced-policy` base.
2. Identify one of five **bounded, non-personal** act types from the
   current synthetic message only: `activity_update`, `correction`,
   `listening`, `explicit_help`, or `other`.
3. Append **one fixed system message**, directly before the final
   user turn in the isolated Ollama request, indicating the intended
   response behavior for that turn. No stored user data, raw extracted
   memory, project name, or quoted input is interpolated into it.
4. Preserve the user's current message, prior fictional chat turns,
   character identity and existing model budget; never rewrite,
   reject, or retry the generated answer.
5. Add `holdout-study` and `holdout-debug` scripts using new wording
   not used in the H2/H3 design loops.

This is an **evaluation-only hypothesis**, not a production intent
classifier. Its conservative labels can still be wrong; the
classification results themselves are exposed for manual inspection.
The prototype's static turn frames are not a safety layer or approval
for real desktop actions.

## What remains unchanged

- `SATOU_MODEL_CHAT=gemma3:4b` stays the selected production chat
  baseline. No model download or extra LLM is required.
- No changes to `satou/core/assistant.py`, real persona prompt,
  `.env`, memory storage, user personality presets, tool permissions,
  cloud routing, streaming voice, TTS, or GUI.
- Synthetic sessions continue to use temporary local databases and
  built-in Satou/Capri styles only.
- `python -m scripts.evaluate_prompt_ab` with no `--variant`
  still compares the original H2 pair (`current`, `single-policy`).
- Only `--live-local` can make an HTTP call, and only to an explicit
  Ollama loopback address.

## Run on Windows

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h4-intent-framed-dialogue

python -m unittest discover -s tests -p "test_turn_intent_frame_s13_d2d3h4.py" -v
python -m unittest discover -s tests -q
```

After the regression fix and two new review-signal tests (10 H4 tests total),
expect approximately **1,807 tests** with the same two skips. The updated
branch has **not yet been rerun on the user's Windows device**.

For a short first comparison (one three-turn script, three variants,
two trials = 18 generated responses):

```powershell
python -m scripts.evaluate_prompt_ab --live-local --model "gemma3:4b" --script activity-repeat --character satou --repeat 2 --variant current --variant balanced-policy --variant intent-framed
```

For correction and listening (two characters, two variants,
two trials, three turns = 24 generated responses):

```powershell
python -m scripts.evaluate_prompt_ab --live-local --model "gemma3:4b" --script project-correction --character both --repeat 2 --variant balanced-policy --variant intent-framed
```

For a held-out study phrasing (two variants x three turns
x two trials = 12 generated responses):

```powershell
python -m scripts.evaluate_prompt_ab --live-local --model "gemma3:4b" --script holdout-study --character satou --repeat 2 --variant balanced-policy --variant intent-framed
```

For technical help preservation, compare:

```powershell
python -m scripts.evaluate_prompt_ab --live-local --model "gemma3:4b" --script help-transition --character satou --variant current --variant intent-framed
```

## Acceptance criteria (manual, not just counters)

- The frame reports the intended act label on each fictional turn.
  Any false label is a blocker for production.
- An activity report must be acknowledged without an uninvited
  question or technical offer, while retaining the specific topic.
- A correction must be acknowledged as a correction, not converted
  into a request for further details.
- "I only want to tell you" must be respected without pushing a
  solution or gratuitous encouragement.
- An explicit technical help request must receive a sufficiently
  accurate, structured, useful answer; no blanket no-question mode.
- Preserve distinction between calm Satou and playful Capri without
  unsupported assumptions, repetitive greetings, or invented memory.
- Compare warm latencies and response lengths; the experiment is
  unseeded and is not an isolation of causal inference costs.

**Do not deploy** the experimental intent-framed prompt merely
because the synthetic checker reports 0 activity questions. A future
production design requires validated intent detection (including
spoken/mixed input), explicit permission boundaries, memory
grounding, quality review, and real voice-stream testing.
