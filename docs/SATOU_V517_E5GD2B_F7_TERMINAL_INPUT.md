# Satou v5.17-E5g-d2b — F7 Windows Console Input Reliability

**Draft bugfix stacked on E5g-d2 PR #48; default flags unchanged.**

## Owner-reported observation (2026-11-09)

Actual PowerShell voice log:

- Earlier in the same run, F7 succeeded: `Koreksi > Apakah kamu tahu seri game BlazBlue?`, then `Kamu (confirmed) > ...` and the assistant responded.
- Later, both `Apakah motel game zeler?` and `Apa kamu tahu game zeler?` activated F7 and printed `Koreksi >` but did not show entered characters; log then printed `Transkripsi dibatalkan; tidak dikirim ke AI.`
- This is **not evidence that F7 never worked** or that the model rejected typed text. It confirms the edit state was entered and the ESC/cancel path was taken without an observed typed submission.
- Root cause **not conclusively established from log alone**. Code inspection identified a genuine architectural mismatch: `pynput` recognizes F7 globally, but `msvcrt.kbhit/getwch` only receives local Windows console input (which can be unfocused). The console was not observed during the failure; it may be a focus issue. A separate input starvation risk existed because the old event loop polled console characters only on `queue.Empty`.

## Changes

- Keep the local-only `msvcrt` character reader. Do **not** turn on global character collection, record microphone text, use clipboard access or add a new GUI/window dependency.
- After F7, visibly remind the user: **click/focus the PowerShell/terminal window running Satou**, then type and press Enter. The keyboard hook can see F7 even when the terminal is not focused.
- If **no characters have arrived in 5 seconds**, show one local reminder and reprint `Koreksi >`. This warning is only a prompt, **not** a timeout: the pending transcript is still held, and F9/ESC remain available. No continual spam; once input is received, do not warn.
- The voice event loop now calls `_poll_typed_correction` after every handled event **as well as after 100ms queue timeouts**. This prevents queued unrelated events from starving the local console text reader.
- When ESC cancels a pending transcript or F7 edit, the existing cancellation output now includes `(ESC diterima)`. It does **not** imply the key originated from a particular window; `pynput` observes ESC globally.
- No changes to existing `SATOU_VOICE_TYPED_CORRECTION_ENABLED` or `SATOU_VOICE_REVIEW_ALL` defaults, STT hints, Whisper/TTS, LLM routing, SQLite, memory, files, cloud or PC control.

## Focused tests

New `tests/test_v517_e5gd2b_f7_console_reliability.py`: **9** mocked/offline tests. Test Windows console focus reminders, one-time behavior, preservation of pending text, opt-out, valid text forwarding under continuously queued events, ESC cancellation, and no character reads outside explicitly active F7 mode.

Owner Windows commands:

```powershell
git fetch origin
git switch --track origin/feature/v5-17-e5gd2b-f7-console-input-reliability
python -m unittest discover -s tests -p "test_v517_e5gd2b_f7_console_reliability.py" -v
python -m unittest discover -s tests -p "test_v517_e5gd0_typed_transcript_review.py" -v
python -m unittest discover -s tests -v
```

Expected **9 focused + 23 earlier F7 tests** and approximately **1,713 full-suite tests** (six Windows symlink skips). These numbers are acceptance targets, NOT completed Windows results.

## Windows manual smoke (after focused tests pass)

```powershell
$env:SATOU_VOICE_CONFIRMATION="true"
$env:SATOU_VOICE_TYPED_CORRECTION_ENABLED="true"
$env:SATOU_VOICE_SPOKEN_CONFIRMATION="false"
$env:SATOU_VOICE_REVIEW_ALL="true"  # only for a short deliberate F7 smoke
python main.py --voice
```

With the PowerShell tab/window visible, say a harmless question into F9, then press F9 again. A confirmation should appear. Press F7. **Click the terminal window itself once**, type a harmless replacement, press Enter. You should see `Kamu (confirmed) > ...` and the model should only receive the corrected text. Test a second F7 correction in the *same session* (the owner observed a first successful F7 but later failures). ESC should cancel only when deliberately pressed.

**Focus troubleshooting:** If you press F7 while another app is focused, the global shortcut may activate Satou's edit mode but letters go to that app, not Satou. The one-time reminder should appear in the terminal after about five seconds without input. Clicking the terminal then typing should work. If pressing Alt+Tab to the terminal fixes it, report this as a focus issue; if keys still fail even when the terminal is visibly active, report whether it is classic PowerShell, Windows Terminal, or VS Code's integrated terminal. The code does not claim to detect which foreground window has focus.

Once done with the smoke, set `SATOU_VOICE_REVIEW_ALL=false` again to avoid confirming every everyday utterance.

## Safety/limits

- F7 typed corrections remain **one turn only**, never automatically persisted as a verified speech alias. No new credential/audio/key log.
- ESC still aborts; F9 still re-records; F8 still accepts only before the F7 editor starts.
- Limited to local Windows console, not a general text input field for arbitrary background windows. This fix improves polling and communication, but **cannot force keyboard focus to a terminal that does not have it**.
- Keep the stacked PR Draft until real Windows acceptance proves the intermittent issue is resolved. If focus remains troublesome, consider a **separately opt-in local text dialog** with explicit user approval rather than capturing global typed characters.