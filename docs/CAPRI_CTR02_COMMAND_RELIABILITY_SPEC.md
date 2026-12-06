# Capri CTR-02 — Advanced Command Reliability

Status: implementation in progress  
Baseline: `feature/capri-ctr-01-tool-reliability`  
Target runtime: Windows 11, Python 3.11–3.12, .NET 10 desktop  
Owner-selected configuration: Advanced scope; voice, text, gesture and dock inputs; per-command permission.

## Goals

1. Make `Capri, ...` a consistent command envelope across voice, typed chat and dock input.
2. Treat gesture events as typed, fixed identifiers, not generated free-form instructions.
3. Resolve one canonical intent independent of input modality.
4. Keep intent recognition, permission, approval, execution and feedback as separate stages.
5. Support bounded multi-step workflows with per-step validation, cancellation and truthful results.
6. Keep private desktop context and execution local. No screenshot, OCR, clipboard, microphone payload, local memory or device state is sent to Groq.
7. Preserve existing deterministic parsers, registered tool contracts, local consent receipts, H16 guards and current command routes.

## Non-goals for the first increment

- No new OS action is enabled by this contract-only change.
- No model is allowed to invent a tool, target, path, executable, URL or permission.
- No automatic execution of unknown paraphrases.
- No cloud fallback for local commands.
- No change to existing gesture mappings or dock UI until the common envelope and permission boundaries are tested.

## Pipeline

`InputAdapter -> CommandEnvelope -> IntentResolver -> CanonicalIntent -> PermissionPolicy -> Approval -> Executor -> ExecutionReceipt -> CapriFeedback`

### Input adapters

- Voice: local STT produces text; command parsing requires an explicit Capri prefix. Transcript confirmation is not execution approval.
- Text: typed chat accepts an explicit Capri prefix; non-command text remains ordinary conversation.
- Dock: dock presets submit the same canonical command IDs or explicit prefixed text; UI labels are never authority.
- Gesture: sends a fixed, validated gesture/intent identifier. Gesture input cannot carry arbitrary command text or bypass permissions.

### Command envelope

The first increment implements a pure, side-effect-free envelope parser:
- Accepts `Capri, ...`, `Capri ...`, `Hey Capri, ...` and `Hey Capri ...`.
- Case-insensitive prefix, Unicode NFC, bounded text and strict control-character rejection.
- Preserves the body as user-authored content; does not infer an intent or execute anything.
- Rejects missing prefix, empty body, overlong input, malformed request IDs and unsupported source types.
- Gesture envelopes carry only a bounded identifier.

### Intent resolution

Resolution order:
1. Exact existing command aliases and deterministic parsers.
2. Existing registered local intent parsers and bounded typed workflows.
3. Local review-only proposal for supported unknown language, if separately enabled.
4. Abstain and retain ordinary chat for everything else.

A proposal is never a permission grant. A mismatch, condition, negation, ambiguous target or unsupported action must abstain or request clarification.

### Permission policy

Permissions are local, versioned, revocable and scoped to a canonical command ID plus validated parameter scope. Each command declares:
- risk tier: read-only, reversible, sensitive, destructive;
- allowed input sources;
- required permission key/version;
- parameter schema and target allowlist;
- approval mode and expiration;
- cancellation and verification policy.

Permission is checked immediately before dispatch and again at each workflow step. Revocation, mode changes, timeout, cancellation or identity mismatch fail closed. A permission to launch an app does not imply permission to close it, read its content, modify files or use its network features.

### Approval defaults

- Read-only local status: explicit per-command grant; no broad desktop observation.
- Reversible controls (volume, media, window minimize): explicit command grant; user can revoke at any time.
- Sensitive actions (lock, close app, clipboard access, screenshot/OCR, file operations): permission plus per-action approval according to the command policy.
- Destructive or power actions (delete, shutdown, restart): fresh confirmation for each execution; no standing approval.
- Multi-step workflows: preflight every step, show a concise plan, approve the plan, re-check permission before every step, stop on first failure unless a workflow explicitly supports safe continuation.

### Execution receipts and feedback

Use finite result states: `succeeded_verified`, `dispatched_unverified`, `awaiting_approval`, `denied`, `cancelled`, `failed`, `abstained`.
Capri must not claim success from a dispatch-only result. Report which step failed without exposing private payloads in logs. Never retry a non-idempotent action automatically.

## Command families (planned)

- System: volume, mute, brightness, lock, power.
- Media: play/pause, next/previous, media volume, overlay visibility.
- Applications/windows: launch, focus, minimize, maximize, restore, close with approval.
- Screen: screenshot, OCR, text finder; local-only and separately permissioned.
- Companion: avatar visibility/mode, gesture session, microphone, expression, quiet mode.
- Productivity: clipboard, notes, reminders with narrow data scopes.
- Workflow: bounded sequences, maximum four steps initially, explicit plan approval, per-step cancellation and result receipts.

The family list is a roadmap, not a statement that all actions already exist.

## Delivery increments

### CTR-02A — envelope and source normalization
- Pure parser for voice/text/dock prefix envelopes and typed gesture identifiers.
- Unit tests for prefix variants, malformed input, source isolation and Unicode.
- No runtime dispatch changes.

### CTR-02B — canonical intent and alias expansion
- Audit current aliases and registered parsers.
- Add variants only when they map to an existing canonical intent.
- Keep unknown, negative, conditional and ambiguous input out of execution.

### CTR-02C — permission catalog
- Reuse and extend existing local consent infrastructure; do not create a parallel grant store.
- Introduce per-command risk/source/parameter metadata and revocation checks.
- Settings UI and persisted versioned receipts follow after backend tests.

#### CTR-02C1 — per-command policy metadata foundation

- Added `satou/tools/capri_command_policy_ctr02.py`, an immutable catalog covering every registered suite tool plus legacy local read tools.
- Each record declares risk tier, allowed input sources, the existing consent group prerequisite, a deterministic command-grant key/version, parameter-scope category and approval mode.
- App launch and close-app receive explicit one-shot/sensitive metadata instead of inheriting the broad reversible-window classification.
- Capture, clipboard, content/UI observation, notifications, physical interaction and browser navigation are marked one-shot; bounded workflows are marked plan-approval.
- Unknown future groups default to sensitive/fresh. Gesture remains rejected until a fixed gesture registry is connected.
- Added `tests/test_capri_command_policy_ctr02.py` and `docs/CAPRI_CTR02C1_POLICY_CATALOG.md`.
- This increment is metadata-only: it does not persist grants, show approval UI, or alter runtime dispatch. `check_source()` is not an authorization decision.
- CTR-02C2 must combine this metadata with existing live consent, command-specific grants, validated scope and revocation before any execution path is wired.

#### CTR-02C2 — scoped permission evaluator

- Added `satou/tools/capri_command_permission_ctr02.py` as a fail-closed evaluator layered above the CTR-02C1 catalog.
- Requires an allowed input source, valid request identity, live existing consent, existing legacy grant, separate command-grant evidence, validated local target scope and (for one-shot/plan/fresh actions) request-bound unexpired approval evidence.
- Approval evidence is matched to request ID, canonical tool ID, scope key, policy version and approval mode. Scope categories must match policy and scope keys are bounded.
- Legacy grant evidence is bound to the exact policy group, while command-grant evidence is bound to the exact deterministic command key and policy version; a grant for a neighboring command cannot be reused.
- Added `tests/test_capri_command_permission_ctr02.py` and `docs/CAPRI_CTR02C2_SCOPED_PERMISSION.md`.
- This increment does not mint approvals, persist grants, show UI or alter dispatch. Existing local consent remains authoritative; no parallel consent store was introduced.
- Runtime adapters must supply scope only after local target validation and must re-evaluate immediately before dispatch and each workflow step. CTR-02C3 owns local approval issuance/consumption; CTR-02D owns envelope propagation and enforcement.


### CTR-02D — adapter integration
- Connect voice, text, gesture and dock to the common envelope.
- Preserve current behavior for non-command chat and existing gestures.
- Add integration tests per adapter.

### CTR-02E — safe workflows and command families
- Implement only commands backed by existing safe OS adapters.
- Add multi-step preflight, approval, cancellation, idempotency and truthful receipts.

### CTR-02F — Windows acceptance
- Unit/regression suite, Python full regression, .NET Release build.
- Manual Windows tests for voice/text/gesture/dock, permission grant/revoke, duplicate commands, cancellation and failed execution.
- Native acceptance is not claimed until owner tests pass.

## Acceptance criteria

- Same command intent resolves identically regardless of voice/text/dock source.
- Gesture sends only a fixed identifier and cannot inject arbitrary text.
- Missing prefix does not silently become a desktop action.
- Unknown/negative/conditional/ambiguous input never dispatches.
- No execution without a current matching permission and required approval.
- Permission revocation blocks the next step of a running workflow.
- Duplicate request IDs cannot cause duplicate side effects.
- Every command returns a truthful finite execution state.
- All private desktop operations remain local.
- Existing stable gesture, dock, Audio Bank and PC-session behavior remains regression-tested.

## Current implementation record

- CTR-02A foundation added: pure command-envelope parser and unit tests.
- Runtime adapters, command alias expansion, permission UI and new OS controls are intentionally not wired in this increment.
- Test execution and Windows runtime acceptance remain pending until the owner pulls and runs the branch.


### CTR-02B — deterministic alias resolver foundation

- Added `satou/tools/capri_command_intent_ctr02.py`.
- Added bounded aliases for app/window discovery, registered app launch, window focus/minimize/maximize/restore/close, screenshot, OCR, and browser search.
- Alias output is passed only to the existing deterministic local parsers; no new OS executor or permission grant is introduced.
- Compound commands are delegated to the existing bounded task planner (2–4 explicit steps), not split and partially dispatched.
- Negated, conditional, question-form, unknown, ambiguous and unsupported requests abstain.
- Gesture identifiers remain unmapped until the existing gesture registry is audited and connected to a fixed command allowlist.
- Added `tests/test_capri_command_intent_ctr02.py`; repository execution remains pending owner validation.

### Common Windows app registration

- The owner-managed Generic Launch list may register the ordinary Windows desktop apps Notepad, Calculator and Paint (including the `mspaint` executable alias).
- Registration remains explicit and local: the executable must use an absolute Windows path, pass the existing executable/path checks, and carry the expected SHA-256 identity. Window observation may use a separately approved `windowTarget` and `windowDigest` bound to the same executable basename.
- These names are no longer blocked solely by the generic reserved-name list. Shell surfaces, file explorer, action center, start menu and system-management executables remain protected.
- This does not grant a blanket permission: launch and registered-window control still require their existing command-specific consent and fresh identity checks. No arbitrary executable, path, arguments or process name is inferred from model output.

#### CTR-02B corrective pass

- Route focus/minimize/maximize/restore aliases through the registered-window parser first, preserving the dedicated registered-app approval boundary instead of falling through to legacy H36 window intents.
- Normalize Indonesian minimize/maximize phrases to the registered-window parser vocabulary.
- Expand only the explicit same-command reference pattern `buka <app> lalu <window-action> jendelanya` by copying the literal preceding app target; never infer the foreground window or use prior conversation context.
- OCR aliases reject generic display targets such as `layar`, `monitor`, `desktop` and `seluruh layar`; OCR requires a named application target.
- Regression expectations updated to the registered-window canonical tool ID. Owner execution is still required before this corrective pass can be marked validated.
