# S13-D2D3H.13 — Session-bound single-use consent shadow

## Evidence from the latest Windows H12 handoff

The owner pulled the H12 test-fixture correction into
`feature/s13-d2d3h12-consent-lifecycle-shadow` and reran:

- Inherited H11 trace tests: **12/12 OK**
- Full regression: **1,901 tests OK, 2 skipped**
- Previously verified H12 bridge tests: 11/11 OK
- H11 and H12 synthetic trace audits had previously reported
  18/18 and 16/16 expected sequences. This does **not** authenticate
  approval origins or prove that a real tool was safely executed.

The H12 regression issue was a fictional proposal timestamp
going backwards after a prior approval. The test now uses monotonic
timestamps and verifies `proposal_not_in_empty_state`, preserving
the existing validation.

## H13 scope and essential limitations

H13 introduces **only** a new evaluation module,
`satou/evaluation/consent_session_shadow_h13.py`, with a thread-safe
in-memory state machine. It is not imported by Satou's production CLI
or VoiceEngine and contains **no real tool execution method**.

Inputs come from an H11 `ActionReview` whose proposal has already
passed the earlier read-only validation; H13 rechecks the exact
request against the existing H10/H11 assessment. Only
`system_status` and `workspace_files` are permitted in this
prototype. Even valid relative file reads are outside its scope
until a separate user-origin path grounding design is reviewed.

Key protocol properties tested:

- **Exact session and proposal binding**: the originating request
  text, immutable proposal, and session ID must all match.
- **Non-interchangeable sessions**: knowing a ticket from session A
  is not enough to act in session B.
- **Injected callback input**: the prototype calls a configured
  `read_terminal(ApprovalView)` function; it does not accept a
  fabricated `TraceEvent(source="terminal")` as proof.
- **Cancellation during a pending prompt**: the state is
  rechecked after the input callback returns, ensuring a
  cancellation or expiry cannot be undone by a late answer.
- **TTL using an injected monotonic clock**: expires at the exact
  deadline; backwards or invalid clock readings fail closed.
- **Single-use simulation**: consumption occurs under a Python
  `RLock` so parallel attempts cannot both consume the same ticket.
- **Immutable returned review**: even a successful simulated
  consumption has `authorization="not_granted"` and
  `execution="not_performed"`, with no tool callable.

### Critical trust distinction

The `read_terminal` callback in H13 is supplied by the *test
harness*. Anyone who can supply that callback can return `"YA"`
without a human. It is therefore **not authenticated user consent**.
The random ticket is an in-memory reference, not an authorization
credential. The injected monotonic clock is an offline simulation,
not a guaranteed trustworthy clock in production. The lock covers
only one process and is not a transactional distributed lock.

Neither a successful `ConsumeReview.consistent_once` nor a
`"YA"` returned by a mock input function permits
`SafeToolRegistry.execute()`. **Do not wire any H13 return
value to a real action**. Actual origin authentication, trusted
terminal/UI callback ownership, session closure, state persistence,
and correct integration into the running event loop are separate
unimplemented milestones.

No changes were made to H11/H12 evaluation files or to the
production model, voice confirmation, tool allowlist, memory,
avatar, cloud routing, screen access, .env or permissions.

## Added artifacts

- `satou/evaluation/consent_session_shadow_h13.py`:
  `ConsentSessionShadow`, `ApprovalView`, `ConsumeReview`
- `tests/test_consent_session_shadow_s13_d2d3h13.py`:
  **18 unit tests**, including real Python-thread interleavings,
  callback cancellation race, TTL boundaries, replay, session
  mismatch and no-execution mocking
- `scripts/audit_consent_session_h13.py`: **13 fictional
  scenarios** with human-readable summary and JSON mode.

## Windows validation

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h13-session-consent-atomic-shadow

python -m py_compile satou/evaluation/consent_session_shadow_h13.py scripts/audit_consent_session_h13.py tests/test_consent_session_shadow_s13_d2d3h13.py

python -m unittest discover -s tests -p "test_consent_session_shadow_s13_d2d3h13.py" -v
python -m unittest discover -s tests -q

python -m scripts.audit_consent_session_h13
python -m scripts.audit_consent_session_h13 --all
```

Target after 18 new tests is approximately **1,919 tests
(2 skipped)**, not yet verified on Windows. The CLI is read-only
and makes no real terminal input, model request, tool invocation,
screenshot or memory access. JSON:

```powershell
python -m scripts.audit_consent_session_h13 --json
```

## Next step after H13 is verified

Compare H13's in-process simulation against the existing **real**
`VoiceEngine._approve_voice_structured_tool` and
`VoiceEngine._approve_voice_readonly_tool` with mock input and mock
`SafeToolRegistry.execute`. Independently verify a trusted
terminal/UI input source, cancellation while prompting, single-use
consumption and exact parameter scope before considering any
integration. There must be no user-visible change in the Satou/Capri
production personality, STT/TTS, current models or computer-control
permissions from this evaluation milestone.
