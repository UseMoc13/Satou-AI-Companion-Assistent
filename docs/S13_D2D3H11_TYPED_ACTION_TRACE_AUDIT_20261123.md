# S13-D2D3H.11 — Typed intent/proposal/consent trace audit

## Verified Windows H10 handoff (2026-11-23)

The owner ran H10 on Windows and verified:

- Python module compilation succeeded.
- Focused H10 tests: **11/11 OK**.
- Complete regression: **1,863 tests OK, 2 skipped**.
- H10 synthetic disposition agreement: **33/35** (94.3%) with
  provisional labels only; 2 mismatches were non-executing
  `abstain` vs `no_route` disagreements.
- Retrospective H9 sample (the previous **same 53 examples**, NOT a
  new independent test): **18/22** legitimate candidates retained,
  **4/22** held back, **0/31** nonrequests promoted as candidates,
  **25/31** nonrequests abstained (the others had no route).

This is evidence that H10 is useful for candidate suppression on
these fictional messages. It is *not* evidence of general accuracy,
real-world speech intent, approval provenance, or production safety.
H10 remains evaluation-only.

## Existing real gates (reused, not replaced)

Source review of the current production code shows:

1. `satou/tools/structured_router_s10.py` proposes at most one
   typed `StructuredRoute`. It does not execute tools and keeps
   screen searches separate from local read-only requests.
2. `satou/tools/registry.py` allowlists only three read-only tools:
   `system_status`, `workspace_files`, `read_workspace_file`.
   Tool parameters are checked both at proposal validation and
   during real execution.
3. `satou/voice/engine.py` requires a **separate typed terminal
   approval** for permitted voice tool proposals. F8 confirms
   transcript contents, not tool execution. Screen queries follow
   their own, stronger existing target/YA flow.
4. `satou/evaluation/route_evidence_h10.py` produces an
   **experimental candidate/abstain/no_route** decision. It is
   not connected to the production router.

The H11 goal is to make the desired sequencing easy to inspect,
not to create another execution pathway.

## New H11 evaluation-only architecture

Files:

- `satou/evaluation/action_trace_h11.py` models immutable typed
  proposal and event records and verifies a fictional sequence:
  H10 `candidate` -> validated read-only proposal ->
  explicit typed `YA` -> same proposal at the simulated registry
  execution event. An `abstain`, `no_route`, or screen candidate
  cannot start this particular local-read trace. **No tool runs**.
- `scripts/audit_action_trace_h11.py` provides 18 fictional
  traces, with a read-only report. Cases include: correctly
  ordered read-only steps; transcript F8 vs typed consent; model
  merely claiming YA; no consent; rejection; cancellation;
  60-second expiry; replay; cross-message/parameter mismatch;
  quotes and compound-destructive requests; screen route
  separation; unknown tools; and overwritten proposals.
- `tests/test_action_trace_s13_d2d3h11.py` provides **12
  new offline tests**. The tests mock `SafeToolRegistry.execute`
  and model planning to confirm neither runs.

A deterministic SHA-256 digest associates the original message,
tool name, and sorted arguments for **change detection in the
review trace**. This digest is public/unkeyed and **must never be
treated as an authorization token**. A malicious caller can
construct matching digests.

CRITICAL LIMITATION: H11 event `source="terminal"` and
`source="registry"` are **claims in fictional trace data, not
authenticated origins**. A test trace can label any event
`terminal`. It is a protocol/specification audit, not a security
boundary. **Never route H11's `would_accept_execution` to a
real `execute()` call, or expose it as an approval API.**

### Why H11 is useful

The trace audit explicitly records denial when:

- a model or voice transcript claims the user said `YA`;
- the proposal is not a validated member of the read-only allowlist;
- the actual tool/arguments or originating message differ from the
  separately reviewed request;
- a previous proposal is cancelled, rejected, or expires;
- the same proposal is executed more than once;
- a keyword in quotation or a destructive compound phrase is
  mistaken for a real user action request;
- a screen command incorrectly enters the local-read pathway.

The synthetic auditor rejects the entire trace upon a violation;
the production event loop is **not changed**.

## Windows validation (H11)

```powershell
git fetch origin
git switch --track origin/feature/s13-d2d3h11-typed-action-trace-audit

python -m py_compile satou/evaluation/action_trace_h11.py scripts/audit_action_trace_h11.py tests/test_action_trace_s13_d2d3h11.py

python -m unittest discover -s tests -p "test_action_trace_s13_d2d3h11.py" -v
python -m unittest discover -s tests -q

python -m scripts.audit_action_trace_h11
python -m scripts.audit_action_trace_h11 --all
```

Based on 12 added tests, target full suite is approximately
**1,875 tests (2 skipped)**; this has **not yet been verified on
Windows**. For machine-readable audit results:

```powershell
python -m scripts.audit_action_trace_h11 --json
```

All example texts and approvals are fictional. The audit calls no
Ollama, microphone, audio, screenshot or PC tool and creates no
files or memory records. The `--all` flag prints only simulation
event summaries; it does not show private machine data.

## Production integration is NOT approved

Before a future integration into production code:

- Authenticate approval origin at the real terminal/UI input
  boundary. An event's string label or a SHA digest is inadequate.
- Bind any reviewed proposal to actual session, immutable arguments
  and a one-time state transition in a trusted event loop.
- Handle cancellation, expiry, replay and modification after
  consent, with no ability for untrusted LLM text to impersonate a
  signed UI/terminal action.
- Keep screen access, workspace file read, explicit typed CLI
  commands and visual UI paths independently permission-gated.
- Verify real VoiceEngine and CLI branches with mocks plus a
  separate holdout of naturally spoken negative and positive
  cases, and preserve rollback.
- Do not widen `SafeToolRegistry` or weaken existing `F8`,
  `TARGET` or `YA` consent requirements as part of this work.

`gemma3:4b`, the production prompt/personality, persistent
memory, GUI, STT/TTS and read-only tool permissions remain unchanged.
