# H39-NE1B — Explicit Capri Desktop Groq Chat Integration
**Date:** 2026-11-28 (WIB)
**Branch:** `feature/h39-ne1b-capri-desktop-groq-optin`
**Base:** `feature/h39-ne1a-windows-regression-contract-repair`.
**Status:** **Automated owner Windows QA PASS** (2026-11-28 WIB). Real managed GUI click flow, live cloud transport, microphone and gesture physical interaction on this branch remain **PENDING manual owner acceptance**. No merge, tag, release, auto-enable, or cloud call was performed during implementation.

## Owner Windows NE1B automated QA evidence — 2026-11-28 WIB

Owner supplied full PowerShell log from branch `feature/h39-ne1b-capri-desktop-groq-optin` (`Pasted text(20261128-131723).txt`, kept outside the repo). These runs were performed by the owner on Windows, not by a GitHub automation or the development assistant:

| Run | Observed outcome |
| --- | --- |
| `python -m unittest discover -s tests -p "test_h39ne1b*.py" -v` | **39 tests, 39 PASS**, 0 skipped |
| `python -m unittest discover -s tests -p "test_h39ne1a*.py" -v` | **20/20 PASS** |
| `python -m unittest discover -s tests -p "test_h39*.py" -v` | **584 tests, OK; 1 skipped** (Windows symlink permission) |
| `python -m unittest discover -s tests -p "test_ui_r*.py" -v` | **73/73 PASS** |
| `python -m scripts.run_h21_validation --mode full --deep` | **FULL ok; tests=5037; skipped=6; wall=41.062s**, H14 42/42, H15 57/57, H16 120/120, H17 24/24, H7–H13 invariants True |
| `python -m satou.control.gesture_qa_bundle_g9 --offline` | **1587/1587 PASS; camera=OFF, cursor_moves=0, cloud=OFF** |
| `dotnet build --no-restore apps/satou-desktop/Satou.Desktop.csproj` | **Build succeeded** with one pre-existing `CS0649` (`SettingsForm.receiveFacts`) |
| `dotnet run --no-restore --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` | **989 checks, 0 failures** |

**Interpretation:** Automated implementation/regression checkpoint is **PASS**. Counts from different suites overlap; do not add them into a unique total. The `H39` skipped case is a Windows symlink-permission scenario; `H21` has six skipped cases, not failures. This evidence does **not** test a real managed user click, provider network request, desktop display, live mic, or camera. The owner has not yet reported live UI/Groq acceptance for this branch. Preserve privacy fail-closed defaults and do not merge/tag/release from automated evidence alone.

## Verified Windows prerequisite

Owner provided Windows evidence on the NE1A regression repair branch:

- `python -m unittest discover -s tests -p "test_ui_r*.py" -v`: **73/73 PASS**.
- `python -m unittest discover -s tests -p "test_c16_g16_unified_voice_gesture_source_contract.py" -v`: **5/5 PASS**.
- `python -m scripts.run_h21_validation --mode full --deep`: **FULL ok, 4,998 tests, 6 skipped, 0 failures**. H14 42/42, H15 57/57, H16 120/120, H17 24/24 mock audits all pass; H7–H13 no-execution invariants True.
- On preceding NE1A branch, separately reported **20/20 NE1A tests**, **81/81 H35 tests**, **G9 1,587/1,587**, **.NET build PASS** with existing CS0649 warning, avatar smoke **989/989**. Those last results are historical, not NE1B execution.

## What is implemented

1. `apps/satou-desktop/ChatPanel.cs`: Capri managed Chat/All Chat has one compact `LOCAL` / `GROQ ON` switch, with visible QWEN fallback indication and a fixed backend tooltip. Satou Chat and standalone avatar preview get no cloud button. Quick Input continues to use the same ChatPanel chat.submit pipeline, not a second history/memory owner. No model text may invoke a toggle.
2. `apps/satou-desktop/AvatarForm.cs`: an ON click requests a separate **Yes/No** confirmation with *No* preselected, explicitly explaining cloud processing, the imperfect privacy filter, no memory/screen/file/mic/tool upload, and that in-flight requests cannot be unsent. On success, it sends an exact versioned `groq.control` packet with a fresh request ID to Python over existing inherited managed stdio. An OFF click sends a separate revocation. A request is not treated as active until a matching backend acknowledgment arrives. **While ON/OFF acknowledgment is pending, all desktop typed chats are blocked**. If an ON acknowledgment takes longer than 10s, the GUI requests OFF with a new nonce and keeps chat blocked until that OFF is acknowledged; if no OFF acknowledgment arrives, the owner must restart Capri. This avoids an unannounced cloud turn after a lost ON receipt. Late/invalid ack packets are ignored. Character change discards visual state/pending id. Backend result labels are fixed `groq`, `qwen` or `local`, never inferred from LLM prose.
3. `satou/desktop_bridge/voice_feed.py`: strict `groq.control` parser (shape, `groq-<32 hex>` ID, Capri only, ON requires confirmed true). Reader merely queues the request on the bound VoiceEngine loop. Cloud activation ACK is a bounded non-evictable queue item; if it cannot be queued, activation is revoked. Child GUI environment strips `GROQ_API_KEY`; Python owner retains it. `chat.backend` carries display-only fixed backend labels; it is not tool authority or command dispatch.
4. `satou/cli.py`: connects the managed reader to owner event-loop `gui_groq_control`, without enabling cloud from CLI model text, synthetic voice or tool output.
5. `satou/voice/engine.py`: owner loop validates feed identity, packet shape, feature flag, Capri Companion character/mode, voice idle, no other pending turn, no tool approval, and no live managed gesture session, then calls the **existing** `groq_chat_gateway_h39.start()` (it independently checks the API-key presence and dual-mode conflict). No HTTP is performed at opt-in. Only **Capri Chat and Quick Input** ordinary typed turns, when opted in, invoke `process_typed_turn()`; **Workspace Terminal `chat-ws-` IDs remain local**. Existing local Workspace intent interception operates even with Groq ON, so recognized Productivity operations never become cloud prompts. The gateway routes privacy-ineligible text or 401/429/network failures to local Qwen fallback. When OFF, the session continues with existing **Qwen-only** path. Ordinary Satou, F9 voice, tool execution, workspace, and explicit web research retain their former local/approved flows. Character switching clears the cloud-only history and requires a new opt-in.
6. `satou/core/groq_chat_gateway_h39.py`: a monotonic per-session epoch invalidates a remote response if OFF, ESC/cancel, or reset occurs while an HTTP request is in flight. A second guard runs immediately before transport. In-flight requests **cannot be unsent** once dispatched; no stale answer/history is delivered after revocation. This preserves explicit terminal `/groq-mode` behavior with an optional cancel argument only for desktop.
7. New test suites: `tests/test_h39ne1b_groq_desktop_control.py` and `tests/test_h39ne1b_avatar_groq_contract.py`, covering malformed/replayed/untrusted-shaped packets, no key exposure, owner-only authorization, failure to ACK, active gesture/voice/tool denial, 401/429-style state checks, cancellation and cloud-history revocation, Qwen-only routing, GUI control and no auto-tool calls. **Owner Windows focused run: 39/39 PASS.**

## Architecture / hard boundaries

```text
Human clicks Capri Chat "LOCAL" -> explicit No-default privacy dialog
  -> managed GUI pipe groq.control (non-text-command; fresh ID)
  -> strict Python validation -> VoiceEngine owner event loop
  -> H39-NE1A non-authorizing preflight -> existing Groq gateway start
  -> non-evictable groq.control.result ACK -> UI "GROQ ON"
Human types in Quick Input or Capri Chat
  -> normal chat.submit -> VoiceEngine typed chat only
  -> existing Groq privacy guard -> Groq cloud OR local Qwen fallback
  -> backend display-only label -> existing chat.result -> existing TTS
Human clicks "GROQ ON" for OFF -> session epoch reset, cancel current
  -> later typed turns Qwen local, no cloud/memory leakage
```

No API key is rendered in WinForms, transmitted on stdio, logged, committed, or included in a request. The GUI awaits acknowledgment before allowing typed chat; a lost ON receipt triggers OFF and keeps chat blocked until OFF is acknowledged. Workspace Terminal and tool-specific flows stay outside cloud chat. The privacy guard remains **heuristic** and is not a general sensitive-data detector; avoid sending private text. Both Groq's cloud and local Qwen models may be imperfect. This feature does not consent to proactive messages, screen access, camera, tools, autonomous input, cloud memory or voice upload. The inherited private pipe and owner event loop form the trust boundary; **protocol flags alone are not cryptographic proof of a human click**. The managed UI and separate No-default dialog remain essential. Network cancellation cannot reverse requests already sent.

## Windows tests to run

From repo root:

~~~powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/h39-ne1b-capri-desktop-groq-optin

python -m unittest discover -s tests -p "test_h39ne1b*.py" -v
python -m unittest discover -s tests -p "test_h39ne1a*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m unittest discover -s tests -p "test_c16_g16*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m satou.control.gesture_qa_bundle_g9 --offline

dotnet build --no-restore apps/satou-desktop/Satou.Desktop.csproj
dotnet run --no-restore --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
~~~

If the branch already exists locally, use `git switch feature/h39-ne1b-capri-desktop-groq-optin` and `git pull --ff-only`. Preserve untracked owner files (`.env.backup`, benchmarks, tests/audio_manifest.local.json, notes); NEVER run `git clean`/hard reset.

### Manual owner acceptance with synthetic text only

Start with Groq feature flag OFF: Capri Chat button must fail closed; Satou Chat and standalone WinForms preview must never show an enabled Groq toggle. Then, only for a deliberate live test, set `SATOU_GROQ_CHAT_ENABLED=true` and configure `GROQ_API_KEY` **in your local, gitignored environment** (never paste it in a chat or log). Launch the managed voice/avatar normally, navigate Capri Chat, click LOCAL, inspect privacy warning, first select **No**, and verify no request/activation; try **Yes** and verify provider is shown only after owner ACK. Submit 1–2 **synthetic public-only** strings. Verify status `CAPRI // GROQ`, fallback `CAPRI // QWEN`, and that Chat/Quick Input share one history. Type a synthetic device/private keyword such as `screen` (no private details): it must route locally. If API key is missing, simulate 401/429 or disconnect, verify safe local Qwen behavior and the OFF toggle. While a chat is running click GROQ ON to revoke and ensure an already-sent request is not displayed afterward; then confirm next turns are Qwen-only. Change Capri→Satou→Capri and verify Groq does not silently reactivate. Start F9/Mic or gesture: new Groq ON is denied while busy; F12/STOP, Hold-to-Talk and tool permission still work normally. Verify no new file/SQLite memory or device data is sent to Groq.

This is **not** automatic permission to run a live cloud test; owner chooses whether and when.

## Next milestone

**H39-NE1C Natural Dialogue QA**: evaluate existing A/B/C Groq public persona and bounded cloud-only history with synthetic social prompts, natural reply cadence and repetition metrics; review TTS/first-audio and visual expression; only after owner acceptance consider expanded expression mapping and optional H39-D proactive runtime. Do not merge or tag without explicit owner request.
