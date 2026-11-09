# Satou v5.17-E5g-d0 — Typed Transcript Review

**2026-11-09 | Stacked Draft after E5g-b | Default OFF | Offline/local only**

## Rationale

The owner finds Piper 0.80–0.90 comfortable and now prioritizes STT
accuracy, particularly Indonesian-accented technical names.
Real observations include Whisper transcribing intended "JavaScript"
as "Java Scrape"/"Jafa Script" and "Hollow Knight" as "hold of night".
Mean Whisper log-probability is **not** a calibrated probability of
lexical or entity correctness. Because some wrong transcripts pass
the existing -0.85 confidence threshold, an opt-in review of EVERY
voice utterance is useful for high-confidence-but-wrong cases.

The owner specifically requested **a typed correction option when
Satou asks for confirmation**. This is the first narrow step towards
a *Verified Personal Speech Lexicon*. It does NOT implement learning,
persistent aliases or dynamic STT hints.

## Controls / configuration

Both new flags are **false by default**:

\`\`\`dotenv
SATOU_VOICE_CONFIRMATION=true
SATOU_VOICE_TYPED_CORRECTION_ENABLED=false
SATOU_VOICE_REVIEW_ALL=false
\`\`\`

When only \`SATOU_VOICE_TYPED_CORRECTION_ENABLED=true\`, the existing
low-confidence/heuristic confirmation displays F7 as an additional
option:

\`\`\`text
Kamu (mic) > Apa perbedaan Jafa dan Jafa Script?
[Satou] Aku menangkap: "Apa perbedaan Jafa dan Jafa Script?".
Apakah benar? Tekan F8 untuk mengonfirmasi, F9 untuk merekam ulang,
F7 untuk mengetik koreksi, atau ESC untuk membatalkan.

[F7]
Koreksi > Apa perbedaan Java dan JavaScript?
[Enter]
[Satou] Koreksi ketikan diterima hanya untuk giliran ini;
        tidak otomatis disimpan ke kamus.
Kamu (confirmed) > Apa perbedaan Java dan JavaScript?
\`\`\`

This example is illustrative; actual word wrap/console typing differs.
The single-line text entered is **the user's authoritative text for
this one user-initiated voice request**. It is not sent to Whisper
again or reinterpreted by the limited STT typo-correction rules.

F8 confirms the original STT transcript. F9 discards the pending
voice result and records again. ESC discards the pending input and
returns to idle. Ctrl+C exits voice mode. F8 is deliberately ignored
during active F7 typing to prevent accidental acceptance of the old
uncorrected transcript.

If \`SATOU_VOICE_REVIEW_ALL=true\` **and**
\`SATOU_VOICE_CONFIRMATION=true\`, Satou asks for confirmation
after **every** transcription, even one with a high logprob. This
allows correction of "Java Scrape" cases that would otherwise be
immediately forwarded. Review-all adds **user interaction latency**
rather than an extra STT/LLM computation; leave OFF for everyday
hands-free operation.

\`SATOU_VOICE_TYPED_CORRECTION_ENABLED=true\` does not itself cause
confirmation every time. Neither flag activates a speech lexicon,
persistent storage, or external network.

## Input/security boundaries

- Input is accepted only from the active **Windows console** using
  non-blocking \`msvcrt.kbhit()/getwch()\` on the **existing** 100ms
  VoiceEngine event loop; **no global character capture**. Global
  \`pynput\` still tracks only the existing F8/F9/ESC plus F7.
- Typed edit mode is entered only after a **user-initiated** voice
  transcript is held for confirmation. No input prompt in idle,
  recording, speaking or unrelated command sessions.
- Maximum **500 characters**, exactly one line. Empty input,
  multiline/control characters and Unicode bidi formatting controls
  are refused. Backspace supported; Windows extended function-key
  scan codes ignored.
- A temporary buffer exists only in RAM. ESC, F9, Ctrl+C/exit and
  successful submission clear it and the held transcript. Stale
  worker \`done\` events cannot erase active typed review.
- No automatic vocabulary save, no knowledge DB/SQLite writes,
  no transcript file creation, no cloud transfer. The normal
  assistant's **existing** conversational memory/history behavior
  can still apply **after** user submission, as for any regular
  voice question. Do not claim all private history is disabled.
- The typed transcript is forwarded as **user text** to the existing
  reply pipeline, not interpreted by the VoiceEngine as a terminal
  shell command or slash CLI command.
- Typed characters are intentionally echoed on the owner's local
  terminal while entering them. Treat shared terminal screenshots
  and copied logs as potentially sensitive.
- If a usable Windows console is not available, return to the
  existing F8/F9/ESC confirmation without running a fallback
  background \`input()\` thread or stealing global key presses.

## Tests

New focused offline tests: **23** (based on last committed test file).
They validate Unicode/controls, length limit, Enter/backspace/ESC,
default-off gating, no accidental LLM calls during editing,
single-delivery of user-corrected text, no automatic typo rewrites,
stale-worker event handling, pending transcript clearing,
review-all high-confidence intercept, and simulated Windows console
input. No real mic, audio, LLM, model download or cloud is required.

Owner Windows commands:

\`\`\`powershell
git fetch origin
git switch --track origin/feature/v5-17-e5gd0-typed-transcript-review
python -m unittest discover -s tests -p "test_v517_e5gd0_typed_transcript_review.py" -v
python -m unittest discover -s tests -v
\`\`\`

Previous E5g-b baseline was **1636 total tests (6 skipped)**,
so the expected new total is **1659** (same expected 6 skips).
**Not yet confirmed on Windows**.

Optional smoke after tests pass (no permanent .env edits):

\`\`\`powershell
$env:SATOU_VOICE_CONFIRMATION="true"
$env:SATOU_VOICE_TYPED_CORRECTION_ENABLED="true"
$env:SATOU_VOICE_REVIEW_ALL="true"
$env:SATOU_PIPER_SPEED="0.85"
python main.py --voice
\`\`\`

Ask a non-sensitive technical question in voice. Even if Whisper
returns a confident transcript, Satou should wait for review.
Press F7, type the exact intended question, Enter to submit.
Repeat and test F8 confirm, F9 retry, ESC cancel (including
during active typing), then set review-all OFF and check the
original fast path. The opt-in is not recommended as daily
default until the owner chooses the interaction trade-off.

Rollback: set both new flags to "false" or remove temporary
PowerShell environment overrides. Original F8/F9/ESC behavior
and Whisper decoding remain as before.

## Next stage: verified vocabulary, separate opt-in

When E5g-e Personal Speech Lexicon is implemented, a *typed*
correction may become **candidate evidence** for a suggested alias
but must **NOT** automatically become persistent vocabulary.
After user reviews the exact \`heard => corrected\` pair, require
an additional explicit **Save** action, show the proposed context,
detect ambiguous aliases, support deletion, and never elevate
model guesses or Whisper output into verified personal vocabulary.
No premature SQLite write or learned bias belongs in E5g-d0.
