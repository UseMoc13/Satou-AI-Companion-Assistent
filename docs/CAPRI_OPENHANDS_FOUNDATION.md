# Capri + OpenHands Foundation

## Current scope

This branch provides an isolated OpenHands SDK foundation for a future Capri task-agent integration.

- The Satou/Capri personality bridge appends an explicit untrusted-content and permission boundary.
- Capability discovery reads metadata from the existing SafeToolRegistry without executing handlers.
- Skill discovery returns frontmatter metadata only; skill bodies are not executed.
- OpenHandsRuntimeBridge constrains workspaces to an approved root and serializes turns.
- The SDK factory uses the supplied Satou instructions as the complete system prompt instead of appending them to OpenHands' large default coding-agent prompt. This reduces prompt overhead for Groq's on-demand TPM ceiling.
- The agent receives no user tools; only FinishTool is enabled. Security-risk and action-summary additions are disabled because this smoke-test stage has no executable tools.
- Each run is limited to 3 agent iterations and a $0.02 SDK budget ceiling. Provider-side limits remain authoritative.

## Groq configuration

- Model: openai/gpt-oss-120b
- Base URL: https://api.groq.com/openai/v1
- API key: GROQ_API_KEY environment variable
- API mode: Chat Completions
- Maximum output: 512 tokens
- SDK retries: disabled for the initial smoke test

The user's current Groq error states an 8,000 TPM ceiling and a rejected request of 13,485 tokens. Retrying the unchanged request cannot solve a single-request oversize error. The compact system prompt removes OpenHands' large default coding-agent instructions, and output is capped at 512 tokens. The SDK's max_input_tokens field is documented as currently unused, so this implementation does not rely on it.

## Isolated installation

Keep OpenHands isolated from Satou's main virtual environment. Run from the repository root in PowerShell:

    py -3.12 -m venv .venv-openhands
    .\.venv-openhands\Scripts\python.exe -m pip install --upgrade pip
    .\.venv-openhands\Scripts\python.exe -m pip install -r requirements-openhands.txt
    .\.venv-openhands\Scripts\python.exe scripts/check_openhands_sdk.py

Set the key only in the current PowerShell process, then run one no-tool request:

    $env:GROQ_API_KEY = "YOUR_GROQ_API_KEY"
    .\.venv-openhands\Scripts\python.exe scripts/smoke_openhands_groq.py

Never paste the key into chat or commit it. The smoke test sends one short message, "halo", and enables no terminal, editor, MCP, browser, screen capture, or PC-control tools.

## Security boundaries

- This integration is not yet wired into Capri's normal chat/task runtime.
- No OpenHands SDK tools or skills are enabled by the current SDK factory.
- File, webpage, tool, and third-party content remain untrusted data.
- Groq is used only by the explicit isolated smoke test at this stage.
- The SDK tool catalog is process-global in the pinned SDK; session-bound adapters must not be stored in a shared mutable global tool instance.\n- `SessionAdapterRegistry` now binds adapters behind cryptographically random opaque tokens. Only tokens are suitable for serialized SDK tool parameters; adapter objects and approval callbacks remain process-local.\n- Leases are reference-counted, idempotently releasable, and invalidated immediately when their session closes. Unknown or closed tokens fail closed. This registry is a security primitive; it is not yet wired into an SDK `ToolDefinition`.

## Local offline tests

    python -m unittest tests.test_openhands_tool_adapter -v
    python -m unittest tests.test_openhands_foundation -v
    python -m unittest tests.test_openhands_sdk_factory -v
    python -m unittest tests.test_openhands_groq_config -v\n    python -m unittest tests.test_openhands_session_adapter_registry -v

## Satou tool adapter and permission gateway

- `SatouToolAdapter` exposes metadata for only `system_status`, `workspace_files`, and `read_workspace_file`.
- The adapter now supports Satou's existing one-shot `ToolPermissionGateway`: the host supplies an availability check and a preview-confirmation callback.
- The exact validated preview is passed to the host for display. Only an exact `True` confirmation approves it; the gateway rechecks availability and consumes approval once.
- Execution then goes through the gateway exactly once. A denied, stale, unavailable, or unapproved preview cannot fall back to direct registry execution.
- The legacy callback path remains for isolated unit tests; production integration should use the gateway-backed preview path.
- This is still an application-side adapter foundation, not yet an OpenHands SDK `ToolDefinition` registration or Capri runtime integration. No live tool is exposed to the Groq smoke test.

## Next stage

1. Add SDK-specific tool definitions using the session token registry without putting session-bound adapters into the global registry.
2. Verify per-conversation executor creation and cleanup against the pinned SDK.
3. Connect preview confirmation to the actual Capri/Satou approval UI.
4. Run local SDK tests for approval, denial, cross-session isolation, and close lifecycle.
5. Connect the agent to Capri UI only after these checks pass.
