# C5.3 — Capri Supertonic Inference-Step A/B (Owner-Opt-In)

Date: 2026-11-29 (Asia/Jakarta)  
Base: \`feature/c5-2-voice-latency-benchmark\`  
Branch: \`feature/c5-3-capri-supertonic-step-ab\`  
**Status: candidate; owner native Windows QA, WAV listening and comparable voice timing pending. No automatic performance claims.**

## C5.2 owner acceptance checkpoint

Owner Windows log \`Pasted text(20261129-145057).txt\` confirmed:
- **31/31 C5.2 privacy-sensitive timing/parser tests PASS**, plus **371 previous voice/gesture/memory/companion regression tests PASS**.
- Combined **402 PASS, 1 Windows symlink permission SKIP, 0 FAIL**.
- Headless desktop smoke **1007 checks, 0 failures**; WinForms build passed with existing nonblocking \`CS0649\` warning.
- Both full QA markers \`[C5.2] ... regressions PASS\` and \`[C5.1] ... PASS\` appeared.
- Owner's \`Start-Transcript\` file contained only **2 exact stream footers** and Clipboard A/B script received no matching profile lines, so capture should not be treated as complete. Earlier owner-pasted \`Pasted text(20261129-144034).txt\` contained seven completed streams that were successfully filtered in conversation (sanitized numeric-only report and profile TXT were provided, **not committed to GitHub**).
- Seven real owner observations: **16/16 chunks played**, **zero ≥1s underruns**, max inter-chunk wait **310ms**, median first-synthesis **3144ms**, first DSP **1147ms**, first-playback callback **4440ms**. p90 first playback **4670ms**. Descriptive only: no causal optimization conclusion from these samples.

**Reason for C5.3:** The first chunk's synthesis contributes a large portion of the first-playback interval, but the prior seven turns do not tell us whether a lower ONNX inference-step count preserves Capri's natural voice or reduces actual user-perceived response latency. Existing native DSP already uses vectorized NumPy and avoids unnecessary clipping; changing resampling algorithms or edge silence would introduce extra voice-identity risk. Test the configurable Supertonic step count with **controlled, reversible, manual A/B** first.

## Implementation

### 1. Opt-in, Capri-only step policy

\`satou/settings.py\` and \`.env.example\` expose:

\`\`\`dotenv
SATOU_SUPERTONIC_STEPS=8
# OFF by default. Valid values: off, 7, 6.
SATOU_CAPRI_SUPERTONIC_STEP_EXPERIMENT=off
\`\`\`

\`satou/voice/supertonic_step_experiment_c53.py\` is a pure selector; \`satou/voice/supertonic_backend.py\` uses it **when submitting a request to the already-existing local Supertonic worker**:
- **OFF (default):** existing \`supertonic_steps\` is unchanged (normally 8); no resampling, pitch/tempo, audio text, voice identity or effect changes.
- **7 or 6:** only Capri with **baseline = 8** sends the selected ONNX diffusion/inference step count for its next Supertonic synthesis request.
- Satou stays on its normal baseline even when Capri's experimental setting is enabled. Invalid experiment values are rejected instead of guessing. When the baseline has been manually changed away from 8, a simultaneous experiment is rejected to prevent an unexpected voice override.
- The existing worker is still preloaded and uses the owner's current voice/style configuration, language and speed; the policy changes **only the numerical step argument** for Capri's worker request.
- Profile diagnostic: \`[Profile] C5.3 Capri Supertonic inference steps: 8/7/6\`. It contains no text or private user content and is ignored by the numeric C5.2 analyzer.
- **Lower steps can change articulation, timbre or speech clarity.** No assertion of equal audio quality or guaranteed faster synthesis is made.

### 2. Local fixed-phrase WAV A/B generator

\`satou/voice/supertonic_ab_experiment_c53.py\` is an optional owner command, not an automatic background action:
- Uses **one fixed, non-personal Indonesian sentence** (\`Halo, aku Capri. Senang bisa mengobrol denganmu hari ini.\`) for every experiment. It **does not read chat history, memory files, microphone audio, screenshots, API keys or other private prompts**.
- Reuses the same local Supertonic **CPU ONNX process**, voice identity (including a selected Voice Studio base voice override), speed and model. It preloads the worker **before measuring synthesis**, alternates 8-step and candidate runs and computes descriptive per-variant median synthesis time.
- Saves exactly **two RAW ONNX WAV samples** for human audition (\`baseline-8.wav\` and \`candidate-7.wav\` or \`candidate-6.wav\`). Additional repeat WAVs are created in transient directories and removed. Output is constrained under the Git-ignored \`benchmarks/c5-3-local/<run-id>/\` folder; refuses existing run IDs or unsafe identifiers. **No automatic playback**, no automatic setting changes, no upload and no audio model evaluation.
- Output is a **numeric-only JSON timing report** to stdout; neither the fixed phrase nor any local paths are printed.
- This comparison **does not include the Voice Studio post-synthesis DSP**, edge padding or sound-device latency, and **cannot prove real-world perceived speed or quality**. It isolates the ONNX synthesis step count.

### 3. Offline checks and regressions

\`tests/test_c5_3_supertonic_step_ab.py\` adds **22 synthetic tests** for:
- default OFF, explicit 7/6, Satou isolation and custom baseline safety;
- invalid/unknown inputs; effective ONNX worker IPC step request;
- profile not logging speech text; deterministic alternating A/B order;
- WAV bounds and two-file output; no overwrites, unsafe paths, disabled mode not rewritten;
- model warmup/synthesis failure safety and worker cleanup;
- selected Voice Studio base voice identity; stdout excludes text, model paths and secrets.

\`scripts/c5_3_supertonic_ab_qa.ps1\` chains the 22 new tests, Python syntax, then all **402 prior C5.2/C5.1/gesture/memory/chat tests** and WinForms headless smoke. **Target: 424 PASS, at most 1 SKIP, 1007 desktop smoke checks**. These are **QA targets, not achieved C5.3 results**. C5.3 has not yet been tested on the owner's Windows machine.

## Run QA first (offline; no ONNX model is loaded)

\`\`\`powershell
git fetch origin feature/c5-3-capri-supertonic-step-ab
git switch --track origin/feature/c5-3-capri-supertonic-step-ab
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c5_3_supertonic_ab_qa.ps1
\`\`\`

## Optional real A/B evaluation (only after QA PASS)

**Close the running Capri session first** to avoid multiple ONNX workers competing for CPU. When using this command, the owner explicitly consents to generating **two local public-phrase WAV samples** under a new ignored folder. The test uses the existing configured Supertonic ONNX assets and requires valid \`SATOU_SUPERTONIC_PYTHON/SOURCE/ASSETS\`.

\`\`\`powershell
# Preferred conservative first experiment: 8 steps vs 7 steps.
python -m satou.voice.supertonic_ab_experiment_c53 --run-id c53_trial7_a --candidate 7 --repeats 3

# Listen manually (opens the owner-controlled WAV viewer).
start .\benchmarks\c5-3-local\c53_trial7_a\baseline-8.wav
start .\benchmarks\c5-3-local\c53_trial7_a\candidate-7.wav
\`\`\`

If the 7-step WAV has audible missing consonants, strained timbre, clipped syllables or unusual cadence: **do not enable it**. A 6-step experiment is available for comparison, but it is **not recommended before 7-step voice quality has been accepted**.

Only after owner auditory acceptance, optionally test normal Capri dialogue with this reversible \`.env\` choice:

\`\`\`dotenv
SATOU_SUPERTONIC_STEPS=8
SATOU_CAPRI_SUPERTONIC_STEP_EXPERIMENT=7
\`\`\`

Then restart \`Start-Capri-Full.cmd\`, collect 5–10 comparable complete answers and analyze with the same **C5.2 numeric-only** benchmark, keeping chat contents local. Compare p50 first-synthesis, DSP, first-playback callback and underruns against the baseline, but **do not claim improvement solely because timing changed** (phrase length, CPU background load and provider routing also matter).

**Rollback:**

\`\`\`dotenv
SATOU_CAPRI_SUPERTONIC_STEP_EXPERIMENT=off
\`\`\`

Restart Capri. This restores the owner's normal \`SATOU_SUPERTONIC_STEPS\` and preserves all other settings. Do not edit the original Supertonic ONNX models or preset files.

## Protected invariants

- No modification to GUI avatar/dock Always on Top, bubble expiry, gesture F12, Mic/ESC cancellation, keyboard control or any Windows API input injection.
- No modification to Groq/Qwen provider, model prompts, external web search, memory review/consent or direct online telemetry.
- No modifications to Supertonic edge silence/trim (still **0 ms**), volume, voice identity, PCM resampler, post-processing DSP, playback mixer or spoken answer text.
- No automatic comparison, no worker side effects until the owner explicitly launches the A/B CLI or enables the opt-in flag. A/B WAVs and benchmark outputs stay in ignored local directories.
- The formal accept/reject decision remains **owner quality audition + comparable timing evidence**. A B-test WAV created successfully does not mean a lower-step voice is good enough to use daily.

## After C5.3

If the owner accepts 7-step quality and repeated comparable tests show a stable improvement, document a recommended optional preset (still default OFF). If the voice sounds worse or timing doesn't improve, retain 8 steps and stop this experiment.

**C6 — Capri Companion Intelligence** (natural conversation without repetitive agreement/questions), then **C7 — integrated stability/privacy and gesture/voice recovery**. No merge or release tag until owner QA acceptance.
