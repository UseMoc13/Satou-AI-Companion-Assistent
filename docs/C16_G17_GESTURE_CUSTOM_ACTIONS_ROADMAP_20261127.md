# C16-G17–G25 — Capri Gesture Reliability, Slash Popup & Custom Action Mapping Roadmap

**Date:** 2026-11-27 (WIB)  
**Planning branch:** `feature/c16-g17-gesture-custom-actions-roadmap` (documentation/planning only)  
**Baseline preserved:** `feature/c16-g16-capri-unified-voice-chat-gesture`  
**State:** Roadmap committed; new gesture action engine, slash popup, custom UI, and Mic hold-to-talk **NOT implemented or accepted** in this branch.

## 0. Evidence from owner Windows G16 acceptance

The owner sent this actual Windows terminal evidence:

- `python -m unittest discover -s tests -p "test_c16_g16_unified_voice_gesture_source_contract.py" -v` -> **5/5 PASS**.
- `python -m satou.control.gesture_qa_bundle_g9 --offline` -> **617/617 PASS**, `camera=OFF; cursor_moves=0; cloud=OFF`. The console line `[C16-G15] camera_active` appears during mocked tests; it does **not** prove a camera was actually opened.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` -> **653 checks, failures=0**.
- `.\Start-Capri-Full.cmd` built the desktop with only the **pre-existing CS0649** warning, started managed Capri VoiceEngine, and completed a **real F9 mic transcription, LLM response and Supertonic playback**. Observed transcription was `Hello.`, and the voiced reply completed. This is **one successful voice session**, not a real gesture+voice concurrency acceptance.
- Separate observation: console reported `model=gemma3:4b` and `response_runtime=legacy`; this differs from the configured target of cloud Groq companion + local Qwen assistant. Keep as a **separate S16 routing configuration audit**, not evidence of a G16 gesture regression.

No new camera, cursor, scroll, buttons, keyboard injection or tool workflow was physically tested in these logs. Previous **G14.4** real sessions had `cursor_move_failed` and `manual_pointer_takeover`, and smooth slow movement/strong scroll remain open quality questions.

**Preserve:** S15 C6.13 Night City Chat/All Chat/voice, G15.1 identity restoration, G16 unified launcher, single Python VoiceEngine, local-only gesture camera process, consent, F12/ESC/Q emergency stops, strict model/privacy boundaries, and every untracked owner file (`.env.backup`, benchmarks, local tests/audio manifests, virtual environments, assets). Never `git clean`, `git reset --hard`, auto-add all files, or force-push for recovery.

## 1. Target product behavior

- Capri **Settings → CAPRI AVATAR → Gesture Control** has an editor with a compact Night City UI and rows for **pose name + emoji/preview, assigned action, trigger dwell (ms), hold-start (ms), maximum hold (ms), cooldown/repeat (where relevant), cursor movement ON/OFF, enabled toggle**.
- Default values and initial action map are migrated **without altering the user's previous G15/G14.4 behavior**. Changing a configuration is a **save-only** action; no camera/OS actions until a separately approved manual session starts.
- The existing Capri Chat/Quick Input `/` palette gets a **local desktop control item** (e.g. `Gesture Control`) with **status / open settings / request start / stop**. It **must not** be inserted as an ordinary `local_read` tool into the server-side `tools.prepare` catalog or be granted by ChatGPT/Groq.
- Selecting **Start Gesture** from `/` shows a local, foreground Capri popup with session warnings, requested action capabilities, current profile summary, and an explicit **manual typed consent** `IZINKAN KONTROL GESTUR DESKTOP G15` (or a versioned G17+ consent that must be documented/tested) then **Mulai / Batal**. No auto-approve from voice, chat response, clipboard, prior save, or LLM.
- When active, show status `OFF / STARTING / CAMERA ON / ACTIVE / STOPPING / FAILED` with **STOP** and **F12** always available. An approved G17 session may enable only explicitly chosen capabilities. Any new action (mic, keyboard, navigation) is OFF in migrated defaults until manually mapped and enabled.

### Precise timing contract

`trigger_ms`: continuous **stable pose** dwell before a one-shot action or arm.  
`hold_start_ms`: continuous stable pose before activating a hold-type action.  
`max_hold_ms`: absolute safety cap for active synthetic button / drag / mic; pose change, hand loss, stop, errors or F12 release **earlier**.  
`repeat_ms`: only for explicitly repeating actions such as scroll; never repeat one-shot clicks, navigation or shortcuts by default.  
`cooldown_ms`: block rapid reactivation; require **neutral rearm** for high-impact actions.  
`move_cursor`: separate from action semantics; scroll can never move the cursor while scrolling. For mic and keyboard default **OFF**, whereas a cursor-only pose forces movement allowed, and pause/neutral forces OFF. All bounds are validated with safe minimum/maximum and consistent timing; unknown or conflicting fields fail closed, not silently remapped.

Suggested *initial configuration ranges for design/testing* (not yet approved runtime defaults): trigger 150–1500ms, hold-start 150–1500ms, max hold 500–15000ms for mouse presses/drag, 500–10000ms for mic push-to-talk, cooldown 200–2000ms. Keep base G14.4 readiness 150ms, phase stability 100ms, scroll start 160ms, 15s maximum synthetic-button hold, cursor safety bounds, and 10min session cap until separate evidence supports changes.

## 2. Pose registry, classifier and conflict handling

Use fixed canonical IDs, separate from cosmetic emoji/label. Raw five-finger state ordered (thumb, index, middle, ring, pinky) is **not sufficient** for OK/contact and some poses; add geometry-specific classifiers with hand-size-normalized thresholds, left/right mirror tests, hysteresis, and invalid/ambiguous outcome. Do not infer real camera classification success from an emoji.

| Pose ID | Display | Intended physical posture | Initial G16-compatible behavior |
| --- | --- | --- | --- |
| `fist` | ✊ Kepalan | Five folded | Universal scroll up/down/left/right, cursor fixed, scroll default ON |
| `thumb_index` | 👍+👆 Jempol + telunjuk | Thumb and index extended; separate from OK contact | Left sustained hold if previously enabled; previous G15 default OFF means cursor-only |
| `peace` | ✌️ Dua jari | Index + middle extended | Right sustained hold if previously enabled; previous G15 default OFF means cursor-only |
| `open_palm` | 🖐️ Telapak terbuka | Five extended | Pause/freeze/release all holds, not user-remappable into destructive action |
| `index_only` | 👆 Telunjuk | Only index extended | Cursor-only |
| `thumb_only` | 👍 Ibu jari | Thumb extended | Cursor-only |
| `ring_only` | 💍 Jari manis | Only ring finger extended | Unassigned/cursor-only until confidently recognized |
| `shaka` | 🤙 Shaka | Thumb + pinky extended; distinct from ring finger | Unassigned/cursor-only until confidently recognized |
| `ok` | 👌 OK | Thumb and index tips touch/circle, other fingers visibly separated | Unassigned/cursor-only; distinct from thumb+index extended and pinch |
| `horns` | 🤘 Tanduk | Index + pinky extended | Unassigned/cursor-only |
| `ily` | 🤟 Rock + jempol | Thumb + index + pinky extended | Unassigned/cursor-only |
| `neutral_none` | ◌ Diam / tak terdeteksi | No/ambiguous hand, low-confidence landmarks | **Always freeze+release**, no side effects |
| `cursor_only` | ↔️ Cursor saja | Explicit idle/no-action mapping for a clearly recognized pose | Cursor movement only (when allowed), no click/scroll/keyboard/voice |

**Notation:** 🤙 commonly means thumb+pinky (shaka), not ring finger alone. Both are included to avoid ambiguity. Pose selection is a **finite registry**, not user-supplied Python/OS instructions. An unknown pose never falls through to a privileged action.

**Conflict policy:** exactly one active pose; precedence neutral/no hand/F12 > active release/cleanup > pose classification > optional cursor movement > authorized action. Reject duplicate active mappings to distinct high-risk actions by default or require explicit conflict resolution. OK must not accidentally trigger Thumb+Index click when both tips meet. No pose may override the protected `neutral_none` or F12 stop.

## 3. Action registry and defaults

| Action ID | User-facing action | Trigger semantics / limits | Default on migration |
| --- | --- | --- | --- |
| `none` | Kosong / tidak beraksi | No injected OS/voice activity | Available |
| `cursor_move` | Cursor saja | No click/scroll; existing calibrated bounded movement | Default on harmless poses |
| `pause_release` | Diam + lepas tombol | Freeze cursor, release hold safely; reserved neutral | 🖐️ |
| `left_click` | Klik kiri | One-shot click after stable dwell, cooldown and neutral rearm | Unassigned |
| `right_click` | Klik kanan | One-shot click; safe cooldown/rearm | Unassigned |
| `left_hold` | Tahan kiri | Down once after hold-start; Up on pose change/loss/F12/max hold | 👍+👆 mapping exists; **disabled** by default |
| `right_hold` | Tahan kanan | Down once; Up on pose change/loss/F12/max hold | ✌️ mapping exists; **disabled** by default |
| `drag` | Drag kiri | Hold left + bounded cursor move while pose stays active; release on all exits | Unassigned |
| `scroll_universal` | Scroll 4 arah | Wheel/HWheel; cursor **locked** during scroll | ✊ enabled |
| `scroll_up` | Scroll ke atas | Fixed vertical up; bounded repeats with dwell/cooldown | Unassigned |
| `scroll_down` | Scroll ke bawah | Fixed vertical down; bounded repeats with dwell/cooldown | Unassigned |
| `forward` | Forward | One-shot foreground app navigation (explicit XBUTTON/alternative policy); not automatic browser requests | Unassigned |
| `backward` | Backward | One-shot foreground app navigation; cooldown/rearm | Unassigned |
| `middle_click` | Klik tengah | One-shot middle mouse click with press/release; not continuous autoscroll | Unassigned |
| `capri_mic_hold` | On Mic Capri · tahan | Opt-in push-to-talk: starts **existing** managed Mic only while pose stable; stop **only gesture-owned recording** on pose change/loss/F12; no second recorder | Unassigned & disabled |
| `keyboard_slot_1` – `keyboard_slot_5` | 5 tombol/kombo keyboard | Fixed validated chord presets; one-shot with cooldown, no arbitrary command/script/text injection | All five empty & disabled |

**Terminology:** A one-shot left/right click is separate from the previous **sustained hold**. Drag is a separate hold with cursor movement. Vertical one-way scroll direction must be configurable independently from the 4-way fist scroll. Forward/backward behavior must be documented for specific foreground-app support; do not hardcode side-effectful browser URL operations. No actions on the user's screen are performed when just editing/remapping profiles.

## 4. Proposed UI layout

Night City Settings stays compact and scrollable:

```text
CAPRI / GESTURE CONTROL
[ OFF • Camera OFF ]   [ STOP / RELEASE ]   [ Profile: Default ▼ ]

VOICE & CHAT  [ CHAT ] [ ALL CHAT ] [ MIC ]
  Voice status ...            (existing G16)

GESTURE MAP     [ Default ] [ Custom 1 ▼ ] [ Clone ] [ Reset ]
+--------------------------------------------------------------+
| Pose          Action              Trigger  Hold   Cursor  ON |
| ✊ Kepalan    Scroll Universal     160 ms   —      No      ✓ |
| 👍+👆 T+I     Hold Kiri            490 ms   15 s   Yes     ☐ |
| ✌️ Dua Jari   Hold Kanan           490 ms   15 s   Yes     ☐ |
| 🖐️ Telapak   Diam + Release       —        —      No      ✓ |
| 👌 OK        Kosong                —        —      Yes     ☐ |
| 🤙 Shaka     Kosong                —        —      Yes     ☐ |
| ...          ...                   ...      ...    ...     ...|
+--------------------------------------------------------------+
[ 5 KEYBOARD SLOTS ]
| Shortcut 1   kosong  [pilih kombinasi, daftar aman]    OFF |
| Shortcut 2   kosong  [pilih kombinasi, daftar aman]    OFF |
| Shortcut 3   kosong  [pilih kombinasi, daftar aman]    OFF |
| Shortcut 4   kosong  [pilih kombinasi, daftar aman]    OFF |
| Shortcut 5   kosong  [pilih kombinasi, daftar aman]    OFF |
[ Save Profile ] [ Try Preview (no OS input) ] [ Start Gesture ]

Slash palette → Gesture Control
              → [ Open Settings ] [ View Status ]
              → [ Start ] → local popup:
                [profile, capabilities, F12, consent input, Mulai/Batal]
              → [ Stop / Release ]   (if running)
```

Provide inline feedback on impossible combinations: e.g. scroll plus move cursor, neutral assigned to click, mic hold without managed Capri + `voice.ready`, hold duration less than trigger threshold, shortcuts with disallowed keys. The initial settings form must not hide/duplicate the existing G16 Voice & Chat panel.

## 5. Milestones and acceptance criteria

| Milestone | Priority | Work / proposed branch theme | Exit gate (measurable) |
| --- | --- | --- | --- |
| **G17 — Reliability & evidence** | P0 | Audit G14.4 `cursor_move_failed` and `manual_pointer_takeover`; inspect `SetCursorPos` return+readback, 6px takeover heuristic, physical input vs camera jitter, native FPS/frame intervals, fractional pointer accumulation, scroll wheel delivery and 150ms trigger. Add non-private reason-coded metrics & synthetic tests. | Offline regression green; separate owner-approved Windows cursor slow-motion and scroll tests with no stuck buttons; do not claim resolved without observed native evidence |
| **G18 — Pose recognition catalog** | P0 | Fixed pose IDs + new ring_only/shaka/ok/horns/ily, robust geometry, confidence/hysteresis, mock hand rotations and mirror. `neutral_none` hard-protected. | Deterministic fake landmarks for each pose + ambiguous transition; no false click on OK vs thumb_index; no OS input in this stage |
| **G19 — Profile schema & custom settings UI** | P1 | Versioned local-only profile, migration of G15 settings, bounded per-row trigger/hold/cooldown/move flags, five keyboard slots, Night City editor, preview-only mode, no consent persistence. | Round-trip, invalid/oversized/symlink/duplicate JSON checks; actual G16 defaults preserved exactly after migration; **Save** never opens camera |
| **G20 — Capri slash & popup permission** | P1 | Add local UI-only `Gesture Control` entry to Capri `/` palette; open Settings/status or show custom Start confirmation. Reject tool/voice/cloud spoofing; separate typed consent on each Start. Stop visible when active. | Popup cancel leaves camera OFF; missing/wrong consent OFF; repeated Start refused; slash text/LLM cannot activate mouse; STOP/F12 always work |
| **G21 — Mouse+scroll action dispatcher** | P1 | Pluggable bounded `left/right click`, `hold`, `drag`, universal/vertical scroll, middle click; keep cursor-choice policy and uniform release/failsafe. | Fake cursor verifies exactly one click per arm, no repeated drag Down, release on every exit, scroll holds cursor fixed, no action when unarmed |
| **G22 — Navigation forward/backward** | P2 | Scoped foreground navigation, explicit XBUTTON/mapped fallback semantics with rate limit; no arbitrary URL/service call. | Fake Win32 events and harmless test-app acceptance; never navigate when window/context unknown or input lock unavailable |
| **G23 — Capri voice push-to-talk by pose** | P1 after G20–21 | Gesture worker sends minimal trusted pose-enter/exit events to WinForms via bounded session-scoped local IPC; WinForms queues **existing** VoiceEngine `voice.control` only after explicit per-session Mic mapping approval and `voice.ready`. Transition off ends/cancels gesture-owned capture safely. | Test mic manual F9 ownership vs gesture ownership, fast pose jitter, cancellation, character switch, `voice.ready` loss, transcription confirmation and no duplicate recorder. Real webcam+mic concurrent QA opt-in |
| **G24 — Five restricted keyboard shortcuts** | P2, separately permissioned | Five independent preset slots, e.g. `Ctrl+C`, `Ctrl+V`, `Ctrl+Z`; allowlisted modifiers+keys only, reject protected/system/security chords, OS shortcuts that can destroy data and unapproved arbitrary strings. One-shot, cooldown, foreground/focus checks, anti-replay, KeyUp on all exits. | No key injection in password/sensitive fields when detectable; forbidden chord rejection; zero stuck modifiers after F12/crash; manual approval for shortcut capability |
| **G25 — Integrated QA & release checkpoint** | P0 release gate | End-to-end Capri Full launcher: voice/chat/mic, gesture settings, slash popup, mouse/scroll/nav, optional PTT and shortcuts. Document per-capability permission and per-branch acceptance. | Owner native Windows measured tests, no camera auto-start, no implicit LLM tool authority, stable cursor/scroll and no stuck mouse/key; checkpoint branch + rollback instructions |

**Execution rule:** one milestone per small, reviewable feature branch from the last owner-accepted parent. Failures do not silently suppress F12, input takeover, per-session caps, confirmed-readback or cloud privacy guard. If G17 physical reliability remains unstable, gate **all physical new actions** behind mock-only until baseline is fixed.

## 6. Specific technical constraints / probable pitfalls

### Existing slash palette is **read-only tools only**

`ChatPanel.OpenToolMenu()` currently builds entries from `AvatarToolMenu.ReadCatalog()`, which checks `permission_tier == "local_read"`. The `/` palette entry must be a **local WinForms navigation/action item**, not a write/control tool masquerading as `local_read`; the existing `tools.prepare` / `tools.decision` flow is unrelated. The AI model's text and voice must never auto-click, auto-fill, or grant popup consent.

### Existing physical backend has **no keyboard API**

`satou/control/gesture_windows_input_g14.py` explicitly handles bounded mouse events and scroll **only**, not keyboard. G24 needs a separately permissioned keyboard adapter and OS input lock extension with auditable fake tests. Do not route keystrokes through untrusted raw JSON or shell. Five slots are **fixed capacity**, not arbitrary injection from the LLM.

### Pointer error / takeover must remain honest

`satou/control/gesture_three_modes_g14.py` currently sets `TAKEOVER_PX = 6`, uses bounded movement, subpixel accumulator and scroll cadence. `gesture_runtime_g14.py` verifies initial centering and strict cursor readback; `manual_pointer_takeover` can originate from pointer mismatch, but the previous log does **not** prove which trigger occurred. Gather reason-coded, non-sensitive counters before tuning thresholds, and distinguish Win32 input failure from actual human takeover. Never merely increase tolerance to make failing sessions appear green.

### Gesture Mic hold ownership

VoiceEngine remains the **single recorder**. Gesture `capri_mic_hold` should be accepted only for locally approved Capri while managed `voice.ready` is true and mic is idle; an explicit gesture-owned token is required. On pose change, release the gesture-owned mic immediately, with a bounded minimum voiced interval and existing Whisper/F8 confirmation. **Do not cancel a manual F9-owned recording** just because a gesture changes, and do not start a second mic when one is already active. Handle early hand loss, UI close, character switch, F12, stale IPC and voice bridge disconnect fail closed.

### Cloud / privacy / secrets

Do not transmit MediaPipe landmarks, camera frames, desktop coordinates, raw keyboard events, selected files, private memory or mic audio through Groq. Companion cloud remains synthetic-only text, Assistant local Qwen remains tools-authorized through separate explicit approval. Store only validated local settings; no plaintext raw recorded sensitive input in logs. No camera auto-start on launcher or settings open.

## 7. Immediate next work

1. Carry out **G17 native pointer+scroll reliability** audit first (source-level fault separation, mock reproduction, owner-approved real tests after offline QA).
2. Preserve G16 owner evidence here and create recovery checkpoint before new runtime input changes.
3. In parallel, design **G18 fixed gesture classifier** and **G19 JSON UI schema** as **pure offline** modules; don't wire destructive effects until G17 passes.
4. Implement **G20 slash popup** without a direct control or consent shortcut; add live actions only in G21 onwards.

## 8. Operator commands / source links

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-gesture-custom-actions-roadmap
# if existing local branch: git switch feature/c16-g17-gesture-custom-actions-roadmap

python -m unittest discover -s tests -p "test_c16_g16_unified_voice_gesture_source_contract.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

This planning branch changes **documentation only**: the new custom gesture controls, slash popup and keyboard injection are **NOT live yet**. Read `docs/C16_G16_CAPRI_UNIFIED_VOICE_CHAT_GESTURE_QA.md`, `docs/C16_G144_SUBPIXEL_SCROLL_CENTER_QA.md`, `docs/C16_G15_CAPRI_GESTURE_INTEGRATION_QA.md`, and `docs/PROJECT_STATUS.md` before changing code.
