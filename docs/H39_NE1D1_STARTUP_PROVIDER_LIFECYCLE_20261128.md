# H39-NE1D.1 — Startup & Provider Lifecycle (2026-11-28)

## Scope / owner intent
The owner approved this order:
1. Startup and model routing.
2. Memory and conversation continuity.
3. Personality and response quality.
4. Supertonic audio.

H39-NE1D previous Windows check: **632 H39 tests OK, 1 Windows symlink skipped**. Do not confuse the earlier failed run with the successful post-fix run.

## Observed baseline
The earlier owner startup trace reported an approximately **29.78 s** Ollama preload on legacy Gemma, even when intending to use Groq for Capri desktop typed chat. UI Groq mode was an in-memory active session state and the model picker reopened on Local. The privacy architecture mandates **fresh, explicit owner confirmation for each cloud session**: choosing an item or saving a preference must not authorize external transmission.

## Implementation
- `satou/voice/engine.py::VoiceEngine.warmup`: When the active character is Capri **and** a desktop visual feed exists, skip local legacy chat-model preload; keep Whisper and TTS warmup intact. Local Qwen remains loaded on demand. Terminal/non-Capri warmup retains its prior behavior. No changes to background inference or the local fallback model contract.
- `apps/satou-desktop/SafeEnvSettings.cs`: Add closed `SATOU_CAPRI_PROVIDER_PREFERENCE` enum `local|groq` with default `local`. It is UI state **not authorization**.
- `apps/satou-desktop/AvatarForm.cs`: The explicit Settings Apply action persists preference and existing enable flag atomically after the existing dialog; the control packet still carries a fresh confirmed/nonce-bound request. No silent startup activation.
- `apps/satou-desktop/SettingsForm.cs`: Dropdown reopens on the saved preferred provider while displaying the **real current-session active state** independently. UI explicitly states Groq is still OFF until reapproved after restart.
- `tests/test_h39ne1d1_startup_provider_lifecycle.py`: Offline contract tests for preference/consent separation and synthetic no-legacy-preload warmup behavior. No real models/API calls.

## Non-goals / boundaries
- **No automatic cloud activation on restart.** Persisting authorization would change the risk and privacy contract and needs a separately designed opt-in policy, not a casual persistence bug fix.
- Groq remains restricted to explicitly confirmed eligible typed Capri chat. Voice, gestures, tools, files, screen and memory remain local. Saving `.env` alone cannot activate cloud.
- No memory or personality changes in this milestone; those follow in that order per user.
- No claimed measured startup improvement yet. Savings depend on whether the desktop feed is present when warmup runs and whether another boot path independently loads Ollama.
- No silent change to legacy Satou or terminal character routes.

## Windows QA and acceptance
```powershell
git fetch origin
git switch --track origin/feature/h39-ne1d1-startup-provider-lifecycle
python -m unittest discover -s tests -p "test_h39ne1d1*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Manual test: launch **Capri desktop** with performance logs, compare cold-start timings and verify Ollama legacy preload reports `skipped`. Verify Whisper/STT/TTS and Mic still function. In AI Models choose Groq and approve; only then cloud typed chat becomes active. Close app/restart; the picker should **remember Groq**, status must show Local/inactive and require a fresh Apply + explicit confirmation. Select Local and restart; picker should show Local. Confirm Qwen local fallback works, and no Gemma preload in Capri desktop. Run Satou desktop and terminal routes to confirm no regression.

**State:** Implemented and committed to GitHub, not yet verified by owner Windows tests. Do not mark final acceptance without them.

## Owner acceptance follow-up — actual Groq/Qwen switching

Owner ran the new 4 startup tests: **all PASS**. The larger H39 suite showed **one obsolete source-string assertion failure** in `test_h39ne1b2_settings_provider_route.py::test_cloud_provider_not_automatically_selected_from_env`; the test expected the former exact `readCloudActive?.Invoke() == true ? 1 : 0`, while the new UI intentionally remembers the last preferred route. This test now checks the new preference-aware expression **and** the separate fresh consent safeguard; it was not simply removed.

Owner additionally reported: starts Local, selects Groq, then sees an Ollama response while Groq appears selected and selects Groq again. Audited `groq_chat_gateway_h39.py::process_typed_turn`: consented Groq session can produce a local Qwen response for **privacy policy**, **rate-limit cooldown**, or **API failure**. The session's `active` flag is intentionally unchanged on ordinary local fallback; switching the dropdown again does not undo a 30/60 second cooldown. The previous chat title `CAPRI // QWEN` was ambiguous and led to perceived automatic provider switching.

Additional changes: the header now says `CAPRI // GROQ · QWEN FALLBACK` when Groq is selected/approved but that reply came from Qwen; the Settings picker no longer reverts its saved preference on rejected/no-op control callbacks. A new offline test checks the fallback/authorization distinction. This explains the observed behavior, **but the exact fallback trigger for the owner's conversation is not determinable from the provided unittest transcript**. A runtime backend reason diagnostic (without user text) could be added if repetition persists.

Critical: **Starting Local after restart remains intentional** under fresh cloud permission. Saved Groq is a UI preference only. Do not auto-enable cloud by reusing stored approval. There is no evidence in the supplied log proving actual live provider response sequence, only unit-test output.

### Follow-up QA
```powershell
git pull --ff-only
python -m unittest discover -s tests -p "test_h39ne1d1*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```
Then check real answer header, distinguish selected/consented Groq route from per-turn Qwen fallback. The first app launch remains Local pending fresh consent. Do not mark full Windows acceptance until retested.
