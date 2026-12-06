# CTR-02D3D — Trusted chat launch approval continuation

## Scope

Connect the existing trusted Capri chat route to the CTR-02D3C registered-app launch adapter. This slice accepts only explicit Capri-prefixed typed chat requests for the built-in Notepad, Calculator, and Paint targets.

## Approval lifecycle

1. The existing deterministic suite parser prepares the exact launch command and registered-app scope.
2. The chat route checks current local mode, legacy tool grant, and exact per-command grant before asking for approval.
3. The trusted chat route runs on the VoiceEngine owner loop and publishes the local C3 confirmation prompt. It then returns immediately; the owner loop never waits for the modal decision. The prompt is bound to the original chat request, canonical `agent_desktop_launch` tool, and `app:<name>` scope.
4. A decision is handled on the owner loop. If an unrelated busy phase is active, the decision is retained and processed only after the owner returns to idle.
5. A denial, timeout, invalid binding, interruption, character/session change, or revoked approval does not dispatch.
6. An accepted decision yields the one-time handle to CTR-02D3C. The adapter consumes it, re-reads live grants, and calls the existing local executor.
7. The chat receives a result only after the executor returns a verifiable result.

## Safety properties

- Reuses the existing C3 approval bridge and ledger; no second consent store or approval UI is introduced.
- The model does not supply tool IDs, target names, paths, URLs, or executor arguments.
- Approval is request-, tool-, scope-, policy-, and time-bound and cannot be replayed.
- The approval prompt is never treated as proof of execution.
- The owner event loop is not blocked waiting for a modal decision.
- New chat/control interruption revokes the pending approval and clears the continuation.
- If a handle is minted but the owner/session/audit check fails before dispatch, the handle is revoked.
- No browser, shell, arbitrary executable, file path, workflow, screenshot, OCR, clipboard, voice, or gesture action is added.

## Validation

Focused tests cover exact request/scope binding, deferred decision handling, denial, mismatched approval IDs, interruption/revocation, and dispatch only after accepted approval. H36 CI also runs the D3C adapter and existing local-only tool regression suites.

Native desktop dialog and real application launch remain subject to user-machine validation before this PR should leave Draft.
