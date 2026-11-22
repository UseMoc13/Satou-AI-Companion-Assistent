# S13-D2D3H5 — Intent calibration and dialogue quality rubric

## Verified handoff from H4 (Windows, 2026-11-23)

The H4 regression patch has passed locally: **1,807 tests, 0 failures,
2 skipped**. The newest synthetic `project-correction` run gave:

| Measurement (two trials x Satou/Capri, 24 replies) | balanced-policy | intent-framed |
| --- | --- | --- |
| Uninvited question on initial project update | 4/4 | 1/4 |
| Literal question mark on correction turn | 1/4 | 0/4 |
| Very-short answers (<= 2 whitespace-delimited words) | 1/12 | 6/12 |
| Literal question mark when asked to only listen | 0/4 | 0/4 |

These are **script-specific and lexical** figures, not model quality
scores. A question-free answer can still be misleading or nonresponsive.
Examples include `Oke.`, `Baiklah.`, or praising a story before hearing
the story. Conversely, a direct request for debugging deserves a
substantive explanation rather than an evasive one-line acknowledgement.

**Decision:** keep `gemma3:4b` and the current production prompt in
place. The H4 intent-framed prompt remains evaluation-only and is
**not approved** for real chat, memory, voice, avatar, or tool control.

## H5: Separate intent-label calibration from answer quality

Before changing prompts or the regex classifier again, evaluate two
independent layers:

1. **Intent labeling:** Which existing H4 labels match a provisional
   human-annotated synthetic reference set? Report the confusion matrix,
   label precision/recall, and mismatches. Include short fragments,
   Indonesian conversation, mixed English, quoted instructions,
   hypothetical activities, memory opt-out, and desktop-action requests.
   The fixed H5 set currently has **46 synthetic examples**, grouped
   into 10 activity, 8 correction, 8 listening, 10 help, and 10 other.
2. **Dialogue quality:** For existing multi-turn prompt A/B/C/D results,
   review actual text manually. No rubric is equivalent to model
   confidence. Distinguish compliance, specificity, grounding,
   unsolicited initiative, continuity, technical help quality,
   and Satou-vs-Capri character consistency.

The intent reference labels are **provisional annotations made for
evaluation**, not authoritative interpretations, real-world frequency
data, or train/test accuracy. Some commands and ambiguities do not fit
the five classes. Discuss/adjudicate questionable labels before
changing production behavior. Do not optimize directly against this
same set and then present it as an independent holdout.

### Local audit (safe, no network, no file writes)

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h5-dialogue-quality-calibration

python -m unittest discover -s tests -p "test_dialogue_quality_calibration_s13_d2d3h5.py" -v
python -m unittest discover -s tests -q

python -m scripts.evaluate_dialogue_quality
```

The default command prints confusion-matrix rows with a fixed
column order, per-label recall and precision, and the disagreements.
It does **not** call Ollama. An initial low agreement is an informative
baseline, not a reason to patch regexes without analyzing the error
types and agreeing on labels.

Optional focused view:

```powershell
python -m scripts.evaluate_dialogue_quality --category activity --show-all
python -m scripts.evaluate_dialogue_quality --category correction
python -m scripts.evaluate_dialogue_quality --category help
```

Optional machine-readable output to standard output (nothing saved
by the script):

```powershell
python -m scripts.evaluate_dialogue_quality --json
```

The user's shell can redirect output to a file after reviewing what
it contains, but no automatic persistence is performed.

### Manual dialogue assessment (also offline)

```powershell
python -m scripts.evaluate_dialogue_quality --review-script project-correction --rubric
python -m scripts.evaluate_dialogue_quality --review-script help-transition --rubric
```

The worksheet names every fictional turn, the H4 predicted act and
seven human-only dimensions. Rate each actual generated reply on
**2 (meets), 1 (partial), 0 (fails), or NA**, and explain the score
with a quote from that reply. Do not assign scores without seeing
the corresponding model output.

For an **additional optional** local-model comparison, explicitly
invoke the existing isolated prompt evaluator:

```powershell
python -m scripts.evaluate_prompt_ab --live-local --model "gemma3:4b" --script holdout-debug --character both --variant current --variant intent-framed --repeat 2
```

This calls local Ollama **24 times** (3 turns x 2 characters x 2
variants x 2 trials) and will generate new non-deterministic replies.
The script still uses fictional prompts in disposable sessions; it
does not read user memory or change the production prompt. A smaller
6-call option is `--character satou --repeat 1`.

## Review priorities and blockers

- A first-person status report should not automatically cause a help
  offer, but a genuine question or support request must not be
  suppressed merely because it mentions a project.
- On a correction, correctly identify what changed. `Oke` is not
  sufficient evidence that a new context was understood.
- `Aku ingin bercerita` should elicit listening, not claims that the
  assistant has already heard unknown details.
- Avoid inferring emotions, favorites, prior project identities, active
  computer operations, or stored memories without evidence.
- Quotes, third-party statements, negations, foreign language, and
  desktop commands must not silently become safe activity reports.
- After calibration, design a *separate* new holdout set before any
  claim that a proposed production classifier is improved.

The next milestone is a decision based on these two layers: fix
calibration gaps if meaningful and validated, or reconsider whether
speech-act-dependent prompting is appropriate for a lightweight local
companion. **No changes to Satou's production intent gate or prompt are
made in H5.**
