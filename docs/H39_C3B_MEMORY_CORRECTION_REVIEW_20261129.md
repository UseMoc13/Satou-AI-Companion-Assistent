# H39-C3.2 — Review-First Owner Corrections for Capri Memory

Date: 2026-11-29 (Asia/Jakarta)
Base: `feature/h39-c3a-memory-fact-validation`
Branch: `feature/h39-c3b-memory-correction-review`
**Status: candidate; C3.2 PowerShell and Windows GUI tests pending.**

## Prior C3.1 checkpoint

The owner's Windows log `Pasted text(20261129-122538).txt` confirms `h39_c3a_memory_qa.ps1` completed **92/92 PASS**: 13 C3.1 tests, 79 earlier regressions, final green marker. No GUI memory-control acceptance was supplied yet.

## Goal

Keep Capri a privacy-first desktop *assistant and companion*. A manually saved fact can be corrected only after the **owner selects the existing record, enters replacement text, sees old/new side by side, and deliberately clicks Konfirmasi**. Neither Capri's cloud model nor a memory verifier silently overwrites data.

## Implementation

1. New local operation `prepare_replace` in `satou/memory/capri_manual_consent_h39ne1e7k.py`, schema-bound to `record_id`, `revision`, and `subject`. The current record's kind is looked up from the Capri-only local DB; the user cannot spoof a new category.
2. Preview verifies subject privacy and C3.1 uncertainty/volatile/conflict policy against **other** facts, excluding the explicitly selected row. This lets an owner correct `Aku suka kopi` to `Aku tidak suka kopi` without being blocked by the very fact being replaced. Conflicts with unrelated rows remain blocked. The preview carries the exact old/new subjects and a one-time confirmation token/challenge, with 120-second expiry.
3. The confirm step rechecks the record's revision and current conflicts *within BEGIN IMMEDIATE*, checks duplicate fingerprints and deleted-record tombstones, then changes **only** that row; preserves ID, category and original creation time, updates the revision and timestamp.
4. Corrected memories **always reset share_with_groq to 0**, even when the old version was shared. The global Groq opt-in is not silently switched on or off. Data already sent to Groq cannot be retroactively retrieved.
5. Fixed-message `satou/memory/capri_memory_messages_c3b.py` gives understandable Indonesian explanations for uncertain facts, transient facts, preference conflicts, stale revisions, token expiry and duplicates. The engine does **not** echo raw exception text, memory content, credentials, SQL or traceback to the UI.
6. `apps/satou-desktop/SettingsForm.CapriMemory.cs` adds **Koreksi memori terpilih · tinjau dulu** below the Add button. Owner selects a row, types the new content in the same text box, clicks Koreksi, reviews both the old/new text and Groq-permission revocation warning, then clicks the explicit native Konfirmasi button. ESC, X or Batal do not modify memory. The existing list/share/revoke/delete UI stays available.

No migration of legacy `companion_facts`, Structured Memory, conversation logs, evidence-review records or other characters' private SQLite stores. No new cloud call, general web search, unsupervised fact extraction or background job.

## PowerShell-first QA

From the owner's Windows repo:

```powershell
git fetch origin feature/h39-c3b-memory-correction-review
git switch --track origin/feature/h39-c3b-memory-correction-review
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\h39_c3b_memory_qa.ps1
```

The C3.2 suite contains 14 new tests and reruns C3.1 (13) and C2/C1/B (79), for **106/106 targeted PASS**, plus syntax checks. These are **targets, not claimed results**. All tests use temporary SQLite. This script does not build WinForms; the user's `Start-Capri-Full.cmd` builds the desktop app on Windows, after PowerShell green.

## Manual GUI acceptance after tests

In Settings → Capri Memory, after Start-Capri-Full.cmd:

- Add `Aku suka kopi`, deliberately confirm, and refresh list.
- Select the stored record and type `Aku tidak suka kopi`; click **Koreksi memori terpilih**. Read old/new text in the native review dialog.
- Click **Batal** once: verify the prior fact still exists after refresh. Repeat and explicitly click **Konfirmasi**: verify the same record was updated, not duplicated.
- If the old memory had Groq permission, verify the **corrected** version is labeled **[LOKAL]**, and cannot be sent to Groq without a separate new approval.
- Enter `Mungkin aku suka kopi`, `Cuaca hari ini hujan`, and an exact contradictory preference against another stored row; check that visible status explains uncertainty/temporary data/conflict rather than an opaque generic error.
- Re-test list, revoke, delete, wrong-character prohibition, token expiry, and turn busy-state lock. Confirm normal companion chat/voice/gesture are unaffected.

**Privacy limit:** owner confirmation validates authorship, **not objective factual truth**. This flow does not automatically correct historical facts in other stores or revoke information already seen by Groq.

## Planned continuation after owner verification

- **C3.3 read-only cross-store provenance audit** before modifying any other memory schema; list record source, revision, owner review date and potential stale values without silently merging.
- **C4 Avatar/Camera Preview Night City polish**, preserving already-accepted gesture QA.
- **C5 Supertonic playback UX**, maintaining natural voice with explicit ability to stop long narrations.
- Web Search remains maintenance-only.

## Owner checkpoint — 2026-11-29 19:34 WIB

The owner reported **"sudah berhasil"** and supplied `Pasted text(20261129-123435).txt`. Their Windows PowerShell execution of `scripts/h39_c3b_memory_qa.ps1` completed with:

- C3.2 new owner-memory correction tests: **14/14 PASS**.
- C3.1 prior fact-integrity suite: **13/13 PASS**.
- C2/C1/B historical regression: **79/79 PASS**.
- Total **106/106 PASS**, including Python syntax checks, with final markers `[C3.1] Offline memory and companion QA PASS.` and `[C3.2] Offline memory correction QA PASS.`.

The owner then launched `Start-Capri-Full.cmd`. Their desktop log shows successful receipt/ACK for `list`, `prepare_add → confirm → recorded`, `prepare_replace → confirm → recorded`, and `prepare_delete → confirm → recorded`. Several additional `prepare_add` and `prepare_replace` actions were **rejected**, but the log only records status, not the user-visible reason, so do **not** assert they were all particular conflict or uncertainty scenarios.

A non-blocking compiler warning `SettingsForm.receiveFacts` CS0649 and a Python RequestsDependencyWarning still appear. No crash or failed build is shown. Groq desktop control was `enabled, ACK pending` in the startup log; nothing in this log establishes a fresh consented cloud-memory transfer. The log does **not** independently prove the user's manual cancel scenario, corrected record Groq-share revocation indicator, or all UI warning wording.

**Acceptance classification:** C3.2 offline suite **accepted (106/106)**; owner reports overall feature success and desktop **add/replace/delete operations observed**. Remaining individual GUI privacy/negative-case checks should be considered follow-up verification, not assumed.

**Next workstream:** C3.3 read-only cross-store memory provenance/age inventory; no migrations or automatic deletion. Keep search features maintenance-only and focus the companion roadmap.
