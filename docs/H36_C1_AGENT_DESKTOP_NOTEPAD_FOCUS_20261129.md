# H36-C1 — Consent-gated single Notepad focus (2026-11-29)

Branch: feature/h36-c1-notepad-window-focus-consent, based on feature/h36-b1-pc-control-mode-manager.

## Why a separate milestone

Owner already accepted H36-A read-only Agent Desktop status + Notepad count; H36-B1 GUI demonstrated Gesture-running => PC OFF, Gesture OFF => PC READ-ONLY, physical mouse movement => PC PAUSED. But H36-B1's read-only state lives in WinForms and is NOT yet an authoritative Python PC-action lease. Before exposing mutating actions through the Capri Avatar Tool Palette, the permission/session IPC needs a fail-closed handshake.

This C1 increment is a separately confirmed **local terminal proof of concept**, NOT autonomous Capri window control. It never infers permission from a saved preference, gesture open_palm, chat message, Qwen or Groq. It does not automatically open Notepad, click, type, minimize, close, write a file or capture UI content.

## Capabilities and safety policy

- Hardcoded app selector: notepad.exe. No user-provided app, title, path, command, window ID or process ID.
- Read one window using agent-desktop list-windows --app notepad.exe. Abort if zero, multiple, hidden/inaccessible, invalid or ambiguous.
- Print only sanitized success/failure codes. Window titles, IDs, paths and raw CLI output are parsed locally and discarded; no screenshots or text leave the helper.
- Capture a private identity tuple (window ID, PID, optional process instance). Ask the owner to type exactly SETUJU at the terminal for a one-shot foreground change.
- Under a fresh C16 PC lease and a nonblocking G7 cooperative cross-process lock, list the selected window **again**. If its identity changed while the owner considered approval, fail closed.
- Call agent-desktop --headed focus-window --window-id <verified-id> --app notepad.exe exactly once. On Windows the headed focus command is an intentional foreground-changing operation, and is never attempted without explicit consent.
- Inspect the command's disposition and focus target, then re-read list-windows and check same identity and is_focused=true before claiming focus_verified.
- Unknown command response, uncertain delivery, timeout, invalid output, target change, lock contention or permission denial gives an error. There are **no automatic retries** after an uncertain action.
- C16 lease in this standalone helper is scoped to one invocation. It does not establish OS-wide exclusivity, and the G7 lock is cooperative with participating processes only.

## Windows owner acceptance (pending)

1. Leave Capri and Gesture Control OFF for this manual experiment, so the GUI's PC manager cannot give a misleading impression that it authorized this operation.
2. Open **exactly one new blank Notepad**. The Notepad title or text must not be posted, pasted or logged.
3. In the checkout for this branch run:

   python -m unittest discover -s tests -p "test_h36_c1_notepad_focus.py" -v

   python -m satou.control.agent_desktop_window_focus_h36c --notepad-focus

4. For the **denial path**, type any answer other than SETUJU. Focus must stay on the current window and the process must exit without a focus-window call.
5. For an approved run, execute the command again and type SETUJU. Expect focus_verified. Changing Notepad/window state after preview must cause a bounded failure instead.
6. If your installed agent-desktop v1.3.1 does not support the newer documented focus-window output/flags, it should **fail closed**. Record only the sanitized reason/error code, do not upload raw snapshot/window output.
7. Confirm the existing H36-A tools still work independently from Capri's one-shot Tool Palette after the experiment.

## Automation QA

GitHub Actions workflow H36 runs Windows + Ubuntu fake CLI tests for consent, unknown/ambiguous/stale target rejection, identity revalidation, single-action focus, conservative verification, lock contention and no private logging. It also runs previous 144 Python tests per OS, Windows .NET desktop build, 34 PC-manager smoke and 7 hold-menu preference smoke.

Only synthetic tests and compilation can be run on CI. No Windows foreground focus should be exercised by unattended CI. This manual CLI is intentionally NOT registered in SafeToolRegistry or MemoryStore.tool_audit, because those currently accept only read-only tools. That boundary must not be weakened to make the new action appear in the GUI.

## Following steps

H36-C2: synchronize WinForms PC-control session stop/pause and Python ownership across authenticated local IPC, including timeout and cancellation. H36-C3: introduce a distinct PC_ACTION tool gateway (not SafeToolRegistry), fresh per-action approval, Notepad/target verification, gesture handoff and emergency STOP. H36-C4+: expand to carefully scoped window minimize/restore/launch and eventually semantic UI controls only after native owner acceptance. Never forward raw Agent Desktop output to cloud models by default.

## H36-C1.1 — Agent Desktop v1.3.1 / JSON 2.6 focus compatibility (2026-11-29)

**Owner Windows reproduction:** `19/19` H36-C1 offline focus tests passed, the exact `SETUJU` denial path performed no action, then two explicit approved Notepad focus attempts both returned `delivery_unknown; verified=no`. One Notepad was found at preflight, and no private window output was posted. This diagnostic **does not prove the focus action failed**: the old code exited before independent post-action readback when the receipt lacked a newer field.

**Verified root cause from the exact upstream tag `vercel-labs/agent-desktop@v1.3.1`:** [v1.3.1 focus-window docs](https://github.com/vercel-labs/agent-desktop/blob/v1.3.1/apps/docs/content/docs/commands/app-window.mdx) specify JSON envelope **2.6**, `focus-window --window-id ID --app NAME` with no `--headed` requirement, and a successful `data.focused` without `data.disposition`. The code mistakenly required `disposition.delivery` and always emitted `--headed`, matching the **newer** upstream [main documentation](https://github.com/vercel-labs/agent-desktop/blob/main/apps/docs/content/docs/commands/app-window.mdx) for envelope **2.7**.

**Patch:** locally parse the trusted CLI envelope `version`; only the explicitly supported `2.6` and `2.7` formats are accepted. For 2.6, call the documented command without `--headed`, require exact `data.focused.id`, `is_focused=true` and app identity, then **independently** re-read the scoped Notepad window and verify same ID/PID/instance plus `is_focused=true` before reporting `focus_verified`. For 2.7, retain `--headed`, require `disposition.delivery` to be verified/already-satisfied, and perform the same independent readback. In either case, a contradictory receipt, protocol flip between preflight/command/postflight, stale target, malformed metadata, G7 lock contention, ambiguous windows, non-boolean owner consent or uncertain result **fails closed**. Never automatically retry a command after a possibly delivered focus; never print raw window title, ref or CLI output.

**Scope stays restricted:** hardcoded one Notepad, manual terminal exact `SETUJU`, no Capri/Groq/Qwen PC tool wiring, no keyboard/click/launch/clipboard/file/screenshot operations, no changed H36-B1 WinForms session semantics. The already committed owner-accepted H36-A read-only tools are unchanged.

**Windows native acceptance still pending** after applying this patch, since synthetic success cannot establish actual Agent Desktop v1.3.1 focus behavior. Compare a fresh approved run, confirm actual Notepad foreground, and only then close H36-C1.

## Owner live Windows acceptance — 2026-11-29

The owner pulled H36-C1.1 `26ff2723`, obtained **26/26** local focus tests PASS, then verified two absent-Notepad attempts both returned `notepad_missing` without execution. The owner specifically stated Notepad was opened only afterwards. With a single Notepad available, the prompt accepted exact `SETUJU` and the helper returned **`focus_verified; verified=yes`** using the post-action readback. The earlier explicit denial case had already returned no action. **H36-C1 manual local focus: owner ACCEPTED**, strictly limited to this action and environment. The WinForms↔Python PC action bridge, Gesture handoff and future general window control remain pending. [Owner acceptance record](H36_C1_OWNER_WINDOWS_ACCEPTANCE_20261129.md).
