# C16-PC-G5 — Single synthetic Notepad SetValue spike (EXPERIMENTAL)

**Date:** 2026-11-26
**Branch:** `feature/c16-pc-g5-notepad-one-shot-write`
**Accepted parent:** `checkpoint/c16-pc-g4-readonly-qa-20261126`
**Status:** G5 owner Windows **29/29 mocks, G4 30/30, G3 16/16** passed. Consented dry-run passed; the first consented real write **visibly inserted the exact synthetic text**. The CLI reported **`unverified: post_write_check_failed`**, so automatic post-verification is pending. This is a *manual-write-success checkpoint*, not full automated G5 acceptance.

## G5 owner Windows acceptance — manual write confirmed, automated readback pending (2026-11-26)

**Actual owner log:** G5 mock suite **29/29 passed**, G4 regression **30/30 passed**, G3 regression **16/16 passed**. Local read-only `--dry-run`, with exact `SETUJU BACA`, returned `dry_run: candidate_only; action_attempted=no`. After explicit `TULIS CAPRI G5` to `--write-once`, CLI returned **`unverified: post_write_check_failed; action_attempted=yes`**. The user independently observed the exact synthetic text **`Capri G5 - tes kontrol Notepad lokal.`** visibly inside Notepad.

**Conclusion:** a real Agent Desktop `SetValue` → Notepad content mutation is **manually confirmed**; the internal automatic post-write check was **not validated** and must not be reported as green. Potential causes include changed Notepad window title/tab label or a failed accessibility read; the raw reason was intentionally hidden, therefore **specific cause is not yet established**. Previous G5 readback reused the pre-write strict title allowlist and grouped any error under `post_write_check_failed`.

**Preservation:** No second `--write-once` is needed on the existing document; never retry automatically when an action may have been delivered. G5 checkpoint **`checkpoint/c16-pc-g5-manual-write-20261126`** preserves exactly this partial acceptance. No model tool routing, camera, microphone or GUI updates were enabled. Next: separate **G5.1 local read-only verification** of the existing Notepad content, using explicit consent and zero mutations; then consider post-write title handling separately only if evidence warrants it.

---

## Why the new phase

The owner confirmed:
- G4 **30/30** tests on Windows passed; G3 regression **16/16** passed.
- Manual, exact-`SETUJU` read-only G4: `review_only_candidate; eligible=true; windows=1; candidates=1`.
- These results demonstrate only **Notepad editor eligibility under G4's read-only contract**. They do **not** prove a current empty document, correct future target, safe mutation, or working `SetValue`.
- G4 accepted rollback: `checkpoint/c16-pc-g4-readonly-qa-20261126` (also retain accepted G1/G2/G3 checkpoints).

We will bound G5 to **one single synthetic UIA write**, rather than keep building an elaborate general-purpose observer.

## Implementation

New optional module `satou/control/notepad_once_g5.py` provides only:

- `--dry-run`: exact `SETUJU BACA` approval, re-inspects **one allowlisted English, untitled Notepad window**, finds exactly one uniquely named and SetValue-enabled text editor, and requires its value to be an explicit empty string before reporting `dry_run: candidate_only`. No writes.
- `--write-once`: displays exactly `Capri G5 - tes kontrol Notepad lokal.`, then requires the distinct verbatim approval **`TULIS CAPRI G5`**. After approval it re-lists and re-snapshots the **specific Notepad window**, re-checks editor identity and exact empty value, and executes **at most one** `agent-desktop set-value <fresh-scoped-ref> --stdin --timeout-ms 5000` call with only the fixed synthetic string.
- CLI uses `shell=False`, timeout 10s per child, Agent Desktop 1.3.1 JSON envelopes, a PC-only `ExclusiveControl` lease and no Gesture transition. It does not call `type`, `press`, `click`, clipboard, save, arbitrary app/URL/path, screen/camera, model or cloud. It does **not auto-open Notepad**.
- After any successfully reported mutation, re-list/re-snapshot/re-identify the target and obtain a **new snapshot ID** and its text value. Only an exact match with the fixed synthetic text returns `observed: synthetic_text_observed`, which means text was seen in UIA, **not saved to disk**.
- All returned statuses are fixed non-content categories. Do not log raw snapshot JSON, UIA text, CLI stderr, window titles, private documents or cloud model output.
- If the action returns a nonzero status, times out, shows unverified/malformed data, or the PC lease changes, return `uncertain`. **Never retry automatically**: a failed response might still mean the text was written.
- If the post-action snapshot/readback fails, return `unverified`. The mutation **may have succeeded**; do not automatically retry or roll back. Manually inspect Notepad.
- The initial value is provided via documented `get --property value`, which may fall back to the stored snapshot value. User's specific manual confirmation of a genuinely **new blank note** is a required safety part of this experiment, and the application may change during the gap between checking and writing. **There is no atomic OS-level transaction or hard real-time cancellation guarantee.**

**Explicit limitations:** Windows Notepad may change its title when edited or use multiple tabs. Even a successful write may therefore be reported `unverified`. Never broaden title, editor or app allowlists just to make a test pass, and do not claim a proper document save. Agent Desktop issue #567 documents possible Windows foreground focus side effects for nominally headless UIA actions; manually observe focus behavior before any wider deployment.

**All 29 tests** in `tests/test_c16_pc_g5_notepad_once.py` are fully offline and use simulated local subprocess responses; they do not install Agent Desktop or modify a real desktop. They cover mode/lease, absent/multiple windows, nonempty content, null, wrong app/window, ambiguous editor, approval, one action only, stdin use, timeout/uncertain delivery, no retry and fresh postcheck.

## Safe Windows acceptance workflow

**Before any commands:** Preserve the owner's untracked `.env.backup`, local tests/audio manifest, personal notes and workspace files. Do **not** run `git clean`, `git reset --hard`, or `git add -A`. Do not run a production Satou/Capri tool executor during this test.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-pc-g5-notepad-one-shot-write

# No real PC actions from these:
python -m unittest discover -s tests -p "test_c16_pc_g5_notepad_once.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g4_notepad_write_review.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g3_notepad_preflight.py" -v

# Open ONE new, really blank Notepad window with no private files/tabs:
python -m satou.control.notepad_once_g5 --dry-run
```

Expect **29 G5 mocks** and the carry-forward **30 G4** / **16 G3** offline tests to pass. The exact owner Windows results have **not yet been supplied for G5**. `--dry-run` must ask `SETUJU BACA` and then show `dry_run: candidate_only; action_attempted=no`.

**Only after the tests and dry-run pass**, and the owner verifies there is only one freshly opened, blank, unsaved Notepad editor (not a personal note), the explicit optional live action is:

```powershell
python -m satou.control.notepad_once_g5 --write-once
```

This displays the exact fixed synthetic text and requests `TULIS CAPRI G5`. The owner may cancel by entering anything else. This operation **will attempt to change the open Notepad document**. It does not save it to disk. **DO NOT run twice** if result is `uncertain` or `unverified`; inspect the document and report the status first.

**Acceptance**: verified one UIA semantic action, one visible synthetic text result, no unwanted other-window mutations, no focus issues that break Capri overlays; G5 mocks + G4/G3 regressions pass. A `delivered_unverified` reply followed by an independent observed exact value is acceptable for the *spike*, but not evidence of disk save. If unsupported/fails, preserve logs as sanitized reason codes and decide if a headed/consented keyboard test or different UIA backend is warranted; do not silently fall back.

## Next once G5 is accepted

- Create an immutable-by-convention G5 checkpoint branch **only after owner QA**. Progress to an actual Capri PC tool dispatcher with permission prompts, explicit cancel, task bounds, and no cloud private payload.
- In parallel, start a separate MediaPipe/OpenCV **local-only Gesture PoC** with PC Controller OFF. The two engines will stay mutually exclusive.
- Keep S16 privacy guard: external Groq/Gemini providers receive only approved synthetic evaluation payloads; **no genuine screenshots, window trees, voice input, camera frames, memory, private text or tool output**.

Sources (upstream v1.3.1):
- https://github.com/vercel-labs/agent-desktop/blob/v1.3.1/src/cli_args/actions.rs
- https://github.com/vercel-labs/agent-desktop/blob/v1.3.1/docs/json-output.md
- https://github.com/vercel-labs/agent-desktop/blob/v1.3.1/skills/agent-desktop/references/commands-interaction.md
