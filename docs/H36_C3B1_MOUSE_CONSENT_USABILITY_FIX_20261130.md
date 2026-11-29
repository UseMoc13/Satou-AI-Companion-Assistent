# H36-C3B.1 — PC Settings Mouse Navigation & Visible Notepad Preview (2026-11-30)

## User-reported Windows evidence

Native owner report on C3B: **18/18** Python focus and action tests, **59/59** PC Control .NET smoke and Windows desktop build succeed. Capri launched F9-ready without a new crash. Screenshot 1 showed **PC READ-ONLY · Python tersinkron** and the **PRATINJAU FOKUS NOTEPAD** button; screenshot 2 showed **PC PAUSED · Mouse mengambil alih · Python tersinkron** with **Notepad: sesi PAUSED; persetujuan dibatalkan.** Owner reported no visible response on button click.

### Root cause from source and screenshots

- C2 treats cursor movement >=6px per 100ms sampling as physical takeover even when the user is **navigating the trusted Settings → PC Control interface itself**. Moving the mouse from START/RESUME down to the Notepad action button (or across a Yes/No popup) can revoke the lease before the preview/approval completes.
- The action button's immediate return text was written to **saveLabel near the top of the long scroll page**. The owner was scrolled down to Notepad, so a refused action looked inert. The top status label can wrap and is not always visible after scroll.

### Focused fix

1. **Narrow local-UI navigation exemption:** when Capri's actual PC Control Settings page is visible and contains focus and the cursor is inside its window, mouse movement is treated as local configuration rather than external takeover. The pointer baseline is still updated. Any movement outside this active trusted page triggers the old PAUSE immediately; selecting another Settings page ends the exemption.
2. **Bounded native approval:** while the local Notepad one-shot Yes/No dialog is open, movement to the native consent buttons is recognized as local review only. The worker has not received an action decision yet. Once the dialog closes, its mouse position is rebaselined without adding a fresh grace period. **As soon as an approved decision is sent**, the exemption ends and new movement triggers the original takeover PAUSE. Any STOP, live Gesture, wrong session, stale token or expired 30s permission still blocks execution.
3. **Visible result near the action button:** live action status is placed immediately below **PRATINJAU FOKUS NOTEPAD**, updated from the existing local status callback. Reasons are actionable and separate (PAUSED → LANJUTKAN; no Python ACK; Gesture running; voice busy; IPC unavailable; awaiting preflight; missing/multiple Notepad; verified focus).
4. **No permission expansion:** H36-C3A Python gateway, exact nonce, one-use token, target identity, G7 lock, STOP, separate worker, post-focus verification and bounded sanitized results are unchanged. No Groq/Qwen/chat/voice tool path, no keyboard/clipboard/click/screenshot or arbitrary app actions. The exemption **does change** the conservative C2 behavioral rule while inside the one explicitly trusted settings page; it must undergo owner native Windows QA.

### Owner acceptance steps

1. With exactly one Notepad, Gesture OFF, open Settings → PC Control and start READ-ONLY; wait for **Python tersinkron**.
2. **Mouse workflow**: navigate with the physical mouse to the Notepad preview button while staying inside PC Control Settings. Expect **READ-ONLY** to remain active. Click Preview and expect an inline pending status, then a modal consent popup.
3. Choose **NO** with the mouse; expect a visible denied status below the button and no focus. Request a fresh preview, choose **YES**, and verify one focus to Notepad and verified result. No new action without another distinct preview and approval.
4. With the PC still armed, intentionally move the pointer **outside** Settings before approving a preview; expect immediate **PC PAUSED**, with the stale proposal revoked. Clicking preview while PAUSED should display **klik LANJUTKAN** directly below the button.
5. Use LANJUTKAN with distinct session consent, ensure Python synced and preview works again. Test STOP before the next action and restart to OFF. Active Gesture must reject PC session. Never claim OS focus rollback once delivered.
6. Test zero/multiple Notepad, preflight delay, expired preview, stale action result after STOP, and keyboard Tab/Enter fallback. Observe bounded reason codes only, not private window titles/HWND/tokens.

### QA and merge gate

```powershell
python -m unittest discover -s tests -p "test_h36_c3b_pc_gui_consent.py" -v
python -m unittest discover -s tests -p "test_h36_c3a_pc_action_gateway.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-pc-control-smoke/Satou.PcControl.Smoke.csproj --configuration Release
```

**Synthetic CI verified:** [H36 run 46291249590](https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46291249590) **3/3 PASS**: Windows and Ubuntu Python regressions pass, WinForms .NET 10 build PASS, PC Control manager **66/66 PASS**, hold-menu **7/7 PASS** at SHA `e15077d5f28809515034bd7e01a04ee5df82de2f`. Subsequent milestone documentation changes do not alter executable code.

CI tests protect the pure pointer policy, IPC parsing, STOP semantics and compile, but **do not substitute for native Windows GUI tests**. Keep PR draft until owner approval. The old synthetic C3B checkpoint remains unchanged; record this fix under a separate C3B.1 synthetic checkpoint.

## Owner Windows result — 2026-11-30

Owner has now reproduced the successful Notepad focus flow: **18/18 focused Python tests**, **66/66 PC Control smoke**, startup reaches F9-ready; two native screenshots show `PC READ-ONLY · Python tersinkron` with `Notepad: fokus terverifikasi.` A third shows `PC OFF` and an inline refusal. **Accepted: mouse navigation + action status + one-shot Notepad focus happy path.** The OFF screen is not causal evidence of STOP/restart. Explicit denial, missing/multiple targets, STOP during OS focus, restart and Gesture coexistence still need separate native evidence. See [scoped acceptance record](H36_C3B1_OWNER_WINDOWS_NOTEPAD_FOCUS_ACCEPTANCE_20261130.md). Do not merge Draft PR #79 solely from this screenshot-level acceptance.
