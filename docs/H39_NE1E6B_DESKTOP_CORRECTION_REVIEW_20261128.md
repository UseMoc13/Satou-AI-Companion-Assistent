# H39-NE1E.6B — Local Desktop Memory Correction Review

Date: 2026-11-28
Base: feature/h39-ne1e6a-trusted-terminal-correction-ledger
Branch: feature/h39-ne1e6b-desktop-correction-review
Status: committed for Windows owner QA; DO NOT mark production accepted yet.

## Confirmed baseline

The owner retested NE1E.6A on Windows with:
- Focused: 36/36 OK.
- H39: 783 tests OK, 1 skipped.
- All Python: 5236 tests OK, 6 skipped.
- Desktop .NET 10 Windows build succeeded, with only pre-existing CS0649 SettingsForm.receiveFacts warning.

Synthetic tests do not prove memory truth or standalone desktop manual consent.
All NE1E.6B counts below are targets only until new owner QA.

## Scope

The new Settings page **Memory Correction** is available in the existing Memory & Persona category of managed Satou/Capri. It allows owner interaction without asking a local AI model or Groq to arbitrate conflicting memories.

1. Load a strictly bounded inventory of user-owned legacy project/likes facts (up to 60) and SHARED curated project/preference entries (up to 24).
2. Select one record from each source, enter the explicit common subject and preview both original statements.
3. The Python owner validates scope, same named subject, current contradiction and existing NE1E.3a guards. The result returns only over the local managed GUI voice feed.
4. The owner displays a short one-time case-sensitive challenge. User types the displayed challenge in Settings; clicking Approve sends the exact text and an opaque token. Wrong text/token, expired 60-second session, wrong character, changed source, busy voice process or another active correction fail closed.
5. A confirmation writes only a local append-only correction decision event in memory_correction_events_h39ne1e6a, NEVER a source memory row.
6. Load history to review receipt/category; choose a confirm event and perform a distinct typed REVOKE challenge to append a revocation. Original event remains in history; subsequent fresh confirmation is possible.
7. Closing or switching away from the page clears displayed challenge and attempts to cancel owner state. Late prepare responses are discarded by the UI. Switching character clears the owner pending controller; desktop restart discards it by process lifetime.

## Security and limitations

- This page is reached from real WinForms Settings interactions. No normal chat, Qwen, Groq, STT, model instructions or assistant tool can author a correction.request through the typed dispatchers.
- Owner handler validates the **exact managed feed instance**, current character and IDLE voice phase before any operation. Only allowed payload keys/types, bounded Unicode byte length, and unique JSON keys are accepted.
- Server stores one pending challenge at a time per owner engine, valid for at most 60s and single use. Invalid approvals clear it, including replay and incorrect text.
- The typed challenge is NOT OS authentication, cryptographic identity attestation, or a defense against malicious local code with direct Python/SQLite access.
- Do not upload source text to a cloud LLM. IPC carries user memory content ONLY between the local Python owner and local WinForms process, similar to existing local Memory Library.
- No cloud provider calls, Ollama calls, system tools, screen capture, microphone recording or new tool authorizations.
- No DB migrations, alteration, deletion or hiding of original legacy/managed rows; only the separate append-only decision table can be added after a confirmed correction. No AI answer precedence change.
- Source rows are compared by snapshot hashes with SQL transaction locking. This is NOT a complete ABA-resistant revision system; changed-back content can produce the same snapshot hash.
- The correction ledger does not implement user authentication or multi-user security. Keep backups of the database and use a trusted Windows account.
- The GUI does not yet provide per-event content diff history or permanent disposal of personal memory copies. Adding these requires a distinct privacy-focused milestone.
- No auto-selection of the true memory. A later edited timestamp is not proof the new content is true.
- The direct CLI correction path from NE1E.6A remains available; this new flow does not change it.

## Files

New:
- satou/memory/correction_gui_h39ne1e6b.py
- tests/test_h39ne1e6b_desktop_correction_review.py

Modified:
- satou/desktop_bridge/voice_feed.py (typed request validator, callback and bounded result)
- satou/cli.py (register GUI correction callback)
- satou/voice/engine.py (idle/feed/character scope and owner controller)
- apps/satou-desktop/AvatarForm.cs (Settings callback, result dispatch, bounded exception)
- apps/satou-desktop/SettingsForm.cs (Memory Correction page)
- docs/H39_NE1E6A_TRUSTED_TERMINAL_CORRECTION_LEDGER_20261128.md (Windows checkpoint)

## Windows QA

Use a normal Windows PowerShell terminal from repository root. DO NOT conduct first manual correction against personal SQLite data. Focused tests use temporary fictional SQLite files.

    git fetch origin
    git switch --track origin/feature/h39-ne1e6b-desktop-correction-review
    python -m unittest discover -s tests -p "test_h39ne1e6b_desktop_correction_review.py" -v
    python -m unittest discover -s tests -p "test_h39*.py" -v
    python -m unittest discover -s tests -q
    dotnet build apps/satou-desktop/Satou.Desktop.csproj

New targeted cases: 29. Expected H39 test count: 812, with 1 skipped. Expected full Python: 5265, with 6 skipped. These are forecasts, not observed Windows results.

## Additional manual QA using only fictional memory

After all automated checks pass, back up the application state. Use an existing managed desktop voice session, Settings > Memory Correction. Never use your real secrets or private names in test fixtures.

- Ensure a fictional old user.project record says Project Atlas is still active and a shared curated project Atlas record says it is finished, in a disposable test memory.db.
- Load, select IDs, type "Atlas", review. Confirm nothing changes before typing the exact confirmation.
- Type wrong challenge; ensure no event, and a new review is needed.
- Repeat and confirm; history receives one confirm, original sources remain present and unchanged, and actual chat memory answer is still the existing one.
- Revoke in separate review and type the second challenge. History now contains confirm and revoke. Repeating revoke is denied.
- Try stage-specific two projects, unrelated subjects, an idle-to-recording transition, changing character, closing Settings, and editing a source between preview and confirmation. Every unsafe transition must abstain, not guess.
- If anything crashes or unexpectedly edits original content, stop and attach a *redacted* QA log; never paste raw personal memory or API keys.

## Next acceptance gate

Manual desktop testing on a disposable DB must demonstrate native UI is usable, no stale approvals survive page switches or restarts, and original source rows stay untouched. Only after green owner QA can we plan a separate optional direct-answer reconciliation mode with explicit reversible user preferences.
