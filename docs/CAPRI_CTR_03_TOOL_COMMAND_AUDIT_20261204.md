# CTR-03A — Full Tool & Command Route Audit (2026-12-04)

Status: source audit candidate; owner runtime acceptance pending.
Accepted baseline: CTR-02G commit 2f5b4af7, checkpoint checkpoint/capri-ctr02g-owner-accepted-20261204.
Branch: feature/capri-ctr-01-tool-reliability.

## 1. Route map

### Typed Capri Chat
1. ChatPanel.SendCurrent intercepts local screen commands and AvatarForm avatar commands before SendQuestion.
2. AvatarForm.TryAvatarChat handles exact screen command policy, gesture command, ACE possession/face/body/window commands, and slash avatar commands. Non-addressed ordinary conversation returns to normal chat.
3. Python capri_local_tool_routing.try_route handles typed local PC tools only. It rejects chat-ws and chat-voice request IDs, publishes local backend results, and does not silently claim a tool ran when permission is off.
4. Unmatched normal conversation continues to the managed Companion provider route.

### F9/F8 voice
1. F9 transcript is untrusted until F8 confirmation. F8 is transcript review, never a permission grant.
2. C5 two-turn voice selector is a narrow allowlist: system_status, workspace_files, agent_desktop_status, agent_desktop_notepad_summary and settings-only PC Control navigation. The UI still requires the existing explicit tool preview/approval.
3. ACE avatar commands are parsed locally from the F8-reviewed transcript and sent as avatar.command.reviewed. They do not go through Groq.
4. H36 desktop suite voice route recognizes local suite intents and calls the local consent gateway. It requires the Voice permission group, Auto mode, the specific category/action grants, and per-step preflight for task plans.
5. S10.4 structured voice route handles its narrower local screen/search and workspace-read proposal path, with F8 and the two router settings enabled. A Qwen proposal is not authority; category and target checks remain.
6. Only after these local handlers decline does ordinary Companion voice chat use the configured managed provider route.

### Distinct authorization surfaces
- Avatar Control / Possessed Window Control: avatar and owned-window commands.
- Screen Tools: per-request GUI approval plus the relevant local .env capability; capture/OCR stays local.
- Agent Desktop suite: versioned terms, local Auto mode, category and individual action grants; Voice group is additionally required for F8 suite execution.
- Registered launch/window and browser: owner-managed launch list, identity receipts and current permission checks.
- PC Control session/action: separate explicit session and one-shot preview; C5 voice choice opens Settings only and does not itself focus or control a PC.
- Gesture camera: Settings/start flow and explicit camera/microphone consent; no permission is inherited from an avatar or model command.

## 2. Tool inventory

The Agent Desktop suite catalog contains 50 distinct specs:
- 46 fixed suite operations: discovery 6, observe 5, windows 9, interaction 9, clipboard 3, notifications 2, capture 2, physical 8, orchestration 2.
- 4 separate CIAE capabilities: bounded task plan, registered window control, registered app launch, browser navigation.

Additional local read/inventory surfaces are system_status, workspace_files, read_workspace_file, agent_desktop_status, agent_desktop_notepad_summary and scoped app/window inventory. These are separate from the 50 suite specs and do not share one permission grant.

Important native limits:
- Physical interaction is restricted to known test apps (Notepad, Calculator, Paint), safe semantic elements and a bounded key allowlist. It is not arbitrary remote desktop control.
- Agent Desktop close-app only supports the bounded test apps and uses normal close semantics. It never force-kills a process or chooses Save/Discard.
- Browser navigation reports delivery, not page-loaded success. Explicit Firefox/Chrome/Edge selection requires a matching persisted executable receipt; it must not silently fall back to the default browser.
- Task plans are 2–4 explicit steps, preflight all grants before the first action, recheck permissions between steps, and stop on any nonverified intermediate result.
- DEFERRED operations remain unsupported: force close, raw mouse coordinates, key-down/up or mouse-down/up, dismiss-all/action notifications, raw batch/session/trace/cursor overlay, sandbox, and automatic OS permission requests.

## 3. Scope gaps / truthful boundaries

1. Gesture commands (start/stop/status) are wired through typed Capri Chat via CapriCapabilityIntentPolicy.GestureAction. The current F8 VoiceEngine path does not call that C# typed-chat policy. Do not claim voice gesture commands are supported. Camera start still requires its separate explicit consent.
2. CapriScreenCommandPolicy's full screen/crop/window/OCR/folder commands are wired through typed Capri Chat with a separate per-request GUI approval. F8 has the narrower S10.4 local screen-search/read route and H36 named-app screenshot/OCR; it is not identical to the full typed screen command catalog.
3. C5 "Capri tool" selection is intentionally not a universal command menu. It is a small read-only chooser plus Settings navigation. Full suite F8 operations use the separate H36 suite voice route.
4. Tool IDs in the catalogue describe bounded capabilities, not guarantees that every arbitrary app or UI element is supported. Native target identity, completeness, safe role and permission checks can reject an otherwise recognized command.
5. Startup/profile line model=gemma3:4b is not per-turn provider evidence. The supplied runtime log later explicitly says typed Capri route groq_active and reply backend=groq. CIE-01 must expose requested and actual per-turn provider/model and fallback reason; do not infer a model from startup text alone.
6. Two bulk-partial cached playback lines do not establish a duplicate for one request. CTR-03 adds content-free batch correlation IDs to local lifecycle diagnostics so each dispatch, result, audio queue, request and outcome can be matched.
7. RequestsDependencyWarning is an installed Python requests/urllib3/chardet/charset_normalizer compatibility warning. Do not change the user's Python environment or silently upgrade dependencies as part of this desktop route audit.

## 4. Source changes in CTR-03A candidate

- Removed the retired, never-assigned SettingsForm.receiveFacts callback and its dead packet callback; the old Facts editor is retired. This removes the observed CS0649 source warning without changing current memory behavior.
- Added a per-batch opaque ID to Mass Window Control. The lifecycle log records dispatch, final status, audio queue/request/outcome correlation without prompts, app titles, screenshots, file paths or document contents.
- Corrected the H41 browser-delivery module header: default browser delivery is invoked by the H36 local consent gateway; explicit browsers use the persisted receipt route. Neither path is a model-provided executable command.
- Added tests/test_capri_ctr03_route_audit.py with 10 source-level route and safety regression tests.

## 5. Acceptance

Automated commands:
```cmd
python -m unittest discover -s tests -p "test_capri_ctr03*.py" -v
python -m unittest discover -s tests -p "test_capri_avatar_command_*.py" -v
python -m unittest discover -s tests -p "test_capri_dialogue_bank.py" -v
dotnet run --project apps/satou-aie-policy-smoke/Satou.AiePolicy.Smoke.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Expected source-level CTR-03A test count: 10. Existing baseline targets: avatar command 79, dialogue 6, AIE/ACE 3122, desktop smoke 1088. These are expectations, not results from this source-edit session. Build should no longer report CS0649 for receiveFacts; other environment warnings must be assessed separately.

Manual acceptance:
- Typed local route: one avatar command, one screen command (with its local confirmation), one Agent Desktop read, one safe UI action, one registered app/window command, and one 2–4 step task plan.
- F8 route: one ACE avatar/window command and one H36 suite command. Confirm F8 review is required and each separate permission remains effective.
- Test suggest vs Auto mode, permission OFF/revocation, ambiguous app/window, unverified action, and stop/cancel. No cloud fallback may claim that a blocked local action succeeded.
- Test screenshot/OCR only on a disposable window with local confirmation; verify no screenshot/OCR/document content appears in Groq logs.
- Check %LOCALAPPDATA%\Satou\desktop-errors.log for matching ctr-bd-, ctr-bulk-finish-, ctr-bulk-voice-queued-, ctr-bulk-voice-requested- and ctr-bulk-voice-done/rejected/failed/cancelled- IDs. Different IDs mean different batches; repeated same-ID request/outcome sequences require investigation.

CTR-03A is not complete until the owner runs the automated and manual acceptance above. Known scope gaps are explicit and must not be presented as passing features. CIE-01 follows after CTR-03.
