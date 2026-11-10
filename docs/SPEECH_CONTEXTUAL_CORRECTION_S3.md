# Satou v6 S3 — Contextual Speech Correction (confirmation-only)

This milestone builds on S2 (`feature/stt-personal-vocabulary-v1`).
The current implementation is intentionally **conservative**: no arbitrary
fuzzy autocorrect, no hidden LLM rewrite, and no automatic learning yet.

## How it works
1. faster-whisper transcribes audio; its existing bounded S2 hotwords remain active.
2. `transcript_correction.normalize_transcript()` keeps its existing exact rules.
3. If enabled, `contextual_corrector.propose_correction()` looks up explicit
   `suggested_aliases` and `confirmed_aliases` from the vocabulary JSON.
4. Seeded aliases require one of their configured context words, e.g.
   "Aku main ark night" -> **proposal** "Aku main Arknights".
5. Only **one unique alias occurring once** is proposed. Conflicting or
   repeated aliases never trigger a guess.
6. The UI prints the *original* and the *proposed* text. F8 accepts the
   **proposed** text, F9 rerecords, ESC discards. Neither text is sent
   to the LLM before F8. The proposed text is passed to the existing
   confirmation/processing pathway once and is not proposed again.
7. The system does not save any correction history or modify the JSON.

### Important
If an utterance does not match a configured alias, this S3 step makes
no change and the existing voice/low-confidence confirmation applies.
This step does not implement general phonetic matching, training,
or an LLM correction service. Those options require a separate benchmark
and an explicit safety evaluation.

## Configuration
```dotenv
SATOU_STT_VOCAB_ENABLED=true
SATOU_STT_CONTEXTUAL_CORRECTION=true
SATOU_VOICE_CONFIRMATION=true
```
To disable S3 without disabling S2, set
`SATOU_STT_CONTEXTUAL_CORRECTION=false` and restart the app.
If `SATOU_VOICE_CONFIRMATION=false`, candidate corrections are never
applied (they cannot bypass user confirmation).

## Test
```powershell
git fetch origin
git switch feature/stt-contextual-correction-s3
git pull origin feature/stt-contextual-correction-s3
python -m unittest tests.test_contextual_speech_correction -v
python -m unittest discover -s tests -v
python main.py --voice
```

Example tests:
- "Aku main ark night" -> should ask about Arknights; F8 accepts.
- "Aku main hollow night" -> should ask about Hollow Knight.
- "It's a hollow night outside" -> should **not** suggest a game.
- "Aku main Arknights" -> unchanged.
- Press F9 or ESC during a proposed correction -> original and proposed
  text must not reach the LLM.

This PR has not been evaluated for real microphone WER/CER until the user
runs the audio tests. It also does not fix the separate F7 text-edit issue.
