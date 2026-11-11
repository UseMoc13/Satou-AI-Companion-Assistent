# Satou S8.3 — Supertonic 3 local backend (experimental)

Status: **opt-in**, separate ONNX Runtime CPU environment. Keep Piper as the normal/default engine. Source branch based on S8.1 draft PR, so **do not merge out of order**.

## Architecture

```
Voice transcript -> assistant.reply() -> speech_text()
  -> SATOU_TTS_BACKEND selector
  -> supertonic_languages.segment_languages(): id/en/na
  -> supertonic_backend._Worker (persistent subprocess; CPU only)
  -> supertonic_worker.py in the Supertonic Python interpreter
  -> ONNX model + female preset F1-F5
  -> temporary mono PCM16 WAV files -> _assemble_wav() -> pygame playback
  -> future RVC adapter (NOT implemented)
```

The worker is a single, persistent child process. It loads the ONNX model and voice style once for a session and receives JSON commands over stdin. It has no network access and never receives system-control commands. On cancellation/timeout, Satou stops the worker (requiring a fresh load next turn). No WAV or transcript is persisted to Satou memory. The subprocess runs only the local Python specified below; protect this path as executable code and use the official audited Supertonic source.

**Current limitations:** For this opt-in version, the LLM generates its full reply before Supertonic begins synthesis (Piper's live token streaming remains Piper-only). TTS language routing is deterministic and conservative, not a multilingual phoneme-level parser. Audio segments are synthesized sequentially, stitched with a short silence, and played as one WAV. On 4 GB VRAM Supertonic runs CPU to leave GPU capacity for Ollama/RVC. RVC is not connected yet. Do not treat raw TTS generation times as time-to-first-audio.

## Windows setup

Paths shown are examples. Adapt your actual Windows user/folder and use the full paths.

```powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
git fetch origin
git switch feature/s8-3-supertonic-local-backend
# Keep your existing voice environment, do NOT install Supertonic dependencies into it.
```

Supertonic is assumed to be already downloaded and audited at `C:\Users\<user>\Downloads\TTS\Supertonic-Source`. Its own venv `.venv-supertonic` must have `onnxruntime`, `numpy`, `soundfile`, etc. The `assets/onnx` and `assets/voice_styles` folders may stay external, **or be copied into Satou's ignored `models/supertonic3` directory**. Do NOT copy the external Supertonic venv into Satou's `.venv` or commit model files. Keep `SATOU_SUPERTONIC_SOURCE` and `SATOU_SUPERTONIC_PYTHON` pointing to the separate Supertonic-Source runtime.

In Satou's **local untracked** `.env`:

```ini
SATOU_TTS_BACKEND=supertonic
SATOU_SUPERTONIC_PYTHON=C:\Users\<user>\Downloads\TTS\Supertonic-Source\.venv-supertonic\Scripts\python.exe
SATOU_SUPERTONIC_SOURCE=C:\Users\<user>\Downloads\TTS\Supertonic-Source
SATOU_SUPERTONIC_ASSETS=C:\Users\<user>\Downloads\TTS\Supertonic-Source\assets
SATOU_SUPERTONIC_VOICE=F1
SATOU_SUPERTONIC_LANGUAGE=auto
SATOU_SUPERTONIC_STEPS=8
SATOU_SUPERTONIC_SPEED=1.05
SATOU_SUPERTONIC_TIMEOUT=90
```

To keep the model assets next to Satou locally, from the Satou repository root run:

```powershell
$src = "$HOME\Downloads\TTS\Supertonic-Source\assets"
$dest = Join-Path (Get-Location) "models\supertonic3"
New-Item -ItemType Directory -Path $dest -Force | Out-Null
Copy-Item -Path "$src\*" -Destination $dest -Recurse -Force
Test-Path "$dest\onnx\vector_estimator.onnx"
Test-Path "$dest\voice_styles\F1.json"
git status --short --ignored models/supertonic3
```

Then set `SATOU_SUPERTONIC_ASSETS` to the full path of `models\supertonic3`. The existing `.gitignore` ignores `models/`. ONNX and preset JSON should stay on disk but not in commits. Do not move/delete original assets before confirming successful inference. No package reinstallation is necessary.

Never place model weights or private files in Git. To restore the original TTS, set `SATOU_TTS_BACKEND=piper` or `auto`, then restart Satou. If it fails, there is **no silent fallback** to the wrong backend; opt out explicitly. A blank required path, missing ONNX file, or invalid voice causes a clear error.

## Validate without opening microphone / Ollama

```powershell
python -m unittest tests.test_supertonic_languages_s8_3 tests.test_supertonic_backend_s8_3 -v
python -m unittest discover -s tests -v
```

Then run Satou voice as usual, with `SATOU_TTS_BACKEND=supertonic`. Smoke test:
- Indonesian: "Halo, aku Satou. Ada yang bisa kubantu hari ini?"
- English: "Hello! I'm Satou, your personal AI companion."
- Mixed: "Hari ini kita lanjut coding Python, then we can play Hollow Knight."
- Press ESC during synthesis and playback; start another conversation afterward
- Run consecutive turns to check repeated syntheses, listen for transitions, monitor CPU and memory

**Rollback:** switch back to `SATOU_TTS_BACKEND=piper` and restart Satou. The tests and model files are independent of Piper. The worker is not part of PC tool approval or permission handling.

### RVC next phase

Add a separate `VoiceConversionBackend` with a *single explicit output WAV path*, input sample rate check, bounded queue, cancellation support, and no code execution from TTS text. Measure end-to-end latency, and prefer processing a single stitched WAV initially. Do not add RVC until the Supertonic baseline has passed functional tests.

### License

Respect the Supertonic model's terms and any third-party voice/RVC model conditions. Only use speaker/voice models you have rights to use. Avoid shipping the downloaded ONNX weights inside the GitHub repository by default.

## S8.3-C — preloading, progressive playback, and latency profile (experimental)

- With `SATOU_VOICE_WARMUP=true` and `SATOU_TTS_BACKEND=supertonic`, the external ONNX worker is loaded before the microphone loop starts. An external worker is closed on normal voice shutdown.
- `SATOU_SUPERTONIC_PROGRESSIVE=false` is the **default** and retains the original single assembled WAV with 90ms joins.
- `SATOU_SUPERTONIC_PROGRESSIVE=true` plays each language segment once available. The first segment may start before later segments are synthesized, but gaps can occur because playback and next synthesis are sequential.
- The console prints `Supertonic preload`, per-segment `synth`, and `time-to-first-playback`. These numbers exclude prior LLM inference; overall text-to-playback measures must be collected separately.
- This is **not yet** Ollama token streaming and **not yet** pipelined synthesis/playback. Keep the option off if voice joins sound worse.

### Windows validation

```powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
git pull --ff-only
python -m unittest tests.test_supertonic_latency_s8_3c -v
python -m unittest discover -s tests -v
```

Switch `.env` explicitly to `SATOU_SUPERTONIC_PROGRESSIVE=true` and launch voice mode using your usual command. Test two full voice conversations and listen for gaps in mixed-language speech. Compare this against `false` while leaving other settings unchanged. In voice mode, the first `Supertonic preload` is expected before `F9`; the first response should not reload the worker. Model inference latency and full playback time remain separate metrics.

**Do not merge PR #72** until Windows integration confirms startup preload, cancellation, and progressive response stability.

## S8.3-D — Louder speech, playback length, and fully local runtime

The user measured ~1.8 sec ONNX preload, ~2-4 sec inference per full response, and several seconds of **actual speech playback**. These are separate costs: playing a 5-second audio clip lasts approximately 5 seconds even when model inference is instant.

New `SATOU_SUPERTONIC_VOLUME_GAIN` (default `1.0`, permitted `1.0..3.0`) amplifies PCM16 segments but clamps the resulting peak to 95% of full scale. This avoids clipping; it is **not** a compressor/loudness normalizer, so a file with high peaks may not get much louder. Start at 1.5. Gain applies only to Supertonic output; Piper remains unchanged.

`SATOU_SUPERTONIC_SPEED` is the synthesis speed setting already supported by Supertonic, not audio playback resampling. To make spoken replies shorter, audition 1.15 and compare against 1.05 for intelligibility, with `SATOU_SUPERTONIC_STEPS=8` unchanged. Raising speed can alter prosody, and lowering steps (e.g., 6) can affect quality. Do not over-optimize by blindly decreasing steps.

### Place the *entire offline runtime* inside Satou

The assets are already at `models/supertonic3`. **Do not move the old venv** between paths on Windows: rebuild it. The backend only imports the upstream `py/helper.py`, not the entire Git checkout, so copying a small audited runtime component is enough. Preserve the MIT license notice alongside any copied code.

Run from Satou's root **with voice mode stopped**:

```powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
$old = "$HOME\Downloads\TTS\Supertonic-Source"

New-Item -ItemType Directory -Force -Path ".\models\supertonic3\runtime\py" | Out-Null
Copy-Item "$old\py\helper.py" ".\models\supertonic3\runtime\py\helper.py" -Force
Copy-Item "$old\LICENSE" ".\models\supertonic3\runtime\LICENSE" -Force

py -3.12 -m venv .venv-supertonic
.\.venv-supertonic\Scripts\python.exe -m pip install "onnxruntime==1.23.1" "numpy>=1.26" "soundfile>=0.12.1"
.\.venv-supertonic\Scripts\python.exe -m pip check

Test-Path ".\models\supertonic3\runtime\py\helper.py"
Test-Path ".\.venv-supertonic\Scripts\python.exe"
git check-ignore .venv-supertonic/Scripts/python.exe
git check-ignore models/supertonic3/runtime/py/helper.py
```

In local `.env`, replace **only** Supertonic settings with these project-root-relative values; the other Ollama, Whisper, Piper, and permission flags remain unchanged:

```ini
SATOU_TTS_BACKEND=supertonic
SATOU_SUPERTONIC_PYTHON=.venv-supertonic/Scripts/python.exe
SATOU_SUPERTONIC_SOURCE=models/supertonic3/runtime
SATOU_SUPERTONIC_ASSETS=models/supertonic3
SATOU_SUPERTONIC_VOICE=F1
SATOU_SUPERTONIC_LANGUAGE=auto
SATOU_SUPERTONIC_STEPS=8
SATOU_SUPERTONIC_SPEED=1.15
SATOU_SUPERTONIC_TIMEOUT=90
SATOU_SUPERTONIC_PROGRESSIVE=false
SATOU_SUPERTONIC_VOLUME_GAIN=1.5
```

The paths above resolve relative to `satou.settings.ROOT`, **not** the terminal's current working directory. This allows moving the Satou project as a directory, but an isolated venv is machine-specific and must be recreated when moving to a different Windows machine.

**Validation**:
```powershell
python -m unittest tests.test_supertonic_volume_s8_3d -v
python -m unittest discover -s tests -v

@'
from satou.settings import Settings
from satou.voice.supertonic_backend import configuration
print(configuration(Settings()))
'@ | python -

python main.py --voice
```

The expected full test count increases from 663 to 668 (if unchanged otherwise). Never delete the original Downloads runtime until all tests and real audio playback have succeeded twice. After validating you may delete the old directory manually. Files under `models/` and `.venv-supertonic/` are intentionally ignored by Git; downloading and relocating them do not make them part of the GitHub repository.

If the rebuilt environment fails to load, revert the three `SATOU_SUPERTONIC_*PATH` values to known good absolute paths and restore `SATOU_SUPERTONIC_SPEED=1.05`, `SATOU_SUPERTONIC_VOLUME_GAIN=1.0`. No Piper modifications are required.

## S8.3-E — Experimental Ollama token streaming into Supertonic

User validation: runtime moved into Satou, 668/668 tests passed, gain 1.5x confirmed in live voice logs. The longest recorded test synthesized for 9.60 sec before playback and spent 38.31 sec in synthesis + playback. This motivates early playback and overlap rather than just faster sample rate.

**Opt-in:** `SATOU_SUPERTONIC_LIVE_STREAM=true`, with `SATOU_LLM_STREAMING=true`. The default remains **false**. Keep `SATOU_SUPERTONIC_PROGRESSIVE=false` while evaluating the new streaming route (this older option affects only the non-streaming path).

Pipeline: `Assistant.reply_stream` tokens → `SentenceAccumulator` (max `min(280,SATOU_TTS_CHUNK_CHARS)`) → conservative ID/EN language routing → one persistent external ONNX CPU worker → bounded queue (2 WAV files max) → pygame playback. The producer can synthesize the *next* chunk while the previous chunk plays. Worker speech text is cleaned; original token text is retained for the assistant's completed streamed answer, subject to the existing reply-stream lifecycle. Partial cancelled replies are never reported as completed.

Known limitations: extra per-chunk joins can add pauses; languages within a punctuation-free clause can be missed; the first full sentence must arrive before synthesis starts; the streamer is not phoneme-level streaming. This does **not** shorten spoken audio content itself. Existing prompt/response quality and tool-approval paths remain outside the TTS stream.

### Test steps

```powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
git pull --ff-only
python -m unittest tests.test_supertonic_live_s8_3e -v
python -m unittest discover -s tests -v
```

If other tests remain unchanged, expect **674** tests (668 previous + 6 streaming tests).

Then update *only* these local `.env` flags:

```ini
SATOU_TTS_BACKEND=supertonic
SATOU_LLM_STREAMING=true
SATOU_SUPERTONIC_LIVE_STREAM=true
SATOU_SUPERTONIC_PROGRESSIVE=false
SATOU_TTS_CHUNK_CHARS=145
SATOU_SUPERTONIC_VOLUME_GAIN=1.5
SATOU_SUPERTONIC_SPEED=1.15
```

Start voice mode with `python main.py --voice`. Ask for a 3-sentence short answer and a bilingual reply. Log `Ollama-to-Supertonic first audio`, streamed chunk count and total elapsed, and compare against the same questions with live streaming disabled. Test ESC during synthesis and while a chunk is playing, then start another successful turn. This mode is experimental until validated on the actual Windows machine.

**Immediate rollback**: set `SATOU_SUPERTONIC_LIVE_STREAM=false` and restart voice mode. This restores the previously validated non-streaming Supertonic path; Piper remains available as `SATOU_TTS_BACKEND=piper`.

## S8.3-F — Optional short-chunk coalescing and persistent mixer

The user's prior S8.3-E run passed all **674** tests and produced real Supertonic audio. Example: first audio in 3.91s (greeting) and 7.05s (longer Java answer). This update targets avoidable overhead rather than claiming that a 10-second spoken answer can play in less than 10 seconds.

This release adds two **independent, opt-in** settings:

```ini
SATOU_SUPERTONIC_MIN_CHUNK_CHARS=35
SATOU_SUPERTONIC_REUSE_AUDIO_DEVICE=true
```

- `MIN_CHUNK_CHARS=35`: holds very short completed clauses until more text arrives or the stream ends, reducing one-word WAV fragments. It may **increase** first-sound latency for short greetings while reducing synthesis calls and awkward tiny pauses. `0` disables coalescing.
- `REUSE_AUDIO_DEVICE=true`: initializes the `pygame` mixer once for the streaming response, and unloads WAVs while keeping the mixer alive. The mixer is released after the response, even on an exception. Only activate if no other concurrent audio session is using the same mixer.
- Neither flag changes Ollama content, Whisper, Piper, ONNX steps, accent selection, or the existing typed approval boundary.
- The audio output remains sequential (one WAV played at a time), with the next WAV synthesized concurrently by the CPU worker. Fully gapless sample-accurate crossfades and RVC are outside this stage.
- Defaults are `0` and `false` to retain the validated S8.3-E behavior.

### Validate Windows

Stop voice mode before pulling changes.

```powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
git pull --ff-only
python -m unittest tests.test_supertonic_audio_s8_3f tests.test_persona_multilingual_s8_3f -v
python -m unittest discover -s tests -v
```

Expected if unchanged: **684 total tests** (674 prior + seven audio tests + three persona tests). Then use the two new `.env` flags above, keeping `SATOU_SUPERTONIC_LIVE_STREAM=true` and existing source/venv paths. Run `python main.py --voice`.

Audition one short greeting, three-sentence Indonesian explanation, bilingual sentence, and interrupted speech (ESC). Compare first-audio times, synthesis/chunk counts, intelligibility, and audible gaps against the same prompts with `MIN_CHUNK_CHARS=0` and `REUSE_AUDIO_DEVICE=false`.

To roll back audio tuning without reverting any code:

```ini
SATOU_SUPERTONIC_MIN_CHUNK_CHARS=0
SATOU_SUPERTONIC_REUSE_AUDIO_DEVICE=false
```

If a microphone or another prompt tries to use pygame mixer during synthesis, keep device reuse disabled until serialized audio ownership is introduced. PR #72 remains a draft until verified on Windows.

### Explicit language request regression

The S8.3-E live transcript revealed a genuine LLM prompt issue: after `Can you speak English right now?`, the Qwen model replied it could only use Indonesian. The core persona default has now been clarified: Indonesian is the *default*, but explicit English or requested ID/EN mixing is allowed. This changes prompt behavior across voice and text, **not** Supertonic routing weights. The new tests verify prompt wording, not actual LLM compliance.

After tests, say `Can you answer in English for this conversation?` and `Jelaskan satu manfaat Python dalam Indonesia, then say it in English.`. Check both the **text** and TTS language labels. If the model still refuses, record full prompt and model settings separately; do not hardcode a fabricated English response at the TTS layer.

## S8.3-G — Stabilization after S8.3-F Windows test

Observations from the actual Windows run:
- 10 targeted S8.3-F tests passed, but full suite had **683/684 pass; one fail** in `tests/test_transcript_correction.py`, which required the legacy short-greeting language instruction. The persona now retains the legacy sentence while still allowing explicit English and bilingual requests.
- English request successfully yielded `lang=en` speech chunks. A bilingual response switched from `lang=id` to `lang=en`.
- A longer bilingual request reached the Ollama streaming token cap and raised `StreamProviderError`. This is a model output budget issue, **not a Supertonic ONNX inference failure**. An incomplete generated turn is not committed to Satou's history; some earlier chunks may already have been played.
- New `voice_bilingual_guidance` applies only to explicitly requested Indonesian + English voice replies and asks for a concise, completed bilingual answer unless details were explicitly requested. It does **not** silently truncate, fabricate missing endings, or increase user token limits.

### Windows validation and voice token budget

```powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
git pull --ff-only
python -m unittest tests.test_transcript_correction tests.test_voice_bilingual_budget_s8_3g tests.test_persona_multilingual_s8_3f -v
python -m unittest discover -s tests -v
```

Expected: **688 tests** (684 previous + four new tests), with no failures, assuming no additional test changes.

For the longer bilingual speech experiment only, consider changing local `.env`:

```ini
SATOU_VOICE_MAX_TOKENS=384
SATOU_SUPERTONIC_MIN_CHUNK_CHARS=35
SATOU_SUPERTONIC_REUSE_AUDIO_DEVICE=true
```

`SATOU_VOICE_MAX_TOKENS` affects *voice streaming* Ollama responses, not the Supertonic model and not ordinary text chat `SATOU_MAX_TOKENS`. Increasing the cap allows longer answers but can increase generation and actual playback time; this is **not a speed optimization**. Start with 384 rather than a very high limit. Test once with and once without the change; restart voice mode for settings to load.

Ask `Jelaskan Python dalam bahasa Indonesia, then explain it in English, masing-masing satu kalimat.`, then a longer explicit detailed request. Confirm complete sentences, no `StreamProviderError`, accent switches, cancellation still works, and no unapproved PC tool operation occurs. If the detailed request still hits the limit, ask for a shorter reply or raise the cap deliberately and retest.

Do not merge PR #72 before all unit tests and real streaming voice tests pass. Piper remains the fallback via `SATOU_TTS_BACKEND=piper`.

## S8.3-H — Audio word-boundary preservation & AFK reload investigation

Windows observation: 690/690 tests passed. English + Indonesian bilingual response used `lang=id` then `lang=en`; a request after the user's AFK returned a very slow Ollama first token (16.90 sec) while Supertonic preload took 1.74 sec at initial startup. This is consistent with the LLM having to reload after `SATOU_OLLAMA_KEEP_ALIVE` expires (default `30m`), **not evidence that Supertonic unloaded**. To check, run `ollama ps` before and after idle. With sufficient headroom, try `SATOU_OLLAMA_KEEP_ALIVE=1h`; avoid indefinite retention without monitoring GPU memory, particularly on 4 GB VRAM.

A separate audio issue reported by the user is *sometimes a clipped first or last spoken syllable*. The present pygame live player loads/starts/stops/unloads a separate WAV for every TTS chunk. The new optional `SATOU_SUPERTONIC_LEAD_PAD_MS` and `SATOU_SUPERTONIC_TAIL_PAD_MS` prepend/append exact digital silence **without trimming, resampling, or modifying synthesized samples**. They are disabled by default so existing behavior is unchanged.

Try locally:

```ini
SATOU_SUPERTONIC_LEAD_PAD_MS=60
SATOU_SUPERTONIC_TAIL_PAD_MS=120
SATOU_SUPERTONIC_REUSE_AUDIO_DEVICE=true
SATOU_OLLAMA_KEEP_ALIVE=1h
```

Use `SATOU_SUPERTONIC_MIN_CHUNK_CHARS=35` initially, keeping other TTS settings unchanged. The padding adds about 180ms between adjacent chunks and may make some transitions feel slower; compare 60/120 against 0/0 and reduce if pauses become distracting. It cannot restore a phoneme that the ONNX model never synthesized. If clipping persists, export raw pre-padding WAVs for a short *private, local* A/B diagnostic or disable live streaming temporarily to compare synthesized content. Avoid uploading speech files with personal content.

Unit test commands:

```powershell
git pull --ff-only
python -m unittest tests.test_supertonic_edges_s8_3h -v
python -m unittest discover -s tests -v
```

Expected total **694** if only four tests are newly added (690 previously). Test a short opening word, a sentence with a quiet final consonant, two language chunks, ESC interruption, and one turn after 30+ minutes idle. If ESC is pressed during speech, cutting audio is expected and must take priority over any padding.

The existing Piper path and voice model weights are unchanged. PR #72 remains in draft until this experiment has been verified on the target Windows machine.

## S8.3-H hotfix — PCM padding clicks and 2 test failures (2026-11-11)

The Windows run after enabling 60/120ms padding reported 2 failures: expected 4,560 samples but got 17,520; expected 3,840 but got 14,640. **Confirmed root cause:** the original padding helper wrote the four ASCII bytes `\\x00` repeatedly instead of a single zero byte. That added nonzero wave data (audible ticks/crackles) and multiplied the padding size by four. The code now uses `bytes(count)` for actual digital silence; the original TTS samples and WAV header are preserved. A fifth targeted test guards against recurrence.

```powershell
git pull --ff-only
python -m unittest tests.test_supertonic_edges_s8_3h -v
python -m unittest discover -s tests -v
```

Expect **695 total** tests (690 previous + five new), provided all other tests unchanged. Do not treat test success as an acoustic quality guarantee. For voice audition, use *less* padding first: `SATOU_SUPERTONIC_LEAD_PAD_MS=20`, `SATOU_SUPERTONIC_TAIL_PAD_MS=40`. This reduces the audible pause from 180ms to 60ms per chunk. Compare against both zero padding and 60/120. Restart `python main.py --voice` after editing .env. At each phrase boundary, listen for a click and any truncated onset/offset; check long code-related speech such as the user's Python/JavaScript comparison with curly braces. Do not attempt RVC until audio quality is clean.

A short silence at `{ }` may instead come from literal symbol pronunciation or chunking and is distinct from the binary-padding bug. If it persists after the fix, compare non-streaming mode against live mode (change only `SATOU_SUPERTONIC_LIVE_STREAM=false`) to determine whether it is a streaming boundary or Supertonic synthesis behaviour.

## S8.3-I — Natural spoken code symbols and inter-chunk wait diagnostics

Windows confirmation of S8.3-H: five targeted PCM tests pass and **695/695** full tests pass. Full streaming voice works, but first audio for longer replies is still 8.50–8.86 seconds. The user also reported awkward silence when Supertonic says literal coding punctuation like \`{}\`. The log cannot establish the audible click status without the listener's confirmation.

S8.3-I adds an **opt-in, Supertonic-live-only** speech normalization setting:

\`\`\`ini
SATOU_SUPERTONIC_SPEAK_CODE_SYMBOLS=true
\`\`\`

When enabled, only isolated brace pairs (\`{}\`, \`{ }\`) and bracket pairs (\`[]\`, \`[ ]\`) are spoken as words: "kurung kurawal buka dan tutup" / "kurung siku buka dan tutup" for Indonesian-accent chunks, and "opening and closing curly braces" / "opening and closing square brackets" for English-accent chunks. Actual source code (e.g. dictionaries containing keys, index operations, unmatched braces) stays unchanged. Importantly, **the visible answer and memory history still keep the LLM's original symbols**; only the synthesized phrase is normalized. Default **false** preserves validated behavior.

When \`SATOU_PROFILE=true\`, live audio logs now report **inter-chunk queue wait** in milliseconds, measured from the previous \`play_audio\` return to the beginning of the next \`play_audio\` invocation. It does **not** include the leading or trailing silence already within WAV files. A large wait suggests synthesis/queue starvation, not the silence-padding bug. This is not sample-accurate or a measurement of all acoustic gaps.

### Local tests

\`\`\`powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
git pull --ff-only
python -m unittest tests.test_supertonic_speech_s8_3i -v
python -m unittest discover -s tests -v
\`\`\`

Expect 8 new tests, or **703** total if the previous 695 remain unchanged. These are isolated unit tests; they do not run the ONNX voice model.

Then update only the local \`.env\` parameter, leaving S8.3-H settings unchanged:

\`\`\`ini
SATOU_SUPERTONIC_SPEAK_CODE_SYMBOLS=true
SATOU_PROFILE=true
\`\`\`

Run \`python main.py --voice\`. Compare \`Apa perbedaan sintaks Python dan JavaScript? Jelaskan kurung kurawal.\` and \`Explain what curly braces {} mean in JavaScript, in English.\` with the setting enabled and disabled. Observe whether the audio actually reads symbols smoothly, and compare recorded queue-wait timings. A \`0ms\` queue wait does **not** prove sound is gapless: any WAV padding is counted inside playback and playback devices can have their own latency.

Keep \`SATOU_SUPERTONIC_LEAD_PAD_MS=20\` and \`SATOU_SUPERTONIC_TAIL_PAD_MS=40\` initially, only after confirming these values feel natural. For very noticeable pauses, compare against 0/0 **without changing other variables**. This stage does not implement crossfade or modify ONNX. ESC should continue to cancel immediately, regardless of normalization.

PR #72 remains draft until acoustic A/B checks pass. Do not start RVC before voice clipping/clicks have been ruled out.


## S8.3-J — Near-end pauses: inspect WAV silence, opt-in conservative trim

Latest Windows result: **703/703 unit tests passed**. User hears an occasional pause with only a few words left. The profile shows inter-chunk **queue wait** of 0ms in most joins, 4ms in one, and 94ms in one, across 2–5 audio chunks per turn. Therefore large pauses are **not established to be queue starvation**. Speech onset is still 8–10.5s for longer replies. Alternative explanations include acoustic silence embedded in the model's WAVs, stop/start of separate pygame WAV tracks, and short leftover synthesis chunks.

New diagnostic in \`satou.voice.supertonic_silence\`:
- \`wav_edge_metrics(path)\` reads local mono PCM16 audio and returns duration, leading and trailing near-silence in **milliseconds** (threshold approx -46 dBFS, inspected up to 700ms per side).
- With \`SATOU_PROFILE=true\`, the live Supertonic stream prints one \`Supertonic raw WAV N:\` line per chunk, before gain and before configured lead/tail padding. No audio or spoken transcript is saved by these measurements.
- \`SATOU_SUPERTONIC_TRIM_EDGE_SILENCE_MS=0\` is the default and performs **no trimming**.
- To compare, \`SATOU_SUPERTONIC_TRIM_EDGE_SILENCE_MS=80\` removes only raw edge near-silence beyond an 80ms guard, at most **400ms per edge**. It never edits audio interior, and does not apply to Piper or non-streaming Supertonic. All-silent WAVs are not trimmed. The user-configured \`LEAD_PAD_MS\` and \`TAIL_PAD_MS\` are appended **after** trimming, preserving their safety role.

### Targeted Windows tests

\`\`\`powershell
cd "$HOME\Desktop\Satou-AI-Companion-Assistent"
git pull --ff-only
python -m unittest tests.test_supertonic_silence_s8_3j -v
python -m unittest discover -s tests -v
\`\`\`

Expected **710 total tests** (703 previous + 7 new tests), assuming no other changes. This is a code-level target, not confirmation of acoustic behavior.

First run A/B with \`SATOU_SUPERTONIC_TRIM_EDGE_SILENCE_MS=0\` and \`SATOU_PROFILE=true\`. Keep the current volume, speed, mixer and 20/40ms padding constant. Ask:
- \`Jelaskan dua perbedaan Python dan Java, singkat saja.\`
- \`Apa manfaat PostgreSQL untuk aplikasi Python?\`

Inspect the \`Supertonic raw WAV\` lines and \`Supertonic inter-chunk queue wait\`. Only enable \`SATOU_SUPERTONIC_TRIM_EDGE_SILENCE_MS=80\` in a second run. If audible speech gets cut or clicking occurs, switch back to **0 immediately**. Do not raise the trim aggressively. An internal or punctuation-driven pause within a WAV is not fixed by this option; avoid trying to solve it by deleting interior samples. When reporting findings, share the profile numbers and subjective listening outcome, not private voice audio.

Future options if long near-final pauses persist despite low edge silence: improve streaming phrase segmentation to avoid orphan final chunks and/or refactor pygame playback with a prebuffered output queue. Neither is implemented here, and no performance gain should be claimed until tested.

PR #72 remains draft; no RVC yet.
