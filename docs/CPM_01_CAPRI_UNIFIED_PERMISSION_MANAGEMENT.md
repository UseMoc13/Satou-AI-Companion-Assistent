# CPM-01 — Capri Unified Permission Management

Status: Implementation milestone opened; design baseline recorded; code and QA pending.

Base: feature/capri-openhands-integration at 66adec7a7c17c51ee6d5896a7b81b6444ee767bc.

## Goal

Provide one Capri Settings surface for reviewing, granting, revoking, and bulk-managing the capabilities available to Satou, Capri, Agent Desktop, and OpenHands. Reuse existing consent and execution authorities; do not introduce a parallel tool executor or a UI-owned authorization path.

## User-facing requirements

Settings page: Permissions & Tool Access.

- Show permissions grouped by capability domain: local information, workspace/files, desktop observation, PC control, camera/microphone, browser/network, cloud providers, and external integrations.
- Each capability has an individual toggle, concise explanation, scope, and effective-state indicator.
- Allow All enables every permission that is currently implemented, explicitly listed, and eligible for user configuration.
- Remove All revokes every configurable permission, including standing grants.
- Both bulk actions require confirmation and apply as one validated settings transaction; a failed save must not leave a partially updated permission set.
- Individual toggles remain usable after either bulk action.
- Distinguish configured/allowed from currently available and requires restart. A saved preference is never proof that a runtime capability is ready.
- Newly implemented capabilities default OFF. Unknown permission IDs and unavailable capabilities cannot be enabled by a bulk action.
- Revocation takes effect immediately in the active runtime. Pending approvals are invalidated; active work is cancelled where cancellation is supported, and every subsequent execution re-checks authorization.
- Grants may take effect immediately only after the active runtime atomically accepts the validated updated policy. Otherwise the UI clearly marks the grant as pending restart. No stale settings snapshot may silently authorize a newly granted capability.

## Security and architecture invariants

1. A single source-owned permission catalog defines stable IDs, category, description, risk, default state, availability, and policy mapping.
2. Settings UI is presentation and preference editing only. It does not execute tools and does not directly approve an OpenHands action.
3. Python remains the authorization authority. Existing SafeToolRegistry, ToolPermissionGateway, and runtime/session lifecycle checks remain mandatory.
4. OpenHands adapters resolve the permission catalog before listing or executing a tool. A tool absent from the catalog or disabled by policy fails closed.
5. Capri's existing tools.prepare / tools.decision IPC remains the approval transport for one-shot previews. Preserve the exact Python-side gateway and preview object; never reconstruct an approval object from JSON.
6. Standing permission can suppress repeated low-risk confirmation only for the exact explicitly enabled capability and its documented scope. It cannot broaden arguments, data scope, or tool identity.
7. High-impact operations (writes/deletes, shell execution, external transmission, keyboard/mouse control, focus/launch actions, and sensitive capture) retain action-level safeguards even when their feature permission is enabled.
8. Allow All is not a safety bypass: it cannot enable unimplemented, unsupported, policy-blocked, or hard-denied capabilities.
9. Remove All is fail-closed and invalidates pending approval tokens and standing grants. A failed persistence or runtime-revocation operation must be surfaced as an error, not reported as success.
10. Permission changes are audited without logging secrets, raw file contents, private screen data, or tool arguments beyond approved safe summaries.

## Milestone work packages

### CPM-01A — Inventory and policy mapping
- Inventory every existing permission/consent flag across SafeEnvSettings, satou/settings.py, H36-C6D, Agent Desktop, PC Control, gesture, camera, microphone, browser, cloud routing, and OpenHands.
- Classify each as feature preference, standing permission, per-action approval, or hard policy gate.
- Map existing flags to stable catalog IDs and identify overlapping/duplicate controls.
- Document unsupported and hard-denied capabilities.
- Acceptance: no existing authorization path is silently removed or conflated with an ordinary preference.

### CPM-01B — Shared permission catalog and policy service
- Add a typed, source-owned catalog and Python policy service.
- Validate exact IDs, types, defaults, dependencies, risk class, and availability.
- Provide atomic bulk grant/revoke operations and effective-state snapshots.
- Ensure revocation invalidates pending work and is observed by active sessions.
- Acceptance: unit tests cover unknown IDs, malformed values, dependencies, default-off, atomicity, and revocation races.

### CPM-01C — Settings UI
- Add the Permissions & Tool Access page.
- Implement individual toggles plus confirmed Allow All and Remove All actions.
- Display effective state, dependencies, risk explanation, and restart requirements.
- Preserve the existing Settings schema allowlist and secret-preserving .env update behavior.
- Acceptance: managed UI smoke tests cover individual changes, both bulk actions, cancellation, save failure, and settings reopen/persistence.

### CPM-01D — Runtime enforcement and OpenHands integration
- Route Agent Desktop and OpenHands capability discovery/execution through the shared policy service.
- Preserve ToolPermissionGateway as the one-shot approval authority.
- Connect OpenHands approval requests to existing Capri tool-preview IPC without blocking the UI thread.
- Bind pending approvals to session, request ID, token, exact preview, timeout, and cancellation state.
- Acceptance: disabled tools are not listed/executable; revoked tools fail before execution; cross-session, stale, duplicate, expired, and replayed decisions fail closed.

### CPM-01E — Full regression and owner acceptance
- Run focused Python tests, complete relevant Python regression suite, .NET build, managed UI smoke tests, and SDK smoke tests.
- Perform native Windows owner QA for Settings, bulk actions, runtime revocation, Agent Desktop, and OpenHands.
- Record exact commands, counts, branch SHA, environment, and any untested cases.
- Acceptance: no milestone completion claim until automated and native owner evidence is recorded. Preserve existing untracked local files and user data.

## Initial permission semantics

| Action | Required behavior |
|---|---|
| Allow All | Enable all catalog entries marked configurable and implemented; respect dependencies and hard policy gates; require confirmation. |
| Remove All | Set all configurable grants and standing consents OFF; invalidate pending approvals; require confirmation. |
| Individual toggle ON | Validate dependencies and scope; activate only after policy service acknowledges the update. |
| Individual toggle OFF | Revoke immediately and invalidate pending approvals for that capability. |
| Unsupported capability | Visible as unavailable/planned if useful, but cannot be enabled. |
| High-impact action | Feature permission may enable access to the capability, but action-level safeguard remains. |

## Current baseline findings

- SafeToolRegistry is the existing tool catalog/dispatcher and currently limits OpenHands to the read-only tool adapter allowlist.
- ToolPermissionGateway binds approval to the exact in-process preview object and consumes it once.
- voice_feed.py already validates tools.prepare and tools.decision; VoiceEngine owns pending GUI tool approval and execution.
- H36-C6D already provides versioned, per-tool standing consent for only system_status and agent_desktop_status, with a separate Agent Desktop opt-in and live revocation checks.
- H36-C6D explicitly does not authorize workspace reads, screen capture, browser, file writes/deletes, keyboard/mouse, or Notepad focus.
- OpenHands is not yet wired into Capri's normal chat/task runtime according to the current OpenHands foundation document.

## Out of scope

- Enabling new PC-control, screen-capture, browser, shell, write, delete, or external-transmission tools.
- Removing existing per-action safeguards.
- Treating cloud provider preferences as consent.
- Changing unrelated avatar, audio, memory, or chat behavior.
