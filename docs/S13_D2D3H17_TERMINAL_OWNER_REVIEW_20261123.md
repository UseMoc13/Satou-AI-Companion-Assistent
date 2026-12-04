# S13-D2D3H.17 — Owner-thread terminal review and one-pass audits

## Windows-verified H16 handoff

The owner's latest Windows log (2026-11-23) confirms:
- 14/14 H16 integration tests OK after a JSON mock fixture fix.
- Fast H14–H16 suite: **122 tests OK** in 1.235 s.
- Full regression: **2,041 tests OK** in 33.156 s.
- All three independent mock audit matrices matched expectations:
  **42/42 H14**, **57/57 H15**, **120/120 H16**.
- H7–H13 historical no-execution invariants remained true.
- Historical H7–H10 synthetic labels still had 1/3/12/2
  respective mismatches. These are NOT defects in H16's unit suite.
- Default `SATOU_READ_FILE_PROVENANCE_GUARD_ENABLED=false`
  remains unchanged.

## Motivation

H13 already simulated a single-use, session-bound consent lifecycle,
but its callback could arbitrarily return `"YA"`. The H15 CLI
hardening uses direct Python `input()` but does not issue any
per-session one-use tickets. H17 creates an **offline bridge design
review** with direct owner-thread terminal input and atomic
in-memory consumption. It is **NOT production authentication**,
authorization, or a tool execution engine.

An `open_session()` call generates an opaque in-process session ID
and records the creating Python thread. An existing H11 read-only
proposal (only `system_status` or `workspace_files`, no args)
is bound to exact request text and a short-lived review ticket.
A separate call on the same owner thread invokes builtin
`input(prompt)`; there is no public `approve("YA")` function.
The input is allowed only once per ticket, with a pending/prompting/
approved/consumed/cancelled/denied/expired state machine. Cancellation
during a blocked input, closing a session, stale time, wrong text,
wrong proposal, and replay prevent simulated consumption.

All modifications to review state occur under an in-process
`threading.RLock` to ensure only one of many parallel consumers
can receive `consistent_once=True`.

**This is only a proof of protocol consistency.** Even
`consistent_once=True` returns a `ReviewReceipt` with
`authorization="not_granted"` and
`execution="not_performed"`. There is no method to call
`SafeToolRegistry.execute()`. A Python thread ID cannot prove
human identity, the interpreter may monkeypatch `input()`, a
session ID can be copied, the input prompt has no verifiable OS/UI
origin, and the in-memory store is neither persistent nor
distributed. No production CLI/VoiceEngine permission path imports
this evaluator. The module should never be wired to a real tool
using the boolean outcome alone.

## Added artifacts

- `satou/evaluation/terminal_owner_h17.py`:
  evaluation-only `TerminalOwnerReviewH17` with direct terminal
  input, exact session/request/proposal check, TTL and atomic
  fictional consumption.
- `tests/test_h17_terminal_owner_review.py`: 19 test methods,
  with multiple parameterized cases and 48 parallel consumers.
- `scripts/audit_terminal_owner_h17.py`: 24 independent
  fictional terminal response, interruption, cancellation, expiry,
  session and replay cases.
- `tests/test_h17_terminal_owner_audit.py`: five matrix-integrity
  and no-execution unit tests.
- `scripts/run_h17_validation.py`: fast/full/deep compact runner.
- `tests/test_h17_batch_runner.py`: five runner and audit-failure
  tests.
- Extend `scripts/run_h14_validation.py` with the new fast
  discovery pattern `test_h1[4567]_*.py`.

**29 new tests**. Inherited Windows-verified suite 2,041 plus
29 = **2,070 target full tests**; H14–H17 combined fast suite
122 + 29 = **151 target tests**. Four mock matrices:
42 + 57 + 120 + 24 = **243 cases**.

The H17 tests do not run a model, take a screenshot, record audio,
read real files or invoke any desktop tool. `input()` is patched
during tests. Test-runner output and each matrix use no real
permission actions.

## One-command Windows verification

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h17-terminal-owner-integration-audit

# Fast H14-H17 unit tests ONCE, plus all four mocked audit matrices:
python -m scripts.run_h17_validation

# Complete regression ONCE, all four matrices, H7-H13 historical replay:
python -m scripts.run_h17_validation --mode full --deep
```

If necessary, inspect targeted tests:

```powershell
python -m unittest discover -s tests -p "test_h17_*.py" -v
python -m scripts.audit_terminal_owner_h17 --all
```

For a machine-readable report:

```powershell
python -m scripts.run_h17_validation --mode full --deep --json
```

These are **target counts, not Windows-verified H17 results**.

## What H17 deliberately does not solve

1. It does not authenticate whether a human physically entered the
   token; the Python process and input source are still a trust
   assumption. Thread identity is not a secure identity provider.
2. It does not integrate the H13/H17 review into production
   registry execution; there is no live permission grant.
3. It does not resolve natural-language intent mismatches H7–H10.
4. It does not support model-selected file reads (even opt-in
   H16 path checks are only heuristic).
5. The review state can grow over a long session; it should not
   become a persistent service without bounded cleanup,
   concurrency and restart policies.

## Next milestone recommendation

Rather than stack another synthetic intent benchmark, build an
**independent real-utterance holdout** in H18: short, consented
locally collected transcripts or user-authored phrases, labeled
before evaluation and kept separate from rules/prompt tuning.
Measure action false positives, valid request recall, unnecessary
abstention, and companion reply naturalness independently.

For real deployment, conduct a separately scoped threat model and
approve an OS/UI-owned consent boundary with one-use tickets and
full end-to-end mocked integration before any live read access.
No evaluation result should be treated as production authentication.
