# H39-NE1E.1 — Local Memory Evidence Resolver (Shadow Mode)

Date: 2026-11-28
Base: feature/h39-ne1e0-memory-architecture-audit
Branch: feature/h39-ne1e1-memory-evidence-shadow

## Motivation

Previous audit showed five user-facing memory groups but several independent
local retrievers. Existing local Assistant._model_turn_context() joins legacy
freeform memory, old companion_facts and curated managed_memory, then dialogue
history. Each source has its own relevance/budget behavior. No global source
priority or contradiction check exists. This milestone creates only an
**opt-in, read-only shadow** to measure selected snippets before deciding
whether to change real retrieval behavior.

Do not interpret a shadow conflict signal as a definitive contradiction:
different projects, two liked games, historic changes, and likes vs playing
are not interchangeable. The shadow does not automatically merge, update,
erase, recategorize, promote, or use any records differently.

## Changes

- New satou/memory/evidence_shadow_h39ne1e.py exposes
  inspect_local_memory(question, selected_snippets, history, memory_budget=900).
  It is pure in-process Python, has no SQLite/network/cloud/LLM imports and
  receives only snippets the normal local retrievers already selected.
  It returns a MemoryShadowReport containing anonymous aggregate counters.
- The shadow categorizes selected snippets into legacy_freeform, legacy_fact,
  curated and normalizes category names only for comparisons. Untyped
  freeform legacy memos are not promoted to verified user facts.
- Exact cross-source duplicates use category + normalized **memory content**,
  excluding curated titles from duplicate identity. They are counted,
  never suppressed from the real model context.
- Potential conflict is deliberately narrow: same category, shared explicit
  proper-name anchor, and opposing project status ("masih dikerjakan"
  vs "sudah selesai") or preference polarity ("suka" vs "tidak suka").
  No fuzzy semantic model, no inference that something is superseded.
  The detector may miss real conflicts and may flag a genuine update.
  It is a review signal, NOT an established fact.
- Hypothetical selection ranks lexical overlap, category hints, source
  priority (curated > legacy facts > freeform), exact dedup, and a
  900-character *proposal* budget. It never controls a production model.
  Current memory context and history lengths are measured separately.
  This is NOT yet a universal context budget.
- Assistant._model_turn_context() calls the shadow after old retrieval.
  The returned model context and message history remain unchanged.
  Text and voice model generation share this method.
- New setting SATOU_MEMORY_SHADOW_ENABLED=false by default. When enabled,
  the latest aggregate-only report is held in Assistant._memory_shadow_last
  (process RAM, no persistence). With SATOU_PROFILE=true, logs only counts;
  no user text, memory title, hash, identifier or database path is printed.
- Invalid diagnostics are ignored without interrupting the chat reply.
  No new desktop GUI, IPC, table, dependency, model or external API.

## Intentionally outside scope

1. Managed Capri Groq typed chat and Qwen-only fallback use a separate
   public-session path, not Assistant._model_turn_context(). Nothing is
   uploaded to Groq and the shadow never queries private SQLite there.
2. Explicit !cloud routes bypass local retrieval and shadow. Local fallback
   after explicit cloud failure may run shadow locally; the resulting
   counters and private context are never uploaded to cloud.
3. Unnamed-current-activity grounding that withholds old memories also
   skips shadow. Privacy-veto turns ("jangan diingat") use a different
   private route and are never captured by this change.
4. Direct/deterministic recall bypasses model-context construction.
   Shadow therefore audits model-bound local context, not all direct
   memory replies. Direct recall source conflicts are future audit work.
5. Unselected DB records cannot be analyzed without a second retrieval.
   This limitation deliberately avoids additional private database scans.

## Windows QA (temporary synthetic databases only)

Close the app and run from the repository root:

    git fetch origin
    git switch --track origin/feature/h39-ne1e1-memory-evidence-shadow

    python -m unittest discover -s tests -p "test_h39ne1e1_memory_evidence_shadow.py" -v
    python -m unittest discover -s tests -p "test_h39ne1e0_memory_architecture_audit.py" -v
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q

    dotnet build apps/satou-desktop/Satou.Desktop.csproj

19 new focused test methods cover: same-project status opposition, different
projects, two liked games, playing vs likes, same-subject contrary preference,
duplicate legacy + curated content, category differences, budget,
off-topic entries, malformed snippets, privacy-safe counts, limits,
configuration guards, no extra reads, disabled-flag context parity,
cloud and unnamed-activity exclusion, and fail-open.

Actual Windows pass/fail and .NET build results are **pending**.

## Optional live observation after tests

1. Keep real SQLite data untouched. Do not paste actual memory content or
   API keys into chat, issues or logs.
2. Edit local .env:

       SATOU_MEMORY_SHADOW_ENABLED=true
       SATOU_PROFILE=true

3. Fully restart the Python process. Use normal LOCAL Satou/Capri chat
   through Assistant.reply or reply_stream, not the managed Groq/Qwen-only
   public-session path, which intentionally bypasses this feature.
4. Ask a question about disposable, non-sensitive old fact and curated
   memory. Expect a count-only diagnostic, for example:

       [H39-NE1E.1] memory shadow (no response change): candidates=2 ...

   A deterministic/direct memory reply may have no shadow log, by design.
5. Compare actual text and voice behavior against the flag disabled.
   Replies must be unaffected. Do not delete personal memories for testing.

Disable with SATOU_MEMORY_SHADOW_ENABLED=false and restart.
No previous personal memories are migrated or removed by this feature.

## Next milestone

H39-NE1E.2: evaluate false-positive/false-negative shadow cases and
direct-recall conflicts on synthetic holdouts. Only after successful QA
consider a separate user-gated **production memory resolver** with source
provenance, approved corrections, a shared context budget and conservative
abstention. Preserve the managed Groq privacy boundary and never migrate
or erase legacy tables silently.
