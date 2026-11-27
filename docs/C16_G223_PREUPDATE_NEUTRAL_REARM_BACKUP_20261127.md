# C16-G22.3 — PRE-CODE DOCUMENTATION CHECKPOINT (2026-11-27 WIB)

This document was committed on a **new branch before any application source changes**.

**Parent branch:** `feature/c16-g22-2-responsive-gesture-rate-clarity`. **Current branch:** `feature/c16-g22-3-selectable-cursor-neutral-rearm`.

## Owner request and evidence
Owner: "rate limitnya setting bisa ke jari lain bisa tidak, karena saya menggunakan jari telunjuk sebagai cursornya sehingga bisa jadi gesture neutral, jadi apakah bisa mengurangi masalah rate limit". Owner supplied `Pasted text(20261127-122708).txt`, which shows `git pull --ff-only` to G22.2 succeeded, G22.1 focused **41/41 PASS**, G9 curated **975/975 PASS** with camera OFF, cursor moves 0, cloud OFF. Prior owner log `Pasted text(20261127-121600).txt` showed G22.2 focused **19/19 PASS**, .NET desktop build **SUCCESS**, C# smoke **842/0 PASS**, Capri Full F9 Voice ready. Live native STOP / hand action matrix remains unverified.

## Source-confirmed existing behavior
`MappedGestureGate.tick()` recognizes `index_only` with exact 5-bit finger state. `CapriGestureMappingPreferences.Default` already assigns `index_only`, `thumb_only`, and fallback `cursor_only` to enabled `cursor_move`. In the `cursor_move` branch, gate sets `ready=True` after **NEUTRAL_DWELL_MS=150** with continuous pose, releases a held mouse button immediately on entering. Open Palm also releases and arms after 150ms; no-hand and unknown input NEVER arm. The current preview, however, says `OPEN PALM 150ms` even though selected Cursor Move poses can rearm. **Landmark=8** means cursor coordinates come from index fingertip and is independent of `index_only` gesture recognition. True rate quotas (G22.2 Click/Nav 6/12/20/30 per 5/10/15/30s, Drag 2/4/6 per 30s, Scroll 50/100/150 per 60s) are separate from rearm.

## Planned safe G22.3
- Add Capri Gesture Control dropdown `Gesture Neutral / Rearm`: default **all active Cursor Move poses** for exact legacy compatibility; **Open Palm only**, **Telunjuk only**, and other explicitly selected single-finger options. Open Palm always works regardless of selection as mandatory emergency release/rearm.
- Alternative only becomes a rearm when the chosen exact pose is **enabled** and its existing saved mapping action is **cursor_move**. It never grants cursor movement or action privileges to disabled or button-mapped poses, and never applies to a different finger/landmark automatically.
- Selection affects *arming*, not existing cursor movement or action mapping. A different Cursor Move pose may still move cursor without arming; held mouse DOWN is released immediately on entry.
- Keep **150ms continuous dwell**, mandatory real quota and per-pose Cooldown, one-shot Trigger, F12/STOP, no-hand release, physical takeover, input lease and per-session consent. After rate exhaustion, waiting for window refill plus fresh neutral is still mandatory, never auto-click on refill.
- Validate selected pose as a strict frozen local-only enum in C# and Python; migrate old saved preferences without disk rewrite; send it as new positional argument **only on new consented Start**. Legacy raw Python CLI unchanged.
- Update preview hints to reflect actual selection and rate-vs-rearm; add synthetic QA and offline .NET smoke and document handoff.

Do not overwrite local user files (including .env, JSON, untracked assets), reset --hard, clean, force-push or add all untracked files. G22.2 remains untouched and is an owner-confirmed automated Windows baseline.
