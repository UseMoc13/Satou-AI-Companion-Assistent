# Satou Screen Tools v1 — Manual Mouse Crop and Crop OCR

**Scope:** Screenshot All (existing `/screen capture`), mouse-selected crop (`/screen crop`), and crop plus local OCR (`/screen crop-ocr`). These are independent of Ollama and do not enable computer actions.

**Deferred:** Find Image and Find Object are intentionally postponed until the core AI is stable. No vision model is required for v1.

## Requirements

- Windows 11, main monitor, local desktop session
- Pillow, from `requirements-screen.txt` (already needed by S9.1)
- Tkinter included with typical python.org Windows Python installations (`python -m tkinter` is a quick availability check)
- Optional Tesseract OCR installed locally, and reachable on PATH for `/screen crop-ocr`. If missing, add its install folder to PATH or use the standalone S9.3-B benchmark's `--tesseract` option.
- `SATOU_SCREEN_CAPTURE_ENABLED=true` in local `.env`
- For `/screen crop-ocr` only: `SATOU_SCREEN_OCR_ENABLED=true` in local `.env`

## Commands (type inside `python main.py`)

```text
/screen status
/screen capture
/screen crop
/screen crop-ocr
```

For each capture, the user must type exact **YA** in the terminal. Only then does Satou grab one frozen frame, temporarily display it in a fullscreen selection overlay, and accept a click-and-drag rectangle. Release the mouse to save just that rectangular crop under `workspace/screenshots/satou-crop-*.png`. Press **Esc** to cancel without creating a crop. A minimum selection of 20 × 20 screenshot pixels is required.

`/screen crop-ocr` does the above, then runs Tesseract **offline** with `eng` and PSM 6 against the selected crop, and prints at most 6000 characters in the terminal. **OCR is not a verified transcription.** If Tesseract is unavailable, the cropped PNG remains saved for later use. The screenshot capture itself has already been approved, and consent specifically includes OCR when choosing this command.

## Privacy and limitations

- No background captures. No raw full-screen screenshot is written by these new crop commands, only an explicitly selected crop.
- Screen pixels are in RAM temporarily for display; crop output persists on disk until the user deletes it. No screenshot or OCR text is sent to an AI, cloud, or search service by these commands.
- The selection overlay visually reproduces the screenshot. Close/private sensitive windows **before** starting the command, and check any crop before sharing. OCR text may contain passwords, private messages, filenames, etc.
- Current crop is restricted to the **primary monitor** and uses Tk display scaling to map the selection into screenshot pixel coordinates. Windows DPI/zoom and multi-monitor cases may need further testing.
- This is a frozen snapshot, not live screen control. No mouse clicks are sent to underlying applications. During selection, `Esc` cancels.
- Avoid sharing screenshot paths or OCR transcript content publicly without review.

## Tests

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/screen_crop.py tests/test_screen_crop_v1.py
python -m unittest tests.test_screen_crop_v1 -v
python -m unittest discover -s tests -v
```

Manual cases: deny permission, accept and drag a small area of a **nonsensitive** screen, confirm only cropped pixels are saved, cancel via Esc, repeat crop-ocr and compare transcription to visible content. On the Windows user's previous validation, full-screen OCR required about 2.4 seconds, but cropped OCR speed and quality have **not yet been measured**.

## Next stage

After stable Windows validation, implement window-specific capture, optional region preview/copy and text search with OCR or Windows UI Automation. Prioritize normal local text and error reading. Keep semantic Find Image/Object deferred until later model evaluation.
