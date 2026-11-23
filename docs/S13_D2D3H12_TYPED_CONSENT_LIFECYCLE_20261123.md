# S13-D2D3H.12 — Typed proposal / consent lifecycle: shadow consolidation

## H11 verified Windows handoff — 2026-11-23

The user has verified H11 on Windows:
- `python -m py_compile` succeeded on all H11 modules.
- **15/15** focused H11 tests passed.
- Full regression: **1,878 tests OK**, 2 skipped, no failures.
- The 35 fictional H10 inputs produced 4 direct read-only proposals
  marked `await_external_typed_approval`, 4 requests waiting for
  planner validation, 7 conversation-only, 16 ambiguity reviews,
  1 unsupported review, and 3 separate screen-policy routes.
- Every simulated H11 review had
  `authorization=not_granted` and `execution=not_performed`.

This proves the H11 *evaluation prototype* does not grant consent
on the Windows test cases. It does **not** verify the security of
production tool execution or natural-language classification.

## Why consolidate two H11 branches

There was also a separately developed experimental branch
`feature/s13-d2d3h11-typed-action-trace-audit` containing:
- `satou/evaluation/action_trace_h11.py`
- `scripts/audit_action_trace_h11.py`
- `tests/test_action_trace_s13_d2d3h11.py` (12 tests)

That branch independently modeled a fictional terminal approval event,
a bound SHA-256 checksum, simulated TTL, cancellation and replay
rules. Its tests had not been verified together with the typed action
contract branch. H12 **consolidates its three files** into a new
branch based on the now Windows-verified typed H11 contract. The
original code remains evaluation-only; no change is made to the real
permission system.

## New H12 bridge

H12 adds:
- `satou/evaluation/typed_trace_bridge_h12.py`
- `scripts/audit_typed_trace_h12.py`
- `tests/test_typed_trace_bridge_s13_d2d3h12.py` (11 new tests)

The bridge starts with H11 `assess_action_request` and, where needed,
accepts only an explicitly **fictional** planner payload that passes
H11's `attach_mock_planner_payload` validation.

The hypothetical trace must then have **exactly one** `propose`
event matching that H11 proposal: name, arguments, explanatory
reason and declared proposal origin (`router` or `model`).
Only then is the existing fake event trace audited for a sequence
of:

`propose -> terminal-typed YA -> matching fictional registry event`.

Expiry, cancellation, rejection, replay, other proposal bindings,
wrong tools, missing planner validation, voice F8, and LLM claims of
user consent all fail the simulated protocol consistency checks.

**Very important:** The trace event's `source="terminal"`,
`source="registry"`, and timestamps are user-supplied strings and
numbers in the test cases. They are **not authenticated**; anyone
can fabricate them. The SHA-256 checksum is unkeyed, so it is not a
security token either. Even a `trace_would_accept_sequence=True`
result is a fictional consistency result, NOT approval or proof that
a real user consented.

In every returned H12 result:
- `authorization="not_granted"`
- `execution="not_performed"`

The result has no `execute()` method and cannot be handed to a
production tool as a permission. Neither H11 nor H12 changes the
production registry, VoiceEngine, F8 behavior, terminal prompts or
screen-specific approval.

### Limitation worth keeping visible

A matching synthetic event sequence is NOT a trustworthy real
permission. Before eventual deployment, the action gateway must
obtain consent **directly at the trusted terminal/UI interaction
boundary**, bind approval to one immutable exact proposal and one
session, set expiry using a trusted monotonic clock, consume
authorization atomically, and never accept model output as consent.
It must also account for concurrency, restart and cancellation.
H12 does not implement those production controls.

## Run on Windows

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h12-consent-lifecycle-shadow

python -m py_compile satou/evaluation/action_trace_h11.py satou/evaluation/typed_trace_bridge_h12.py scripts/audit_action_trace_h11.py scripts/audit_typed_trace_h12.py tests/test_action_trace_s13_d2d3h11.py tests/test_typed_trace_bridge_s13_d2d3h12.py

python -m unittest discover -s tests -p "test_action_trace_s13_d2d3h11.py" -v
python -m unittest discover -s tests -p "test_typed_trace_bridge_s13_d2d3h12.py" -v
python -m unittest discover -s tests -q

python -m scripts.audit_action_trace_h11
python -m scripts.audit_typed_trace_h12
python -m scripts.audit_typed_trace_h12 --all
```

The target full regression is approximately **1,901 tests with
2 skipped**: H11 Windows baseline 1,878 plus 12 inherited
unverified trace tests and 11 new H12 bridge tests.
This is a target, **not yet a Windows-verified result**.

All audit texts and approvals are invented examples. The two
reporting scripts don't run Ollama or tools and don't read memory,
screenshots, files, or real terminal input. `--json` produces one
report printed to standard output.

## First Windows H12 run and test-fixture correction (2026-11-23)

The initial H12 validation ran **1,901 tests**, with **one ERROR**
(2 skipped). The focused bridge suite passed **11/11**; the inherited
H11 trace suite had **11/12** passing. The two offline audit CLIs
reported **18/18** and **16/16** fictional expected outcomes.

Root cause of the lone ERROR: in
`test_rejection_cancel_expiry_and_replay_never_pass`, the second
`propose` event reused a fixture with timestamp `0.0` **after**
a synthetic approval at `1.0`. The real trace auditor correctly
raised `ValueError("Malformed or out-of-order audit event")` for a
non-monotonic event sequence before testing duplicate proposals.
The test now constructs the second proposal at `1.5`, with the
final simulated execution at `2.0`. It also explicitly asserts the
intended `proposal_not_in_empty_state` violation. The existing
malformed-timestamp test still checks that non-monotonic inputs raise.

**Only the offline test fixture was changed.** The trace-auditor
validation, real user-consent path, registry and production code
were not relaxed or modified. Re-run the focused H11 trace test and
full regression on Windows; **do not mark H12 passed until those
results are observed**.

## Next phase: explicit trusted-origin design review before rollout

Only after this offline regression passes should a separate milestone
evaluate *actual* terminal/UI approval event provenance with a
realistic yet fully mocked execution adapter. That milestone needs
to test exactly-once consumption and concurrency, and verify existing
voice/screen handlers against the same invariant without changing
the default production settings.

Keep the user experience in mind: `abstain` must not mechanically
produce unnecessary clarification questions in companion chat.
This action-permission architecture does not, by itself, solve the
earlier dialogue naturalness/overly-short-response problems.
