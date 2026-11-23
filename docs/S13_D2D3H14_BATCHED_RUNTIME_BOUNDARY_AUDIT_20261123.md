# S13-D2D3H14 — Batched real-handler testing, fast feedback

## Verified H13 Windows baseline

The owner verified H13 on Windows on 2026-11-23:
- All **18/18** H13 focused tests OK.
- Complete regression **1,919 tests OK (2 skipped)**.
- **13/13** fictional consent session audit cases matched their
  provisional protocol expectations.
- Two fictional cases consumed once under controlled callback
  conditions; every result remained
  `authorization=not_granted`, `execution=not_performed`.
- These were mock-injected approvals, NOT real authenticated consent.

## H14 changes: tests the **actual** application approval handlers

The user requested fewer repeated terminal commands and more tests
per iteration. H14 responds by **batching** several broader
production-path, fully mocked integration suites into one command.
It does NOT connect H11/H12/H13 evaluation components to real
VoiceEngine tool execution.

New regression suites:

| Suite | Cases/test methods | Actual path reviewed |
| --- | ---: | --- |
| `tests/test_h14_voice_s7_runtime.py` | 14 | `VoiceEngine._approve_voice_readonly_tool` |
| `tests/test_h14_voice_s10_runtime.py` | 16 | `VoiceEngine._approve_voice_structured_tool` |
| `tests/test_h14_cli_router_runtime.py` | 16 | `satou.cli.handle_command('/route ...')` |
| `tests/test_h14_batch_runner.py` | 7 | fast/full subprocess orchestrator |
| **Total** | **53** | Fully mocked integration/runner test methods |

Each test can have multiple `subTest` inputs (many more than 53
individual cases). All methods patch `SafeToolRegistry.execute`
before reaching a potentially executable operation. No user data,
mic, real tool invocation, model, app launch, or actual screen access
is used. The tests also exercise denial, dangerous tools,
invalid arguments, cancelled prompts, exceptions, read-only scopes,
screen-target escaping and consent boundaries.

H14 records important **observed** differences, even when tests pass:
- CLI `/route` calls `input(...).strip()`, so `" YA "` counts as
  `"YA"`. Voice S7/S10 require the **exact** `"YA"`.
- Existing S10 voice uses terminal input per proposal but does not
  bind and consume a trusted H13 session ticket. A caller that
  presents the same proposal twice and types `YA` twice can
  trigger two *separate* simulated execution calls.
- Existing CLI/S10 accept a validated relative `read_workspace_file`
  parameter. The H11 prototype is more restrictive on *model-supplied*
  paths because validating `../` is not proof the user actually
  requested that file.
- `/route` uses `input` without catching `EOFError`. A lost
  terminal may terminate that CLI command, although that failure
  does not itself execute a tool.

These are **review findings, not new regressions**. Do not mark
the runtime authorization policy as production-ready simply because
the test runner reports PASS. The security-relevant last two
items warrant dedicated policy and recovery testing before
introducing the H13 session mechanism into real execution.

## Fast automated batch testing

Run this from repository root on the H14 feature branch:

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h14-batched-runtime-boundary-audit

python -m py_compile scripts/run_h14_validation.py scripts/audit_h14_runtime_boundaries.py tests/test_h14_voice_s7_runtime.py tests/test_h14_voice_s10_runtime.py tests/test_h14_cli_router_runtime.py tests/test_h14_batch_runner.py

# Fast iteration: all 53 H14 tests ONCE plus 42 real-handler mock matrix cases
python -m scripts.run_h14_validation

# Full checkpoint: all ~1,972 regression tests ONCE plus H14 matrix
python -m scripts.run_h14_validation --mode full
```

The expected full regression after 53 new methods is approximately
**1,972 tests with 2 skips**. This is **not yet verified in Windows**.
Failing suites return a non-zero exit code and show the last 100 lines
of the error/traceback rather than flooding PowerShell with unrelated
test output. Success prints a short summary and the known review
findings. No tests are executed twice in `--mode full`.

Additional ways to inspect results:

```powershell
python -m scripts.audit_h14_runtime_boundaries --all
python -m scripts.run_h14_validation --mode full --json
```

The JSON output can be redirected to a local file if desired, but
does not save anything by default. The run reports timings and a
case summary; it does not generate an inaccurate quality percentage.
The complete audit matrix has **42 real-handler, mocked cases**:
27 typed response combinations (S7/S10/CLI) and 15 forbidden tool
cases. The 53 unit tests provide independent combinations,
including concurrency/permission cases inherited from H13.

## Acceptance gates

1. Fast batch passes, regression full passes, 42-case audit matches
   expected behavior; no missing mocks or uncontrolled I/O.
2. Approved cases invoke **only the mock**, once per manually
   confirmed invocation. Denied and invalid cases invoke zero tools.
3. Voice F8, model output, quoted action text and UI gesture are
   never treated as typed tool consent.
4. Screen inspection remains independently consent-gated; H14
   never accesses a real screen.
5. Review the four known policy variances explicitly. Different
   accepted approval formats and repeated proposals need a
   product decision, not a test-suite workaround.
6. No production `voice/engine.py`, `cli.py`, `registry.py`,
   `structured_router_s10.py` or `.env` changes in H14.

## Next work after H14

H15 should use results of the real-handler mock audit to design a
**trusted input provider and per-proposal single-use gateway**,
with a locally scoped, optional integration feature flag, TTL,
cancellation, session changes, concurrency, and path provenance
validation. Avoid deploying the injected H13 mock callback as
production authentication. Separately, measure real STT and
conversation naturalness (do not confuse high unit test counts with
end-user dialogue quality).

If tests fail, address H14 failures on the **same branch** before
creating H15 or integrating any runtime behavior.
