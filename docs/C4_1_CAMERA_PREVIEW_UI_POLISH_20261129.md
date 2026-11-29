# C4.1 — Capri Camera Preview Visual Coherence (Night City / Modern Black)

Date: 2026-11-29 (Asia/Jakarta)  
Base: \`feature/h39-c3c-readonly-memory-audit\`  
Branch: \`feature/c4-1-camera-preview-ui-polish\`  
**Status: candidate; C4.1 Windows/WinForms QA and live Preview acceptance pending.**

## Accepted prior checkpoint — C3.3

Owner's \`scripts/h39_c3c_memory_audit_qa.ps1\` result: **121 tests passed, 1 skipped (symlink permission on Windows), 0 failed**, including **106 older regression tests**. Owner's native Capri Memory screen displayed 7 scanned local facts, all recently updated; 0 exact-text overlaps, 0 suspected preference oppositions, 0 source gaps/truncations. In the desktop log, read-only audit, add-confirm and add-cancel returned successful ACKs. This is an inventory, not verification of fact truth. C3.3 documentation was checkpointed on the base branch.

## Why a C4.1 polish milestone (instead of rebuilding the theme)

The accepted gesture feature line already provides:
- Three local camera preview skins: \`night_city\`, \`modern_black\`, \`night_city_dock\`.
- Four frame/window sizes, corner placement, optional guarded TopMost, and \`shown / hidden / off\` preview modes.
- G24.5a hover-only minimize/maximize/close; F12 emergency stop.
- Night City-themed Settings, per-gesture mapping, deadzone preview, and input ownership gates.

C4.1 therefore addresses a real visual inconsistency: the hover-window buttons **always used a magenta Night City Dock palette**, even if the owner selected Modern Black or cyan/violet Night City. Settings did not show a real-time example of the selected preview colors without enabling the camera.

## Changes

1. \`satou/control/gesture_preview_hover_g245a.py\`: add fixed, internal BGR \`CHROME_PALETTES\` for the three accepted theme IDs. Reuse already-approved panel, edge and accent colors for Night City/Modern Black, preserve the exact old Dock chrome appearance as the default of direct \`PreviewHoverChrome.draw\` calls. All controls, text and F12 label now use the theme-specific color. The keyboard stop, hover hitboxes, events, timing and window commands are **untouched**.
2. \`satou/control/gesture_preview_window_g243.py\`: the owned preview passes its **already validated** \`self.theme\` to the hover-only renderer. If drawing fails, the existing guard restores the native caption. No additional file, network, clipboard, camera, HWND, OS-input or avatar access.
3. \`apps/satou-desktop/SettingsForm.cs\`: add a camera-free, paint-only **Contoh Tema Preview** swatch immediately under the existing theme selector. The sample shows a matching background/panel/accent/header and F12 text for Night City, Modern Black or Night City/Dock. It repaints on selector change and uses **no camera/MediaPipe, no API, no gesture launch, no subprocess, no saved profile write**. Settings' existing Save & next-session semantics remain unchanged.
4. \`tests/test_c4_1_camera_preview_ui_polish.py\`: 14 new synthetic tests for theme IDs/palette colors, Modern Black monochrome, Dock backward compatibility, active-hover colors, F12 visibility, owned window theme forwarding, no-hover paint suppression, HIDE/OFF inert behavior, hitbox identity, and Settings' camera-free sample-source contract.
5. \`scripts/c4_1_camera_preview_qa.ps1\`: runs the 14 new tests plus all existing G24.3/G24.4/G24.5a/G24.5b/G25 relevant offline suites, Python \`py_compile\`, **WinForms \`dotnet build\`**, and the prior accepted C3.3 memory/companion QA. This command does not start camera/gesture or send any network request from the tests themselves; \`dotnet build\` may use SDK package restore if needed.

## Privacy, security, and stability invariants

- Preview is drawn **locally only** on a consented, already captured camera frame. This milestone does not retrieve additional frames.
- HIDE/OFF still do not paint, schedule preview events, or launch an extra capture loop.
- F12 stop, emergency drag/mic release, hand tracking, input rate limits, smoothing, gesture mappings and camera ownership are untouched.
- Native window controls still require the preview HWND to belong to the current process. On style failure, the regular Windows caption is retained.
- Preview TopMost still follows G24.3 non-overlap policy; the avatar is never moved by the camera preview.
- No memory, personal facts, web search behavior, Groq opt-in or model routing is affected.

## Owner Windows QA (first; before Camera Preview)

\`\`\`powershell
git fetch origin feature/c4-1-camera-preview-ui-polish
git switch --track origin/feature/c4-1-camera-preview-ui-polish
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\c4_1_camera_preview_qa.ps1
\`\`\`

Total **309 test methods targeted**: 14 new C4.1 tests, 43 G24.3, 49 G24.4, 29 G24.5a, 37 G24.5b, 15 G25 and 122 C3.3/older cases. The C3.3 symlink case may again be **skipped** on Windows without symlink privilege. **These are targets; C4.1 has not yet been executed on the owner's Windows machine.** The script also builds WinForms. Its pre-existing \`CS0649 SettingsForm.receiveFacts\` warning is non-blocking unless new build errors appear.

## Manual acceptance (only after green QA)

1. Run \`Start-Capri-Full.cmd\` and open **Settings → Capri Gesture → Tema Camera Preview**. Switch between three choices. The camera-free sample should change immediately without camera activation or requiring a restart.
2. Save the desired theme using the existing gesture Settings Save button. Start a consented gesture session and choose preview **ON**. Move the pointer onto the preview to reveal minimize/maximize/close: Night City is cyan/violet, Modern Black neutral/monochrome, Dock magenta. F12 remains visible.
3. Confirm window buttons only act on the **owned preview**, close requests follow the old gesture session teardown path, and F12 stops safely during drag/mic/preview.
4. Select preview **HIDE** and then **OFF** in separate sessions: hidden frame painting remains disabled; OFF creates no preview window; gesture movement remains usable. Do not infer cursor performance improvements from color-only changes.
5. Enable preview TopMost and move the Capri avatar near the selected preview corner: the existing safety guard should avoid overlay when it can, without forcibly moving the avatar.
6. Verify theme choice persists on restart, while normal Capri text/voice conversation, cloud permissions and manual memory settings are unchanged.

## Next roadmap

- **C4.2:** align dock and chat overlay readability/spacing and improve camera-preview positioning only if owner feedback finds an actual problem. Avoid touching gesture motion or introducing animation into the high-frequency paint loop.
- **C5:** measure and refine Supertonic playback/interruption; long explicitly detailed answers may still take tens of seconds.
- **C6:** improve Companion dialogue quality and meaningful criticism; no automatic agreement/needless follow-up questions.
- **C7:** complete privacy/resource/recovery regression across voice, avatar, memory, Groq/Qwen and gesture.

No release tag, merge, or C4 acceptance claim before the owner QA and live preview checks.


## Owner acceptance checkpoint — 2026-11-29 (Windows)

Owner supplied `Pasted text(20261129-130529).txt` and reported **"sudah aman, lanjutkan projeknya"** after testing C4.1. Their PowerShell log shows:
- C4.1 new visual theme tests **14/14 PASS**;
- G24.3 preview window **43/43 PASS**;
- G24.4 themes **49/49 PASS**;
- G24.5a hover control **29/29 PASS**;
- G24.5b gesture feedback **37/37 PASS**;
- G25 contract **15/15 PASS**;
- C3.3+C3.2+C3.1+C2/C1/B **121 PASS + one Windows symlink test SKIP**;
- total **308 passed, 1 skipped, 0 failed**; `[C4.1] Offline UI + gesture + companion QA PASS.`

`dotnet build` succeeded with the pre-existing non-blocking CS0649 `SettingsForm.receiveFacts` warning. `Start-Capri-Full.cmd` launched and Supertonic/Whisper initialized. The provided console excerpt does **not** show a camera ON/HIDE/OFF session or screenshot validation; desktop appearance is accepted based on owner statement only, not independently verified by visual evidence. The existing Python `RequestsDependencyWarning` remains unrelated.

**C4.1 checkpoint status:** owner accepted, all executable tests passed; separate live camera UX specifics not traceable from the console log. Next milestone C4.2 focuses solely on dock/chat readability and overlay layout, preserving gesture and memory QA.
