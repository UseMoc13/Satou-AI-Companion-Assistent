# C16-PC-G4 — Notepad write-target safety review (read-only)

**Date:** 2026-11-26
**Branch:** `feature/c16-pc-g4-notepad-action-safety`
**Accepted parent:** `checkpoint/c16-pc-g3-capability-qa-20261126`
**Status (2026-11-26):** **G4 accepted for READ-ONLY review only**. Owner Windows 30/30 G4 tests and 16/16 G3 regression passed. Explicit one-time Notepad review returned `review_only_candidate; eligible=true; windows=1; candidates=1`. No write action implemented or executed; G5 has a separate approval gate.

## G4 final owner QA — 2026-11-26 (read-only acceptance)

Owner Windows **30/30** G4 `unittest` checks passed and **16/16** G3 regression checks passed after commit `23d6831`. The user then opened one Notepad and explicitly entered `SETUJU` for the read-only inspection, which returned:

```text
[C16-PC-G4] review_only_candidate; eligible=true; windows=1; candidates=1.
[C16-PC-G4] eligibility bukan izin menulis. Tidak ada aksi PC yang dieksekusi.
```

**Decision:** G4 is accepted **only as a manually consented, read-only candidate eligibility check**. The output proves the code found a single candidate and obtained an explicit empty string through the implemented value review path. It does **not** independently prove that a *live* editor read was used (Agent Desktop `get` may fall back to saved snapshot data), that the editor remains empty later, that `SetValue` works, or that a PC mutation is safe. No actual PC mutation, automated tool invocation from Capri, screenshot, cloud API, or gesture input was performed. No new G4 code changes were needed after the owner's latest log.

**Recovery checkpoint:** `checkpoint/c16-pc-g4-readonly-qa-20261126` created from the final documentation commit, preserving G1/G2/G3 checkpoint refs. Keep owner untracked local backups and scratch data untouched.

**Next gated decision:** A *separate G5 feature branch* should test a single deterministic, synthetic, manually approved Notepad action with fresh target identity and value checks, a clear cancel and post-action verification path. Do not rely on the G4 result as a reusable permission ticket. If the bounded G5 spike cannot show safe editing, change the action strategy or back-end instead of weakening guards / endlessly adding compatibility patches.

---

## Evidence carried forward

The owner accepted G3's read-only semantic census with **16/16 G3 unit tests** and **16/16 G2 regression tests** on Windows. With one open Notepad, the one-time manually consented census produced:

```text
read_only_ok; ok=true; windows=1; refs=86; nodes=95;
text_roles=1; set_value_actions=2; click_actions=82
```

These are accessibility-tree counts, **not permission to use any of the elements**, and not proof that SetValue is supported on a safe/empty document.

Accepted recovery branches:
- G1: `checkpoint/c16-pc-g1-qa-20261126`
- G2: `checkpoint/c16-pc-g2-readonly-qa-20261126`
- G3: `checkpoint/c16-pc-g3-capability-qa-20261126`

## G4 scope: identifying eligibility before ever writing

New `satou/control/notepad_write_review_c16.py` performs an explicitly invoked, **READ-ONLY** check:

1. Valid **PC-only lease** required, never a gesture-mode lease. OFF, pending switch and revoked lease are denied before binary lookup. Each subprocess return rechecks the lease.
2. Runs only fixed `agent-desktop list-windows --app notepad.exe` and then `agent-desktop snapshot --app notepad.exe -i --compact` (timeout 10s each, no shell).
3. Exactly one matching window; initial strict allowlist accepts only the literal title **`Untitled - Notepad`**. Localized Windows titles, tabs, other window decorations, or a named document must **fail closed** until reviewed. This is intentionally conservative and may not recognize modern Notepad.
4. Validates a safe UIA window id and scopes the snapshot with both `--app notepad.exe` and `--window-id <validated-id>`; the snapshot window id/title must match the enumerated Notepad window. `snapshot.data.app` may be the display label `Notepad` or executable form `notepad.exe` (case-insensitive), but other apps including `Notepad++`, paths, prefixes or absent values are rejected. A complete snapshot and valid snapshot identifier are mandatory.
5. Traverses a bounded tree and requires **exactly one** `role=textfield` with `name=Text editor`, an explicit `SetValue` action, valid snapshot-qualified ref, no disabled/readonly/offscreen state, and a present `value` that is *exactly empty string*. A missing or masked value **must not be inferred to mean an empty document**.
6. Before returning a review candidate, check the selected editor with **fixed** `agent-desktop get <validated snapshot-qualified ref> --property value` (CLI v1.3.1). Bind the returned `data.ref` and `data.property` to the requested ref and `value`. A missing snapshot `value` is *not* evidence of blankness; `get` must return an **explicit string `""`**. Null, wrong type, nonempty content, mismatched metadata, failed command and revoked lease all reject. An explicit nonempty snapshot value rejects before `get`. **Important:** `get` can fall back to stored snapshot identity when the live read is unavailable; even `eligible=true` is a read-only *review candidate*, not a proof of current emptiness or authorization for later mutation.
7. Results contain only `eligible: bool`, a **constant reason category**, window and candidate counts. No target ref, window title, UIA text, snapshot, stdout/stderr, or personal data is displayed, stored or sent.
8. **No SetValue, Click, Type, Open, Save, Focus, Mouse, Keyboard, screenshot, camera, MCP server, or cloud calls** are executed. A positive review is *not* an executable authorization ticket and must not be cached or reused as proof of safety.

This review is deliberately stricter than G3. On unsupported Notepad versions it may return `title_unrecognized`, `window_identity_mismatch`, `app_identity_mismatch`, or `editor_value_unavailable`; those failures are **diagnostics**, not a reason to remove the checks. Consider adding a reviewed locale-specific identity only after validating via safely redacted local evidence.

## Owner G4 initial QA, root cause and correction — 2026-11-26

The owner ran `test_c16_pc_g4_notepad_write_review.py` (**19/19 OK**) and G3 regression (**16/16 OK**). With one Notepad window and exact `SETUJU`, the CLI returned:

```text
[C16-PC-G4] app_identity_mismatch; eligible=false; windows=0; candidates=0.
```

The failure occurred **after** matching the allowlisted English Notepad title and the snapshot window ID/title; it was caused by G4 assuming `snapshot.data.app` must equal `notepad.exe` character-for-character. Agent Desktop's published snapshot schema uses app names such as `System Settings`, which are not necessarily executable selectors. The actual value on the owner's machine was **not printed by the sanitized CLI**, so `Notepad` / casing normalization is a targeted compatibility hypothesis, **not confirmed evidence** of that exact private JSON value.

**Correction on the same experimental G4 branch:** `snapshot.data.app` is checked against only exact case-insensitive `Notepad` and `notepad.exe`; full paths, `Notepad++`, unknown strings and missing values remain rejected. The already validated window id is now also passed as a separate `--window-id` argument when obtaining the snapshot, with a strict safe-id allowlist. The snapshot's actual window id and title must still match the enumerated window. Added **3 new mock test methods** (22 total) for aliases, spoofing and malformed window ids. No broadened desktop scope, click/type/SetValue or cloud access.

**Do not mark G4 accepted until the owner reruns the updated 22 tests and the real Notepad review.** Other possible fail-closed statuses after the app correction include `editor_ambiguous_or_absent`, `invalid_ref` or `editor_value_unavailable`. Those require further local compatibility review; never guess a field, force a target ref or disable a guard to obtain a green result.

Official schema: https://github.com/vercel-labs/agent-desktop/blob/v1.3.1/skills/agent-desktop/references/commands-observation.md

## Owner G4 follow-up QA and second fix — 2026-11-26

Owner pulled commit `128a89f`, ran **22/22 G4 mock tests OK** and **16/16 G3 regression OK**. With one open Notepad and explicit `SETUJU`, the local read-only review returned:

```text
[C16-PC-G4] editor_value_unavailable; eligible=false; windows=1; candidates=1.
```

This is **progress**, not G4 acceptance: the window and a single named editor candidate were recognized, but the snapshot did not include a reliable editor value. We cannot conclude that the document is empty, even if it appears visibly blank. No content was modified.

**Verified upstream v1.3.1 contract:** `agent-desktop get REF --property value` returns `data.ref`, `data.property`, and `data.value`, and may read a live value or fall back to the stored ref value if direct UIA read is unavailable. Source: https://github.com/vercel-labs/agent-desktop/blob/v1.3.1/crates/core/src/commands/get.rs and https://github.com/vercel-labs/agent-desktop/blob/v1.3.1/skills/agent-desktop/references/commands-observation.md .

**Follow-up implementation:** After strict app/window/editor/ref/capability validation, the read-only reviewer calls `get <REF> --property value` using fixed arguments, a bounded response, sanitized errors and the same PC-only lease. It checks both the exact ref and the `value` property name and accepts only an explicit empty string. An absent/null/invalid get value remains **`editor_value_unavailable`**; a nonempty value returns **`document_not_empty`** (without echoing content). A revoked mode rejects the result. Eight more mocks bring G4 to **30 tests**. Owner Windows tests for this second fix **PENDING**.

**Do not start PC input, choose a ref manually, or weaken the guard** if `get` returns null. Another evidence path would be needed for true live emptiness before authorizing any write. `eligible=true` only documents a local review candidate; **it cannot by itself become an execution ticket**.

## Owner Windows QA

Only inspect **one newly opened, genuinely blank Notepad window**. Close any existing personal documents/tabs before trying the CLI. Check for untracked user files: never `git clean`, `git reset --hard`, or `git add -A`.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-pc-g4-notepad-action-safety

# New G4 tests
python -m unittest discover -s tests -p "test_c16_pc_g4_notepad_write_review.py" -v

# Existing controls/regressions
python -m unittest discover -s tests -p "test_c16_pc_g3_notepad_preflight.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g2_agent_desktop_observer.py" -v
python -m unittest discover -s tests -p "test_c16_pc_g1_control_foundation.py" -v
python -m unittest discover -s tests -p "test_c16_1_capri_integration_audit.py" -v
python -m unittest discover -s tests -p "test_s16_a*.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj

# ONE empty Notepad only, manual read-only check:
python -m satou.control.notepad_write_review_c16 --review-empty-notepad
```

Expect **30 G4 mock tests**, **16 G3**, **16 G2**, **11 G1**, C16-1 **8 passed and possible 1 skipped**, S16 **92**, and desktop smoke at least the accepted **625/0**. These counts are targets, not claims about G4 acceptance. Manual review prints `eligible=true/false` and reason only.

**If `eligible=false`**: do **not** attempt `agent-desktop set-value` manually on an arbitrary ref. Report only the sanitized reason; use a separate offline/locally redacted review to adapt Notepad 11 UIA structures if needed. **If `eligible=true`**, this is still only a precondition candidate, not permission to execute.

## Next after G4 acceptance

G5 (not yet implemented) may add a single synthetic Notepad text insertion, after independent user approval specific to that action, fresh UIA snapshot/ref (not G4's cached identity), exact blank-document verification immediately before mutation, bounded fixed text via stdin, post-action verification, timeout/process ownership, Windows focus QA, and an emergency stop that can release physical input when applicable. A single click/typing exercise must not mutate unsaved user content without clear consent.

MediaPipe + OpenCV gesture control remains an independent later mode and cannot operate concurrently with PC Control. The S16 privacy policy remains **synthetic-only cloud**. Never send real UIA, desktop screenshots, camera, mic transcript, personal file/memory or tool output to Groq/Gemini/other provider.
