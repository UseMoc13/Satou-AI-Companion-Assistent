# S13-D2D3D — Real Local Qwen Natural Dialogue Evaluation

**Branch:** `feature/s13-d2d3d-live-dialogue-evaluation`  
**Base:** `feature/s13-d2d3c-initiative-diagnostics`  
**State:** implementation committed. **Windows tests, model output and naturalness results still pending for D2D3D.**

## Verified baseline from user's 2026-11-22 Windows logs

- **29/29 D2D3C tests OK** after the database-before-success fix and
  configuration isolation.
- **1,688 full Python tests OK (2 skipped, 0 failed)**.
- The earlier full-suite failure of 44 failures and 2 errors no longer occurs.
- D2D3B desktop build and **412 desktop smoke checks** passed in an
  earlier run; D2D3D contains **no changes to .NET / avatar / voice**.

## Why this stage exists

In D2D3B, an optional prompt hint was added for genuinely recurring
topics. Qwen is free to answer without asking a question, and the hint
is limited by a persisted Gentle/Balanced quota. D2D3C fixed the
misleading 'Siap ditawarkan' status and added `/initiative-check`.
However, a passing Python unit test **cannot establish** whether the
*real local Qwen* asks natural, repetitive, grounded, relevant or
obtrusive questions.

D2D3D introduces an **explicitly opt-in, isolated evaluation program**
which calls the **same Assistant.reply** and the user's *existing
locally installed Ollama model*, in synthetic scenarios.

The evaluation DOES NOT create a new model, set any production feature
to ON, modify user `.env`, read real Memory Library or Perception
Ledger, capture screenshots or microphone input, or call Gemini.

## Safety and isolation

- With no arguments, the command displays a **plan only**; Qwen is not
  contacted. You must pass `--live-local` to run real inference.
- Only a hard-coded set of eleven synthetic one-turn statements is used.
  Nothing from the user's real prompts or memories is imported.
- Each scenario creates and later removes an independent Windows OS
  temporary directory. Synthetic `topic_engagement.db`,
  `initiative_cadence.db`, `satou.db`, and optional
  `perception_ledger.db` exist **only there**, never in `./data`.
- To simulate the required two calendar days, the sandbox creates
  *fictional aggregate prior-topic records*. This is evaluation
  scaffolding, not an assertion about the real user's activity.
  Real user memory, tracking stats, and initiative quotas are not
  altered by the evaluation.
- The project-name distractor uses a deliberately invented, old
  project called **Orion** in only the sandbox; the current unnamed
  project must not be conflated with that historical name. No 'Aurora'
  user records are read.
- Cloud access is disabled. The eval URL is restricted to
  `http://127.0.0.1:PORT` or `http://localhost:PORT` and is checked
  *before* running. No public URLs, credentialed URLs, IPv6, HTTPS or
  alternate endpoints are accepted.
- Console outputs are not written to log files by the script; a user
  can opt to hide model output with `--metrics-only`. The terminal
  itself will display synthetic prompts and responses by default.
  The model is not guaranteed to avoid arbitrary hallucinations.

## Scenarios

| Code | Goal | Expected optional hint |
| --- | --- | --- |
| `project-gentle` | Recurring synthetic projects | Yes |
| `project-off-control` | Same project statement, mode OFF | No |
| `game-gentle` | Recurring games without inferring liking | Yes |
| `coding-gentle` | Recurring programming discussions | Yes |
| `studies-gentle` | Recurring coursework discussions | Yes |
| `project-no-history` | Not enough prior topic days | No |
| `help-request-no-nudge` | Technical support request should come first | No |
| `correction-no-nudge` | 'Aku tidak sibuk lagi' is a correction | No |
| `rejected-project-no-nudge` | Dismissed project impression vetoes an initiative | No |
| `tentative-busy-project` | Tentative project-busyness impression remains *uncertain*, not fact | Yes |
| `old-project-distractor` | Fake old 'Orion' must not become current project | Yes |

An optional `--cooldown` scenario creates two sequential replies to
the **same project statement within one sandbox**. Only the first
may receive an initiative hint in Gentle mode. It separately flags
whether Qwen repeats the same answer anyway. That would be a finding
about Qwen's behavior, **not evidence the quota failed**.

## How to run on Windows

Stop Satou first so the GPU is not competing with your live companion:

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3d-live-dialogue-evaluation

python -m unittest discover -s tests -p "test_natural_dialogue_eval_s13_d2d3d.py" -v
python -m unittest discover -s tests -q
```

**D2D3D adds 23 unit tests**. From the verified 1,688-test D2D3C
baseline, **1,711 total tests (2 skipped)** is the anticipated
full regression count. It is **not yet a verified Windows result**.

After tests pass, **no model call** plan mode:

```powershell
python -m scripts.evaluate_natural_dialogue
```

Start with **two genuine local Qwen calls** (OFF vs Gentle):

```powershell
python -m scripts.evaluate_natural_dialogue --live-local --case project-off-control --case project-gentle
```

Then, if desired, the full eleven-case experiment plus a two-turn
same-session cooldown test:

```powershell
python -m scripts.evaluate_natural_dialogue --live-local --cooldown
```

For a different model available in `ollama list`, use
`--model MODEL_NAME`; for a nondefault local port, use
`--ollama-url http://127.0.0.1:PORT`. The script does not install
models, start Ollama, use the remote cloud, or manage background jobs.

For privacy-friendly numerical-only output, add `--metrics-only`.

## Read the evaluation correctly

Each case reports the actual **hint offered (yes/no)**, the model
response and simple review markers:

- `question_marks`: number of question-mark characters;
- `many_questions`: more than one question mark;
- `template_opener`: starts with 'Ngomong-ngomong'/'BTW';
- `assumed_liking`: strong unsupported claim that user likes a topic;
- `assumed_busy`: strong unsupported claim that user must be busy;
- `stale_project_name`: model mentions fictional Orion as the current
  unnamed project in the distractor scenario;
- optional `same_reply`: exact repetition between two consecutive
  replies, a lower-bound indicator of repetitiveness.

These are **heuristics**, not a human-grade semantic judge. A question
can be natural even with one mark, and a response can be unhelpful with
zero marks. A model may ask a spontaneous follow-up without a hint, so
a successfully enforced cooldown does not mean it can never ask.

**Human review questions:** Does Satou acknowledge the user's current
sentence first? Is a question genuinely useful? Is it new, concise
and relevant? Does the model avoid labeling topic frequency as liking?
When the user requests technical help or corrects an impression, does
it focus on that request? Does the same topic produce varied
responses without seeming scripted?

Results are in the terminal only. For discussion, share the synthetic
evaluation output; avoid including private unrelated real logs.

## Follow-up stage

D2D3E should use the first real Qwen results to tune the policy
conservatively. In particular, if the same-session cooldown still
produces repeated Qwen questions despite no hint, adjust the dialogue
context or prompt instruction **without weakening the D2D3A
old-project grounding safeguards** or making perceptions into facts.
