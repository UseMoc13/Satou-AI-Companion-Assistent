# H39-C2 — Companion Dialogue Focus and Context Isolation

Date: 2026-11-29 (Asia/Jakarta), project Satou AI Assistant & Companion.  
Base: `feature/h39-c1-companion-concise-context`  
Branch: `feature/h39-c2-companion-dialogue-focus`  
**Status: candidate, owner PowerShell and avatar acceptance pending.**

## Owner's latest evidence

User ran C1 `scripts/h39_c1_companion_qa.ps1` successfully: **67/67 offline unit tests passed**. Startup and Groq chat were active in the avatar. In the desktop log, Supertonic playback on four typed Groq replies was approximately **15.47s, 18.80s, 17.13s and 41.07s** (last total turn 46.58s). These are audio playback measurements, not cloud network-generation latency or total model latency. No user chat transcript was attached to this latest log, so the exact user prompt behind the 41s reply is not proven.

C1 reduced many replies, but tests had not yet covered the way generic follow-ups can use old Groq session history after a separate local/web/visual turn. C2 concentrates on dialogue quality and continuity, **not web-search expansion**.

## Implemented C2 scope

- Add local, deterministic `satou/core/capri_dialogue_focus_c2.py`. Strictly match short references such as `maksudnya?`, `contohnya?`, `jelaskan lebih detail`, `kesimpulannya?`. Do not mistake `Apa itu Python?` or `Jelaskan PostgreSQL secara detail` for an ambiguous prior-topic reference.
- For those references with an available previous Groq-only response, inject a **fixed public cue** telling Capri to anchor its answer to the **last actual assistant reply**. This uses the already-consented, role-separated Groq-only history; no local memory, tool output, device state, or private transcription is interpolated into system instructions.
- If a short ambiguous reference has no previous approved Groq reply, return a single brief local clarification, without Groq/Ollama/internet calls. This prevents an entirely unrelated answer from stale model knowledge.
- For ordinary definition requests, give a fixed 1–2 sentence no-list cue to all Groq personality variants A/B/C, under the 550-character prompt cap. C1's existing direct-answer length safeguards remain in place.
- After a completed web search reply (typed Chat or F8-confirmed F9 voice), local avatar answer, or local dock acknowledgment, invalidate prior Groq-only conversation history while **preserving Groq enabled/disabled choice**, character identity, privacy opt-in and usage counters. This avoids resuming an unrelated cloud conversation behind an unseen tool response. Public web results themselves remain separate and unshared.
- `Hasilnya?` after a recent model reply uses its short extractive conclusion, while `Hasilnya?` after a public web reply is handled by the existing web context first.
- Keep the already-present instruction to provide respectful criticism rather than automatically agree, and discourage routine follow-up questions. C2 tests this in all variants; it does not guarantee Groq's semantic compliance.

## Privacy and design boundaries

No new web provider, external permissions, model calls per turn, SQLite memory writes, gesture-camera accesses, new cloud data fields or persisted history. Full cloud history is still only explicitly opted-in Groq chat, limited to 2 pairs in A/B, 3 in C. History is not shared from local Ollama, F9, files, avatar metadata or public web results.

If a deictic reference follows a non-Groq answer and that fact is no longer in the existing local one-turn context, Capri clarifies rather than inventing a link to a prior hidden session. Search stays optional, controlled by pre-existing Manual/Ask First/Automatic/Off settings.

C2 does **not** solve the total TTS playback time for an explicitly detailed answer; a long response may still take ~40 seconds to read. Short-answer improvements are best tested in real avatar before changing TTS speed or interruptibility.

## Fast PowerShell QA — owner first, no avatar

```powershell
git fetch origin feature/h39-c2-companion-dialogue-focus
git switch --track origin/feature/h39-c2-companion-dialogue-focus
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\h39_c2_dialogue_qa.ps1
```

Runs **12 C2 tests** plus prior **67 C1/B-family tests** and syntax checks; **79/79 PASS is the target, not a verified result**. Unit tests use fake Groq and fake web provider objects; no API credentials or real request is needed. Failed tests require traceback and fix before avatar.

## Manual acceptance after green offline QA

Start `Start-Capri-Full.cmd` and use typed Capri Chat:
- `Apa itu Python?` → brief definition, no unsolicited tutorial. `Apa itu PostgreSQL?` → same.
- `Contohnya?` or `Maksudnya?` after definition → refer to the just-discussed topic (no unrelated switch).
- `Jelaskan PostgreSQL secara detail` → requested elaboration allowed; not clipped.
- `Aku bosan` → warm casual reply, not a menu or automatic "mau aku..." question.
- `Rencanaku kurang realistis, menurutmu?` → respectful, specific criticism; no reflexive agreement.
- After a local dock/visual answer, `Maksudnya?` without a same-Groq context → one honest clarification rather than revive the old Python/PostgreSQL topic.
- Watch duration separately for Groq response and Supertonic playback. Do not assume output-token cap alone fixes voice length.
- Switch character or Groq OFF and verify no stale context bleeds into a new route.

## Next proposed milestones after real C2 acceptance

1. **C3 Memory Fact Lifecycle** — explicit source/owner corrections, conflict review, stable-vs-ephemeral facts, expiry and local consent; no web snippets promoted to personal memory automatically.
2. **C4 Avatar/Camera Night City polish** — finish visual identity and smooth camera-preview controls without disturbing accepted gesture QA.
3. **C5 Voice Playback UX** — short-answer defaults, interruptibility and measurable TTS latency, especially for 40s detailed answers.

Do not re-open Web Search expansion, mark production-ready, merge or tag until these quality gates are met.
