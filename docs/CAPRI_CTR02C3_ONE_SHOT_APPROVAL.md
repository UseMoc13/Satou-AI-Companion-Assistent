# CTR-02C3 — Durable one-time approval ledger

Status: local approval storage primitive and tests added. Not connected to the desktop UI, command dispatcher, or executor.

## Existing UI and consent audit

The existing Settings surface already has several distinct approval paths:

- BuildCapriLocalToolPermissions saves versioned standing grants to the owner's local .env after a confirmation dialog. It remains the existing broad-category consent path.
- Browser identity approval confirms one exact registered executable and stores a fixed identity receipt.
- Generic Launch entries require a local confirmation before a launch target is added to the owner-managed list.
- BuildCapriPcControl confirms PC session start/resume separately. Its Ask First / Manual preference does not itself grant tool actions.
- ciae_app_approval_h41.py issues an in-process executable identity receipt only after trusted local confirmation. Its own module documentation says it is not wired to chat, voice, Settings, or model dispatch.
- capri_local_tool_consent_h36c7b.py remains authoritative for live consent and revocation.

These mechanisms have different scopes and must not be collapsed into a new global consent switch. The CTR-02C3 ledger does not replace or mutate any of them.

## Ledger contract

issue_approval(...) accepts only a canonical tool ID, bounded request ID, trusted ValidatedScope, literal confirmed=True, and a bounded TTL (1–120 seconds). It returns an opaque random handle; it does not return ApprovalEvidence directly.

The trusted local UI must display the exact tool, target, and action summary and call the issuer only after the owner confirms. Chat text, voice text, model output, gesture IDs, and a generic Settings save are not approval evidence.

consume_approval(...) checks the exact request/tool/scope/policy/mode tuple and atomically marks the opaque handle consumed inside a SQLite BEGIN IMMEDIATE transaction. It returns CTR-02C2 ApprovalEvidence only after the durable consume commits. A second consume fails. Wrong-binding attempts do not consume the rightful handle. revoke_approval(...) deletes a pending unconsumed handle when a local confirmation flow is cancelled.

The local ledger stores only a SHA-256 hash of the random bearer handle plus bounded binding metadata and expiry. It does not store command text, screenshots, clipboard content, window titles, or other user data. The database is under the local project data directory, rejects symlinked paths, uses SQLite full synchronous writes, and fails closed for corrupt/unsupported stores.

## Important limitations

- This is a storage/evidence primitive, not a secure UI boundary by itself. The caller of issue_approval must be a trusted local UI adapter; the current desktop-to-Python bridge still needs a dedicated authenticated request/response contract before wiring.
- The ledger is not an alternative to existing consent. CTR-02C2 evaluation still requires live consent, the exact legacy group grant, the command-specific grant, and trusted target scope.
- The returned evidence is request-bound and time-limited. Runtime must consume it immediately before dispatch, then re-evaluate consent and policy immediately before execution. For workflows, the plan receipt authorizes the approved plan envelope only; each child action still needs its own policy and live-permission check.
- A consumed approval is intentionally not restored if a later permission check or dispatch fails. This avoids accidental replay; the user must issue a new approval.
- No C# dialog, IPC endpoint, dispatcher integration, or tool execution behavior changes in this stage.

## Test command

py -3.12 -m unittest tests.test_capri_command_approval_ctr02 tests.test_capri_command_permission_ctr02 tests.test_capri_command_policy_ctr02 tests.test_capri_common_windows_registration_ctr02 tests.test_capri_command_envelope_ctr02 tests.test_capri_command_intent_ctr02 tests.test_capri_modular_dock tests.test_audio_bank_runtime_guard -v

Actual native Windows validation: 93 tests ran successfully (79 baseline + 14 ledger tests); one symlink-specific test was skipped because symlink creation was unavailable on that Windows account.
