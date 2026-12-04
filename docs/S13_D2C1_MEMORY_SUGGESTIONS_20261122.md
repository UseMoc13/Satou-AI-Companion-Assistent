# S13-D2C1 — Opt-in Automatic Memory Suggestions (CLI Review)

## Baseline

User verified D2B2 on Windows: 20/20 targeted legacy tests, full
1388 tests OK (2 skipped), desktop dotnet build successful and
386 S11-D3C12 desktop smoke checks passed. Live after changing
the stored game fact to Arknights, Satou correctly answered with the
new preference. These are **baseline results**, not tests of D2C1.

Owner's actual first Windows run: 20 focused tests discovered, 19
passed and 1 failed because the incomplete phrase "Aku suka bermain "
created the invalid suggestion "Suka bermain.". Full suite: 1408
discovered, same single failure (2 skipped); desktop build and all
386 smoke checks passed. The extractor now explicitly rejects bare
"bermain", "main" and "memainkan" suffixes and adds regression cases.
**Windows re-run after this fix remains pending.** See the revised
conversational design in
S13_D2C_CONVERSATIONAL_MEMORY_AND_TOOL_PALETTE_20261122.md.

D2C1 is a deliberately small, privacy-conscious slice of D2C:
local rule-based suggestion extraction + durable review queue + explicit
CLI approve/dismiss. D2C2 will add the on-screen Memory Library review UI.
D2D will later address confidence and semantic conflicts beyond the
conservative duplicate guard.

## Behavior

- OFF by default. Set SATOU_MEMORY_SUGGEST_ENABLED=true in .env before
  starting a managed Satou or Capri session.
- Only **completed local** first-person user turns may produce a draft.
  No canceled stream, cloud turn, tool result, assistant output, web
  snippets, screenshots, OCR, external history import or logs are scanned.
- This phase recognizes a narrow set of clear Indonesian statements,
  such as "Aku suka bermain Arknights.", "Aku suka teh melati.",
  or "Saya sedang mengembangkan proyek Aurora."
- No extra model, embedding, web service, scheduler or GPU load.
- Candidate records store only normalized proposed title/content and
  source character, not the full raw transcript. They are kept in the
  existing local plaintext satou.db (new memory_suggestions table).
- All candidates are scoped to **Shared User** so either managed
  character can review them. Character Experience extraction is not
  included until a later D2C substage.
- A candidate is NEVER visible to Memory Library retrieval, deterministic
  recall or model prompt context until explicitly approved. Ordinary
  dialogue context may still include the original utterance independently.
- On approval, title/category/content are server validated. A single
  SQLite BEGIN IMMEDIATE transaction inserts in managed_memory and
  marks the proposal approved. Wrong IDs, mismatched reviewed text,
  duplicate curated entries, a conflicting or duplicate legacy fact,
  or a full shared library cause rollback, without modifying
  existing memory. For example, an old "Hollow Knight" legacy fact is
  NOT overwritten by an "Arknights" suggestion.
- Dismissal writes a persistent tombstone. Previously dismissed or
  approved identical proposals never reappear after a restart or after
  a curated entry is deleted. No automatic merge, overwrite, or
  migration from legacy companion_facts.
- 24 pending proposals maximum. Queue full means no new candidate;
  pending entries are not evicted automatically.
- Simple keyword and shape filters are only risk reduction; they do
  **not** provide a guarantee against sensitive-data capture. Keep the
  feature OFF if this privacy tradeoff is not acceptable.
- SATOU_COMPANION_AUTO_CAPTURE is a separate **legacy** feature that
  can still directly store legacy facts. Keep it FALSE if all new
  capture must go through user review.

## Run on Windows (use disposable, non-sensitive test data)

    git fetch origin
    git switch --track origin/feature/s13-d2c1-memory-suggestions
    python -m unittest discover -s tests -p "test_memory_suggestions_s13_d2c1.py" -v
    python -m unittest discover -s tests -p "test_legacy_facts_manager_s13_d2b2.py" -v
    python -m unittest discover -s tests -p "test_structured_memory_s13_d2b.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    dotnet run --project apps/satou-desktop-smoke

The desktop UI has not changed in D2C1; desktop build and smoke checks
are regression checks only. Targeted and full tests have NOT yet been
executed for this branch by the author.

In .env:

    SATOU_MEMORY_SUGGEST_ENABLED=true
    SATOU_COMPANION_AUTO_CAPTURE=false

Start a character-aware CLI session (not GUI voice):

    python main.py --character satou

Example dialogue and review:

    Kamu > Aku suka bermain Arknights.
    Kamu > /memory-suggestions
    Kamu > /memory-approve 1
    Ketik SETUJU ...: SETUJU
    Kamu > /memory-suggestions

Use the actual numbered ID shown on screen, not necessarily 1.
The explicit word SETUJU is required and not inferred from an LLM
reply. You can also run /memory-dismiss ID, then type TOLAK. An
approval can fail safely if an old or newer matching fact already
exists. Resolve old facts manually through Settings > Memory Library >
Legacy Facts rather than accepting contradictory duplicate records.

Expected acceptance:

1. With toggle OFF, no new suggestions appear.
2. With toggle ON, a completed clear local statement creates only
   a pending proposal. An uncertain/negated/sensitive statement creates
   none; cloud responses and canceled streaming turns create none.
3. Restart and switch Satou/Capri; the shared pending proposal remains.
4. Approve one dummy proposal, restart and ask both characters a
   relevant recall question. Both may use the approved shared item.
5. Dismiss a different dummy proposal; repeat the same statement and
   restart; it must not reappear.
6. If a legacy preference exists (e.g. Hollow Knight), propose a
   different game (e.g. Arknights); approval must be BLOCKED, with both
   existing data and pending proposal intact.
7. Review memory settings, full test suite, voice/avatar behavior and
   unchanged older memories.

## Next

S13-D2C2: add **review proposals** panel to desktop Memory Library,
including enable/disable display, pending count, preview, explicit
accept/reject confirmation and stale-data guards. Do not add GUI
automation of acceptance. S13-D2D: richer conflict detection and
provenance/quality review. S13-D3 follows the memory milestone.
