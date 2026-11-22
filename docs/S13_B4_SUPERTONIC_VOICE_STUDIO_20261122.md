# S13-B4 — Shared Supertonic & expanded Voice Studio

Owner chose one TTS engine (Supertonic) for Satou and Capri in Indonesian and
English. B3 validation: 16 focused + 14 regression tests, full 1208 OK (2 skipped).
Both character records and standalone Studio now choose Supertonic. Existing
Kokoro/hybrid runtime backends remain available explicitly for legacy use;
no removal of weights or environments. New .env.example recommends Supertonic,
but existing user's .env is untouched. The character is still a voice profile
selection only, not live LLM persona or avatar switching.

Four layers, main pitch/speed, optional robot/glitch, warmth (low shelf around
500 Hz), brightness (high shelf around 2.5 kHz), final output gain (-6..+6 dB).
Tone via independent symmetric FIR, not neural formant/identity conversion.
Extra layer gain = 0 disables its synthesis work. Native dynamic limiter,
FFmpeg static headroom retained. More layers can create chorus/artificial
sound and increase CPU work; keep them optional. Natural and Four layers
presets are starting points, no claim of subjective similarity to original
Capri. All old schema-1 preset fields retained with neutral defaults for new
fields. Preset buttons preserve speaker choice. Studio uses same DSP renderer
as normal and token-streaming Supertonic. No new dependencies.

## Windows test

```powershell
python -m unittest discover -s tests -p "test_supertonic_studio_s13_b4.py" -v
python -m scripts.voice_studio
```

Choose Capri, Supertonic F1-F5, preview ID and EN. Compare Dry preview and
Natural, then Four layers and tweak gain. Keep robot/glitch at zero for
natural speech. Save Capri; repeat for Satou with a different speaker.
Check old presets still load and settings persist. Close Studio before runtime.

```powershell
$env:SATOU_TTS_BACKEND="supertonic"
$env:SATOU_SUPERTONIC_LANGUAGE="auto"
$env:SATOU_VOICE_STUDIO_ENABLED="true"
$env:SATOU_VOICE_STUDIO_CHARACTER="capri"
python main.py --voice --avatar
```

Try ID and EN answers, ESC and next response. To test Satou, close application,
set SATOU_VOICE_STUDIO_CHARACTER=satou and restart. No Kokoro process should
be started by this backend. For permanent use edit existing keys in .env:
SATOU_TTS_BACKEND=supertonic, SATOU_SUPERTONIC_LANGUAGE=auto,
SATOU_VOICE_STUDIO_ENABLED=true, SATOU_VOICE_STUDIO_CHARACTER=satou (or capri).
Select character at startup until S13-C integrates switching. Keep existing
Supertonic paths and streaming controls. Old Kokoro env paths may remain
unused. Legacy audition requires explicit --backend kokoro and --model-dir.

11 new focused tests; expected full discovery 1219 (including previous two
skips); actual Windows test pending. Next S13-C Character Management /
shared context; GUI integration and identity switching, no additional TTS
benchmark required.
