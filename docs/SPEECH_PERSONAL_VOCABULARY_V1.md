# Satou Speech Intelligence S2 — Personal Vocabulary v1

The starter dataset in `data/vocabulary/custom_vocabulary.json` contains **591 starter entries**
spanning AI/model terminology, languages and IDEs, databases, CRM medical-device workflows,
university/research, games, game characters, Windows apps and general activities. These
are suggestions for vocabulary recognition, **not verified personal facts**.

## Runtime integration

`satou/voice/engine.py` reads the JSON catalog when it transcribes and passes
only a small `pinned_hotwords` allowlist to faster-whisper. Limits: at most
16 terms and 320 characters. The full set of 591 terms is **not** passed to
Whisper in every turn, because too much bias can harm ordinary transcription.
The existing `SATOU_STT_PROMPT` is retained. Set `SATOU_STT_VOCAB_ENABLED=false` in `.env` to disable the hotword hints without altering any code; restart Satou for environment changes.

`suggested_aliases` contains a few **unverified** likely mishearings.
`alias_candidates()` can identify candidate replacements but **does not
rewrite user speech** and is not automatically wired into the LLM input.
No vocabulary entry is treated as a confirmed personal preference just because
it appears in the starter catalog. A subsequent S3/S4 phase can add a confirmation
screen and explicit promotion to `confirmed_aliases`.

## Edit the starter catalog

Open `data/vocabulary/custom_vocabulary.json` (UTF-8). Add terms to
the appropriate list within `groups`. Only terms that also occur in
`pinned_hotwords` become active Whisper hints. Put a few high-priority
names in `pinned_hotwords`, not hundreds. Restarting Satou is optional
for JSON edits because the current engine reloads the file for each STT request.

Example:
```json
"pinned_hotwords": ["Satou", "Ollama", "Hollow Knight", "Arknights"]
```
Preserve valid JSON and do not add sensitive names or addresses to a shared repo.
Keep private personal vocabulary in a local, ignored overlay in a future version.

## Quick test (Windows PowerShell)

```powershell
python -m unittest tests.test_personal_vocabulary -v
python -m unittest discover -s tests -v
python main.py --voice
```

Try these spoken examples:

1. Satou, jelaskan apa itu Arknights.
2. Tolong buka Visual Studio Code untuk proyek Laravel.
3. Aku lagi main Hollow Knight Silksong.
4. Coba lihat query PostgreSQL dan migration Laravel.
5. Cari referensi Hyperledger Caliper untuk penelitian.

Compare raw transcriptions with previous results. Successful unit tests
validate the catalog integration and safety rules, **not real-world WER/CER**.
A labeled audio benchmark is still needed for S1.

## Rollback

Remove the `hotwords=hotwords or None` argument and the two-line import/load
from `satou/voice/engine.py` to disable this integration; existing manual
`SATOU_STT_PROMPT` behavior remains available.
