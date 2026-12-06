# CTR-02D3C — One-shot registered-app launch adapter

## Scope

This slice adds an owner-side adapter for exactly one command family: explicit
Capri chat requests to launch one of the three built-in test applications:
Notepad, Calculator, or Paint.

It is deliberately not connected to ordinary chat dispatch yet. The trusted
local UI approval bridge must first display the exact app target and record the
user decision. A later integration slice will connect that lifecycle to the
owner event loop without blocking it.

## Security contract

- Requires an explicit Capri prefix and the deterministic local suite parser.
- Accepts only `agent_desktop_launch` with exactly one target.
- Target allowlist is closed to Notepad, Calculator, and Paint.
- Creates a `ValidatedScope(registered_app, app:<name>)` from that local parse.
- Does not mint approval. The caller must provide the opaque C3 handle returned
  by VoiceEngine after trusted local UI confirmation.
- CTR-02D consumes the handle atomically and binds request, tool, scope, policy
  version, approval mode, and expiry.
- Re-reads local mode, terms, legacy category consent, and exact command grant.
- Calls the existing local executor, which independently rechecks request-level
  permission and selected target identity.
- No model-generated target, shell, URL, arbitrary path, workflow, browser,
  screenshot, OCR, clipboard, physical input, or voice/gesture route is added.
- Approval is one-shot; replay, wrong target, stale grant, or unavailable state
  fails closed.

## Not included

- No new Settings grant is enabled.
- No approval dialog changes.
- No chat/voice/dock dispatch integration.
- No claim of verified app launch based only on the adapter's dispatch receipt.
