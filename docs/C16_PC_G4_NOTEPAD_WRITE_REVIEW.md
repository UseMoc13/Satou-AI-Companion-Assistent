# C16-PC-G4 — Notepad write-target safety review (read-only)

**Date:** 2026-11-26
**Branch:** `feature/c16-pc-g4-notepad-action-safety`
**Accepted parent:** `checkpoint/c16-pc-g3-capability-qa-20261126`
**Status:** owner Windows first run: G4 **19/19** and G3 regression **16/16** passed, but real one-time read-only review returned **`app_identity_mismatch` / `eligible=false`**. Follow-up correction committed with **22 total G4 mock tests**; owner Windows rerun **PENDING**. No executable PC mutation is present in G4.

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
6. Results contain only `eligible: bool`, a **constant reason category**, window and candidate counts. No target ref, window title, UIA text, snapshot, stdout/stderr, or personal data is displayed, stored or sent.
7. **No SetValue, Click, Type, Open, Save, Focus, Mouse, Keyboard, screenshot, camera, MCP server, or cloud calls** are executed. A positive review is *not* an executable authorization ticket and must not be cached or reused as proof of safety.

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

Expect **22 G4 mock tests**, **16 G3**, **16 G2**, **11 G1**, C16-1 **8 passed and possible 1 skipped**, S16 **92**, and desktop smoke at least the accepted **625/0**. These counts are targets, not claims about G4 acceptance. Manual review prints `eligible=true/false` and reason only.

**If `eligible=false`**: do **not** attempt `agent-desktop set-value` manually on an arbitrary ref. Report only the sanitized reason; use a separate offline/locally redacted review to adapt Notepad 11 UIA structures if needed. **If `eligible=true`**, this is still only a precondition candidate, not permission to execute.

## Next after G4 acceptance

G5 (not yet implemented) may add a single synthetic Notepad text insertion, after independent user approval specific to that action, fresh UIA snapshot/ref (not G4's cached identity), exact blank-document verification immediately before mutation, bounded fixed text via stdin, post-action verification, timeout/process ownership, Windows focus QA, and an emergency stop that can release physical input when applicable. A single click/typing exercise must not mutate unsaved user content without clear consent.

MediaPipe + OpenCV gesture control remains an independent later mode and cannot operate concurrently with PC Control. The S16 privacy policy remains **synthetic-only cloud**. Never send real UIA, desktop screenshots, camera, mic transcript, personal file/memory or tool output to Groq/Gemini/other provider.
