# H39-NE1E.7J.3 — Synthetic SQLite Consent Ledger (Offline)

Date: 2026-11-29
Branch: `feature/h39-ne1e7j3-synthetic-consent-ledger`
Base: `feature/h39-ne1e7j2-terminal-consent-prototype`
Status: OWNER WINDOWS INITIAL QA 27/29 PASS (2 TEST CLEANUP ERRORS); J3A WINDOWS CLEANUP FIX COMMITTED; RETEST PENDING; NOT PRODUCTION

## Owner acceptance of H39-NE1E.7J.2

From owner's Windows PowerShell transcript:
- Checkout of `feature/h39-ne1e7j2-terminal-consent-prototype` successful.
- **24/24** J2 focused unit tests PASS.
- Interactive n01 demonstration: fixed `Aku punya proyek Rainfall.`, preview `proyek Rainfall` → user `UBAH` → `Rainfall` → `SIMPAN` in RAM, cloud permission declined with Enter, then `HAPUS`.
- Last counters: `pending=0 local_confirmed=0 groq_share_opted_in=0 tombstones=1 database_writes=0 cloud_requests=0`.
- J2 is accepted as an **isolated terminal consent UX checkpoint**, not as production UI authentication, persistent storage or a live Groq memory manager.

## Why J3 and what it does

J2 proved lifecycle decisions in RAM. J3 adds a **separate, durable SQLite consent state machine** restricted to **fixed synthetic H39-7H test cases** and a **temporary test DB only**, to validate restart-safe permission handling before touching Capri's actual DB.

New module: `satou/memory/synthetic_consent_ledger_h39ne1e7j3.py`.

- `SyntheticConsentLedger` requires `explicit_synthetic_test=True`, fixed DB name `h39_ne1e7j3_synthetic_only.sqlite3` in an **existing nested directory beneath Python's system temp root**. It rejects arbitrary/production paths, missing opt-in and direct symlink DB paths.
- Never opens `satou.db`, `managed_memory`, existing memory suggestions, chat transcripts, files, tools or camera.
- Owns exactly two tables: `j3_consent_records` and `j3_tombstones`, without changing existing SQLite tables or migrations.
- `persist_from_local_review` requires a J2 `LocalSyntheticConsentController`-confirmed record, exact action `PERSISTIR SIMULASI`, matching fixed-source fingerprint, fixed case identity, bounded subject span and valid category. An unconfirmed candidate or record with previously granted J2 cloud permission is rejected.
- Persistent records have `character='capri'`, with cloud sharing default **OFF**. A separate exact action `BAGIKAN KE GROQ` is needed to toggle the local permission flag.
- `grant_cloud`, `revoke_cloud` (`CABUT IZIN`) and `delete_local` (`HAPUS`) each require the current **revision and exact preview digest**. SQLite `BEGIN IMMEDIATE` protects against stale concurrent updates. Stored state survives reopening the same test DB.
- Deletes remove the active record, retain a tombstone keyed by fixed synthetic case ID and prevent re-add within the isolated DB. `PRAGMA secure_delete=ON` is set, **not a cryptographic erasure guarantee** and does not erase existing backups or copies.
- A confirmed local record does not implicitly authorize cloud. The flag is a policy demonstration: **no outgoing Groq request exists**, and no production cloud payload can be assembled from this module.
- The database and table are not encrypted. It must remain restricted to synthetic demo data until a separate security/production design is reviewed.
- The action words and preview checks are **not a trusted Windows desktop click proof**. A future host must authenticate caller/session/action origin; do not expose these methods to AI tool calls or arbitrary IPC.

New CLI: `scripts/demo_synthetic_consent_ledger_h39ne1e7j3.py`.

- Fixed `n01` and `a01` cases only, direct terminal keyboard, `--interactive` required.
- Preview → `SIMPAN`/`UBAH`/`TOLAK` → extra `PERSISTIR SIMULASI` → create SQLite in `TemporaryDirectory` → reopen fresh ledger → separate Groq flag → optional revoke/delete → report bounded counts.
- Temp DB deleted automatically as soon as the demo exits; it **demonstrates persistence over connection reopen only, not multi-day persistence**. The library itself can reopen the same existing temporary DB while it exists.
- Default noninteractive invocation reads no keyboard, creates no DB and does no cloud request.

New `tests/test_h39ne1e7j3_synthetic_consent_ledger.py`: **29 synthetic-only offline regression tests**, covering file path restrictions, source provenance, duplicate prevention, independent consent, restart, stale/replayed preview rejection, tombstones, deletion, cloud default OFF, CLI end-to-end keyboard paths, and no accidental production memory/API references.

## Owner Windows QA and J3A cleanup correction (2026-11-29)

The owner ran Windows Python 3.12 tests on J3 and supplied `Pasted text(20261128-195117).txt`.

- **J3 focused 29 tests: 27 pass, 2 error**, specifically `test_delete_removes_synthetic_subject_and_leaves_tombstone` and `test_no_existing_managed_memory_tables_created`.
- **J combined 71 tests: 69 pass, the same 2 errors.**
- **I regression 40/40 pass**.
- Error trace: `tempfile.TemporaryDirectory.cleanup` encounters Windows `PermissionError [WinError 32]` while unlinking the SQLite temp file. These failures occur during fixture cleanup, not SQL assertion or consent decision.
- The two tests contained `with sqlite3.connect(self.path) as db/connection:`. Python's `sqlite3.Connection` context manager manages transactions only; **it does not close the underlying connection on context exit**. Windows will keep the file locked while a connection exists, even if tests already finished reading.
- Fix in J3A: use `contextlib.closing(sqlite3.connect(...))` for BOTH direct inspection probes. All existing assertions remain. Add `test_direct_schema_probe_does_not_lock_temp_db_for_cleanup` to explicitly unlink the DB after a read-only schema probe.
- J3A now contains **30 focused tests** (previous 29 + 1 new test). A passing result on Windows is **NOT YET confirmed**.
- J3 CLI interactive demo succeeded: `UBAH` `proyek Rainfall`→`Rainfall`, `SIMPAN`, `PERSISTIR SIMULASI`, `REOPEN_OK share_with_groq=false revision=1`, declined cloud sharing, `HAPUS`; final `active=0 share_opted_in=0 tombstones=1 cloud_requests=0 production_memory_writes=0` and `TEMP_SQLITE_REMOVED`.
- The report demonstrates successful synthetic consent workflow; J3A fix addresses Windows test resource cleanup. No actual user memory/production DB/cloud access was changed.

Retest on branch `feature/h39-ne1e7j3a-windows-sqlite-cleanup-fix`:

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1e7j3a-windows-sqlite-cleanup-fix
python -m unittest discover -s tests -p "test_h39ne1e7j3_synthetic_consent_ledger.py" -v
python -m unittest discover -s tests -p "test_h39ne1e7j*.py" -v
python -m unittest discover -s tests -p "test_h39ne1e7i*.py" -v
```

Expected when fixed: **30/30 J3A** focused tests, **72/72 J** regression tests, **40/40 I** tests. These are targets, not measured outcomes.

## Windows acceptance

At project root, execute:

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1e7j3-synthetic-consent-ledger

python -m unittest discover -s tests -p "test_h39ne1e7j3_synthetic_consent_ledger.py" -v

# Existing checkpoint regression (24 + 18 + 11 + 29 tests):
python -m unittest discover -s tests -p "test_h39ne1e7j2_terminal_consent_prototype.py" -v
python -m unittest discover -s tests -p "test_h39ne1e7j1_review_required_shadow.py" -v
python -m unittest discover -s tests -p "test_h39ne1e7i3_subject_span_diagnostics.py" -v
python -m unittest discover -s tests -p "test_h39ne1e7i_groq_memory_shadow.py" -v
```

Optional hands-on test with **zero** Groq requests, **zero production** DB writes:

```powershell
python -m scripts.demo_synthetic_consent_ledger_h39ne1e7j3 --case n01 --interactive
```

Suggested exact inputs:

1. `UBAH`
2. `Rainfall`
3. `SIMPAN`
4. `PERSISTIR SIMULASI`
5. Press Enter to decline cloud sharing
6. `HAPUS`

Expect `REOPEN_OK`, `SHARE_FLAG_ONLY=false`, `LOCAL_SYNTHETIC_RECORD_DELETED`, `active=0`, `share_opted_in=0`, `tombstones=1`, `cloud_requests=0`, `production_memory_writes=0`, and `TEMP_SQLITE_REMOVED`.

Another optional scenario: `SIMPAN` → `PERSISTIR SIMULASI` → `BAGIKAN KE GROQ` → `CABUT IZIN`; confirm final share_opted_in=0 and cloud_requests=0. **These are local flag toggles only.**

## Pending decisions and roadmap

- **7J.4 Trusted native Windows confirmation UI + authenticated IPC** should be implemented next with stronger user-action provenance (not just action strings), epoch/generation binding, per-character isolation, cancellation, token expiry and same-click replay protection.
- **7K real Capri memory ingestion + durable user permission** only after UI/IPC and local privacy controller test; separate schema migration, backup, audit, and explicit owner approval. Never copy Satou tool data into Capri cloud context.
- Outgoing Groq memory retrieval (7K+) must recheck individual permission and redaction on every call, be fail-closed if revoked, and never imply ZDR makes text invisible to Groq.
- After prompt/subject extraction policy updates, evaluate on new held-out Indonesian synthetic data; existing 7H is no longer a blind set.

This is a **storage/permission simulation checkpoint**, not a working personal-memory feature. Tests have been committed but not yet executed by the owner on Windows.
