# S15 Capri Night City chat: staged UI contract

Base branch: `feature/s14-capri-sprite-state-regression-fix`. Capri only; Satou retains the minimal-dark chat. This is an incremental replacement of the monolithic `ChatPanel`, **not** a second transcript store or voice backend.

## Current microphone reliability audit — S15 C6.7.2 (implemented; Windows QA pending)

The owner tested C6.7.1 successfully at the unit/build level (**37 Python tests / 609 desktop smoke checks**, 0 failures), yet real spoken questions still sometimes hit `8s no speech → discard`, while other captures produced valid Whisper transcripts and Capri answers. Thus the destructive 8-second gate, not the response/TTS path, was the remaining bug. The new `feature/s15-c6-7-2-mic-timeout-evidence-audit` branch separates **acoustic activity** from FFT speech confidence. Continued modulated audio prevents an 8s cut-off; when uncertain audio quiets or reaches the 20s cap it takes the local `verify → Whisper → human F8 confirmation` path rather than throwing PCM away. Pure silence and stationary background noise still discard at 8s, and a one-off impact sound is insufficient evidence. FFT errors retain raw sampled PCM energy for recovery. The optional `[MicAudit]` console counter is aggregate-only and does not log recordings.

**New stage tests and source-to-log reasoning:** [S15_C6_7_2_MIC_TIMEOUT_AUDIO_AUDIT.md](S15_C6_7_2_MIC_TIMEOUT_AUDIO_AUDIT.md). Local policy mirror 13/13, but **Windows Mic acceptance and full repository tests are pending**. Preserve all previous C5.7 bubble, C6.2.2 Night City UI, single F9 recorder, tool permission, and model privacy decisions.

---

## Current audio correction — S15 C6.7.1 (implemented; Windows QA pending)

Owner logs for C6.7 revealed the Mic **discarded true user speech at 8 seconds** even though manually stopping the same input let Whisper transcribe and Capri answer. The C6.7 unit test also failed 1 of 8 checks (`heard_speech` never became true in a synthetic voice case), while existing C6.6/C6.5 and .NET smoke tests passed. C6.7.1 now uses **strong vs possible voice evidence**, prevents the first spoken frame poisoning ambient calibration, and passes uncertain but speech-like captures through the **existing local Whisper VAD** instead of immediately discarding them. Noise-only still discards at 8 seconds; strong voice follows 3-second quiet timeout; 20-second cap and manual F9 are preserved. The local synthetic sanity reproduction passes 8/8, while full Windows acceptance is pending. No model/provider, memory, tool permission, UI bubble or Chat/All Chat changes.

**Current branch:** `feature/s15-c6-7-1-mic-speech-recovery`. Regression tests and safe Windows comparison: [S15_C6_7_1_MIC_SPEECH_RECOVERY.md](S15_C6_7_1_MIC_SPEECH_RECOVERY.md).

---

## Current audio reliability — S15 C6.7 (implemented; Windows QA pending)

Capri hover Mic can confuse *loud outdoor noise* with human speech when using C6.6's bare RMS >= 460 rule. The new branch `feature/s15-c6-7-noise-resilient-mic-silence` adds a brief adaptive background-noise calibration, 180–3400 Hz voice-band and broadband/rumble filtering, a sliding speech-modulation check, and a conservative local noise-floor tracker. Retain 3 seconds of quiet after voice and 8 seconds with no voice; **stop after 20 seconds maximum regardless of continuously loud noise**, with audio-driver-stall deadline enforcement. Keyboard F9, the existing VoiceEngine ownership, Capri bubble, Chat/All Chat, C6.2.2 UI and privacy/model policies are unchanged.

The filter is deliberately offline and lightweight, **not speaker identification**. Human speech from nearby TVs/outside and a very quiet user's voice are limitations; optional noise sensitivity or offline VAD can be evaluated after actual Windows audio tests. Test instructions and recovery: [S15_C6_7_NOISE_RESILIENT_MIC.md](S15_C6_7_NOISE_RESILIENT_MIC.md). **C6.7 Windows/audio acceptance pending**.

---

## Current reliability stage — S15 C6.6 (implemented; Windows QA pending)

Owner-requested refinement after C6.5: **GUI Mic auto-stops after 3 seconds of quiet following speech**, discards recordings with no detected speech after 8 seconds, and keeps the preexisting manual F9/ESC behavior. Only local PCM amplitude is inspected; the existing VoiceEngine owns recording/STT/tools and the callback only queues events. Responses to questions asked through the hover Mic now appear in the **accepted Capri bubble** rather than automatically opening full Chat; manual Chat/All Chat still overrides the bubble. Capri Chat adaptive resizing now **preserves the current top edge**, including after user dragging the panel high on screen, rather than re-anchoring to an obsolete bottom coordinate. All Chat stays fixed-height and read-only, with C6.2.2 repaint/C6.3 scroll behavior unchanged.

Branch: `feature/s15-c6-6-mic-silence-bubble-chat-position`. Detailed source changes, regression tests, acceptance procedure and rollback: [S15_C6_6_MIC_SILENCE_BUBBLE_CHAT_POSITION.md](S15_C6_6_MIC_SILENCE_BUBBLE_CHAT_POSITION.md). **Native Windows build, audio and UI acceptance pending**. No model, Groq, Ollama, memory, STT/TTS, tool permission or private settings edits.

---

## Current voice-interaction stage — S15 C6.5 (implemented; Windows QA pending)

Following the owner's confirmation that C6.4 Chat/All Chat user+Capri text pairs work, S15 adds the requested **interactive hover microphone** and **small live `MM:SS` timer to the right of Mic**. Normal toolbar width stays **126×38 px**; authoritative `voice.phase=recording` temporarily expands it to **178×38 px**, highlights Mic, and shows an 8pt, Night City-themed elapsed counter. It returns to normal when recording stops. The GUI does **not** directly access the microphone, synthesize F9 keys, transmit audio through IPC or grant tool permissions. One exact `voice.control` message on the existing local pipe is validated by Python and dispatched on the same `VoiceEngine` loop that already handles F9. A `voice.ready` handshake, single in-flight request, **650ms double-click debounce**, strict Capri/phase guards, bounded response, and fail-closed mic errors protect recording state. GUI-initiated mic capture defers recording-time Chat auto-open so the timer is visible; keyboard F9 behavior remains as configured.

**Implementation:** `feature/s15-c6-5-mic-voice-bridge-timer`. Validation and recovery: [S15_C6_5_INTERACTIVE_MIC_AND_TIMER.md](S15_C6_5_INTERACTIVE_MIC_AND_TIMER.md). **Source committed but native .NET build, offline Python tests, smoke checks, and hands-on mic/timer acceptance are pending**. No Groq/Ollama/model, memory, or private settings changes.

---

## Current UI refinement — S15 C6.4 (implemented; Windows QA pending)

The owner approved C6.3 and provided a successful **Windows .NET build and 603 smoke checks / 0 failures**, plus a working Capri voice session. New requirement: **display the user's original question as well as Capri's response** in both Chat and All Chat. C6.4 adds right-aligned **KAMU** prompts and left-aligned **CAPRI** replies using the existing Night City palette and trusted in-memory `ChatPanel.turns`. Chat keeps its composer; All Chat Single/Semua remains **read-only** while displaying whole question/answer pairs. Pending user questions appear immediately, before the first answer token. No second transcript store, microphone/model changes or permission bypass.

Branch: `feature/s15-c6-4-chat-user-question-pairs`; detailed behavior, UI/recovery notes and Windows acceptance: [S15_C6_4_CHAT_USER_MESSAGE_PAIRS.md](S15_C6_4_CHAT_USER_MESSAGE_PAIRS.md). **C6.4 Windows validation pending; C6.3 smoke count must not be attributed to C6.4.**

---

## Current UI integration — S15 C6.3 (implemented; Windows QA pending)

Following the owner's **visual acceptance of C6.2.2** (repeating border stripes resolved), work continues in `feature/s15-c6-3-answer-history-scroll-continuity`. This phase stabilizes the **read-only answer viewer** without visual redesign: the combined **Semua** list follows streaming text only when at its end; scrolling older responses preserves the reader's position, including on new questions, voice phase transitions and Chat Settings updates. In **Single**, the selected response stays near the same page after the 50-turn history cap evicts older turns. User interaction in the answer area/scroll track counts for auto-hide. No new transcript database or duplicated chat stream.

Full implementation, smoke contracts and owner acceptance checklist: [S15_C6_3_ANSWER_HISTORY_SCROLL_CONTINUITY.md](S15_C6_3_ANSWER_HISTORY_SCROLL_CONTINUITY.md). **C6.3 is implemented but not yet Windows-tested**. The owner accepted C6.2.2 visually; no numeric build/smoke logs for that branch were supplied.

No changes to the stable C5.7 bubble, the accepted C6.2.2 resize visuals, voice, provider routing, memory, permissions or user settings.

---

## Current UI stabilization — S15 C6.2.2 (implemented; Windows QA pending)

The owner reported **repeating angled border lines when resizing All Chat → Semua to a tall window**. C6.2.2 replaces the changing native clipped region of Capri's nested Night City answer panel with a fully cleared/repainted chamfered surface, adds resize invalidation for old/new dirty bounds, and shares pure geometry for frame corners. Target: only one border after every interactive enlarge/shrink, including empty-answer state and multiple monitors. **No All Chat Single/Semua behavioral changes, no accepted bubble styling changes, and no model/provider updates.**

New branch: `feature/s15-c6-2-2-nightcity-resize-repaint-stability`. Test/rollback instructions: [S15_C6_2_2_NIGHTCITY_RESIZE_REPAINT_STABILITY.md](S15_C6_2_2_NIGHTCITY_RESIZE_REPAINT_STABILITY.md). Windows build/smoke/visual acceptance is still pending.

---

## Current UI refinement — S15 C6.2.1 (implemented; Windows QA pending)

On the Capri **All Chat** read-only viewer, a compact header button switches between **Single** (one answer, `< / >` paging) and **Semua** (all existing assistant answers in one vertically scrollable view). The button displays the *action* (Semua when in Single mode, Single when in Semua mode). Questions and input are never shown in All Chat. Selected page and unsent chat draft are preserved when toggling. Opening All Chat starts in Single mode. No changes to the trusted ChatPanel request stream, model routing, voice or owner-accepted C5.7 bubble.

Implementation, smoke contracts and acceptance: [S15_C6_2_1_ALLCHAT_SINGLE_ALL_TOGGLE.md](S15_C6_2_1_ALLCHAT_SINGLE_ALL_TOGGLE.md). **No Windows build/smoke confirmation yet** for C6.2.1.

---

## Current UI stage — S15 C6.2 (implemented; Windows QA pending)

Following owner feedback that Chat and All Chat still looked like the old panel, the Capri ChatPanel now has **two distinct Night City presentations** sharing the exact same turns, request transport and permission logic:

- **Chat:** minimal current reply + actual input and trusted tool/slash controls
- **All Chat:** read-only one-answer viewer, `<` / `>` page controls, no composer, no user questions and no old concatenated transcript
- Visual chrome uses **dock theme** (Capricorn magenta / Cyberchip cyan), dark chamfered panels, thin neon borders/rails and a small colored scroll track; Satou remains minimal dark, with its previous controls
- Switching viewer → Chat is explicit and does not clear drafts; tool permission preview always stays in the trusted Chat editor
- Accepted **C5.7 bubble** styling and placement are untouched; C6.1 overlay arbiter remains in place

Details, smoke contracts and hands-on acceptance: [S15_C6_2_NIGHTCITY_CHAT_ALLCHAT_SPLIT.md](S15_C6_2_NIGHTCITY_CHAT_ALLCHAT_SPLIT.md).

**C6.1 and C6.2 are not yet Windows-accepted**. Do not start an authenticated microphone bridge or modify model routing as part of this design-only stage.

---

## Current next phase — S15 C6.1 (implemented; Windows QA pending)

New branch `feature/s15-c6-1-overlay-lifecycle-draft-stability` starts from accepted C5.7, leaving all bubble geometry and visual constants unchanged. It coordinates Quick Input, passive answer, hover toolbar, full ChatPanel, Settings and radial/emote menus; preserves **unsent drafts across dock-theme recreation**, but discards Capri-specific text/overlays when a managed character identity changes. Added pure policy smoke checks and a negative-X monitor geometry scenario. **Mic hover remains an F9 guidance button**: real voice bridge will be a separate C6.2 with explicit permission design. No model/provider changes.

**Handoff and acceptance:** [S15_C6_1_OVERLAY_INTEGRATION_STABILITY.md](S15_C6_1_OVERLAY_INTEGRATION_STABILITY.md). Windows build, new smoke count and manual QA have not yet been confirmed for C6.1; this is **not** an owner-accepted milestone yet.

---

## Accepted UI checkpoint — S15 C5.7 (26 November 2026)

**Owner confirmed C5.7 safe/stable in the latest Windows visual test.** Preserve the accepted bottom-spacing fix (10px above/8px below text), measured compact height, small attached expand tab, 4-direction tail, justified newest paragraph, and Capri Settings behavior. This checkpoint supersedes the *Windows QA pending* status of C5.1–C5.7 in the historical stage notes below; those sections are retained as implementation history, not the current test verdict.

**Recovery documentation (read first before changing chat/UI settings):** [S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md) contains the accepted source SHA, detailed visual constants, ChatPreferences defaults and validation, settings JSON paths, safe PowerShell backup/restore commands, rollback commands and next-stage checklist.

**Verification scope:** the latest build/smoke numbers actually supplied by the owner are from C5.5 (successful Windows .NET build with one existing CS0649 warning; 586 checks, 0 failures). C5.7's owner "sudah aman" confirms usability; a new C5.7 build/smoke log was not supplied. Do not misattribute C5.5's test count to C5.7.

**Frozen scope:** no changes to Groq/Ollama provider routing, personal memory, voice, permissions or avatar motion. The model topic has been explicitly deferred. Future work: S15 C6 integration/regression QA, then independent roadmap items only when deliberately selected.

---

## C5.2 — Side fallback when the speech bubble cannot fit above (Windows QA pending)

**Reported visual issue:** with Capri at the top of the monitor, the bubble fell **below** her head and could visually overlap the sprite even though the left or right of the screen was free.

- Placement priority for the default **Above** setting is now: **above → left → right → below**. Left/right candidates must fit the full bubble in the same monitor's working area and must not intersect a visible hover toolbar or Quick Input. A **Below** preference set in C5.1 remains an explicit user choice: below first, then lateral alternatives if its requested side is blocked.
- Left/right bubbles align vertically to the **visible Capri sprite bounds**, not to the large transparent avatar form. The nearest side is chosen by availability (left first, otherwise right); the monitor edge is never crossed. Below is reserved for monitors where neither side fits.
- `CapriAnswerBox.BubbleShape` now paints a real triangular **horizontal speech-tail**, pointing **right from a bubble on Capri's left** or **left from a bubble on Capri's right**. Existing top/down tail directions are retained for vertical placements. `CapriBubbleTailPolicy` centrally computes direction and target tip, clamped so the tail cannot intersect rounded/chamfered corners.
- The 14px tail inset is reserved during text measurement, so side bubbles keep their truncated text and `↗` expand control readable, without a scrollbar.
- C4.4's toolbar/composer collision avoidance remains in place; when both controls hide, bubble returns to the best currently available position. All Chat/history, tool gating, face/mouth animation, gravity and shadow are unchanged.
- Smoke tests cover top-edge left fallback, top-left right fallback, top-right left fallback, constrained-window below fallback and all four tail directions. Requires Windows build, smoke and visual QA before acceptance.

## C5.1 — Chat Appearance & Behavior Settings (implementation; Windows QA pending)

**Accepted baseline:** C4.4 was verified by the owner on 25 November 2026: `Satou.Desktop` built successfully (one unrelated `SettingsForm.receiveFacts` warning), **569 smoke checks passed**, and the dynamic hover/composer/bubble behavior was reported stable. C5.1 must not change that baseline until a setting is explicitly edited.

- New **Capri-only** settings in Settings → Chat → **NIGHT CITY · SPEECH BUBBLE**. Satou's minimal-dark chat remains unaffected.
- Values are persisted in `workspace/avatar/chat-preferences.json` under `ChatPreferences`; loading existing files without the additional keys applies the same default bubble layout. No transcript, memory, API key or tool permission is written here.
- Defaults and ranges:
  - `BubbleMinWidth = 168` (140–220 px)
  - `BubbleMaxWidth = 250` (200–380 px, never below minimum width)
  - `BubbleMinHeight = 58` (52–90 px)
  - `BubbleMaxHeight = 132` (100–200 px, never below minimum height)
  - `BubbleFontTenths = 90` (**9.0 pt**, allowed 8.0–12.0)
  - `BubbleOpacityPercent = 100` (60–100%)
  - `BubbleGap = 6` (2–30 px from Capri's visible sprite silhouette)
  - `BubblePreferredSide = "above"` (above/below; falls back when the preferred side cannot fit).
- `CapriAnswerBubblePolicy.Measure` accepts optional bounded dimensions; default overload behavior remains identical to C4.4. It still displays an ellipsis and an **↗** expand button for overflow, never a scrollbar. During streaming the newest text remains visible; after completion the beginning of the answer is retained.
- `CapriAnswerBox.ApplyAppearance` updates font, opacity and dimensions immediately, reflows the existing text without restarting the response timer, and has no effect on audio, gravity, floating shadow or chat permission state. `AvatarForm` refreshes the current placement after Settings → **Terapkan perubahan**. Existing hover/composer reservation and monitor edge avoidance still win over the requested bubble side.
- Input composer remains **290×46** with one right-hand **/** button; three icon-only hover actions remain **126×38**. Their independent auto-hide settings continue unchanged: Hover=2s, Input=18s, Bubble=6s after completion, Full Chat=25s.
- Smoke tests cover nondefault width/height, side/gap geometry, JSON roundtrip, legacy defaults and rejection of invalid or invisible preferences.
- **Not yet validated on Windows:** run the build, smoke checks and visually test font and opacity changes while a bubble is open, left/right edges, near taskbar, and reset to default.

## Validated baseline — 25 November 2026 (C2.3 accepted on Windows)
The owner confirmed the C2.3 hover placement is now correct across idle, perch and laydown. Preserve these facts during C3/C4:
- Capri hover contains **three icon-only buttons**: Chat, All Chat, and Mic. Compact chrome **126×38px**; uses `DockVisualStyle` palette (`capricorn` magenta or `cyberchip` cyan), with chamfered industrial edges, no text labels, hover tooltips.
- Hover is attached to native sprite **visible alpha bounds**, not `AvatarForm.Bounds`. `CapriDesktopAnimations.TryVisualScreenBounds` measures frame-0 alpha (threshold 12), caches by native clip, projects using sprite scale, standing/seat offset and facing; keeps base-pose anchor stable during blink/glitch. Equal **12px gap** above or below visible sprite; below preferred, above when working-area bottom is unavailable.
- Pointer-outside hide defaults to **2 seconds** (range 1–15). Existing combined ChatPanel idle auto-hide defaults **25 seconds**, disabled at 0; Bubble auto-hide is now active at **6 seconds** after a completed answer (C4.3).
- Capri Pose floating settings: chance `CapriFloatingReleaseChance=12%` (0–100), repeated releases `CapriFloatingRepeatDrops=3` (0 disables, max 10) within `CapriFloatingRepeatRadius=90px` (20–250) and 15 seconds. Releasing after an actual drag only checks floating if no surface snap; clicks don't reset floating lock.
- Owner's prior C2.2 Windows build passed (one existing `SettingsForm.receiveFacts` warning), with **543 smoke checks passed**. C2.3 visual anchor was subsequently confirmed correct by the owner; no claim of a fresh smoke/build for C2.3.
- Python voice still owns F9 recording. The Mic hover is currently a guidance action, **not** a second audio capture implementation.
- Asset mapping contract remains `docs/capri_sprite_mapping.json` and `docs/CAPRI_DESKTOP_NATIVE_ASSET_CONTRACT.md`. Never reintroduce discarded sprite effects.

## C1 — reusable geometry (implemented)
- `CapriChatPlacement.Hover`: centered on **visible sprite alpha bounds**, below by default; above near taskbar, clamped to working area.
- `CapriChatPlacement.Composer`: same visual anchor and a consistent 12px gap; used by C3.
- `CapriChatPlacement.Answer`: **above the visible avatar silhouette** by default, below near the top edge, with a bubble tail pointing toward Capri (C4.1); clamped to monitor.
- Geometry operates in screen pixels; no sprite animation state, tool access or audio code. Unit-like smoke tests cover edges.

## C2.1 — Night City hover refinement (implemented; pending Windows visual QA)
- **Default BELOW Capri** at **4px** from avatar bounds, centered. Moves ABOVE only when the lower working area (e.g. taskbar edge) lacks room; clamped horizontally to the active monitor.
- **Compact 184×42px** panel, a segmented three-button dock motif with chamfered industrial silhouette, thin colored rails, metal contact markers and Night City low-contrast text. Hover changes only the button's fill and accent.
- Palette is taken directly from `DockVisualStyle.ForTheme` matching the active `DockPreferences.Theme`. `capricorn` gives dark plum/magenta, `cyberchip` gives petrol/cyan. Other themes fall back to Capricorn for Capri-only Night City chrome. Changing the dock theme at runtime recreates the hover bar.
- The toolbar continues to own **no transcript, mic recorder, tool execution, or permission logic**. Keep existing C2 idle timeout, owner/topmost semantics and interaction guards.
- The pure placement smoke test covers normal/default, top edge, bottom/taskbar edge and right edge.

## C2.3 — native visible-sprite hover anchor

**Issue:** Capri's `AvatarForm.ComputeSize()` allocates one large transparent HWND for the maximum laydown sprite. `Hover(Bounds)` therefore places the bar at inconsistent distances from the actual idle/perch/laydown art.

**Fix:** `AvatarForm.HoverVisualBounds()` selects the stable base pose (`idle`, `perch` or `laydown`) and corresponding normal/flipped source. `CapriDesktopAnimations.TryVisualScreenBounds()` measures the first frame's nontransparent pixel rectangle once (alpha >=12), caches it, and projects it using the renderer's exact standing/seat offset, native cell height, scaling and mirror rules. No extra screenshots, screen OCR, animation changes, or new assets are required.

- Hover bar is centered on the **visible artwork** and retains **12px space from the visual silhouette** both below and above.
- When the lower monitor work area is full, the bar switches above the visible head, not above the giant transparent HWND. Surface pose remains attached to taskbar/window; shadow/gravity unchanged.
- Blink, talk, glitch and sleep keep the stable **base-pose anchor** so one-shot animation frames cannot jiggle the toolbar. In other non-idle non-seated scenes or absent PNG art, fall back to existing form bounds.
- Regression tests verify equal vertical clearance across synthetic idle/perch/laydown visual rectangles in normal and taskbar-constrained positions.
- Needs Windows .NET build and live checks before declaring visually confirmed.

## C2.2 — compact hover + configurable floating release

- Three Night City actions render as **icons without visible labels** in a **126×38 px** chamfered bar. AccessibleName/hover tooltips still identify Chat, All Chat and Mic. No separate icon asset dependency or theme colors are introduced: the vector icons use the active dock palette.
- Bottom bar is placed **12 px below avatar window bounds** (lower than C2.1). When the lower work area is blocked, the top bar is shifted **18 px toward the avatar** relative to a flush-to-bounds placement. Composer geometry remains independent.
- Floating/hover is not a chat action. Capri Pose settings add three persistent fields: `CapriFloatingReleaseChance` (default 12%, 0–100), `CapriFloatingRepeatDrops` (default 3, 0 disables, max 10) and `CapriFloatingRepeatRadius` (default 90 px, range 20–250). A release counts toward the repeated-drop streak only when it is within the configured radius of the previous release and inside 15 seconds.
- Floating is considered **only if drag moved and no real surface snap succeeded**. A stationary click retains its original gravity state. Do not alter seat attachment, directional facing, or the existing floating shadow contract.
- Neither the toolbar nor these settings start microphone recording or use AI/tool permissions.

## C2 — quick actions (first iteration implemented)
- `CapriHoverBar`: separate rounded Night City panel with non-activating window semantics; buttons for Chat / All / Mic.
- `AvatarForm.TickCapriHover`: hover detection and repositioning at 120ms cadence, default hide 2 seconds after pointer leaves avatar and bar. Automatically hides during drag, teleport, menus, settings and avatar hidden.
- Chat opens existing `ChatPanel`; All Chat invokes `ChatPanel.ShowAllNear` (preserves the existing history and tool gates).
- **Mic is a guidance button in this iteration**, not a voice start/stop button: Python owns F9 recording and the GUI has no trusted microphone-control transport. Clicking shows an F9 hint. Implementing a real Mic button later requires an explicit authenticated bridge action, not sending synthetic F9 keys.
- Visual accent uses dark-navy, muted electric-blue, rounded background. Do not obstruct desktop pet drag or its transparent regions.

## Auto-hide settings
The existing `workspace/avatar/chat-preferences.json` now accepts:
- `HoverHideSeconds` default 2 (range 1–15)
- `ChatHideSeconds` default 25 (0 disables, 1–300 otherwise)
- `ComposerHideSeconds` default 18 (0 disables; active C3)
- `AnswerHideSeconds` default 6 (0 disables; **active in C4** after a final reply)

SettingsForm shows these controls in the Capri Night City Chat settings page only. The **full ChatPanel** automatically closes after idle when the pointer is outside and no draft, pending response, tool permission or voice session is active. The separate C3 composer and C4 bubble now have independent timers.

## C3 — separate composer / slash tools (implemented; Windows QA pending)
- A **short right-click** on Capri opens/closes `CapriQuickComposer` (**290×46px**, compact C3.1), placed above/below `HoverVisualBounds()` by `CapriChatPlacement.Composer`. **Long right-click continues to open radial** (480ms hold unchanged). Satou still opens the original combined chat panel.
- Composer has a Night City chamfered border, actual text input, **one right-hand `/` tool button only**; press **Enter** to send or **Esc** to close (no extra send or X button). Colors use the current dock's Capricorn/Cyberchip palette. On theme change both hover and composer are recreated. It follows Capri while visible; switching pose uses the same validated base sprite-alpha bounds.
- **Single transport & permission contract:** `SubmitCapriQuick` shows the existing `ChatPanel` and calls `ChatPanel.TrySubmitQuick`, which invokes the existing `SendCurrent` validation, request/history, busy, calendar and tool confirmation rules. A pre-existing full-panel draft is never overwritten. No independent conversation state or second permission channel.
- The `/` button opens the existing **ChatPanel** plus `OpenToolPaletteFromRadial()` to reuse its catalog, path editor and tool decision UI. The composer then hides; it does not call tools directly.
- **Auto-hide:** `ChatPreferences.ComposerHideSeconds` default **18**, range **0–300** (0 disables). Only an **empty** idle composer is hidden, preserving unsubmitted drafts. Esc allows manual dismissal. It never erases a draft on failed submission.
- The full existing panel is still shown for responses until C4 square answer UI is implemented; this stage does **not** claim the separate answer box or direct Mic action is done.
- Tests cover geometry and preference defaults. New WinForms GUI and interaction changes still require a local Windows build, smoke and hands-on test.

### C3.1 — user-requested compact composer polish
- Validated earlier C3 on Windows: owner reported `dotnet build` success and **551 smoke checks passed** before this compact revision.
- The composer is now **290×46**, a two-column `input | /` bar with the tool action only at the right edge. The input is 9pt, and the Night City chamfer/rail palette is unchanged.
- `Enter` still submits through existing ChatPanel; `Esc` closes and draft-safe timeout still applies. Slash opens the existing tool menu and never bypasses permissions.
- **C3.1 accepted by owner** on 25 Nov 2026: Windows desktop build succeeded with one unrelated `SettingsForm.receiveFacts` warning; **551 smoke checks passed**; compact layout was confirmed visually correct. This is the accepted baseline for C4.

## C4.4 — bubble follows live hover/composer visibility (accepted on Windows)

**Requested behavior:** the compact answer bubble drops back toward the visible Capri sprite when the three hover actions or Quick Input disappear, and rises again to avoid the controls when either is shown.

- `CapriOverlayReservationPolicy.Active` returns the **actual bounds of a visible overlay only**. When Quick Input is open, its window reserves the space; otherwise the visible Chat/All/Mic hover bar does. When both are hidden, it returns `Rectangle.Empty`; a previously hidden toolbar must never leave phantom space above Capri.
- The same `CapriChatPlacement.Answer` collision-aware placement remains authoritative. With a live overlapping toolbar or composer, it lifts the bubble at least **10px above** that control, or picks a free side near a monitor edge. When no overlay is visible, the bubble returns to its normal **6px gap above the visible sprite**.
- `AvatarForm.TickCapriHover` updates toolbar/composer visibility **before** calling `FollowCapriAnswerBubble`, so the reply moves in the same 120ms UI tick when an overlay appears or disappears. On a new avatar-hover entry, the remembered reply is displayed *after* toolbar visibility is established, avoiding a one-frame low-to-high flash. No new response, AI call or repeated timer reset occurs from movement alone.
- Bubble pointer/tail alignment, compact size/ellipsis, C4.3 **6-second auto-hide default**, click/drag/falling suppression, canonical ChatPanel history and all permission rules remain unchanged.
- Regression tests cover no-overlay/hover-only/composer-only/both-visible priority, bubble returning down after hidden overlay, collision avoidance and taskbar geometry. A new pure visibility policy is linked into the smoke project.
- **Owner-validated** with a successful Windows build and 569 passing smoke checks. The hover/composer placement should remain unchanged unless the user adjusts C5.1 appearance settings.

## C4.3 — short bubble timeout and voice-independent floating idle

**User feedback:** bubble stayed visible too long; while voice was processing and speaking, the floating Capri body appeared frozen and its shadow vanished even though the mouth/talk animation kept playing.

- **Bubble timeout default: 6 seconds after the final answer** (was 20). The Capri-specific Chat settings page now names this `Bubble hilang (detik)`, with a 0–300 second numeric value. **0 keeps the bubble visible**. This is independent of Hover toolbar (2s), Quick Input (18s), full chat idle (25s), and the voice backend.
- Preferences record `AnswerHideRevision=1` distinguishes new settings from old files. A pre-C4.3 saved **20-second default** migrates to 6 when loading; old non-20 durations, including 0, are preserved. Settings saves revision 1, so an explicitly chosen 20-second value **from this release onward** remains 20. `CapriAnswerBox.UpdateHideSeconds` applies changes to an existing bubble immediately and restarts its final-answer countdown without discarding text.
- **Floating animation/physics independent of voice:** `CapriIdleMotionPolicy.ShouldBobAndSway` is the sole bob/sway guard used in `AvatarForm.OnPaint`, and does not accept a voice phase. Idle floating and subtle sway continue while voice state is `recording`, `processing`, `speaking`, or `idle`. Drag, falling, walking, dock transit, teleport and static motion still disable it.
- **Shadow independent of voice:** `CapriShadowStyle.ShowModernIdle` takes **falling**, not `voiceIdle`, as its sixth argument. A standing Modern Capri with an active floating lock retains its layered shadow while processing/speaking; shadow is hidden during an actual fall, drag, walk, teleport, or non-idle surface pose. Voice lips, talk sheets and TTS remain unchanged.
- Smoke tests cover: short default, old-default migration, custom/disabled timeout preservation, stable bob/sway during voice, and shadow safety. Existing C4 final-only expiry ensures a bubble never times out mid-stream.
- **Validation pending:** Windows `dotnet build`, smoke and on-screen QA of floating, processing and speaking are required before marking C4.3 accepted.

## C4.2 — speech bubble / hover collision and falling guard

**Reported visual regression:** when Capri is seated near the taskbar, the hover bar flips above the sprite and overlaps the compact answer bubble.

- `CapriChatPlacement.Answer(..., hoverReserved)` accepts the *reserved hover-bar rectangle*. If the default bubble collides with it, move the bubble **10px above the toolbar** whenever there is room. Near the very top of the monitor, move to the free left/right side rather than covering Chat, All, or Mic. Placement is clamped to the active monitor.
- `AvatarForm.ReservedCapriHover` derives that rectangle from the **same validated sprite-alpha bounds** as the bar; both on answer creation and every follow update. The bubble tail remains directed at Capri's visible silhouette.
- A completed answer is cached in the AvatarForm's display state, while the canonical text/history remains in `ChatPanel`. **Each new pointer-entry into Capri** calls `ShowRememberedCapriAnswer`, reopens the last reply, and refreshes the final-answer hide clock. Remaining on the sprite does not repeatedly reset the timer, and leaving/reentering revives it. If there is no answer yet, nothing is shown.
- All Chat/tool windows retain priority and hide the passive bubble, as before. Drafts and voice streams are not changed.
- `CapriHoverVisibilityPolicy.CanShowDuringMotion` disables the three floating action buttons whenever `capriGravity.Falling` or `dragging` is true. The hover form hides immediately on the next 120ms UI tick. A falling avatar does not create new actions or interrupt the reply already in progress.
- New smoke checks cover near-taskbar hover/bubble collision, top-edge side fallback and falling/dragging suppression. **Windows build and on-screen interaction tests remain pending for C4.2.**

## C4.1 — compact square speech bubble (implemented; Windows QA pending)

**User-defined reference:** small minimal square speech bubble above Capri with a short centered lower tail (`\\/`) pointing to the avatar, instead of a big rectangular mini-chat panel.

- `CapriAnswerBox` is now a hand-painted Night City speech bubble with a chamfered square outline and integrated **14px triangular tail**; no header, no large toolbar, **no TextBox/scrollbar**.
- Default anchor: `CapriChatPlacement.Answer` centers the bubble **6px above the visible sprite silhouette**. If it cannot fit above near the top of the monitor, the box drops below with the **tail pointing upwards** toward Capri; its bounds remain clamped to the monitor working area. The tail's horizontal tip is separately clamped toward Capri's center when the bubble itself reaches a monitor side edge.
- Bubble automatically sizes to fit its measured text, bounded by **168×58px minimum** and **250×132px maximum**. `CapriAnswerBubblePolicy.Measure` selects an appropriate width using injected text measurement, allowing deterministic smoke tests without GDI.
- When content exceeds that limit: no scrolling. The visible text is truncated with **ellipsis**. During streaming, newer text replaces older text within the bounded bubble; a completed reply displays its beginning. Only in overflow state does the **↗ expand** button appear; it opens the existing All Chat history for the full message.
- No separate text store, no tool permission changes, and **no change to the accepted C3.1 input or C2.3 hover**. The shared `ChatPanel.CapriAnswerChanged` source and C4 auto-hide policy remain intact (default 20 seconds after final answer).
- Smoke tests assert the new above/below positioning, screen-edge clipping, width/height caps, truncation/expand state and latest-streamed-text behavior. Windows build + visual acceptance are not yet confirmed.

## C4 — square answer box (implemented; Windows QA pending)
- `CapriAnswerBox`: separate **278×214px** read-only Night City reply surface with chamfered corners, a dock-theme rail, compact label and an **All Chat** history button. Uses `DockVisualStyle`; no new art, AI request transport, saved transcript or permissions.
- Placement follows `CapriChatPlacement.Answer(HoverVisualBounds(), Size, WorkingArea)`: anchored to native **visible sprite alpha bounds**, right-side default, automatically flips left when screen edge blocks the right. The 120ms avatar hover tick follows movement, seated/lying poses and workspace edges.
- `ChatPanel.CapriAnswerChanged` is presentation-only. The original ChatPanel retains the single source of turns/history, streaming partials, final responses, calendar, slash tool catalog and tool confirmations. C4 observes question creation, partial streaming, and final replies, not user input directly.
- Quick normal messages no longer force the large chat window to open. The box appears in a pending/typing state, updates with streaming partials, then shows the final answer. All Chat opens the canonical full history. Slash/catalog and calendar commands still use the full chat window for authorized UI.
- **Auto-hide** uses the existing `ChatPreferences.AnswerHideSeconds` (default **20**, 0 disables; range 0–300). Timer begins at **final answer**, not while streaming; hovering the box postpones close. Hiding never deletes conversation turns or interrupts an in-flight request.
- While the full ChatPanel is visible (manual history or tool workflow), C4 overlay hides to prevent duplicate/obscuring panes. Existing F9 voice auto-open settings remain authoritative; when the older full chat is auto-opened by a voice preference, its display takes precedence.
- The Answer box contains a vertically scrollable read-only text area. Answer text is bounded to 5000 characters as the existing GUI bridge requires.
- A pure `CapriAnswerVisibilityPolicy` provides testable final-only timeout gating and is included in the smoke project. Placement tests verify right-side default and left-edge fallback.
- No changes to Capri sprite mapping, drag physics, hover C2.3, composer C3.1, or Satou dark UI. Windows build, smoke and live visual checks are still required before accepting C4.


- Independent, small rounded answer box (default above/right, adaptive left/down) linked to the same underlying chat turns.
- Supports partial streaming, voice phase, and final replies; hide after `AnswerHideSeconds` without affecting history or an outstanding tool request.
- Answer and composer follow avatar/window movement; never steal focus during passive voice updates.

## Planned C5/C6 — polish + integration validation
- Night City appearance, opacity, fonts and size settings; monitor/DPI scaling, edge cases, no invisible mouse hitboxes.
- Validate F9 and real microphone bridge (only with explicit authorization), slash tool choices + confirmation, all-chat history, window follow, teleport, rest/laydown, manual drag and multi-monitor.
- Do not merge as fully implemented until C3/C4/voice integration pass Windows smoke/manual verification.

## Commands
```powershell
git fetch origin
git switch --track origin/feature/s15-capri-nightcity-hover-chat-foundation
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

**Build status:** source edits and static review completed, but Windows .NET build and live visual interaction still require local execution.
