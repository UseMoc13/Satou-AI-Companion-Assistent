# C16-PC-G5.1 — Existing Notepad readback, zero mutation

**Date:** 2026-11-26
**Branch:** `feature/c16-pc-g5-1-readback-audit`
**Recovery point:** `checkpoint/c16-pc-g5-manual-write-20261126` (manual input delivered; automatic postcheck NOT accepted)
**Status:** **G5.1 read-only owner Windows QA ACCEPTED**: 24/24 G5.1 tests and 29/29 G5 regression tests passed; consented existing-Notepad readback yielded `observed: exact_synthetic_text; title_changed=yes`. No second write occurred.

## G5.1 owner Windows readback acceptance — 2026-11-26

Owner ran **24/24 G5.1 read-only mock tests** and **29/29 G5 regression tests**, all passing. With the G5-written Notepad still open, the one-time command `python -m satou.control.notepad_g5_readback --verify-existing` required and received `VERIFIKASI CAPRI G5`, then returned:

```text
[C16-PC-G5.1] observed: exact_synthetic_text; title_changed=yes.
[C16-PC-G5.1] Tidak ada aksi tulis. Observasi bukan izin menulis.
```

**Interpretation:** Agent Desktop can read back the exact synthetic text from the already-edited Notepad, and its window title **changed** relative to the strict pre-write `Untitled - Notepad` allowlist. This strongly explains why the original G5 post-write check returned `post_write_check_failed`: it mistakenly reused a **pre-write title constraint after editing**. The G5.1 checker did not mutate the UI. The readback is concrete local UIA evidence (with Agent Desktop's documented snapshot fallback caveat), not a disk-save guarantee or permission for arbitrary tool control.

**Acceptance and scope:** **G5.1 READ-ONLY verification accepted**. G5 original one-shot input was visually confirmed by the user; G5 original automatic postwrite verification itself has NOT retroactively passed. Safe recovery branch: `checkpoint/c16-pc-g5-1-readback-qa-20261126`. Next fix must relax the title condition *only* in postwrite verification, require the **same original window id**, a fresh snapshot id, matching app/editor identity, exact synthetic readback, and no retries. Maintain G5's strict `Untitled - Notepad` **prewrite approval** unchanged.

---

## What owner Windows G5 actually established

Owner ran three test suites: G5 **29/29**, G4 **30/30**, G3 **16/16**. With one blank Notepad, `--dry-run` returned `candidate_only`. User then explicitly typed `TULIS CAPRI G5`; the one-shot `SetValue` was attempted. CLI printed `unverified: post_write_check_failed; action_attempted=yes`. Owner visibly confirmed that the exact fixed synthetic text `Capri G5 - tes kontrol Notepad lokal.` **appeared inside Notepad**.

**Acceptance:** First physical Notepad mutation **manually confirmed**. The original G5 automatic postcheck did not pass. Source inspection shows it reuses the **pre-write** `Untitled - Notepad` title allowlist and collapses all post-write errors to the same sanitized status. A changed Notepad title/tab name is a **hypothesis**, not a proven root cause: the CLI intentionally suppressed detailed errors. An accessibility timeout or changing editor representation could also cause the symptom.

The note was **not saved by this tool**, and the result does not demonstrate general PC automation or independent verification of other applications.

## G5.1 design

New module `satou/control/notepad_g5_readback.py` implements only:

- `--verify-existing` (only accepted CLI argument). User must explicitly enter **`VERIFIKASI CAPRI G5`**. No auto-start or tool activation from Capri Chat, VoiceEngine, UI, AI or camera.
- Require the PC-specific `ExclusiveControl` lease. No OFF/Gesture lease is accepted. Read only `agent-desktop list-windows --app notepad.exe` and an accessibility snapshot constrained to one validated `--window-id`.
- Require exactly one Notepad window, safe opaque ID, complete snapshot with proved window identity, exact known app identity `Notepad` / `notepad.exe`, one matching `textfield` named `Text editor` and a valid ref for that snapshot.
- **Post-write only:** do not demand the pre-write `Untitled - Notepad` title. Instead compare the initial list-windows title to that in the snapshot, and return just a `title_changed` boolean if the current title differs from the original allowlist. This is safe as the method never allows mutation. It does **not** broaden G5 write approval.
- Run only `get REF --property value`, validate ref and property, and compare strictly to **the fixed public synthetic string** from G5. Never log or return the raw value, title, ref, snapshot data, stdout or stderr. Missing/unknown values fail closed.
- Any mismatch or revoked lease yields a sanitized `unverified` result. `observed: exact_synthetic_text` is strong local accessibility evidence combined with user's visible confirmation, but Agent Desktop `get` can fall back to retained snapshot value; it is not a cryptographic proof of a single mutation or saving a file.
- **No `set-value`, `type`, `click`, keyboard, mouse, clipboard, save, camera, screenshot, cloud or retry** in this module.

Mock suite `tests/test_c16_pc_g5_1_notepad_readback.py` has **24 tests**. It covers title changes, id spoofing/mismatch, null/nonmatching content, privacy output, editor uniqueness, disabled states, OFF/Gesture, lease revocation, and explicit consent.

## Owner Windows commands — no second write

Preserve untracked owner backups/workspaces. No `git clean`, `git reset --hard` or `git add -A`.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-pc-g5-1-readback-audit

# Both are read-only MOCK tests; do not alter any Windows UI:
python -m unittest discover -s tests -p "test_c16_pc_g5_1_notepad_readback.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g5_notepad_once.py" -v

# Keep the existing G5 text visible in ONE Notepad window:
python -m satou.control.notepad_g5_readback --verify-existing
```

The last command requests exact `VERIFIKASI CAPRI G5`. Expected for matching accessibility content:

```text
[C16-PC-G5.1] observed: exact_synthetic_text; title_changed=yes/no.
[C16-PC-G5.1] Tidak ada aksi tulis. Observasi bukan izin menulis.
```

It may return `unverified: <constant-reason>` if app identity, content or UIA cannot be read. **That is a diagnostic result, not a cue to rerun `--write-once`.** If the old note has already been closed, do not open or modify a personal document simply to satisfy this diagnostic; skip real verification and retain G5's manual-only evidence.

## Gate after evidence

- If G5.1 confirms `observed`, save an accepted **readback** checkpoint. Then refactor G5 future *post-write verification only* to tolerate a changed title while retaining strict pre-write checks. Never change permission gates merely to make a test green.
- If G5.1 cannot confirm, stop chasing Notepad-specific readback for now; user-visible G5 write already works. Proceed to isolated **MediaPipe/OpenCV Gesture PoC**, then revisit generic PC tool bridge with privacy and local permissions.
- Do not route real GUI, microphone, window titles, screenshots, memory, files, clipboard or camera data to Groq/Gemini/other free-tier cloud providers (S16 synthetic-only policy).
