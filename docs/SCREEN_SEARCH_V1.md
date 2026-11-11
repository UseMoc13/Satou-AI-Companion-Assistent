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


## S9 Screen Search v1.1 — Find Text in Selected Crop

An additional manual command is available:

```text
/screen find-crop "Permission denied"
/screen find-crop "AssertionError"
```

It uses the same configuration flags as Find Text. Each request requires fresh uppercase `YA` approval **before** grabbing the primary screen. Drag a rectangle with the mouse on the frozen screen, or press Esc to cancel. Only the selected area is OCR-scanned; matched rectangles are translated to full-screen screenshot pixel coordinates for preview. After OCR, the full frozen screenshot preview is shown **only when matches exist**, and it can be closed with Esc. This can reveal content outside the crop visually, but no content outside the crop is OCR-scanned.

**Privacy:** In this command no PNG or OCR text is saved; no LLM, network, clicking, mouse movement, memory capture, or continuous monitoring. Other Screen Tools commands such as `/screen crop` still save their chosen image by design.

### Validation on Windows

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/screen_find_text.py satou/cli.py tests/test_screen_find_crop_v1.py
python -m unittest tests.test_screen_find_crop_v1 tests.test_screen_find_text_v1 -v
python -m unittest discover -s tests -v
python main.py
```

Manual checklist:

1. Open a harmless local Notepad with `Permission denied` and another occurrence elsewhere.
2. Enter `/screen find-crop "Permission denied"`, approve `YA`, and select only one occurrence. Verify that only the selected occurrence is highlighted.
3. Repeat, press Esc during region selection, and check no OCR output or file is created.
4. Deny with `tidak` and verify no capture happens.
5. Try an absent string and verify zero results. Confirm `/screen find-text` still works unchanged.
6. Check `workspace/screenshots` before and after: this command should not add files.

This remains a text OCR utility, not object identification, visual search, or accessibility-tree inspection.


## Small-font recognition improvement (v1.2)

`/screen find-crop` now runs original-resolution OCR and, for selected regions up to 2,000,000 pixels, a second 2× LANCZOS-upscaled OCR pass. Coordinates from the enhanced pass are mapped back to the frozen original screenshot and overlapping rectangles are deduplicated. Both passes run locally and in memory, without saving images or using cloud/LLMs. Large selected regions keep the original-only behavior to bound memory/time. The extra pass may increase latency and cannot reconstruct text pixels that were never captured.

Verify with a small-font phrase and a normal-font phrase in Notepad or a browser, including two separate occurrences in the same selected region. Compare with the previous version and confirm highlighting remains aligned. Use Esc to cancel, and check no extra screenshot files appear.

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/screen_find_text.py tests/test_screen_find_crop_v1.py
python -m unittest tests.test_screen_find_crop_v1 tests.test_screen_find_text_v1 -v
python -m unittest discover -s tests -v
python main.py
```


## Mixed font regression fix (v1.3)

The selected-crop command now combines three bounded local OCR attempts:
1. Original crop with Tesseract PSM 11 (sparse text).
2. Original crop with PSM 6 (uniform text block, useful for large fonts and single-line text).
3. 2× crop with PSM 11, only when the selected area is no larger than 2,000,000 original pixels (small-font recovery).

Matches retain their screenshot-pixel coordinates and are de-duplicated across OCR passes. Elapsed time is the sum of attempted OCR times. Secondary pass failures preserve earlier successful matches. No image/text files are created, no cloud/network/LLM use, no clicks. This is a heuristic OCR improvement, not a guarantee of all fonts.

Regression: create seven instances of the exact phrase `Permission denied` at different sizes in the same document, ensuring all text is visible. Select all seven with `/screen find-crop "Permission denied"`, then select the largest phrase alone, then the smallest alone. Check the number of matches and whether green highlights are positioned correctly. The old stale 0.25s mock timing assertion has been updated for multiple OCR passes.


## v1.4: Cross-block phrase matching and diagnosis

Tesseract sometimes identifies visually adjacent large-font words as different blocks or lines. Previously `find_matches_in_tsv` required the phrase to be inside exactly one OCR line. v1.4 adds a bounded fallback that joins actual OCR word rectangles only when words match the query in order, lie on the same horizontal baseline, belong to the same page and have a small gap relative to glyph height. It does not join remote columns or separate vertical lines.

To distinguish OCR recognition errors from search-matching errors, run the existing explicit `/screen crop-ocr` tool on the **same problematic large-font phrase**. It prints raw OCR text in the terminal; compare it locally against the expected phrase. This diagnostic crop is saved in `workspace/screenshots`; remove it manually afterward. Do not share private screenshot contents or transcript. If `crop-ocr` does not read the two words correctly, the remaining issue is OCR recognition/capture, not phrase grouping; do not assume the matcher is fixed merely because unit tests pass.

Regression tests: `python -m unittest tests.test_screen_find_text_v1 tests.test_screen_find_crop_v1 -v`, then `python -m unittest discover -s tests -v`. Manually test one very large and seven different font sizes in one crop.


## v1.5: Diagnose with one identical saved crop before further heuristics

The user's real test showed `/screen crop-ocr` reading six of seven visible example lines, while `/screen find-crop` found only one or zero. That is **not evidence that more rescaling alone will help**; the raw-text OCR and geometry-based TSV matcher must be compared on the same exact bitmap.

First make a fresh crop with `/screen crop-ocr` on the test fixture (non-sensitive). Take the exact PNG location printed by Satou. Then, from the repository root, run:

```powershell
python -m scripts.diagnose_screen_search --image "workspace/screenshots/satou-crop-YOUR-ID.png" --term "Permission denied"
```

This tool does **not** capture the screen again or save outputs. It checks Tesseract PSM 11/6/3 at original scale and PSM 11 at 2x (when the crop is small enough), printing only the counts: recognized word tokens, first target word count, last target word count, and exact phrase matches. The PNG stays local. If the user explicitly wants to inspect the word recognition on a non-sensitive fixture, rerun with `--show-text`; it may reveal OCR text and must not be shared blindly. Delete existing diagnostic screenshots manually after testing.

Interpretation: if first/last word counts are >=7 but phrase matches <7, look at TSV grouping/matcher. If one of those counts <7 in all PSMs, Tesseract failed to recognize at least part of the phrase; request a sanitized cropped PNG for a reproducible image-level investigation. Unit tests on hand-crafted TSV alone cannot prove OCR works on that font.


## v1.6: Root-cause fix — literal quotes in Tesseract TSV

Actual user image: seven visible instances of `/screen find-crop "Permission denied"` at different font sizes. The problem was Python `csv.DictReader` with default quote handling: Tesseract TSV does **not** CSV-escape literal quote characters inside the OCR text column. When a word begins with `"Permission`, the default parser treats it as an opening CSV quote and swallows subsequent TSV rows. This made OCR word counts falsely low and phrase matches fail.

Both `satou/tools/screen_find_text.py` and `scripts/diagnose_screen_search.py` now use `csv.DictReader(..., delimiter="\\t", quoting=csv.QUOTE_NONE)` (in actual Python, the delimiter is one tab). Tests exercise seven quoted phrases and the regression where words starting with quotes incorrectly consume the next lines.

**Reproduction against user's uploaded 417×499 PNG in a separate local Linux Tesseract environment** using TSV-level parsing, not a live Windows screenshot:
- PSM 11, 1×: 6 phrase matches; 24 word rows.
- PSM 6, 1×: 6 phrase matches; 24 word rows.
- PSM 11, 2×: 7 phrase matches; 28 word rows.
- PSM 6, 2×: 7 phrase matches; 28 word rows.

The output indicates the existing dual-scale crop search should be able to combine the 7 matches, but the Windows application itself still requires user regression after pulling. No OCR content is stored/sent online by the application.
