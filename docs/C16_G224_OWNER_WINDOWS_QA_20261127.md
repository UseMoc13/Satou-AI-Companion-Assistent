# C16-G22.4 — Owner Windows QA receipt, test-import hotfix (2026-11-27 WIB)

**Checkpoint before any G23 implementation.** Owner log: `Pasted text(20261127-130405).txt`; owner states "sepertinya sudah aman, lanjutkan projeknya". Branch `feature/c16-g22-4-live-rate-reason-and-window-controls`.

## Exact observed owner Windows results
- `git fetch` + `git switch --track origin/feature/c16-g22-4-live-rate-reason-and-window-controls` successful.
- **G22.4 focused Python test: FAILED AT MODULE IMPORT**, no 25 test methods executed. `ImportError: cannot import name 'BUTTON_WINDOW_MS' from 'satou.control.gesture_three_modes_g14'`. This constant is actually defined in `satou/control/gesture_mapping_gate_g193.py` and was **not needed** in the new tests.
- **G9 curated offline: FAILED**, with G22.4 suite `observed=1; expected=25; errors=1`; all preceding listed suites including G22.3 `25/25` passed. **1025/1025 was not achieved.**
- **Desktop .NET build: SUCCESS**, historical `SettingsForm.receiveFacts` CS0649 warning only.
- **Desktop smoke: 867 checks / 0 failures PASS**.
- **Capri Full startup:** voice, chat, avatar start, F9 ready; Python `requests` dependency warning persisted (not causal to test import).
- Owner impression: native use "sepertinya sudah aman"; **no detailed live gesture count/denial, F12 held-release, or G22.4 ACTIVE_RATE telemetry documented**. Thus native acceptance is conditional.

## Confirmed root cause and isolated correction
File `tests/test_c16_g224_live_rate_diagnostics.py` contained an unnecessary, invalid import of `BUTTON_WINDOW_MS`, `SCROLL_WINDOW_MS` from `gesture_three_modes_g14`, plus an imported `G222RateControlsTests` unittest.TestCase that would be **autodiscovered a second time** by unittest once import succeeded, causing suite cardinality 25→44. Both faults belong to test code, not native input.
- Test-only hotfix commit `486dc2e0dfad66ae9c68a53a26fc2cae9e9a67e5`: removes unused constants and imports the old G222 test module as an alias rather than putting TestCase in G224 module globals. Keeps exactly **25** declared new test methods and no production changes.
- **After hotfix:** expected focused **25/25** and curated **1025/1025** but **Windows retest PENDING**. Never claim PASS until owner sends updated log.

## Safe Windows retest

```powershell
git fetch origin
git switch feature/c16-g22-4-live-rate-reason-and-window-controls
git pull --ff-only
python -m unittest discover -s tests -p "test_c16_g224_live_rate_diagnostics.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
```

If these fail again, stop progression before granting Mic. G23 safety review/design MAY continue as non-executable offline documentation, but native microphone gesture input **must not** be activated until separate owner approval, voice engine lifecycle/threading audit, consent, STOP/F12 and failure-handling tests, and successful G22.4 retest.

Preserve untracked .env/user JSON, no `git clean`, `git reset --hard`, forced checkout, or bulk `git add`. G22.3 remains last full Windows automated PASS (1000/1000, 850/0, .NET SUCCESS).
