# H36-C6C — Groq Reviewed Proposal → Capri GUI Consent (2026-11-30)

## Baseline, prior owner acceptance and gating

Parent branch: H36-C6B; the owner verified **one live Windows Groq Function Calling proposal from a real typed, locally reviewed `system` intent** (`tool=system_status`; not executed), plus 28/28 focused Python tests, build PASS and offline preview. Other live C6B intents and native negative tests are not yet accepted.

**H36-C5 F9/F8 microphone + GUI acceptance remains explicitly NOT TESTED.** This C6C milestone does not silently satisfy that gate. C3B.1 native STOP/PAUSE/Gesture/restart negatives remain independent and pending. Draft PRs are stacked, not merged.

## Objective

Connect a **known, bounded Groq Function Calling proposal** to Capri's existing local tool preview **without turning Groq's proposal into execution or permission**. The GUI is now an explicit entry point to source-owned canonical planning, not a general-language autonomous agent.

- **User initiates** in managed Capri Chat: `/plan system`, `/plan agent`, `/plan notepad`, `/plan pc_settings`. Selected exact synonyms include `/plan cek status komputer` and `/plan Capri, tolong cek status komputer?`.
- The WinForms client sends **only a fixed intent enum** to Python, **never the literal text**, by a new dedicated `planner.review` IPC packet. This is distinct from `chat.submit`, `tools.prepare`, and voice F9.
- The Python owner checks three explicit planner flags, Capri-only identity, actual local read-only registry availability, STOP/Gesture/PC action conflicts and idle VoiceEngine ownership. It issues an unpredictable **RAM-only one-time review token with 30s TTL**.
- Python returns the exact **source-owned public canonical English sentence** in `planner.review.result`. WinForms independently checks the ID, token, intent and **byte-for-byte canonical text** against its own fixed manifest.
- A modal **YES/NO · Izin Kirim Groq** presents precisely that canonical sentence. NO means no network request. YES sends `planner.decision` with the one-time token; this is **network consent only**, never tool authorization.
- Python consumes the token **even if denied**, checks expiry, flags, registry and active owner session again, and then starts one background Groq Function Calling inference. Its async worker cannot execute a desktop tool. The owner event loop filters the output by original intent, registered read-only tool ID, approved response schema, current session, and recent revocation.
- After returning to IDLE, Python emits only `planner.proposal` with fixed enum `suggested/no_proposal/rejected/error/cancelled` and at most one selected tool ID. No model prose, user chat, private device data, window title, API key or result travels to the GUI.
- On a valid `suggested` packet, the GUI **asks again with YES/NO · Tinjau Proposal**. NO drops the suggestion. YES does not execute; it passes the known tool ID into the already-existing `ChatPanel.TrySelectConfirmedVoiceTool` which invokes the local **`RequestTool → tools.prepare → ToolPermissionGateway → tools.preview → Jalankan/Batal`** chain.
- A user must separately approve **Jalankan** in the existing tool confirmation to execute read-only `system_status`, `agent_desktop_status`, or `agent_desktop_notepad_summary`. The model output and first network YES are **never** substituted for that approval.
- `pc_control` is **Settings navigation only**. It can show the existing PC Control page; Notepad focus still needs an independently permitted PC START session and its own action consent. This path never sends a direct `pc.action.prepare`.

## Settings

All three required Python-side flags are **OFF by default**, independently configured under Capri Settings → AI Models (restart required):

    SATOU_CAPRI_GROQ_PLANNER_SHADOW=true
    SATOU_CAPRI_GROQ_REVIEWED_SHADOW=true
    SATOU_CAPRI_GROQ_GUI_PLANNER=true

These flags are prerequisite authorization to offer a reviewed **public canonical** prompt; **they never grant device execution**. The existing Groq chat toggle is not a substitute, and C6C does not use its conversation history or regular model replies.

An additional `SATOU_CAPRI_AGENT_DESKTOP_TOOLS_ENABLED=true` opt-in (also OFF by default) is required for the `agent`, `notepad`, and `pc_settings` options. `system` does not require that opt-in.

## Privacy and safety

- The GUI sends an enumerated intent such as `system`, not a raw typed prompt, UIA tree, process list, app title, clipboard, image, file, memory item or transcript. The canonical message is composed from **Python source-controlled content**, not inferred from local desktop observations.
- Groq receives one public canonical sentence and a function schema exposing **only the tool ID required for the approved intent**. Existing C6B parser fails closed on malformed/multiple calls, duplicate arguments, unexpected functions, extra fields, wrong tool or mismatched intent.
- Human network consent and human tool consent are separate. The second proposal-review popup is also optional. Closing/denying any one leaves the computer unchanged.
- Timeouts, token replay, stale response IDs, unknown packet fields, wrong character, changed settings/registry, Gesture activity, mic F9/ESC, PC STOP/PAUSE/START/RESUME and competing tool/chat requests revoke the pending flow. A network request already sent to the provider cannot be retracted, but a late response is ignored after revocation.
- No model call runs on the UI thread or VoiceEngine owner event loop; the background worker is cancellable in the sense that its result is ignored once cancelled.
- Result of any eventually approved local tool stays local and is **never fed back to Groq**.
- Groq Zero Data Retention (ZDR), when configured on the provider account, affects provider retention policy; Capri cannot attest the account's ZDR status, and a cloud request still transfers the fixed canonical content for inference.
- This is **a closed, explicit slash-intent command**, not a general human-language or voice agent. It does not expand C5's F9 microphone functionality or grant multi-app Agent Desktop control.

## Owner Windows acceptance checklist — NOT YET TESTED

1. Fetch and check out the C6C feature branch. Run focused tests and WinForms build, then start `Start-Capri-Full.cmd`.
2. Confirm **default OFF**: type `/plan system` in Capri Chat; it must report the feature unavailable without a Groq request.
3. Enable all three flags in Settings → AI Models, save, restart Capri. Keep Gesture OFF.
4. Type `/plan system`. The GUI must display the exact **public canonical sentence** in **Izin Kirim Groq** with YES/NO. Select **NO** first; verify no Groq request and no tool preview.
5. Repeat, select **YES**. Await Groq's suggestion. If it suggests `system_status`, verify **Tinjau Proposal** asks YES/NO; select **NO** once and verify no tool preview/execution.
6. Repeat, select YES in proposal review. Confirm it opens the **existing separate tool preview** in Chat. Select **Batal** and verify the read-only tool did not execute. Repeat and select **Jalankan** once; verify a local-only result and no result upload to Groq.
7. With additional Agent Desktop opt-in, test `/plan agent`, `/plan notepad`, `/plan pc_settings`. The PC option must **navigate to Settings only** and never focus Notepad automatically.
8. Negative and race cases: wrong/extra slash input; tool unavailable; no key; disabled flag; impatient second request; wait 30+ seconds on the consent dialog; F9/ESC; PC STOP/PAUSE; active Gesture; app/character changes; close/restart avatar; stale/replayed packet. All must fail closed. No unsolicited ChatPanel or ordinary Groq response must become `tools.prepare`.
9. Confirm H36-C5 voice F9/F8 remains **UNTESTED unless independently tested**.

## QA commands

    python -m unittest discover -s tests -p "test_h36_c6c_gui_planner_consent.py" -v
    dotnet run --project apps/satou-planner-gui-smoke/Satou.PlannerGui.Smoke.csproj --configuration Release
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    python -m unittest discover -s tests -p "test_h36_c6b_reviewed_user_shadow.py" -v
    dotnet run --project apps/satou-voice-tool-smoke/Satou.VoiceTool.Smoke.csproj --configuration Release

GitHub CI uses **blank GROQ_API_KEY**, three planner flags OFF, and mocked transport. It validates only code behavior, not live microphone, actual WinForms clicks, user acceptance or a new real Groq network call.

## Next milestone after owner test

H36-C6D: adversarial GUI lifecycle and consent sequencing QA (denials, STOP while network is in flight, click replay, expiry, source/reply drift). H36-D: additional Agent Desktop operation types only with audited local permissions, not blanket computer control.
