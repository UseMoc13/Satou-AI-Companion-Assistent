# C16-G23.1 — Passive single-recorder Mic protocol and replay guard

**Date:** 2026-11-27 WIB  
**Implementation branch:** `feature/c16-g23-1-owner-scoped-mic-protocol`  
**Parent:** `feature/c16-g23-0-mic-ownership-preflight`. Permanent verified recovery branch: `checkpoint/c16-g23-0-owner-windows-verified-20261127`.  
**Pre-code backup first:** [C16_G231_PRECODE_OWNER_PROTOCOL_BACKUP_20261127.md](C16_G231_PRECODE_OWNER_PROTOCOL_BACKUP_20261127.md), committed before implementation.

> **G23.1 code is committed but UNTESTED on the owner's Windows machine.** This is the **protocol and state-machine stage only**, not operational gesture Hold-to-Talk. `capri_mic_hold` remains inactive/rejected as an enabled mapping in **both** C# and Python. No gesture IPC callback, microphone start/stop/cancel handler, new recorder, Mic consent UI or AI-tool permission was wired. Do not claim the user can control Mic with a gesture.

## Last owner Windows acceptance (G23.0)

Owner `Pasted text(20261127-131418).txt` confirms:
- G22.4 focused Python **25/25 PASS**.
- G9 curated offline **1025/1025 PASS**, camera OFF, cursor moves 0, cloud OFF.
- Desktop .NET **build SUCCESS** (pre-existing CS0649 warning only).
- Desktop smoke **882/0 PASS**.
- Capri Full Voice+Chat+Avatar running; **real F9 microphone audio was captured**, Whisper transcribed `Hello.`, Capri generated a reply, Supertonic played it, and voice returned to `Siap. F9 untuk bicara.`.
- No operational gesture microphone was present/tested; native gesture F12 and concurrent Mic/gesture transitions still require independent acceptance. [Owner checkpoint](C16_G230_OWNER_WINDOWS_ACCEPTANCE_CHECKPOINT_20261127.md).

## G23.1 implementation

**New Python pure contract:** `satou/voice/gesture_mic_protocol_g231.py`.

1. Exact, versioned local proposed packet with `{"version":1,"type":"gesture.mic.request","request_id":"gmic-<32 lowercase hex>","payload":{"action":"start|submit|cancel","session_id":"<32 lowercase hex>","owner_token":"","character":"capri"}}`; submit/cancel require exact `gown-<32 lowercase hex>` VoiceEngine-issued token rather than empty owner. No optional fields, no tool flags, audio frames, transcribed text, pixel coordinates, files or cloud.
2. Strict parser rejects malformed/duplicate JSON keys, non-ASCII IDs, wrong character, version booleans, unknown actions, repeated fields, payloads over 512 bytes and malformed owners. This grammar is *not routed* from `VisualVoiceFeed` or `VoiceEngine`; the existing `voice.control toggle` validation remains unchanged. One test explicitly verifies new packets cannot enter the legacy GUI Mic toggle.
3. `GestureMicOwnerLedger` is a passive (no recorder/UI import) one-session state machine. `prepare()` requires **both explicit Gesture and distinct Mic consents**, exact Hold-only pose stable ≥300ms, managed Capri with voice.ready, authoritative phase **idle** and connected bridge. It cannot prepare while pending/owned; request IDs cannot replay.
4. `accept_started()` only records an owner proof after a specific expected session/request **ACK** reports accepted recording ≤2000ms after prepare and exact nonempty VoiceEngine-owned token; stale/rejected/wrong-phase/wrong-session ACK is denied. **The future VoiceEngine must mint and check that owner token itself; untrusted GUI cannot supply it authoritatively.**
5. `release()` only produces a descriptive **submit_owner_only / cancel_owner_only / none** value if that same session, token, new end-request ID and authoritative recording state match, bridge is connected, and a pose release/emergency is present. Duration under 500ms, emergency/F12 or 20s+ max chooses Cancel intent. A second/replayed release yields None. **These are intents only, not a Mic stop or GUI toggle**.
6. `expire()` drops stale pending ACK; `revoke_session()` invalidates local owner state after STOP/disconnect but **does not stop any actual recorder**. This is deliberate for a passive stage: G23.2 must implement authoritative VoiceEngine owner-only abort on disconnection or STOP.
7. Replay registry is limited to **128 IDs per ledger**; a longer session fails closed, with no eviction that might allow replay. A future real session must use a freshly constructed ledger after a new explicit permission window.

**New matching C# pure contract:** `apps/satou-desktop/CapriGestureMicWirePolicy.cs` with `ParseProposedRequest()`, same schema, exact byte cap, process/session/owner ID validation, duplicate-property rejection. It is compiled in main desktop automatically but never called by UI gesture runtime. The standalone desktop smoke project explicitly links it. `CapriGestureMicOwnershipPolicy.cs` from G23.0 remains unchanged.

**Security policy:** No Mic action is started from camera, AI conversation, slash palette, or saved settings. F9 remains the only live recorder entry point together with existing manually operated Capri Mic GUI. The owner-token protocol is isolated and cannot be mistaken for legacy `voice.control toggle` or tool approvals.

## QA and acceptance

| Suite | Current target | Verified? |
|---|---:|---|
| New pure Python G23.1 `test_c16_g231_mic_owner_protocol.py` | **25/25** | NOT RUN on Windows |
| G9 curated (previous 1025 + new 25) | **1050/1050** | NOT RUN on Windows |
| Main desktop build | SUCCESS | NOT RUN on G23.1 |
| Desktop smoke (previous 882 + new 10) | **892 checks / 0 failure** | NOT RUN on Windows |
| Capri Full F9 voice pipeline and Chat/avatar | Remain functional | NOT RUN on G23.1 |
| Real gesture-controlled microphone | **OFF / NOT IMPLEMENTED** | Not applicable |

Checks cover exact packet, no optional fields/duplicates, invalid ids and Unicode, version and toggle rejection, independent consents, F9 manual ownership exclusion, 300ms pose dwell, 2s stale start ACK, session/token mismatch, pending/active reentry, minimum/maximum submit duration, F12 cancel intent, replay exhaustion and STOP revoke. Test suites are offline/synthetic; **not even a microphone device is opened**.

### Owner PowerShell commands

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g23-1-owner-scoped-mic-protocol

python -m unittest discover -s tests -p "test_c16_g231_mic_owner_protocol.py" -v
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
python -m unittest discover -s tests -p "test_s15_c6_8_voice_confirmation_popup.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

No action can be considered native-approved before Windows tests. Check the desktop Mic button and F9 manually, ensure gesture mapping `Mic Hold` still visibly disabled at Start, confirm switching from Capri/Satou and STOP/F12 leave Mic unaffected. Never run Mic gesture on private calls until the real feature passes owner QA.

## Next G23.2 (not started)

- Dedicated human **Microphone Gesture Capability** confirmation separate from `Mulai Gesture` camera and input permission. Saving a mapping must not imply approval.
- Trusted, bounded session-specific hold enter/leave + lost-hand/F12 STOP events from camera to managed Capri, no hand landmarks/images/voice/text.
- **Single authoritative VoiceEngine event-loop owner token** returned only after the existing recorder starts; start/submit/cancel as separate methods (never blind `toggle`). Ignore another recorder, manual F9, pending GUI Mic, switching persona, absent/changed voice.ready and stale callbacks. Enforce silence/stop and 20s cap safely; failures and disconnects must cancel **only an owned gesture recording**.
- Native UI permission, early release/cancel, jitter/switch, visual bubble, Whisper, F8 review, backend failure and race tests before enabling `capri_mic_hold`. No cloud camera or PII.
- Do not change F9 or code paths already verified without dedicated regression.

**Owner-local preservation:** No `git clean`, destructive `git reset --hard`, bulk add of untracked files, overwriting `.env`, audio manifests or saved gesture JSON.
