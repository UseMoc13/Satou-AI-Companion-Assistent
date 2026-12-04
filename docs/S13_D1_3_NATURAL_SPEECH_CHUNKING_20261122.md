# S13-D1.3 — Natural speech chunking

Owner D1.2 validation: 7 focused tests passed, 1297 discovered OK (2
skipped). Long chunks now prepare with DSP around 1.08–1.41s, RTF .64–.82,
queue wait 0–40ms in the latest long replies. Owner still hears a pause
before the last word or two. One logged reply produced chunks of
139/16/141/27/138/113 characters; the small chunks have their own
synthesized quiet edges and higher RTF. Metrics do not identify the exact
text at each boundary, so the diagnosis is likely, not a recording proof.

## Implementation

Managed Satou/Capri Supertonic streaming now uses TailAwareSentenceAccumulator
inside the existing CoalescingAccumulator. The existing configured
SATOU_TTS_CHUNK_CHARS becomes a soft target (30–280); the sentence lookahead
adds up to 40 characters with normal hard bound 280. A completed sentence
inside that bound is emitted immediately. A forced cut in a longer sentence
prefers comma/semicolon/colon near the target, otherwise a whitespace
boundary; it leaves room for a continuation rather than making a tiny tail
at the previous strict limit. Short responses flush unchanged at end of
stream. An unusually long single token is not split mid-word, with explicit
failure over 300 characters. Existing speech text cleaning, language
segmentation and optional coalescing remain; separate completed sentences,
language changes, unusual long words and model-generated pauses can still
cause short or separated audio. No audio samples removed by this change.
No modification to DSP, voice presets, LLM, STT, GUI or permissions.
Legacy non-managed Supertonic and Piper behavior remains unchanged.

Tradeoff: a sentence with no punctuation near the target may require more
tokens before first synthesis starts. Whole long sentences may take longer
to synthesize. This intentionally prioritizes fewer awkward mid-sentence
breaks, not a guaranteed reduction in first-audio latency.

## Windows validation

```powershell
git fetch origin
git switch --track origin/feature/s13-d1-3-natural-speech-chunking
python -m unittest discover -s tests -p "test_natural_speech_s13_d1_3.py" -v
python -m unittest discover -s tests -q
python main.py --voice --avatar --character capri
```

9 new tests; expected full 1306 discovered (including 2 existing skips).
Actual Windows validation pending. No C# changes or rebuild needed.
Keep existing native preset and trim=0. Try the exact sentence
"Python adalah sebuah bahasa pemrograman yang banyak digunakan."
and paragraphs with long sentences, then test ID/EN and ESC. Observe
chars per chunk, RTF and queue wait; compare audible breaks rather than
expecting all chunks to be equal. Completed sentence pauses are normal.
If the same mid-sentence pause persists within a single chunk, investigate
the model's prosody or language segmentation rather than trimming speech.
After acceptable voice continuity, continue S13-D2 persistent memory,
then emotion and personality-based events.
