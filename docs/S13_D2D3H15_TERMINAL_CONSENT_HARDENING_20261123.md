# S13-D2D3H.15 — Fail-closed terminal consent, batched integration regression

## Verified H14 handoff (Windows, 2026-11-23)

The latest Windows PowerShell logs confirm:
- `python -m scripts.run_h14_validation`:
  **61/61 unit tests OK in 0.906 s**, and **42/42** mocked
  actual-handler audit cases matched.
- `python -m scripts.run_h14_validation --mode full --deep`:
  **1,980 regression tests OK in 29.109 s**, and 42/42
  actual-handler mock cases matched; historic H11/H12/H13 fictional
  protocol checks all matched.
- Historic H7-H10 synthetic classification discrepancies remain:
  H7 11/12, H8 34/37, H9 41/53, H10 33/35.
- No real mouse, microphone, LLM, screen, file or PC tool action was
  executed in the H14 integration audit. These numbers do not prove
  human consent authentication.

## H15 scope — first safe production boundary improvement

H14 exposed four review findings. H15 **fixes two narrow
terminal-input issues** and keeps two larger architecture
issues explicitly open.

H15 introduces `satou/tools/terminal_confirmation_s15.py`.
`require_exact_terminal_token(prompt, expected=...)` uses direct
builtin `input()`, accepts only exact `YA` or `TARGET`, and
returns False if terminal input raises `EOFError`, `OSError`, or
`KeyboardInterrupt`.

The production `satou/cli.py` paths updated are:
- `/route` read-only proposal: exact `YA` only, without
  `.strip()`. All terminal-loss exceptions are denial.
- `/route` screen target: exact `TARGET` only, without
  `.strip()`, followed by the *existing independent* `/screen find`
  confirmation (which remains unchanged). Terminal loss while
  entering that nested screen flow now returns safely.
- `/ask` read-only plan: exact `YA` only, with the same
  fail-closed behavior.

`YA `, ` YA`, `ya`, `F8`, a statement from an LLM and a
simulated `source="terminal"` event are **not** consent.
Actual voice S7/S10 already required exact `YA`; H15 makes
CLI read-only approval formatting consistent with voice.

**Compatibility impact:** CLI users who typed `YA` surrounded by
spaces must now type exactly `YA`. This is an intentional
narrow tightening of existing permission gates.

The existing read-only allowlist and its validation are unchanged.
All production `/screen find`, `/screen capture`, `/tool` and
other commands retain their earlier independent behavior.
There is **no** new tool, new auto-execution, AI decision override,
background process or permission grant.

## Batched tests and 57-case matrix

New test modules:

| Test module | Test methods |
| --- | ---: |
| `test_h15_terminal_consent_runtime.py` | 13 |
| `test_h15_terminal_matrix_audit.py` | 5 |
| `test_h15_batch_runner.py` | 5 |
| **H15 additions** | **23** |

These contain parameterized dozens of synthetic variations (mixed
case, whitespace, emoji-like control messages, malformed data,
terminal interruptions, forged tool proposals, and screen handoff).
A new standalone `scripts/audit_h15_terminal_matrix.py` compares
**57** real CLI handler cases under mocked inputs:
16 strings × 3 paths (`/route`, `/ask`, `/route` screen)
plus 3 terminal failure classes × 3 paths.

H15 preserves all **61 H14 tests** as regression coverage. The new
`scripts.run_h15_validation` runner has:

- `fast`: **H14 + H15 tests together in ONE Python unittest process**
  plus 42 H14 runtime audit cases and 57 H15 terminal cases.
- `full --deep`: **entire project test suite once**, both mock
  audits, and seven historical H7–H13 reviews. Test discovery
  does not run the fast suite again.
- Clear terminal summaries, elapsed time and the last failure
  lines only if something failed.
- `--json` for a one-document structured report.

The expected new full regression count is **2,003 tests**
(1,980 H14 + 23 H15, normally 2 skipped) and fast H14+H15
**84 tests**. These are **targets pending owner Windows validation**.

## Windows commands — one command per phase

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h15-terminal-consent-failclosed

python -m scripts.run_h15_validation
python -m scripts.run_h15_validation --mode full --deep
```

For the complete mocked 57-case audit:

```powershell
python -m scripts.audit_h15_terminal_matrix --all
```

`--json` is supported for automated review. No command in the
recommended test flow performs an actual PC action. All tests mock
`SafeToolRegistry.execute`, terminal input, screen handoff and LLM.

## Critical remaining questions — not production consent certification

1. **Trusted origin**: direct Python `input()` is a terminal
   prompt, but it is not a cryptographic attestation that a
   particular human physically entered the token. A compromised
   process can still replace `input`.
2. **Single use**: the H13 thread-safe session ticket remains
   evaluation-only, and is *not* wired to VoiceEngine or CLI
   production. Two distinct terminal approvals on an old event
   still allow two separate mock execution calls.
3. **Path provenance**: `read_workspace_file` permits validated
   relative paths, but a valid path does not prove that the user
   originated the requested filename rather than a model inventing
   it. No new file restrictions are added in H15.
4. **Dialogue intent**: false positives and false negatives in
   historical H7–H10 corpora remain open. H15 does NOT deploy the
   H8–H10 shadow eligibility rules into the real dispatcher.
5. **Screen paths beyond /route**: other explicit screen CLI
   commands still have their independent `input(...).strip()`
   approval UX; their normalization is a separate policy decision.
   H15 only standardizes the /route screen *TARGET* stage.

Next milestone: H16 trust-boundary integration plan with a
**trusted UI/terminal owner and proposal-specific, session-bound,
single-use authorization**, mock-tested against concurrent
VoiceEngine events and source-grounded relative paths. Keep that
feature opt-in and isolated until it can be proven end to end.
Natural companion dialogue and STT should be evaluated separately.
