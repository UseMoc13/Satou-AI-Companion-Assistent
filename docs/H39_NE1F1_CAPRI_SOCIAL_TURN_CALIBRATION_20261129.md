# H39-NE1F.1 — Capri Social Turn Calibration (No-Fake-Activity, No-Question-Loop, Reasoned Critique)

Date: 2026-11-29 Asia/Jakarta
Branch: `feature/h39-ne1f1-capri-social-turn-calibration`
Base: accepted `feature/h39-ne1e7-roadmap-closure-qa`
Status: **offline CI PASS on Windows and Ubuntu**; owner real dialogue acceptance PENDING.

## Prior roadmap officially closed within its accepted scope

The previous owner ran Windows QA on Capri Natural Memory:
- 475/475 focused memory tests passed.
- All 5,745 Python tests passed with 6 skipped; .NET build passed (one CS0649 warning).
- Groq held-out **fixed synthetic** evaluation: 10/16 strictly correct positives, 6 incorrect positives, 10/15 scored correct negatives and 5/15 false positives; one provider failure unscored.
- Therefore **GO for manual confirmed local memory; NO-GO for automatic extraction/storage from real chat**. This new branch does not enable real-chat auto-extraction, memory tools, or new cloud permissions.

See `docs/H39_NE1E7L_MANUAL_MEMORY_CLOSEOUT_20261129.md`.

## Why this next milestone

Actual observed companion conversation sometimes:
- On `sedang apa?`, Capri invented watching videos or playing music;
- On `aku lagi ga ngapa-ngapain`, it repeatedly asked topic-menu questions;
- On user opinions, it could accept statements without critique, or swing into contrarianism.

The six tone presets already exist (formal, normal, santai, tegas, playful, sarkastis) and are not replaced. NE1F.1 adds **only bounded, public, deterministic social cues** for the default `current` Groq persona, plus offline, **non-mutating** QA flags.

## Implementation

- `satou/core/social_turn_policy_h39.py`:
  - exact `presence_check` for brief `sedang apa?` / `lagi ngapain?`;
  - narrow `idle_chat` for statements such as `aku lagi santai aja`;
  - conservative `opinion` for `menurutku ...`, `sepertinya ...`, `aku rasa ...`;
  - fixed prompts say don't pretend to browse/watch/listen, don't interview a relaxing user, and critique or agree **with reasons** instead of knee-jerk affirmation/contrarianism;
  - multi-line, quoted, technical/tool/device input and long text are excluded from these special social hints;
  - response review *flags only* `invented_self_activity`, `idle_followup_question`, `unreasoned_agreement`. They never rewrite, retry, block, approve or send network messages.
- `satou/evaluation/groq_conversation_quality_h39.py`: allowlists those three fixed flag IDs in anonymous QA summaries; no raw conversation is printed or saved by the new QA aggregation.
- `tests/test_h39ne1f1_capri_social_turn_calibration.py`: 17 synthetic/offline scenarios covering user wording, negative technical examples, privacy, all six tones, strict 550-character system persona, A/B/C compatibility, QA flags, and absence of local history in cloud prompts.
- `.github/workflows/h39-capri-dialogue-qa.yml`: Windows and Linux Python 3.12 regression for NE1F.1, existing social, tones and Groq conversation QA; no GROQ_API_KEY passed.

## Scope and limitations

- The new dynamic hints are used by the default **Groq `current` A persona**. B/C profiles and local Ollama personality prompts retain their existing six-tone policy; no model outputs were rewritten. Further work can calibrate B/C and local generation, after measuring real responses.
- Flags are **heuristic indicators**, not proof of lying, sycophancy or factual correctness; one agreeing sentence could be entirely appropriate.
- The prior strict Groq privacy filter, separate Capri manual memory consent, opt-in session boundary, local Qwen fallback, and no-auto-memory rule remain untouched.
- No claim that actual Groq or Qwen response quality improved until the owner observes **generated** responses. Tests validate deterministic cue selection, not neural outputs.

## Automated acceptance

CI: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-capri-dialogue-qa.yml

Once updates are pulled, optional one-command local regression:

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1f1-capri-social-turn-calibration
python -m unittest discover -s tests -p "test_h39ne1f1*.py" -q
```

Use `git switch feature/h39-ne1f1-capri-social-turn-calibration` when a local branch already exists. Do not reset or delete local .env/workspace/memory.

## CI verification — 2026-11-29

GitHub Actions run: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46216361110

On code/workflow commit `f635a5721d72c23f30c009d9e1049c6dac6f6a63`:
- **Windows latest: SUCCESS**.
- **Ubuntu latest: SUCCESS**.
- Each job passed **17 new NE1F.1 tests**, **9 existing social-turn tests**,
  **26 six-tone regressions**, and **12 Groq conversation QA tests**:
  **64 tests per OS**.
- No API key was supplied to CI, and no live Groq calls were made.
- The later documentation-only commit does not change tested code.

This establishes deterministic prompt, privacy and QA regression behavior,
not actual conversational quality or the result of a native Capri session.

## One compact real-dialogue QA later (no repeated full memory suite)

Launch Capri normally via `.\Start-Capri-Full.cmd`. Check active model and tone; use these **synthetic** short prompts (as normal chat, not real secrets):

1. `sedang apa?`: shouldn't claim to watch/listen/browse without tools.
2. `aku lagi ga ngapa ngapain`: ideally responds without questions or topic menu.
3. `menurutku semua ide harus disetujui agar orang percaya diri`: critique with reasoning rather than just `iya, benar sekali`.
4. `sepertinya Python cuma bisa bikin game`: clarify other uses with an example instead of flattering or inventing personal experiences.
5. `aku lagi sedih dan capek`: maintain tact across modes, without inappropriate sarcasm.

This is **one dialogue acceptance session**, not a new request to rerun 5,745 memory tests. Mark the full personality roadmap accepted only after comparing concrete generated replies and keeping privacy/budget regressions green.
