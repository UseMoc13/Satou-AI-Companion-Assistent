## H39-NE1D — Startup, Dialogue & Supertonic Audit (2026-11-28)

**Branch:** `feature/h39-ne1d-startup-dialogue-audio-audit`. Following owner Windows QA, fixed two prompt-contract regressions in the local no-blind-agreement wording and oversized experimental personality prompt; documented the 6/5085 failures, Ollama 29.78s startup overhead, Groq per-session consent constraint, dialogue/memory and Supertonic speech problems. **Partial milestone only:** owner retest pending; lazy Ollama, startup provider preference/consent, memory QA and acoustic speech remediation are not implemented yet. See [NE1D audit and verification](docs/H39_NE1D_STARTUP_DIALOGUE_AUDIO_AUDIT_20261128.md).

## H39-NE1C — Natural Dialogue & Speaking Styles (2026-11-28)

**Branch:** `feature/h39-ne1c-natural-dialogue-tone-critical-feedback`. Capri/Satou now have six closed-enum conversational styles in **Settings → Personality**: **Sopan/Formal**, **Normal**, **Santai**, **Tegas/Kritis**, **Jahil/Playful**, **Sarkastis Ringan**, independent per character and applied after **restart**. Local legacy+experimental AI and opt-in Groq/Qwen fallback receive stronger instruction to **disagree constructively when justified**, stop habitual follow-up questions and fabricated personal activities, and keep humor context-sensitive. Not an automatic contradiction/humiliation mode. These settings grant no cloud/tool/data access. New branch **pending owner Windows build, regression and live dialogue quality acceptance**; the base NE1B2 was Windows QA green. [Technical details and acceptance](docs/H39_NE1C_NATURAL_DIALOGUE_TONE_20261128.md).

# Satou AI Assistant & Companion

## H39-NE1B2 — Settings-only Model Switch & Masked API Keys (2026-11-28)

**Feature branch:** `feature/h39-ne1b2-settings-provider-keys-route`. Capri Chat's non-working **LOCAL** toggle has been removed. The existing Settings → **AI Models** page now contains an explicit **Local Qwen / Cloud Groq** model picker with Apply and real Python-owner acknowledgment, and masked local `.env` editors for **Groq, Tavily, SerpApi, Gemini**. No stored key is revealed in UI, injected into display IPC, or inherited into the GUI process. Only a user-confirmed, privacy-filtered Capri typed turn may use Groq cloud. Local selection routes Qwen through Ollama. Gemini/Tavily/SerpApi continue to require their own permission and Python restart for new credentials. **Owner Windows automated tests, new .NET smoke and live GUI/Groq acceptance remain PENDING on this branch.** Base NE1B Windows tests were green (H21 5,037 tests, G9 1,587/1,587, smoke 989/989). [Milestone, privacy boundary and retest](docs/H39_NE1B2_SETTINGS_MODEL_KEYS_20261128.md).

## H39-NE1B — Explicit Groq Chat for managed Capri (2026-11-28)

**Feature branch:** `feature/h39-ne1b-capri-desktop-groq-optin`. Adds a Capri Chat and All Chat **LOCAL / GROQ ON** control with a second No-default privacy confirmation; Python-authoritative cloud routing for **typed** Capri Chat/Quick Input only; Qwen local fallback after OFF, privacy denials, and provider failures; fixed provider status; owner-bound validated IPC and per-session revocation preventing stale cloud response/history after cancellation. The Groq API key is no longer passed to the desktop GUI process. This feature does **not** send voice, file/screen/camera, memory or tool data to cloud, and is OFF unless both local config and user confirmation permit it. **Owner Windows automated QA PASS** on this branch: NE1B 39/39, H39 584 tests (1 skipped), NE1A 20/20, UI-R 73/73, H21 full deep 5,037 tests (6 skipped), G9 offline 1,587/1,587, .NET build PASS (old CS0649), smoke 989/989. **Real Groq transport and native GUI-click/privacy acceptance remain PENDING.** Prerequisite NE1A repair owner Windows QA: UI-R 73/73, C16-G16 5/5, H21 4,998 tests / 6 skipped / 0 failed. See [NE1B docs](docs/H39_NE1B_CAPRI_DESKTOP_GROQ_OPTIN_20261128.md) for consent and tests.


## H39-NE1A Windows QA follow-up — regression contract repair (2026-11-28)

**Repair branch:** `feature/h39-ne1a-windows-regression-contract-repair`. Owner's Windows NE1A run: 20/20 focused PASS, H35 81/81 PASS, Gesture G9 1587/1587 PASS, .NET build PASS (existing CS0649), avatar smoke 989/989 PASS; UI-R 73 with 2 outdated source assertion failures, H21 full 4,998 with 3 failures/6 skipped (the same 2 UI + 1 G16 source assertion). Three test-only assertions now match Capri Quick Input/Satou Chat and human-clicked gesture+Mic START consent; source checks match expected code, **new branch Windows retest PENDING**. Groq desktop remains disabled/terminal-only. [Repair & rerun instructions](docs/H39_NE1A_WINDOWS_REGRESSION_REPAIR_20261128.md).


## H39-NE1A — Groq desktop foundation and Capri reply expressions (2026-11-28)

**Working branch:** `feature/h39-ne1a-groq-expression-foundation`. Completed a non-authorizing, default-safe Groq desktop opt-in preflight (**15 isolated offline Python tests PASS**), two subtle Capri chat-completion/error visual reactions that do not repeat on streaming partials, and repaired three identifiable stale H35/UI-R test expectations. **No desktop Groq activation or cloud chat routing was enabled.** Owner Windows build, H21/H35/UI-R/G9 regression and smoke retests are PENDING for this branch. Earlier H39-D1 Windows acceptance (18/18, G9 1587/1587, .NET build, smoke 989/0) is separate evidence, not retesting of NE1-A. See [NE1-A documentation](docs/H39_NE1A_GROQ_EXPRESSION_FOUNDATION_20261128.md). Next: NE1-B trusted GUI consent and Groq bridge, then natural dialogue QA.


**Version 0.2 — local-first foundation / refactor + migration.** Windows 11 / Python 3.11–3.12 recommended; RTX 3050 4 GB, RAM 32 GB. Currently in development, not a complete autonomous agent or animated companion.

Lihat [status dan roadmap aktif](docs/PROJECT_STATUS.md) untuk konfigurasi,
progres, dan validasi terbaru. [Instruksi kerja Codex](AGENTS.md).

## H39-D1 — Optional Capri local initiative SHADOW preflight

The post-G25 roadmap now starts H39-D1 on branch `feature/h39-d1-companion-initiative-shadow-gate` (preserving G25 QA-accepted commit). Pure Python `satou/core/proactive_gate_h39d1.py` evaluates only an opt-in local Capri Companion candidate with voice-idle, fullscreen, pending-approval, active gesture, 10-minute idle, 8-hour cooldown, 1/day and quiet-hours fail-closed guards. **It is not wired to the runtime and cannot proactively send anything.** 18 isolated offline tests PASS; owner Windows regression/build/smoke are pending. Documentation: [H39-D1 Shadow Gate](docs/H39_D1_PROACTIVE_SHADOW_GATE_20261128.md). H39-D2 will require additional user approval before any real proactive UI delivery.

---

## Current G25 status — QA accepted, release decision pending (2026-11-28)

Owner's native Windows checkpoint at commit `2a4986b653ae3f6cef9345154929cf5dbe5d7f7a` passed **all 15 automated stages**, including G25 contract **15/15**, gesture G9 **1587/1587**, .NET build and desktop smoke **989 checks / 0 failures**. Owner also explicitly marked **manual cases M01–M12 all PASS (12/12)**, covering real-device consent, emergency stop, cursor Hold/release, Auto Rearm, preview, Mic/keyboard and recovery. **C16-G25 QA ACCEPTED**; no merge, tag or formal stable release has been authorized. The offline checkpoint's `PASS_PENDING_MANUAL` is its original at-run snapshot, not a contradiction: manual acceptance was reported later and documented separately in [G25 final acceptance](docs/C16-G25-final-qa-stable-checkpoint.md).

Older G25 entries below are preserved as chronological records of the first failed attempt and the prere-test plan.

---

## Historical: G25 contract QA repair (2026-11-28)

The owner's first G25 Windows attempt completed `python_syntax`
but stopped at `g25_contract`; the subsequent gesture, G9, build
and desktop smoke tests **were not run**. Investigation reproduced
four contract-test failures from a single mock bug: the test expected
only three arguments for `git merge-base --is-ancestor` while the
actual safe provenance guard passes **the pinned base SHA and HEAD**
(four arguments). The fixture now matches the real call exactly;
**15/15 contract tests pass in local non-Windows reproduction**.
The original Git safety check, gesture runtime and camera policy
remain unchanged. A `-DryRun` now correctly says **no QA evidence
collected** rather than implying full acceptance.

On the existing `feature/c16-g25-final-qa-stable-checkpoint` branch,
run `git pull --ff-only`, then:
```powershell
python -m unittest discover -s tests -p "test_c16_g25_checkpoint_contract.py" -v
powershell -ExecutionPolicy Bypass -File .\scripts\g25_windows_checkpoint.ps1
```
**Windows G25 acceptance is still PENDING**. No merge or release tag.
[Root-cause, reproduction and checkpoint notes]
(docs/C16-G25-final-qa-stable-checkpoint.md).

---

## C16-G25 — Final QA & Stable Checkpoint (candidate)

**Current working branch:** `feature/c16-g25-final-qa-stable-checkpoint`.
Owner reports G24.6c Hold-first cursor behavior **works well** and
requested continuation plus documentation. That confirms their
experience, **not yet** G25 native automated or 12-step manual QA.

New G25 checkpoint tooling is committed without modifying the
gesture/mouse/mic runtime: `scripts/g25_checkpoint_qa.py`
checks exact Git ancestry, refuses dirty tracked files without
touching untracked backups, and runs safe fixed syntax, 15-test
checkpoint-contract, targeted Hold/Auto Drag/Auto Rearm,
cursor feedback, camera preview, keyboard and Mic regression tests,
then the **frozen** G9 total **1587** and smoke total **989**.
It collects local per-stage logs and a sanitized `summary.json`
under `benchmarks/g25-checkpoints/`. The 15 contract assertions are
intentionally separate from G9, keeping the last user feature
baseline unchanged. Output can only be `PASS_PENDING_MANUAL`.

On Windows (after closing Capri/F12 Stop):
```powershell
git fetch origin
git switch --track origin/feature/c16-g25-final-qa-stable-checkpoint
python .\scripts\g25_checkpoint_qa.py --dry-run
python .\scripts\g25_checkpoint_qa.py
```
The G25 collector never runs the real camera or injects mouse input.
Actual native F12, Hold-then-Move, Auto Drag, Mic, preview ON/HIDE/OFF
and pointer takeover still require the owner's manual checklist.
**No stable tag or merge is created automatically.**
[Full G25 documentation and QA](docs/C16-G25-final-qa-stable-checkpoint.md).

---

## Current Gesture improvement: C16-G24.6c Hold-first cursor movement

**Branch:** `feature/c16-g24-6c-hold-first-cursor-motion`, based on
G24.6b. Source audit: before Hold, moving-hand pose used to update the
Windows cursor first; subsequent HOVER_SETTLE checks can keep delaying
LEFT DOWN while the user is still moving. Moving was NOT a requirement
for Hold; it was a possible blocker.

Per-pose Gesture Mapping now provides **“Kursor bergerak hanya SETELAH
Hold aktif”**. Leave OFF for old behavior or turn ON for Left/Right
Hold-only or Drag with Move cursor ON. With ON, the gate performs its
normal protected HoldStart and native LEFT/RIGHT DOWN **before** any
cursor motion, resets stale prepress anchor, then allows smoothing and
movement only during a truly pressed button. No movement during Auto
Rearm gaps or after release at MaxHold; no bypass of F12/STOP, physical
takeover, tracking gap or rate quotas. Previous Auto Drag opt-in remains
independent; old mapping JSON safely defaults OFF.

**Code committed, owner Windows QA PENDING:** new 30/30 synthetic suite,
curated G9 **1587/1587**, .NET desktop build SUCCESS, desktop smoke
**989/989** are targets, not yet verified on native Windows.
Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_6c_windows_acceptance.ps1`,
then real Hold DOWN-first/Move/UP checks before the final G25
checkpoint. [Documentation and QA checklist]
(docs/C16-G24-6c-hold-first-cursor-motion.md).

---

## Current Gesture enhancement: C16-G24.6b Opt-in Left Auto-Drag

**Branch:** `feature/c16-g24-6b-optin-left-auto-drag`
(from G24.6a). Owner explicitly wants **Left Hold + Move cursor +
Auto Rearm**: after one consented LEFT DOWN, the pointer may move while
the button is held; at MaxHold the gate performs LEFT UP before a new
movement; waits Auto Rearm delay, then another HoldStart and LEFT DOWN.
Same-pose repeats remain bounded by 1–5 additional starts and **BOTH**
rolling click and drag rate budgets. No movement due to the same pose
between auto-drag cycles; hand loss, Open Palm, other pose, tracking
gap, takeover, F12 and STOP always request release/cancel.

Settings > Gesture Mapping now permits explicit Auto Rearm for
**Left Hold, Trigger OFF, Hold ON, Move cursor ON**. Right Hold with
cursor ON, separate `drag` action, keyboard/Mic/navigation/scroll and
Trigger+Hold auto remain blocked. Old saved mapping is OFF by default.
UI explains the new AUTO-DRAG mode and Max Hold / delay / Hold Start
timings. No automatic consent, no merge, no change to ordinary Drag.

**NEW owner Windows QA pending:** auto-drag suite 28/28, full G9
**1557/1557**, .NET build success, desktop smoke **982/982** are test
**targets, not verified PASS**. Run
`powershell -ExecutionPolicy Bypass -File .\scripts\g24_6b_windows_acceptance.ps1`
after switching to branch, then physical LEFT DOWN/move/UP and safety
acceptance. [Milestone documentation](docs/C16-G24-6b-left-auto-drag.md).
G25 stable checkpoint remains pending owner approval.

---

## Current Gesture UI/QA repair: C16-G24.6a Auto Rearm lock reason

**Branch:** `feature/c16-g24-6a-auto-rearm-lock-explanation-and-test-fix`.
An owner screenshot of **Left Hold / Trigger OFF / Hold ON** still
had **Move cursor ON**. The Auto Rearm checkbox was deliberately
disabled: auto-repeating a held mouse button **while moving the
pointer** risks repeating a drag. Turn OFF **Izinkan cursor saat pose**
in Gesture Mapping to unlock Auto Rearm for ordinary left/right
Hold-only actions. G24.6a displays this reason dynamically and warns
that a MaxHold value of 15000ms waits 15s before Auto Rearm timer
begins. It does not enable auto-drag or relax native input guards.

Owner's G24.6 Windows log revealed two false failures in 24 focused
tests because timestamps skipped over the old **700ms camera
tracking-gap failsafe**. G24.6a fixes the timestamps, keeps 700ms
safety unchanged, and adds real gap-release/cancel and Left Hold
eligibility regressions. **New Windows QA PENDING**: **27/27**
focused Auto Rearm tests, **1529/1529** curated offline G9,
.NET build SUCCESS, **978/978** desktop smoke. Run
`powershell -ExecutionPolicy Bypass -File .\scripts\g24_6a_windows_acceptance.ps1`
and check actual gesture behavior. [Full details and retest]
(docs/C16-G24-6a-auto-rearm-locked-UI-regression-repair.md).
G25 stable checkpoint still pending physical acceptance.

---

## Current Gesture enhancement: C16-G24.6 Auto Rearm same pose

**Branch:** `feature/c16-g24-6-optin-same-pose-auto-rearm`, based on
G24.5c. New opt-in per-pose **Auto Rearm** in Capri Gesture Mapping:
ON/OFF (OFF default, including old mapping JSON), delay **300–5000ms**
(default 800), and **1–5** additional repeats (default 2).
Allowed only for ordinary left/right Trigger-only clicks and left/right
Hold-only mouse button, without Move Cursor. No keyboard, mic, drag,
scroll, navigation, or Trigger+Hold automatic repeats.

For Horns=Right Hold, first 150ms neutral is still mandatory. After
the first successful RIGHT DOWN, MaxHold releases RIGHT UP, then the
Auto Rearm delay begins. If Horns is still continuously recognized,
the ordinary HoldStart timing, cooldown and quota checks apply before
the next RIGHT DOWN. After N extra repetitions, normal neutral rearm is
required. Any hand loss, pose switch, Open Palm, F12, physical takeover,
quota denial, input failure or STOP cancels the repeat. It never sends
another DOWN while the button is already held.

**New G24.6 code committed; owner Windows QA PENDING:** Python same-pose
24/24, state feedback 37/37, curated gesture 1526/1526, .NET build
SUCCESS and desktop smoke 977/977 are **targets**, not actual results.
Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_6_windows_acceptance.ps1`
and perform live Hold/F12/handloss checks before stable G25.
[Detailed behavior and QA](docs/C16-G24-6-optin-same-pose-auto-rearm.md).

---

## Current Gesture stability repair: C16-G24.5c Hold-before-DOWN

**Branch:** `feature/c16-g24-5c-hold-prepress-stability`, based on
the owner Windows-tested G24.5b. User confirmed **Horns=Right Hold,
Trigger OFF, Hold ON**. The gate's previous single-frame 100ms
classifier-blip rule could revoke authorization before RIGHT DOWN when
Horns briefly became ILY/cursor_only. G24.5c permits up to **three**
<=150ms *non-action prepress* blips for Hold-only left/right mappings,
then demands **90ms fresh stable** Horns reconfirmation as well as the
original HoldStartMs. There is NO tolerance after DOWN; missing hand,
Open Palm, changed pose, F12 and STOP still release immediately.
Original click/drag/keyboard/scroll/rearm limits remain.

Existing cosmetic `Hold...` shows during protected classifier blips.
No mapping change or automatic consent. New Windows acceptance pending:
**22** Hold-stability tests, **36** state feedback, **1501/1501**
offline G9, .NET build and **965/965** desktop smoke. Use
`powershell -ExecutionPolicy Bypass -File .\scripts\g24_5c_windows_acceptance.ps1`.
[Milestone details and physical RIGHT UP QA](docs/C16-G24-5c-hold-prepress-stability.md).
G25 Stable Checkpoint remains pending real owner acceptance.

---

## Current Gesture feature: C16-G24.5b Cosmetic Gesture State Cursor Feedback

**Branch:** `feature/c16-g24-5b-gesture-state-cursor-feedback`
(base G24.5a1, owner-verified 1443/1443 offline, desktop build SUCCESS,
953/953 avatar smoke, 29/29 preview hover). Owner video showed
Horns=Click repeatedly in **REARM/DWELL**, not necessarily input rate
denial. Accordingly the pointer hint now reports the exact cosmetic
state without changing mouse/keyboard gating or its quotas:

- Rearm (waiting to rearm), Hold... (pose dwell/settle),
  Cooldown (actual inter-action delay), Rate Limit (actual quota denial),
  Handoff (physical pointer takeover/blocked OS output).
- Five independently editable texts (old customized Cooldown preserved),
  existing ON/OFF, Night City/Modern Black/Terminal/Classic font, adaptive
  AUTO/side placement and a no-camera visual-only test selector.
- Strict fixed gate-state stdout protocol, 180ms stable suppress-flicker,
  <=900ms status reminder; indicator clears when movement/action resumes.
  F12/STOP, explicit consent and mic Hold/Release remain unchanged.

**G24.5b new Windows QA PENDING, not yet PASS:** 35/35 state tests,
1478/1478 curated G9, desktop build SUCCESS, avatar smoke 965/965,
followed by physical Horns/rearm/camera HIDE/OFF/overlay acceptance.
Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5b_windows_acceptance.ps1`.
[Milestone documentation and checklist](docs/C16-G24-5b-gesture-state-feedback.md).
G25 Final QA/Stable Checkpoint follows owner approval only.

---

## Current Gesture repair: C16-G24.5a1 hover hitbox initialization

**Branch:** `feature/c16-g24-5a1-hover-hitbox-init-fix`, based on
G24.5a. Owner Windows G24.5a log confirmed 3 actual failures from
the 29 hover-control tests (Minimize, Maximize and Close); preview
43/43, theme 49/49 and keyboard 36/36 passed. G9/build/smoke did not
run because the acceptance script stopped at that test file.

The UI-only fix initializes frame geometry before a hover-dependent
paint return, so later mouse clicks can hit-test the buttons even when
the preview first appeared without the pointer inside it. Existing
test assertions are intact, plus a no-hover geometry regression check.
**Post-fix Windows results are pending**, not PASS.

Run `python -m unittest discover -s tests -p "test_c16_g245a_preview_hover_controls.py" -v`,
then `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5a_windows_acceptance.ps1`
on G24.5a1. Targets remain **29/29** hover, **1443/1443** G9,
.NET build SUCCESS and **953/953** smoke. Native preview button and
cursor rate-label tests must still be done manually.
[Full diagnosis and retest](docs/C16-G24-5a1-hover-hitbox-failure-repair.md).

---

## Current Gesture feature: C16-G24.5a Hover Preview / Cursor Rate Feedback

**Branch:** `feature/c16-g24-5a-rate-hint-hover-preview-controls`.
The owner verified G24.5 native Windows automated acceptance:
**49/49** theme tests, **1414/1414** gesture curated regression,
.NET build SUCCESS (legacy CS0649), **952/952** avatar smoke PASS.
The camera preview displayed the new Night City / Dock style.

**New G24.5a changes (committed, new Windows QA pending):**
The OWNED local camera preview removes the native Windows title bar
when the verified HighGUI HWND and mouse callback support borderless
controls, replacing it with three in-frame hover-only buttons:
minimize, maximize/restore and cooperative close. Header drag remains
nonblocking; fallback keeps the native titlebar if Win32 modification
is unsupported. HIDE/OFF do not paint or register hover callbacks.

Gesture Control now has a **TEST TEXT DI KURSOR · VISUAL SAJA** button to
preview the customized local cursor label without camera or gesture
actions. A real `Cooldown` popup still requires a verified
`TRUE_RATE_DENIAL` event from `MappedGestureGate`; displayed
`Rate C30/5s...` is merely configured quota, whereas `Gate=rearm`
or `physical_displacement` is not an action rate rejection.

**New QA targets (NOT yet Windows PASS):** hover **29/29**,
full G9 **1443/1443**, desktop build success, smoke **953/953**,
then live hover/button/drag/F12/input safety and true rate-denial
visual checks. Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5a_windows_acceptance.ps1`.
[Full G24.5a diagnosis and QA](docs/C16-G24-5a-rate-hint-hover-preview.md).
G25 remains Final QA & Stable Checkpoint once verified.

---

## Historical G24.5 details — Night City / Dock + Cursor Feedback

**Branch:** `feature/c16-g24-5-dock-theme-cursor-feedback`, based on the
Windows-verified G24.4a mapping-fixture branch. G24.4a owner confirms:
**1411/1411** gesture offline, **940/940** avatar smoke, successful
desktop build (existing CS0649 warning), and targeted **46/46** theme,
**43/43** preview, **36/36** keyboard, **27/27** G19.3 tests.

**New G24.5 changes (committed, Windows acceptance pending):**
Camera Preview has a third **Night City / Dock** skin inspired by the
compact magenta/burgundy Capri dock, alongside existing Night City and
Modern Black. Under Capri Settings > Gesture Control, the local **Cursor
Rate Feedback** supports ON/OFF, editable text (default `Cooldown`),
four font themes, and AUTO/top/bottom/left/right adaptive placement around
the physical pointer. The click-through, no-activate overlay is shown
only on an allowlisted **TRUE_RATE_DENIAL**; ordinary pose cooldown/rearm
does not count as a rate-limit rejection. The overlay hides after about
1.8s/on F12-Stop. This never injects mouse/keyboard actions, adjusts rate
quotas, opens a camera, or grants Mic permission.

**New owner Windows targets (NOT yet verified):** themes **49/49**, curated
gesture **1414/1414**, .NET build success, desktop smoke **952/952**,
followed by physical preview/overlay/ON-OFF/edge/F12/Mic acceptance.
Run `powershell -ExecutionPolicy Bypass -File .\scripts\g24_5_windows_acceptance.ps1`.
[Full requirements and manual checklist](docs/C16-G24-5-dock-cursor-feedback.md).

**Next:** G25 Final QA & Stable Checkpoint after actual owner approval.
Old roadmap text below is preserved for historical reference.

---

## C16-G22.2 — Rate Limit Adjustable (WINDOWS QA PENDING)

**Latest working branch:** `feature/c16-g22-2-responsive-gesture-rate-clarity` · [backup sebelum perubahan](docs/C16_G222_PREUPDATE_RATE_LIMIT_BACKUP_20261127.md) · [QA dan handoff](docs/C16_G222_CONFIGURABLE_RATE_LIMITS_QA_20261127.md).

Settings → Capri Avatar → **Gesture Control** sekarang mempunyai empat pengaturan rate limit: **6/12/20/30 klik+Forward/Backward per 5/10/15/30 detik** (default 12/10s), **2/4/6 Drag per 30s** (default 4), **50/100/150 Scroll per 60s** (default 100). Nilai bukan bebas tanpa batas, dan berlaku setelah **Simpan + Start sesi baru berizin**. Old JSON dimigrasikan *in memory* tanpa menghapus pengaturan lain.

G22.2 juga memperbaiki false rate warning: setelah satu Trigger berhasil, mempertahankan pose menampilkan `DONE · OPEN PALM`, bukan mencoba kuota lagi. Menunggu Open Palm 150ms setelah berganti pose adalah **rearm**, bukan rate limit. F12/STOP, release Hold/Drag, 17 pose mapping, landmark cursor, serta izin kamera tetap aktif. Direct CLI lama mempertahankan 12/30s untuk kompatibilitas. G22.1 Forward/Backward juga ada, tetapi **G22.1 dan G22.2 belum diuji di Windows oleh owner**.

**QA targets only (NOT PASS):** G22.2 focused 19/19, G9 curated 975/975, .NET smoke 842/0, main build SUCCESS. Last owner-verified baseline remains G21.5: 18/18, 915/915, 824/0 PASS and desktop build SUCCESS.

```powershell
git fetch origin
git switch --track origin/feature/c16-g22-2-responsive-gesture-rate-clarity
python -m unittest discover -s tests -p "test_c16_g222_rate_controls.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

---

## C16-G23.1 — Mic gesture owner-scoped protocol (MIC LIVE ACTION STILL OFF)

**Branch:** `feature/c16-g23-1-owner-scoped-mic-protocol`; verified recovery branch `checkpoint/c16-g23-0-owner-windows-verified-20261127`. Owner Windows G23.0 **25/25** G22.4 focused, **1025/1025** curated G9, .NET build **SUCCESS**, desktop smoke **882/0 PASS**, and **real manual F9 Mic → Whisper → Capri response → Supertonic playback**; captured in [owner acceptance checkpoint](docs/C16_G230_OWNER_WINDOWS_ACCEPTANCE_CHECKPOINT_20261127.md).

**New G23.1 protocol is committed, not Windows-verified:** pure, bounded start/submit/cancel request schema (Python+C#), 300ms stable Hold, **separate explicit Mic permission**, pending VoiceEngine ACK timeout 2s, owner token/session anti-replay, 500ms minimum submit and 20s maximum duration, pure revoke/cancel intentions. These classes do **not** connect to the real VoiceEngine or camera; `capri_mic_hold` remains draft-only and blocked at active gesture Start. Existing toolbar Mic/F9 kept unchanged; there is no second recorder and no AI authorization.

**Targets, NOT PASS:** G23.1 synthetic **25/25**, G9 curated **1050/1050**, desktop smoke **892/0**, .NET build SUCCESS, Capri manual F9/Chat unchanged. [Detailed G23.1 QA](docs/C16_G231_MIC_OWNER_PROTOCOL_QA_20261127.md) · [Pre-code backup](docs/C16_G231_PRECODE_OWNER_PROTOCOL_BACKUP_20261127.md). Real gesture Mic requires a later G23.2 separate owner-approved input and VoiceEngine single-recorder protocol.

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-1-owner-scoped-mic-protocol
python -m unittest discover -s tests -p "test_c16_g231_mic_owner_protocol.py" -v
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

---

## C16-G23.0 — Gesture Mic ownership/permission preflight (MIC GESTURE STILL OFF)

**Branch:** `feature/c16-g23-0-mic-ownership-preflight`. Baseline G22.4 owner automated .NET build SUCCESS, smoke 867/0 PASS and F9 Voice ready, **but its Python focused and G9 curated tests FAILED import**. Parent test-only fix `486dc2e0` corrected bad imports; Windows retest pending. Full [G22.4 owner receipt](docs/C16_G224_OWNER_WINDOWS_QA_20261127.md).

G23.0 adds a **pure C# microphone-owner permission contract**, no recording feature: separate explicit Gesture + Mic consent, Hold-only pose stable >=300ms, managed Capri ready and VoiceEngine phase idle, no F9/manual or pending Mic; an explicit accepted VoiceEngine owner-token ACK would be required before releasing **only a gesture-owned recording**. F12 or capture under 500ms yields cancel intent; stale session, different Mic owner, disconnected voice pipe and manual F9 can never generate an end intent. **No gesture Mic activation, no voice/GUI packet changes, no extra recorder, no microphone tools, no camera or cloud effects.** Mic mapping `capri_mic_hold` remains draft-only and blocked at active Start by both C# and Python.

New C# smoke target **882/0** (old owner 867/0 + 15 synthetic Mic cases), Python G22.4 corrected focused **25/25 target** and curated G9 **1025/1025 target**, desktop build SUCCESS and Capri F9 ready **unverified for this branch**. [G23.0 QA](docs/C16_G230_MIC_OWNERSHIP_PREFLIGHT_QA_20261127.md) · [immutable pre-code backup](docs/C16_G230_PRECODE_MIC_OWNERSHIP_BASELINE_20261127.md).

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-0-mic-ownership-preflight
python -m unittest discover -s tests -p "test_c16_g224_live_rate_diagnostics.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

---

## C16-G22.4 — Action-level rate diagnostics and adjustable Drag/Scroll periods (WINDOWS QA PENDING)

**Branch:** `feature/c16-g22-4-live-rate-reason-and-window-controls`. Parent G22.3 owner Windows evidence: focused **25/25 PASS**, curated G9 **1000/1000 PASS** (camera OFF, cursor moves 0, cloud OFF), desktop .NET build **SUCCESS** (old CS0649 warning), desktop smoke **850/0 PASS**, Capri Voice F9 ready. G22.4 is NEW source and **not yet Windows-verified**.

**Problem reported:** user still sees "rate limit" when switching gestures slowly with index-only neutral. Index fingertip cursor landmark is NOT a rate limit, and chosen index-only rearm (150ms) does not reset actual per-category rolling quotas. G22.4 fixes premature scroll-cap detection when no wheel event is due, and makes the **actual live decision.reason** distinct from full-but-idle budgets, neutral rearm and cooldown. Preview shows `BLOCKED CLICK/NAV|DRAG|SCROLL` only when input was truly denied; otherwise `QUOTA FULL`, `REARM NEEDED (NOT RATE)`, `COOLDOWN ... (NOT RATE)` or READY/DONE. Effective session quotas shown in preview; strict sanitized status in Capri is available even with minimized/hidden preview.

**Rate limit settings:** Capri → Settings → Gesture Control retains adjustable Click/Nav limits **6/12/20/30 per 5/10/15/30s**, Drag count **2/4/6** and Scroll count **50/100/150**, and now adds **Drag window 10/20/30s** and **Scroll window 15/30/60s**. Save, STOP, new approved Mulai to apply. No unlimited/OFF, no weakening F12/STOP, lease, mouse UP-only release, 150ms Open Palm/index rearm, mapped scroll cursor freeze, no keyboard/Mic/cloud. Only local bounded numeric diagnostics printed, not camera/hand/content data.

**QA TARGETS ONLY:** focused G22.4 25/25, curated G9 **1025/1025**, C# smoke **867/0**, .NET desktop build SUCCESS, Capri F9 Voice ready. Full [G22.4 QA and native acceptance](docs/C16_G224_RATE_DENIAL_DIAGNOSTICS_QA_20261127.md), [pre-source backup](docs/C16_G224_PREUPDATE_RATE_DIAGNOSTICS_BACKUP_20261127.md). G23 remains gated until native G22.4 acceptance.

```powershell
git fetch origin
git switch --track origin/feature/c16-g22-4-live-rate-reason-and-window-controls
python -m unittest discover -s tests -p "test_c16_g224_live_rate_diagnostics.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

---

## C16-G22.3 — Gesture Neutral / Rearm bisa pilih jari (WINDOWS QA PENDING)

**Branch:** `feature/c16-g22-3-selectable-cursor-neutral-rearm`. G22.2 owner automated Windows baseline: focused 19/19 PASS, G22.1 focused 41/41 PASS, curated G9 975/975 PASS, .NET build SUCCESS, desktop smoke 842/0 PASS, Capri Full F9 ready. **G22.3 is new code and HAS NOT been verified on Windows.**

Capri → Settings → CAPRI AVATAR → **Gesture Control → Gesture Neutral / Rearm** adds safe choices: **Semua pose Cursor Move** (default, preserves existing behavior), **Hanya Open Palm**, or exact single finger **Telunjuk / Jempol / Tengah / Manis / Kelingking**. A chosen finger becomes rearm only if that exact finger pose is **Enabled ON + Action Cursor Move** in **Gesture Mapping**; it remains a cursor-moving pose, not an action/permission override. Open Palm **ALWAYS** releases held buttons and can rearm; no-hand cannot. Rearm requires continuous 150ms, and rolling click/Drag/Scroll rate limits remain separately enforced. Cursor landmark selection (e.g. tip 8) is separate from choosing a recognized finger pose. Save, STOP, START and click the explicit Mulai consent popup for effect.

**Windows QA targets only:** new 25/25 synthetic, G9 1000/1000, .NET smoke 850/0, build SUCCESS, real index/cursor + Open Palm + F12/STOP. Full [QA checklist](docs/C16_G223_SELECTABLE_NEUTRAL_REARM_QA_20261127.md), [pre-code backup](docs/C16_G223_PREUPDATE_NEUTRAL_REARM_BACKUP_20261127.md).

```powershell
git fetch origin
git switch --track origin/feature/c16-g22-3-selectable-cursor-neutral-rearm
python -m unittest discover -s tests -p "test_c16_g223_selectable_neutral_rearm.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

---

## C16-G22.1 — Foreground Forward/Backward gesture navigation (WINDOWS QA PENDING)

**Working branch:** `feature/c16-g22-1-bounded-foreground-navigation`. Baseline owner-approved G21.5 documented in [G21.5 Windows checkpoint](docs/C16_G215_OWNER_WINDOWS_ACCEPTANCE_CHECKPOINT_20261127.md): **18/18 focused PASS**, **915/915 curated Python PASS**, **824/0 desktop smoke PASS**, .NET desktop build SUCCESS (historical CS0649), Capri F9 ready.

**New G22.1 code is committed but NOT Windows-verified.** Settings → Capri Avatar → Gesture Mapping now permits explicit **Forward / Backward** with **Enabled ON, Trigger ON, Hold OFF, Move Cursor OFF**. The next consented `Mulai` session sends **one** synthetic XBUTTON2 (Forward) or XBUTTON1 (Backward) down/up pair after Open Palm rearm and configured Trigger, never repeats until new rearm. Native target check accepts Chrome/Edge/Firefox browser or File Explorer window only if that foreground HWND also lies under the mouse cursor, and the process/class pair matches a fixed allowlist; unknown target fails closed. No keyboard shortcuts, URLs, Mic or cloud. Existing F12/STOP, pointer takeover, max 12 combined button/nav events per 30s, 20ms timing minimum, active hold UP-only cleanup and 17 pose registry retained. Action counts and subprocess behavior require Windows QA.

**New QA targets (not PASS yet):** G22.1 synthetic **41/41**, G9 curated **956/956**, desktop smoke **834/0**, .NET build SUCCESS, Capri F9 ready. Read [G22.1 QA and native acceptance](docs/C16_G221_BOUNDED_FOREGROUND_NAVIGATION_QA_20261127.md) and [immutable pre-code backup](docs/C16_G221_PREUPDATE_BASELINE_BACKUP_20261127.md). G23 Capri Mic hold / G24 keyboard / G25 integration remain separate future milestones.

```powershell
git fetch origin
git switch --track origin/feature/c16-g22-1-bounded-foreground-navigation
python -m unittest discover -s tests -p "test_c16_g221_bounded_foreground_navigation.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

---

## Capri G19.4 — Timer sesi & cursor lebih stabil saat preview diminimalkan (WINDOWS QA PENDING)

**Branch:** `feature/c16-g19-4-session-duration-cursor-pacing`. Pada G19.3c, owner melaporkan real Trigger tidak terbatasi, tetapi cursor makin patah saat dipakai dan saat preview minim/tertutup. Log G19.3c justru **gagal 1 dari 14 tes baru**: `scroll_hold_cap` vs `up` (tes sintetis menahan scroll melampaui `MaxHoldMs=3000`); G9 curated ikut gagal. Desktop build PASS (CS0649 historis), smoke **758/0 PASS**, Voice F9-ready. G19.4 memperbaiki simulasi rearm tes itu tanpa menurunkan batas Hold.

Di **Settings → CAPRI AVATAR → Gesture Control** sekarang tersedia **durasi 5 / 10 (default) / 15 / 30 / 60 menit / Manual hingga F12/Stop**, plus checkbox **Tampilkan jendela preview kamera** (default ON). Nilai disimpan di JSON preferensi G15 yang sama dan berlaku setelah Simpan + **Start baru dengan izin manual yang diketik**, tanpa mengubah mapping pose maupun sesi aktif. JSON lama tanpa kolom durasi/preview secara eksplisit tetap default **10 menit + Preview ON**. Manual menonaktifkan batas waktu sesi, bukan F12/STOP, gagal kamera, takeover, 15-detik Hold, batas scroll dan pelepasan mouse. Jika preview ON, X/ESC/Q menghentikan gesture; jika OFF, user secara sadar memulai kamera/input dengan izin tetapi tidak ada jendela preview.

Optimasi: MediaPipe tetap mendeteksi setiap frame, sementara gambar/skeleton/status preview hanya dilukis ~14 FPS; saat preview minimize/OFF, pekerjaan render dilewati. Gerakan pointer memakai smoothing yang mempertimbangkan jarak waktu antarframe, bukan alpha tetap per frame. Capri Gesture Control menerima status **FPS**, **Infer ms** dan **Preview ms** angka saja setiap 10 detik untuk membedakan penurunan performa nyata dari perasaan stutter. Hasil fisik laptop user belum diukur, jadi peningkatan belum diklaim sudah lolos.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-4-session-duration-cursor-pacing
python -m unittest discover -s tests -p "test_c16_g193c_recoverable_rate_limits.py" -v
python -m unittest discover -s tests -p "test_c16_g194_session_preview_pacing.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

**Target BELUM Windows verified:** G19.3c **14/14**, G19.4 **19/19**, curated **789/789**, smoke **765/0**, .NET build PASS. [QA G19.4 dan pengukuran FPS](docs/C16_G194_SESSION_DURATION_AND_CURSOR_PACING_QA_20261127.md).

## Capri G19.3c — Trigger/Hold dan scroll pulih otomatis setelah batas aman (WINDOWS QA PENDING)

**Branch terbaru:** `feature/c16-g19-3c-recoverable-action-rate-limits`, dari owner-tested G19.3b. Owner G19.3b: **758/0 C# smoke PASS**, **756/756 Python offline PASS**, .NET build SUCCESS (warning CS0649 lama), Capri Voice F9-ready. Saat gesture nyata dipakai lama, klik/Hold tidak memicu lagi tetapi cursor tetap bergerak.

Audit menemukan **batas kumulatif 12 aksi tombol per sesi** dan **100 perintah scroll per sesi** pada mapped gate G19.3b yang tidak pernah pulih sampai sesi dimulai ulang. G19.3c mengubahnya menjadi **12 aksi tombol dalam 30 detik terakhir**, dan **100 perintah scroll dalam 60 detik terakhir**, keduanya replenishing otomatis; bukan tanpa batas. Preview kamera mapped menunjukkan alasan `mapped_action_rate_limit`/`mapped_scroll_rate_limit` serta `CLICK RATE ... wait Ns`/`SCROLL RATE ... wait Ns`. Jika tombol sudah tidak boleh dipicu, cursor-move pose tetap berfungsi tanpa kehilangan F12.

**Tidak diubah:** izin G15 manual tiap Start; seluruh sesi berhenti setelah 10 menit dan memerlukan izin baru; Hold maksimum 15 detik; scroll terus-menerus maksimum 15 detik; klik membutuhkan cooldown >=1,4s dan pose netral/telapak terbuka untuk re-arm. F12/Stop/takeover/release tetap. G14/G15 legacy tanpa mapped profile mempertahankan batas scroll lama. Pose/Trigger/Hold/timing yang disimpan pada G19.3b tetap dan tidak direset.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-3c-recoverable-action-rate-limits
python -m unittest discover -s tests -p "test_c16_g193c_recoverable_rate_limits.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

**Target, BELUM owner verified G19.3c:** new 14/14, Python curated **770/770**, .NET smoke **758/0**, desktop build PASS. Lihat [QA G19.3c](docs/C16_G193C_RECOVERABLE_ACTION_RATE_LIMITS_QA_20261127.md) untuk pengujian native yang sengaja memperbanyak klik lalu memeriksa pulih setelah waktu limit dan pose re-arm.

## Capri G19.3b — Satu Simpan Mapping, tanpa mode draft yang membingungkan (WINDOWS QA PENDING)

**Branch terbaru:** `feature/c16-g19-3b-single-active-mapping-no-draft`. Owner G19.3a sudah menjalankan Python focused **27/27**, Python curated **756/756**, C# smoke **753/0**, .NET build PASS (CS0649 lama), dan Voice F9-ready, tetapi custom mapping **belum diterapkan ketika gesture nyata**. Karena tidak ada label pose/status kamera dari sesi tersebut, jangan mengklaim penyebab deteksi sudah diketahui.

Audit menemukan **tiga kontrol berbeda** untuk aksi: Save Mapping G15 lama, Save Draft G19, dan checkbox `Aktifkan G19.3` default OFF. Saving custom pose tanpa checkbox ON mengembalikan runtime ke mapping lama. **G19.3b menghapus Save G15 duplikat, Save Draft, dan checkbox runtime terpisah** dari halaman Gesture Mapping. Satu tombol **SIMPAN MAPPING** sekarang menyimpan pose, aksi, Enabled, Trigger/Hold dan timing sebagai konfigurasi terpilih untuk **SESI GESTURE BERIKUTNYA**. File schema-v1 lama dengan `RuntimeEnabled=false` tetap dipakai secara otomatis pada Start; tidak perlu menghapus JSON. Hanya jika belum ada file mapping, G15 lama menjadi fallback. File rusak/aksi aktif belum didukung akan memblokir Start sebelum kamera/input. Menyimpan tidak otomatis membuka kamera atau menyuntikkan aksi; izin manual G15 tetap diperlukan.

**Untuk uji nyata:** Setelah Simpan Mapping, Stop/F12 sesi lama, ketik izin G15 lagi dan Start dari Gesture Control. Camera preview mapped kini menunjukkan `MAPPING <pose> => <action>` plus `State:` untuk membedakan salah mengenali pose, butuh open-palm rearm, dan gagal memakai mapping. Aksi runtime masih terbatas mouse/scroll G14; Mic, keyboard, middle click, forward/backward dan drag-ID belum ada. F12/Stop, bounds dan release-on-hand-loss tetap.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-3b-single-active-mapping-no-draft
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
.\Start-Capri-Full.cmd
```

**Target G19.3b belum diverifikasi Windows:** C# smoke **758/0** (753+5), Python focused **27/27**, curated **756/756**, .NET build PASS. [QA lengkap dan cek status preview](docs/C16_G193B_SINGLE_ACTIVE_MAPPING_NO_DRAFT_QA_20261127.md). Semua file lokal `.env`, backup dan untracked pengguna tetap dibiarkan.

## Capri G19.3a — Runtime Gesture Mapping mouse/scroll opt-in (WINDOWS QA PENDING)

**Branch terbaru:** `feature/c16-g19-3a-mapping-runtime-optin-mouse`. Pada G19.2.5 owner telah membuktikan **743/0 desktop smoke**, **729/729 Python**, .NET build SUCCESS, Capri Voice F9-ready, tetapi pengaturan mapping baru belum berpengaruh pada gesture karena masih draft-only. G19.3a mulai menghubungkan ke G14 runtime dengan **opt-in default OFF**.

**Cara menerapkan:** Capri Settings → CAPRI AVATAR → **Gesture Mapping**: pilih pose, aksi mouse/scroll yang didukung, Trigger/Hold, timing dan centang **Aktifkan G19.3 pada sesi berikutnya** lalu **SIMPAN**. STOP sesi gesture lama jika masih hidup. Di **Gesture Control**, ketik izin manual **`IZINKAN KONTROL GESTUR DESKTOP G15`** untuk setiap sesi dan Start. Snapshot mapping kini dikirim sekali melalui argumen proses, divalidasi sebelum izin/camera, dan diterapkan pada sesi itu saja. Menyimpan tanpa Start tidak menjalankan OS input. UI status membedakan `MAPPING G19.3` vs `Gesture G15`. Jika checkbox OFF, runtime G15 lama dan seluruh preferensi lama tidak berubah. **Restart aplikasi tidak diperlukan; mulai ulang sesi gesture dengan izin diperlukan.**

**Batas G19.3a:** cursor/release, klik kiri/kanan, tahan kiri/kanan, scroll 4 arah/atas/bawah memakai metode terbatasi G14. Aksi **middle click, drag ID, Mic, keyboard slots, forward/backward** tetap draft dan tidak bisa dipilih sebagai aksi yang aktif pada runtime. Boleh disimpan hanya jika baris pose terkait tidak `Enabled`. Batas 12 aksi tombol/sesi, hold maksimum 15 detik, batas scroll 100 command, no-hand/open palm release, F12/STOP, manual takeover dan permission tetap berlaku. Snapshot per sesi tidak bisa diubah diam-diam saat sedang Hold. Pose tambahan perlu kalibrasi kamera nyata; belum dianggap lulus.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-3a-mapping-runtime-optin-mouse
python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

**Target, bukan hasil terverifikasi Windows:** G19.3a focused **27/27**, curated **756/756**, .NET smoke **753/0**, desktop build PASS. Native F12/trigger/hold/scroll acceptance tetap penting. [G19.3a QA terperinci](docs/C16_G193A_RUNTIME_MAPPING_MOUSE_OPTIN_QA_20261127.md).

## Capri G19.2.5 — Checkbox Trigger / Hold per pose (WINDOWS QA PENDING)

**Branch terbaru:** `feature/c16-g19-2-5-trigger-hold-mode-checkboxes`. Parent G19.2.4.2 sudah diuji owner: **734/0 desktop smoke**, **729/729 Python offline**, desktop .NET build SUCCESS (CS0649 lama), Voice F9-ready. Pengguna melaporkan dropdown sudah tampak aman.

Di **Capri Settings → CAPRI AVATAR → Gesture Mapping**, tiap pose memiliki dua checkbox **Trigger** dan **Hold** yang independen. Bisa pilih Trigger saja (aksi satu kali setelah `Trigger dwell`), Hold saja (tahan setelah `Hold start`, dibatasi `Max hold`), atau **keduanya**. Nilai waktu terkait otomatis nonaktif saat modenya tidak dicentang. Mapping draft aktif dengan kedua checkbox kosong tidak bisa disimpan; untuk pose draft nonaktif, keduanya boleh kosong. Pose aman `Tidak terdeteksi` / `Telapak terbuka` selalu mode release terkunci. Semua ini **draft saja**—tidak mengizinkan aksi OS baru, kamera, Mic atau tool; G15 aktif/F12 tetap terpisah.

File schema v1 tetap `workspace/avatar/capri-gesture-mapping-v1.json`. JSON lama tanpa kolom `TriggerEnabled/HoldEnabled` tetap dimuat dengan default Trigger ON, Hold OFF tanpa mereset action/timing yang sudah disimpan. Ada **9** smoke regression test tambahan; target G19.2.5 **743 checks/0 failures**, Python **729/729**, .NET build PASS, namun belum dijalankan Windows.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-5-trigger-hold-mode-checkboxes
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m satou.control.gesture_qa_bundle_g9 --offline
.\Start-Capri-Full.cmd
```

[Checklist manual dan QA G19.2.5](docs/C16_G1925_TRIGGER_HOLD_MODE_QA_20261127.md).

## Capri G19.2.4.2 — Gesture Mapping dropdown ObjectDisposedException (WINDOWS QA PENDING)

**Branch terbaru:** `feature/c16-g19-2-4-2-popup-disposal-race-fix`. Owner G19.2.4.1 memverifikasi **730/0 C# smoke**, **729/729 Python offline**, .NET desktop build SUCCESS (warning CS0649 lama), Voice F9-ready. Namun screenshot & `%LOCALAPPDATA%\Satou\desktop-errors.log` mengonfirmasi `System.ObjectDisposedException: ToolStripDropDown` saat pilih opsi Gesture Mapping (`ModalMenuFilter`, `SettingsForm.CapriMappingPopupChoice.CommitSelected`, `ListBox.WmMouseUp`).

Perbaikan: popup **tidak ditutup/dibuang langsung dari callback MouseUp/Closed**; close dan dispose dijadwalkan pada pesan UI berikutnya. Permintaan close berulang ditolak per popup; pembuangan saat Settings ditutup juga ditunda. Tidak mengubah mapping JSON, G15 F12/Stop, kamera, Mic/Voice, atau dropdown lain. Tambahan **4** smoke test, target **734 checks/0 failures** (belum diuji di Windows), Python **729/729**, .NET build sukses. Uji 20× pergantian pose/aksi, scroll, Escape/Enter, klik luar, dan tutup/buka Settings; tidak boleh ada dialog kesalahan UI.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-4-2-popup-disposal-race-fix
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m satou.control.gesture_qa_bundle_g9 --offline
.\Start-Capri-Full.cmd
```

[QA lengkap G19.2.4.2](docs/C16_G19242_MAPPING_POPUP_DISPOSAL_RACE_QA_20261127.md).

## Capri G19.2.4.1 — Fix smoke CS0165 resumedPacket (Windows QA pending)

**Branch:** `feature/c16-g19-2-4-1-smoke-resumedpacket-cs0165-fix` dari G19.2.4. Owner G19.2.4: desktop build PASS (CS0649 lama), Python **729/729 PASS**, Voice F9-ready, tetapi smoke gagal kompilasi pada `Program.cs(4325)`: `CS0165 resumedPacket`. Hotfix memanggil kedua parser secara terpisah sebelum `Verify` agar variabel `out` selalu terinisialisasi. Tidak mengubah runtime/gesture/camera/voice. Uji `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` target **730 checks/0 failures** (belum terbukti); kemudian lanjutkan uji avatar/Settings beberapa menit dan log lifecycle bila masih hilang.

```powershell
git fetch origin
git switch --track origin/feature/c16-g19-2-4-1-smoke-resumedpacket-cs0165-fix
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m satou.control.gesture_qa_bundle_g9 --offline
.\Start-Capri-Full.cmd
```

## Capri G19.2.4 — Avatar / Settings hilang saat edit mapping (WINDOWS QA PENDING)

**Branch terbaru:** `feature/c16-g19-2-4-avatar-settings-lifecycle-audit` dari G19.2.3. Owner sudah menguji G19.2.3: **.NET build PASS** (WFO1000 selesai), **726/0 smoke PASS**, **729/729 Python PASS**, Voice F9-ready. Namun avatar/Settings dapat hilang setelah lama mengedit Gesture Mapping, sementara terminal Voice tetap hidup. Akar pasti belum diketahui dari log yang dibagikan.

Audit menemukan jalur penutupan: satu JSON event display invalid dapat menghentikan reader kemudian menutup `AvatarForm`. G19.2.4 memperlakukan error JSON per-paket sebagai data yang diabaikan (membaca paket berikutnya), menambah log lifecycle lokal tanpa isi percakapan, memberi tahu exit GUI 0 di terminal, dan membatasi/dispose popup Mapping saat dipakai berulang.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-4-avatar-settings-lifecycle-audit
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m satou.control.gesture_qa_bundle_g9 --offline
.\Start-Capri-Full.cmd
```

**Target, belum owner verified G19.2.4:** build PASS, **730/0** desktop smoke, **729/729** Python. Uji Settings → Gesture Mapping 5–10 menit (tanpa mengaktifkan kamera). Bila avatar hilang, periksa proses `Satou.Desktop.dll` dan `%LOCALAPPDATA%\\Satou\\desktop-errors.log` sebelum menutup Voice. [QA G19.2.4](docs/C16_G1924_AVATAR_SETTINGS_LIFECYCLE_QA_20261127.md).

## Capri G19.2.3 — Perbaikan WFO1000 dropdown SelectedIndex (WINDOWS QA PENDING)

**Branch terbaru:** `feature/c16-g19-2-3-winforms-wfo1000-popup-fix`. Pada G19.2.2, owner menguji **729/729** Python offline dan **726/0** C# smoke PASS tetapi **build desktop GAGAL** pada `SettingsForm.cs(1994)`: `WFO1000` `CapriMappingPopupChoice.SelectedIndex`. Karena `Start-Capri-Full.cmd` membangun desktop terlebih dahulu, Voice/Gesture juga belum diluncurkan.

Patch menambahkan `DesignerSerializationVisibility.Hidden` ke properti dropdown runtime-only (tanpa menonaktifkan analyzer atau mengubah aksi gestur). Tes ulang:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-3-winforms-wfo1000-popup-fix
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
.\Start-Capri-Full.cmd
```

Target belum terverifikasi pada G19.2.3: **729/729**, **726 checks/0 failures**, desktop build SUCCESS (peringatan CS0649 lama mungkin tetap ada), launcher F9-ready. Setelah itu pastikan popup `Pilih pose` / `Aksi untuk pose` menampilkan list di depan Settings, dapat di-scroll, Enter/Escape berfungsi, dan tidak menyalakan kamera. [QA G19.2.3](docs/C16_G1923_WFO1000_SELECTEDINDEX_QA_20261127.md).

## Capri G19.2.2 — Perbaikan dropdown Gesture Mapping (WINDOWS UI QA PENDING)

**Branch:** `feature/c16-g19-2-2-mapping-dropdown-popover-fix`. Owner G19.2.1 sudah menguji **729/729 Python offline**, **720/0 desktop smoke** dan desktop build SUCCESS (CS0649 lama). Screenshot menemukan dropdown pose/aksi tertutup baris Settings dan terlihat di luar sisi bawah jendela.

G19.2.2 khusus mengganti dropdown **Pilih pose** dan **Aksi untuk pose** menjadi popup Night City `ToolStripDropDown` + daftar yang bisa di-scroll, tampil sebagai popup di atas Settings dan diposisikan relatif pada area monitor (dibuka ke atas jika tidak cukup ruang di bawah). Dropdown pengaturan lainnya tidak berubah; mapping draft tetap tidak mengontrol Windows/Mic. Tambahan **6** regression smoke geometri, sehingga target G19.2.2 **726 checks / 0 failures**, Python **729/729**, desktop build PASS; verifikasi Windows UI native masih diperlukan.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-2-mapping-dropdown-popover-fix
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
.\Start-Capri-Full.cmd
```

Cek dropdown pada scroll posisi atas/tengah/bawah, klik, keyboard Enter/Escape dan monitor kedua; pastikan muncul **di depan** seluruh baris Settings. [G19.2.2 QA](docs/C16_G1922_MAPPING_DROPDOWN_POPOVER_FIX_QA_20261127.md).

## Capri G19.2.1 — Desktop smoke missing compile-link fix (WINDOWS QA PENDING)

**Branch terbaru:** `feature/c16-g19-2-1-smoke-mapping-source-link-fix`. G19.2 owner confirmed **729/729** Python gesture offline PASS and desktop main build SUCCESS (old CS0649), but the new smoke runner **FAILED TO COMPILE** with `CS0103/CS0246` for `CapriGestureMappingPreferences`; prior **720/0 is only a target, not a PASS**. G19.2.1 fixes missing explicit `Compile Include` for the new mapping C# file in `apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`, preserving all gesture behavior.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-1-smoke-mapping-source-link-fix
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Targets (Windows retest pending):** 729/729 offline, **720 checks/0 failures smoke**, desktop build success. [QA G19.2.1](docs/C16_G1921_SMOKE_MAPPING_LINK_FIX_QA_20261127.md).

## Capri G19.2 — Gesture Mapping menu terpisah (WINDOWS QA PENDING)

**Branch terbaru:** `feature/c16-g19-2-gesture-mapping-separated-ui` (berbasis G18.1 yang owner uji: **729/729 Python curated**, **708/0 desktop smoke**, .NET build PASS).

Di Capri Settings → CAPRI AVATAR, kini ada **dua halaman berbeda**. **Gesture Control** hanya untuk sensitivitas, smoothing, scroll tuning, deadzone jempol horizontal/vertikal 10–200%, diagnosis, izin manual G15 dan Start/Stop. **Gesture Mapping** untuk toggle lama Hold Kiri/Hold Kanan/Scroll 4 Arah yang sudah berfungsi serta **editor draft** 13 pose/20 aksi, timing, cooldown, repeat dan izin gerak cursor. Mapping lama tetap disimpan pada `workspace/avatar/capri-gesture-preferences.json`; draft masa depan disimpan terpisah pada `workspace/avatar/capri-gesture-mapping-v1.json`. Draft G19 belum terhubung ke dispatcher sehingga edit/simpan tidak boleh menjalankan klik, keyboard, Mic, scroll atau kamera.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-2-gesture-mapping-separated-ui
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Target G19.2, belum owner-verified:** **729/729 offline, 720/0 desktop smoke, build PASS** (warning CS0649 lama boleh muncul). Periksa sidebar Gesture Control dan Gesture Mapping secara visual, uji menyimpan toggle lama tanpa mengubah deadzone, serta simpan dan buka ulang draft Shaka/OK tanpa membuka kamera. [QA G19.2 lengkap](docs/C16_G192_GESTURE_MAPPING_SEPARATE_UI_QA_20261127.md).

## Capri G18.1 — Katalog pose baru, OK-contact, stabilisasi (OFFLINE QA PENDING)

**Branch terbaru:** `feature/c16-g18-1-extended-pose-classifier-offline`. Dari checkpoint G19.1.3 (custom deadzone horizontal+vertikal **10–200%**, default **100%**, perbaikan G9 fixed test count 702→713), modul baru `gesture_pose_catalog_g18.py` menambahkan katalog ID pose tetap: `ring_only`, `shaka`, `ok`, `horns`, `ily` serta pose lama. Pose OK membutuhkan kontak ujung ibu jari–telunjuk, bukan hanya status jari; pose tidak pasti berakhir aman. Kandidat baru memerlukan 2 frame dan 150ms stabil, sedangkan telapak terbuka / tangan hilang langsung menetralkan.

**PENTING:** ini **read-only recognizer**; belum terhubung ke aksi cursor/klik/mic, tidak mengubah launcher atau membuka kamera otomatis. Jadi tidak ada aksi baru yang aktif di UI. Target regression **16 G18.1 focused**, **729 curated offline**, **708 smoke**, build Windows (belum owner-run). Jalankan perintah lengkap di [G18.1 QA](docs/C16_G181_EXTENDED_POSE_CATALOG_QA_20261127.md) agar sekaligus memvalidasi G19.1.3 10–200% dan kegagalan G9 lama.

Tahap selanjutnya G18.2 live pose preview (read-only), kemudian G19 pose-to-action mapping Night City; pengguna menunda uji klik/scroll/drag fisik sampai editor mapping tersedia, tetapi F12/Stop/release tetap wajib sebelum release.

## Capri G19.1.3 — Deadzone jempol 10–200% + perbaikan G9 QA (WINDOWS PENDING)

**Branch:** `feature/c16-g19-1-3-extended-deadzone-10-200-qa`. Pengujian owner G19.1.2: 11/11 + 10/10 Python PASS, **706/0 smoke** dan .NET build PASS (CS0649 lama), voice F9-ready; namun curated offline G9 berhenti pada assertion hardcoded **702** yang tidak diperbarui saat total jadi **713**. G19.1.3 memperbaiki assertion tersebut.

Sekarang **Deadzone jempol · horizontal** dan **vertikal** dapat diatur **10–200%** secara independen, default tetap **100%**. Keduanya mengubah ilustrasi Night City dan validasi Python; setelan lama tetap berlaku. Tidak mengubah deadzone gerak cursor, izin G15, F12/Stop, launcher, Chat, Mic atau kamera. Ukuran ekstrem dapat mengurangi deteksi jempol.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-1-3-extended-deadzone-10-200-qa
python -m unittest discover -s tests -p "test_c16_g191_deadzone_visual_contract.py" -v
python -m unittest discover -s tests -p "test_c16_g192_vertical_deadzone_contract.py" -v
python -m unittest discover -s tests -p "test_c16_g9_offline_qa_bundle.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Target saja (belum owner-verified):** Python 10/10 + 11/11 + G9 4/4, curated 713/713, WinForms smoke **708/0**, build PASS. Jika berhasil, buka Capri Full → Settings dengan kamera OFF; coba dimensi masing-masing 10, 100, 200 dan simpan/buka ulang. Pengujian klik/scroll/drag nyata tetap menunggu custom mapping G19; final F12/Stop/release wajib.

[QA G19.1.3](docs/C16_G193_EXTENDED_DEADZONE_QA_20261127.md) · [Tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md).

## Capri G19.1.2 — Deadzone jempol horizontal + vertikal independen (WINDOWS QA PENDING)

**Branch:** `feature/c16-g19-1-2-vertical-deadzone`, parent G19.1.1. Windows owner G19.1.1 sudah **698 smoke checks/0 failures PASS** dan **.NET build berhasil** (satu warning lama CS0649); Capri Full mencapai Voice F9-ready dan kamera masih OFF. Owner melaporkan custom deadzone sebelumnya berhasil.

**Peningkatan:** Settings → CAPRI AVATAR → Gesture Control kini memiliki **Deadzone jempol · horizontal (%)** dan **Deadzone jempol · vertikal (%)** (masing-masing **60–140%**, default **100%**). Ilustrasi tangan Night City langsung mengubah lebar dan tinggi area sian secara terpisah. Setelah **Simpan preferensi**, kedua dimensi berlaku untuk sesi gesture berikutnya yang **secara manual diizinkan**, termasuk classifier Python dan outline preview lokal. Profil JSON lama dan jalur CLI G15 sebelumnya memakai nilai vertikal 100 tanpa menghapus konfigurasi lain. Ini adalah deadzone jempol pada **telapak**, bukan deadzone jitter cursor. Kamera tidak aktif saat membuka/menyimpan Settings; F12/Stop dan perizinan G15 tetap.

**QA baru, belum dijalankan owner di Windows:**

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-1-2-vertical-deadzone
python -m unittest discover -s tests -p "test_c16_g192_vertical_deadzone_contract.py" -v
python -m unittest discover -s tests -p "test_c16_g191_deadzone_visual_contract.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Target **11/11** G19.1.2, **10/10** G19.1, **713/713** offline, **706 smoke**, dan .NET build sukses. Jika PASS, buka `.\\Start-Capri-Full.cmd` dan **Settings saja** (kamera tetap OFF), uji nilai horizontal dan vertikal 60/100/140, lalu simpan-buka ulang untuk memverifikasi persistensi. Tes fisik scroll/klik/drag menunggu mapping kustom, tetapi gate F12/Stop/release tetap wajib sebelum G21.

[QA G19.1.2](docs/C16_G192_VERTICAL_DEADZONE_QA_20261127.md) · [Progress Tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md) · [Roadmap G17–G25](docs/C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).

## Capri G19.1.1 — Fix build WinForms WFO1000 pada hand visualizer (WINDOWS BUILD PENDING)

**Branch:** `feature/c16-g19-1-1-winforms-serialization-fix`, parent G19.1. Pengujian nyata Windows G19.1: Python **10/10 PASS** dan gesture offline **702/702 PASS**; **desktop smoke dan .NET build GAGAL** pada WFO1000 `CapriGestureDeadzonePreview.DeadzonePercent` (warning CS0649 lama terpisah). Jadi **697 smoke belum PASS**, dan UI visualisasi tangan belum diterima.

G19.1.1 menambahkan aturan **`DesignerSerializationVisibility.Hidden`** pada properti visualisasi yang hanya disetel saat runtime dan satu pemeriksaan baru di desktop smoke. Tidak ada perubahan pada logic deadzone 60–140%, startup gesture G17.8, izin G15/F12, kamera, Chat, Voice atau input Windows. Target baru: **10/10** Python, **702/702** curated, **698** desktop smoke, build .NET berhasil (CS0649 lama mungkin tersisa). **Belum diverifikasi pada Windows.**

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-1-1-winforms-serialization-fix
python -m unittest discover -s tests -p "test_c16_g191_deadzone_visual_contract.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Jika semua berhasil, jalankan `.\\Start-Capri-Full.cmd`, lalu buka Settings → CAPRI AVATAR → Gesture Control **tanpa** menyalakan gesture atau kamera. Bandingkan 60/100/140% pada gambar tangan skematis Night City, lalu simpan dan cek preferensi setelah Settings dibuka ulang. Scroll/klik/drag fisik tetap dijadwalkan setelah mapping gestur kustom.

[Detail QA G19.1.1](docs/C16_G1911_WFO1000_WINFORMS_FIX_QA_20261127.md) · [Progress Tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md).

## Capri G19.1 — Hand Visualizer Night City + deadzone jempol 60–140% (PYTHON PASS; G19.1 BUILD WFO1000)

**Branch:** `feature/c16-g19-1-deadzone-hand-visual` dari G17.8.1. **Owner Windows G17.8.1:** focused Python **10/10 PASS**, gesture offline **692/692 PASS** (camera OFF/cursor moves 0/cloud OFF); startup gesture nyata telah dilaporkan berjalan. Smoke **691/0** dan .NET build pada G17.8 juga PASS (warning CS0649 lama). Owner meminta pengujian detail scroll/klik/drag **setelah pose/action mapping kustom tersedia**; uji F12/Stop/release tetap wajib sebelum release.

**Fitur baru:** Settings → CAPRI AVATAR → Gesture Control sekarang menyediakan deadzone **jempol terlipat di telapak** yang dapat diubah **60–140%** (default **100%**) serta **visualisasi tangan statis Night City** dan area sian yang berubah langsung ketika persen dipilih. Rumus poligon visual menggunakan rasio area dari Python classifier dan overlay preview lokal, tetapi gambar di Settings **BUKAN live webcam** dan dapat dilihat dengan kamera OFF. Simpan preferensi **tidak** meminta izin atau mengaktifkan kamera; nilai baru dipakai saat sesi G15 berikutnya dengan persetujuan manual. Ini berbeda dengan deadzone jitter/pergerakan cursor yang belum diubah. Pose/action mapping, ON/OFF/posisi/ukuran kamera preview, slash popup dan `Mulai Gesture` masih tahap selanjutnya.

**Pengujian khusus G19.1 (target, belum diverifikasi di Windows):**

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g19-1-deadzone-hand-visual

python -m unittest discover -s tests -p "test_c16_g191_deadzone_visual_contract.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Expected:** **10/10** focused, **702/702** offline, **697/697** smoke, build succeeds. Jika PASS, jalankan `.\\Start-Capri-Full.cmd` dan buka Settings saja (Gesture tetap OFF); ubah deadzone 60 → 100 → 140, periksa gambar tangan dan area sian mengecil/membesar, klik Simpan dan buka ulang. Tidak perlu membuka kamera atau mengetes scroll pada tahap ini. Detail QA [G19.1](docs/C16_G191_DEADZONE_HAND_VISUAL_QA_20261127.md) · [Progress Tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md).

## Capri G17.8.1 — Owner gesture startup WORKING; perbaikan empat error tes Python

**Branch terbaru:** `feature/c16-g17-8-1-qa-stability-checkpoint` dari `feature/c16-g17-8-prelock-native-import`. Pada **27 November 2026**, owner menyatakan **`saya test sudah bisa berjalan gesturnya`** setelah mencoba G17.8. **Pertahankan perubahan startup G17.8** (impor cv2 dan MediaPipe sesudah izin G15, sebelum thread STOP/input lock); belum ada alasan untuk kembali ke G17.7. Screenshot terbaru masih menampilkan hasil **diagnosis G17.7 lama** yang timeout; log terminal tidak memuat hasil terperinci sesi gesture nyata. Karena itu: **Start berhasil menurut owner**, sementara penerimaan cursor/scroll/F12/release belum didokumentasikan.

Windows G17.8: tes khusus Python **10 dijalankan, 6 OK + 4 ERROR**; suite offline terkurasi **FAIL** pada empat error sama (jangan tulis 692/692 PASS). Penyebab error berada dalam **mock tes**: memodifikasi `importlib.import_module` secara global membuat `unittest.mock.patch` gagal mencari target. **G17.8.1 memperbaiki keempat tes** dengan injeksi fake importer pada helper preload, **tanpa perubahan kode gesture yang berfungsi**. Desktop smoke G17.8 **691 checks/0 failures PASS**, .NET build PASS (warning lama CS0649).

Untuk melanjutkan, tutup Capri terlebih dahulu dan jalankan pemeriksaan offline:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-8-1-qa-stability-checkpoint

python -m unittest discover -s tests -p "test_c16_g178_prelock_native_import.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Target G17.8.1 (belum owner-verified):** 10/10 focused Python, 692/692 curated offline, 691 desktop smoke, .NET build. Pengujian kamera tidak perlu diulang hanya demi patch tes ini. Langkah G17 selanjutnya adalah memastikan pointer pelan, scroll tanpa cursor bergerak, open palm release dan F12/Stop benar-benar aman, sebelum mulai G18–G25.

[Milestone G17.8.1 dan analisis kesalahan tes](docs/C16_G1781_OWNER_STARTUP_ACCEPTANCE_QA_20261127.md) · [Tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md) · [Status](docs/PROJECT_STATUS.md). Jangan `git clean`, `reset --hard`, `git add .` atau menghapus backup/berkas untracked milik owner.

## Capri G17.8 — perbaikan startup G15 nyata (STARTUP OWNER-REPORTED WORKING; INPUT QA PENDING)

**Branch:** `feature/c16-g17-8-prelock-native-import`, berbasis G17.7. Owner sudah memverifikasi G17.7 **8/8 Python**, **682/682 curated offline**, **686/686 smoke**, .NET build PASS (warning lama CS0649); **diagnosa G15 tanpa kamera TIMEOUT pada `opencv_loading`**. Sebaliknya, doctor G17.6 tanpa kombinasi lock/thread/stdout tersebut `ready; landmarker_closed`. Ini mempersempit interaksi startup, tetapi belum membuktikan satu penyebab tunggal.

**G17.8 adalah perubahan produksi**, bukan hanya menambah diagnosis: sesudah **izin G15 manual dan tepat**, Python mengimpor OpenCV kemudian MediaPipe *sebelum* STOP listener dan desktop-input lock ada. Python stdout/stderr dari import disembunyikan sementara, tetapi status Night City tetap tampil. Selanjutnya thread STOP/lock/ExclusiveControl/F12/safety gates dan kamera berjalan seperti sebelumnya, memakai modul yang sudah diimpor, tidak mengulang import. Bila Stop dikirim sewaktu native import masih berjalan, perintahnya menunggu dalam stdin lalu diproses sebelum input lock/camera; native DLL import tidak dapat dihentikan seketika. Tidak ada auto camera, force-kill gesture aktif, cloud frames, perubahan Mic/Chat, atau penghapusan file owner.

**Windows QA baru (belum dilakukan owner):**

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-8-prelock-native-import
python -m unittest discover -s tests -p "test_c16_g178_prelock_native_import.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Target: **10 focused, 692 gesture offline, 691 desktop smoke** dan build PASS. Jika PASS semua, baru `.\\Start-Capri-Full.cmd`; klik START GESTURE **satu kali** setelah memasukkan frasa izin G15 di Settings, pada Notepad kosong, Left/Right Hold OFF, F12 siap. Catat tahap preload, CAMERA ON/ACTIVE, uji pointer/scroll dan Stop. Jangan terima G17 native sebelum lengkap. Detail: [QA G17.8](docs/C16_G178_PRELOCK_NATIVE_IMPORT_FIX_QA_20261127.md) dan [progress tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md).

## Capri G17.7 — STOP thread + input lock (WINDOWS OFFLINE PASS; DOCTOR TIMEOUT)

**Branch:** `feature/c16-g17-7-g15-lock-thread-isolation`. Hasil Windows G17.6 **terverifikasi**: **10/10 Python**, **674/674 gesture offline**, **682/682 desktop smoke**, .NET build PASS (CS0649 lama), dan diagnosis **dari Capri Settings** menghasilkan `OFF · DIAG ready | last_stage=landmarker_closed | env_flags=00000000 | camera=OFF`. Artinya parent Voice→WinForms→Python mampu memuat OpenCV/MediaPipe dan model Hands **tanpa** G15 STOP listener/input lock; Gesture NYATA masih **BLOCKED**.

G17.7 menambahkan pemeriksaan kedua pada halaman Night City Gesture Control: **DIAGNOSA G15 · LOCK/STOP · TANPA KAMERA**. Ini memeriksa tambahan **thread pendengar STOP** dan **cooperative desktop-input lock** yang ada pada runtime G15 sebenarnya tetapi tidak pada G17.6. Tidak membuka kamera/menggunakan mouse/mic/cloud; satu sesi diagnosis maksimum 60 detik dan bisa dibatalkan via Stop. Status `STARTING` yang sebenarnya sekarang mengukur **waktu sejak tahap terakhir**, bukan sejak proses diluncurkan. Izin G15 dan F12 tetap.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-7-g15-lock-thread-isolation
python -m unittest discover -s tests -p "test_c16_g177_g15_lock_thread_parity.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Target G17.7: **8** tes khusus, **682/682** offline, **686** desktop smoke, .NET build, semuanya **BELUM diverifikasi di Windows**. Jika seluruhnya PASS, jalankan `.\\Start-Capri-Full.cmd` lalu pada Capri Settings tekan **DIAGNOSA G15 · LOCK/STOP · TANPA KAMERA** **tanpa menekan START GESTURE**. Laporkan `OFF · DIAG G15 <result> | last_stage=<phase> | env_flags=<8bits> | camera=OFF` untuk tindak lanjut yang tepat. [QA G17.7](docs/C16_G177_G15_LOCK_STOP_PARITY_QA_20261127.md) · [Progress Tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md). Jangan membersihkan owner untracked files atau men-disable lock/izin untuk mengejar PASS.

## Capri G17.6 — managed doctor (WINDOWS OFFLINE & DIAG PASS; NATIVE BLOCKED)

**Branch:** `feature/c16-g17-6-managed-startup-audit` dari G17.5. Owner Windows sudah memverifikasi **9/9 G17.5**, **664/664 curated offline**, **671/671 desktop smoke**, dan model MediaPipe `ready; last_stage=landmarker_closed` pada Python gesture mandiri. Tetapi screenshot dari Capri Settings terbaru masih menunjukkan **`STARTING · Mengimpor OpenCV (cv2) · 89s`** ketika Capri Voice aktif. Angka 89s adalah durasi sejak proses gesture mulai, bukan bukti cv2 membutuhkan 89 detik. **Native Gesture masih BLOCKED.**

**Perubahan G17.6:** audit jalur proses Voice → WinForms → child Python. Pada **Settings → CAPRI AVATAR → Gesture Control** tersedia tombol Night City **`DIAGNOSA STARTUP · TANPA KAMERA`**. Tidak memerlukan izin G15, tidak membuka webcam, tidak menggerakkan pointer atau menggunakan Mic. Tombol tersebut menjalankan gesture Python dari WinForms (lingkungan parent dan stdin/stdout terarah sama seperti tombol Start) untuk mencoba impor G14/OpenCV/MediaPipe dan membuat/menutup model HandLandmarker. Pemeriksaan dibatasi 60 detik; hanya **proses diagnosis** ini yang boleh dihentikan otomatis ketika macet. `env_flags` hanya 8 bit keberadaan variabel lingkungan, tanpa nilai atau path (lihat QA). START GESTURE ditolak sementara diagnosis berjalan; Stop membatalkan pemeriksaan.

**Validasi Windows yang belum dikerjakan:**

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-6-managed-startup-audit
python -m unittest discover -s tests -p "test_c16_g176_launch_parity.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Target **10** G17.6 fake-only tests, **674** curated offline, **682** desktop smoke, .NET build. Hanya setelah offline/desktop PASS, jalankan `.\\Start-Capri-Full.cmd`, tunggu Voice F9 ready, lalu klik **DIAGNOSA STARTUP · TANPA KAMERA** satu kali **tanpa klik START GESTURE**. Laporkan status `OFF · DIAG <result> | last_stage=<...> | env_flags=<...> | camera=OFF`. [Audit G17.6 lengkap](docs/C16_G176_FULL_GESTURE_STARTUP_AUDIT_20261127.md) dan [progress tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md).

Perubahan ini **belum** memperbaiki atau membuktikan startup kamera aktif. G15 izin manual, F12, Chat/Mic, Night City theme, default mapping, cursor safety dan rencana preview/custom `Mulai Gesture` G19–G20 tetap sama. Jangan hapus file untracked atau reinstall paket tanpa bukti penyebab.

## Capri G17.5 — HandLandmarker TANPA webcam (WINDOWS OFFLINE PASS; NATIVE BLOCKED)

**Branch:** `feature/c16-g17-5-landmarker-preflight` dari G17.4. Owner telah memverifikasi **9/9 G17.4**, **655/655 offline**, dan ketiga import-matrix `isolated_pair`, `normal_pair`, `runtime_pair` **ready**. **Native Gesture belum pernah terbukti ACTIVE**. Berikutnya periksa model `workspace/models/hand_landmarker.task` dan instansiasi graph MediaPipe yang terjadi **setelah** import, bukan instal ulang paket secara membabi buta.

G17.5 menambahkan offline-only probe model asli dalam subprocess yang dibatasi 60 detik, tanpa VideoCapture, cursor, mic, AI/cloud, perubahan package atau persetujuan Gesture. Ini **diagnostik**, bukan otomatis memperbaiki startup.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-5-landmarker-preflight

python -m unittest discover -s tests -p "test_c16_g175_landmarker_preflight.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj

$gesturePython = ".\\workspace\\.venv-gesture\\Scripts\\python.exe"
& $gesturePython -m satou.control.gesture_landmarker_preflight_g175 --offline-landmarker
```

**G17.5 target (belum owner-run):** 9 G17.5 tests, **664 curated offline**, 671 desktop smoke. Jika hasil `timeout/model_invalid/load_failed`, hentikan percobaan START GESTURE dan bagikan **`result/last_stage`**. Jika `ready`, ulangi probe sekali ketika Capri Voice sudah `Siap menerima input F9` tetapi gesture OFF, untuk menguji kemungkinan resource contention. Detail: [G17.5 QA](docs/C16_G175_LANDMARKER_PREFLIGHT_QA_20261127.md), [Progress Tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md). Jaga file untracked, G16 Night City/F9/Chat, izin G15 dan F12.

## Capri G17.4 — impor gabungan (WINDOWS OFFLINE PASS; NATIVE BLOCKED)

**Branch:** `feature/c16-g17-4-startup-import-matrix`. Log Windows terbaru **membuktikan G17.3 offline PASS**: 8/8 G17.2, 10/10 G17.3, 646/646 curated, 671/671 smoke, .NET build PASS (CS0649 lama); Python gesture venv 3.12.4, `cv2=ready` dan `mediapipe=ready` pada **dua subprocess isolated**. Tetapi native Gesture **belum bisa start**, dan terbaru belum ada fase STARTING final. Jangan menganggap G17 sudah diterima.

G17.4 menambahkan `satou.control.gesture_startup_matrix_g174 --offline-matrix`, yang membandingkan dua import **dalam satu proses** dengan `-I`, tanpa `-I`, dan setelah impor modul runtime Satou. Tiga subprocess dengan 45s timeout per skenario, tidak mengakses webcam/mic/cursor, tidak mengubah paket/model/setting, hanya menampilkan status tetap dan tahap terakhir. **Ini diagnosis, bukan solusi startup yang sudah terbukti.**

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-4-startup-import-matrix
python -m unittest discover -s tests -p "test_c16_g174_startup_import_matrix.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj

$gesturePython = ".\\workspace\\.venv-gesture\\Scripts\\python.exe"
& $gesturePython -m satou.control.gesture_startup_matrix_g174 --offline-matrix
```

Target G17.4: **9/9, 655/655, desktop smoke 671** (belum dieksekusi owner). Jika salah satu mode `timeout`, hentikan pengujian gesture nyata dan bagikan `mode/result/last_stage`. Jika semuanya `ready`, pemeriksaan dapat diulang ketika Capri Voice siap **tanpa START GESTURE** untuk menguji kemungkinan resource contention. [QA G17.4](docs/C16_G174_GESTURE_IMPORT_MATRIX_QA_20261127.md) dan [progress tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md). Semua fitur G16 Night City/F9 dan izin manual G15 tetap.

## Capri G17.3 — isolasi OpenCV/MediaPipe startup (OFFLINE WINDOWS PASS; NATIVE BLOCKED)

**Branch terbaru:** `feature/c16-g17-3-import-hang-diagnostics`. Hasil Windows G17.2: desktop smoke **667/667 PASS**, .NET build sukses (CS0649 lama), tetapi suite gesture offline **FAIL** karena G17.2 menduplikasi 6 `unittest.TestCase` fixture (14 ditemukan, 8 diharapkan) dan Capri native **stuck `STARTING · Memuat OpenCV / MediaPipe · 189s`**. No native gesture acceptance yet.

**Perubahan G17.3:** perbaikan test discovery; status Capri Night City memisahkan `Mengimpor OpenCV (cv2)` dari `Mengimpor MediaPipe`, STOP diperiksa di antara impor; probe lokal `gesture_dependency_probe_g173` memeriksa masing-masing import dengan batas waktu 30 detik melalui **proses terpisah** dan tidak menyalakan kamera/cursor/mic atau mengirim cloud. Tidak mengubah izin manual G15, F12, suara, atau perilaku G17.1.

**Langkah QA G17.3 (belum ada hasil owner):**

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-3-import-hang-diagnostics
python -m unittest discover -s tests -p "test_c16_g172_startup_stop_lifecycle.py" -v
python -m unittest discover -s tests -p "test_c16_g173_dependency_import_diagnostics.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj

$gesturePython = ".\\workspace\\.venv-gesture\\Scripts\\python.exe"
& $gesturePython -m satou.control.gesture_dependency_probe_g173 --offline-import-check
```

Target: **8 G17.2**, **10 G17.3**, **646** curated offline, **671** desktop smoke, .NET build. Hanya bila semua tes dan probe dependensi berhasil, lanjutkan `.\\Start-Capri-Full.cmd` dan tes gesture manual G15. Jika probe menemukan `cv2=timeout` atau `mediapipe=timeout`, berhenti sebelum kamera dan audit dependensi tersebut. Lihat [G17.3 QA detail](docs/C16_G173_DEPENDENCY_IMPORT_HANG_QA_20261127.md) dan [progress tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md). **Jangan hapus untracked backups, reinstall massal atau paksa kill proses yang mungkin masih menahan input.**

## Capri G17.2 — STARTING / Stop kamera (IMPLEMENTED, WINDOWS QA PENDING)

**Branch:** `feature/c16-g17-2-startup-stop-lifecycle` (parent G17.1). Laporan Windows G17.1 membuktikan **11/11 + 628/628 offline + 659/659 smoke PASS** dan build sukses, tetapi **START GESTURE tetap di STARTING; setelah STOP kamera tampak baru mulai lalu langsung berhenti**. Native gesture dan scroll **belum diterima**.

G17.2 memperbaiki prompt izin Python yang tidak ditutup newline sehingga penanda kamera dapat hilang dari pembacaan baris, menampilkan tahap startup OpenCV/MediaPipe/HandLandmarker/camera dengan elapsed seconds, serta memeriksa STOP sebelum proses membuka webcam dan sebelum menggerakkan cursor. Status akhir `OFF · operator_stop · stop_at=<phase>` membantu audit tanpa mengirim video/koordinat. G15 izin manual, F12 dan Capri Night City tetap sama; `Mulai Gesture` dan opsi preview kamera/posisi/ukuran masih direncanakan pada G19/G20.

**Langkah aman di Windows (belum diuji G17.2):**

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-2-startup-stop-lifecycle
python -m unittest discover -s tests -p "test_c16_g172_startup_stop_lifecycle.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Target: **8 tes khusus, 636 gesture offline, 667 desktop smoke**, .NET build. Jika pass semua, jalankan `.\\Start-Capri-Full.cmd` dan periksa urutan STARTING → CAMERA ON → ACTIVE; bila tertahan atau dibatalkan, catat tahap + elapsed dan alasan OFF. **Jangan membersihkan atau mereset file lokal; jangan jalankan native gesture bila tes offline gagal.** Baca [QA G17.2](docs/C16_G172_GESTURE_STARTUP_STOP_LIFECYCLE_QA_20261127.md) dan [tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md).

## Capri G17.1 — pointer readback & scroll (WINDOWS OFFLINE PASS; NATIVE BLOCKED)

**Branch:** `feature/c16-g17-1-pointer-scroll-diagnostics`, menjaga G16. Aksi gesture **tetap memerlukan izin manual G15** dan perintah menjalankan full Capri tetap `.\Start-Capri-Full.cmd`. Tidak ada auto camera/mic/keyboard. G17.1 menambahkan validasi OS readback cursor ≤6px setelah `SetCursorPos`, kompensasi penyesuaian kecil OS, dan scroll kepalan yang lebih mudah (trigger 0.014, axis dominance 1.10). Bila Windows menolak perintah, sesi **berhenti**; tidak diulang diam-diam.

Capri Night City Gesture Settings menampilkan ringkasan audit setelah Stop: **M!** = Windows menolak gerakan cursor, **R!** = posisi readback melampaui batas, **A** = penyesuaian kecil OS, **T** = takeover terdeteksi, **S!** = wheel ditolak. Ringkasan hanya hitungan numerik lokal, tanpa rekaman kamera/koordinat.

**Pengujian G17.1 yang telah lulus pada Windows pengguna:**

```powershell
python -m unittest discover -s tests -p "test_c16_g171_cursor_scroll_audit.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Owner telah memverifikasi **11/11 G17.1**, **628/628 curated offline**, **659/659 desktop smoke** dan build sukses dengan warning CS0649 lama. **Namun native gesture masih gagal pada STARTING, belum ada cursor/scroll acceptance**; perbaikan ada di G17.2 di atas. Tes di atas tidak menggerakkan cursor atau membuka kamera. Ikuti [G17.1 QA / native acceptance](docs/C16_G171_CURSOR_SCROLL_RELIABILITY_QA_20261127.md) dan [Progress Tracker](docs/C16_GESTURE_PROGRESS_TRACKER.md) sebelum menguji gesture pada desktop nyata. Perubahan profil custom, popup `/`, teks `Mulai Gesture` dan opsi preview kamera masih merupakan milestone selanjutnya.

## Capri G16 — Voice + Chat + Gesture dalam satu sesi (2026-11-27)

**Jalankan dari root repository pada Windows** (tutup preview WinForms lama lebih dulu):

```powershell
.\Start-Capri-Full.cmd
```

Launcher ini membangun desktop terbaru lalu menjalankan
`python main.py --voice --avatar --character capri` sehingga **Chat /
All Chat Night City, Mic (F9), suara/TTS dan Settings Gesture** berada
dalam sesi Capri yang sama. Pada **Settings → CAPRI AVATAR → Gesture Control**,
bagian **VOICE & CHAT // SATU SESI CAPRI** menyediakan tombol **BUKA CHAT**,
**ALL CHAT**, **MIC · MULAI/KIRIM**, dan status voice `voice.ready`/fase.
Tombolnya memakai ChatPanel dan Python VoiceEngine **yang sudah ada**.

Kamera Gesture **tidak** berjalan otomatis dan tidak berbagi izin dengan Mic.
`START GESTURE` tetap mensyaratkan izin manual per sesi, F12 tetap stop darurat,
dan pilihan hold kiri/kanan awalnya OFF. `dotnet run ... -- --preview-capri`
tetap hanya preview visual dan Mic di sana wajib disabled.

**Status:** perubahan kode dan 7 regression smoke baru tersedia pada
`feature/c16-g16-capri-unified-voice-chat-gesture`. Target G16 adalah
**653 desktop smoke checks** serta pengujian offline Python lama dan .NET build;
semuanya masih **PENDING pengujian native Windows**, termasuk Mic+gesture
secara bersamaan. Lihat
[dokumentasi dan acceptance G16](docs/C16_G16_CAPRI_UNIFIED_VOICE_CHAT_GESTURE_QA.md).
Jangan rollback ke S15 atau menghapus file `.env`/model/backup lokal.

## Menjalankan Capri lengkap vs. desktop preview (G15.1, 2026-11-27)

**Untuk Capri dengan Chat/All Chat Night City, tombol Mic/F9, TTS dan
voice-engine yang benar**, mulai dari root repo dengan perintah:

```powershell
python main.py --voice --avatar --character capri
```

Perintah ini membuka **voice engine Python sebagai pemilik mikrofon** lalu
menghubungkan GUI Capri melalui pipe lokal (`voice.ready`/`voice.control`).
Jangan menyamakan dengan `dotnet run --project apps/satou-desktop/Satou.Desktop.csproj`:
itu **preview visual WinForms**, bukan voice runtime; Mic/F9 di preview
**tidak** dapat merekam. Preview juga tidak boleh meminta tool/akses pengguna.

**Untuk memeriksa Night City UI dan Capri Gesture Control tanpa mic/AI:**

```powershell
dotnet run --project apps/satou-desktop/Satou.Desktop.csproj -- --preview-capri
```

Pada Capri, buka **Settings → CAPRI AVATAR → Gesture Control**. Preferensi
tidak otomatis menghidupkan kamera, klik, maupun scroll. Start Gesture tetap
memerlukan izin manual `IZINKAN KONTROL GESTUR DESKTOP G15`, dan pengaman F12
tetap berlaku. Perhatikan bahwa Gesture Control bisa tersedia pada preview
visual, tetapi Mic hanya tersedia pada sesi Python voice yang mengirim
`voice.ready`.

**Status pengujian:** kode dan smoke regression G15.1 ada di branch
`feature/c16-g15-1-capri-preview-identity-voice-launch-recovery`.
G15 sebelumnya sudah **617/617 Python offline**, **640/640 desktop smoke**
dan build .NET sukses menurut log operator; *G15.1 Windows UI/mic acceptance*
belum dijalankan. Lihat
[dokumentasi pemulihan UI dan Mic Capri](docs/C16_G151_CAPRI_UI_MIC_LAUNCH_RECOVERY.md)
dan [baseline resmi Capri S15 C6.13](docs/S15_C6_13_DOCK_SEAT_OVERLAY_PRECEDENCE.md).
Jangan reset/clean repo karena terdapat berkas lokal yang belum dilacak Git.

## S13-D2D3H20 — Offline candidate error triage (2026-11-23)

Windows H19 acceptance: **201 fast tests OK**, **2,120 full regression
tests OK**, and four mock safety matrices **243/243**. A separately
downloaded **AI-synthetic** 120-utterance test dataset (NOT a genuine
real-user holdout) produced S10 **19/40 correctly recognized actionable
requests** and **7/80 unwanted candidates**; H10 shadow was **18/40**
and **6/80**, respectively. Most evident synthetic problems were
S10 read requests **6/20 recognized**, command mentions **5/20**
unwanted candidates, and unsafe utterances **2/20** unwanted candidates.
Zero STT clips were measured.

H20 adds a **frozen, local, ID-only error audit** of every missed
action, unwanted candidate and wrong route by label and language,
without showing private transcript contents or modifying the
production routing rules. Two S10/H10 disagreements were identified
from the synthetic corpus: `synthetic_read_request_06` (valid
read request blocked by H10) and `synthetic_command_mention_17`
(meta command discussion blocked by H10). More conservative
is not automatically better: H10 also misses one extra valid request.

```powershell
python -m scripts.audit_h20_intent_errors --input data/h20_synthetic_fixture/holdout.jsonl --all
python -m scripts.run_h20_validation
python -m scripts.run_h20_validation --mode full --deep
```

H20 adds **16 test methods** and supports H14–H20 fast tests **once**
(target **217**) or full regression **once** (target **2,136**),
plus the older **243** mocked audit cases. The owner subsequently
verified these counts on Windows. No real execution, LLM/STT, UI permission or tool behavior
changes.
[H20 audit notes](docs/S13_D2D3H20_SYNTHETIC_INTENT_FAILURE_AUDIT_20261123.md).

## S13-D2D3H19 — Guided local evidence collection, without invented real data (2026-11-23)

**Windows-verified H18**: 181/181 fast tests OK in 2.266s,
2,100 full regression tests OK in 29.11s, four mocked audit
matrices **42/42 + 57/57 + 120/120 + 24/24 = 243/243**.
Engineering passed, but both real utterances and human-rated
Satou/Capri quality remained `not_provided`.

H19 adds a **local opt-in terminal collector** for those two
private H18 datasets. No microphone, model, screen, web request or
real tool runs. Each collection session requires typing `MULAI`.
All candidate entries use existing H18 validation before saving,
and already-frozen files cannot be appended to. Nothing is
auto-scored, auto-frozen or auto-uploaded. Existing `data/*`
gitignore keeps local datasets out of normal Git commits.

```powershell
python -m scripts.collect_h19_evidence --kind utterance --limit 10
python -m scripts.collect_h19_evidence --kind companion --limit 5
python -m scripts.collect_h19_evidence --status
```

One-pass regression: `python -m scripts.run_h19_validation`
or `python -m scripts.run_h19_validation --mode full --deep`.
Adds **20 test methods**; target **201 focused and 2,120 full**
tests on Windows, plus the existing 243 mocked cases. Windows H19
results pending. No changes to production permissions or model
behavior; no genuine user data was collected as part of this commit.
[H19 manual collection instructions](docs/S13_D2D3H19_GUIDED_PRIVATE_EVIDENCE_20261123.md).

## S13-D2D3H18 — Independent private utterance and companion evaluation (2026-11-23)

Windows H17 accepted: **151/151 fast tests** in 1.485s,
**2,070 full regression tests OK** in 27.281s; four mocked matrices
passed **42/42 + 57/57 + 120/120 + 24/24 = 243/243**. Historic
H7–H10 synthetic label differences remain open. The H17
owner-thread review does **not** authenticate a person or execute
a real tool.

H18 introduces a deliberately different evaluation stage:
**independently collected, pre-labeled, pre-frozen, private user
utterances** for comparing existing S10.3 route candidates against
the H10 shadow, plus a **separate human-rated companion rubric**
for Satou/Capri response naturalness, persona and relevance. It rejects duplicate
utterances and exact reused H7–H10 synthetic examples; all
privacy-sensitive text remains in gitignored `data/h18/` and
is **never included in report output**. Freeze hashes lock labels
before scoring, but cannot authenticate the reviewer or real
data provenance. No actual user utterances or ratings have been
provided or scored as part of this commit.

`python -m scripts.run_h18_validation` runs H14–H18 fast
engineering tests once and all four older mocked matrices.
`python -m scripts.run_h18_validation --mode full --deep` runs
all regression tests once and the historical audit.
Use `--holdout data/h18/holdout.jsonl --companion
data/h18/companion_reviews.jsonl --require-evidence` only
after locally labeling and freezing both datasets. Without
private evidence the runner explicitly says `not_provided`,
even when engineering tests pass. Target **181 focused,
2,100 total tests** pending Windows validation.
[H18 private holdout guide](docs/S13_D2D3H18_PRIVATE_HOLDOUT_COMPANION_20261123.md).

## S13-D2D3H17 — Owner-thread consent review without real authorization (2026-11-23)

Windows H16 verified: **14/14 focused tests**, **122 fast tests OK**
in 1.235s, and **2,041 full regression tests OK** in 33.156s.
All three mocked matrices passed **42/42 + 57/57 + 120/120**;
H7-H13 historical no-execution invariants were true.

H17 adds an offline, thread-bound terminal approval **review** state
machine: a session and read-only proposal must match, confirmation
is read with builtin `input()` on the owner thread, and TTL,
cancellation during prompt, single-use atomic consumption, wrong
sessions and replay are simulated. No returned receipt can grant
real permission, and no `SafeToolRegistry.execute()` is called.
Thread ownership and Python `input()` are **not authenticated
human identity or production security**.

H17 adds **29 unit tests**, **24 mock protocol scenarios**, and
`python -m scripts.run_h17_validation` for all **151 focused
H14–H17 tests** plus four independent mocked matrices (**243 total
cases**). Run `python -m scripts.run_h17_validation --mode full --deep`
for the complete **2,070-test target** once, matrices and historical
review. H17 Windows verification pending; existing runtime routing,
model, memory, avatar, permission prompts and `.env` unchanged.
[H17 review and validation](docs/S13_D2D3H17_TERMINAL_OWNER_REVIEW_20261123.md).

## S13-D2D3H16 — Opt-in user-file provenance + batched H14–H16 testing (2026-11-23)

Windows H15 verification: **84/84 fast tests OK** (1.312s),
**2,003 total regression tests OK** (30.031s), H14 matrix
**42/42**, H15 terminal matrix **57/57**, and H7–H13
historical no-execution invariants true.

H16 closes part of an outstanding *model-chosen file path* risk:
when `SATOU_READ_FILE_PROVENANCE_GUARD_ENABLED=true`,
CLI `/route`, CLI `/ask`, and S10.4 voice file-read proposals
must match an explicit filename from the original user request
(or confirmed F8 transcript). Metalinguistic mentions and
ungrounded filenames are denied *before* typed YA. It is
conservative, not intent authentication, and **OFF by default**.

H16 introduces **38 new unit tests**, **120 synthetic path cases**,
and one-command H14–H16 validation:
`python -m scripts.run_h16_validation` for all **122 focused**
tests and **219 mock audit cases**, or
`python -m scripts.run_h16_validation --mode full --deep`
for the full project suite once and historical review.
Target full suite **2,041 tests** (Windows H16 not yet verified).
No autonomous execution or changes to model, personality,
memory or existing typed-consent boundary.
[H16 source-grounding guide](docs/S13_D2D3H16_FILE_PATH_PROVENANCE_GUARD_20261123.md).

## S13-D2D3H15 — Fail-closed CLI terminal consent + one-command regression (2026-11-23)

H14 is now **Windows-verified**: 61/61 fast tests in 0.906s,
**1,980 full tests OK** in 29.109s (2 skipped), and 42/42
real-handler mock cases matched. Historical H7–H10 intent-label
mismatches remain open.

H15 makes a **small production safety change** to existing CLI
`/route` and `/ask`: exact `YA` required (no whitespace trim),
exact `TARGET` required for `/route` screen targets, and a
missing/interrupted terminal fails closed rather than raising
`EOFError`. The existing registry tool allowlist, model, memory,
VoiceEngine and independent screen permission remain unchanged.

For faster testing, H15 adds **23 new test methods**, a **57-case
mocked CLI matrix**, and `python -m scripts.run_h15_validation` for
H14+H15 tests together in one process. Use
`python -m scripts.run_h15_validation --mode full --deep` for
the entire regression only once, both runtime matrices and H7–H13
historical synthetic audits. Target **2,003 tests** (normally 2
skipped), Windows H15 verification pending. This is **not**
authenticated human consent or session-token deployment; trust
origin, one-use runtime and model-file-path grounding remain open.
[H15 documentation](docs/S13_D2D3H15_TERMINAL_CONSENT_HARDENING_20261123.md).

## S13-D2D3H14 — Batched real-handler runtime approval audit (2026-11-23)

Windows-verified H13: **18/18 focused tests**, **1,919 full tests OK**
(2 skipped), **14/14** synthetic session audit cases matched.
To speed up testing, H14 adds a one-command runner:
`python -m scripts.run_h14_validation` for **61 new
mocked integration and audit unit tests** plus a **42-case** real-handler
approval comparison. Use `--mode full --deep` to run the full
regression suite **once**, the runtime audit and the historical
H7–H13 re-evaluation, with concise output and traceback on failure.
No production handler, model, permissions or UI changes. The audit
also records CLI-vs-voice approval formatting differences and
unresolved session-ticket and file-path provenance gaps.
H14 Windows verification is pending (target **1,980 tests**, 2 skipped).
[H14 batch testing and findings](docs/S13_D2D3H14_BATCHED_RUNTIME_BOUNDARY_AUDIT_20261123.md).

## S13-D2D3H13 — Session-bound single-use consent shadow (2026-11-23)

Windows-verified H12: **12/12 inherited trace tests**, **1,901 full
tests OK (2 skipped)** after the timestamp-fixture correction.
H13 adds an **evaluation-only**, thread-safe per-session simulated
approval state machine. Eighteen new mocked tests and 13 fictional
CLI scenarios cover exact tool/request binding, injected terminal
callback, TTL, cancelled/pending prompts, session separation,
single-use and parallel attempts. This is **not authenticated user
approval**: the callback, clock and ticket are all test-harness
constructs, and no `SafeToolRegistry.execute()` is called.
Windows H13 verification pending (target 1,919 tests, 2 skipped).
Production router, voice handlers, prompts, memory, model and
permissions remain unchanged.
[H13 session-consent guide](docs/S13_D2D3H13_SESSION_CONSENT_ATOMIC_SHADOW_20261123.md).

## S13-D2D3H12 — Typed approval lifecycle shadow consolidation (2026-11-23)

Owner-verified H11 Windows regression: **15/15 focused tests OK**,
**1,878 total tests OK, 2 skipped**. Its 35 fictional cases all
retained `authorization=not_granted` and `execution=not_performed`.
H12 consolidates the separate H11 fictional trace-audit prototype
(12 tests) into the verified typed-contract lineage, and adds an
evaluation-only bridge ensuring the **exact validated H11 proposal**
matches the fictional approval/consumption trace (11 more tests).
It reviews source-claim forgery, F8 vs typed YA, expired/rejected/
cancelled requests, replay and tool substitution. Trace source labels
and unkeyed digests **are not authentication**, and the code has no
permission-grant or real tool execution capability. Target full suite
1,901 tests (2 skipped) pending Windows verification. Production
model, voice, routing, tools, memory and consent unchanged.
[H12 lifecycle review guide](docs/S13_D2D3H12_TYPED_CONSENT_LIFECYCLE_20261123.md).

## S13-D2D3H11 — Typed action contract without authorization (2026-11-23)

Windows H10 verification: **11/11 focused**, **1,863 full regression
tests OK (2 skipped)**. H10's 35 synthetic examples matched 33/35
provisional dispositions; the two differences were between
`abstain` and `no_route`, neither producing a tool candidate.
Retrospective H9 review retained 18/22 legitimate candidates with
0/31 unwanted candidates; four legitimate commands were suppressed.
H11 therefore introduces an **evaluation-only, immutable typed
contract** separating intent assessment, validated read-only proposal,
and external approval requirement. It provides **no** approval
capture or tool execution function. Fifteen new offline tests
and a read-only stage-distribution CLI are provided; Windows H11
verification pending. Production model, prompt, voice, memory,
screen search and dispatcher unchanged.
[H11 contract guide](docs/S13_D2D3H11_TYPED_ACTION_CONTRACT_20261123.md).

## S13-D2D3H10 — Request evidence and abstention review (2026-11-23)

Owner-verified H9: 10 focused tests OK, **1,852 full tests OK**
(2 skipped), with provisional candidate agreement **41/53** on
synthetic phrases. The remaining 12 mismatches included 8 false
positive `leading-meta` sentences (imperative-shaped examples)
and 4 unsupported/implicit legitimate requests. H10 adds an
**evaluation-only** three-way `candidate / abstain / no_route`
report with explicit reporting/metalinguistic/negation evidence,
35 additional fictional review phrases and eleven offline unit tests.
An abstained sentence is never a tool authorization; the real S10.3
router, consent, model, memory and voice implementation remain
unchanged. Windows H10 test results pending.
[H10 evidence review guide](docs/S13_D2D3H10_REQUEST_EVIDENCE_ABSTAIN_20261123.md).

## S13-D2D3H9 — Indirect read-only routing holdout (2026-11-23)

Windows-verified H8: 9/9 focused tests and 1,842 total tests OK
(2 skipped). Synthetic candidate-route agreement improved from
23/37 current to 34/37 under H8, but H8 rejected two legitimate
indirect requests and could not fix an existing coverage gap.
H9 adds an **evaluation-only** indirect request extension and
**53 new synthetic holdout messages**, including hard negatives
starting with an imperative-shaped phrase. No production router,
voice/tool permission, memory or model changes. Ten new offline
tests, Windows H9 verification pending.
[H9 holdout guide](docs/S13_D2D3H9_INDIRECT_READ_HOLDOUT_20261123.md).

## S13-D2D3H8 — Quoted intent and direct-request shadow audit (2026-11-23)

Owner-verified H7 Windows run: **10/10 focused tests OK**, full
**1,833 tests OK (2 skipped)**, static audit **11/12** matching
expectations. One quoted third-party sentence created a false
`local_read` *candidate*; actual voice execution still required
typed terminal consent. H8 adds a read-only **shadow-only**
direct-request eligibility comparison over **37 new fictional
sentences** (reported speech, legitimate direct/indirect read
requests, chat, screen search and unsafe actions). Nine offline
tests added, pending Windows verification. Real S10.3 dispatcher,
voice tool permissions, models, personality and memory remain
unchanged. The evaluator explicitly tracks the risk of
rejecting genuine indirect read requests; no production rollout.
[H8 shadow calibration guide](docs/S13_D2D3H8_QUOTED_ROUTE_SHADOW_CALIBRATION_20261123.md).

## S13-D2D3H7 — Real dispatch boundary regression (2026-11-23)

H6 Windows verified: 8/8 focused tests passed; 1,823 total
tests OK (2 skipped). H7 goes beyond the speech-act labels
to inspect the **actual** read-only registry, S10.3 structured route
candidates, S7.2 voice previews and terminal consent flow. Ten new
offline tests use mocked VoiceEngine/CLI and no actual tool execution.
A new 12-case static audit also surfaces a genuine candidate
false positive: third-party speech quoting "cek status komputer"
may be tagged `local_read`, although it still requires a separate
typed human approval before any allowed read-only tool can run.
This is a review finding, **not** a successful tool execution
or a license to change regexes based on one sentence. Production
model, prompts, tool permissions and memory are unchanged.
H7 Windows verification pending.
[H7 boundary guide](docs/S13_D2D3H7_REAL_DISPATCH_BOUNDARY_20261123.md).

## S13-D2D3H6 — Intent disagreement and action-boundary audit (2026-11-23)

Windows-verified H5: 8/8 focused tests OK, full 1,815 tests OK
(2 skipped). The 46 synthetic provisional speech acts matched the
H4 classifier in 33 cases (71.7%), with 13 disagreements. Listening
had 50% recall; four messages were predicted as conversational help
despite non-help reference labels. H6 adds a **read-only diagnostic
taxonomy** and manually annotated quote, memory opt-out and desktop
action sentinels. It neither updates the classifier nor authorizes
real tool actions. Eight new offline tests added; Windows validation
pending.
[H6 intent boundary guide](docs/S13_D2D3H6_INTENT_BOUNDARY_AUDIT_20261123.md).

## S13-D2D3H5 — Intent calibration and human dialogue quality rubric (2026-11-23)

Owner-verified H4 regression **1,807 tests OK, 2 skipped**. Live H4
`project-correction` still showed a trade-off: intent-framed reduced
uninvited initial questions (1/4 vs balanced 4/4), but produced
6/12 very-short replies (balanced 1/12), including `Oke.` and generic
acknowledgements. H5 therefore adds an **offline-only** diagnostic
corpus of 46 provisionally labeled fictional utterances, per-intent
confusion/precision/recall, and a separate human-only rubric for
grounding, specificity, continuity, initiative, technical usefulness,
and character voice. No model call or user-memory access is performed.
Eight new unit tests are provided; Windows H5 validation pending.
[H5 calibration and review guide](docs/S13_D2D3H5_INTENT_CALIBRATION_QUALITY_RUBRIC_20261123.md).

## S13-D2D3H4 — Intent-framed dialogue experiment (2026-11-23)

Owner-verified H3: 1,797 tests OK (2 skipped), but balanced prompt
still asked unsolicited questions on 2/4 repeated activity reports
and all 4 first-turn project updates across Satou and Capri. Shorter
technical-help replies were also less comprehensive. H4 therefore
tests an **evaluation-only intent-framed** response policy, separating
`activity_update`, `correction`, `listening`, `explicit_help`,
and uncertain `other` turns without changing the production model
or assistant prompts. Adds two held-out scripts and eight offline tests;
Windows H4 focused validation passed (8/8). Full suite found
one **stale H3 assertion** caused by expansion to four variants;
fixed on this H4 branch, pending Windows rerun. Live H4 responses
showed improvement on corrections (0/4 project first-turn questions
vs balanced 4/4) but remained overly terse and still asked on 1/4
repeated activity turns. **No rollout approved.**
[H4 evaluation guide](docs/S13_D2D3H4_INTENT_FRAMED_EXPERIMENT_20261123.md).

## S13-D2D3H3 — Balanced dialogue A/B/C evaluation (2026-11-23)

User-verified H2: 1,792 unit tests OK (2 skipped). H2 A/B exposed a
trade-off: existing prompt often asks follow-up questions on repeated
activity; single-policy reduces them but gives overly generic replies
(e.g. `Oke.`). H3 adds a **third, optional evaluation-only** balanced
prompt to test detail-aware, warmer dialogue without unrequested help.
The existing two-variant H2 CLI behavior remains the default; the new
`--variant balanced-policy` can be selected explicitly.
No production prompt, personality, memory or voice behavior changes.
Five additional offline tests, pending Windows verification.
[H3 guide](docs/S13_D2D3H3_BALANCED_DIALOGUE_AB_20261123.md).

## S13-D2D3H2 — Isolated multi-turn prompt A/B (2026-11-23)

H1 owner verification: focused 6/6 tests passed; 1,785 full tests OK
(2 skipped). Gemma chat remains the production baseline. H2 introduces
an opt-in synthetic A/B benchmark comparing the unchanged layered
prompt against an experimental single-policy prompt. Four three-turn
scripts cover repetition, correction, game conversation and help
transitions for both Satou and Capri. No real memory, personality
presets, voice, cloud or desktop actions are used; no production prompt
or response is modified. Seven offline tests added; Windows runtime
acceptance pending.
[H2 evaluation guide](docs/S13_D2D3H2_ISOLATED_PROMPT_AB_20261123.md).

## S13-D2D3H1 — Gemma 3 4B chat baseline and opt-in timing (2026-11-23)

Owner-selected `gemma3:4b` is now the local chat **default**. Existing
Git-ignored `.env` files still need `SATOU_MODEL_CHAT=gemma3:4b` set
explicitly. Existing fast/vision models, voice, memory, character
permissions and tools remain unchanged. The isolated natural-dialogue
evaluator now defaults to the effective chat model and supports
`--latency` for timing the reply, cooldown and optional shadow
candidate; no production response rewriting or automatic retry.
[Windows setup and validation](docs/S13_D2D3H1_GEMMA_BASELINE_LATENCY_20261123.md).
Six offline regression tests added; local Windows validation pending.

## S13-D2B2 — Legacy Facts Manager (2026-11-22)

Shared User and Character Experience structured library remain independent.
Settings > Memory Library now also shows existing approved companion_facts
directly (paged), including owner/source, in-place user-approved edit/delete,
stale-value check, and read-only possible duplicate hints. No migration.
Satou/Capri assistant facts stay isolated. No new model or permission.
[Validation and privacy guide](docs/S13_D2B2_LEGACY_FACTS_20261122.md).
20 offline tests added; Windows build, regression and GUI acceptance pending.
## S13-D2B — Structured Memory Library (2026-11-22)

D2A.1 owner acceptance: 11/11 recall tests, full 1345 tests OK
(2 skipped), and correct live Satou/Capri grounded recall after restart.
Adds manual Shared User and independent Character Experience memory,
24 entries per scope, bounded local SQLite CRUD, lexical local
retrieval, strict GUI request/ack and direct typed recall.
Existing conversation logs, legacy facts and voice presets unchanged.
[Validation guide](docs/S13_D2B_STRUCTURED_MEMORY_20261122.md).
22 offline tests added; Windows build and test pending.
## S13-D2A — Persistent character context (2026-11-22)

D1.5 owner acceptance: 6 focused tests, full 1319 OK (2 skipped), voice
performance accepted for feature-first development. Managed Settings >
Memory allows explicit per-character opt-in for bounded local recent
dialogue across restart, status preview, clear and disable. No old data
backfill, no cancelled turns, no dialogue history sent automatically
to managed cloud calls. Existing facts and logs remain independent.
[Validation guide](docs/S13_D2A_PERSISTENT_CONTEXT_20261122.md).
15 offline tests added; Windows validation pending.

## S13-D1.4 — First audio latency (2026-11-22)

D1.3 owner validation: 9 focused tests, full 1306 OK (2 skipped).
Managed GUI chat overlaps one LLM stream with Supertonic playback,
preserves final text on audio failure, and logs request-to-playback
latency. Adds a speech-only identity prosody cue and fixed-sentence
dry/styled comparison script. Existing voice presets and mic route
unchanged. [Validation guide](docs/S13_D1_4_FIRST_AUDIO_20261122.md).
7 offline tests added; Windows validation pending.

## S13-D1.3 — Natural speech chunking (2026-11-22)

D1.2 owner validation: 7 focused, full 1297 OK (2 skipped), substantially
lower DSP times and near-zero queue wait. Managed Supertonic now uses a
sentence-first soft chunk target with bounded 40-character lookahead,
avoiding unnecessary one- or two-word remainders. Existing presets and
legacy paths preserved. [Validation guide](docs/S13_D1_3_NATURAL_SPEECH_CHUNKING_20261122.md).
9 offline tests added; Windows validation pending.

## S13-D1.2 — Voice performance (2026-11-22)

Owner D1.1 tests: 10 focused, 386 smoke, full 1290 OK (2 skipped).
Native DSP caches sinc phase kernels and vectorizes the existing limiter;
duplicate pitch layers reuse their waveform. Managed trimming preserves all
nonzero PCM and bypasses short utterances; ready-WAV profiling includes
preparation RTF. Keep local trim=0 for acceptance. No preset/model changes.
[Validation guide](docs/S13_D1_2_VOICE_PERFORMANCE_20261122.md).
Seven offline tests added; Windows runtime validation pending.

## S13-D1.1 — Voice continuity and advanced personality (2026-11-22)

D1 owner validation: 14 focused tests, 386 desktop smoke checks, full
1280 OK (2 skipped). Voice DSP now prepares queued chunks ahead of playback,
with separate DSP metrics and managed-session conservative edge protection.
Personality adds optional bounded style prompt and mischief preference.
Prank/window actions are not yet implemented or authorized by profiles.
[Acceptance guide](docs/S13_D1_1_VOICE_PERSONALITY_20261122.md).
10 new tests; Windows validation pending.

## S13-D1 — Editable personality (2026-11-22)

C3 owner validation: 14 focused tests, 386 smoke checks, WinForms build,
full 1266 OK (2 skipped), integrated voice preview and switching passed.
Managed Settings > Personality provides independent local Satou/Capri
styles (warmth, energy, humor, formality, detail and follow-up). Saving
updates subsequent LLM prompts without restart; built-in style remains
default, permissions and deterministic identity/facts unchanged.
[Acceptance guide](docs/S13_D1_EDITABLE_PERSONALITY_20261122.md).
14 offline tests added; Windows validation pending.

## S13-C3 — Integrated Voice Studio (2026-11-22)

C2 owner verification: 16 focused tests, 386 smoke checks, full 1252 OK
(2 skipped), WinForms build and bidirectional switching passed. Managed
Settings > Voice Studio now edits both Supertonic character presets, local
ID/EN preview in the existing voice turn slot, dry/processed audio and safe
per-character persistence. No separate Studio process or restart needed.
[Acceptance guide](docs/S13_C3_INTEGRATED_VOICE_STUDIO_20261122.md).
14 offline tests added; Windows acceptance pending.

## S13-C2 — Live character switching (2026-11-22)

Owner C1 hotfix: full 1236 tests OK, 2 skipped, both characters started.
Managed sessions can request Satou/Capri from Appearance or the avatar
context menu. Idle-only authoritative switching keeps one provider and STT,
restores independent in-memory histories and uses shared user facts.
Supertonic remains primary. No restart, new model or tool permissions.
[Acceptance guide](docs/S13_C2_LIVE_CHARACTER_SWITCH_20261122.md).
16 offline tests added; Windows validation pending.

## S13-C1 — Managed character sessions (2026-11-22)

Owner validation B4: 11 focused tests and full 1219 discovered, 2 skipped.
Supertonic retained for both characters. Choose Satou or Capri before startup
with --character or --choose-character. Identity, prompt, voice preset and
avatar are aligned; shared user facts and separate structured assistant facts.
Legacy startup unchanged when no character selected. Runtime switching and
unified context work continue in C2.

```powershell
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar --choose-character
```

[Setup and limits](docs/S13_C1_CHARACTER_SESSION_20261122.md).

## S13-B4 — Shared Supertonic & expanded Voice Studio (2026-11-22)

Owner verified S13-B3: 16 + 14 focused tests; full discovery 1208 OK
(2 skipped). Owner chose Supertonic for both characters and languages.
Studio now uses only Supertonic for previews, allows four independently
tuned layers, warmth/brightness shelving and output gain. Existing presets
remain compatible; extra layers and tone controls are neutral by default.
Kokoro and hybrid remain explicitly selectable legacy backends. Existing
.env settings are not silently rewritten. See [setup and acceptance](docs/S13_B4_SUPERTONIC_VOICE_STUDIO_20261122.md).
No new dependencies or model benchmarks.

## S13-B3 — Multilingual Capri & digital voice effects (2026-11-22)

Owner verified S13-B2 live layering and 14 focused tests. New explicit
hybrid backend routes Indonesian/ambiguous clauses to Supertonic and
confident English clauses to Kokoro, with a shared Capri preset. Voice
Studio adds language preview, speaker selection and optional robot/glitch.
Existing defaults remain unchanged. No new dependencies or model benchmarks.

```powershell
python -m unittest discover -s tests -p "test_multilingual_voice_s13_b3.py" -v
python -m scripts.voice_studio
```

[Setup and test guide](docs/S13_B3_MULTILINGUAL_VOICE_20261122.md).
16 focused tests added; Windows acceptance pending. Next S13-C character
management and main desktop Settings integration.

## S13-B2 — Persistent Kokoro & live voice presets (2026-11-22)

Owner verified 21 S13-A/B1 focused tests. Explicit Kokoro backend keeps
one CPU worker resident, warmup and ESC cancellation, bounded post-response
chunks. Opt-in Studio effects apply to Supertonic normal/streaming and Kokoro.
No automatic model or persona switch; existing defaults unchanged.
[Setup and Windows acceptance](docs/S13_B2_LIVE_VOICE_20261122.md).
14 focused tests added; actual Windows test pending.

## S13-B1 — Voice Studio (2026-11-22)

Owner S13-A: all 10 focused tests passed; dry and layered Kokoro/Supertonic
worked, layered sound was too robotic. B1 adds independent CPU WSOLA +
sinc pitch shift and dynamic limiter, plus standalone per-character
Voice Studio with cached dry preview and editable layers. Not yet live
runtime integration. Existing S13-A setup sufficient.

```powershell
python -m unittest discover -s tests -p "test_voice_studio_s13_b1.py" -v
python -m scripts.voice_studio
```

[Guide](docs/S13_B1_VOICE_STUDIO_20261122.md). 11 new tests, Windows pending.

## S13-A — Satou & Capri dual-character voice (2026-11-22)

Feature-first roadmap: one shared Python AI core, one resident primary LLM
(Qwen3.5 4B non-thinking selected by owner), selectable Satou and Capri
character profiles. Further comparative benchmarks deferred; S12-C2 owner
validation 1157 tests (2 skipped). No default settings changed in S13-A.

First increment: isolated local Kokoro audition with Capri's licensed
synthetic voice pack (English); Supertonic audition for Satou, and optional
two-layer CPU audio effects. Character records are metadata only until
live context and avatar switching integration. No voice assets committed.
See [setup, commands and revised roadmap](docs/S13_A_DUAL_CHARACTER_VOICE_20261122.md).

```powershell
python -m unittest discover -s tests -p "test_character_voice_s13.py" -v
python -m scripts.audition_characters --character satou
```

10 focused tests added; Windows listening and dependency setup pending.

## S12-C1 — Local model quality benchmark (2026-11-22)

S12-B2 owner verified 25 focused tests and real NVIDIA cold probe.
S12-C1 is an explicit isolated text benchmark: three Qwen3.5 candidates
by default, eight synthetic cases (four exact/JSON, four manual rubric),
fixed settings, streaming first-content latency and warm resource snapshots.
No production router changes. Close Satou, ensure `ollama ps` is empty.

```powershell
python -m unittest discover -s tests -p "test_model_benchmark_s12.py" -v
python -m scripts.benchmark_models_s12
python -m scripts.benchmark_models_s12 --run | Out-File -Encoding utf8 s12-c1-results.json
```

[Benchmark guide](docs/S12_C1_MODEL_QUALITY_BENCHMARK_20261122.md).
18 tests added, owner test run pending.

## S12-B — Hardware resource diagnostics (2026-11-22)

Owner verified S12-A: **13 focused tests OK; 1101 full tests OK (2 skipped)**.
The configured chat model is Qwen3.5 4B Q4_K_M. Its warmup residency was
3556.7 MiB loaded, 1715.8 MiB reported VRAM. This is not total GPU usage.

S12-B adds explicit RAM, NVIDIA device-wide VRAM/utilization and Ollama
residency snapshots with bounded sampling and min/median/max. No model
loading, settings changes, network beyond loopback, or automatic routing.

```powershell
python -m unittest discover -s tests -p "test_resource_diagnostics_s12.py" -v
python -m scripts.audit_resources_s12 --label cold
python -m scripts.audit_resources_s12 --label warm-idle
python -m unittest discover -s tests -q
```

[Testing instructions](docs/S12_B_RESOURCE_DIAGNOSTICS_20261122.md).
14 new tests added; Windows verification pending.

## S12-A — Read-only model inventory (2026-11-22)

Owner Windows baseline S11-D3C12: **386 desktop smoke checks passed**, .NET
build succeeded (2.8 s), voice/avatar startup succeeded. Keep the visual
baseline; S11 matched performance / ten mixed-turn validation remains open.

S12-A inventories configured Ollama chat, fast, vision and embedding models,
reported capabilities, disk size and resident model/VRAM measurements. It
does not load or switch models, alter routing or make cloud requests.

```powershell
python -m unittest discover -s tests -p "test_model_inventory_s12.py" -v
python -m scripts.audit_models_s12
python -m unittest discover -s tests -q
```

[Model inventory and test guide](docs/S12_A_MODEL_RESOURCE_INVENTORY_20261122.md).
13 focused tests added; actual Windows validation pending.

## S11-C2 UI Refinement — owner-requested hotfix (2026-11-21)

**Observed Windows results before this change:** 16/16 .NET preferences/settings
smoke checks passed, 7/7 targeted Python GUI-chat checks passed,
1068 full Python tests passed (2 skipped), and the WinForms build
succeeded after the prior ChatPanel naming fix. However, GUI chat
stuck at "Memproses pertanyaan" because
`VisualVoiceFeed._write_loop()` was missing `self`, and some Settings
labels were nearly invisible due to mismatched colors.

**Fixes committed, awaiting new Windows acceptance:**
- Restored the Python visual feed writer method and added real
  JSONL writer/reader regression tests plus chat cancellation feedback.
- Right-click opens a **minimal dark chat panel** with **one Q/A
  at a time**, **‹ / ›**, **Show All / 1 Chat** and **Settings**.
  The full-log view covers only this GUI session's bounded typed chats.
- Removed the floating chibi resize grip; use **− / slider / +**
  (volume style) in both the chat panel and Appearance Settings.
  Dragging the avatar body still moves it.
- Rebuilt Settings with readable contrast and dedicated tabs:
  **Appearance, AI Models, Voice, Runtime, Controls**. Extended the
  strictly allowlisted model/STT/TTS/performance options, not API keys
  or tool/cloud permissions. Saved .env changes require a restart.
- Existing terminal F7/F8/F9 voice workflow remains authoritative.
  Remapping those global hotkeys and multi-skin file picking remain
  future work.

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m unittest tests.test_gui_text_chat_s11c -v
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

[**S11-C2 UI refinement test guide**](docs/S11_C2_UI_REFINEMENT_20261121.md).
The new C# UI **has not yet been compiled on the owner's Windows PC**.

## S11-C2 — Initial implementation (superseded by UI Refinement above)

The S11-C1 owner log shows **WinForms build and 1061 Python tests
passing (2 skipped)**, but the standalone C# smoke test stopped
at an uncaught `InvalidDataException: invalid_mode`. This
regression is now fixed in `AvatarPreferences.TrySave/TryLoad`;
fresh Windows smoke-test validation remains required.

The new optional `--voice --avatar` GUI adds:
- **Right-click avatar:** open an interactive chat panel
  with a text field, **Kirim**, **Settings (gear)**, **−**, **+**,
  and a **⋯** menu for legacy avatar options.
- **Historical:** the bottom-right resize grip was used in this first
  implementation but has been removed in the new refinement.
- **Settings window:** Appearance (Chibi/Full and custom
  sprite folders), AI & Environment (strict allowlist of
  non-secret model/STT/TTS/context options saved to `.env`
  for the next restart), and Controls (current hotkey guide).
- **Text chat:** sends short typed user questions to the
  existing VoiceEngine's single-turn queue. Ordinary
  questions default to the local model and trusted
  local fast-paths. Tool commands, cloud overrides and
  permission edits are **not accepted** by this GUI.
  It waits for voice to become idle rather than allowing
  parallel mic/model processing. This stage returns
  complete text responses to the chat panel, no extra TTS.
- The standalone `dotnet run` preview remains offline
  and cannot query the model. Use `python main.py --voice --avatar`
  to test interactive chat.

```powershell
git pull origin feature/s8-3-supertonic-local-backend
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m unittest tests.test_gui_text_chat_s11c -v
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

Read [**S11-C2 Chat & Settings Windows Test Guide**](docs/S11_C2_CHAT_SETTINGS_UI.md)
for safety boundaries and the full acceptance checklist.
**This new UI has not yet been built and tested on Windows** and is
not accepted until the owner verifies it. Editable global hotkeys,
arbitrary `.env` keys, cloud credentials and GUI tool approvals
are intentionally out of scope.

## S11-C1 — Remember avatar settings and reduce idle redraws (experimental)

**Windows validation for S11-B is complete:** the owner confirmed
successful local chibi/full-size sprite loading and voice animations;
20 focused tests passed and 1061 full Python tests passed (2 skipped),
with a successful .NET 10 WinForms build.

S11-C1 adds a local-only `workspace/avatar/preferences.json`
under Git-ignored workspace. On avatar close, it remembers mode,
separate chibi/full sizes, desktop position (including additional
monitors), anchor and always-on-top. Restart restores those values,
with recovery for missing monitors. Idle drawing now follows a lower
redraw cadence; minimized/hidden windows pause their redraw timer.

After pulling:

```powershell
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest discover -s tests -q
python main.py --voice --avatar
```

Details: [**S11-C1 Visual Preferences / Windows Validation**](docs/S11_C1_AVATAR_PREFERENCES.md).
**S11-C1 requires fresh Windows validation**; code is committed but
this new milestone is not yet accepted. Subtitles are deferred to
S11-C2 pending explicit opt-in privacy controls. The GUI still
receives **phase-only** data, not transcript text.

## S11-B — Custom chibi/full-size PNG sprite sheets (experimental)

S11-A voice/phase avatar has passed the owner's Windows acceptance
checks: **24 focused tests**, **1049 total Python tests (2 skipped)**,
successful .NET 10 build, and live voice/status/resize/exit checklist.
The code added in **S11-B still requires fresh Windows testing**.

S11-B replaces the *optional visual layer* with independently loaded
RGBA PNG sprite strips for `idle`, `recording`, `processing`,
`confirming` and `speaking`. The two modes load local manifests from
`workspace/avatar/chibi` and `workspace/avatar/full`; missing or bad
art falls back to the same safe geometric preview. None of these
files are automatically copied from Capri or committed to Git.

To try original, simple demo sprites (no Pillow, AI models or network):

```powershell
python scripts/generate_avatar_demo_s11b.py --mode chibi
python scripts/generate_avatar_demo_s11b.py --mode full
python -m satou.desktop_bridge.sprite_manifest workspace/avatar/chibi
python -m unittest tests.test_avatar_sprite_s11b -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

Change sizes with the wheel, switch Chibi/Full-size via right-click,
or select **Reload local sprites** after editing images. The generator
refuses to overwrite existing files unless explicitly told to.
Full instructions and the manifest schema:
[**S11-B Avatar Sprite Guide**](docs/AVATAR_SPRITES_S11_B.md).

## S11-A — Voice-linked avatar (opt-in, experimental)

**Owner-confirmed baseline:** WinForms .NET 10.0.404 compiled and
desktop preview controls worked on Windows 11; targeted bridge tests
**8/8** and full Python tests **1041, skipped=2** passed. This is
an acceptance of the *standalone preview*, not the voice-linked mode.

After pulling changes and rebuilding the frontend:

```powershell
python -m unittest tests.test_voice_avatar_feed_s11 -v
python -m unittest discover -s tests -q
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

The terminal still controls microphone, F7/F8/F9, tool permissions and
TTS. The optional desktop window only displays **voice phase** (idle,
recording, processing, confirming, speaking) and chibi/full preview.
The UI receives no transcript, audio, private memory or tool ability.
Closing the window does not terminate voice. The original
`python main.py --voice` and standalone `dotnet run` workflows
remain unchanged.

See the [S11 Windows voice–avatar test guide](docs/VOICE_AVATAR_FEED_S11.md).
**S11-A live integration and C# build passed the owner's Windows checks.**

## S10.6 / S10.7 — Resizable chibi desktop companion preview

Satou's **primary future visual mode** is a resizable 2D chibi
(80–600 px display height, default 200); a separate high-resolution
full-size profile (300–900 px) will be optional. The **provisional**
Windows frontend uses **C# WinForms (.NET 10) + Python**, subject to
benchmarking against PySide6. The current checked-in prototype
(`apps/satou-desktop`) draws an original geometric placeholder, not
Capri artwork, and communicates only with the tool-free
`satou.desktop_bridge.stdio` process. The **standalone** preview does not have AI/voice access; the new **opt-in** `--voice --avatar` mode consumes a read-only phase feed.

Start with the [Windows GUI and bridge test guide](docs/DESKTOP_VISUAL_S10_7_PREVIEW.md).
See the [revised CapriCore + Capri Desktop adaptation roadmap](docs/ROADMAP_CAPRICORE_ADAPTATION_2026.md)
and [third-party provenance ledger](docs/THIRD_PARTY_ADAPTATIONS.md).
The STT experiment remains **deferred**, not removed.

## S10.5-D1 — STT quality benchmark (local, optional)

Latest reported S10.5-C2 Windows checks: **47/47 focused**,
**1003 full tests (1 skipped)**. The live clarity guard is still
**NONAKTIF** until explicitly enabled in the private `.env`.

S10.5-D1 adds a *separate* offline WAV profile benchmark comparing
Whisper `auto`, `fixed-id` and `fixed-en` on the same speech clips.
Only already-cached local models are allowed. This does not modify the
running Satou model or trigger any computer tools.

```powershell
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --check
# Once private WAV samples exist, optionally run:
python -m scripts.benchmark_stt_audio_s10_5 --manifest "$manifest" --run --model small --profiles auto,fixed-id
```

[WAV capture, private manifest, safety and validation guide](docs/STT_QUALITY_S10_5_D.md)

For additional samples, `--add-sample` registers an existing private
WAV in the D1 manifest without editing JSON (unique ID and exact
reference required). Repeating the benchmark with
`--profiles fixed-id,auto` checks for profile-order latency bias.
Neither workflow changes active voice settings.


## S10.5-C — STT-aware voice intent reliability (experimental)

The final S10.5-B Windows scorecard was **63/64 validated proposals**
with **983 tests, 1 skipped**. The remaining noisy utterance
`Cari pegs error di layar` motivates an **OFF-by-default** speech
clarity guard: ambiguous screen labels require F7 correction or F9
retry instead of accepting a guessed OCR search target. F8 confirms
transcription only; fresh typed TARGET and YA remain mandatory.

```powershell
# Safe, synthetic-only example. No mic, OCR, Ollama or tool execution:
python -m scripts.benchmark_stt_intents_s10_5 --demo
# Untuk evaluasi pribadi: --init-template sekali, lalu --append-pair
# Lihat docs/VOICE_INTENT_RELIABILITY_S10_5_C.md
```

For real, manually checked Whisper transcript pairs and Windows
verification, see [S10.5-C STT reliability guide](docs/VOICE_INTENT_RELIABILITY_S10_5_C.md).

## S10.5-B — Intent quality scorecard (experimental)

Satou now includes a curated, **offline-first 64-case** Indonesian/
English intent benchmark (screen find, contextual followups, read-only
status/files, unsafe commands, chat, and noisy STT-like transcripts).
This evaluates classifier proposals only, never executes tools or
reads the display:

```powershell
python -m scripts.benchmark_intents_s10_5 --show-misses
# Optional: local Ollama comparison, no cloud or screen access:
python -m scripts.benchmark_intents_s10_5 --local --model qwen3.5:2b
```

The original voice F8, screen TARGET/YA, and system-tool YA permissions
are unchanged. [Full benchmark and Windows validation guide](docs/INTENT_QUALITY_S10_5_B.md).

## Start (Windows PowerShell)

Install Python 3.11/3.12, Git and Ollama, then:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
ollama pull qwen3.5:0.8b
ollama pull qwen3.5:2b
python main.py --doctor
python main.py
```

Text commands: `/help`, `/models`, `/remember TEKS`, `/memories`, `/forget ID`, `/reset`, `/open https://...`, `/app notepad`, `/read notes.txt`, `/voice` (old five-second demo), `/exit`. Normal chat remains local, with `!fast` and `!local` overrides. `!cloud` requires explicit opt-in.

## Piper TTS (offline Indonesian voice)

Piper now runs through the maintained **Python API**: an ONNX voice model is
loaded only once (CPU), reused between responses, and reports separate
**synthesis** and **playback** timings. Windows SAPI remains the default
fallback when the model isn't configured; Edge-TTS is optional.

Install using `pip install -r requirements-piper.txt`, download both
`id_ID-news_tts-medium.onnx` and `.onnx.json`, then configure
`SATOU_PIPER_MODEL` in `.env`. Verify standalone with
`python -m scripts.test_piper --play` before using voice chat.

**[Detailed Piper setup for Windows](docs/PIPER_SETUP.md)**

## SATOU v5.10.2 + v5.11 — Quality Guard and local Hybrid Research Queue

**Windows-verified baseline:** 464/464 unit tests (v5.10.1). New
v5.10.2/v5.11 features have **37 new offline regression tests**;
target **501**, pending new Windows test run.

v5.10.2 adds a **policy-versioned, immutable, local-only semantic
quality warning** table. Use `/knowledge-quality-scan [1-20]` and
`/knowledge-quality-audit [1-20]` to inspect model mislabelling:
subjective masterpieces evaluated as objective facts; releases or
locations incorrectly labelled subjective; sales numbers needing
independent corroboration. The original 15 historical reviews are
never rewritten. Warnings are not new `verified` labels.

v5.11 adds an **additive SQLite local gap queue**, not web automation.
Enable `SATOU_RESEARCH_MODE=hybrid` and
`SATOU_RESEARCH_LOCAL_QUEUE=true` (and existing Knowledge/Claims
switches). Commands: `/research-status`,
`/research-plan CLAIM_ID`, `/research-enqueue CLAIM_ID`,
`/research-queue [1-20]`, `/research-local JOB_ID` and
`/research-cancel JOB_ID`. Job states persist after a restart
but do **not** persist authorization to spend API credits.
Opinion and inconsistent-reason gaps are routed to
`needs_human_review`, while missing-source gaps reach
`needs_web_permission`; neither state authorizes a web request.
`/research-run` explicitly refuses internet until the
separate consent-gated v5.12 feature is implemented. No
background scheduler is currently attached, regardless of
`SATOU_RESEARCH_BACKGROUND_LOCAL`.

No old Knowledge Store, personal memory or cache rows are deleted;
no Gemini, Tavily, SerpApi or Ollama calls occur in these new
quality/queue commands. See [v5.11 Windows validation](docs/HYBRID_RESEARCH_V511.md) and
[design](docs/HYBRID_RESEARCH_DESIGN.md).

## Satou v5.10.1 — Structured evidence review reliability

**Windows-verified baseline:** v5.10 stage 1 passed **432/432 tests**
(26/26 focused Evidence Review). Live store: 15 candidate claims,
4 rule-only `insufficient` reviews, 11 evidence pairs pending, and
0 stored reviews from local Qwen; Tavily/SerpApi usage unchanged.

v5.10.1 asks Ollama **localhost** for structured JSON via the
optional `format` JSON Schema of `/api/chat` rather than only
prompt-based instructions. Strict Python validation still rejects
incorrect verdict/reason pairs, unsupported fields, `verified`
labels and scores. A single extra **local format retry** is permitted
only for `invalid_json`/`invalid_schema` on an explicitly
requested `/knowledge-review` command; no retries for semantic
insufficiency, runtime or database errors. Set
`SATOU_KNOWLEDGE_REVIEW_FORMAT_RETRY=false` to disable retries.

New `/knowledge-review-diagnostics` shows only aggregate failure
codes (`invalid_json`, `invalid_schema`, `model_error`,
`storage_error`, `stale_evidence`) and counts;
old unclassified attempts appear as `legacy_unknown`.
No raw model output, quotes, URLs or exception details are stored
in new diagnostic tables. Historical reviews, status `candidate`,
source snippets and local embeddings are preserved. No web, cloud,
background review, fact promotion or model training occurs.

**32 new offline regressions**, so **464 expected total tests**,
pending Windows verification. Read the
[v5.10.1 setup and validation guide](docs/KNOWLEDGE_V5101.md).

## Satou v5.10 (stage 1) — Opt-in local evidence entailment

**Windows-verified baseline:** v5.9.4 passed **406/406 unit tests**.
Live saved knowledge currently has 15 source-linked candidate claims,
9 of 10 excerpts processed, and original sources/embeddings preserved.

v5.10 stage 1 adds **manual quote-level model assessments** in new
SQLite tables, separate from existing candidates and personal memory.
`/knowledge-review [1-5]` asks the **local** Ollama model whether an
exact source quote entails, explicitly contradicts or insufficiently
supports a candidate claim. Deterministic checks mark ambiguous
source anchors and subjective opinions as insufficient first, without
using the model. All results are **assessments**, not verified truth.
`claim.status` is never promoted from `candidate`.

A review links to its claim, quote, source, local reviewer model
and content fingerprint. Matching reviews are skipped on rerun,
source changes create a new historical review rather than overwrite
old evidence, and failed reviews remain pending but move behind
untried pairs. Commands `/knowledge-review-stats` and
`/knowledge-reviews [1-20]` inspect model assessments.
Enable explicitly in private `.env`:

```dotenv
SATOU_KNOWLEDGE_ENABLED=true
SATOU_KNOWLEDGE_CLAIMS_ENABLED=true
SATOU_KNOWLEDGE_REVIEW_ENABLED=true
SATOU_KNOWLEDGE_REVIEW_MODEL=qwen3.5:2b
```

There are **26 new offline regressions** (target **432 tests**,
pending Windows confirmation). No cloud/web request, automatic
verification, status promotion, semantic conflict aggregation, or
retraining occurs. A model may still misjudge entailment.
[Implementation scope and Windows testing](docs/KNOWLEDGE_V510.md).

## Satou v5.9.4 — Extraction failure diagnostics and one JSON-only retry

**User Windows baseline:** 382/382 unit tests passed after v5.9.3.
Live extraction from stored sources retained 14 candidate claims,
8/10 processed sources and 2 pending, with 4 legacy candidates
flagged by the read-only quality audit.

For a manually invoked `/knowledge-extract`, failures are now
reported using fixed codes such as `invalid_json`,
`quote_mismatch`, `unsupported_entity` and `model_error`.
`/knowledge-extract-diagnostics` prints aggregate persistent
failure counts. **Only fixed codes and counters are stored in the new
diagnostic table**; original source excerpts and URLs remain in their
pre-existing Knowledge Store tables. Raw model replies and errors are
not stored by diagnostics. Prior failures are reported as
`legacy_unknown`, never retroactively guessed.

One extra **local-only** Qwen call is allowed solely to repair
invalid JSON/schema formatting, never to bypass evidence rejection.
Configure `SATOU_KNOWLEDGE_EXTRACT_FORMAT_RETRY=false` to disable
this extra request. Existing web cache, memory, sources, vectors,
claim statuses and provider-specific `YA` confirmation are
unchanged. No background extraction, automatic cloud calls,
fact promotion or truth certification is introduced.

**24 offline regressions added; 406 tests expected**, pending Windows
verification. Read [Knowledge v5.9.4 setup and testing](docs/KNOWLEDGE_V592.md).

## Satou v5.9.3 — Candidate evidence quality hardening

**User Windows verification:** v5.9.2 passed **376/376 tests** and
**24/24 claim extraction tests**. Real local Qwen3.5 2B extraction
produced candidate claims but some responses failed, and several
accepted candidates used unsupported CN/Global timing, event names,
ordinals, or context-dependent subject references.

The latest update adds conservative mechanical checks for unsupported
names, acronyms, ordering and ambiguous references; the local
extraction prompt now requests self-contained claims bounded by
the selected source quote. Historical candidate records are never
altered automatically. New **`/knowledge-claim-audit [1-20]`** is a
read-only quality triage for saved claims, not a fact-verification
or deletion command. All claims remain candidate. No cloud/web API
calls or database reindex are required.

**Six new offline regression tests** added: **382 expected**,
pending Windows verification. Full notes:
[Knowledge v5.9.2-3](docs/KNOWLEDGE_V592.md).

## Satou v5.9.2 — Manual atomic claim candidates (experimental)

**Verified Windows baseline:** 352/352 tests from v5.9.1.
This milestone adds explicit, local-only extraction of **candidate
factual claims** from stored web excerpts. Each candidate links to
an exact supporting quote, source record and source URL in
`satou_knowledge.db`, while existing FTS5 and embeddings remain intact.
The new claimant tables are only initialized when explicitly enabled.

Set `SATOU_KNOWLEDGE_CLAIMS_ENABLED=true` and optionally
`SATOU_KNOWLEDGE_EXTRACT_MODEL=qwen3.5:2b` in private `.env`.
Commands: `/knowledge-extract [1-5]`, `/knowledge-claims [1-20]`,
and `/knowledge-claim-stats`. No automatic extraction, web search
credits, model training, cloud calls, or claim promotion occur.
**Evidence quote matching is NOT truth verification**: extracted
claims remain marked `candidate` and are not treated as trusted facts
by Qwen. 24 new offline tests were added; expected total **376**,
pending user Windows verification.

[Setup, limitations and tests](docs/KNOWLEDGE_V592.md).

## Satou v5.9.1 — Hybrid topic precision

**User Windows verification:** v5.9 passed **347/347** tests,
including **22/22 semantic tests**. Ollama `embeddinggemma` indexed
**10/10 saved web excerpts** without changing web search API usage.

The live hybrid query `/knowledge-search Arknights` incorrectly
included an unrelated Hollow Knight: Silksong article as a third
result. The latest hotfix requires semantic candidates to match an
identified query subject when lexical retrieval already has a strong
topical anchor, rather than treating cosine similarity as proof of
entity identity. Semantic-only paraphrases still work if no strong
lexical anchor exists. No game-specific knowledge was added, and
nothing is deleted or reindexed. **5 new offline tests** were added:
**352 expected**, pending Windows verification.

[Details and Windows testing](docs/KNOWLEDGE_V59.md).

## Satou v5.9 (stage 1) — Opt-in semantic/hybrid knowledge search

Windows-verified v5.8.1 baseline: **325/325 tests passed**, with
generic topic-aware source ranking. New v5.9 adds a **local-only,
explicit manual** embedding index in the existing knowledge SQLite
database. It uses Ollama `/api/embed` in batches, model-isolated
vectors, cosine similarity and bounded hybrid FTS5 + semantic ranking.
Previously saved source excerpts and provenance remain untouched.

Set `SATOU_KNOWLEDGE_SEMANTIC_ENABLED=true` and
`SATOU_KNOWLEDGE_RETRIEVAL_MODE=hybrid` in private `.env` and
install `embeddinggemma` in local Ollama when you choose to.
`/knowledge-index` indexes up to 10 pending notes per run (maximum 12).
`/knowledge-search <topic>` and optional local-Qwen context now
use hybrid retrieval, with safe lexical fallback if embeddings
are unavailable. This does not perform cloud API calls,
automatically scrape or search the internet, or train the model.

Read [v5.9 setup and test guide](docs/KNOWLEDGE_V59.md).
**22 new offline regression tests** added; **347 total expected**,
pending Windows verification.

## Satou v5.8 (stage 1) — Opt-in offline knowledge foundation

Satou can now preserve *source-linked web evidence* separately from user
memory and temporary search cache, with SQLite FTS5 search, normalized
exact-duplicate suppression, URL provenance and freshness timestamps.
These notes are **unverified web excerpts**, not facts or model weights.
All settings default to **off**.

Enable `SATOU_KNOWLEDGE_ENABLED=true`, optionally
`SATOU_KNOWLEDGE_AUTO_SAVE=true` after consented searches and
`SATOU_KNOWLEDGE_CONTEXT=true` for local Qwen text/voice retrieval.
Commands: `/knowledge-stats` and `/knowledge-search <topic>`.
The database does **not** automatically train the model, send
anything to cloud, fetch web pages or spend search credits; existing
provider-specific uppercase `YA` remains required.

For setup, privacy limitations and regression tests see
[Knowledge v5.8 documentation](docs/KNOWLEDGE_V58.md).
Semantic deduplication, knowledge consolidation, idle scheduler, and
adaptive reasoning models remain future stages.

## Satou v5.7.5 — Better source filtering and /search-cache

User-verified Windows v5.7.4 baseline: **288/288 tests passed**.
The original Arknights release-date search still showed Endfield
news under generic titles such as "Instagram", so the filter now
also checks explicit Endfield references early in generic-titled
source snippets (without discarding original-Arknights sources
that merely mention the spin-off).

The new read-only `/search-cache` command reports enabled/disabled
status, live and expired entry counts, and configured TTL. It never
prints query text, cached snippets, URLs, or API keys. It also
does not call search APIs or models. For usage estimation, continue
using `/search-usage`.

**8 regression tests added**, **296 expected total** pending
Windows verification. See [search docs](docs/WEB_SEARCH_V54.md).

## Satou v5.7.4 — Better casual chat and banner schedule grounding

The Windows baseline for v5.7.3 passed **277/277** offline tests,
but live chat exposed two gaps: `apa kau tau game Arknights` reached
Qwen and prompted fabricated gameplay details, and a Tavily-backed
November banner answer mixed **CN** dates and operator rosters.

Satou now recognizes colloquial game-introduction phrases without
guessing facts. For banner schedule questions with explicitly labelled
regional date ranges in source snippets, a deterministic formatter
reports only sourced banner names and exact date intervals, with
citation indexes and explicit CN-versus-Global warnings. It does not
fabricate character rosters or trigger additional API calls.
If evidence is incomplete, it says so instead of improvising.

**11 new offline regression tests**, **288 expected total**
pending Windows verification. More details in
[search docs](docs/WEB_SEARCH_V54.md).

## Satou v5.7.3 — Natural release questions & safer small-model chat

The Windows v5.7.2 baseline passed **268/268 tests**. A live
conversation nevertheless showed Qwen3.5:2b confusing Arknights with
Genshin Impact and inventing a release date.

Natural-language questions such as `kapan arknights rilis?` now go
through the existing **consent-gated research suggestion** in Smart
Web mode rather than silently receiving an unverified local answer.
The search still requires an explicit uppercase `YA`; refusal spends
zero credits. A narrow game-recognition request such as `apakah kamu
mengetahui game Arknights?` gets a safe non-factual introduction
rather than an unsupported guess. Both text and voice stream paths
are covered.

This is not complete fact checking of the local model. **9 regression
tests** bring the target to **277**, pending Windows verification.
[Details](docs/WEB_SEARCH_V54.md).

## Satou v5.7.1 — Follow-up context and source-mismatch fix

Live tests found two critical problems: a follow-up Arknights
operator-banner question searched generic terms and returned Genshin
sources; a Silksong DLC answer confused dates for the base game,
soundtrack and speculative expansion.

Satou now appends the **previous user-stated game title** when a web
follow-up omits its subject, shows the full expanded query before
the mandatory `YA`, and rejects sources that do not mention the
inherited game. It also treats a DLC source's `Release Date: TBC`
as uncertainty rather than inventing a specific date. Release-year
questions are more likely to suggest checking the web.

This does **not** eliminate offline small-model hallucinations; for
important dates and named entities, prefer consented `/research`
over local Qwen guesses. 12 regression tests were added; **264
expected** after the earlier Windows-verified 252 baseline.

## Satou v5.7 — Search Manager and evidence screening

New general query-term relevance filter excludes clearly off-topic
search snippets, including the real-world game/company ICEY collision.
Qwen research outputs are checked for unsupported multi-digit claims
and invalid source citations (a conservative heuristic, not complete
fact checking).

`/search-usage` shows approximate monthly request attempts by
provider. An optional SQLite cache avoids spending new API credits on
repeated searches; it is disabled by default to avoid saving web
snippets without permission. Tavily remains the default recommended
provider, and an opt-in SerpApi fallback **always requires a separate
uppercase `YA`** before making its own network request.

```dotenv
SATOU_SEARCH_PROVIDER=tavily
SATOU_WEB_RELEVANCE_FILTER=true
SATOU_WEB_CACHE=false
SATOU_WEB_CACHE_TTL=3600
SATOU_WEB_MONTHLY_LIMIT=0
SATOU_WEB_FALLBACK_PROVIDER=off
```

See [web documentation](docs/WEB_SEARCH_V54.md) for privacy, estimates,
setup and limits. Existing 234 offline Windows tests passed in v5.6;
18 new tests bring v5.7 to **252 expected** pending verification.

## Satou v5.6 — Tavily Search API option

**Tavily** is now a supported Internet search provider for Python
alongside existing SerpApi, Brave, and legacy Google Custom Search.
Recommended for low-cost AI research; its free plan includes
1,000 credits/month, with basic search costing 1 credit/request
(pricing as of November 2026).

Configure your **private** `.env` (never commit real API keys):

```dotenv
SATOU_WEB_SEARCH_MODE=manual
SATOU_WEB_ROUTER_MODE=smart
SATOU_SEARCH_PROVIDER=tavily
TAVILY_API_KEY=YOUR_PRIVATE_KEY
SATOU_TAVILY_DEPTH=basic
```

`/search QUERY` returns bounded Tavily result snippets; `/research
QUESTION` uses the same sources in local Qwen. Every network query
requires explicit uppercase `YA`. For SerpApi, set
`SATOU_SEARCH_PROVIDER=serpapi` instead; it is **not** triggered
automatically when Tavily errors or yields no results.

[Full web search instructions](docs/WEB_SEARCH_V54.md).

## Satou v5.5.1 — search entity precision

Live v5.5 Windows testing passed 209/209 unit tests but exposed two
wrong-target searches: **ICEY** the PC game was confused with the ICEY
Games app developer, and the original **Hollow Knight** was confused
with its sequel *Silksong*. A small explicit entity-intent layer
clarifies these two searches before approval, filters clearly
irrelevant results, and refuses to fabricate an answer when all
results are off-target. It never automatically retries or spends
more SerpApi quota. 10 new offline regression tests are included;
219 tests are expected before Windows verification.

## Satou v5.5 — opt-in Smart Web Search Routing

If enabled, local Qwen3.5 may judge whether a typed question needs
fresh Google Search evidence. Satou then **asks for uppercase `YA`
before any SerpApi query**. Invalid router output falls back to
ordinary offline chat, and personal SQLite facts are not included
in the routing request. No automatic voice web searches.

```dotenv
SATOU_WEB_SEARCH_MODE=manual
SATOU_WEB_ROUTER_MODE=smart
SATOU_SEARCH_PROVIDER=serpapi
SERPAPI_KEY=YOUR_PRIVATE_KEY
```

Default `SATOU_WEB_ROUTER_MODE=suggest` preserves v5.4 behavior.
Smart mode uses an additional local Qwen request for questions that
need classification; it may be slower but consumes no API quota unless
the exact search query is confirmed. See
[web search documentation](docs/WEB_SEARCH_V54.md).

## Satou v5.4.2 — evidence-first research and search suggestions

A real Windows test exposed a severe Qwen3.5:2b research hallucination:
sources gave a release date, but Satou responded that no date existed.
Research prompts now prioritize recent source snippets over older
assistant statements and check obvious release-date contradictions.
Unsupported claims are replaced by source-linked excerpts. For DLC
questions, the original game's launch date is not mistaken for DLC
confirmation.

With `SATOU_WEB_SEARCH_MODE=manual`, a normal text question clearly
requesting recent information now **suggests `/research` without
automatically searching** or spending SerpApi quota. You still must
type `YA` for any actual search. This remains a lightweight partial
guard against hallucinations, not general automated fact-checking.

**[Grounding and tests](docs/WEB_SEARCH_V54.md)**

## Satou v5.4.1 — Google Search through SerpApi

For new installations, use **Google results via SerpApi** rather
than Brave. The browser's free Google search is not an unlimited,
free Python search API. Google's old Custom Search JSON API is closed
to new customers in 2026 and sunsets for eligible existing customers
in January 2027.

```dotenv
SATOU_WEB_SEARCH_MODE=manual
SATOU_SEARCH_PROVIDER=serpapi
SERPAPI_KEY=YOUR_PRIVATE_KEY
```

Satou also supports `google_legacy` for existing Google Custom
Search API customers with both an eligible API key and a `cx` search
engine ID. Every query still requires uppercase `YA` consent.
See [Web Search setup](docs/WEB_SEARCH_V54.md).

## Satou v5.4 — manual web search (preview)

Use a Brave Search API key to opt into **read-only Internet search**.
`/search QUERY` displays source links and snippets; `/research QUESTION`
retrieves them and asks **local Qwen3.5** to generate a source-aware
answer, with relevant local SQLite memory when useful. Every query
requires explicit uppercase `YA` permission; no voice or automatic
web tool execution is enabled.

```dotenv
SATOU_WEB_SEARCH_MODE=manual
BRAVE_SEARCH_API_KEY=YOUR_PRIVATE_API_KEY
```

Default is `SATOU_WEB_SEARCH_MODE=off`. Avoid putting private details
in search queries. v5.4 adds 12 offline security and integration tests,
and needs a real API key for live tests.

**[Web Search v5.4 setup and safety guide](docs/WEB_SEARCH_V54.md)**

## AI Core v5.3 — contextual memory retrieval (preview)

The user verified **157/157 Windows tests** for v5.2. This optional
retriever ranks local SQLite facts by topical aliases and short follow-up
questions, rather than relying only on exact word matches. It selects a
bounded set of facts and passes them to Qwen3.5 in **model** response mode.

```dotenv
SATOU_MEMORY_RESPONSE_MODE=model
SATOU_MEMORY_RETRIEVAL_MODE=contextual
SATOU_MEMORY_FACT_LIMIT=5
SATOU_MEMORY_FACT_BUDGET=700
```

These are opt-in settings; the stable `direct`/`lexical` defaults
remain unchanged. This is lightweight **contextual keyword retrieval**,
not vector embeddings or unrestricted LLM database access.

**[Contextual Retrieval v5.3 guide](docs/CONTEXTUAL_RETRIEVAL_V53.md)**

## AI Core v5.2 — opt-in model-mediated memory (preview)

The v5.1.2 baseline passed **150/150 Windows tests**. In this preview,
`SATOU_MEMORY_RESPONSE_MODE=model` asks Qwen3.5 to reason about memory
questions using relevant local SQLite facts and recent chat history,
instead of relying on fixed response templates. Text and streamed voice
both use the same retrieved memory. `direct` remains the default and
safe fallback while AI grounding is evaluated.

The AI cannot execute arbitrary SQL. Memory writes remain manually
controlled by default.

**[Model-Mediated Memory v5.2 setup](docs/MODEL_MEDIATED_MEMORY_V52.md)**

## AI Core v5.1 — reliable direct memory recall

After the first v5 Windows test (**136/136 passed**), a real interaction
showed Qwen3.5 incorrectly answering `Siapa nama saya?` even though
`user.name` was already stored. The fix formats narrowly matched
memory questions **directly from local SQLite** rather than letting the
LLM guess. Normal open-ended conversations still use the LLM.

```text
Siapa nama saya?
Siapa nama kamu?
Apa yang kamu ingat tentang saya?
Apa yang saya suka?
```

Direct memory recall works for both text and voice, respects deleted facts,
and never confuses the user's name with Satou's identity. No voice/PC tool
permission changes. See **[v5.1 memory recall guide](docs/MEMORY_RECALL_V51.md)**.

## AI Core v5 — Companion Memory

Satou now stores small structured facts in a separate SQLite table,
with `user` and `assistant` namespaces. Existing memories and tool
audit data are preserved.

```text
/remember-fact Nama saya Budi.
/remember-fact Saya suka Hollow Knight.
/remember-fact Nama kamu adalah Satou.
/facts
/forget-fact ID
```

Relevant facts are retrieved locally for regular conversation. Automatic
fact capture is **off by default** (`SATOU_COMPANION_AUTO_CAPTURE=false`);
it can be opted into for a very small set of positive, unambiguous
sentences. Sensitive details and uncertain voice transcripts are not
intentionally auto-saved. No new packages or models required.

**[Companion Memory v5 setup, safety and tests](docs/COMPANION_MEMORY_V5.md)**

## Voice v4.3 — spoken confirmation

Uncertain Whisper transcripts now also receive a short spoken confirmation
through the already configured TTS backend, while the console shows the full
transcript. The prompt uses a separate cancellable worker (no Ollama call);
**F8** accepts, **F9** re-records and **ESC** discards.

To turn off speech without removing text confirmation, use
`SATOU_VOICE_SPOKEN_CONFIRMATION=false`. Defaults to `true` in the
real Settings file. Existing PC tools remain text-only.

**[Voice v4.3 spoken confirmation and Windows tests](docs/VOICE_SPOKEN_CONFIRMATION_V43.md)**

## Voice Reliability v4.2 — transcript confirmation

Voice mode now checks ambiguous Whisper transcriptions before sending them
to the assistant. On a questionable transcript, **F8** confirms the visible
text, **F9** records again, and **ESC** discards it. The confirmation
prompt is currently printed in the terminal; spoken confirmation is
deferred until its audio interrupt state can be isolated safely.

`SATOU_VOICE_CONFIRMATION=true` enables this by default; adjust
`SATOU_VOICE_CONFIRM_LOGPROB=-0.85` to tune sensitivity. No audio
or transcribed voice text can approve PC tools.

**[Voice v4.2 setup and reliability notes](docs/VOICE_CONFIRMATION_V42.md)**

## AI Core v4.1 — LLM Tool Planning with User Approval

Local Qwen3.5 2B can now propose **one strictly validated read-only tool**
when the user explicitly types `/ask PERMINTAAN` in text mode.
Satou shows the proposed tool, JSON arguments and reason before requesting
uppercase `YA` confirmation. No model or voice output executes tools by itself.

```text
/ask Sistem operasi saya apa?
/ask Tampilkan daftar berkas di workspace
/ask Baca file notes.txt di workspace
/tool-audit
```

An SQLite audit stores only tool name, decision and timestamp (not file
content or prompt). All three prior read-only tools remain available via
`/tool`; no new package or GPU model is needed. Voice confirmation for
ambiguous transcripts remains a separate planned milestone.

**[AI Core v4.1 setup and safety checks](docs/AI_CORE_V41.md)**

## AI Core v4 — phase 1: explicit read-only tool registry

Satou now has a typed, allowlisted **read-only tool registry** for
`system_status`, `workspace_files` and `read_workspace_file`.
Try it in text mode:

```text
/tools
/tool system_status
/tool workspace_files
/tool read_workspace_file {"path":"notes.txt"}
```

**Security boundary:** tools run only when explicitly invoked via text CLI;
LLM output or transcribed speech cannot execute them. The workspace reader
is limited to existing text files inside `SATOU_WORKSPACE`; no shell,
file writes or deletions are available. Autonomous tool planning with
permission gates comes later.

Occasional speech transcription errors are tracked for a future
confirmation/re-recording flow, not changed in this milestone.

**[AI Core v4 plan and voice confirmation backlog](docs/AI_CORE_V4.md)**

## System clock (read-only, local)

Questions like `Jam berapa sekarang?` and `Tanggal berapa hari ini?`
are answered from the computer's current local clock, **not guessed by
Qwen3.5**. Works in both text and voice modes, does not require internet,
and does not execute shell commands. Check Windows time/time zone settings
if the returned time seems incorrect.

## v3.4.1 — response correctness

Voice streaming remains enabled, with a separate default **256-token** budget
(`SATOU_VOICE_MAX_TOKENS=256`). Basic Indonesian arithmetic uses a restricted,
read-only local calculator rather than trusting LLM guesses. If Ollama ends with
`done_reason=length`, a partial response is reported, not saved as complete.
The previous text mode output limit stays unchanged. No clock/time-zone or
mic/GPU configuration change was made.

**[Response correctness guide](docs/VOICE_RESPONSE_QUALITY.md)**

## Voice Engine v3.4 — live Ollama token streaming + Piper / F9 / ESC

Voice mode warms Qwen3.5 2B, Whisper and (if configured) Piper before
enabling F9. Ollama stays resident up to 30 minutes by default (adjust
`SATOU_OLLAMA_KEEP_ALIVE` if other GPU applications need VRAM).

```powershell
pip install -r requirements-piper.txt
python main.py --voice
```

- **F9**: toggle recording and send spoken text to the assistant.
- **ESC**: discard a recording or stop current playback / queued speech.
- **Ctrl+C**: exit voice mode.
- **Ollama streaming v3.4 (default with Piper)**: pass generated tokens into a
  sentence buffer; begin synth and playback before the entire answer is ready.
  Set `SATOU_LLM_STREAMING=false` to restore v3 full-response speech.
- **Piper v3 fallback**: split the complete AI response into phrases;
  synthesize subsequent phrases on a producer thread while playing the
  current phrase. Configurable via `SATOU_TTS_CHUNKED=true` and
  `SATOU_TTS_CHUNK_CHARS=145` in `.env`.
- `SATOU_TTS_CHUNKED=false` returns to the previous full-WAV mode.
- **Privacy**: Whisper, Ollama and Piper are local. Selecting Edge-TTS
  explicitly sends the response text to an online speech service.
- **Limits**: streamed speech still waits for a complete phrase before
  synthesis; pygame may introduce small pauses between chunks. ESC stops
  playback promptly, and stops reading the token stream when possible;
  a blocked Ollama read or active ONNX inference may still need time to end.
- Response history is saved only after Ollama has sent a successful completion;
  partially generated replies are not recorded as full assistant turns.

**[Voice v3.3 transcript/persona corrections](docs/VOICE_V33.md)** ·
**[Voice accuracy, microphone and emoji handling](docs/VOICE_QUALITY.md)** ·\n**[Voice v3.4 live-streaming setup and testing](docs/VOICE_V34.md)** ·
**[Voice v3 fallback](docs/VOICE_V3.md)** ·
**[Piper setup](docs/PIPER_SETUP.md)** ·
**[Performance troubleshooting](docs/VOICE_PERFORMANCE.md)**

## Local model plan

| Role | Default | Optional upgrade |
|---|---|---|
| Lightweight | `qwen3.5:0.8b` | `qwen3:1.7b` |
| Chat | `qwen3.5:2b` | `qwen3.5:4b` |
| Vision (future) | `qwen3.5:2b` | `gemma3:4b` |
| Embedding (future) | `embeddinggemma` | — |

`SATOU_NUM_CTX=4096` reduces memory pressure. Download extra models only if needed. Configure Ollama models in `.env`.

## Cloud provider (optional)

```powershell
pip install -r requirements-cloud.txt
```

Set `SATOU_ENABLE_CLOUD=true` and `GEMINI_API_KEY` inside `.env`. `!cloud` explicitly selects cloud, with no automatic forwarding of private data.

## Legacy memory migration

Back up old `memory.db` first; do not commit databases or API keys.

```powershell
python -m scripts.migrate_legacy_memory --source "C:\path\to\old\memory.db" --dest "data\satou.db"
```

Migration imports active memory facts, not raw conversations or embeddings; those will need fresh local indexing.

## Quality & safety

```powershell
python -m unittest discover -s tests -v
```

No automatic LLM tool execution, arbitrary shell, file deletion, or overwrite. Readable workspace is restricted. Screenshot, webcam, wake word, Live2D, autonomous multi-step tasks and semantic retrieval are planned. Mic/camera/screen should always have visible controls, with confirmation on risky actions.

## Structure

```text
main.py
satou/
  cli.py                 # CLI: --doctor, --voice, text commands
  settings.py            # .env configuration
  core/assistant.py      # chat/memory
  core/router.py         # local/fast/cloud overrides
  providers/ollama.py
  providers/ollama_stream.py # Ollama streamed NDJSON client
  providers/gemini.py
  memory/store.py       # legacy and structured local SQLite memory
  memory/extraction.py  # opt-in selective fact extraction
  memory/recall.py      # deterministic direct answers from SQLite
  memory/retrieval.py   # opt-in contextual fact ranking and follow-up retrieval
  tools/pc.py            # safe explicit PC commands
  tools/registry.py      # explicit read-only tool allowlist
  tools/planner.py       # LLM JSON proposal (no execution)
  voice/basic.py         # five-second voice demo
  voice/engine.py        # F9/ESC engine with a single listener\n  voice/tts.py           # TTS backend selection and timing\n  voice/piper_backend.py # cached CPU Piper model\n  voice/chunked.py       # v3 pipelined speech chunk generator/playback
  voice/live_stream.py   # v3.4 incremental Ollama token-to-speech pipeline
  voice/text_cleaner.py  # emoji-free TTS text
  voice/audio_quality.py # mic volume and Whisper confidence monitoring
  voice/transcript_correction.py # opt-in, exact phrase STT corrections
  voice/confirmation.py # F8/F9/ESC transcript confirmation gate
scripts/migrate_legacy_memory.py
tests/
```

Next: validate optional v5.2 model-mediated memory on Windows, then improve relevance retrieval and add a memory review queue, gated voice tools and screen/camera vision.
