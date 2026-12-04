# Satou v6 — S6c Terminal-Only F7 Correction

## Decision (2026-11-10)

User preference: **F7 edits in the existing PowerShell/terminal only**.
No Tkinter popup, separate GUI, or desktop subtitle overlay in this stage.
Defer subtitle and interactive correction controls to the future **visual
avatar/model milestone** (backlog item; no visual implementation now).

The user reported `Tcl_AsyncDelete: async handler deleted by the wrong
thread` after using the S6c GUI. The terminal implementation avoids
Tkinter entirely. The last Windows regression before changing the test
suite was **576/576 passing**; new terminal-specific tests still need
to be run on Windows.

## Controls

```dotenv
SATOU_VOICE_CONFIRMATION=true
SATOU_VOICE_REVIEW_ALL=true
```

Review-all is optional and off by default. When enabled, all nonempty
transcripts wait for confirmation; without it, only uncertain
transcripts get the F7 option.

1. Speak with F9, then wait for the confirmation prompt in PowerShell.
2. Press **F7** once.
3. Click the **PowerShell terminal** if it is not focused, type the
   **complete corrected sentence** at `Koreksi >`, then press Enter.
4. Verify that Satou prints `Teks siap`.
5. Press **F8** to send the reviewed sentence to the AI. **F9** rerecords
   it; **ESC** cancels the pending transcript.

Blank input or Ctrl+Z then Enter (EOF) cancels the edit and keeps the
previous transcript. For safety, `/...` typed into the editor is
handled as ordinary transcribed text, not as a terminal command. Editing
never learns aliases automatically.

**Important limitation:** plain terminal `input()` temporarily blocks
the voice event loop while waiting for Enter. F8/F9/ESC hotkeys are
ignored while typing; do not press hotkeys in the middle of a correction.
Use **Ctrl+C** to exit voice mode if editing must be abandoned
immediately. This is intentionally a temporary console-only workflow;
a future subtitle/visual UI can own its own event loop.

## Test

```powershell
git switch feature/voice-f7-editor-s6c
git pull origin feature/voice-f7-editor-s6c
python -m unittest tests.test_voice_f7_editor_s6c -v
python -m unittest discover -s tests -v
python main.py --voice
```

Check typed correction, Enter without typing, F8 acceptance, ESC cancel,
and F7 while Satou is speaking (should not open the editor).

## S6d experiment — shorter spoken confirmation

In the latest microphone log, reading the confirmation prompt alone took
approximately 8–11 seconds. To reduce repeated voice overhead, an **opt-in**
compact prompt speaks only the control keys; the full transcript stays
visible in PowerShell for review.

```dotenv
SATOU_VOICE_SPOKEN_CONFIRMATION=true
SATOU_VOICE_COMPACT_CONFIRMATION=true
```

With this setting, Piper says a short reminder equivalent to
"Check the transcript in the terminal; F8 continue, F7 edit, F9 redo,
Escape cancel." The spoken prompt **does not repeat the captured text**,
which can help privacy when speakers are nearby. Existing F8/F9/ESC
behavior is unchanged. The mode remains disabled by default pending
real-world timing tests. To eliminate spoken confirmation entirely,
set `SATOU_VOICE_SPOKEN_CONFIRMATION=false`.

This does not change the length of Satou's eventual answer; it only
optimizes the extra confirmation prompt. The shorter prompt still
contains four controls and may take several seconds to speak.

## Future visual-model backlog (not implemented)

- Real-time subtitles for user speech and Satou's spoken answer
- Inline correction interaction over the avatar/subtitle surface
- Focus-safe keyboard and mouse interactions
- Synchronization of subtitles, speech chunks, and avatar animation
- Preserve existing consent/confirmation and explicit vocabulary learning

## Rollback

To avoid reviewing every sentence, set
`SATOU_VOICE_REVIEW_ALL=false`. F7 remains available for uncertain
transcripts.
