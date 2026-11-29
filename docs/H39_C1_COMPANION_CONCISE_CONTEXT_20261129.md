# H39-C1 — Return to Assistant + Companion (Concise, On-Topic)

Date: 2026-11-29 (Asia/Jakarta). Branch: `feature/h39-c1-companion-concise-context`.
Parent: `feature/h39-ne1f14b4-direct-answers-web`.
Status: **CANDIDATE; owner PowerShell and avatar QA are PENDING.** Previous B.4 owner offline QA: **57/57 PASS**, but avatar feedback indicated unsatisfactory naturalness and lengthy answers.

## Decision: suspend Web Search feature expansion

Capri remains a personal desktop assistant and companion first, **not** a search or fact-validation engine. No further source-adapter expansion or background web verification is included in C1. Search remains a limited, optional, explicit or settings-gated tool, with the existing fixed public query allowlist, privacy rules, F8 review and Off/Manual modes. Owners who don't want suggestions may choose Web Search = Manual or Off in Settings. **C1 does not silently override their saved search setting.**

## Avatar evidence that motivated C1

- An ordinary explanation such as "Apa itu PostgreSQL?" and "Apa itu Python?" generated a large answer. Groq + Supertonic playback ran for about **62.65 seconds** and **51.61 seconds** on two replies; a legacy Ollama first token took **33.77 seconds** in a separate launch. These are observed log numbers, not promised future latencies.
- After finding the public version, "Coba jelaskan lebih detail tentang versi yang ditemukan" was sent to Groq without the web result, causing off-topic version examples (PostgreSQL 15.3, Python 3.12.4).
- "Kesimpulannya?" and "Hasilnya?" inherited the wrong context when no narrow local follow-up could resolve the reference.
- Offline tests covered individual policy paths but did not validate the compound user conversation in the avatar.

## C1 changes

1. Update Capri's public Groq persona to request a focused 1–3-sentence response for ordinary questions, without changing Satou's persona, safety or network permissions. Add `satou/core/capri_companion_compact_c1.py`. Extractively reduce ordinary, short Capri chat answers to up to 2–3 complete existing sentences (target at most 390 characters, casual at most 180); **never** ask an extra model to summarize, inject new claims, or cut an unfinished technical sentence into a false fact. Do not compact explicit in-depth, code, structured, or emotional-crisis requests, or Satou answers. If a safe, complete extract is unavailable, keep the original.
2. Apply the same compacted answer **before ChatPanel publication, local follow-up context, and Supertonic narration**, in both opt-in Groq/local-only path and legacy Ollama typed-chat path. Groq's consented session history also stores the compacted answer so it cannot refer to invisible details from a longer raw model output. For legacy Capri, use its existing `voice_concise` generation budget on ordinary typed turns (explicit detailed requests are exempt). Avoid the old direct streaming path that could bypass completed-answer compaction in non-Guided Capri modes. Satou's streaming behavior is unchanged.
3. Resolve the specific bounded public follow-up **"jelaskan lebih detail tentang versi yang ditemukan"** from the existing five-minute public Python.org result in RAM, instead of asking a separately isolated Groq model that never received that web turn. The reply describes only what is grounded by the previously found version and admits when changelog details were unavailable; it sends no new search and doesn't save the result as memory.
4. Do not change cloud consent, privacy guarding, model selection, personal memory permission or persisted memories.

## One-command PowerShell-first QA

From Windows repository:

```powershell
git fetch origin feature/h39-c1-companion-concise-context
git switch --track origin/feature/h39-c1-companion-concise-context
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\h39_c1_companion_qa.ps1
```

This runs nine new C1 offline tests plus the previous 57 B-family tests (**target 66/66 PASS**), then Python syntax checks. Neither live Groq, Ollama, Tavily, microphone, avatar nor TTS is invoked. **The new results have not been run on the owner's Windows laptop.**

## Avatar acceptance after green QA

Test `Apa itu PostgreSQL?` and `Apa itu Python?`: short, meaningful answers, not a list/tutorial unless requested; Chat and voice convey the **same** meaning. Then `Jelaskan PostgreSQL secara detail`: depth not accidentally cut. With Groq ON and separately with Qwen/local, verify both routes. For the optional historical search flow, the follow-up `jelaskan lebih detail tentang versi yang ditemukan` must refer to the last supported Python result and not introduce an unrelated PostgreSQL version. After unrelated turns it must not fake remembered web facts. Verify F9/F8, ESC, and no involuntary web request.

If the local generative model still produces an unfinished or inconclusive first sentence, record the prompt and route; C1 intentionally does not invent an extract that could change its factual meaning. Fix the root model prompt/generation setting separately.

## Updated non-search roadmap

- **C1** (this milestone): readable short responses and immediate local context continuity.
- **C2 — Companion Dialogue Quality:** coherent topic follow-ups, critique rather than constant agreement, natural humor and persona under ordinary chat, without extra web or model calls. Add multi-turn offline and real-avatar acceptance.
- **C3 — Verified Local Memory Lifecycle:** source/provenance, user correction, conflict arbitration, expiry, and explicit consent for durable memory. Don't automatically promote indexed web snippets to personal facts.
- **C4 — Avatar & Gesture UX polish:** Night City camera preview themes/dock consistency, UI responsiveness and low-latency gesture recovery. Preserve prior gesture 57? No: gesture subsystem has its own independently accepted QA; do not conflate with current 57 B tests.
- **C5 — Voice efficiency:** measure audio generation and playback separately, prioritize shorter natural utterances without clipping.
- **Web Search:** maintenance-only until C1/C2 personality, context and latency pass real acceptance.

No merge or release until C1 owner QA and avatar acceptance.
