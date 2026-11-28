# H39-NE1A Windows Regression Contract Repair — 2026-11-28

**Base:** `feature/h39-ne1a-groq-expression-foundation` (NE1A, Groq desktop still preflight only).
**Repair branch:** `feature/h39-ne1a-windows-regression-contract-repair`.
**State:** three stale test contracts fixed and committed; **Windows retest of repair branch PENDING**.
**No release/tag/merge, no change to tool privilege or cloud access.**

## Owner evidence before repair (Windows 11, 2026-11-28)

The owner supplied three logs for NE1A, including:
- NE1A focused Python suite: **20/20 PASS** (15 Groq preflight + 5 avatar expression source checks).
- H35 workspace tests: **81/81 PASS**, including prior diagnostic mismatch now resolved.
- UI-R tests: **73 tests; 2 FAIL**. Both still expect an obsolete unconditional `if (shortClick) OpenChatPanel();` in `AvatarForm.cs`. Modern accepted behavior: Capri short-click -> Quick Input; Satou short-click -> ChatPanel; long right-hold -> radial menu.
- Deep H21 full suite: **4,998 tests; 3 FAIL, 6 skipped**. Same two UI failures plus one G16 source assertion expecting obsolete `gestureProcess.Start(FindProjectRoot(), value, consent)`. Current implementation uses the guarded `StartGestureWithMicConsent()` helper from the shared human-clicked `CapriGestureStartFlow.PromptAndStart()` dialog; start now passes the explicit Hold-to-Talk per-session mic-consent flag. H21 wrapper separately reports `FULL failed`; do **not** count that as PASS.
- Gesture G9 offline: **1,587/1,587 PASS**. This is offline; it does not prove live camera or OS input in this branch.
- Windows .NET 10 build: **succeeded**, one known warning CS0649, `SettingsForm.receiveFacts`.
- Desktop avatar smoke: **989 checks, 0 failures, PASS**.
- User local `git status` shows the intended NE1A branch tracking origin, with many **untracked personal backups/artifacts**. Never clean/reset these. The attempted `git switch --track` yielded `fatal: a branch named ... already exists`; harmless because it was already checked out.

The H21 usage messages for invalid arguments (e.g. `--repeat 0`, invalid OCR path) are expected negative-case output in the suite, not the three actual reported test failures.

## Repair scope and invariants

1. `tests/test_ui_r1_radial_contract.py` now checks the actual `OnMouseUp` block for short-right-click Capri Quick Input / Satou ChatPanel, and still checks long-hold -> radial with release completion.
2. `tests/test_ui_r2_category_menu.py` similarly scopes its static assertion to the actual mouse-up handler instead of matching removed global string.
3. `tests/test_c16_g16_unified_voice_gesture_source_contract.py` now explicitly verifies the existing human-clicked shared gesture START, wrapper `StartGestureWithMicConsent`, controller's current exact `Mulai Gesture` session token, token verification, separate mic permission check, STOP protocol and lifecycle shutdown. It does not relax consent.
4. **No production code changed**, including `CapriGestureProcess.cs`, `AvatarForm.cs`, `SettingsForm.cs`, Groq gateway, gesture worker, TTS or memory.

Remote **source-text consistency checks** covering 17 required facts matched the latest GitHub source; this is **not** an actual Python unittest run or a Windows GUI acceptance.

## Windows verification

Use a fresh feature branch checkout without touching untracked files. If the branch already exists, use `git switch feature/h39-ne1a-windows-regression-contract-repair` then `git pull --ff-only`.

~~~powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/h39-ne1a-windows-regression-contract-repair

python -m unittest discover -s tests -p "test_c16_g16_unified_voice_gesture_source_contract.py" -v
python -m unittest discover -s tests -p "test_ui_r1_radial_contract.py" -v
python -m unittest discover -s tests -p "test_ui_r2_category_menu.py" -v

python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m unittest discover -s tests -p "test_h35*.py" -v
python -m unittest discover -s tests -p "test_h39ne1a*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m satou.control.gesture_qa_bundle_g9 --offline

dotnet build --no-restore apps/satou-desktop/Satou.Desktop.csproj
dotnet run --no-restore --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
~~~

Expected only if no further issues: UI-R 73/73, H35 81/81, NE1A 20/20, H21 4,998 with 0 failures and normal skipped count, Gesture G9 1,587/1,587, build and 989 smoke; these are **targets, not reported outcomes after this commit**. Human gesture/camera permissions and GUI natural-expression UX require separate owner verification.

## Roadmap next

After owner verifies the repair branch is green: continue **H39-NE1B** with *explicit UI consent* for Capri Groq conversation, authenticated owner-bound IPC, 401/429/timeout tests, provider visibility and one-button off, no model-generated enable commands and no automatic memory/screen/file transfer. Do not activate cloud from preflight candidate alone.
