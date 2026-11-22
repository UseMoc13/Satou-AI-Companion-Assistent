# Satou AI — Third-party adaptation ledger

This file records provenance of **actually copied or modified code and
assets**, distinct from architectural research and references. The Satou
repository is currently private and used for personal, noncommercial
experiments. That does not make third-party rights interchangeable.

| Upstream | License / rights | Role in project | Code/art copied into this milestone? |
| --- | --- | --- | --- |
| [CapriCore](https://github.com/CapriChooms/CapriCore) | Original app code GPL-3.0-only; character art/voice rights separate | Reference for turn coordination, UI/runtime separation, authorization | **No** |
| [Capri Desktop](https://github.com/lachydotmcg/capri-desktop) | PolyForm Noncommercial 1.0.0 with Required Notice attribution; third-party fan-character rights may exist | Reference for WinForms overlay, window geometry, sprite layout | **No** |
| Satou geometric desktop placeholder | Original source-drawn geometry in `apps/satou-desktop/AvatarForm.cs` | Temporary window/resize/IPC benchmark | No borrowed assets |

**Future integration rules:**
1. For every actual copied module, record upstream repository,
   immutable source revision, file path, original license, attribution,
   adaptations and any required third-party dependencies.
2. Retain upstream copyright/SPDX/required notices where applicable.
3. Do not assume PolyForm-licensed code and GPL-derived modules can be
   freely relicensed or redistributed together; seek legal review
   before distribution or commercial use.
4. Never commit API keys, personal memories, screenshots, WAVs or
   unclear-rights Capri fan character/voice assets.
5. Favor original Satou chibi/full-size artwork with explicit rights
   for its intended use.

Source reference and conceptual reimplementation alone are **not**
represented here as a claim that code has been copied.

## S13-A voice adoption (2026-11-22)

Reference snapshot: Capri Desktop commit dff1a78fc22be9fb12e630d1aad1a3120f0609a8,
`app/Voice.cs`, `app/VoicePack.cs`, and
`cross/bridge/voice/lachy-capri-voice-1/README.txt`. New Satou Python code
implements the concept of two pitch-shifted delayed copies independently.
No upstream source or binaries copied into the branch. The optional official
Capri synthetic Kokoro voice pack is downloaded separately by the owner for
personal noncommercial use; keep attribution and upstream licenses with it.
Credit: Capri project (https://github.com/lachydotmcg/capri-desktop),
Copyright 2026 Lachy. Capri art/animations by its artist (private).
Kokoro and sherpa-onnx are Apache-2.0 upstream; ONNX Runtime MIT and
espeak-ng data GPLv3 per pack notices. FFmpeg builds and optional Rubber Band
have their own license obligations. Do not redistribute bundles before review.

## S13-B1 voice DSP concept

Independent Python/NumPy implementation of common WSOLA time stretching,
windowed-sinc interpolation and lookahead limiting, inspired by Capri
Voice.cs lines 1036–1608 at dff1a78fc22be9fb12e630d1aad1a3120f0609a8.
No verbatim upstream code or bundled assets. Original Capri layer defaults
used as reference; UI is original Tkinter. Not sample-equivalent to upstream.

## S13-B3 multilingual voice and effects

Local ID/EN routing builds on Satou's own clause vocabulary. Robot ring
modulation and deterministic glitch/stutter/bitcrush are independent Python
implementations, inspired by the upstream VoiceFx feature set (Capri Desktop
commit dff1a78fc22be9fb12e630d1aad1a3120f0609a8, app/Voice.cs), not verbatim
ports or equivalent DSP. No upstream code, model binaries or voice assets
added to Git. Use the previously documented licensed local voice pack only.

## S13-B4 shared Supertonic and expanded DSP

Character voice design now uses Supertonic for both characters, with original
four-layer mixing and FIR tone shelving implemented in Satou. No additional
third-party code or voice assets copied. Kokoro remains an explicit legacy
option subject to the previously recorded license and attribution.
