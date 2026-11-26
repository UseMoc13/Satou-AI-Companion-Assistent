# S15 C6.12 — Persistent local cache for Capri confirmation templates

**Branch:** `feature/s15-c6-12-review-tts-template-cache`  
**Base:** C6.11 hover/dock z-order fix  
**Status:** committed; native Windows tests, real Supertonic playback and GUI QA pending.

## Current number of spoken confirmation variations

From `satou/voice/confirmation_style.py`: three review reasons and three personality tracks.

| Reason | Capri playful | Formal | Neutral |
| --- | ---: | ---: | ---: |
| Empty / unheard speech | 3 | 2 | 2 |
| Vocabulary correction proposed | 3 | 2 | 2 |
| Uncertain transcription | 4 | 2 | 2 |
| **Per-track total** | **10** | **6** | **6** |

There are **22 distinct literal templates** across all tracks, but only **10 or 6 eligible at one time** depending on configured personality. Index selection uses `sequence % len(options)`, i.e. deterministic rotation, **not random sampling**.

## Problem

C6.10 restored Supertonic speech for the natural question displayed in the Capri bubble, but every prompt was resynthesized. The synthesized audio included the often-variable user Whisper transcript, so saving a whole prompt could create permanent personally identifying transcripts on disk and would rarely produce cache hits.

## Caching contract

- Cache **only fixed local personality review phrase** in raw mono PCM16 WAV. `tts.speak(..., review_template=True)` explicitly opts in for this particular phrase, after using the same existing `speech_text` cleaner. All normal LLM replies and transcript TTS use the default `review_template=False`, with **no persistent cache**.
- Managed Capri review worker now invokes the fixed phrase first through the existing TTS/Voice Studio playback pipeline. When Whisper has a short printable transcription, it speaks a separate **uncached, per-session** `Aku dengar: ...` line. Longer speech refers to the full text displayed in bubble; no partial transcript is spoken.
- On first use, the template is synthesized through the **existing local Supertonic worker** and an atomically copied WAV saved in `%LOCALAPPDATA%\Satou\capri-review-tts-v1\` on Windows. On subsequent use with the same voice generation parameters, a validated cached WAV is played directly via the existing `styled_player` and `_play_file`. Cache misses synthesize normally.
- SHA256 filename keyed by text, voice, language, generation steps, speed, gain, assets path and cache schema. Text is not written into filenames or separate index. Voice Studio processing stays dynamic **after** WAV caching, so changing those effects does not require permanent re-render.
- Maximum **32 cached WAVs**; best-effort oldest-file pruning, never touches files of other types. Files with invalid PCM WAV headers are regenerated. Cancelled/incomplete synthesis is not persisted; playback remains interruptible.
- If `SATOU_SUPERTONIC_PROGRESSIVE=true`, the existing progressive audio path takes precedence and this cache is not used. Other TTS backends continue unchanged.
- Cache storage is optional: directory IO failures are ignored, and normal synthesis/playback still works. Delete the cache directory at any time; it regenerates on demand. No user microphone recordings, AI messages, private transcriptions, memories or files are stored in the review audio cache.

## Protected compatibility

Four small Night City buttons remain **Bicara Lagi, Ketik Ulang, Benar, Batal**. The natural question remains in the accepted Capri bubble; correction still uses the existing right-click Quick Input; post-confirmation Capri response still uses the normal bubble. Voice F7/F8/F9/ESC/cancel and approval gates stay unchanged. No change to Mic manual default, avatar hover/dock z-order, Settings, model/provider (`gemma3:4b` remains active until S16 migration), Groq privacy guard or tools.

## Owner Windows validation

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-12-review-tts-template-cache

python -m unittest discover -s tests -p "test_s15_c6_12_review_audio_cache.py" -v
python -m unittest discover -s tests -p "test_s15_c6_10_capri_spoken_review.py" -v
python -m unittest discover -s tests -p "test_s15_c6_8_voice_confirmation_popup.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

- Trigger the same unclear-transcript category twice in Capri. First utterance should generate/cache its chosen phrase; when the same template cycles again, playback should start without another Supertonic synthesis for the fixed part. **Total speech time still includes playing the recorded WAV and optional fresh uncached transcription.**
- Repeat with a different transcription. No private text should be in cache filenames or cached phrase contents.
- Try changing voice/preset speed and restart; different raw-generation settings should get a new entry. Voice Studio DSP still applies on each playback.
- Select **Batal**, **Bicara Lagi**, **Ketik Ulang**, and **Benar** while Capri is speaking; cancellation must prevent any subsequent transcription line and keep the transcript unapproved until confirmed.
- Check C6.11 hover/dock z-order behavior and accepted bubble/Quick Input positioning.
- When `SATOU_VOICE_SPOKEN_CONFIRMATION=false`, there is no review audio, regardless of cache.
- If cache directory is removed, subsequent reviews resynthesize normally. Never touch untracked owner files or their `.env` backups.

**Caution:** no native Windows .NET/Python run or actual Supertonic playback has been performed by this remote GitHub edit. Do not mark C6.12 accepted until owner QA evidence.
