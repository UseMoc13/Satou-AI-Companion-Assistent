# Satou S9.3-B — Offline OCR benchmark (manual, experimental)

## Result of S9.3-A on Windows

User ran 758 tests: **OK (skipped=1)**. Real `/screen windows` returned 12 top-level windows, including `WindowsTerminal.exe [foreground]` and `firefox.exe [window]`. PowerShell runs inside Windows Terminal; the process name does not need to be `powershell.exe`. Other detected entries included Discord, Acer audio utilities, Windows settings and overlays; a detected top-level window is **not automatically visible/foreground**, so don't treat a window inventory as pixel-perfect proof of screenshot content.

## S9.3-B objective and privacy

Extract literal text from an already captured screenshot, **offline**, using a separately installed Tesseract OCR executable. OCR should reduce false invented UI text from Gemma 3, but it can make its own transcription errors on dense terminal screenshots. The output is plain extracted text, not a recommendation or instruction.

- **Off by default:** set `SATOU_SCREEN_OCR_ENABLED=true` in your local `.env` to opt in.
- Every invocation requires exact uppercase `YA` typed in terminal before executing OCR.
- Only pre-existing PNG files in `workspace/screenshots` (maximum 8 MiB, validated by S9.2 helper) are accepted.
- The script makes no screenshot, network, cloud, Ollama, LLM, memory, search, or filesystem output changes. Tesseract runs as a local child process using `shell=False`. It may use its own temporary scratch space.
- OCR text may contain sensitive details from the screenshot. Never share the terminal output without reviewing it. OCR output is **not saved by the script**, but terminal scrollback/shell recording is outside its control.
- Does not join OCR results to the AI prompt automatically; S9.3-C will need an explicit design review for that.

## Installation

Install **Tesseract OCR for Windows** from an installer you trust; you do not need to install the Python `pytesseract` package. Check:

```powershell
tesseract --version
tesseract --list-langs
```

If the executable is not on PATH, pass its exact path to `--tesseract`, e.g. `--tesseract "C:\Program Files\Tesseract-OCR\tesseract.exe"`.

For English UI text, `eng` is enough to start. For Indonesian UI text, install the `ind` traineddata language package in Tesseract's `tessdata` directory, then select `--lang eng+ind`. Do not claim a language is installed until it appears in `tesseract --list-langs`.

## Tests

```powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
git pull origin feature/s8-3-supertonic-local-backend
python -m py_compile satou/tools/screen_ocr.py scripts/screen_ocr_benchmark_s9_3b.py tests/test_screen_ocr_s9_3b.py
python -m unittest tests.test_screen_ocr_s9_3b -v
python -m unittest discover -s tests -v
```

Before running benchmark, add this to the local `.env`:

```dotenv
SATOU_SCREEN_OCR_ENABLED=true
```

Use a screenshot you already captured (substitute the actual filename):

```powershell
python -m scripts.screen_ocr_benchmark_s9_3b --image "workspace/screenshots/YOUR_FILE.png" --lang eng --psm 11
```

Type **YA** if the screenshot contains no information you do not want printed in terminal. Use `--psm 6` to compare a uniform text block (terminal-focused) and `--psm 11` for scattered UI text. The script prints recognized text, execution time, and character count. It does not establish recognition accuracy until compared to the original screenshot.

## Acceptance criteria

- 11 isolated tests for opt-out, exact consent, workspace restriction, errors, and subprocess boundaries.
- User confirms accuracy of literal words and code error snippets on an innocuous screenshot.
- Compare `--psm 6` and `--psm 11` on the **same screenshot**; optionally compare the same text against Gemma 3’s invented application and error claims.
- Keep S9.3-C metadata/OCR/vision fusion separate until source provenance, relevance and privacy are validated.
