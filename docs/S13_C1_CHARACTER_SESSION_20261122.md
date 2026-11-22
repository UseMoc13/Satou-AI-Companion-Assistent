# S13-C1 — Managed character sessions

Owner validated B4: 11/11 focused tests, full 1219 discovered, 2 skipped,
Supertonic ID/EN preview and live voice streaming. Voice feature development
is paused; both characters use Supertonic, existing presets preserved.

C1 is a safe startup-level integration, not hot switching. Select one identity
before constructing Assistant, STT/TTS and GUI. CLI --character satou/capri,
--choose-character (local Tkinter dialog), or SATOU_CHARACTER=satou/capri.
Explicit CLI selection takes precedence over environment; cancelling picker
does not start runtime. No selection preserves legacy behavior.
Managed selection overrides name, TTS backend, enables Studio and selects
the corresponding preset; all other Settings fields remain unchanged.
No LLM model, tool access, approval, STT or streaming change. Existing
.env is not rewritten. Both characters use the configured primary LLM.

- Persona prompt uses active identity and predefined style; deterministic
  exact identity queries avoid stale legacy assistant.name.
- Same SQLite file: user facts shared, Satou structured assistant facts
  use legacy owner assistant, Capri assistant facts use assistant:capri.
  Reads/deletes scoped to shared user + active assistant owner; assistant
  names fixed in managed sessions, old Satou name preserved in legacy mode.
- In-memory history starts fresh each session. Legacy manual notes, tool
  audit and interaction logs remain shared; C1 does NOT provide total memory
  isolation, migration of old log data or cross-session conversation recall.
- Python-owned bridge passes validated character ID to the existing GUI.
  Satou uses default pack; Capri uses capri-desktop. The selected pack cannot
  be changed/archived from Appearance in managed sessions, so voice/identity
  cannot diverge. Reopen using another selection to change. Legacy visual
  pack preference preserved; other visual/chat settings remain shared.
  If Capri art missing, report missing assets and retain active identity
  (placeholder/available local art); no download or silent Satou pack swap.
- Chat title and input labels follow active identity. No new GUI-to-Python
  commands or permission scope. Voice Studio remains standalone; main GUI
  integration, atomic live switching at idle and full unified context are
  follow-up C2 work.

## Windows acceptance

```powershell
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
python main.py --voice --avatar --choose-character
```

Choose Capri, verify avatar, chat labels, selected Supertonic speaker/preset
and ask "Siapa nama kamu?", "Perkenalkan dirimu", "Apa yang kamu ingat tentang
saya?". Check both chat and voice, confirm ESC and permission workflow
unchanged. Close, start Satou and repeat. Use previously installed local
avatar assets, no additional downloads. If necessary close all prior
desktop instances before building. Test explicit startup:

```powershell
python main.py --voice --avatar --character capri
python main.py --voice --avatar --character satou
python -m unittest discover -s tests -q
```

Run startup commands separately (close the first session before the second).
11 new focused tests, expected full discovery 1230 (2 existing skips).
Actual runtime/build tests pending Windows. No model quality benchmark.
Next C2: authoritative character switching + shared context boundary,
integrated Settings access to Voice Studio. S13-D editable personality,
memory management, emotion and expression.


## C1 hotfix — owner validation and startup cancellation

Owner report: 11 focused tests passed, WinForms build passed, 386 desktop
smoke checks passed, both characters started successfully. First attempted
Capri startup was interrupted by Ctrl+C during Ollama preload. Full suite
1230 discovered, 6 errors and 2 skips; all six errors originated at CLI
startup reading character_id on legacy SimpleNamespace settings.

Fix: optional character identity read with getattr (including post-config
and GUI launch), no change to original search tests or permission flow.
VoiceEngine's try/finally covers warmup and listener startup, including
KeyboardInterrupt before listener creation. GUI feed closed even if engine
construction or voice startup is interrupted. Normal runtime Ctrl+C behavior
retained. Cancellation does not force-unload the separately running Ollama
server or guarantee that native model loading stops instantaneously.

Six new offline startup regression cases. Expected suite 1236 discovered
(1234 passing + 2 skips if no other failures); pending owner rerun.

```powershell
git pull --ff-only origin feature/s13-c1-character-session
python -m unittest discover -s tests -p "test_character_startup_s13_c1.py" -v
python -m unittest discover -s tests -p "test_character_session_s13_c1.py" -v
python -m unittest discover -s tests -q
python main.py --voice --avatar --choose-character
```

Cancel during preload with Ctrl+C and check avatar and voice process exit
without traceback. Restart and allow startup to complete. No C# changes in
this hotfix; existing C1 build is sufficient. RequestsDependencyWarning is
separate from the six regression errors; no dependency changes in this fix.
