# S13-D2D3H.12 — Single-use consent lease (simulation only)

## H11 handoff verified on Windows

The user's H11 branch `feature/s13-d2d3h11-typed-action-contract` has
**15/15 focused tests OK**, **1,878 full regression tests OK
(2 skipped)**, and a reproducible offline audit of 35 fictional
H10 messages:

| H11 stage | Cases |
| --- | ---: |
| `await_external_typed_approval` | 4 |
| `await_validated_planner` | 4 |
| `conversation_only` | 7 |
| `review_ambiguity` | 16 |
| `review_unsupported` | 1 |
| `separate_screen_policy` | 3 |

Every stage retained `authorization=not_granted` and
`execution=not_performed`. These are tests of design boundaries,
not end-to-end safety certification.

There is also a separate experimental branch named
`feature/s13-d2d3h11-typed-action-trace-audit` in GitHub. It
contains a *stateless trace consistency auditor* for hypothetical
events, unkeyed digests and reported sources. That sibling branch
was **not merged** into H12 and no Windows validation was assumed.
H12 takes a different step: a stateful, one-session, one-use in-memory
simulation on top of the **Windows-verified typed-contract** branch.

## New simulated lease

`satou/evaluation/single_use_consent_h12.py` provides a tiny
ephemeral state machine with these stages:

```
H11 immutable deterministic read-only review
    |
    v
pending --[mock terminal "YA"]--> approved_simulated
    |                               |
    | [cancel/expiry/reject]         | [matching request, review and session]
    v                               v
terminal state                 consumed_simulated
                                   |
                                   +-- repeated consumption denied
```

Each prepared synthetic ticket is bound to:

- one **fictional session identifier** (1–100 ASCII characters);
- exactly one original, unchanged user sentence;
- exactly one H11 validated `ActionReview` record;
- one existing deterministic literal read-only proposal:
  `system_status` or `workspace_files`;
- one bounded, injected monotonic-time window (1–300 seconds;
  60 seconds by default);
- at most one in-memory consumption.

A ticket cannot be consumed before mock approval, after expiry,
after cancellation, in another session, with another request/proposal,
or a second time. A live pending ticket blocks duplicate
`prepare` for the same session. Handles are generated with
`secrets.token_urlsafe` but **not logged by the CLI**, saved to
a database, or sent to the LLM.

The simulation refuses all planner-supplied proposals, even if
their format passes H11 validation: they need a separate
user-utterance -> selected tool grounding review first. It
also refuses quotes, unsupported requests, desktop file
modifications, destructive actions and screen requests. Screen
inspection keeps its own existing consent boundary.

### Critical limitations

1. The `MockTerminalReceipt(text="YA", claimed_channel="mock_terminal")`
   object is **forgeable by any code** with access to the module.
   The source label is NOT authenticated. An attacker inside the
   process could create this receipt. Tests explicitly demonstrate
   that fact.
2. Synthetic timestamps and session keys are caller-provided.
   They are NOT a trusted clock or authenticated UI session.
3. `consume_for_audit` only changes a Python object to
   `consumed_simulated`; it never invokes `SafeToolRegistry.execute`,
   `VoiceEngine` or any operating system action. Even the valid
   simulation leaves `real_authorization=False` and
   `real_execution=False`.
4. This prototype does NOT claim a production authorization API,
   cryptographic security or semantic intent understanding.
   **Do not import or use it as an action permit in production.**

Future production code must obtain real terminal/UI provenance
directly inside a trusted event loop, bind it to a single exact
read-only proposal and terminal session, use a trusted monotonic
clock, and revalidate the existing registry at execution. Avoid
letting model output, STT text, or F8 produce that consent.

## Files introduced

- `satou/evaluation/single_use_consent_h12.py` — simulated
  single-use state machine; deliberately has no execute method
- `scripts/audit_single_use_consent_h12.py` — 15 fictional
  deterministic scenario traces, no exposed tickets
- `tests/test_single_use_consent_s13_d2d3h12.py` — 18 mocked
  tests covering expiry, spoofable source labels, one-use,
  immutable request scope, cross-session mismatch, cancellation,
  invalid input, lack of planner execution and CLI reporting

No production dispatcher, registry, voice, UI, personality,
LLM, memory, OCR, tools or `.env` files were changed.

## Windows test commands

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h12-single-use-consent-simulation

python -m py_compile satou/evaluation/single_use_consent_h12.py scripts/audit_single_use_consent_h12.py tests/test_single_use_consent_s13_d2d3h12.py

python -m unittest discover -s tests -p "test_single_use_consent_s13_d2d3h12.py" -v
python -m unittest discover -s tests -q

python -m scripts.audit_single_use_consent_h12
python -m scripts.audit_single_use_consent_h12 --all
```

Target after 18 added tests: approximately **1,896 total tests,
2 skipped**, pending local Windows confirmation. JSON report:

```powershell
python -m scripts.audit_single_use_consent_h12 --json
```

The audit uses only fictional text, never reads personal memories,
never asks a real user for consent, does not call Ollama, and does
not execute or write tools/files. A passing result only verifies
the behavior of the *simulated* lease.

## Roadmap decision after H12

If the simulation works on Windows, the next step should not be
an automatic production rollout. Review actual trusted
terminal/UI callback boundaries with a carefully limited
read-only integration plan. Keep the user-visible tool approval
separate from transcript F8 and conversational phrases.

The primary Satou/Capri companion goal (natural, grounded dialogue,
personality, context continuity, avoiding repetitive questions)
has not been improved by H8–H12 safety audits; return to
held-out **response-quality** evaluation in a parallel dialogue
workstream before shipping new personality or prompt changes.
