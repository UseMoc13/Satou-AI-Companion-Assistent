# CTR-02E — Continuous Possession and Active Window Exclusion

Owner accepted CTR-02 at 34da8cc2: 69/69 Python avatar, 6/6 dialogue, 3099/3099 AIE/ACE, 1088/1088 desktop smoke, Windows build PASS with existing CS0649 warning. Runtime log: bulk-complete synthesized/cache MISS and completed without cancellation. Owner checkpoint: checkpoint/capri-ctr02-3099-owner-pass-20261204.

## Continuous Sequential Possession

Owner requested: command -> Face -> enter window -> execute -> direct transfer to next window -> execute -> return to Face. No return to original Floating Face between actions and no automatic Body at end. Direct mode remains unchanged.

The old target-loss path automatically recalled the face after minimize/close. The batch now holds a detached source only after the exact in-flight window operation is verified as minimized or closed, keeping original Face and last validated window anchors. Hide old face, close subtitle/border/travel; retain identity for the bounded direct transfer only. Existing activation verifies next HWND identity, focus and exposed destination before AttachTransferredPossession. Use existing energy travel from saved source if safe and configured; if route unsafe/unavailable, reveal at destination without revisiting standalone anchor. Ordinary unexpected loss, manual control and other possession flows keep their original behavior. Finish returns to Floating Face once; if already Face and no action necessary, skip transformation. Stop if Face session is unexpectedly lost. No forced focus, no rollback of already issued Windows actions.

## Active-window exclusion

Four actions support suffix "kecuali jendela aktif", "kecuali yang sedang dipakai", "kecuali jendela yang sedang saya gunakan", etc. Explicit Capri address required for natural chat/reviewed voice; slash wire window:{close|minimize|maximize|restore}:all-except-active. All four are distinct autocomplete entries. Both modes supported. Snapshot active ordinary external HWND, PID, thread and app before confirmation. If Capri itself has focus, use last observed external app window and revalidate; if unknown or changed, refuse instead of guessing. Poll every 150ms while idle; force observation at dispatch. Exclude the protected HWND when constructing frozen inventory and again before each action. Confirmation shows protected app and HWND; no recapture when switching focus. Only one exact window is protected, not every window of its app. Sequential may change foreground to visit others; no guaranteed restoration of focus or protection against independent app-specific behavior. Normal WM_CLOSE, existing exclusions and default-No confirmation retained.

## QA

Static source review: exact C#/Python regex body parity; 9/9 raw grammar cases matched expected scopes/rejections in JS. New Python and managed smoke checks added; native compile, full Python and Windows tests not run in this session.

M01: continuous minimize-all, 3 disposable normal windows, observe no intermediate Face return.
M02: close-all saved disposable windows, ensure no force-close; unsaved prompt stops.
M03: maximize/restore-all, verify direct transfer and final Face, including start from Body and from Face.
M04: focus one of two same-app windows, use each exclusion action, confirm correct protected HWND, check protected window untouched in both Direct and Sequential; try chat and F9/F8. If focus is Capri UI, check preceding external window shown; if unknown refuse. Note focus can temporarily change.
M05: stop-avatar and unexpected source/target loss, verify safe recovery, no leftover face/FX.
M06: completion audio, autocomplete for all four exclusions, existing Head Pat/settings search and direct mode regression.

Continue full tool/command audit after owner acceptance.

## CTR-02F — Owner-authorized direct mass execution (2026-12-04)

At b6a1daba, owner logs confirm 74/74 Python avatar, 6/6 dialogue, 3112/3112 AIE/ACE, 1088/1088 desktop smoke, Windows build PASS (existing CS0649 warning), and bulk-complete cache HIT/playback completed. Checkpoint `checkpoint/capri-ctr02e-3112-automated-pass-20261204`; detailed manual acceptance was not separately reported.

Owner requested no per-command confirmation for all-window and all-except-active operations. CTR-02F removes the bulk modal and confirmation state in both Direct and Sequential modes. The explicit addressed command/reviewed voice or slash route supplies authorization; Avatar Control and Possessed Window Control must remain enabled. Frozen eligible HWND inventory, immutable active exclusion with identity recheck, activity/timeout/stop gates, and normal WM_CLOSE remain unchanged. Do not auto-select Save/Discard; unverified close stops the batch. Single-window close confirmation and voice transcript review are unchanged. Settings and suggestions updated. Added two source regression checks; native build and test execution pending. Test both modes and both scopes without a Capri popup, verify exclusion, permission OFF, normal unsaved-document dialog and stop, and completion audio. CTR-03 full tool audit remains next.
