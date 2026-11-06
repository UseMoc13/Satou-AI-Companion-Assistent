# Satou Voice v4.3 — Spoken Confirmation (Piper)

The user verified **114/114 tests passed** on Windows for v4.2.1 and
confirmed F8 accept, F9 retry, ESC discard and Ollama/Piper streaming in
live microphone sessions.

## New behavior

If Whisper returns a suspicious transcription, Satou:
1. Displays the captured transcript and F8/F9/ESC choices in the console.
2. Plays a **short, interruptible confirmation prompt** through the current
   offline Piper backend (or the existing configured TTS backend).
3. Waits for **F8** to accept the displayed transcript, **F9** to re-record,
   or **ESC** to discard it.

Confirmation speech is generated on a separate worker, with an independent
cancellation flag. The prompt does **not** query Qwen, enter the conversation
history, or execute any PC tools. F8/F9/ESC cancel the pending prompt first.

The full transcript remains visible on screen. For long transcripts, spoken
confirmation uses a shortened preview to avoid a very long voice prompt.

## Windows update

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py --voice
```

The six additional offline tests bring the expected total to **120 tests**,
pending Windows validation.

## .env settings

```dotenv
SATOU_VOICE_CONFIRMATION=true
SATOU_VOICE_SPOKEN_CONFIRMATION=true
SATOU_VOICE_CONFIRM_LOGPROB=-0.85
```

To disable just the spoken prompt but keep text confirmation and key controls:

```dotenv
SATOU_VOICE_SPOKEN_CONFIRMATION=false
```

To reproduce confirmation more often for manual testing, temporarily use
`SATOU_VOICE_CONFIRM_LOGPROB=-0.20`, then restore `-0.85`.

## Suggested manual tests

- Say "Halo Satou": normal voice response, no confirmation prompt.
- Speak an intentionally unclear or odd phrase: console shows confirmation
  and Satou says it aloud. Do not use unsafe PC commands in testing.
- Press ESC while the prompt is speaking: it stops, transcript is discarded.
- Trigger again; press F9 during the prompt: prompt stops and a new recording
  begins. Press F9 again to submit the new recording.
- Trigger again; press F8: prompt stops, confirmed text is processed exactly
  once, with normal Ollama streaming.

## Limitations

- Piper ONNX inference already underway may finish in the background even
  after F8/F9/ESC; the canceled WAV is not supposed to be played.
- The prompt is a standalone playback task, not a second LLM conversation.
- Whisper logprob is an imperfect signal. Incorrect transcriptions can still
  be marked high-confidence; valid technical phrases may trigger confirmation.
- **No voice approval or tool execution** is enabled. Physical F8 only
  authorizes forwarding the transcript to chat, not PC actions.
