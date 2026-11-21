# S10.6 / S10.7 — Satou visual desktop preview (WinForms + Python)

**Experimental, personal, Windows 11.** This milestone uses no downloaded
character art or AI models. It is a **visual-only** prototype and does
**not** replace `main.py` or `main.py --voice`.

## Architecture and current scope

- `apps/satou-desktop/`: optional **C# WinForms, .NET 10**, one
  movable transparent-key avatar preview using **original geometric
  placeholder art** drawn at runtime.
- `satou/desktop_bridge/protocol.py`: strict JSON Lines v1 contracts,
  max 4096 UTF-8 bytes, with explicit allowed message types.
- `satou/desktop_bridge/stdio.py`: Python preview process.
  **No Ollama, Whisper, TTS, camera, filesystem mutations, screenshots,
  cloud calls or tool execution.** Preview state only, no disk writes.
- The GUI launches the bridge as a child process over private stdin/
  stdout. If the bridge is unavailable, the basic drawn avatar remains
  interactive; no AI fallback is silently activated.
- Modes are two **visual asset profiles**, not two AI models:
  `chibi` 80–600 displayed pixels (default 200), `full` 300–900 px
  (default 450). The user wants both mini desktop-pet and taller
  Capri-style chibi proportions; mode `full` will later load
  independently authored high-resolution artwork. Today it enlarges
  the same geometric placeholder and is marked preview-only.

## Windows setup

Requirements: Windows 11, Git, Python 3.11 or 3.12 (existing Satou
virtual environment preferred), .NET **10 SDK**. Check first:

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python --version
dotnet --version
```

**Owner validation — 2026-11-21:** the new desktop bridge suite
ran **8 tests, all OK**; the full Python regression ran **1041
tests, OK (2 skipped)**. The first WinForms build/run was **blocked by
NETSDK1045** because `dotnet --version` was **9.0.102** while
`Satou.Desktop.csproj` targets `net10.0-windows`. The C# code was
not compiled or validated yet; this is an **SDK mismatch**, not a
confirmed source-code defect.

Check SDKs before trying the WinForms build:

```powershell
.\\scripts\\check_desktop_sdk_s10_7.ps1
dotnet --list-sdks
```

If SDK 10 is missing, install **.NET 10 SDK (x64)** from the
[official .NET download](https://dotnet.microsoft.com/download/dotnet/10.0)
or run this *explicitly authorized installer* command in PowerShell:

```powershell
winget install --id Microsoft.DotNet.SDK.10 --exact --source winget
```

**Open a new PowerShell window** after installation; verify
`dotnet --list-sdks` includes a `10.0.xxx` SDK, then run the build.
.NET 9 ended support on **2026-11-10**; do not downgrade this new
project's target to an out-of-support SDK as a permanent fix.
SDK 10 can coexist with SDK 9, and no uninstall is needed.

The separate Python-only tests require no .NET or new pip dependencies.

### 1. Run isolated bridge tests

```powershell
python -m unittest tests.test_desktop_bridge_s10_6 -v
python -m unittest discover -s tests -q
```

The new tests must reject `tool.execute`, `screen.read`,
`file.write`, invalid mode/height, extra JSON fields, large messages,
and late requests after `bridge.shutdown`. Existing Satou test suites
must still pass. Report exact test counts and failures rather than
assuming success.

### 2. Optional local JSONL smoke test (no UI or tools)

```powershell
@(
  '{"version":1,"type":"bridge.ping","request_id":"ping-01","payload":{}}'
  '{"version":1,"type":"avatar.preview","request_id":"preview-01","payload":{"mode":"chibi","height_px":320,"anchor":"right"}}'
  '{"version":1,"type":"bridge.shutdown","request_id":"stop-01","payload":{}}'
) | python -m satou.desktop_bridge.stdio
```

Expected message types, in order:
`bridge.ready`, `bridge.pong`, `avatar.snapshot`,
`bridge.stopped`. Any event that could execute a desktop tool is
an unexpected regression.

### 3. Start the desktop preview

Run from the Satou repository root:

```powershell
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop/Satou.Desktop.csproj
```

The frontend searches upward for `satou/settings.py` and launches
`.venv\Scripts\python.exe` when available, otherwise `python` from
PATH. You may override only the interpreter selection with:

```powershell
$env:SATOU_PYTHON_EXECUTABLE = (Resolve-Path .\.venv\Scripts\python.exe).Path
dotnet run --project apps/satou-desktop/Satou.Desktop.csproj
```

**Preview controls:**
- Left drag: move avatar around the desktop.
- Mouse wheel over avatar: resize in 20px increments.
- Right-click: Chibi / Full-size preview, Smaller / Larger, Reset,
  Anchor left/right, toggle Always on top, Exit.
- Check the window title for `Local bridge ready` /
  `Avatar preview synced` / bridge failure diagnostics.

**Known MVP gaps:** no full-size image yet; both modes use the same
placeholder. No PNG sprites, true per-pixel alpha hit testing, saved
settings, microphone integration, chat, subtitle, tray, Live2D,
advanced animation or robust per-monitor DPI adaptation yet.
Using WinForms `TransparencyKey` is a temporary compromise and may
show edges/halos; do not present this as finished Capri-quality art.

## What to test manually

1. Display the avatar at 80, 120, 200, 300 and 600 px in Chibi mode;
   adjust by wheel and menu. Full mode should permit 300–900 px,
   bounded by actual monitor working area.
2. Verify drag, left/right anchor, right-click menu, always-on-top and
   exit without leaving orphaned `python -m satou.desktop_bridge.stdio`
   processes.
3. Move the window between monitors with different scale (e.g. 100%
   vs 125%). Note clipping, transparency artifacts, incorrect
   hitboxes, offscreen position, menu accessibility.
4. Launch the GUI while `python` is unavailable, or point
   `SATOU_PYTHON_EXECUTABLE` to an invalid executable. It should
   continue rendering the placeholder without executing tools.
5. Run normal `python main.py --voice` **separately**, confirming
   F7/F8/F9 and TARGET/YA approval flows remain unchanged. The
   avatar does not yet listen to or control this process.
6. For preliminary idle measurements, note baseline CPU/RAM for
   headless Satou versus C# preview, as well as the Python bridge
   process. Record screenshots only locally.

## Exit criteria and next milestone

This phase is **not accepted** until .NET compilation and GUI behavior
are tested on the owner's Windows 11 system and targeted/full unit
tests pass. The next stage will connect a **read-only live state feed**
from VoiceEngine to avatar animation through a turn-ID-aware event bus.
Approval and actual command execution must remain in Python, separate
from the visual frontend.

Upstream references:
- [Capri Desktop Win32 placement](https://github.com/lachydotmcg/capri-desktop/blob/main/app/Ledges.cs)
- [Capri Desktop animation editor](https://github.com/lachydotmcg/capri-desktop/blob/main/app/Animations.cs)
- [CapriCore UI/runtime separation](https://github.com/CapriChooms/CapriCore/blob/main/docs/architecture.md)
- [Capri Desktop PolyForm license](https://github.com/lachydotmcg/capri-desktop/blob/main/LICENSE.md)
- [CapriCore GPL and asset distinctions](https://github.com/CapriChooms/CapriCore/blob/main/docs/licensing.md)
