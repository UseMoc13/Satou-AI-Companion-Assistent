# CPM-01A.2 — Compatibility Boundary and Minimal-Change Plan

Status: Source-level audit note. No production code changed in this substage.

## Repository diff boundary

The CPM branch is currently two commits ahead of its base. The only changed paths are the two CPM documentation files. No existing production or test file has been modified by CPM so far. Preserve this boundary until the inventory and design are accepted.

## Source-confirmed permission owners

| Capability / subsystem | Existing owner and persistence | What the unified UI may do | What it must not do |
|---|---|---|---|
| H36-C6D standing cloud-tool grants | Python policy in satou/tools/capri_cloud_tool_consent_h36c6d.py; exact versioned terms and two per-tool flags in local .env; frozen Settings snapshot plus live .env revocation check. | Present the two existing grants and invoke the existing explicit grant/revoke path after validating terms. | Replace the policy, broaden the two tool scopes, or treat planner feature flags as consent. |
| Agent Desktop read-only capability | SATOU_CAPRI_AGENT_DESKTOP_TOOLS_ENABLED in SafeEnvSettings/.env and immutable Python Settings; SafeToolRegistry exposes a guarded read-only subset. | Show as a prerequisite/capability state with restart requirement. | Treat this flag as approval for each action or as a blanket desktop permission. |
| One-shot GUI tool approval | ToolPermissionGateway and VoiceEngine; existing voice_feed.py tools.prepare/tools.decision envelope. | Keep using the current preview/decision flow where one-shot approval is required. | Rebuild previews from IPC JSON, create another execution route, or bypass gateway identity/one-shot checks. |
| OpenHands | satou/agent/openhands/tool_adapter.py uses the existing SafeToolRegistry and ToolPermissionGateway; hard allowlist is system_status, workspace_files, read_workspace_file. OpenHands is documented as an isolated foundation not wired into normal Capri chat/task runtime. | Display only the current supported read-only capabilities and their approval state. | Add OpenHands to normal production runtime as an incidental part of settings work, or expose extra tools. |
| Capri PC Control preferences | CapriPcControlPreferences.cs persists workspace/avatar/pc-control-preferences.json; documented as UI/session preferences, not authorization. Default OFF; only ask_first/manual; session approval is not persisted. | Show preference state separately from permission grants; preserve current session consent. | Convert this preference to a standing click/type/clipboard/screenshot grant. |
| Gesture camera/mouse/mic | CapriGestureConsentDialog and gesture preferences; explicit local consent starts a session. Dialog describes camera and mouse for that session, and microphone only when the hold-to-talk option is selected. | Show the live session state and offer a supported stop/revoke operation if it is implemented by the existing session owner. | Persist a global camera/mic/mouse grant or assume changing .env revokes an already-running gesture session. |
| Capri manual memory | CapriMemoryConsent in satou/memory/capri_manual_consent_h39ne1e7k.py; separate local SQLite lifecycle with prepare/confirm/cancel/revoke/delete actions and owner-bound GUI IPC. | Keep its existing record-level consent UI and expose only a clearly scoped entry point to manage it. | Rewrite its schema, merge its SQLite records into a new permission store, or make Allow All grant memory sharing/deletion. |
| Automatic memory | memory_consent.py requires independent memory_suggest_enabled, memory_conversational_enabled, memory_auto_save_enabled and companion_auto_capture=False; direct user opt-out overrides saving. | Display the three opt-ins as separate memory behavior controls, if included in a later catalog. | Enable them via Allow All without an explicit separate memory-consent design. |
| Web search | SATOU_CAPRI_WEB_SEARCH_MODE is a behavior preference with ask_first/manual/automatic/off; provider keys and Satou web mode are separate. | Present the Capri search mode as its own network capability and preserve existing confirmation behavior. | Treat automatic mode as blanket consent to upload private text or alter Satou web search. |
| Groq/cloud chat and planner | Groq chat preference, remembered consent, planner shadow flags, reviewed shadow, GUI planner are distinct controls. | Explain dependency relationships and display their effective state separately. | Turn planner/shadow feature flags into tool permissions or modify cloud chat behavior as part of local permission changes. |

## Important persistence and runtime constraints

1. SafeEnvSettings is an explicit key allowlist. New .env keys must be added deliberately to both defaults and validation; unknown keys are rejected. Avoid widening this allowlist as a side effect of catalog work.
2. Settings is a process snapshot. Existing H36-C6D explicitly requires restart for new grants while revocation is checked live from the narrow .env receipt. Do not promise live grants unless a safe runtime policy refresh is separately designed and tested.
3. H36-C6D revocation and PC/gesture/memory consent have different owners and lifetimes. A single visual page can link to them, but a single global Boolean store would erase these boundaries.
4. CapriPcControlPreferences is a separate JSON file and must not be rewritten as part of a .env save. Its current safe atomic temp-file replacement behavior must remain intact.
5. Capri manual memory is a separate SQLite subsystem. Permission settings must not modify its schema or data.
6. One-shot tool approval is a runtime event, not a persistent setting. Bulk revocation must coordinate with its owner rather than editing a UI toggle alone.
7. SettingsForm is a large, sensitive surface with a prior Settings schema regression. Any future UI change should be additive in a narrow, isolated method/page and accompanied by source-parity smoke coverage. Avoid broad restructuring.

## Minimal-change implementation strategy

### Proposed order

1. Finish read-only inventory and record every existing owner, store, default, dependency, and revocation method.
2. Add a new, small, read-only permission catalog module that describes existing capabilities and points to their current owner. Do not make it the execution authority.
3. Add focused tests for catalog completeness and non-authority: catalog enumeration cannot execute, approve, or grant anything.
4. Add a new Settings page or isolated section that reads existing state and links each action to its existing owner. Do not replace existing Settings pages or controls.
5. Implement bulk actions only after each permission owner exposes a supported, testable revoke/grant operation. If an owner cannot support atomic bulk action, report the limitation and do not fake success.
6. Integrate OpenHands only after the shared catalog can filter the existing adapter allowlist without changing its execution gateway. Keep normal runtime wiring out of this milestone unless separately approved.
7. Run targeted regression suites for every touched owner plus full managed smoke/build. Native Windows acceptance is required for settings persistence and active-session revocation.

## Explicit no-touch list unless a concrete dependency is proven

- VoiceEngine planner execution logic and its C6D auto-read budgets.
- ToolPermissionGateway approval identity and consume-once semantics.
- SafeToolRegistry tool contracts and handler implementations.
- Existing voice_feed.py IPC envelopes and parser behavior.
- Existing Capri gesture runtime, memory SQLite schema, and PC-control preference JSON.
- Cloud provider routing, API-key storage, voice/audio, avatar animation, and unrelated Settings pages.

## Verification commands for the owner Windows checkout

Before implementation, run and save outputs without staging or modifying local files:

```powershell
git status --short
git branch --show-current
git log -5 --oneline
python -m unittest tests.test_h36_c6d_cloud_tool_standing_consent -v
python -m unittest tests.test_h36_agent_desktop_capri_tools -v
python -m unittest tests.test_openhands_tool_adapter tests.test_openhands_foundation tests.test_openhands_session_adapter_registry -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

These are requested baseline commands, not claims that they have been executed in this environment. Preserve all untracked files and local settings.

## Exit criteria for CPM-01A

- Every current permission and consent path has an owner, store, default, scope, dependency, and revocation method recorded.
- Every control is classified as preference, capability gate, standing consent, one-shot approval, session consent, or hard policy boundary.
- No production code has changed during the inventory stage.
- Existing focused tests and build baseline have owner-provided results.
- Any capability lacking safe grant/revoke support is explicitly excluded from bulk actions until its owner is addressed in a separate, narrowly scoped work package.