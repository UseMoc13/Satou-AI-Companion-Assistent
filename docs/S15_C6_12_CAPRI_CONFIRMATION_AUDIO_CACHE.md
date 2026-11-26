# S15 C6.12 — Capri confirmation audio cache and expanded natural prompts

**Branch:** `feature/s15-c6-12-capri-confirmation-audio-cache`  
**Base:** `feature/s15-c6-11-hover-dock-zorder-voice-actions`  
**Status:** code/test implementation committed; **native Windows Python regression, real Supertonic playback, desktop build/smoke and QA pending**.

## Owner request

Reduce repeated Capri confirmation TTS latency by saving the standard confirmation prompts and replaying stored audio, while retaining personality-dependent dialogue, an unchanged bubble, four compact Night City actions and the previously accepted voice workflow. Do **not** cache the user's private Whisper transcript as persistent audio.

## Implemented

- Default playful Capri now offers **29 different natural confirmation templates**, grouped into **13 uncertain / 8 empty / 8 correction**. Templates rotate using the existing review sequence; formal and neutral personality branches remain separate, preserving user customization.
- `satou/voice/confirmation_cache.py`: splits local spoken confirmation into its **fixed/personality-selected template** and a **dynamic per-request segment**. Fixed template is eligible for persistent cache; dynamic Whisper words or the long-transcript instruction are synthesized only for the current request. The bubble still displays the entire original message + recognized words.
- `satou/voice/audio_cache_store.py`: validates mono PCM16 WAV, bounded length/size, rejects damaged/symlink files, and uses atomic same-directory write. If storage is inaccessible or the file is damaged, synthesis/playback falls back to the existing local path. Cancelled synthesis does not persist partial audio.
- `satou/voice/tts.py`: optional keyword-only `cache_path` applies only to local Supertonic. A valid cache HIT calls the same cancellable file player directly; a MISS synthesizes with the existing Supertonic worker, applies existing Voice Studio styling, saves the final styled WAV, then plays. No cache args are used in ordinary reply TTS or non-Supertonic backends.
- `satou/voice/supertonic_backend.py`: allows the cache-only caller to force a complete merged WAV even with progressive playback enabled; avoids caching only a single multilingual segment.
- `satou/voice/engine.py`: managed Capri confirmation TTS uses the cached static phrase plus uncached dynamic segment. Confirmation phase remains CONFIRMING; no LLM inference, cloud request or tool execution is introduced. All four actions and F7/F8/F9/ESC still stop playback through the existing cancellation event.
- Cache directory: **`workspace/audio_cache/confirmation/capri/`**, already excluded from Git by `workspace/`. Filenames are SHA-256 configuration fingerprints; plaintext transcripts, filenames and identity are never used as file names. Cache changes automatically when the chosen fixed phrase, Supertonic voice, synthesis knobs or Voice Studio preset changes. No cache generation at startup: cold cache is filled **on first use**.

## Scope and performance expectations

The first occurrence of a particular template/configuration is a cache MISS and still takes a normal synthesis; later repetitions reuse the final local WAV and should start playback substantially earlier. Playback duration does not change. Short transcribed words are still voiced once from ephemeral TTS and can add delay *after* the cached phrase. It is intentional that a 500-character transcript is never persisted as a reusable audio file. Audio on/off setting `SATOU_VOICE_SPOKEN_CONFIRMATION` remains authoritative. Existing model routing stays legacy Gemma until separate S16 migration acceptance.

## Tests added or adjusted

- `tests/test_s15_c6_12_confirmation_audio_cache.py`: key/preset invalidation, 29 default variations and non-repetition, static/private split, cancel-before-dynamic, first MISS followed by HIT, corrupted WAV regeneration, cancelled write safety.
- `tests/test_s15_c6_10_capri_spoken_review.py`: existing spoken confirmation assertion updated to expect the exact same audible semantic content in two sequential parts rather than one synthesis call.

## Owner Windows validation

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-12-capri-confirmation-audio-cache

python -m unittest discover -s tests -p "test_s15_c6_12_confirmation_audio_cache.py" -v
python -m unittest discover -s tests -p "test_s15_c6_10_capri_spoken_review.py" -v
python -m unittest discover -s tests -p "test_s15_c6_8_voice_confirmation_popup.py" -v
python -m unittest discover -s tests -p "test_s16_a1_dual_mode_readiness.py" -v

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

In `profile=true` runtime output, check `[Profile] Capri confirmation audio cache: MISS` the first time and `HIT` on repetition of that **same phrase with unchanged voice settings**. Since phrases rotate, the same one reappears only after a full cycle in that review category; a temporary offline test with a known fixed phrase is easier than waiting for the entire cycle.

Acceptance:
1. Natural text still appears in existing Capri bubble, with matching local Supertonic voice and no terminal F-key narration. Four Night City buttons unchanged.
2. First phrase takes normal synthesis; repeated same phrase plays from local WAV without re-running ONNX inference or Voice Studio effects. Confirm no audible pitch/style change between MISS and HIT.
3. Confirm short Whisper transcript is spoken *after* cached phrase but **never** written as a persistent audio file, and long transcript stays in the bubble.
4. While audio is playing choose Bicara Lagi, Ketik Ulang, Benar, Batal, ESC or F9; review audio stops and next recording/response is not blocked.
5. Change Capri Supertonic voice or Voice Studio effect; check new fingerprint/MISS and new audio while previous cache remains unused.
6. Simulate readonly or corrupted cache: no crash, ordinary local Supertonic playback still works.
7. Ensure C6.11 avatar hover/dock z-order and confirmation positions work; C6.9 foreground needs separate visual sign-off.

**Important privacy note:** audio-cache files live in the ignored user workspace. They must not be added to Git. Do not run cleanup commands on unrelated user-created/untracked files. To clear ONLY this specific cache, close the app and delete its `workspace/audio_cache/confirmation/capri` subdirectory after checking path.

**QA boundary:** No live Windows speaker/GPU/CPU inference, visual QA, .NET build or Python test execution has been performed from this GitHub-only edit session. Commit is not acceptance. Return to C6.11 branch to roll back this change, preserving local `.env` and untracked files.
