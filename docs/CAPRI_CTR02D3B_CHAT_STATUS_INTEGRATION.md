# CTR-02D3B — trusted Capri chat integration for system status

## Scope
Connect exactly one read-only command, `system_status`, from the existing
trusted Capri typed-chat owner path to the CTR-02D3A adapter and CTR-02D
pre-dispatch gate.

The integration is placed in the existing
`capri_local_tool_routing_h36c7b.try_route` path after its existing
character, local mode, category grant, and intent checks. It does not create
a second chat handler or alter the generic worker for other tools.

## Runtime behavior
- Only the already-resolved `system_status` intent takes this new branch.
- The original user text, trusted local source label `text`, and GUI-owned
  chat request ID are passed to the D3A adapter.
- Current Settings are supplied by an owner-side provider, not model output.
- D3A rechecks live local mode/terms, legacy category grant, and exact
  individual command grant, then invokes the fixed local registry tool.
- The result passes through the existing strict `safe_result` contract and
  the existing natural-language formatter before being shown as local output.
- A denied or malformed command is handled locally and does not fall through
  to Groq/Qwen as if it had inspected the PC.

## Explicit non-goals
- Voice transcript and dock direct-command entry points are not connected.
- No other local tool is routed through CTR-02D in this slice.
- No model-generated tool call, arbitrary argument, target, URL, path, shell,
  gesture, screenshot, OCR, clipboard, UI interaction, or workflow is added.
- No permission is enabled or broadened by this change.

## Tests
The focused integration tests verify successful local routing, denial without
model fallback, and that research requests do not enter the command runtime.
