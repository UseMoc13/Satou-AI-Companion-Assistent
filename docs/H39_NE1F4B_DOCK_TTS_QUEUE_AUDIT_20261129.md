# H39-NE1F.4B — Dock Dialogue and Long Local-Qwen Supertonic Queue Audit

Date: 2026-11-29 (Asia/Jakarta)
Branch: `feature/h39-ne1f4b-dock-tts-queue-audit`
Base: `feature/h39-ne1f4-natural-voice-conversation`
Status: **offline QA PASS Windows/Linux and native .NET PASS**; owner actual Windows audio acceptance still PENDING.

## Real owner NE1F.4 Windows evidence

The owner pulled NE1F.4 and successfully launched `.\Start-Capri-Full.cmd`. Voice/audio, TTS preload and managed Capri Desktop startup worked. The five typed turns were:

1. `aku bosan nih`: Groq answer was shorter but offered multiple activity options.
2. `ada saran?`: Groq answer gave one primary film/serial suggestion but odd word salad.
3. `menurutku perlu evaluasi dulu`: Groq correctly asked what to evaluate, though unnecessarily named film, snack and playlist.
4. `sedang duduk di dock`: Groq incorrectly replied with extensive dock physical-vs-UI interrogation and asked for operating system/physical location. This is a *statement*, not a request to enumerate OSes or ask personal location.
5. `jelaskan optimasi database PostgreSQL secara rinci`: route `qwen-local-privacy`, produced long technical response, ten audio chunks. Groq not called for this message.

The Python `_CLOUD_DENY` intentionally blocks **any** ordinary message containing `database` from cloud, including purely public explanations. This is a conservative false-positive route, **not a broken Groq connection**. NE1F.4B intentionally does **not** weaken the privacy filter to make the answer faster. A future explicit owner-reviewed public-canonical question route would be a separate permission decision.

Relevant voice profile for Qwen local:
- First audio: **8.25 seconds**.
- 10/10 chunks produced and played.
- ONNX synthesis: **59.57s**, DSP **7.33s**, playback **39.32s**, elapsed **76.55s**.
- Recorded non-padding inter-chunk waits: 3.096s, 5.989s, 4.545s, 11.595s, 3.693s and near-zero elsewhere; max **11.595s**. These are confirmed queue underruns, but logs do not establish whether CPU saturation, Ollama resource residency, chunk dimensions or some other load is the principal causal factor.
- Silence trim remained 0ms. No evidence of TTS deleting speech samples; all chunks played.

## Safe fixes implemented

**Conversation prompts** (`satou/core/capri_conversation_pacing_h39ne1f4.py`):
- Desktop dock statement: interpret as UI dock where relevant, never as maritime scenery, never ask for Windows/macOS/Linux or physical location, never claim seeing actual avatar position. Respond one natural sentence. Both Current A and compact B/C hints changed while keeping the 550-character prompt cap.
- Bare boredom: comment/playful response without immediately asking follow-ups or offering a menu. An explicit subsequent `ada saran?` still asks for one concrete activity through existing within-session, consented Groq-only prior-user context.

**Long private-local TTS smoothing** (`satou/voice/local_reply_audio_pacing_h39ne1f4b.py`):
- Only when character is Capri, TTS is Supertonic, both live streaming toggles are ON, backend is `qwen-local-*`, answer is at least **400 characters**, and `SATOU_CAPRI_LOCAL_TTS_SMOOTH=true` (default).
- Increase **only per-turn**, read-only `supertonic_min_chunk_chars` to at most **60**, and only if the current configured minimum is lower. This uses existing `CoalescingAccumulator` logic and can merge adjacent tiny sentences, reducing per-phrase overhead; it never truncates the text, alters LLM generation, changes voice/timing on Groq replies, or modifies saved settings.
- This **does not guarantee lower latency**. Increasing minimum chunk size can delay first audio; production owner benchmarks with ONNX are required. The setting is explicitly reversible in **Settings → Voice → Capri · Smooth Local Long Reply**, switch FALSE and restart.
- Existing preloaded Supertonic ONNX worker, original voice preset, emotional tempo, silence trim and playback control remain unchanged. **Satou**, cloud Groq, short/local avatar replies, and system confirmations are not affected.
- New profile-only `[Profile] Supertonic queue health: underruns_ge_1s=X; peak_wait_ms=Y; total_wait_ms=Z` aggregates queue gaps without any user text. Prior per-chunk logging preserved.

## Regression and acceptance

- `tests/test_h39ne1f4b_dock_local_tts_qa.py`: bounded dock prompts across A/B/C and six tones, no new Groq permissions, ability to opt out, unchanged short/Groq/Satou audio, coalescing text fidelity, full original spoken answer, native Settings strict boolean validation.
- Windows/Linux offline Python and Windows .NET 10 CI workflow:
  https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-capri-dock-local-audio.yml
  CI should test the new policy plus previous NE1F.4 conversation privacy, NE1F.3 emotional voice, NE1F.2 avatar and H39K.2 memory permission.
- CI is **synthetic**: it does not load user ONNX assets or drive actual Groq. It cannot prove audio becomes faster or answers become more natural.

## Single owner acceptance

Once CI is green, pull the new branch and launch:

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1f4b-dock-tts-queue-audit
.\Start-Capri-Full.cmd
```

In one session with existing Groq consent (no changed memory sharing):
1. `aku bosan nih` → ideally no activity menu.
2. `ada saran?` → one concrete idea only.
3. `sedang duduk di dock` → no OS/location interrogation, no invented weather or avatar position.
4. `jelaskan optimasi database PostgreSQL secara rinci` → should still show `qwen-local-privacy`, never silently send to Groq. Compare **chunk count**, `peak_wait_ms`, `total_wait_ms`, first audio, elapsed and listening comfort. This is a long local reply so no 1–2-sentence social cap.
5. To compare without restarting the entire test suite, set `Smooth Local Long Reply=false` in Settings → Voice, restart, repeat *only* the technical turn, then restore according to preference.

If synthesis remains slower than real-time, don't overstate this feature. Next options require a separate owner-approved performance milestone (e.g. priority scheduling or measuring Ollama model resource residency). Never automatically move private database questions to Groq or summarize away important technical answers.

## Scope and release decision

NE1F.4's prior user acceptance is not inferred from CI. This NE1F.4B branch retains the same memory consent, strict Groq privacy filter, no-auto-memory, and existing avatar and voice infrastructure. Only the cited, scope-limited prompt and TTS chunking changes were made. Any real quality improvement remains pending owner evidence.

## Automated QA result — 2026-11-29

Corrected test and implementation commit: `db01dc048e5668417a41fb3103f7f6cfd308b95c`.

- H39 Capri Dock and Long Local Audio QA: **SUCCESS** on GitHub Actions
  https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46227443279
  - **94/94 Python tests PASS on Windows**, from 15 new dock/local TTS
    checks + 21 prior NE1F4 + 18 emotional-voice tests + 26 local-avatar
    tests + 14 cloud-memory privacy tests.
  - **94/94 Python tests PASS on Ubuntu** with the same test groups.
  - **Windows .NET 10 desktop build PASS**.
- Independent inherited NE1F4 Natural Voice Conversation workflow:
  **SUCCESS** (including prior 136 tests on each OS and .NET build):
  https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46227443267
- Independent Social Dialogue Quality QA workflow: **SUCCESS**:
  https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46227443302
- Early CI iterations exposed two real issues: the 550-character Current
  persona had dropped the new dock hint for several tones, and an older
  contract test required the lowercase substring `dock aplikasi desktop`.
  Both were fixed; final updated commit above is green.
- No live Groq or Ollama request, no real Supertonic ONNX assets or playback
  was executed by CI. Neither reduced real queue gaps nor improved real
  naturalness can be certified from these results.

The final documentation-only commit has no executable code changes after
the verified commit. Owner may perform one concise A/B trial without
repeating the 5,745-test memory regression.

