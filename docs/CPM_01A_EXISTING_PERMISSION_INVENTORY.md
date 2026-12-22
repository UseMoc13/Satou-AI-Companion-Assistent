# CPM-01A — Existing Permission and Consent Inventory

Status: Initial inventory from feature/capri-openhands-integration. This is a source review, not runtime acceptance. Items marked for follow-up must be verified against all callers before implementation.

## Confirmed existing controls

| Existing control | Classification | Current scope / behavior | Unified settings treatment |
|---|---|---|---|
| SATOU_CAPRI_CLOUD_TOOL_TERMS + SYSTEM_STATUS + AGENT_STATUS | Versioned standing consent | H36-C6D grants only system_status and agent_desktop_status. Defaults OFF; terms version required; live .env revocation check. | Catalog entries for the two exact tools; retain terms receipt and dependency gates. |
| SATOU_CAPRI_AGENT_DESKTOP_TOOLS_ENABLED | Capability opt-in / dependency | Enables the Agent Desktop read-only registry subset; it is not itself standing consent for the cloud planner. | Show as a dependency under Agent Desktop capabilities; never merge with the C6D agent-status grant. |
| SATOU_CAPRI_VOICE_TOOL_SELECTION | Feature preference | Enables the voice tool-selection flow. It does not itself grant execution; F9/F8 and GUI tool approval remain. | Display separately as voice interface availability, not as a standing tool grant. |
| SATOU_CAPRI_NATURAL_INTENT_SHADOW | Preview-only feature preference | Local natural intent preview; does not execute a tool or grant consent. | Keep outside the permission grant catalog or clearly label as preview preference. |
| SATOU_CAPRI_GROQ_PLANNER_SHADOW / REVIEWED_SHADOW / GUI_PLANNER | Feature prerequisites | Enable planner/shadow flows; these are not tool grants and do not remove upload or execution confirmation by themselves. | Show as feature prerequisites in a separate provider/planner section. |
| Capri PC Control settings | Session preference / per-action approval boundary | Session enablement and mode do not grant keyboard, mouse, clipboard, screenshot, or arbitrary desktop actions. Tool confirmation remains. | Separate capability switch from individual action permissions; do not bulk-enable unsupported actions. |
| Capri Gesture consent | Session-scoped consent | Consent is tied to the gesture session and its selected scope; it is not a persistent global tool grant. | Keep as session consent. Remove All should stop/revoke active gesture consent if that is an explicit product requirement and supported by the owner lifecycle. |
| SATOU_CAPRI_WEB_SEARCH_MODE | Search behavior preference with consent path | Modes include off/manual/ask_first/automatic; external search behavior has its own authorization semantics. | Catalog separately from local tool permissions; preserve provider/transmission confirmation rules. |
| SATOU_GROQ_CHAT_ENABLED / SATOU_CAPRI_GROQ_REMEMBERED_CONSENT | Provider preference / remembered provider consent | Cloud chat enablement and remembered consent are distinct from local tool execution permissions. | Show in provider/network section; do not infer tool grants from either flag. |
| OpenHands SatouToolAdapter allowlist | Hard policy boundary | Current adapter exposes system_status, workspace_files, read_workspace_file only; current branch adapter uses explicit approval callback/gateway path. | Catalog can represent these as available capabilities, but authorization must still be enforced by Python. |
| SafeToolRegistry / ToolPermissionGateway | Runtime authorization authority | Registry validates tool contracts; gateway binds approval to the exact preview object and consumes it once. | Remain the execution authority; Settings must never replace or bypass it. |

## Known non-equivalences

- A feature flag is not a permission receipt.
- Agent Desktop readiness is not permission to inspect or control the desktop.
- Voice tool selection is not execution consent.
- A PC session toggle is not consent to click, type, capture, or transmit.
- Web search mode is not a blanket grant to send private user content externally.
- Cloud provider consent is not a grant for local tool execution.
- A standing grant for system_status or agent_desktop_status must not extend to workspace files, Notepad, screenshots, browser, or PC control.

## Bulk action contract

### Allow All
- Operates only on catalog entries that are implemented, configurable, and safe to grant as a persistent capability preference.
- Must not turn on feature-only shadow flags, hidden experimental flags, or prerequisite flags merely to make a capability appear granted.
- Must not grant any action currently hard-denied or unavailable.
- Must not convert per-action approval into standing consent.
- Requires a clear confirmation summary of the affected categories and any retained action-level safeguards.

### Remove All
- Revokes all configurable standing grants and capability toggles represented in the catalog.
- Invalidates pending one-shot approvals and standing-consent receipts.
- Stops or cancels active capability sessions when the owner lifecycle supports safe cancellation.
- Does not delete unrelated preferences, API keys, models, voice settings, or user data.
- Must not report success unless persistence and runtime revocation have both succeeded; partial failure must be visible and fail closed.

## Follow-up required before implementation

1. Complete source inventory of all consent objects and their revocation owners, including memory, camera, microphone, screen/vision, clipboard, browser, web providers, and external integrations.
2. Verify whether any existing consent is persisted outside SafeEnvSettings/.env (for example dedicated JSON preferences or runtime-only session leases).
3. Identify every settings page and command path that writes or reads each grant.
4. Determine which grants can be updated live without violating immutable Settings snapshot assumptions; otherwise expose restart-pending state.
5. Define a stable catalog schema and migration behavior for existing H36-C6D grants without silently broadening their scope.

## Evidence sources

- docs/H36_C6D_CLOUD_TOOL_STANDING_CONSENT_20261130.md
- docs/H36_C6D1_SETTINGS_SCHEMA_PARITY_20261130.md
- docs/CAPRI_OPENHANDS_FOUNDATION.md
- satou/tools/capri_cloud_tool_consent_h36c6d.py
- satou/tools/permission_gateway.py
- satou/tools/registry.py
- satou/voice/engine.py
- satou/desktop_bridge/voice_feed.py
- apps/satou-desktop/SettingsForm.cs
- apps/satou-desktop/SafeEnvSettings.cs