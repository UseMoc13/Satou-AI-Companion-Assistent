# S13-B1 — Voice Studio / native voice layering

Owner S13-A: 10 focused tests PASS, both dry and layered Kokoro/Supertonic
auditions worked on Windows. Subjective feedback: layered output too robotic.
FFmpeg 9.0.1 includes librubberband. No comparative LLM benchmark required.

New standalone Tkinter Voice Studio: Satou/Capri selector, dry vs styled
preview (same cached synthesis), main pitch and tempo, two independent
pitch/delay/gain layers, native/Rubber Band/legacy engines, soft preset,
Capri defaults, per-character saved settings (workspace/voice/studio-presets.json).
Profiles are Studio-only until S13-B2 integration. Stop interrupts playback
and cancels Supertonic when possible; Kokoro one-shot synthesis/native DSP may
finish before cancellation is observed. No auto-preview while dragging, no
parallel playback, no persistent model worker yet. Close main Satou first.

Native whole-WAV DSP uses waveform-aligned overlap-add (20 ms frames,
5 ms search), windowed-sinc resampling, exact pitch-layer duration,
sample-delay summation and a dynamic lookahead limiter (2.5 ms/60 ms).
Independent implementation inspired by Capri Voice.cs, not an exact port
or claimed sample-identical/streaming algorithm. Output perception still
needs listening. Original Capri parameters: +2/-2.5 semitones, both 25 ms,
gain .4 each, layers OFF by default. Soft preset .5/-0.5, 10/20 ms, .15 each.
Robot/glitch effects intentionally not added to this increment.

Already installed S13-A dependencies are sufficient (numpy, pygame, Tkinter
from standard Windows Python, existing Kokoro venv/model). Native requires
no FFmpeg. Alternative engines require local FFmpeg; Rubber Band optional.
No new model weights/downloads, no AI runtime changes.

```powershell
python -m unittest discover -s tests -p "test_voice_studio_s13_b1.py" -v
python -m unittest discover -s tests -p "test_character_voice_s13.py" -v
python -m scripts.voice_studio
```

If Tkinter missing, modify Windows Python installation to include Tcl/Tk.
Close Satou before audition. Select Capri, Dry preview, then enable layers
and Preview with native engine. Try Soft layers, then Rubber Band comparison.
Select Satou, test Indonesian speech and save independent settings. Switch
characters and reopen Studio to check persistence. No .env modifications.

11 focused tests added, not yet run on Windows. Expected 1178 full discovery
(based on 1157 S12-C2 + 10 S13-A + 11 B1; S13-A full result unconfirmed).
Next B2 persistent local TTS and live voice integration with presets, then
C character identity/avatar/context alignment. No voice quality claim before
owner listening.

Upstream reference:
https://github.com/lachydotmcg/capri-desktop/blob/dff1a78fc22be9fb12e630d1aad1a3120f0609a8/app/Voice.cs
Capri project, Copyright 2026 Lachy; PolyForm Noncommercial 1.0.0.
No upstream source or assets copied to this branch. Optional user-installed
voice pack remains under upstream terms; do not redistribute without review.
