# C4.2 — Capri Dock/Chat Overlay Placement & Readability

Date: 2026-11-29 (Asia/Jakarta)  
Base: `feature/c4-1-camera-preview-ui-polish`  
Branch: `feature/c4-2-dock-chat-readability`  
**Status: candidate. C4.2 Windows headless smoke, regression and owner visual acceptance pending.**

## Prior C4.1 owner acceptance

Owner provided `Pasted text(20261129-130529).txt` and said **"sudah aman"**. New C4.1 preview tests 14/14, related gesture suites 173/173, C3.3 and earlier regressions 121 passed + 1 skipped Windows symlink privilege: **308 passed, 1 skipped, 0 failed**. Dotnet WinForms build and `Start-Capri-Full.cmd` startup succeeded. Existing `CS0649 receiveFacts` and Python dependency warnings remained non-fatal. No live Camera Preview screenshot or explicit ON/HIDE/OFF transcript was included, so owner feedback (not independently inspected visuals) is the basis for final appearance acceptance. C4.1 checkpoint recorded on its base branch.

## Why C4.2

Existing Night City Chat/All Chat/Mic hover bar and quick text composer follow *visible sprite bounds*, with a 12px separation. Speech bubbles already have a side fallback and avoid visible toolbar/composer reservations. However, `CapriChatPlacement.Hover` previously only tried BELOW/ABOVE; if both were blocked (e.g. very tall avatar sitting near top/taskbar of a small screen), it clamped the bar or composer to the monitor bottom. This could overlap the avatar, obscuring the controls or the sprite.

## Change — narrow pure UI geometry

`apps/satou-desktop/CapriChatPlacement.cs` now tries the **full-fitting LEFT side, then RIGHT side**, only when neither vertical placement fits. Y is centered on the *visible sprite* and bounded by the current monitor work area. The side gap stays 12px by default and uses the existing caller's `gap` value when provided. Only a side placement **fully inside the work area** is allowed, even if Capri temporarily moves off-monitor. If the monitor cannot fit a complete side overlay, the previous safe clamped fallback remains (no offscreen coordinates where the overlay can physically fit). The normal BELOW-first and taskbar ABOVE placement is **unchanged**. No new persistent settings or camera/OS-input behavior.

Both `CapriHoverBar.Follow` and `CapriQuickComposer.Follow` already call this pure `Hover`/`Composer` policy, so there is no second placement implementation to drift out of sync. Native avatar location/TopMost remain unchanged; bubble text, history scroll, chat transport, request IDs and TTS are untouched.

`apps/satou-desktop-smoke/Program.cs` adds six deterministic checks: tall avatar hover bar moves left, tall avatar Quick Input moves left, near-left-edge fallback moves right, negative-origin monitor remains bounded, impossible narrow-monitor geometry remains on-screen, and temporarily off-monitor avatar coordinates cannot place a side overlay outside the work area. The previously accepted smoke checks for ordinary placement, taskbar pose families, popup reservations, side speech bubbles, composer and bubble collision, viewport and dock remain active.

## Privacy and stability gates

- No new camera, face/hand recognition, screenshot, read-file, network, cloud, memory, IPC, mic or input-injection call.
- Overlay movement is a local WinForms presentation coordinate update using the existing visible sprite bounds. No caller can move or grant permissions to Capri by changing the position.
- G25 gesture control, F12/ESC emergency release, preview HIDE/OFF/ON, TopMost safety, hover visibility during falling/dragging, full reply history and memory-review permissions are untouched.
- The historical baseline for normal monitor geometry is preserved in the smoke suite.

## Windows PowerShell QA

```powershell
git fetch origin feature/c4-2-dock-chat-readability
git switch --track origin/feature/c4-2-dock-chat-readability
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c4_2_dock_chat_layout_qa.ps1
```

This first runs the headless `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` full suite, including the five new geometry checks, then executes C4.1's full **309-case** test suite (308 previously PASS, one skipped for Windows symlink privileges), Python syntax checks and WinForms build. **Do not claim C4.2 PASS until owner runs this**. No need to grant camera permission for QA; .NET SDK restore may occur if packages are not installed.

## Owner acceptance after green QA

1. Start `Start-Capri-Full.cmd`, confirm the avatar/hover/chat behaves normally in an ordinary desktop area and near the taskbar; there should be no visible jump in familiar positions.
2. Use a safe small display or a tall avatar pose where both top/bottom positions are blocked: Chat/All Chat/Mic should move to a fitting side rather than cover Capri's body, and Quick Input should follow the same rule.
3. Test near the left/right edge or on a second monitor. The fallback should remain fully on the chosen monitor if enough space is available. On impossibly narrow areas, some overlap may remain; it must never be advertised as guaranteed avoidance.
4. Verify hover fades/returns naturally, speech bubble avoids the active toolbar/composer, chat still retains user drafts, and F12/Stop still releases gesture drag/mic/preview normally.
5. Check no changed Groq sharing, memory writes or web search dispatch.

**C4.2 remains a candidate pending PowerShell and live owner acceptance.**

## Next roadmap

After C4.2, avoid uncontrolled accumulation of visual polish. Prioritize **C5: voice playback latency and interruptibility**, with measurements and optional shorter narration while keeping full chat text. Follow with **C6: companion dialogue quality** and finally **C7: integration/privacy/recovery checks**. C3.4 per-record memory review can stay deferred until user needs it.


## Owner Windows acceptance — 2026-11-29

Owner supplied `Pasted text(20261129-131333).txt`: PowerShell `scripts/c4_2_dock_chat_layout_qa.ps1` completed successfully. Headless desktop smoke **1001 checks, zero failures**; the C4.1 preview/gesture and C3.3/companion regressions were **308 tests passed, one Windows symlink test skipped, zero failed**. Final marker: `[C4.2] Dock/chat overlay geometry and full regression QA PASS.` WinForms build completed with the pre-existing non-blocking CS0649 warning.

The owner subsequently shared screenshots showing **a remaining real dock obstruction**: the Chat/All Chat/Mic toolbar appears over the visible dock when Capri sits on it. Thus C4.2 passed its previous scripted checks but is **not accepted as full dock-obstruction visual QA**. The owner also reported that an old answer bubble can revive on avatar hover, and requested a selectable auto-clear timeout. They **explicitly required Always on Top enabled to keep the avatar in front under all normal desktop states**, including bubble-only. Do not implement an earlier suggestion to push Capri behind its own dock.

**Status:** C4.2 regression accepted; dock overlap and bubble lifecycle defects handed off to C4.3. Tests are not a substitute for live visual acceptance.
