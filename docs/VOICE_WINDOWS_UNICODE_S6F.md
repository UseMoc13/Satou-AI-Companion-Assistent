# Satou S6f.0 — Windows Unicode output hardening

## Findings from the S6e multi-utterance Windows run

The user recorded 14 visible microphone transcripts (15 STT timing events),
9 confirmations, and only 6 successful completed `live_response` timings.
Some were cancelled or re-recorded intentionally. Other turns had errors:

- `Voice error: 'charmap' codec can't encode character ...` occurred
  after answer playback when printing Unicode (including emoji);
  one unsupported transcription in Thai also triggered the same kind of error
- Short `Jelaskan 3 manfaat Python` response lasted 36.04s
  despite a modest 13.77s generation time
- Some Whisper `auto` language tags were `jw`, `th`, and `ms`,
  including low detection scores; do not treat detection scores as WER
- RequestsDependencyWarning persisted but recording continued

## Scope of this hotfix

The recorder starts child Python with `PYTHONIOENCODING=utf-8:backslashreplace`.
This corrects the Windows **pipe** encoding: writing an emoji or non-Latin
transcription must not make Satou raise a cp1252 charmap error.

The recorder itself decodes UTF-8 and writes the **full-fidelity UTF-8**
private log. When its own screen stdout cannot encode some characters, it
shows Python Unicode escape sequences instead of terminating the child.

The change is scoped to launching Satou through
`python -m scripts.record_voice_profile`. Direct `python main.py --voice`
is unchanged. There is no auto-replacement of STT text, no new language
classification, no forced switch of existing Whisper defaults, and no
new web/cloud call.

## Windows verification

```powershell
git fetch origin
git switch feature/voice-encoding-hardening-s6f
git pull origin feature/voice-encoding-hardening-s6f

python -m unittest tests.test_voice_profile_recorder_s6e -v
python -m unittest discover -s tests -v

python -m scripts.record_voice_profile --output .\voice-local-test-5.log
```

With `SATOU_VOICE_REVIEW_ALL=true`, test a short answer where Satou
might use an emoji, a technical prompt involving non-ASCII vocabulary,
F7 typed correction, and F8 approval. Do not force or fabricate an
emoji. Check that Satou prints the response and returns to idle,
without `Voice error: charmap`. Then:

```powershell
python -m scripts.analyze_voice_profile --input .\voice-local-test-5.log
```

The raw log includes private speech/answers and should not be posted
unchanged. Share only the aggregate summary (and anonymized error
messages, if any).

## Next steps

Once encoding is confirmed, S6f.1 should extend the **labeled**
Indonesian/English/mixed STT benchmark. Do not pick a different default
STT language or model based solely on 14 noisy samples: some turns
were interrupted, misrecognized, or switched language, and many have
no verified reference transcript. S6f.2 may then optimize spoken-answer
length and compare Piper audio duration separately from synthesis
speed. Future avatar/subtitle editor remains deferred.
