# Satou v6 S6c — F7 keyboard transcript editor

S6b.2 local Windows regression: 565/565 tests passed. The spoken
three-item short list now has all requested items, but playback remains
~24–27 seconds; detailed speech reached ~75 seconds. These are duration
measurements, not evidence of Piper synthesis failure.

S6c targets a different reliability gap: editing incorrect Whisper
words before they reach the AI. The voice terminal itself is NOT a
reliable text entry field while the keyboard hotkey listener is active.
F7 opens an independent focused Tkinter dialog instead of reading
`input()` from the same terminal.

## S6c.1 hotfix — editor can no longer block hotkey processing

The user's Windows run completed 574/574 tests, but pressing F7 around
the end of spoken confirmation left Satou apparently stuck. The previous
implementation opened a Tk `wait_window` modal **on the same thread**
as Satou's event queue. While the window was open, F8/F9/ESC events
could not be handled, which looked like a hang if the GUI was behind
another window.

F7 now starts a cancellable GUI **worker** and returns to the voice
event loop immediately. Pressing F7 while Satou is speaking/processing
prints a diagnostic and does not open an editor. While the editor is
open F8 and F9 cannot submit a stale transcript. ESC cancels the
transcript and signals the editor to close; any old result is ignored.
F7 also stops an active spoken confirmation prompt before showing the
editor. The GUI is still a desktop window, not terminal stdin.

If Windows still shows no window after F7, check the taskbar/Alt+Tab
for "Satou — Koreksi Transkrip (F7)". ESC should recover; as a last
resort use Ctrl+C in Satou's terminal.

## Usage and configuration

```dotenv
SATOU_VOICE_CONFIRMATION=true
SATOU_VOICE_REVIEW_ALL=true
```

`SATOU_VOICE_REVIEW_ALL=false` remains the default for the existing
fast path. With true, *every nonempty* voice transcript enters the
confirmation phase (even if Whisper confidence is high) so you can
edit it. This adds a required approval for each voice utterance, so it
is recommended only for validation and users who prefer manual review.

When Satou displays a transcript:

- **F7**: opens a focused desktop text editor. Type freely, click
  **Simpan koreksi** (or Ctrl+Enter), then return to Satou
- **F8**: only now sends the pending corrected transcript to the assistant
- **F9**: discards the pending transcript and records again
- **ESC**: cancels the pending transcript, never sends to AI

Canceling or closing the editor keeps the prior pending text. A
manually edited transcript does **not** automatically train vocabulary
aliases: automatic alias learning only applies to explicitly approved
contextual proposals, and a changed F7 edit clears that proposal.
Corrected text is not persisted separately by the editor.

Tkinter must be installed in the Windows Python interpreter; the editor
shows a warning and leaves the original pending text intact if GUI
initialization fails. Avoid changing keyboard focus while opening the
dialog. The app can still be interrupted using its existing hotkeys
after you close the modal dialog.

## Test

```powershell
git fetch origin
git switch feature/voice-f7-editor-s6c
git pull origin feature/voice-f7-editor-s6c
python -m unittest tests.test_voice_f7_editor_s6c -v
python -m unittest discover -s tests -v
python main.py --voice
```

Say `Jelaskan tiga manfaat Python secara detail`, check that you
see the confirmation stage even when detection confidence is high,
press **F7**, replace `mankuat` with `manfaat` if necessary, save,
and then press **F8**. Confirm the `Kamu (confirmed)` line contains
the edited phrase. Repeat with editor Cancel, F9 and ESC.

### Rollback

Set `SATOU_VOICE_REVIEW_ALL=false` and restart voice mode to restore
automatic handling of high-confidence utterances. F7 is only active
while Satou is waiting for confirmation.

### Known limits

This is a desktop keyboard UI only, not a speech self-correction model,
an STT quality improvement, or a faster TTS backend. The GUI must have
window focus for typing. No F7 editor is offered on an already-dispatched
high-confidence utterance if review-all is disabled.
