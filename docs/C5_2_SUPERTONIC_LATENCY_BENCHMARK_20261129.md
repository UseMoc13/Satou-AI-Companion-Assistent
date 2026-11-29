# C5.2 — Local Supertonic Multi-Turn Latency Benchmark

Date: 2026-11-29 (Asia/Jakarta)  
Base: `feature/c5-1-supertonic-playback-responsiveness`  
Branch: `feature/c5-2-voice-latency-benchmark`  
**Status: C5.2 candidate. Windows QA and owner benchmark acceptance pending.**

## Verified prior C5.1 checkpoint

Owner supplied `Pasted text(20261129-135209).txt` showing all **56 focused Supertonic/voice tests PASS** and **315 C4.3/gesture/memory/chat regressions PASS**, with **one Windows symlink test skipped for insufficient privilege**. Headless desktop smoke **1007 checks, zero failures**. Final C5.1 QA marker appeared; WinForms build and Capri desktop startup succeeded. Existing `CS0649` field warning and Python `RequestsDependencyWarning` remain nonfatal.

The owner captured three real Supertonic profile sessions:

| Turn | First phrase | First synth | WAV ready | Playback callback | Chunks | Total elapsed |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 227 ms | 1439 ms | 2.20 s | 2.20 s | 1/1 | 3.94 s |
| 2 | 29 ms | 2633 ms | 3.54 s | 3.54 s | 1/1 | 8.38 s |
| 3 | 35 ms | 3040 ms | 4.35 s | 4.36 s | 3/3 | 22.25 s |

Underruns ≥1 second = 0 in all three. Third response peak inter-chunk queue wait = 7 ms. Audio edge trim remains `0/0 ms`. Real playback was observed through mixer logs, but **no explicit manual ESC-while-speaking test** appears in the provided log.

**C5.1 acceptance:** all executable Windows tests passed and owner considered it safe; a real ESC interruption scenario is still worth testing. Three voice samples are **not** a statistically meaningful benchmark and do not establish average device latency.

## Why C5.2

Current Supertonic [Profile] diagnostics already contain timing and queue metrics, but the owner has had to manually read each verbose console log and compare them. These logs may also contain private spoken/typed text, usernames, paths, provider state, and tool messages. C5.2 provides a **repeatable, explicitly owner-invoked, read-only numeric analysis** without collecting content, creating cloud telemetry, or altering synthesis.

## Delivered implementation

1. `satou/voice/supertonic_latency_benchmark_c52.py` implements a fixed allowlist of **numeric-only [Profile] patterns**. It recognizes first phrase ready, first synthesis, first DSP, first WAV queue-ready, first playback callback, queue-health metrics, and the final stream footer. It ignores all other log lines, including user/assistant dialogue, errors, file paths, secrets, URLs, and tool details. No LLM, HTTP, Groq, camera, audio mixer, transcription, memory DB, or profile writer is invoked.
2. Only **completed** turns with a `Supertonic stream chunks: N/M ...` footer count toward sample statistics. Incomplete, cancelled, truncated or superseded starts are counted separately. Old C5.0 logs without `first_playback` show missing coverage rather than inventing onset times. Contradictory playback-before-ready timestamps (>20ms beyond rounding tolerance) are explicitly flagged.
3. The result contains only static labels, numbers, numeric aggregates, and per-turn numeric metadata: nearest-rank p50/p90/min/max for stage times, number of measured turns, queue underruns ≥1s, max peak wait, and produced/played chunk counts. **Callback after `music.play()` is not proof of physical sound reaching the listener's ear**. All times remain software observations, not speaker measurements.
4. Safety bounds: at most **20 MiB input**, **200,000 log lines**, **500 completed turns**, and reasonable per-metric ranges. Parser does not echo raw malformed lines or user-selected filenames. It reads only an **explicitly chosen log file** in read mode. It never creates an output file on its own; stdout may be explicitly redirected by the owner.
5. The optional `--baseline` reads a previously exported numeric JSON report with an exact schema marker. Percent comparisons require **≥5 callback samples in each run** and remain *descriptive*, never causal evidence that the program or model became faster. `p90` in small datasets is just the highest observed value; no statistical confidence should be inferred.
6. `tests/test_c5_2_voice_latency_benchmark.py`: **24 new isolated tests** for three synthetic numeric sessions with the same quantities as the owner's recorded baseline (no real chat/log copied), median/90th percentile, missing callback, interrupted turns, duplicate timing lines, impossible timestamp order, ≥1s underruns, malformed input/size limits, comparison and CLI privacy/no-write behavior.
7. `scripts/c5_2_voice_latency_qa.ps1`: run the 24 C5.2 tests, Python syntax check and **all previously accepted C5.1 QA chains**.
8. `.gitignore`: `benchmarks/c5-2-local/` ignored. Local numeric summary exports and filtered profile logs can stay here without accidentally being staged into Git.

### Windows QA — first, before analyzing real owner logs

```powershell
git fetch origin feature/c5-2-voice-latency-benchmark
git switch --track origin/feature/c5-2-voice-latency-benchmark
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c5_2_voice_latency_qa.ps1
```

**Target:** 24 new tests + 371 previous PASS = **395 PASS**, up to **one Windows symlink SKIP**, and desktop smoke **1007 checks/0 failures**, plus WinForms build. These are targets, **not achieved C5.2 results**; do not mark acceptance until the owner's Windows run succeeds.

### Owner workflow — opt-in, local, privacy-friendly

The tool reads an existing log (perhaps the console output already copied into a local text file); it does **not** automatically record chats or capture a new session. Raw console logs may include private prompts: **do not commit, upload or share the raw file**. For additional sessions, use the same Capri voice preset, model, hardware and approximate background load, with at least 5 complete short-to-medium responses (10+ preferred). Compare only similarly sized responses; longer speech duration naturally raises total elapsed time.

To extract a sanitized profile-only log from an **existing** local console capture, replace the source path with the actual filename:

```powershell
New-Item -ItemType Directory -Force .\benchmarks\c5-2-local | Out-Null
$raw = "C:\PATH\TO\your-local-capri-console.log"
$metrics = ".\benchmarks\c5-2-local\profile-only.local.txt"

Get-Content -LiteralPath $raw | Where-Object {
  $_ -match '^\[Profile\] (Supertonic (first phrase ready:|first synthesis:|ready WAV [0-9]+:|first playback callback:|queue health:|stream chunks:)|Ollama-to-Supertonic first audio:)'
} | Set-Content -LiteralPath $metrics -Encoding UTF8

python -m satou.voice.supertonic_latency_benchmark_c52 --log $metrics
```

For a reusable **numeric-only** baseline (still ignored by Git), use `Set-Content -Encoding UTF8` rather than `>`, because Windows PowerShell 5.1 commonly writes redirected files in UTF-16. The analyzer handles UTF-8 with or without a BOM:

```powershell
python -m satou.voice.supertonic_latency_benchmark_c52 --log $metrics --format json | Set-Content -LiteralPath .\benchmarks\c5-2-local\baseline.json -Encoding UTF8
```

On the **next separate** local session, filter its console profile to another metrics-only file, then:

```powershell
python -m satou.voice.supertonic_latency_benchmark_c52 --log .\benchmarks\c5-2-local\next-profile.local.txt --baseline .\benchmarks\c5-2-local\baseline.json
```

The program prints only numeric timing summaries. Raw source files remain untouched. Export/redirect is always the owner's explicit action. A p50 delta represents observed sessions, not a proven optimization.

### Real-device acceptance after C5.2 offline QA

1. Run Capri with `Start-Capri-Full.cmd`. Record at least 5 responses in one **owner-controlled** console session, ideally 10: e.g. five short and five medium turns, without private text in any shared results.
2. Save the console output **locally only**, filter to numeric profile lines as above, run the C5.2 analyzer, and confirm the counts match completed responses, not cancelled or incomplete ones.
3. Compare median and p90 playback callback, synthesis and DSP metrics. If there are fewer than five playback callback records, the tool explicitly refuses a comparison. Verify nothing in stdout contains user/assistant utterances.
4. Verify an ESC interruption during actual playback: no orphaned audio remains. Check a cancelled turn is never fabricated as a fully measured speech response if it lacks the footer.
5. Verify C4.3 avatar Always-on-Top and bubble expiry, gesture F12, the memory audit and Groq consent remain unchanged. This milestone does not modify their code.

## What this milestone does NOT do

- It does **not** speed up Supertonic inference or reduce spoken audio length.
- It does **not** trim edge silence or change voice timbre, pitch, language or normalization.
- It does **not** classify private content, send telemetry to external endpoints or persist logs without an explicit local redirect.
- A fast `first_playback` value indicates a successful playback callback, not a measured physical speaker onset.
- A low inter-chunk wait does not imply a low total response time; long replies still take longer to speak.

## Next milestones after owner acceptance

**C5.3 — evidence-based optional voice optimization:** if C5.2 finds repeated measurable DSP or synthesis bottlenecks, propose a reversible opt-in experiment and compare with the same script. No silent trim, no quality regression and no unrelated model changes.

**C6 — Companion Intelligence:** improve personality, critical feedback and natural flow without over-agreement or repetitive questions.

**C7 — integration stability and privacy:** end-to-end gesture, voice ESC/F12, avatar z-order, memory consent, Groq/Qwen fallback and recovery. Web Search remains maintenance-only.

**Release gate:** owner PowerShell QA plus manual local profile report. No tag/merge until acceptance.


## Owner Windows QA checkpoint — 2026-11-29

Owner supplied `Pasted text(20261129-140151).txt` showing `scripts/c5_2_voice_latency_qa.ps1` fully completed:

- **24/24 new C5.2 numeric-only benchmark tests passed**, including privacy/no-raw-text, baseline comparisons, bounds, invalid timestamp order, CLI, and synthetic three-turn profile statistics.
- All **371 existing C5.1/C4.3/gesture/memory/dialogue tests passed**, with the usual **one Windows symlink test skipped** (OS privilege limitation). Total **395 passed, 1 skipped, 0 failed**.
- Windows desktop smoke **1007 checks, zero failures**; WinForms build succeeded with the pre-existing non-blocking `CS0649 SettingsForm.receiveFacts` warning.
- Final marker observed: `[C5.2] Local-only latency benchmark and all regressions PASS.`
- The owner then ran `python -m satou.voice.supertonic_latency_benchmark_c52 --log "C:\path\to\local-session.log"`. This is the **literal example placeholder**, not an existing owner-selected log. The analyzer appropriately returned `log/metrik tidak valid atau tidak tersedia. Tidak ada data yang diubah.` This does **not** mean C5.2 QA or the parser failed.
- **No real new multi-turn benchmark report was generated** in that command. C5.1 still provides only three real Supertonic profile samples from the previous session, insufficient for a 5+ turn comparative conclusion.

**Checkpoint status:** C5.2 Windows automated QA accepted. Owner still needs to collect an actual local Capri console profile log, run the read-only analyzer with its real path, and optionally compare two sessions with ≥5 complete turns each before any C5.3 performance optimization claim. Do not auto-enable logging of private chat, upload logs, or modify audio quality.


## Owner real-device follow-up — 2026-11-29: 7 voice turns; native PowerShell transcript gap

Owner supplied `Pasted text(20261129-144034).txt` after following the documented `Start-Transcript` instructions in Windows PowerShell, launching `Start-Capri-Full.cmd`, making several Capri turns, ending transcription, and invoking the analyzer with the saved `$log`. **The console pasted text clearly includes 7 fully completed Supertonic streams** with 7 first-playback timestamps and 7 stream footers; **16 of 16 audio chunks played, zero underruns ≥1s**. The longest queue wait was **310 ms**. Numeric descriptive values, extracted from the pasted console output (not the unavailable original transcript file):

| Metric | p50 nearest-rank | p90 nearest-rank |
|---|---:|---:|
| First phrase ready | 43 ms | 421 ms |
| First synthesis | 3144 ms | 3237 ms |
| First DSP | 1147 ms | 1275 ms |
| First playback callback | **4440 ms** | **4670 ms** |
| Total stream elapsed | 10810 ms | 24800 ms |

The app played normally. However, `python -m satou.voice.supertonic_latency_benchmark_c52 --log $log` printed the old generic `log/metrik tidak valid atau tidak tersedia` message. **Root cause cannot be proven from the pasted terminal excerpt alone**, because the actual file bytes of `benchmarks/c5-2-local/capri-session.log` were not provided. The likely explanation is that Windows PowerShell `Start-Transcript` does not always capture native `.cmd`/Python process stdout, despite showing it on-screen. Microsoft PowerShell has documented this limitation (PowerShell Team blog: `https://devblogs.microsoft.com/powershell/workaround-for-start-transcript-on-native-processes/`). Another possibility is non-UTF-8 file encoding or extra terminal prefixes; do not conflate these without inspecting the local file.

**C5.2 compatibility correction, same branch:**
- The analyzer now reads UTF-8 (with optional BOM), UTF-16 BOM and strongly detected BOM-less UTF-16 native logs. No fallback to untrusted lossy byte scanning or invented timing values.
- It counts recognized profile starts, stream footers and decorated/prefixed profile lines **numerically only**. If no complete stream exists, it prints a cause-specific **safe diagnostic** without echoing the log path, chat content or raw transcript. For example, if PowerShell omitted native output, it says the file was readable but no Supertonic profile start was found. Complete-run averages remain unchanged.
- Six new synthetic tests cover Windows transcript headers, UTF-16 BOM/without BOM, missing native stdout, decorated profile lines and incomplete profiles; one new test guards the owner clipboard helper. This raises C5.2 tests from **24 to 31**.
- The optional `scripts/c5_2_benchmark_from_clipboard.ps1` lets the owner copy terminal text explicitly and extract **only exact numeric Supertonic [Profile] lines** to `benchmarks/c5-2-local/clipboard-profile.local.txt`, which is already ignored by Git. It never persists the unfiltered clipboard, never copies or deletes clipboard content, and never invokes any network or LLM tool. The script immediately runs the analyzer on the filtered local file. **Run only when the copied terminal transcript contains the full 7 streams**; it does not capture background conversation or record future sessions.

**Diagnosis on owner's local Windows terminal before re-running:**

```powershell
git pull --ff-only origin feature/c5-2-voice-latency-benchmark
(Get-Content -LiteralPath $log | Select-String -Pattern '^\[Profile\] Supertonic stream chunks:' | Measure-Object).Count
```

If the count is **0**, the saved PowerShell transcript did not include complete Supertonic profile lines (or their line prefixes differ). The missing data cannot be reconstructed from that file. **You already copied the seven-turn console excerpt into ChatGPT**, so you can reselect/copy that same console excerpt from your terminal or from the pasted text into Windows clipboard and run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c5_2_benchmark_from_clipboard.ps1
```

This owner-invoked command writes only filtered numerical profile lines to a local ignored file and prints p50/p90 from the recovered text. No need to repeat the seven conversations if the pasted terminal excerpt is still available to copy. If the count is **7** in the actual saved transcript, rerun the analyzer directly after pull:

```powershell
python -m satou.voice.supertonic_latency_benchmark_c52 --log $log
```

**QA correction gate:** run `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c5_2_voice_latency_qa.ps1`. Target **402 PASS** (31 C5.2 + 371 prior), at most one Windows symlink SKIP, desktop smoke 1007 checks, WinForms build. **Do not call these new tests passed until owner rerun.**

The previous C5.2 automated checkpoint was **395 passed/one skipped**; its parser fixture did not cover the native transcript capture limitation. This remains a local benchmarking workflow issue, not evidence of Supertonic playback failure. C5.3 audio synthesis optimization should not depend on a percent-change claim until comparable repeatable sessions have been reported.


## Owner acceptance checkpoint and real seven-turn baseline — 2026-11-29

Owner-supplied Windows execution `Pasted text(20261129-145057).txt` confirms **31/31 new C5.2 benchmark tests PASS**, followed by **371 previously accepted voice, gesture, memory and companion tests PASS**, **1 Windows symlink test SKIP** due to privilege, **0 FAIL**. Headless desktop smoke **1007 checks, 0 failures**. WinForms build and the full marker `[C5.2] Local-only latency benchmark and all regressions PASS.` appeared. Combined unit outcome: **402 PASS, 1 SKIP, 0 FAIL**.

The user checked `benchmarks/c5-2-local/capri-session.log` with `Select-String '^\[Profile\] Supertonic stream chunks:'`, finding only **2 matching completion records**. The clipboard helper reported **no valid [Profile] lines in the clipboard**. These are **input collection/incomplete-capture issues**, not proof of a parser crash. No evidence that the two records in the partial transcript are a sufficient complete benchmark.

Separately, the original owner-supplied **terminal paste** `Pasted text(20261129-144034).txt` retained **all seven complete streams**. An isolated extraction using exactly the C5.2 allowlisted numeric `[Profile]` patterns recovered 58 profile rows with seven starts, seven footers, seven playback callbacks and seven queue-health reports; **16/16 chunks played, 0 underruns >=1s, max peak queue wait 310ms**. Nearest-rank numeric baseline from these seven completed streams (units milliseconds):

| Field | p50 | p90 |
|---|---:|---:|
| First phrase ready | 43 | 421 |
| First synthesis | 3144 | 3237 |
| First DSP | 1147 | 1275 |
| WAV-ready to first playback callback | 0 | 10 |
| First playback callback | **4440** | **4670** |
| Total stream elapsed | 10810 | 24800 |

A sanitized **profile-only text export and numeric-only JSON report** were generated for the owner in the conversation artifact environment, **not committed into Git** and **not automatically shared with Groq**. Owner can use the profile-only export as a valid input to the local analyzer without replaying the seven conversations:

```powershell
# After saving the supplied profile-only TXT to your own local directory:
python -m satou.voice.supertonic_latency_benchmark_c52 --log "C:\PATH\TO\capri-c52-profile-only-7-turns.txt"
```

The clipboard helper requires a real explicit copy of the numeric console output to the Windows clipboard. If the clipboard contains nothing relevant, rejecting it is expected. `Start-Transcript` output may omit native program lines in Windows PowerShell 5.1, so future benchmark capture should be confirmed by checking numeric footer counts **before** interpreting the report. Do not assume the transcript contains all visible console output.

**Checkpoint:** C5.2 automated QA accepted, real numeric seven-turn baseline reconstructed from owner-supplied terminal paste. This supports an evidence-first **C5.3** design: focus on first-chunk synthesis/DSP and preserve existing voice timbre, ESC responsiveness, edge silence, and no-automatic-cloud-telemetry guarantees. Seven samples are descriptive; any optimization claim requires a similarly sized controlled second session.
