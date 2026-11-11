# Satou Screen Search v1 — Find Text (experimental)

## Scope

User-initiated, offline OCR matching on the **primary monitor**. This is the first search tool, not an AI vision model and not a replacement for UI Automation. **Find Image** and **Find Object** remain intentionally deferred until AI foundations are mature.

Previously verified: Screen Tools v1 `/screen crop` and `/screen crop-ocr` passed 785 Windows regression tests (1 skipped) and a real selected crop OCR run at ~0.44s. This feature is new and needs separate Windows validation.

## Configuration

In local `.env`:

```dotenv
SATOU_SCREEN_CAPTURE_ENABLED=true
SATOU_SCREEN_OCR_ENABLED=true
```

Install Tesseract OCR (English `eng`), put its executable on PATH for the **Satou terminal**:

```powershell
$env:Path += ";C:\Program Files\Tesseract-OCR"
tesseract --list-langs
```

## Usage

```powershell
python main.py
```

At `Kamu >` prompt:

```text
/screen find-text "AssertionError"
/screen find-text "Permission denied"
/screen find-text "Satou"
```

Satou first validates the term (2–100 characters) and requires exact uppercase `YA` **every time**. Only after that approval does it take one frozen primary-monitor screenshot **in RAM**, perform Tesseract `tsv` OCR locally, find case-insensitive exact substrings within each OCR line, and report up to 15 bounding boxes. The screenshot preview shows green rectangles on the frozen image, **not** on your actual application windows. Press `Esc` to close preview.

The feature never stores screenshots or OCR transcripts, writes to personal memory, sends to LLM/Ollama/cloud, moves the cursor, or clicks any UI. However, the preview itself shows the desktop screenshot and may reveal private information to someone nearby. OCR may miss a word, transpose letters, or fail to recognize text when small, obscured, italic, or low contrast; a zero-match result is not proof the word isn't there.

## Tests

```powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/screen_find_text.py tests/test_screen_find_text_v1.py
python -m unittest tests.test_screen_find_text_v1 -v
python -m unittest discover -s tests -v
```

Expect 15 added tests compared with the previous 785; 800 total, with one possible existing skipped test. This count is a target, not a claim of execution.

## Manual acceptance tests

1. Put the exact text `AssertionError` in a simple Notepad document on the primary monitor. Run `/screen find-text "AssertionError"` and type `YA`. Confirm green highlight lands near the word, not only that the count is nonzero.
2. Search for a phrase with two words on the **same line**, e.g. `Permission denied`. Matching across unrelated OCR lines is intentionally disabled.
3. Search for a deliberately absent phrase; output should be zero matches with no highlight window.
4. Run another search and type `tidak`; verify no screenshot/preview/OCR runs.
5. Press `Esc` while viewing a result; verify the preview closes without affecting the underlying app.
6. Optionally search on a mixed browser/terminal desktop and compare perceived match coordinates and latency. Test on nonsensitive content.

## Current limitations

- English OCR only; requires local `eng` data.
- The search is literal substring matching, not semantic search or image/object detection.
- Uses the full primary-screen OCR, not a selected crop or UI Automation source.
- Reports screenshot pixel coordinates, which can differ from Windows logical pixels with DPI scaling.
- Highlight window is a non-interactive fullscreen **frozen screenshot** on the primary monitor, not an always-on-top transparent overlay aligned to current live windows.
- No automatic repeat/background monitoring, no application interaction, and no persistent logs.

Future: selected-window OCR, Search in Crop, UI Automation text and accessible controls, then AI analysis of trusted evidence with clear source labels. Semantic image/object finding remains deferred.
