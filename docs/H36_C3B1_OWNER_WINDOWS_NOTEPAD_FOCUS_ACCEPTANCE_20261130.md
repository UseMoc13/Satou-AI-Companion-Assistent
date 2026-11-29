# H36-C3B.1 — Owner Windows Acceptance (Notepad focus path, 2026-11-30)

## Evidence received from owner

The owner fetched `feature/h36-c3b-mouse-consent-fix` on Windows 11, started Capri using `Start-Capri-Full.cmd`, and shared **three native GUI screenshots** and console test output with the assessment **"sudah berhasil"**.

1. GUI: Capri Settings → PC Control reports **`PC READ-ONLY`** and **`Python tersinkron`** while a Notepad window is open. The local Notepad action status reads **`Notepad: fokus terverifikasi.`**
2. GUI: Capri PC Control also shows **`PC OFF · Tidak ada sesi`** with a bounded message **`Notepad: mulai PC READ-ONLY dan tunggu Python tersinkron.`**. This verifies the OFF display and direct inline refusal text; the screenshot **does not establish whether OFF was caused by STOP, restart or another path**.
3. GUI: another screenshot shows **`PC READ-ONLY · Python tersinkron`** and **`Notepad: fokus terverifikasi.`**. Thus the owner-observed focus success is repeatable in the shown session(s). The status is an output of Python's focus verification; screenshots alone do not prove a global foreground-state invariant after later GUI interaction.
4. Owner local CLI: `python -m unittest discover -s tests -p "test_h36_c3b_pc_gui_consent.py" -v` → **18/18 PASS**, including synthetic STOP/pause, token, session lease and slow-preflight checks.
5. Owner local CLI: `dotnet run --project apps/satou-pc-control-smoke/Satou.PcControl.Smoke.csproj --configuration Release` → **66/66 PASS**.
6. `Start-Capri-Full.cmd`: reaches `Siap menerima input F9` and `Groq desktop control: enabled, ACK pending`; no new fatal startup exception in supplied excerpt. There are dependency warnings, not a reported crash.

## Acceptance decision

**Owner Windows ACCEPTED for the specific happy path: manual GUI Notepad preview request → scoped consented one-shot focus → Python focus verification displayed in Capri, with the fixed on-page status and PC READ-ONLY / Python synchronization.** The prior mouse-navigation-induced inert button symptom is resolved in the owner report. The synthetic verification baseline is owner-confirmed on Windows.

**Not yet proven by supplied screenshots** (keep a separate native acceptance gate): explicit NO/denial with confirmed no focus; two/missing Notepads; mouse movement **outside** Settings while preview is open; STOP while preflight/OS focus is in flight; STOP-to-OFF causal transition; restart-to-OFF; Gesture collision; expired/replayed token. The screenshot displaying OFF alone must not be misrepresented as proof of STOP or restart.

## Permissions unchanged

`focus_notepad` only, zero arguments; private nonce-bound IPC; per-session generation and one-shot 30s token; active Gesture/STOP invalidates; G7 lock and post-focus verification; local consent. No model/chat/Groq/Qwen/voice auto-invocation, keyboard, mouse click, clipboard, arbitrary windows or screenshots. OS focus already delivered cannot be rolled back by STOP.

## Follow-up H36-C4

The existing ChatPanel has a slash/tool menu button and radial Tool Palette, but the `/` input itself is **not yet the proposed inline type-to-filter/search list**. H36-C4 should improve discovery with `/agent...` filtering, keyboard navigation, and strict separation of catalog selection from tool execution, reusing the current permission mechanism. H36-C3B.1 remains a Draft PR while the remaining owner safety scenarios are unverified.
