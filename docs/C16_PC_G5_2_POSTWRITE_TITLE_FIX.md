# C16-PC-G5.2 — Correct postwrite verification for changed Notepad title

**Date:** 2026-11-26
**Branch:** `feature/c16-pc-g5-2-postwrite-title-fix`
**Accepted parent:** `checkpoint/c16-pc-g5-1-readback-qa-20261126`
**Status:** **owner Windows MOCK QA accepted**: 31/31 G5 + 27/27 G5.1 + 30/30 G4 + 16/16 G3 = **104/104 passed**. No second real Notepad write was performed; postwrite flow is not yet independently verified end-to-end on live Windows.

## C16-PC-G5.2 — owner Windows mock regression accepted (2026-11-26)

Owner ran the exact updated G5.2 suites on Windows: **31/31 G5**, **27/27 G5.1**, **30/30 G4**, and **16/16 G3**; **104/104 tests passed**, zero failures. This log contains **no new live Notepad action**: the G5.2 postwrite title fix has **synthetic/mock QA acceptance only**. The earlier actual one-shot write and G5.1 readback are documented separately. In particular, do **not** claim that G5.2 automatic postwrite verification has been proven end-to-end on the owner's live desktop.

**Acceptance decision:** code/test checkpoint only; G5.2 preserved as `checkpoint/c16-pc-g5-2-postwrite-mock-qa-20261126`. Strict prewrite Notepad-empty gate remains unchanged, postwrite verifies the original window id and a new snapshot id, and no retry or production Capri tool integration has been enabled. G5 and G5.1 accepted checkpoints remain intact. Future project work may proceed to isolated gesture proof-of-concept without repeating Notepad actions.

---

## Verified owner evidence

Owner G5.1:
- `test_c16_pc_g5_1_notepad_readback.py` **24/24 passed**.
- `test_c16_pc_g5_notepad_once.py` **29/29 passed**.
- Existing G5 Notepad note, one-time read-only verification after exact `VERIFIKASI CAPRI G5`: `observed: exact_synthetic_text; title_changed=yes`.
- Previous G5 `--write-once` already **visibly wrote** `Capri G5 - tes kontrol Notepad lokal.`, but the original G5 CLI returned `unverified: post_write_check_failed`.

This establishes that the Notepad title **changes once text is entered** and the Agent Desktop `get` command can return the exact existing synthetic text during a later read-only observation. The original G5 postwrite check incorrectly called the *prewrite* eligibility helper a second time, which rejected the changed title. The exact first-run internal failure remains unobservable because the old program intentionally collapsed postcheck errors, but this title mismatch now has direct corroborating evidence.

## G5.2 change — no broader write authority

- The **prewrite** `_read_exact_editor` still requires exactly one `Untitled - Notepad` window with a matching app ID, verified window identity, unique `Text editor`, `SetValue`, valid PC lease and an explicit blank `get --property value`. It now returns its validated **original window ID** as internal metadata.
- After the already authorized single `set-value --stdin` call, G5 uses `verify_existing_notepad` for **READ-ONLY postwrite** verification. The title may differ **only here**, after an action; `expected_window_id` requires the same exact original window, and `previous_snapshot_id` requires a new snapshot ID.
- Verification still checks one matching application, the snapshot's exact window ID/title against the new list-windows response, `Notepad` app alias, unique correct textfield, a valid freshly qualified ref, and an exact `get --property value == "Capri G5 - tes kontrol Notepad lokal."`.
- If the window is replaced, original id differs, snapshot is reused, contents mismatch/are unknown, read times out, PC lease is revoked or any other check fails: `unverified: post_write_check_failed`. **No retry, rollback, retyping or arbitrary PC action** is performed.
- Shared public-only test fixture moved to `satou/control/notepad_fixture_c16.py` to prevent import cycles between G5 writer and G5.1 observer.
- **Only the G5.2 CLI's existing manual `--write-once` path can perform a mutation.** The G5.1 `--verify-existing` remains read-only. Nothing is wired to Capri Chat/voice/AI startup, gesture, or Groq/Gemini, and no filesystem or clipboard changes occur.

## Regression tests added

- G5 writer tests: **29 → 31**, covering a changed Notepad title after a single successful SetValue and a replaced window ID after delivery (must remain unverified without retry).
- G5.1 readback tests: **24 → 27**, covering matching original window ID, mismatch before snapshot, and replayed old snapshot ID.
- Existing G4/G3 suites unchanged, last owner results **30/30** and **16/16**, respectively. These were not rerun on G5.2.

## Owner Windows acceptance

Do not repeat the original G5 write. Leave all untracked files and backups alone; do not run git clean, reset hard or global add.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-pc-g5-2-postwrite-title-fix

# All are offline mocks, with no real PC input:
python -m unittest discover -s tests -p "test_c16_pc_g5_notepad_once.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g5_1_notepad_readback.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g4_notepad_write_review.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g3_notepad_preflight.py" -v
```

Targets **31/31**, **27/27**, **30/30**, **16/16** tests. The first two suites verify the new behavior entirely from synthetic subprocess fixtures. **Do not run `--write-once` on the existing note** to check the fix; it is expected to fail the strict blank precondition, and repeating actions on user content is not justified. If the owner later wishes to re-test actual postwrite verification, do so only once in a **separately new empty Notepad** with explicit approval; it is optional and not needed to preserve existing G5.1 acceptance.

## Stop / next decisions

- If G5.2 mock QA succeeds, checkpoint the fix as **tests accepted**, but do not claim the new automatic postwrite flow has passed an actual live write.
- If it fails, change the narrow verifier only; do not relax the prewrite title, mode/permission, single-window, text, or null-value guards.
- The PC Control project is viable based on G5's real successful write + G5.1's independent readback. The next substantive development priority can shift to **MediaPipe + OpenCV gesture proof-of-concept**, in a separate branch and OFF unless user explicitly enables it. PC and Gesture remain mutually exclusive by design.
- Keep S16 synthetic-only cloud rule. No real PC accessibility data, screenshots, camera frames, typed text, files, memory or microphone transcript are sent to Groq or Gemini.

**Acceptance limit:** no automatic postwrite success has yet been observed on a new live G5.2 action; the change is code plus mocked tests only.
