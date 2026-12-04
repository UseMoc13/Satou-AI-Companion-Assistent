# H39-C3.3 — Capri Memory Provenance & Age Inventory (Read-Only)

**Date:** 2026-11-29 (Asia/Jakarta)  
**Base:** \`feature/h39-c3b-memory-correction-review\`  
**Branch:** \`feature/h39-c3c-readonly-memory-audit\`  
**Status:** candidate; Windows QA and native Settings UI acceptance **not yet run** for C3.3.

## Verified prior checkpoint

Owner supplied a PowerShell log confirming **C3.2 106/106 PASS** and a successful desktop session showing local \`prepare_add → confirm\`, \`prepare_replace → confirm\`, and \`prepare_delete → confirm\` actions, with no crash. This does **not** mean every error message, cancellation, or cloud-revocation visual has been individually proven in the GUI.

## Goal and boundaries

Capri is a privacy-first assistant and companion. Old local facts may live in multiple SQLite tables with different scopes and update times. C3.3 adds an owner-triggered **metadata inventory**, not autonomous memory management. No automatic promotion of LLM output, no source verification through a web engine, no background job, no database migration, no persistent audit artifact, and no change to existing fact records.

**The date of a record update does not establish when the fact was true, when it became false, or when the user first said it.** An age of 90 days merely indicates that the record has not changed for 90 days and may deserve owner review. Sharing/revoking a fact can reset its update timestamp without changing the claim.

## Implemented audit

- New \`satou/memory/capri_memory_audit_c3c.py\` opens exactly two known existing SQLite filenames, \`capri_manual_context.db\` and \`satou.db\`, in SQLite **mode=ro** and \`query_only=ON\`. It never calls writable store constructors, runs migrations, inserts, updates, or deletes. Missing files/tables are reported as gaps without creating them; symlinks, invalid schemas, and corrupt DBs fail closed. The VoiceEngine takes a separate *no-controller-instantiation* path when **audit is the first action**, preventing the existing manual-memory controller from creating its database implicitly.
- Six source groups are inspected: \`capri_manual\`, \`managed_shared\`, \`managed_capri\`, \`legacy_user\`, \`legacy_capri\`, and legacy unscoped freeform \`memories\`. **Unscoped source ownership is unknown**: only its count and timestamps are read; its fact text is never loaded or compared. No Satou-character personal rows or generic assistant-owned records are read into report comparisons.
- For bounded reads (maximum **256 rows per source**, 257th row used only to indicate truncation), the report returns counts and age buckets: updated within 30 days; 30–89 days; at least 90 days; unknown/naive date; future-dated. It distinguishes missing sources and incomplete/truncated scans.
- In local RAM only, normalize candidate text from the five scoped sources. Calculate **potential duplicate groups** where identical normalized strings appear in at least two different sources. Calculate a very narrow **possible preference opposition** count for exact \`suka X\` vs \`tidak suka X\` in separate sources. These are review hints, not confirmed conflicts. No contents, names, memory IDs, full file paths, raw exception strings, model prompts, HTTP query, or memory text are included in the returned report.
- Extend existing owner-only, schema-validated Capri Memory request envelope with action \`audit\` (no caller-supplied file path or query). Like \`list\`, it cancels stale unconfirmed review challenges. The VoiceEngine already limits this channel to idle, managed Capri UI events; assistant messages, voice transcripts and tools cannot call it.
- In \`apps/satou-desktop/SettingsForm.CapriMemory.cs\`, a new **Audit asal & usia memori (hanya baca)** control displays a textual report with names, counts, ≥90-day update buckets, unknown-age counts and overlap hints. The UI states that no information is independently verified and nothing is saved or sent to Groq.

## Privacy and integrity

- **No raw fact content returned by the audit.** The source databases are read under owner-controlled local UI. The audit profile contains only static source keys/status strings and numeric aggregates. All comparison strings are discarded after the call.
- **No personal memory or file paths sent to Groq.** The existing independent per-record opt-in stays OFF by default and is not touched.
- **No automatic correction or deletion.** An overlap count is not authorization to merge, delete, or replace anything. C3.2 correction workflow remains the sole explicit local edit path.
- **No implicit completeness claim.** Missing databases/tables and more than 256 matching rows are labeled; overlap counts in a truncated source cover scanned rows only.
- This milestone does not read \`character_context.db\` dialogues or cache Groq history. Those are not verified durable memory facts.

## Owner PowerShell QA

From local Windows repo, after fetching the C3.3 branch:

\`\`\`powershell
git fetch origin feature/h39-c3c-readonly-memory-audit
git switch --track origin/feature/h39-c3c-readonly-memory-audit
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\h39_c3c_memory_audit_qa.ps1
\`\`\`

The script runs **16 new read-only audit tests** with *temporary synthetic SQLite stores* (including checks for byte-identical source files before/after, scope restriction, permission guards, missing or corrupt DBs, timestamps, duplicate/preference heuristics, 256-row truncation, and no automatic file creation), then compiles Python and reruns the **106 previous tests** through the C3.2 script. **Target: 122/122 PASS. This has not yet been verified on the owner's machine.** The script doesn't compile C#; launching \`Start-Capri-Full.cmd\` will rebuild the desktop app on Windows.

## Manual Windows Settings acceptance (after green QA)

1. Start Capri, open **Settings → Capri Memory**; click **Audit asal & usia memori (hanya baca)**.
2. Verify all six source labels and numerical summaries appear, with no personal text in the report. Missing sources should read "belum tersedia"; an older record may show a ≥90-day update count.
3. Audit twice; ensure saved records, share status and revisions are unchanged. Check no database/permission is created when a source was absent.
4. Add/edit a synthetic **owner-entered** test fact via the existing separate review/confirm flow, then run audit to see the count change. Delete the test fact using the existing delete confirmation, not from the audit.
5. Verify nothing gets sent to Groq, no background search, no speaker/gesture behavior change. Audit must not operate while voice/desktop worker is busy.
6. If the audit says duplicates or possible conflict, do not treat that as truth. Review the old records explicitly before deciding whether to correct them.

## Remaining limitations and next work

- Counts use read-only snapshots; the UI must be refreshed to see intervening changes. On heavily concurrent or WAL-mode databases, live snapshots may differ; C3.3 does not perform background synchronization.
- Some legacy records lack attribution and timestamps; an unknown date is shown as **unknown**, not guessed.
- Lexical overlap ≠ factual equivalence. Two differently worded claims can still disagree; C3.3 deliberately does not run inference on private user memory.
- **C3.4:** owner-visible per-record provenance/age review and explicit stale-fact decisions, only after user accepts the aggregate read-only audit. Do not silently migrate between SQLite stores.
- **C4:** Avatar Night City camera preview/dock polish (gesture QA preserved).
- **C5:** voice latency and interruptibility improvements. Web Search stays maintenance-only.

**Release gate:** owner C3.3 QA + Settings UI acceptance required before merge or milestone closure.


## Windows QA feedback and WinError 32 correction — 2026-11-29

The owner ran `scripts/h39_c3c_memory_audit_qa.ps1` on Windows 11 and shared `Pasted text(20261129-124352).txt`. **The first run did not pass:** 16 new tests ran, reporting 11 errors and one skipped symlink test; the script stopped before running 106 previous regression tests. Several tests passed their functional assertions but errored while `tempfile.TemporaryDirectory` tried to remove open temporary `satou.db` / `capri_manual_context.db` files: **`PermissionError: [WinError 32]`**. The root cause was the **test-fixture's** `with sqlite3.connect(path) as db:` pattern, which commits or rolls back transactions but does **not** call `db.close()`. It was not evidence of a real user's database having been changed.

One separate functional failure occurred in `test_missing_individual_table_reported_not_created`: its synthetic `companion_facts` table omitted the `id` column, while the audit's bounded SQL queries sort by `id`. The audit correctly returned a generic unavailability error rather than silently inventing a result, but the test's expectation was incorrect for that malformed fixture.

**Committed corrections in the same C3.3 branch:**

- Replace all 10 short-lived test fixture connections with `with closing(sqlite3.connect(...)) as db, db:`. The inner SQLite transaction context commits/rolls back; the outer `contextlib.closing` closes the connection **before** temporary-directory cleanup on Windows.
- Give the partial-table test's `companion_facts` fixture a valid `id INTEGER PRIMARY KEY`; other missing tables remain genuinely absent.
- Explicitly require `id` in the audit's internal schema preflight for all four queried tables, and test that a table without its required ID fails closed. Avoid exposing SQLite error strings, raw facts or file paths in UI responses.

**Current gate:** these are source fixes, not verified owner results. Rerun the **same** PowerShell QA command after `git pull --ff-only`. **Target remains 122/122 PASS**, including earlier 106 tests; symlink test may be skipped on Windows without symlink privilege. Do not mark C3.3 accepted or proceed to live Settings audit before the owner returns green QA.


## Owner acceptance checkpoint — 2026-11-29

Owner's rerun of `scripts/h39_c3c_memory_audit_qa.ps1` after the Windows SQLite cleanup fix completed successfully: **16 C3.3 cases, 15 PASS, one SKIP** (Windows symlink creation privilege absent), followed by all **106 existing C3.2/C3.1/C2/C1/B regression tests PASS**. Final logs included `[C3.3] Offline provenance and companion QA PASS.` This represents **121 passed, 1 skipped, 0 failed**; do not claim 122 executed PASS.

Owner then launched `Start-Capri-Full.cmd`; desktop build launched with existing non-fatal `CS0649 receiveFacts` and Python requests compatibility warnings. Capri Memory logs include `action=audit stage=audit result=accepted`, `prepare_add → confirm`, a second `audit`, and `prepare_add → cancel` — all acknowledged successfully.

Owner copied the visible read-only audit report: **7 scanned** records (1 manual Capri, 2 shared library, 1 character Capri library, 3 legacy owner; no legacy Capri/unscoped entries). All 7 records were updated within 30 days. **0 exact cross-source overlap groups, 0 possible preference oppositions, 0 missing sources, 0 truncated sources**. These are heuristic summaries only and **not independent confirmation of factual truth**. Nothing in the report indicates an automatic memory write, migration, or cloud export.

**C3.3 status: accepted at Windows offline QA and tested native Settings audit/add/cancel scenario.** Remaining limitations: symlink enforcement untested due to OS permission, future-dated/aged real-world snapshots not exercised beyond synthetic tests, and any other memory review improvements reserved for later C3.4. Proceed to C4 Camera Preview and avatar UI polish while preserving accepted gesture control.
