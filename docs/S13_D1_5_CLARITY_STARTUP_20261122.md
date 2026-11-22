# S13-D1.5 — Speech clarity and startup latency

Owner D1.4: 7 focused tests passed; full 1313 OK (2 skipped).
Identity original and comma variants sounded like "Namapri", while the
formal variant sounded clear. Exact phrase failure does not establish
that all short inputs fail or identify the model's internal cause.
GUI request-to-playback callback was 2.14s for identity, 7.28s for an
ordinary short response after startup, 10.40/17.03/12.60s for three longer
responses. Most subsequent queue waits zero; one 1314ms. In the slow
17.03s case first chunk prepare RTF 2.03 at 6430ms audio duration and
1030ms DSP indicates synthesis/preparation is a major contributor.
ONNX/Ollama contention is a hypothesis, not yet measured.

Changes:
- Speech-only matching Capri identity phrase uses "Nama saya Capri."
  (including prior comma variant), leaving visible answer, history and
  playback subtitle unchanged. Satou and unrelated words unchanged.
- Managed streaming prefers a complete opening sentence; if the first
  sentence is long, an existing comma/semicolon/colon can release a
  meaningful 55–90-character opening with >=45 characters and five
  whitespace-separated words known after the cut. No arbitrary early
  word cut; only one early-clause split per reply. Existing tail-aware
  accumulator then resumes. Small configured chunk sizes retain previous
  behavior; optional existing min coalescing may delay emission. This
  can add one natural clause pause. No global shortening of answers.
- Managed reply-stream prompt encourages a short substantive first
  sentence, preserving user-requested formats and detail. Advisory only.
- First phrase ready and first synthesis timings logged separately (ms).
  The existing playback callback still excludes physical audio onset.
- No new model, dependency, cache, GUI, or destructive audio trimming.
  All existing voice presets and synthesis steps remain unchanged.

Validation (Windows pending):
```powershell
git fetch origin
git switch --track origin/feature/s13-d1-5-clarity-startup
python -m unittest discover -s tests -p "test_clarity_startup_s13_d1_5.py" -v
python -m unittest discover -s tests -q
python main.py --voice --avatar --character capri
```
6 new tests, expected full 1319 (2 prior skips). Test repeat identity,
long answer opening and ESC. Compare first phrase ready, first synthesis,
DSP and request-to-playback callback. Preserve trim=0. If first synthesis
still dominates, optionally compare same preset and prompt at 6 versus
current synthesis steps using SATOU_SUPERTONIC_STEPS=6. This may change
quality; restore original setting if clarity worsens (process env only).
Do not confuse application cold startup (Ollama preload etc.) with
per-response first-audio latency. No claim of actual speedup or clear
output until owner listens. Resume D2 when acceptable.
