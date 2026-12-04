# H39-NE1F.4C — Dock Acknowledgement and Supertonic TTS Safety Checkpoint

Date: 2026-11-29 (Asia/Jakarta)
Branch: `feature/h39-ne1f4c-dock-response-tts-safety`
Base: `feature/h39-ne1f4b-dock-tts-queue-audit`
Status: **offline CI PASS (Windows/Linux + .NET 10)**; Windows owner audible acceptance pending.

## Real owner test driving this checkpoint

The owner's NE1F.4B Windows test showed the following (not equal-length or randomized A/B samples, so do not attribute all differences to one setting):

| Metric | Earlier NE1F.4 | New NE1F.4B smoothing enabled |
| --- | --- | --- |
| Backend, PostgreSQL | qwen-local-privacy | qwen-local-privacy |
| Chunks | 10 | 6 |
| First audio | 8.25 s | 19.32 s |
| Synthesis | 59.57 s | 71.99 s |
| Playback | 39.32 s | 37.39 s |
| Elapsed | 76.55 s | 89.02 s |
| Peak queue gap | 11.595 s | 11.004 s |
| Accumulated queue gap | at least 28.918 s from visible gaps | 32.261 s |

The owner's short **Groq** dock response also generated three voice chunks and took 38.29s with synthesis 30.04s vs playback 14.61s; therefore the speed issue is **not limited to Qwen or the privacy filter**.

In both tests Supertonic synthesis time exceeds the combined audio playback duration (NE1F.4B Qwen approx **1.93x**); the serial ONNX synthesis worker cannot maintain continuous playback at that throughput. Exact hardware root cause (model CPU inference, concurrent Ollama CPU/GPU use, thermals, worker settings or power modes) remains **unproven**.

The Qwen response was also overly playful/verbose for PostgreSQL technical content. The small local model and its prompt still need a separate technical-quality audit; this checkpoint does not claim that an LLM answer is factually correct merely because audio completes.

## Implemented changes

1. **Experimental smoothing OFF by default**:
   - `SATOU_CAPRI_LOCAL_TTS_SMOOTH=false` in Python settings, WinForms SafeEnvSettings, and `.env.example`.
   - Runtime with an **absent setting** now fails closed to OFF. Existing explicit true in a user's `.env` remains respected — changing defaults does **not** overwrite a saved user preference.
   - Settings → Voice → Capri · Smooth Local Long Reply describes the measured regression and the experimental opt-in. No change to existing Supertonic ONNX steps, base speed, voice, or TTS assets.
   - Existing opt-in `true` coalescing remains supported for controlled comparisons, with the full original answer still spoken.

2. **One narrow local dock acknowledgement** (`satou/core/capri_dock_ack_h39ne1f4c.py`):
   - If Capri typed GUI receives a short standalone dock *statement* such as `sedang duduk di dock`, return one varied friendly local acknowledgement.
   - It never claims to see the avatar or know the user's physical location; it does not ask for OS, countries, dock types or private details. No file, screen, window, avatar metadata, personal memory, Groq or Ollama access. No tools.
   - Questions, longer/quoted text, technical dock contexts and slash commands remain on the existing approved route.
   - Correctly exempt this local response from the Groq in-flight marker. Publish the original reply text through the usual GUI and optional TTS path; source reported as `local`.
   - For explicit questions like `kamu sedang apa?`, the existing NE1F.2 authenticated snapshot/pose route remains unchanged.

3. **Evidence-based audio diagnostics**:
   - Extend existing aggregate queue-health logging with `synth_vs_playback=<ratio>x`.
   - This measures pressure of synthesis duration vs playback time for this answer (not a hardware diagnosis).
   - No changes to WAV chunk content, silence trimming, onsets, cancellations, mixer settings, CPU/GPU scheduling or Supertonic IPC.

4. **Privacy**:
   - `database` still triggers the original strict cloud deny policy → local Qwen. No automatic public-question rewrite or Groq grant.
   - Saved local facts, per-fact Groq sharing, gesture, avatar positions and OS tools are not modified. The dock reply is generated locally and never placed into a Groq system prompt.

## Scope of automated QA

- New `tests/test_h39ne1f4c_dock_safe_tts_defaults.py` checks:
  - Dock replies are short, varied and deterministic without OS-location interrogation;
  - No mistaken capture of questions/technical/tool commands/quoted text;
  - A Groq-enabled Capri session delivers a local reply **without calling Groq** or falsely flagging a cloud in-flight request;
  - Privacy deny for generic database wording remains on;
  - No-setting and OFF switch preserve baseline TTS; explicit true still supports old smoothing;
  - Native and Python default agree on OFF and aggregate audio metrics contain no private chat text.
- Legacy NE1F.4B, NE1F.4 conversation, NE1F.3 emotional voice, NE1F.2 avatar and H39 manual-memory cloud-privacy tests are included in the focused CI, plus native .NET build.
- Workflow: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-capri-dock-tts-safety.yml

**CI cannot simulate CPU inference or prove the audible pause is fixed.** An actual local owner profile is required.

## Verified CI checkpoint — 2026-11-29

- Final executable commit: `f3b08770a702a97816fd1756bc5fc17c31ca4d1d`.
- GitHub Actions **SUCCESS**: https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46229688853
- **Windows: 107/107 Python tests PASS** (13 new NE1F.4C, 15 NE1F.4B, 21 NE1F.4, 26 NE1F.2 avatar, 18 NE1F.3 emotional voice, 14 memory/cloud privacy).
- **Ubuntu: 107/107 Python tests PASS**, same suites.
- **Windows .NET 10 native desktop build PASS**.
- The only later commit updates documentation and does not alter code.
- Independent older Natural Voice and Social Dialogue workflows passed on the code preceding the final log-marker-only change (which does not alter routing logic).
- A fixed log `[H39-NE1F4C] typed Capri dock acknowledgement backend=local` makes the local route visible without logging chat text.

These tests prove deterministic logic/permission boundaries and successful desktop compilation. They **do not** prove real ONNX throughput or that a 6-step synthetic voice is acceptable. Keep owner live audio acceptance open.

## Single owner acceptance

Close Capri then update safely, without resetting or deleting `.env`, files or local memory:

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1f4c-dock-response-tts-safety
.\Start-Capri-Full.cmd
```

1. In **Settings → Voice**, set **Capri · Smooth Local Long Reply = false**, Save, restart Capri if previously true. Default changes do not overwrite old settings.
2. Ask `sedang duduk di dock`. Expect a **local** short acknowledgement without asking OS/location or inventing maritime scenery; it need not assert the avatar is actually seated. Observe TTS time for this one short reply.
3. Ask `jelaskan optimasi database PostgreSQL secara rinci`. It should still route `qwen-local-privacy` and give a long technical text without sending it to Groq. Check `synth_vs_playback`, `peak_wait_ms`, `total_wait_ms`, chunk count and first audio (may still be slower than real time).
4. If performance still poor (synth_vs_playback ≥1, audio gaps ≥1s), do **not** re-enable smoothing expecting speed. As a carefully optional A/B, compare `Settings → Voice → Supertonic steps` from **8 to 6** with identical test text and audio speed; smaller step count can compromise voice quality, so restore 8 if degradation is audible. Changes require restart.
5. Do not rerun the full 5,745 historical memory suite; the focused CI protects permission boundaries.

## Release decision

- **Code and synthetic QA**: tracked by CI.
- **Real Windows responsiveness**: acceptance pending.
- **Conclusion from real measurements**: 6 chunks are not enough to prove smoother playback; one must measure cumulative ONNX synthesis throughput relative to audio playback before calling the optimization successful.
