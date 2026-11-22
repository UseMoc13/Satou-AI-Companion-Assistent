# S13-D2D3E — Natural Dialogue Tuning (2026-11-22)

**Branch:** `feature/s13-d2d3e-natural-dialogue-tuning`  
**Base:** `feature/s13-d2d3d-live-dialogue-evaluation`  
**State:** GitHub commits complete; Windows regression and post-change real Qwen response comparison are **not yet verified**.

## Confirmed prior baseline (user's Windows logs)

The user tested D2D3D:
- **23/23 focused tests passed**.
- **1,711 Python regression tests passed (2 skipped)**.
- The 11-scenario *plan mode* completed without Ollama calls.
- Live `project-off-control` **and** `project-gentle` both asked one
  question in the same experiment.
- Live `rejected-project-no-nudge` still asked one question despite
  no initiative hint; `tentative-busy-project` asked one question.
- Another `project-gentle` run asked **two questions** despite the
  "at most one" advisory hint.
- The same-session Gentle cooldown test showed **step 1: hint=True,
  two questions; step 2: hint=False, one question**. Both answers
  offered generic coding/brainstorm help; no exact-string reply
  repetition, but semantically similar questions persisted.

**Finding:** hint rate limiting works. It does NOT control Qwen's
ordinary tendency to ask generic follow-up questions. No evidence
of confirmed-memory mutation or unauthorized cloud access. The
`old-project-distractor` scenario was listed in plan mode but was
NOT run live; do not claim it has passed with real Qwen.

## D2D3E changes

### Natural reply guidance for explicitly enabled initiative

A small new module `satou/memory/dialogue_naturalness.py` builds a
non-binding system guidance paragraph. This is used in **ordinary
local text chat and local streaming voice only** when:

1. The user enabled Topic Tracking and initiative mode Gentle/Balanced;
2. The latest message is a short, first-person, safe present activity
   or ordinary correction about that activity;
3. It is not a question, help request, quoted statement, unsafe,
   sensitive, private, no-save, cloud or `!fast` override.

The guidance encourages:
- Acknowledge the user's statement in one or two natural sentences.
- Avoid automatic exaggerated praise such as "Hebat sekali!" and
  "Fantastik!", generic coaching offers, and long menus.
- **At most one total question** if a question is genuinely useful;
  replying with zero questions is normal and often better.
- If a valid initiative hint is currently offered, it remains optional.
  Do not mistake discussed frequency or tentative perceptions for
  affection, motivation, busyness, or a verified fact.
- **If NO hint is offered** (no history, quota exhausted, rejected
  perception), avoid starting an unsolicited conversation question;
  only ask for clarification when really needed.

This guidance is intentionally a **prompt-level nudge**, not an
after-generation output filter. Small Qwen models may still ignore
the one-question limit. A later safety-reviewed streaming-compatible
output guard is possible only if repeated live evidence warrants it.

### Evidence-minimal repetition awareness

When an activity statement is **exactly repeated immediately** by
the same user, the system compares that statement against the
previous saved user/assistant turn **locally**. If the last assistant
reply included a question mark, it supplies Qwen only two booleans:
- current input repeats the last user activity;
- the last assistant answer already had a question.

No previous messages, project name, prior question text, preferences,
or raw transcript are added to the prompt. This deliberately retains
the D2D3A safeguard that withholds outdated named projects during
ambiguous current-project statements. There is no new SQLite table,
extra LLM call, cloud request, new tool permission, or persistent state.

Repeated turn guidance asks the model not to reword the same question
or generic offer; it may answer briefly without asking a new question.

### Evaluation metrics

The existing opt-in D2D3D evaluator now additionally flags:
- `generic_praise_opener` — certain formulaic enthusiastic openings;
- `generic_help_offer` — a small set of templated help offers.

These are *weak regex observations*, not an automated quality score
and not a classification of user emotions. Other D2D3D privacy
constraints, 11 fixed synthetic cases, and the two-turn cooldown
sandbox are unchanged.

## Windows validation

Stop the running Satou instance before running evaluations.

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3e-natural-dialogue-tuning

python -m unittest discover -s tests -p "test_dialogue_naturalness_s13_d2d3e.py" -v
python -m unittest discover -s tests -p "test_natural_dialogue_eval_s13_d2d3d.py" -v
python -m unittest discover -s tests -p "test_activity_grounding_s13_d2d3a.py" -v
python -m unittest discover -s tests -q
```

23 original D2D3D evaluation tests + 1 metric-specific test = 24.
D2D3E adds 18 new style/prompt tests. Predicted full suite:
**1,730 total tests (2 skipped)**, not yet verified.

### Real Qwen A/B recheck

```powershell
python -m scripts.evaluate_natural_dialogue --live-local --case project-off-control --case project-gentle
python -m scripts.evaluate_natural_dialogue --live-local --case tentative-busy-project --case rejected-project-no-nudge
python -m scripts.evaluate_natural_dialogue --live-local --case project-gentle --cooldown
```

If you want to probe old-project grounding with Qwen directly:

```powershell
python -m scripts.evaluate_natural_dialogue --live-local --case old-project-distractor
```

Compare how many questions appear with vs without hints and how
similar the question purpose is between consecutive turns. Because
Qwen is stochastic and prompts differ, **a single answer is not a
statistical guarantee**. The revised evaluator prints generic
praise/help-offer flags in addition to the previous measures.

## Pass/fail interpretation

Automated Python regression tests assert only wiring, safe gating,
privacy and that the model sees the intended style rules; they
cannot guarantee Qwen follows them. The practical goal is fewer
unnecessary questions/praise/offers, no stale-project assumptions,
and no breaking of streaming latency or memory controls.

If real Qwen still produces multiple questions, next consider a
separate opt-in, bounded output guard that works both in text and
low-latency voice without truncating user-requested information.
Do not claim D2D3E solved natural dialogue before reviewing results.
