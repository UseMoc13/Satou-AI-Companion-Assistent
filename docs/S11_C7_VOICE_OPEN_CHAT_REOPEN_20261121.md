# S11-C7 — Voice open timing and chat reopen behavior

Settings > Chat:
- Voice open: recording (on F9), answer (on first speaking phase of an accepted microphone Q/A; if no playback, successful final at idle), manual (right click).
- If the panel is already open, all modes update in place. Automatic opening does not activate/focus the window. Confirmation prompts and typed answers do not trigger delayed voice opening.
- F9 starts a fresh visual draft, shows only recording status and shortcuts, retains previous history. Confirmed question replaces draft. Cancel/empty recording leaves an empty page with arrows back to old chat.
- Reopen keep: same page, history, draft. Reopen blank: empty page accessible via arrows, Show All retains old turns. Reopen clear: remove GUI history and draft only, not AI memory. Applies on X or user close; an outstanding typed result still releases the input slot and does not recreate a removed page. Closing during F9 suppresses auto-reopen for that turn.
- Preferences stored in existing local visual JSON. Old auto-open checkbox files migrate through legacy defaults. No change to speech, model, tool permission or memory paths.

## Manual verification
- Try each voice-open mode with hidden and already-visible chat; F9 recording, cancel, retry, F7/F8 if prompted, normal response, ESC. Typed TTS never reopens a hidden window.
- For each reopen mode send two questions, close and reopen, use arrows and Show All. Blank returns via right arrow; clear has no history. Repeat closing before answer and during voice playback; no surprise reopen or stuck input.
- Restart and verify settings persist. Test Fixed/Adaptive dimensions and old settings retained.
