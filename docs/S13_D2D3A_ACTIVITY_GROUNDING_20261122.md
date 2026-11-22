# S13-D2D3A — Evidence-scoped current activity replies

**Branch**: `feature/s13-d2d3a-activity-grounding`  
**Base**: `feature/s13-d2d2b-perception-review`  
**Status**: code committed; new regression and live Windows tests **pending**.

## Confirmed D2D2B baseline

User-provided Windows log: **1,601 Python tests OK (2 skipped)**,
**13/13 Perception Review tests OK**, **.NET build succeeded** and
**405 desktop smoke checks PASS**. The user also confirmed in the
Settings → Perception Review GUI that rejecting a selected project
perception worked. That validation covers D2D2B, **not this new branch**.

## Why this stage comes before natural initiative

The model has repeatedly responded to an **unnamed** current user
activity by treating the previous named project *Aurora* (and separate
Laravel conversations) as if it were certainly the current project.
D2D2A/B did not cause this; their tentative Perception Ledger was
never injected into model messages.

The D2D2B code still supplied Qwen with both:
- historical user/assistant dialogue, including old assistant guesses;
- legacy/curated memory entries selected lexically on generic
  words such as "proyek" and "kuliah".

A persona instruction saying "do not guess project identity" was not
enough when the prompt itself included an unrelated old project name.

## Implemented D2D3A

A **narrow evidence boundary for current unnamed activities**:
- When the current direct user turn is a first-person, present/current
  statement such as "Aku sedang mengerjakan proyek Python untuk
  kuliah", "Aku sedang memperbaiki bug Laravel pada proyekku", "Aku
  lagi sibuk mengerjakan proyek" or "Aku tidak sibuk lagi", **do not
  retrieve old managed/legacy facts, web knowledge snippets or
  conversation dialogue for that specific model invocation**.
- Keep the exact new user statement and a *short system-level grounding
  instruction* so Qwen can still respond naturally. It may acknowledge,
  offer help or ask a relevant question when warranted; no fixed
  "Ngomong-ngomong" template or compulsory proactive question.
- The same rule applies to **text**, **voice streaming**, explicit
  local model selection and **local fallback after Gemini fails**.
  Regular voice streaming remains incremental (no full-buffer delay).
- If the user **explicitly identifies** a named project, refers to
  a previously discussed project, or explicitly requests a memory
  recall, use the existing normal memory/retrieval pipeline.
- Hypothetical, historical, question and ambiguous quoted inputs are
  **not** treated as fresh current activity assertions. An uncertain
  current first-person statement may still be isolated from old
  memories; isolation is not an assertion that the statement is true.
- Sensitivity and opt-out remain governed by existing storage rules:
  the no-save privacy response stays deterministic, the topic tracker
  and Perception Ledger retain their existing independent opt-in.
  This milestone **does not delete, rewrite or approve** any personal
  memory or perception. It only decides which older context Qwen sees
  for *this one turn*.

## What it does not do

- It does **not** automatically prevent every possible hallucination
  from the language model. It prevents one observed trigger: mixing
  old retrieved project names into an unnamed new activity.
- It does **not** make Perception Ledger available to Qwen yet. No
  automated "you must be busy" response or avatar-expression change.
- It does **not** attempt to track each project's identity across
  turns; that requires an explicit source-aware link and correction
  model in later iterations.
- It does **not** impact requests explicitly addressed to Gemini,
  which never received local personal memory anyway. Gemini fallback
  is scoped if it becomes a local Qwen turn.
- It does **not** change data retention policies.

## Windows validation

Close Satou and run:

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3a-activity-grounding

python -m unittest discover -s tests -p "test_activity_grounding_s13_d2d3a.py" -v
python -m unittest discover -s tests -p "test_perception_review_gui_s13_d2d2b.py" -v
python -m unittest discover -s tests -q

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
```

D2D3A adds **25 targeted tests**. If the original 1,601-suite count
is unchanged, **1,626 tests (2 skipped)** is the predicted count,
**not a verified test result**.

## Manual chat replay

Use `python main.py --character satou` with the existing memory,
Topic/Perception settings untouched:

```text
Aku sedang mengerjakan proyek Python untuk kuliah.
Aku sedang memperbaiki bug Laravel pada proyekku.
Aku lagi sibuk mengerjakan proyek.
Aku tidak sibuk lagi.
```

For each, if performance profiling is ON, look for:

```text
[Profile] Current activity grounding: old memory/dialogue withheld
```

Qwen should avoid asserting Aurora or an unrelated historical project
name. Responses remain generated by the LLM (not fixed templates).
Then test:

```text
Apa yang kamu ingat tentang proyekku?
Aku sedang mengerjakan proyek Aurora.
```

The first should still recall existing curated project memory, if any.
The second gives an explicit title and may use related memory.

Test `/perception-stats` after relevant messages: tentative
hypotheses should still follow existing opt-in, never become facts.
Test explicit `jangan diingat` again and ensure both topic/perception
counters and memory do not gain entries.

## Next stage

**D2D3B — Natural Contextual Initiative** will introduce a separate
explicit opt-in and a conservative low-frequency opportunity detector
based on reviewable **nonsensitive, verified topic/perception signals**.
The model can *choose phrasing*, including choosing not to ask; it
must not be coerced to ask at every game/project mention. Before
enabling that feature, validate the D2D3A grounding fix in real user
dialogue so new initiative does not amplify stale project-name
assumptions.
