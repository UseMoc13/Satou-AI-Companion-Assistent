# CTR-02C3 — Trusted local UI bridge

Status: authenticated managed-child request/decision transport, a local WinForms confirmation dialog, and an owner-side adapter to the durable SQLite ledger are implemented. This is not CTR-02D runtime dispatch integration.

## Existing path audit

The existing ChatPanel `tools.prepare` / `tools.decision` path is a separate legacy `SafeToolRegistry` + `ToolPermissionGateway` flow. It is not reused for CTR-02C2 command permissions because it has different tool IDs, preview payloads, and approval semantics. Existing PC Control's `pc.action.*` flow is also kept separate.

The new bridge uses the existing private managed VoiceFeed stdio channel, but has its own per-launch challenge and packet type. It does not create another process, pipe, consent store, or dispatcher.

## Wire contract

- Python creates a fresh 256-bit random `SATOU_CAPRI_COMMAND_APPROVAL_NONCE` only for a managed Capri child when Assistant is enabled. The value is inherited by that child only and is never sent in the prompt.
- Python publishes `capri.command.approval.prompt` with an opaque approval ID, a random 128-bit decision token, the original command request ID, canonical tool ID, validated scope kind/key, approval mode, and a 1–120 second expiry.
- WinForms validates the exact packet schema and shows a modal local dialog. The dialog has only `IZINKAN SEKALI` and `BATAL`; closing, Escape, or timeout means denial. It does not offer a remember/standing-grant option.
- WinForms returns `capri.command.approval.decision` with the nonce, approval ID, decision token, literal boolean, and fixed Capri identity.
- VoiceFeed validates the nonce and strict packet schema on its reader thread, then only queues the event. The VoiceEngine owner loop matches it to the exact pending request and feed identity before the bridge can call `issue_approval(..., confirmed=True)`.
- Python returns a bounded result status. The UI never receives the durable ledger handle.

## Trust and lifecycle rules

- A prompt can only be created by owner-side code with a canonical policy tool ID and a trusted `ValidatedScope`. The UI does not accept command text, paths, arbitrary URLs, shell arguments, or model-supplied execution targets.
- A valid wire decision is not enough by itself. The owner-side bridge also checks the pending approval ID, exact decision token, same live VoiceFeed object, current owner availability, and expiry.
- A wrong token or different feed cannot consume the pending prompt.
- Denial, expiry, cancellation, voice/chat interruption, character switch, PC/gesture activity, and other independent owner paths clear pending approvals. Unclaimed handles are revoked on cancellation or expiry.
- The bridge returns an opaque `ApprovalHandle` only to the owner runtime through `_take_capri_command_approval`. It does not consume the handle or execute a command.
- CTR-02D must call `consume_approval` immediately before dispatch, then re-check current live consent, command grant, source, policy and target scope. Workflow child steps still require their own checks.
- The existing `capri_local_tool_consent_h36c7b.py` remains the source of live consent and revocation. This bridge does not modify standing grants or Settings consent.

## Important limitation

The owner API is ready for a future trusted command adapter, but no CTR-02A/B intent currently calls `_begin_capri_command_approval` and no action is dispatched through this bridge. The UI bridge must therefore not be described as end-to-end command execution or as an active replacement for existing tool flows.

The nonce protects the intended managed child channel and request binding. It is not a defense against malware or a process already running with the same user's full privileges.

## Tests

New focused tests:
- `tests.test_capri_command_approval_wire_ctr02`
- `tests.test_capri_command_approval_bridge_ctr02`

Combined Windows regression command:

```bat
py -3.12 -m unittest tests.test_capri_command_approval_wire_ctr02 tests.test_capri_command_approval_bridge_ctr02 tests.test_capri_command_approval_ctr02 tests.test_capri_command_permission_ctr02 tests.test_capri_command_policy_ctr02 tests.test_capri_common_windows_registration_ctr02 tests.test_capri_command_envelope_ctr02 tests.test_capri_command_intent_ctr02 tests.test_capri_modular_dock tests.test_audio_bank_runtime_guard -v
```

Expected count after the prior 93-test C3 baseline: 114 tests. This is a target until run on the user's native Windows environment. Also build the .NET desktop project because the new WinForms files are compiled into the application.
