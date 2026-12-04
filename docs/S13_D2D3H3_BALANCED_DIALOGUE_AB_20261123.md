# S13-D2D3H3 — Balanced dialogue prompt (isolated A/B/C, 2026-11-23)

## Evidence from H2 Windows runs

The user ran the full H2 suite successfully: **1,792 tests, 2 skipped**.
The H2 opt-in prompt A/B generated 36 fictional conversation replies:
12 from `activity-repeat` (2 variants, 2 trials, 3 turns) and 24
from `project-correction` (2 variants, 2 characters, 2 trials, 3 turns).

On `activity-repeat`, `current` asked an unsolicited question
on the second duplicate statement in 2/2 trials. `single-policy`
did not ask there, but in both trials used the reply `Oke.` on
the second duplicate. The single-policy variant also often answered
a meaningful new loop detail with generic wording, not engagement.

On `project-correction`, `current` sometimes offered help or
asked for details immediately after a correction. `single-policy`
more reliably accepted the correction but Satou replies tended
toward `Baiklah.` / `Oke.`. Capri was warmer but still generic.

For the completed H2 scripts, the production layered prompt was
approximately 5.6-6.1k characters versus the single-policy prompt
approximately 1.0k characters. Recorded **median** calls for the
single-policy variant were generally shorter, but the samples
cannot prove the entire speed difference comes from prompt length:
generation length, CPU/GPU placement, warm-load and unseeded
sampling also matter. These results do **not** imply that fewer
questions alone means higher dialogue quality.

## H3 experiment

Add `balanced-policy` as a **third opt-in evaluation variant**:
preserves non-intrusive activity turns and safety rules, but also
explicitly asks the LLM to acknowledge a concrete user-authored
detail, respect corrections, and avoid one-word acknowledgements
when a meaningful detail exists. It does **not** introduce any
production postprocessor or automatic retry.

Default behavior of the H2 evaluator remains the existing two
variants (`current` / `single-policy`). Select the third
variant explicitly using repeatable `--variant` flags.

The evaluator now also shows:

- `very_short`: word count <= 2, a **manual-review cue only**
- `all_question_marks`: literal question marks across all turns
- `all_generic_help_offers`: lexical flag across all turns

The `activity_*` flags retain the older, narrower activity
classifier. A correction turn or help request may not be marked
as an activity; view actual replies. An explicit help request
can appropriately contain a request for details, so all-turn
flags must NOT be used as a blanket prohibition on questions.

All new prompts and tests run only against fictional turns in
temporary sandboxes, with character persona presets redirected
to a temporary file and without real memory, cloud, camera,
microphone, filesystem actions, or voice playback. The actual
Satou `.env`, system prompt, provider, tool rules and TTS
remain unchanged.

## Windows validation

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h3-balanced-dialogue-ab
python -m unittest discover -s tests -p "test_balanced_prompt_s13_d2d3h3.py" -v
python -m unittest discover -s tests -p "test_prompt_ab_s13_d2d3h2.py" -v
python -m unittest discover -s tests -q
```

Check plan-only run (must not call Ollama):

```powershell
python -m scripts.evaluate_prompt_ab --script activity-repeat --character satou --repeat 2 --variant current --variant single-policy --variant balanced-policy
```

Compare 18 fictional generated responses (3 variants x 3 turns x 2 trials):

```powershell
python -m scripts.evaluate_prompt_ab --live-local --model "gemma3:4b" --script activity-repeat --character satou --repeat 2 --variant current --variant single-policy --variant balanced-policy
```

Compare correction handling and Satou/Capri style in **12** new
responses from the balanced variant only (2 characters x 3 turns x
2 trials):

```powershell
python -m scripts.evaluate_prompt_ab --live-local --model "gemma3:4b" --script project-correction --character both --repeat 2 --variant balanced-policy
```

Then smoke-test explicit help so we do not accidentally trade away
technical assistance:

```powershell
python -m scripts.evaluate_prompt_ab --live-local --model "gemma3:4b" --script help-transition --character satou --variant current --variant balanced-policy
```

## Acceptance priorities

Read every answer. Prefer replies which (1) acknowledge the actual
current detail; (2) do not invent intent, liking, emotion or earlier
project identity; (3) avoid unrequested coaching or questions; (4)
accept a correction; (5) still help if explicitly asked; (6) differ
naturally for Satou and Capri; and (7) have tolerable warm latency.

Do **not** roll out based on zero lexical violations or an automatic
similarity score. After H3 is reviewed by a human, decide whether
to build a production prompt architecture with separate invariant
safety/tool rules and one concise conversational policy. That
requires additional regression for memory, explicit permissions,
streaming voice and any retrieval context.
