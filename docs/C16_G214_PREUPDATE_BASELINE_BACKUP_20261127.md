# C16-G21.4 — Pre-update Baseline Backup / Owner Windows Evidence (2026-11-27 WIB)

> **BACKUP FIRST, BEFORE ANY G21.4 SOURCE CHANGES.** This document commits the untouched G21.3 implementation as a recoverable Git parent. Do not overwrite this baseline document later; write implementation/handoff documentation separately.

## Repository checkpoint

- Source baseline: `feature/c16-g21-3-17-pose-catalog-emoji-migration`
- Original G21.3 documentation head: `326028c29845e03aa5a8f5d7a3745b0b980c969e` (docs commit; full branch source inherited)
- New work branch: `feature/c16-g21-4-trigger-hold-20ms-pose-reliability` created directly from G21.3, before code edits
- Safety baseline: 17 canonical pose IDs, old 13→17 strict safe migration, G20.2 explicit consent, G21.1.2 single dropdown lifecycle, G21.2 bounded Drag + F12/STOP/UP-only release; no Mic/keyboard/nav auto enable
- Historical source and untracked user files must not be reset, cleaned, staged, or deleted. Do not touch the owner's local `.env.backup`, `.env.backup-before-settings-fix`, `benchmarks/`, scratch files or JSON/manifest files

## Exact latest owner evidence

User Windows run attached as `Pasted text(20261127-104544).txt`, at the end of the G21.3 milestone:

- `git switch --track origin/feature/c16-g21-3-17-pose-catalog-emoji-migration` succeeded
- Python compile clean; G21.3 focused **18/18 PASS**; G18.1 **16/16 PASS**; G19.3 **27/27 PASS**
- Curated G9 **878/878 PASS**, `camera=OFF; cursor_moves=0; cloud=OFF`
- Main .NET desktop build **SUCCESS** with existing `CS0649 SettingsForm.receiveFacts` warning
- Desktop smoke **FAILED** at `Program.cs:4494`: `G21.3 all Settings pose labels have emoji with exact new finger names`; **813/0 NOT ACHIEVED**
- Capri Full launched to F9 Voice-ready; this proves startup, not native gesture action acceptance
- Owner says G21.3 mostly good, but Shaka plus both new three-finger patterns are sometimes *recognized visibly* without firing intended Trigger/Hold

## Owner G21.4 request, before implementation

1. Lower the editable and validated Trigger dwell and Hold start minima from 150 ms to **20 ms**, while keeping existing saved larger values and max bounds; no silent rewrite
2. Investigate intermittent loss of action despite recognized pose, particularly `shaka`, `thumb_index_middle`, `index_middle_ring` and potentially others
3. Fix the G21.3 desktop smoke emoji test regression as part of the corrective milestone
4. Preserve neutral/open-palm/no-hand immediate release, explicit rearm, F12/STOP/takeover, action budgets, fail-closed invalid profiles and drag cap; no automatic camera startup or new privileged actions
5. Tests must distinguish displaying a single-frame pose label from an **authorized action**: neutral rearm + continuous mapped pose + cooldown, frame-gap and action budgets all affect injection

## Pre-change root-cause leads (not yet native-confirmed)

- `CapriGestureMappingPreferences.PoseNames` includes `4️⃣🖐️` and `5️⃣🖐️`. Their first UTF-16 char is ASCII `4`/`5`, so smoke assertion `name[0] > 127` fails despite visible emoji later in the label
- `gesture_mapping_gate_g193.py` enforces an extra **150 ms hard-coded** pose-age wait even when Trigger/Hold could be reduced; `ACTION_COOLDOWN_MS=1400` and `HOVER_SETTLE_MS=250` may also block an otherwise detected pose
- `MappedGestureGate` currently resets action eligibility on any temporary single-frame `cursor_only`/other pose: this may cause difficult poses to be displayed but lose the action before their dwell completes. Short safe pre-action ambiguity tolerance must never retain synthetic button DOWN or bypass rearm.
- The read-only `StablePoseRecognizer` has a separate 150 ms recognizer, but is **not wired** into native OS action dispatcher. Do not change that read-only contract merely to reduce runtime Trigger/Hold values.

## Recovery / acceptance gate

G21.4 must branch from this saved snapshot. New source edits and a separate QA handoff document come **after this commit**.

After implementation, Windows QA must prove focused tests, curated offline G9 and desktop smoke PASS, plus real camera acceptance for both three-finger poses and Shaka with configured 20 ms, F12/STOP/no-hand/open-palm immediate release and existing Capri Voice/Chat controls. Until owner evidence, label native behavior **PENDING**.
