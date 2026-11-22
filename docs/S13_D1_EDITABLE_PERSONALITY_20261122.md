# S13-D1 — Editable personality system

Owner verified S13-C3: 14 focused tests passed, 386 desktop smoke checks,
WinForms build succeeded (3.4s), complete 1266 tests OK (2 skipped), repeated
Supertonic previews and character switching working.

## Scope

Managed sessions only: start with --choose-character or --character.
Settings > Personality: choose Satou / Capri, load saved personality,
enable Custom personality, adjust six independent three-level preferences:

- Warmth: moderate / warm / very supportive without excess.
- Energy: calm / natural / energetic.
- Humor: minimal / light / playful where appropriate.
- Formality: casual / balanced / formal.
- Detail: concise / proportional / a little more context when useful.
- Follow-up: minimal / clarification when needed / one relevant suggestion.

Save applies to subsequent LLM responses, including streaming; no restart
or model reload. Existing identity answers, deterministic factual tools,
voice presets, memory and computer approvals are unchanged. The original
built-in style remains the default until custom personality is explicitly
enabled. Reset restores only the selected character's default style.
Follow-up refers to conversational suggestions only, never proactive
tasks or background actions. These settings guide the LLM; exact style
compliance depends on the model, and prior conversation may influence tone.

Profiles are local schema-1 JSON at workspace/characters/personality.json.
They are independent of studio-presets.json. Python validates bounded
integer levels and Boolean toggle; only fixed style phrases enter prompts.
Malformed or missing profile falls back to built-in style; malformed files
are not silently overwritten. Save uses an atomic replacement. No arbitrary
system prompt, secret, tool permission, path or model selection is exposed.
No new models/dependencies. Legacy unmanaged sessions unchanged.

The desktop uses a versioned persona.request / persona.result transport,
protected acknowledgement queue and shared in-flight settings slot.
Requests accepted only from current bound feed during idle, no active
turn/confirmation, and in managed mode. GUI selection does not switch AI.
Explicit user requests for language/format/length override style preference.
No autonomous emotion or persistent conversation history added yet.

## Windows acceptance

```powershell
git fetch origin
git switch --track origin/feature/s13-d1-editable-personality
python -m unittest discover -s tests -p "test_personality_s13_d1.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
python main.py --voice --avatar --choose-character
```

Select Satou, open Settings > Personality, load Satou, enable custom style,
choose calm / minimal humor / concise and save. Ask a non-deterministic
conversation question (not an exact name question). Select Capri in the
editor, load it, enable energetic / playful / casual and save. Switch to
Capri from Appearance or right-click avatar. Ask the same question; compare
tone. Verify names remain correct, request a formal reply even when casual
selected, and verify normal voice and tool approval behavior. Return to
Satou and load its settings. Restart app; both profiles should persist.
Reset Capri only; Satou must remain unchanged.

```powershell
python -m unittest discover -s tests -q
```

14 added Python tests, expected 1280 discovered (including 2 prior skips).
Prior C1 baseline-style tests isolated from real saved profiles; assertions
unchanged. WinForms compilation and new tests pending actual execution.

Next: S13-D2 persistent per-character context and user-controlled memory;
S13-D3 emotion/visual expression; S13-D4 optional emotional voice delivery.
