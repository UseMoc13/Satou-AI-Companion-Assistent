# H39-NE1E.6A — Local Terminal Correction Receipts & Append-Only Decision History

Date: 2026-11-28  
Branch: `feature/h39-ne1e6a-trusted-terminal-correction-ledger`  
Base: `feature/h39-ne1e5-supersession-policy-shadow`  
Status: **Windows checkpoint ACCEPTED on 2026-11-28**. Focused 36/36 OK; H39 783 tests (1 skipped) OK; full Python 5236 tests (6 skipped) OK; desktop .NET build succeeded (one unrelated CS0649 warning).

## Baseline accepted from owner Windows log

- H39-NE1E.5 focused: **41/41 passed** after casefold hotfix.
- H39 regression: **747 tests, 1 skipped, OK**.
- Entire Python: **5,200 tests, 6 skipped, OK**.
- These verify the existing synthetic policy contract; they do **not** establish production memory accuracy.
- The supplied latest Windows log did **not** repeat the .NET build, so the most recent .NET build remains the previously verified NE1E.4 baseline.

## What this milestone implements

A separate local-only workflow records **human-reviewed decisions** about a specific contradictory pair:

- Old: user-owned `companion_facts` record of key `project` or `likes`.
- Proposed updated source: `managed_memory` record with scope=`shared`, character=`''`, category=`project` or `preference`.
- Both must have matching complete named subject and opposite *current* statuses according to the existing NE1E.3a conservative detector.
- Old and new **source snapshots** are SHA-256-bound to their exact row id, owner, category, content, title and `updated_at`. At commit, both records are reread inside `BEGIN IMMEDIATE`; any intervening edit rejects the confirmation.
- A direct **interactive local terminal** shows both exact memory statements. A fresh random challenge must be typed exactly. Piped/non-TTY invocations cannot confirm or revoke through the CLI.
- The resulting decision is recorded as a `confirm` event in a **new table**, never an overwrite of either memory source.
- A separate second challenge can append a `revoke` event for an active confirmation; history is preserved for local review.
- Duplicate active decisions about the same legacy fact, repeated revocations, ambiguous same-prefix subjects, project-phase mismatches, and non-user/cross-character scope are denied.
- Append-only SQLite triggers reject ordinary `UPDATE` or `DELETE` of ledger events. These are consistency controls, **not protection against an administrator or someone able to modify the whole SQLite database**.

The table stores only record IDs, opaque receipt tokens, fixed category enums, version fingerprints and times. It stores **no new raw memory text**. The source memory tables already contain their original user-authored text and are unchanged.

## Strictly NOT implemented

- No production direct-recall precedence change, prompt rewrite, automatic corrections, or hidden memory migration.
- No source row overwrite, deletion, hiding, reordering or automatic supersession.
- No Groq/cloud payload, no Ollama calls, no model-origin approval, no voice-origin approval, no screen reading and no new tool permissions.
- No real desktop Settings UI yet. This checkpoint requires a **separate local PowerShell terminal**.
- No cryptographic identity attestation. `isatty` and typed challenge are an interactive workflow guard, **not a general security boundary**; direct Python API access must never be treated as an authenticated human.
- SHA-256 snapshot binding is a consistency check, **not a full database revision counter**. Reverting all fields to the exact same previous values is outside this first version's ABA guarantees.
- Event timestamps indicate *when the decision was recorded*, not when a personal fact became true in the real world.
- Do not advertise this milestone as having fixed wrong memory answers. It records decisions only.

## Added files

- `satou/memory/trusted_correction_h39ne1e6a.py`
- `tests/test_h39ne1e6a_trusted_correction_ledger.py`
- `docs/H39_NE1E6A_TRUSTED_TERMINAL_CORRECTION_LEDGER_20261128.md`

No existing source files or runtime/desktop dispatch were modified.

## Windows validation — first use only with TEST databases

**Do not point the first QA invocation at your actual memory database.**
Tests create temporary fictional SQLite stores; no real personal facts are needed.

```powershell
# From repository root, after closing desktop/voice processes:
git fetch origin
git switch --track origin/feature/h39-ne1e6a-trusted-terminal-correction-ledger

python -m unittest discover -s tests -p "test_h39ne1e6a_trusted_correction_ledger.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Expected NEW unit-test count: **36**. If no other test changes occurred,
H39 target is **783**, full Python target **5,236** (plus existing skips).
These counts are **verified Windows outcomes** in the owner log `Pasted text(20261128-161715).txt` (the corresponding NE1E.6A branch).

A portable Linux/container smoke run against a synthetic test SQLite database
verified the confirmation, duplicate-block, revocation and re-confirm paths;
36 new tests passed locally with stubbed existing-store dependencies. The
Windows test suite above is the authoritative repository-integrated check.

## Optional manual usage AFTER QA (advanced, local terminal only)

First back up your actual SQLite file. Obtain old/new record IDs from the
existing local memory UI. Supply the correct database path yourself; there is
no assumed default path and no automatic discovery of private files.

```powershell
# Example: replace <LOCAL_DB> and IDs with YOUR local test fixture.
python -m satou.memory.trusted_correction_h39ne1e6a --db "<LOCAL_DB>" preview --old-id 1 --new-id 2 --subject Atlas
python -m satou.memory.trusted_correction_h39ne1e6a --db "<LOCAL_DB>" confirm --old-id 1 --new-id 2 --subject Atlas
python -m satou.memory.trusted_correction_h39ne1e6a --db "<LOCAL_DB>" history
python -m satou.memory.trusted_correction_h39ne1e6a --db "<LOCAL_DB>" undo --receipt <RECEIPT_FROM_HISTORY>
```

The console preview shows user-authored local memory text **on the console**
so the human can verify both claims. Do not paste this output in issue
reports or send screenshots to cloud services. A `--subject` argument may
appear in local PowerShell command history, so **do not use secret labels**.
The `confirm` and `undo` actions refuse noninteractive stdin/stdout.

Cancel (or enter anything other than the exact displayed challenge) to record
nothing. `history` shows opaque receipt/record IDs and timestamps but no
source content. A confirmation never changes Satou's or Capri's actual reply.

## NE1E.6B follow-up

1. Provide a trusted desktop **Settings > Memory Correction** interface with
   explicit selection, preview, confirm/cancel, review and revoke.
2. Bind each receipt to the actual UI owner/session, not any synthetic or
   model-generated receipt. Add cancellation-on-close, character switch,
   desktop restart and stale-source concurrency tests.
3. Add robust per-source revision counters / ABA protection (not only hashes),
   versioned memory content history and user-controlled data deletion/export.
4. Resolve true chronology versus correction; do not assume newer edit == true.
5. Only after acceptance and private local evaluation consider a separate,
   optional change to the deterministic direct-recall precedence.