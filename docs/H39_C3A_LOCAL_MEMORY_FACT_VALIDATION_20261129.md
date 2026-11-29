# H39-C3.1 — Capri Local Memory Fact Validation

Date: 2026-11-29 (Asia/Jakarta).  
Base: `feature/h39-c2-companion-dialogue-focus` (C2 owner QA **79/79 PASS** and four-turn topic-continuity avatar acceptance).  
Branch: `feature/h39-c3a-memory-fact-validation`  
**Status: 2026-11-29 Windows owner PowerShell QA 92/92 PASS; no GUI memory acceptance has been reported yet.**

## Why this milestone

Satou/Capri is an assistant and companion, not a search engine. Durable local memory should reflect **what the owner explicitly typed and confirmed**, not what Groq/Qwen guessed, what a web snippet claimed, or what a perception module hypothesized.

The existing separate Capri manual SQLite store, `capri_manual_context.db`, already requires user-authored text, a review preview, a one-time confirmation challenge, character-bound management, and defaults new rows to **share_with_groq=0**. These protections remain intact. `structured_memory.py`, legacy `companion_facts`, and evidence review stores are separate and are NOT migrated or modified in C3.1.

A memory system **cannot automatically prove** an autobiographical fact merely because it is typed by the owner. It should not falsely label an owner statement "externally verified." C3.1 adds narrow conservative checks to reduce avoidable errors, not a fact-verification LLM.

## Implemented scope

1. **Local preflight:** new pure `satou/memory/capri_fact_validation_c3a.py`. Each manually proposed record receives `owner_typed_unverified` provenance; it is never classified as independently verified. Preview metadata reports `requires_owner_confirmation=True` and `cloud_share=False`. No new model, network, memory extraction or background process is involved.
2. **Uncertain memory blocked:** phrases explicitly hedged by `mungkin`, `sepertinya`, `kayaknya`, `rumornya`, `belum pasti`, etc. cannot be stored as durable *certain* memory. The owner can rephrase a genuinely known fact and confirm again.
3. **Volatile data blocked:** narrow publicly changing snapshots like `Cuaca hari ini hujan`, `Versi Python terbaru`, and `Harga kopi sekarang mahal` are not promoted to permanent companion memory. A durable personal milestone, e.g. `Hari ini aku lulus ujian`, is **not** blocked simply for including "hari ini".
4. **Exact preference conflict guard:** `Aku suka kopi` and `Aku tidak suka kopi` cannot silently coexist in the same Capri manual preference store. Only exact object matches with negated vs positive `suka X` are detected; `kopi susu` and `kopi` are different objects. Contradictions must be resolved by the owner using existing manual list/delete controls before saving a replacement. Old values are **never silently overwritten**.
5. **Transaction-time recheck:** the same guard runs at manual preview **and** inside the `BEGIN IMMEDIATE` SQLite confirmation transaction. If a conflicting fact appears between preview and confirmation, the latter fails without inserting anything.
6. **Compatibility and privacy:** no new database tables or columns, no change to existing stored rows, no cloud sharing, no auto-memory, no web, no avatar/gesture changes. Existing tombstones, record revisions, token/challenge replay rules and user-selected Groq settings remain unchanged.

Fixed review error categories: `memory_review_uncertain_claim`, `memory_review_ephemeral_fact`, `memory_review_preference_conflict`. They contain **no raw personal text**. The desktop UI may show these as generic validation errors; user-friendly explanatory labels and verified owner correction/replacement controls are a later C3.2 milestone.

### Limitations

- This is **not** objective verification of the truth of `Aku suka kopi` or project status; manual owner confirmation establishes a declared preference, not scientific provenance. It does not judge source credibility.
- Not all semantic conflicts can be inferred safely. `Saya lebih menyukai teh` and `Aku suka kopi` are not necessarily contradictions; a separate review mechanism should avoid aggressive auto-merge.
- Existing legacy and structured memory may contain outdated facts; C3.1 does **not** retroactively delete, rewrite or block them. Later milestones will implement read-only cross-store review, correction workflow, explicit provenance/expiry and owner consent.

## Fast Windows PowerShell QA (before avatar)

```powershell
git fetch origin feature/h39-c3a-memory-fact-validation
git switch --track origin/feature/h39-c3a-memory-fact-validation
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\h39_c3a_memory_qa.ps1
```

Runs **13 new C3.1 local tests** using temporary SQLite files plus prior **79 C2/C1/B regression tests**, with syntax checks: **92/92 PASS is the target**, not a verified result. No real user SQLite file is accessed. On failure, keep the complete traceback and fix before GUI memory controls.

## Owner manual acceptance after a green PowerShell result

In the Capri local memory UI:
- Add a simple explicit preference and confirm. It should be stored locally without any Groq-sharing permission.
- Try `Mungkin aku suka kopi` — should be rejected for uncertainty without changing existing memories.
- Try `Cuaca hari ini hujan` — should not be saved to long-term personal memory.
- Save `Aku suka kopi`; then try `Aku tidak suka kopi` — the second must be blocked pending owner resolution.
- Verify **list/revoke/delete/cancel** still function and that no fact is silently overwritten or sent to Groq. On the current UI, human-readable error feedback may need improvement before release.
- Verify normal Capri conversation, gesture and voice are unchanged.

## Continuing assistant-and-companion roadmap

- **C3.2:** Owner-visible review reason messages and explicit correction/replacement flow with revision checks; no silent auto-correction.
- **C3.3:** Cross-store provenance, expiry and review of legacy/structured facts as a read-only diagnostic first; user controls any migration/removal.
- **C4:** Avatar/dock and Night City camera-preview UI polish, preserving accepted gesture QA.
- **C5:** Supertonic playback UX and optional shorter narration for lengthy requested answers.
- Web Search: maintenance-only.

No merge/tag or production-ready label before owner QA, GUI acceptance and privacy regression.


## Owner QA checkpoint — 2026-11-29

Owner supplied `Pasted text(20261129-122538).txt`: command `scripts/h39_c3a_memory_qa.ps1` completed on the C3.1 branch. **13/13 C3.1 fact-integrity tests passed**, **79/79 C2/C1/B regression tests passed** and the final markers were `[C2] Offline companion dialogue QA PASS.` and `[C3.1] Offline memory and companion QA PASS.`.

This is evidence of local PowerShell QA only. Owner did **not** include a Capri Memory Settings GUI interaction in that log. Therefore C3.1 is accepted at the offline QA gate, not yet declared real-avatar or GUI acceptance. C3.2 begins from this checkpoint to improve error explanations and explicit replacement review; it does not retroactively modify older memory records.
