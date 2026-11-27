# C16-G19.1.3 — 10–200% horizontal/vertical thumb deadzone + G9 QA contract fix

**Date:** 2026-11-27 WIB  
**Branch:** `feature/c16-g19-1-3-extended-deadzone-10-200-qa`  
**Parent:** `feature/c16-g19-1-2-vertical-deadzone` (owner focused Python + .NET PASS, aggregate G9 known failure).  
**Status:** source, tests and docs committed; G19.1.3 Windows QA PENDING.

## Owner real G19.1.2 evidence

Owner checked out G19.1.2 and confirmed:
- `test_c16_g192_vertical_deadzone_contract.py`: **11/11 PASS**.
- `test_c16_g191_deadzone_visual_contract.py`: **10/10 PASS**.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **706 checks, 0 failures**.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: **SUCCESS** with existing `SettingsForm.receiveFacts` **CS0649** warning only.
- `.\Start-Capri-Full.cmd` launched Capri Voice / Whisper / Supertonic, reached `Siap menerima input F9`; **no live gesture test or concurrent Mic/gesture evidence in this log**. Owner reports new custom deadzone works.
- Curated `gesture_qa_bundle_g9 --offline`: **FAIL** at `test_c16_g9_offline_qa_bundle.py` with `observed=4 expected=4 failures=1`, method `test_counts_are_fixed_and_consistent`. **Do NOT claim 713/713** on G19.1.2. Actual source inspection found embedded old literal **702** while aggregate suite list grew to **713** after G19.1.2's 11 tests. The suite stopped early at this case; other curated suites were not completed during this run.

## G19.1.3 implementation

- Extend **both** thumb-on-palm landmark deadzone width/height to **10–200% inclusive**, independent, default **100/100**. This is NOT the cursor movement deadband. Existing persisted 60–140% JSON and legacy 10-arg G15 CLI remain valid; Python and C# validation consistently reject **9, 201, noninteger, bool**. Existing G15 typed consent, F12/Stop, G17.8 consent-first native imports, mouse/scroll/voice/chat unchanged.
- Pure geometry keeps original 100% baseline: depth center 0.525, original half-span 0.345, width half-span 0.59. At 200% height the modeled region may extend slightly beyond the actual wrist-to-middle-MCP span; this is intentional scaling of user-defined landmark exclusion region, **not** additional Windows input permissions. Larger regions may suppress recognized thumbs; therefore leave left/right holds disabled until a separately authorized physical check.
- Night City Settings both numeric fields now allow 10–200% and the hand's cyan area updates independently without camera. No startup or saving action is authorized from a percentage change.
- Fix G9 fixed-count contract **702 → 713** and update the existing G15, G19.1, G19.1.2 Python suite assertions to the new bounds. Expand C# smoke with two edge-range independent-axis persistence/geometry guards (+2 from 706 to **708**). WFO1000 runtime designer serialization `Hidden` retained.

## Owner Windows verification (NOT YET EXECUTED)

Close prior Capri instance; preserve all untracked backups and existing settings:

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

**Expected only:** G19.1 **10/10**, G19.1.2 **11/11**, G9 meta **4/4**, curated offline **713/713**, desktop smoke **708/708 0 failures**, desktop build success (old CS0649 warning may remain). Note the 713 suite itself includes the 4-test G9 meta suite and the two existing 10/11 focused suites; do not add these to 713.

**Visual acceptance (only after offline/build PASS):** launch Capri Full, open Settings only with camera OFF; check width 10/100/200 and height 10/100/200 independently, save width 10 + height 200, reopen, then optionally reset 100/100. No new real click/scroll/drag testing yet; owner deferred those until custom mapping. Extreme values can cause thumb false-negative pose recognition and should be tuned cautiously. F12/Stop/release final acceptance remains mandatory before G21 release.

**NEXT:** G18 pure recognizer pose IDs + synthetic geometry/contact + temporal stability, on a new branch from this checkpoint. Do not route new pose IDs into existing G14.4 input dispatcher automatically. G19 mapping UI follows G18.

[Tracker](C16_GESTURE_PROGRESS_TRACKER.md) · [Status](PROJECT_STATUS.md) · [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md).
