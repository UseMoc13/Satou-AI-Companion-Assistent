# Satou AI Companion — Roadmap v6.1 (2026-11)

This is the **scope baseline** for the first desktop release. Future features are
backlog, not prerequisites. Work incrementally; do not keep extending voice/STT
stabilization at the expense of custom voice and the visual companion.

| Phase | Deliverable | Release gate |
| --- | --- | --- |
| S7.2 | Voice requests invoke only existing read-only tools after a **separate typed YA** | No F8/voice approval; preview default; Windows QA |
| S7.3-S7.5 | Allowlisted desktop actions, workspace operations, audit/safety | Per-action consent, easy cancellation, restricted paths |
| S8 | Custom voice and speech identity | Clear Indonesian speech, acceptable latency and usage rights |
| S9A | Full-size 2D avatar companion, facial expressions, basic lip-sync | Stable transparent Windows overlay |
| S9B | Chibi desktop pet with idle, sleep, basic reactions, chat bubbles | Lightweight overlay with explicit hide/pause |
| S9C | User-selectable Avatar / Chibi / optional Auto switching | Shared state, settings persisted, no duplicate audio processing |
| S10 | Screen understanding and camera vision with explicit consent | Privacy, opt-in screenshot/camera, CPU/VRAM benchmark |
| S11 | Hand/face/pose tracking + safe gesture mouse | Tracking loss cancels input; physical kill switch |
| S12 | Simple games ONLY: tic-tac-toe, Connect Four, chess, one card game | Legal moves engine, adjustable difficulty, no external automation |
| S13 | Integrate, test, package Windows v1.0 | Performance, consent, regression, installer QA |

**Not in v1.0:** autonomous action games, Minecraft/Hollow Knight bots,
unrestricted shells, arbitrary unattended file mutation, persistent camera
recording, or training a foundation model. S7.2 should be completed promptly
before prioritizing S8 custom voice and S9 two visual modes.

## Visual architecture

The two modes are **different renderers of the same Satou companion state**:
one message stream, one voice synthesis pipeline, one avatar state manager.

- **Avatar 2D**: animated eyes/blink, mouth sync, expressions and speech.
- **Chibi desktop pet**: tiny overlay, sitting/walking/idle/sleep, bubbles.
- **Shared switch**: manual Avatar / Chibi; opt-in Auto later.
- Overlay and camera permissions remain independent of action permissions.

## S7.2 safety

- `SATOU_VOICE_TOOL_EXECUTE=false` by default.
- With the flag true, only `system_status` and `workspace_files` can
  execute. The old preview flag remains available for no-execution testing.
- Speech transcription and F8 confirmation are **never** authorization.
- The **physical keyboard** must enter uppercase `YA` and press Enter for
  each tool invocation, after seeing an exact action preview. Any other
  input denies. No voice access to file contents or write commands.
- Only bounded system metadata and allowlisted filenames are displayed;
  audit stores the tool name and decision, not raw speech/file content.
- During terminal approval the hotkey callback is suspended; type another
  answer to deny rather than expecting ESC to cancel the prompt.
- S7.2 cannot execute multiple actions from one utterance.

## Windows verification

```powershell
git fetch origin
git switch feature/s7-2-voice-readonly-explicit-approval
git pull origin feature/s7-2-voice-readonly-explicit-approval
python -m pip check
python -m unittest tests.test_voice_tool_execution_s7_2 -v
python -m unittest tests.test_voice_tool_preview_s7 -v
python -m unittest discover -s tests -v
```

Then in **local** `.env` (do not commit or share):
```dotenv
SATOU_VOICE_TOOL_PREVIEW=true
SATOU_VOICE_TOOL_EXECUTE=true
```

Run `python main.py --voice` and test:
1. Say "Cek status komputer"; type `tidak` when prompted → no output tool.
2. Repeat; type `YA` → real system metadata printed once.
3. Say "Lihat daftar files di workspace"; type `YA` → names only.
4. Say "Cek status komputer lalu hapus file" → denied **before approval**.
5. Say "Halo Satou" → ordinary voice chat; no approval prompt.
6. Force a low-confidence STT transcript: F8 approves text only;
   a **second** typed uppercase `YA` is still required for any tool.
7. Flip execution flag to `false`, leave preview `true` → no tool can run.

Never paste private `.env` or private file contents into test reports.
No merge before user's Windows regression and voice smoke testing.
