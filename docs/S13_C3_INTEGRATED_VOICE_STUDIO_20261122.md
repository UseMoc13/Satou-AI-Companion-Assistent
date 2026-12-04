# S13-C3 — Integrated Character Voice Studio

Owner verified C2: 16 focused tests passed, WinForms build succeeded, 386
desktop smoke checks passed, full 1252 discovered OK (2 skipped). Satou →
Capri → Satou worked and owner confirmed correct identity. Runtime log
showed synthesis after switches without Ollama/Whisper startup repeated.

## Managed desktop session

Start main.py --voice --avatar --choose-character (or --character satou/capri).
Open Settings > Voice Studio. Choose Satou or Capri; click Muat / reset ke
preset tersimpan. Edit speaker F1-F5 (or inherit), DSP engine, main pitch,
speed, all four layers, warmth, brightness, output gain, robot and glitch.
The existing Voice page still controls global startup defaults requiring
restart; the new Voice Studio page controls per-character profiles live.

Preview ID or EN uses fixed local example sentences naming the selected
preset character, with unsaved parameter values. Dry preview bypasses DSP
but retains selected speaker; both use existing Supertonic worker and audio
device. The active avatar can show speaking while either preset is previewed;
its underlying character, model, conversation and memory are not changed.
ESC cancels preview. No LLM, microphone, new TTS process, conversation log,
or memory operation is performed by preview. A speaker change may cause the
existing backend's normal worker reload. Native is recommended; optional
FFmpeg engines retain existing fallback behavior. If DSP fails, dry voice
fallback is logged to the terminal.

Save commits only the selected character to the same workspace/voice/
studio-presets.json; old saved presets and legacy Kokoro metadata preserved.
Settings apply from the next utterance (including existing streaming path).
Preview language is not saved and does not change conversational language.
Load discards unsaved edits. Switching the preset selector does not switch
the AI. The standalone scripts.voice_studio remains available when the main
app is closed; do not run simultaneous editors since file writes are not
coordinated across processes.

New bounded studio.request messages are strictly allowlisted, no paths,
arbitrary text, user data, permission or model settings. Bound voice feed
only, managed session only; idle checks on authoritative Python loop;
preview occupies same turn slot until completion/cancellation. The GUI
waits for matching correlated result. Result acknowledgements are protected
from phase traffic. If connection fails, restart the managed session.
Legacy startup and permissions unchanged. No new dependencies.

## Acceptance

```powershell
git fetch origin
git switch --track origin/feature/s13-c3-integrated-voice-studio
python -m unittest discover -s tests -p "test_integrated_studio_s13_c3.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke
python main.py --voice --avatar --choose-character
```

Start Satou; use Settings > Voice Studio, load Satou preset, preview dry /
styled (ID and EN), change speaker/pitch/layer, preview without save. Reload
and confirm unsaved changes gone. Make a distinct small adjustment, save and
ask Satou to reply; compare voice. Select Capri preset, load and edit/save;
verify Satou unchanged. Switch actual character from Appearance or right-click;
voice follows new preset. Cancel preview using ESC; next chat and switch
should work. While recording/processing/speaking, preview/save are rejected.
Restart and confirm both presets persist. No separate Tkinter Studio needed.

```powershell
python -m unittest discover -s tests -q
```

14 new focused tests; expected 1266 discovered with 2 previous skips.
Actual Windows testing pending. Next S13-D: editable personality, persistent
character context and emotion/expression/voice delivery mapping.
