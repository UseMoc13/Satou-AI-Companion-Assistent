# H39-NE1D — Startup, Dialogue and Supertonic Audit (2026-11-28)

**Branch:** `feature/h39-ne1d-startup-dialogue-audio-audit` based on `feature/h39-ne1c-natural-dialogue-tone-critical-feedback`.

**Status:** Partial source repair + diagnostic audit documented. Native Windows validation is PENDING. Groq auto activation, lazy Ollama startup, memory lifecycle and Supertonic acoustic quality are NOT claimed fixed. Do not merge or tag until native validation and user acceptance.

## Evidence from owner Windows tests

- H39-NE1C focused: 26 tests, 1 failure. H39 combined: 632 tests, 6 failures. Full H21 deep: 5,085 tests, 6 failures, 6 skipped. All 6 failures trace to two prompt-contract issues, not to the gesture runtime.
- 5 failures assert experimental personality prompt < 3,200 characters: Capri 3,913 and Satou 3,768; 1 failure requires the literal `Jangan asal setuju` in local tone policy.
- Gesture G9: 1,587/1,587 PASS. Desktop build succeeded with historical CS0649 warning. Desktop smoke: 995 checks, 0 failures.
- Real startup: legacy `gemma3:4b` initial state, `[Profile] Ollama preload: 29.78s`, Whisper 1.32s, Supertonic 3.66s.
- Live speech: `trimmed=0/0ms`, 1-3 streamed WAV chunks/turn, inter-chunk queue wait ~0-6ms, raw leading silence ~230-534ms and trailing silence ~345-687ms. This evidence does **not** demonstrate that silence trimming cut off words; speech segmentation, synthesis prosody and playback boundaries require separate tests.

## Changes included in this branch

1. Restore explicit `Jangan asal setuju` phrase within the already-existing local critical-dialogue rule. This changes no tool/cloud permission.
2. Condense repeated natural conversation instructions in `satou/core/personality_runtime.py`; remove ~1,269 source characters from its fixed prompt string while retaining grounded identity, optional humor, no fake experiences, no invented game/lore facts, user-language preference, tool receipts and privacy boundaries. The original 3,913/3,768-character examples should fall below the existing 3,200-character synthetic limits. **Expected, not yet confirmed by Windows tests.**
3. Preserve all previous local/Groq approval gates, gesture controls, and user memory data. No `.env` modifications.

## Root-cause analysis and next implementation requirements

### Provider selection and cold start
The Settings picker on H39-NE1B2 reads *active session state* (`readCloudActive`), which defaults false at each startup; its documentation explicitly requires new click/confirmation per session. This is an intentional cloud-consent boundary, not just a UI persistence bug. The owner wants remembered route preference; implement a **non-secret preference** that can persist independently of cloud authorization. On launch, restore the displayed selection and ask for a fresh, unambiguous consent before sending any typed text; do not silently enable Groq based only on `.env` or a saved selection.

`satou/voice/engine.py::warmup` currently always calls `self.assistant.local.preload(chat_model_for(self.settings))` when voice warmup is enabled, before Groq is selected. This explains unnecessary Gemma/Ollama cold start. Future fix must decouple voice/STT/TTS warmup from chatbot warmup, skip Ollama for a cloud-only *pending* route, and lazy-start Qwen only if local/fallback is actually needed. Include UI/voice readiness behavior and an explicit fallback latency indicator. Never claim that cloud is active while consent is pending.

### Reply quality / memory
Observed replies include consecutive `Apa kabarmu?` questions, stitched sentences (`nih?Sedang`), invented cat-news activity, emoji repetition, and incorrect or missing date/time grounding. Groq history is intentionally **ephemeral and consented-only**, maximum 2-3 prior pairs, and must never read private SQLite memory. Local memory is a distinct data path: audit retrieval, scope, session continuity, fact precedence, and stale claims without uploading it. Use a public-safe local time response or trusted local clock injection for time questions; timezone-aware date/time must be sourced, not invented. Avoid changing Groq's privacy boundary to solve continuity. Add no-question social fixtures and repetition diagnostics across turns, not only prompt-string tests.

### Supertonic
Do not increase trim on the assumption that it fixes cut words: current owner logs show zero samples removed. Audit `CoalescingAccumulator`, `segment_languages`, speech normalizer, speed/prosody preset, `style_renderer`, streamed playback edges, and cancellation. Generate synthetic Indonesian test sentences and compare reference text with audible and WAV boundaries. Test punctuation and word fragments crossing token/chunk boundaries. Keep existing cancellation and mic-ownership controls. Do not change default speech rate without acoustic A/B evaluation.

## Owner Windows QA after fetch

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1d-startup-dialogue-audio-audit
python -m unittest discover -s tests -p "test_h39ne1c*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build --no-restore apps/satou-desktop/Satou.Desktop.csproj
dotnet run --no-restore --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

No build/test is reported as run here because the connected repository cannot execute the owner's native Windows environment. Never reset/clean owner untracked backups or overwrite secrets.

## Owner Windows QA follow-up — 2026-11-28

Owner switched to the NE1D branch and reran `python -m unittest discover -s tests -p "test_h39*.py" -v`. **632 tests, 6 failures, 1 skipped**. The `Jangan asal setuju` test now **PASSES**. The six remaining failures were caused by our previous prompt compaction dropping textual/semantic clauses used by older opt-in social contracts, rather than the previous overlength issue. Failure breakdown: `test_personality_route_is_opt_in_and_legacy_is_unchanged` (missing `Jangan mengarang minat`); `test_prompt_has_separate_boundaries_for_experience_user_and_games` for Capri and Satou (same missing clause, subsequent assertions not yet reached); `test_default_personality_not_forced_to_cyberpunk` for Capri and Satou (missing `Basa-basi singkat`); `test_experiment_prompt_preserves_s13_identity_contract` (missing `Jangan mengarang fakta game`).

Repair commit `59057e59342bd1e9214b58bac76e3688195895fb` restores the behavioral clauses, not just a test bypass: short optional small talk, one game preference clarification instead of mandatory interrogation, explicit no-invented user interests/game facts, no cross-game lore mixing and no unverified computer-process claims. The existing 3,200-character prompt ceiling is still enforced by the original tests; these changes added about 108 source characters and are expected to remain below the limit. **New owner Windows test confirmation remains pending**.

Run after `git pull --ff-only`:

```powershell
python -m unittest discover -s tests -p "test_h39b37*.py" -v
python -m unittest discover -s tests -p "test_h39b39*.py" -v
python -m unittest discover -s tests -p "test_h39b3_personality_runtime.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
```

This follow-up does **not** yet change startup model preload, restore Groq preference, retrieve memory, or modify Supertonic audio. Preserve the user environment and prior QA checkpoint.
