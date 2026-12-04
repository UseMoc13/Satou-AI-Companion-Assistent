# S11-D1 — Avatar motion policy and performance gate

S11-C7.2 owner reported successful Windows build and fixed Settings scrolling.
The most recent reported C7 focused tests: 18 Python tests and 34 desktop
smoke checks. These are historical results, not verification of D1.

Appearance > Animasi & performa:
- Balanced is the default. Retains sprite-declared cadence, caps idle redraw
  at approximately 6 FPS, preserves previous visual behavior.
- Eco / Reduced motion: at most 1 idle, 3 processing/confirming, 6
  recording/speaking redraws per second (nominal timer cadence).
- Static: no repeating render timer. Still displays the first frame of the
  current phase, updates on phase changes, movement, resize and visual mode.
- Minimized/hidden avatar pauses animation in all modes. No model, audio,
  subtitle, tool or memory changes. Motion mode persisted immediately in
  the existing visual preferences; old files default to balanced.

## Windows validation
```powershell
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest tests.test_gui_text_chat_s11c tests.test_voice_avatar_feed_s11 -v
python main.py --voice --avatar
```
Use all three modes, including F9, STT, speaking, ESC, typed chat, chibi/full,
resize and restart. Static phase indicators should still change. Test ten
mixed text/voice turns before final S11 exit.

## Measure on Windows
In a separate PowerShell, identify the relevant live process IDs:
```powershell
Get-Process python,ollama,dotnet,Satou.Desktop -ErrorAction SilentlyContinue |
  Select-Object Id,ProcessName,WorkingSet64
```
Choose only the Satou Python, its avatar child (if present), and relevant
Ollama processes. Run the sampler for each 20-second idle window after warmup:
```powershell
.\scripts\measure_satou_desktop_s11.ps1 -ProcessIds 1234,5678 -Seconds 20 -Label balanced
```
Replace example IDs; repeat for eco, static and headless (excluding avatar).
Compare separate rows, not just totals; working set may include shared pages.
Optional NVIDIA snapshot reports device-wide VRAM, not per-process VRAM.
Repeat during equivalent voice turns; record terminal STT and first-audio
logs. Avoid comparing cold start against warm runs. No performance claims
until real samples are collected. This sampler does not capture text/audio
or launch/terminate processes. No new dependency except optional nvidia-smi.

Deferred S11 work includes real custom art, lip sync, GUI mute/PTT and error
state, and final mixed-turn performance/renderer gate. S12 resource-aware
routing follows validation, not a replacement of the current voice stack.
