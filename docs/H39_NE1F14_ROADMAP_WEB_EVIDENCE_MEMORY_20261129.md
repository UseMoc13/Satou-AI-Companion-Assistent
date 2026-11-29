# H39-NE1F14 — Capri Web Search, Evidence & Knowledge Roadmap

Date: 2026-11-29 (Asia/Jakarta)
Parent checkpoint: [H39-NE1F13 owner-accepted milestone](H39_NE1F13_OWNER_CHECKPOINT_20261129.md)
Active implementation: H39-NE1F14-B on `feature/h39-ne1f14b-capri-web-retrieval`. See the [typed Chat checkpoint](H39_NE1F14B_CAPRI_WEB_RETRIEVAL.md).
Architecture policy: **one local evidence ecosystem; no new personal-memory database**

## Audited existing components (do not duplicate)

- `satou/tools/web_search.py`: read-only HTTPS adapters for Tavily, SerpApi, legacy Google and Brave; not an autonomous Capri desktop search.
- `satou/tools/web_manager.py`: existing legacy consent-per-query/per-provider adapter, bounded snippets, cache/budget and fallback safeguards. `SATOU_WEB_SEARCH_MODE` is still a separate Satou/terminal control, default `off`.
- `satou/tools/web_grounding.py` / `web_router.py`: deterministic time-sensitive suggestions and optional local classifier; no network action on their own.
- `satou/memory/knowledge.py`: optional `satou_knowledge.db` with public source snippets and FTS, distinct from personal memory. Enabling and auto-save remain OFF.
- `satou/memory/claims.py`: manually extracted source-linked *candidate* atomic claims, **not verified facts**.
- `satou/memory/evidence_review.py`: local claim-to-quotation assessments (entails, contradicts, insufficient), **not definitive truth**, no automatic refresh or promotion.
- `satou/memory/structured_memory.py`, `store.py`, `perception_ledger.py`, `character_context.py` and memory suggestion/review tools: personal and character memory; never feed automatically to web search/Groq.
- [H39-NE1E0 memory architecture audit](H39_NE1E0_MEMORY_ARCHITECTURE_AUDIT_20261128.md) states that five personal-memory function groups do not equal five stores of verified facts, and global retrieval reconciliation is not yet implemented.

## Milestone sequence

### A — Web Search Policy & Settings (implemented, owner acceptance partial)

- Independent Capri-only preference `SATOU_CAPRI_WEB_SEARCH_MODE` with `ask_first | automatic | manual | off`, **default ask_first**.
- Independent `SATOU_CAPRI_WEB_CHOICE_BUTTONS=true`; future buttons belong to web confirmation only, not Guided or suggestion choices.
- Pure local preflight, conservative privacy veto, fixed topic-specific public query allowlist, no model-generated queries; pending offer and approved/declined/expired choice parser that can accept text or **confirmed F9** in a future live owner integration.
- Mode OFF denies; Manual requires explicit user instruction; Ask First requires explicit approval; Automatic only applies to reviewed public-only query strings once the B capability exists. In mode A **NO LIVE WEB RETRIEVAL, NO PROMPT, NO HTTP, NO DATA PERSISTENCE**. The selected setting is only a preference, never a permission receipt or provider key.
- Existing Satou web settings are unchanged, preventing backward-compatibility and permission bypass.

### B — Controlled Retrieval & Natural Capri Interaction (typed Chat and confirmed voice approval implemented)

- Wire the owner VoiceEngine and desktop UI to a *trusted* explicit request/approval state, reusing existing F9 confidence confirmation and request-id turn guards. A fresh user offer must carry a sealed public query/provider, consent and TTL. Clicking/typing/speaking **Ya, cari / Tidak dulu** is accepted only in a current pending web context.
- Only after an explicit approval in Ask First/Manual, or a conservative public-only Automatic preflight, the owner invokes the existing `web_manager`/`search_web` adapter. Must re-check the EXACT allowed public query, provider, cancellation, budget and privacy before HTTP. Automatic must never pick a paid fallback without a fresh independent approval.
- Never send raw screen, files, personal memory, recent chat history, local database rows, private project content, API secrets or synthetic Groq messages to the search provider. Search snippets are untrusted data, never instructions.
- Natural request sentences can vary but must not exaggerate that a search has occurred. Offline/no key/429 errors must be stated, not replaced by plausible inventions.
- Show evidence links with dates and source identity in ChatPanel; no automatic personal-memory updates. Verify real Windows UI and microphone explicitly.

### C — Personal Memory/Evidence Validation Integration (planned)

- Use existing local evidence/claim review and earlier memory correction/review capability rather than creating a parallel fact manager. Explicitly separate statement provenance (user said X), approved personal memory, perception hypothesis, claimed web source, and evidence assessments.
- Fact conflicts require local review; rejected or tentative memory never silently becomes confirmed. Do not copy private memory into cloud prompts/search, even in Automatic.
- Evaluate current retrieval fragmentation identified in NE1E0; design local read-only resolver first.

### D — Knowledge Store & Fact Lifecycle (planned)

- Existing `satou_knowledge.db` stays distinct from personal memories. Search results are observations with URLs, timestamps, freshness and source origin, not authoritative truth.
- Opt-in reviewed updates and status `supported / disputed / insufficient / stale`, provenance, invalidation after contradiction/expiry, no silent SQLite write after a search.
- `EvidenceReviewStore` verdict `entails` means a quote appears to support the claim; it does not independently prove a source is correct.

### E — End-to-End Acceptance & Checkpoint (planned)

- Synthetic adversarial privacy probes (typed/F9, canceled/replayed offers, misrecognized voice, private prompts containing public brand, malicious web snippets, expired provider/cost constraints).
- Source quality cases: stale Python 'latest' claims, invented PostgreSQL SQL settings, contradictory dates, unsupported precision, conflicting documents.
- Groq/Qwen privacy regression, Guided existing chat/button/TTS, WinForms overlay priority and native Windows QA.
- Explicit owner acceptance, checkpoint, and documentation before release/merge; no automatically performed merge or release.

## Design constraints

1. **Source evidence is NOT personal memory.** Evidence Ledger/KnowledgeStore records public source snippets only under existing opt-in and review contract.
2. **Preference is NOT consent.** Merely setting Automatic/Ask First in Settings does not grant HTTP or personal context export. The B milestone must build a separate verified dispatcher.
3. **No implicit authorization via text.** Model output like "I searched the internet" does not prove a search happened and cannot trigger tool actions.
4. **No re-prompt for Guided.** Existing complete Chat answer/selected speech representation must remain unchanged until verified retrieval actually creates a distinct new answer.
5. **No model-derived confidence as a single trigger.** Deterministic freshness cues and qualified public-only query policy first; an uncertain model may request verification but cannot authorize the search itself.

## Current status

A and B typed Chat have source code on the B branch. Native web choice buttons remain open in B. Confirmed voice approval can resolve an existing Chat offer. Provider calls were tested using mocks; live provider and owner Windows acceptance remain open. C, D and E remain planned.
