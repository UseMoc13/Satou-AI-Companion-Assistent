# Satou S9.1 — Explicit local screenshot capture (Windows)

S9.1 adds **manual, local-only screenshot capture**. It does NOT implement screen understanding, OCR, camera input, desktop automation, model context, or automatic sharing. The feature is OFF by default and remains separate from voice, model planner, and the tool registry.

## Security and privacy

- Set `SATOU_SCREEN_CAPTURE_ENABLED=true` explicitly in your local `.env`.
- From **text CLI only**, use `/screen status` and `/screen capture`.
- Every capture displays a warning and requires exact uppercase `YA` typed in the terminal. `ya`, silence, or `tidak` cancels without reading the screen.
- The current primary monitor is captured using Pillow `ImageGrab.grab(all_screens=False)`. Multi-monitor capture, region selection, camera capture and background sampling are not supported.
- Capture is stored as a uniquely named PNG under **workspace/screenshots** (already covered by `.gitignore`). A symlinked screenshots folder is refused; existing screenshots are not overwritten.
- The PNG is **not** sent to Ollama, Gemini, web services, the AI history, or the memory store. The user must delete saved screenshots manually when no longer needed. Screenshots may contain personal information, credentials, messages and notifications. Close or hide sensitive windows first.
- S9.1 is NOT a read-only operation on disk because it creates a local image file. It does not modify application contents.

## Windows install & test

From the Satou repository (NOT the isolated RVC `.venv`):

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m pip install -r requirements-screen.txt
python -m unittest tests.test_screen_capture_s9_1 -v
python -m unittest discover -s tests -v
```

Then add `SATOU_SCREEN_CAPTURE_ENABLED=true` to your local `.env` file and launch:

```powershell
python main.py
```

Within Satou text mode:

```text
/screen status
/screen capture
YA
```

Expected: one PNG with the primary screen under `workspace/screenshots`; no screenshots created by `/screen status` or a denied request. Test `/screen capture` again and type `tidak`: there should be no new PNG.

To disable, set `SATOU_SCREEN_CAPTURE_ENABLED=false` and restart Satou. Delete PNGs that you no longer need manually.

## Acceptance criteria and next stages

- 9 isolated tests cover disabled mode, unsupported OS, local file creation, failure cleanup, symlink protection, disabled CLI, denial, lowercase rejection and exact consent.
- Run the full regression suite before advancing.
- S9.2: benchmark feasible local vision model in isolation against explicit user-selected screenshots, with consent to analyze. Avoid sending images to a network endpoint by default; never auto-attach screenshots to general chat.
- S9.3: analyze screen text/UI and visual errors under explicit request and clear provenance.
