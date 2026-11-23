# S9.3-A — Local Windows window inventory (experimental)

## Purpose

After S9.2 Gemma 3 4B hallucinated Chrome, Slack and VS Code windows in a screenshot that actually showed Firefox and PowerShell, add an independent **Windows OS metadata** source. This is a one-shot diagnostic tool, **not** live vision or control. Only reads top-level windows after permission; it cannot identify on-screen text, browser tabs, which window is occluded or what is visually inside the apps.

## Privacy

- The feature is disabled by default. Enable separately via `SATOU_WINDOW_INSPECTION_ENABLED=true` in the private `.env`, then restart Satou.
- Unlike S9.1 screenshot capture, no Pillow, new downloads, screenshots or network requests are needed.
- `/screen windows`: requires exact uppercase terminal consent `YA` for **every scan**, and displays executable basenames (e.g. `firefox.exe`), foreground marker and minimized marker; does not display titles.
- `/screen windows titles`: independent, explicitly requested permission `YA` and warning. **Window titles are sensitive**: they can expose file names, document subjects, URLs, names, messaging context, etc. Do not paste raw title output into public bug reports.
- Metadata is never stored in the Satou database, saved in a log, sent to Ollama/cloud/web, or injected into AI chat by this feature. Shell/terminal transcript history may still record what you voluntarily share.
- Windows API enumeration is **best effort**: hidden/untitled windows are filtered; minimized, other virtual-desktop and background app windows may still appear. Access-restricted processes appear as unknown. Do not treat this output as pixel-perfect proof that an application is visible on a screenshot.
- Read-only on Windows UI and disk. No app controls or keystrokes.

## How to test

```powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/window_inventory.py tests/test_window_inventory_s9_3a.py
python -m unittest tests.test_window_inventory_s9_3a -v
python -m unittest discover -s tests -v
```

Add to local `.env`:

```dotenv
SATOU_WINDOW_INSPECTION_ENABLED=true
```

Start with `python main.py`, then type:

```text
/screen status
/screen windows
YA
```

Inspect process names for actual Firefox and PowerShell windows, the foreground marker, and minimized status. Then run `/screen windows` again and type `tidak`: it must not scan. Do **not** enable title inspection unless you are comfortable revealing titles to your own terminal.

Optional separate test:

```text
/screen windows titles
YA
```

Remember: **do not upload title output without first removing private names and document details**.

After testing, turn the option off with `SATOU_WINDOW_INSPECTION_ENABLED=false`, or keep it enabled knowing that every scan still needs an explicit terminal approval.

## Acceptance criteria

- Tests for opt-out, non-Windows, bounds, redaction, title permissions, denial and uppercase consent.
- Windows manual scan distinguishes `firefox.exe` and `powershell.exe` from app icons and includes minimized/foreground labels.
- No models, file writes or background screenshot capture during inspection.
- Re-evaluate errors and false positives before S9.3-B OCR. OCR extraction itself will need fresh user consent and no default cloud calls.
