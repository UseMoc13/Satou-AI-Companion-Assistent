# CTR-02D — Single-command pre-dispatch gate

## Status

This is the first runtime-gate foundation for CTR-02D. It is a pure Python
owner-side authorization/dispatch boundary with injected local adapters. It is
**not yet connected to Capri chat, voice, dock, or the existing local tool
router**. Do not describe normal Capri commands as end-to-end integrated.

## Contract

`dispatch_authorized_command(...)` accepts only a canonical intent, the
original request ID and source, an owner-validated scope, a fresh
`PermissionContext` provider, and an owner-owned synchronous dispatcher.

For `one_shot` and `fresh` policies:

1. The opaque C3 handle is consumed against the exact tool, request ID, scope,
   policy version, mode, and expiry.
2. The gate reads a fresh `PermissionContext` after consumption.
3. Request ID, source, scope, and absence of caller-supplied approval evidence
   are checked.
4. CTR-02C2 re-evaluates live consent, legacy group grant, command-specific
   grant, scope, approval evidence, and policy version.
5. Only an allowed decision reaches one synchronous dispatcher call.

For `standing_grant` policies, an approval handle is rejected and the same
fresh context/policy evaluation is required.

The returned status is `dispatched`, not `verified` or `completed`: a
dispatcher returning only proves that the local dispatch callback returned.
The executor's own verified receipt must determine whether the action worked.

## Deliberate limits

- `plan` policies return `plan_executor_required`. The gate does not flatten a
  workflow into a single approval or dispatch it as one opaque action.
- No target resolver, permission store, UI, IPC, or executor is created here.
- The caller must obtain `ValidatedScope` from a trusted local target
  validator, never from model output.
- The caller's context provider must re-read the authoritative
  `capri_local_tool_consent_h36c7b.py` live state and exact command grant.
- The caller must dispatch only the canonical registered intent and must not
  reinterpret model text, paths, URLs, or targets inside the callback.
- A consumed one-shot approval is intentionally burned if the subsequent live
  permission check fails. It cannot be replayed after consent changes.
- Existing CTR-02A/B alias resolution, C3 UI bridge, legacy H36/C7B routing,
  ChatPanel SafeToolRegistry, and PC Control action paths are not modified by
  this foundation.

## Validation

The focused test module covers one-shot consume-before-context ordering,
single dispatch, live revocation, command-grant mismatch, missing approval,
scope mismatch without consuming the rightful handle, request binding,
workflow rejection, dispatch exceptions, and invalid context providers.

Run locally:

```bat
py -3.12 -m unittest tests.test_capri_command_runtime_ctr02 -v
```

The H36 workflow compiles this module and runs its focused tests on Windows
and Ubuntu. A passing gate test suite does not prove desktop UI-to-executor
integration; that requires a later CTR-02D wiring stage and native end-to-end
tests.
