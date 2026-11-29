# C4.3 — Dock-Safe Controls, Avatar Always-On-Top & True Bubble Auto-Clear

Date: 2026-11-29 (Asia/Jakarta)  
Base: `feature/c4-2-dock-chat-readability`  
Branch: `feature/c4-3-dock-safe-bubble-autoclear`  
**Status: candidate. C4.3 owner Windows QA & visual confirmation NOT YET RUN.**

## Owner requirements and C4.2 checkpoint

Owner's `Pasted text(20261129-131333).txt` shows **1001 headless Windows desktop smoke checks PASS**, C4.1/C3.3/C2/gesture suites **308 PASS, one Windows symlink SKIP**, WinForms build PASS, C4.2 final green marker. However, owner screenshots showed the **Chat / All Chat / Mic** toolbar covering the dock, and bubble text returning on avatar hover after it disappeared.

**Non-negotiable owner correction:** if **Always on Top** is ON, Capri's avatar must remain in front of its own dock **in every normal visible state**, even when a passive bubble is the only other surface. The earlier idea of automatically putting Capri behind the dock in bubble-only mode was rejected. Topmost OFF still follows the owner setting. Windows secure desktop/full-screen-exclusive/system-level overlays cannot be overridden by ordinary application windows.

## Implemented C4.3

### 1. Dock obstacle is part of overlay placement

`CapriChatPlacement.Hover` now optionally takes the **actual visible dock rectangle**. Even if a BELOW candidate fits on the monitor, it is rejected if it intersects the dock. It tries ABOVE first, then full-fitting LEFT/RIGHT sides avoiding the dock. Only physically constrained screens fall back to the previous clamped position; avoiding all overlap cannot be guaranteed there. The 12px offset and old BELOW-first behavior are **unchanged when there is no dock obstacle**.

`CapriHoverBar.Follow` and `CapriQuickComposer.Follow/ShowNear` forward that optional obstacle, and both AvatarForm entry paths obtain it through `VisibleCapriDockObstacle()` only when the dock is visible. This works for seated or nearby Capri; it doesn't move the avatar or dock.

### 2. Always-On-Top uses owner selection in all normal desktop states

`AvatarForm.EnsureTopmost` now uses `requestedTopmost` for Capri, instead of unconditionally overriding the OFF setting. When ON, it keeps the avatar in the Windows topmost band, including normal idle, reply bubble-only, perched on a window, dock seated, laying down, and during interactive hover/composer use. The local dock's topmost HWND is reasserted below Capri if the two visible rectangles intersect, **whether or not the pose is marked seated**. Other Capri-owned overlays are then placed above the avatar, without activating a foreign window. The bubble's `VisibleChanged` callback also triggers immediate z-order repair on passive Show/Hide/expiry, independent of toolbar visibility.

The previous *owned UI dropdown* and safety guards are preserved so choosing settings or native Win32 menus isn't broken. The Win32 secure desktop, truly exclusive full-screen programs and other system-managed UI remain OS-governed. No gesture input, F12/ESC or camera permission is changed.

**Owner-only forms:** speech bubble and both Quick Input entry points use the Capri avatar as their WinForms owner rather than the dock, preventing show/hide from indirectly lifting the dock above the avatar.

### 3. Final bubble is temporary, not revived by hover

The old `ShowRememberedCapriAnswer` avatar-hover replay code and its unused state were removed from AvatarForm. Hover now **only manages Chat/All Chat/Mic**, never replays the last answer. New answers from trusted runtime events still show their own bubble normally.

`CapriAnswerVisibilityPolicy` still never expires an unfinished/streaming answer or non-final voice review; for a **completed** answer its timer is a fixed deadline even if the pointer is over the bubble. `CapriAnswerBox.ClearExpiredAnswer` hides the window and clears its transient text/state. It does **not** delete ChatPanel's actual question/answer history, transcript, memory or previously approved tool results. Explicitly clicking to expand may reset the active bubble's timer; simply hovering does not.

`Settings → Chat → Bubble auto-clear (detik)` now supports **0–600 seconds** (0 disables auto-clear; default existing 6 seconds; 60/180/300/600 cover 1/3/5/10 minutes). The settings description clearly says the bubble cannot be reanimated just by hovering. Changing a value applies to the current visible final bubble with a new timer, not to saved Chat history. Old valid saved preferences remain supported; no automatic cloud sharing.

## Regression QA on Windows

```powershell
git fetch origin feature/c4-3-dock-safe-bubble-autoclear
git switch --track origin/feature/c4-3-dock-safe-bubble-autoclear
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c4_3_dock_bubble_qa.ps1
```

The command runs **7 new offline wiring-invariant tests**, C4.2 headless desktop smoke with **six additional C4.3 assertions** (dock obstacle, Quick Input obstacle, empty obstacle backwards compatibility, side fallback, Always on Top ON/OFF, and bubble-only topmost), then the full C4.1/C3.3/companion regression stack and WinForms build. The prior Windows symlink test can be skipped for lack of privilege. All tests are synthetic; nothing launches the camera, desktop avatar, microphone, LLM, or model tools.

**These are QA targets, not claimed results.** A green `[C4.3] Dock-safe overlay, fixed bubble expiry, Always-On-Top QA PASS.` marker is required before owner visual acceptance.

## Manual visual acceptance

After green QA, run `Start-Capri-Full.cmd`.

1. Open **Settings → Avatar → Always on Top** and make sure it is **ON**. Put Capri on the dock. Hover to reveal Chat/All Chat/Mic. The bar must choose above or a fitting side, not cover the visible dock. Click all three buttons to verify hit targets. Open Quick Input with right-click; it must also remain outside the dock.
2. With only a bubble response present and the toolbar hidden, **Capri must remain in front of its dock**, not fall behind. Test idle/floating/perch/laydown, dragging, dock minimized/reopened, and dock focus changes.
3. Set Chat bubble duration to **5 seconds**, send a short question, then keep the pointer hovering on the bubble and/or on the avatar. After the final reply is shown and the timeout passes, bubble disappears. Hover again: **no old bubble**. Open Chat/All Chat: the response text remains there.
4. Set timeout **0**: the final answer should stay visible until another UI action hides it. Then test 60 and 180 seconds and verify they are persisted after restart.
5. With Always on Top **OFF**, Capri must no longer be forcibly promoted simply because it is the Capri character. Switch it back ON and verify it appears over the dock without requiring a restart.
6. Re-run F12 during gesture preview or held click, mic, voice review and Quick Input. Verify neither the gesture fail-safe nor typed/voice conversation/history changed. No Groq/memory/web action should result from UI positioning.

## Cautions

- An invalid or extremely narrow monitor geometry may still require a clamped fallback with some overlap. Report this honestly and use screen/work area bounds.
- The fixed timer begins once the final answer is displayed, not at the end of audio narration. C5 can revisit playback-aware UX separately.
- Other system or security-level windows may be above normal topmost windows; this feature does not attempt to bypass Windows.
- No automatic memory writes, cloud sync, web search extension, background service, or screenshot capture.

## Next milestones

If C4.3 passes owner visual acceptance, **C5 Voice Interaction Quality** is next: Supertonic latency / long-turn interruption and readable spoken brevity. C6 natural conversation and C7 stability/privacy integration follow. Avoid unbounded visual feature creep or modifying the accepted gesture control algorithm.


## Owner Windows QA checkpoint — 2026-11-29

Owner supplied `Pasted text(20261129-133332).txt` and requested progression to the next milestone.

- `scripts/c4_3_dock_bubble_qa.ps1` completed with **7/7 new C4.3 wiring tests PASS**.
- Windows headless desktop smoke: **1007 checks, 0 failures** (6 more checks than C4.2).
- C4.1 preview/gesture suite: **187/187 PASS** (14 + 43 + 49 + 29 + 37 + 15).
- C3.3 and earlier companion/memory regression: **121 passed, 1 Windows symlink permission SKIP, 0 failed**.
- Aggregate unit tests: **315 passed + 1 skipped**, and the final marker `[C4.3] Dock-safe overlay, fixed bubble expiry, Always-On-Top QA PASS.` appeared.
- WinForms build completed (non-blocking pre-existing `SettingsForm.receiveFacts` CS0649 warning). `Start-Capri-Full.cmd` reached ready state. One observed Groq-routed response delivered through Supertonic.
- Voice baseline in that session: Supertonic first phrase ready **239 ms**; first synthesis **1477 ms**, first audio **2.25 s**, single-chunk playback **1.71 s**, total stream elapsed **4.01 s**, `underruns_ge_1s=0`. These are **one-run diagnostics**, not benchmark averages.
- The log itself does **not** prove every manual C4.3 visual interaction (dock-safe placement, fixed 5-second expiration or Always-on-Top across all states). Treat implementation and automated QA as accepted; keep visual owner acceptance scoped to reported behavior, without inventing screenshot evidence.

**Checkpoint:** C4.3 automated QA accepted and owner advanced to C5. Focus next milestone on measured speech playback latency/stop behavior; preserve C4.3 UI, gesture and privacy contracts. No auto merge, tag or cloud-memory transfer.
