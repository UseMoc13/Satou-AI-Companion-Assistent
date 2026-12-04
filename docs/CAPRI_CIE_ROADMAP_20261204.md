# Capri Companion Intelligence Engine (CIE) — approved roadmap
2026-12-04. Owner approved roadmap following transcript-based review. Implementation pending except CTR-02G recovery work.

## Goal
Natural conversation grounded in actual runtime state and user context, accurate knowledge with explicit uncertainty, coherent humor and creativity, reliable tools. Groq remains preferred for ordinary eligible companion conversation; local Qwen fallback and local sensitive data rules preserved. Do not infer actual provider from response style. Verify per-turn routing before changing model or generation parameters.

## Sequence and acceptance
| Stage | Scope | Acceptance |
| --- | --- | --- |
| CTR-02G | Restore recovery, concise tool feedback | Actual OS verification, visual fallback reported, native QA |
| CTR-03 | Full Tool & Command Audit | Natural chat, reviewed voice, command guide, exact permissions, completion result and audio for supported tools; audit missing/partial commands |
| CIE-01 | LLM Diagnostics & Routing | Opt-in Response Inspector with requested/actual provider/model, source (LLM/template/tool), fallback reason, timing, context count; no secrets, prompt/body logging or private screen/file data |
| CIE-02 | Knowledge & Hallucination Control | Uncertainty, ambiguous titles, correction acceptance; factual claims separated from fiction; no invented real experiences or sources |
| CIE-03 | Conversation Continuity | Maintain topic, corrections, follow-ups, multi-turn references; test provider fallback context parity |
| CIE-04 | Personality Reconstruction | Consistent playful Capri, avoid repetitive boilerplate and automatic questions/apologies, preserve user-editable dialogue bank |
| CIE-05 | Humor & Social Intelligence | Understand teasing/sarcasm, respond proportionately, avoid rude misinterpretation |
| CIE-06 | Creative Storytelling | Coherent setup, consequences, ending; absurdity intentional and fiction explicitly identified |
| CIE-07 | Living Awareness | Ground current avatar state and recently verified tasks; distinguish failed/partial tasks from successful activities |
| CIE-08 | Long-Term Memory Intelligence | Relevant local recall, correction, expiry and user control; sensitive memory never sent to cloud |
| CIE-09 | Knowledge Retrieval | Optional consent-aware retrieval for facts; source attribution; no fabricated references; no sensitive payload by default |
| CIE-10 | Integrated Conversation QA | Repeatable multilingual multi-turn fixtures, factual/fiction boundary, corrections, humor, memory, tools, latency and privacy |

## Regression scenarios
- "sedang apa?" then "ada kegiatan lain?" after a verified tool task: grounded continuity; no repeated mute-button idea.
- "ada cerita seru?" then criticism: acknowledge criticism naturally, do not invent real friends or history.
- Ambiguous "all tummorow" then "maksudnya cerita buku All Tomorrow": infer possible All Tomorrows, clarify uncertainty rather than fabricate plot; verified facts only.
- Sarcastic "aku juga salah satu orang yang ga ngerti tuh haha": recognize playful criticism rather than label user.
- Tool result: concise conversational acknowledgement, detail separated where UI supports it; distinguish observed status from attempted actions.
- Diagnostics must prove actual route for every tested turn; distinguish cloud, local fallback, fixed dialogue, tool output.

## Constraints
Preserve existing avatar, audio caching, gesture and tools. No external user-specific payload expansion without explicit consent. CIE-01 inspection first; do not claim LLM quality improved until QA. Stage-by-stage checkpoints.


## Dependency update — 2026-12-04

CTR-02G is owner-accepted. CTR-03A route audit is in progress and must be accepted before CIE-01. The provided runtime log contains a startup model label and later per-turn Groq route confirmation; only per-turn diagnostics can settle actual provider/model/fallback. Preserve this as the first CIE-01 acceptance scenario.
