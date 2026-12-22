# CPM-01B — Shared Permission Catalog and Policy Service Design

Status: Source-grounded implementation contract. No production code changed in this design note.

Branch: `feature/capri-unified-permission-management`

## 1. Source constraints confirmed

The current code already has two different catalog-like structures with different responsibilities:

- `SafeToolRegistry` owns the executable tool allowlist, validates arguments, and dispatches handlers. It must remain the only tool dispatcher.
- `ToolPermissionGateway` owns one-shot approval for the exact in-process `ToolPreview` object. It consumes approval once and rechecks availability.
- H36-C6D owns versioned standing consent for exactly `system_status` and `agent_desktop_status`. It checks both the frozen Settings snapshot and the live local .env receipt.
- OpenHands has its own narrow allowlist (`system_status`, `workspace_files`, `read_workspace_file`) and already delegates execution approval to Satou.
- Agent Desktop capability enablement is separate from per-action approval. Its optional handlers are added to SafeToolRegistry only when the explicit capability flag is true.

A CPM catalog must therefore be a metadata and policy-description layer. It must not become a second registry, executor, approval gateway, or persistence store.

## 2. Catalog record contract

The proposed typed immutable record contains:

- `permission_id`: stable, namespaced ID; exact matching only.
- `title` and `description`: bounded UI-facing text.
- `category`: local information, workspace, desktop observation, or integration.
- `risk`: low, moderate, or high; this is descriptive and never downgrades an existing safeguard.
- `permission_kind`: capability gate, standing consent, one-shot approval, or session consent.
- `owner`: existing source module / runtime owner.
- `scope`: exact supported capability scope.
- `default_enabled`: false unless an existing explicitly granted state is read from its owner.
- `configurable`: whether a supported existing owner operation can change the grant; metadata alone does not make it configurable.
- `availability`: implemented, conditional, or unsupported.
- `restart_required_for_grant`: true only where the existing owner requires it.
- `bulk_eligible`: false until a supported owner operation can participate in a validated atomic bulk transaction.

Records are immutable. The catalog returns metadata only and cannot accept arbitrary tool IDs, mutate settings, approve previews, or execute handlers.

## 3. Initial source mapping

| Stable ID | Existing source | Kind | Default / availability | CPM-01B treatment |
|---|---|---|---|---|
| `capri.cloud.local.system_status` | H36-C6D consent module + Settings snapshot + local .env receipt | Standing consent | OFF by default; implemented | Describe exact H36-C6D scope; preserve restart-on-grant and live revocation |
| `capri.cloud.local.agent_desktop_status` | H36-C6D + Agent Desktop capability flag | Standing consent with prerequisite gate | OFF by default; conditional | Keep both gates distinct; do not infer Agent Desktop action consent |
| `capri.agent_desktop.readonly` | SafeEnvSettings / Settings + SafeToolRegistry + VoiceEngine preview | Capability gate + one-shot approval | OFF by default; conditional | Display prerequisite separately from one-shot approval |
| `satou.tool.local.system_status` | SafeToolRegistry + ToolPermissionGateway | One-shot approval | No persistent grant; implemented | Metadata only; keep per-call preview |
| `satou.tool.local.workspace_files` | SafeToolRegistry + ToolPermissionGateway | One-shot approval | No persistent grant; implemented | Metadata only; keep per-call preview |
| `satou.tool.local.read_workspace_file` | SafeToolRegistry + ToolPermissionGateway | One-shot approval | No persistent grant; implemented | Metadata only; keep per-call preview |
| `openhands.tool.local.system_status` | OpenHands adapter allowlist + SafeToolRegistry + ToolPermissionGateway | One-shot approval | No persistent grant; isolated integration | Metadata only; preserve OpenHands allowlist |
| `openhands.tool.local.workspace_files` | OpenHands adapter allowlist + SafeToolRegistry + ToolPermissionGateway | One-shot approval | No persistent grant; isolated integration | Metadata only; preserve OpenHands allowlist |
| `openhands.tool.local.read_workspace_file` | OpenHands adapter allowlist + SafeToolRegistry + ToolPermissionGateway | One-shot approval | No persistent grant; isolated integration | Metadata only; preserve OpenHands allowlist |

The same underlying tool may appear under distinct caller scopes where the authorization boundary differs. A catalog entry must not imply that permission in one caller automatically authorizes another caller.

## 4. Policy service boundary

The first policy-service increment may provide only:

1. Exact-ID lookup and immutable catalog enumeration.
2. Structural validation of catalog uniqueness, allowed enum values, and owner references.
3. A read-only effective-state snapshot assembled from explicit owner-provided state readers.
4. A fail-closed result when a state reader is missing, malformed, or raises.
5. Clear separation of configured state, runtime availability, and restart-required state.

It must not write .env, edit PC-control preferences, change memory consent, approve a tool preview, or dispatch a tool.

## 5. Bulk action gate

Atomic Allow All / Remove All are deliberately not implemented by this metadata-only increment.

Current owners do not expose one shared transaction interface. H36-C6D writes a versioned local .env receipt and has restart-sensitive grant semantics; SafeToolRegistry capability enablement is a frozen Settings snapshot; one-shot approvals are volatile in-process objects; gesture consent is session-owned; manual memory has a separate SQLite lifecycle.

A bulk operation is eligible only after each participating owner exposes a narrow prepare/commit/rollback or equivalent atomic operation and a revocation hook. If any owner cannot participate, the bulk action must exclude it explicitly or fail as a whole. The UI must never simulate success by changing a display preference.

## 6. Explicit exclusions

The initial catalog must not grant or enable:

- workspace file reads as standing consent;
- screen capture, OCR, window inspection, or screenshot sharing;
- keyboard, mouse, clipboard, focus, launch, shell, write, or delete actions;
- browser/network transmission or cloud upload of private text;
- camera, microphone, or gesture sessions;
- automatic memory capture or memory sharing;
- any unimplemented or unsupported capability.

Existing action-level and session-level safeguards remain mandatory.

## 7. Test contract

Focused tests for the metadata/policy layer must prove:

- stable IDs are unique and exact; unknown IDs are rejected;
- records and nested metadata are immutable or defensively copied;
- invalid kinds, risk values, defaults, and owner metadata fail validation;
- no catalog operation invokes SafeToolRegistry.execute or ToolPermissionGateway approval;
- one-shot-only records cannot be toggled into standing grants;
- a missing or failing state reader yields unavailable/denied, never allowed;
- configured state and runtime availability remain separate;
- no bulk action reports success until all participating owner operations support an atomic transaction.

Existing H36-C6D, Agent Desktop, ToolPermissionGateway, and OpenHands tests remain unchanged and must continue passing.

## 8. Implementation sequence

1. Add the immutable catalog module and metadata-only tests.
2. Add read-only owner state adapters, each limited to its existing owner API.
3. Add a policy snapshot service with fail-closed state resolution.
4. Add tests proving no execution, no implicit grants, and no scope broadening.
5. Defer mutation and bulk transaction support to a follow-up increment after owner-specific grant/revoke APIs are designed and tested.

This note is a design boundary, not evidence that CPM-01B implementation or acceptance tests are complete.
