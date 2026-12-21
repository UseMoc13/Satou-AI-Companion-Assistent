# Capri + OpenHands Foundation

## Current scope

This branch provides an isolated OpenHands SDK foundation for a future Capri task-agent integration.

- The Satou/Capri personality bridge appends an explicit untrusted-content and permission boundary.
- Capability discovery reads metadata from the existing SafeToolRegistry without executing handlers.
- Skill discovery returns frontmatter metadata only; skill bodies are not executed.
- OpenHandsRuntimeBridge constrains workspaces to an approved root and serializes turns.
- The SDK factory uses the supplied Satou instructions as the complete system prompt instead of appending them to OpenHands' large default coding-agent prompt.
- The default SDK factory enables no user tools; only FinishTool is enabled. Explicit tool specs must be passed by the caller.
- Each run is limited to 3 agent iterations and a $0.02 SDK budget ceiling. Provider-side limits remain authoritative.

## Groq configuration

- Model: openai/gpt-oss-120b
- Base URL: https://api.groq.com/openai/v1
- API key: GROQ_API_KEY environment variable
- API mode: Chat Completions
- Maximum output: 512 tokens
- SDK retries: disabled for the initial smoke test

The earlier Groq error reported an 8,000 TPM ceiling and a rejected request of 13,485 tokens. Retrying an unchanged oversized request cannot solve that limit. The compact system prompt reduces default prompt overhead, and output is capped at 512 tokens.

## Isolated installation

Keep OpenHands isolated from Satou's main virtual environment. Run from the repository root in PowerShell:

    py -3.12 -m venv .venv-openhands
    .\.venv-openhands\Scripts\python.exe -m pip install --upgrade pip
    .\.venv-openhands\Scripts\python.exe -m pip install -r requirements-openhands.txt
    .\.venv-openhands\Scripts\python.exe scripts/check_openhands_sdk.py
    .\.venv-openhands\Scripts\python.exe scripts/smoke_openhands_satou_tool.py

Set the key only in the current PowerShell process, then run the no-tool smoke test:

    $env:GROQ_API_KEY = "YOUR_GROQ_API_KEY"
    .\.venv-openhands\Scripts\python.exe scripts/smoke_openhands_groq.py

Never paste the key into chat or commit it. The smoke test sends one short message and enables no terminal, editor, MCP, browser, screen capture, or PC-control tools.

## Security boundaries

- This integration is not yet wired into Capri's normal chat/task runtime.
- File, webpage, tool, and third-party content remain untrusted data.
- Groq is used only by the explicit isolated smoke test at this stage.
- The SDK tool catalog is process-global in the pinned SDK; it stores only the SDK tool class, never a session adapter or approval callback.
- SessionAdapterRegistry binds each adapter behind a cryptographically random opaque token. Only the token is placed in serialized SDK Tool parameters.
- The SDK ToolDefinition factory resolves the token into a per-conversation executor lease. Unknown or closed tokens fail closed.
- The bridge now accepts an `on_close` cleanup callback. Pass `binding.close` when constructing it; cleanup runs exactly once on normal close, even if SDK runtime close raises, and also runs if runtime construction fails.
- The SDK executor independently releases its lease when the SDK closes the executor.
- The SDK tool invokes SatouToolAdapter only. Validation, availability checks, one-shot approval, and execution remain inside Satou's existing permission gateway.
- The initial tool definition accepts one allowlisted read-only tool identifier and its arguments. It does not enable write, screen capture, browser, external, or PC-control capabilities.
- An offline SDK smoke script resolves the registered Tool spec, executes only system_status through the gateway-backed adapter, and verifies that a closed token cannot be resolved again.

## Local offline tests

    python -m unittest tests.test_openhands_tool_adapter -v
    python -m unittest tests.test_openhands_foundation -v
    python -m unittest tests.test_openhands_sdk_factory -v
    python -m unittest tests.test_openhands_groq_config -v
    python -m unittest tests.test_openhands_session_adapter_registry -v
    python -m unittest tests.test_openhands_runtime_bridge -v

## Satou tool adapter and permission gateway

- SatouToolAdapter exposes metadata for only system_status, workspace_files, and read_workspace_file.
- Production integration should use the one-shot ToolPermissionGateway preview path, with an explicit preview-confirmation callback and an availability callback.
- The exact validated preview is shown to the host. Only an exact True confirmation approves it; the gateway rechecks availability and consumes approval once.
- A denied, stale, unavailable, or unapproved preview cannot fall back to direct registry execution.
- The legacy approval callback remains for isolated adapter tests.

## Next stage

1. Wire the binding cleanup callback into the concrete runtime construction path.
2. Connect preview confirmation to the actual Capri/Satou approval UI.
3. Run approval, denial, cross-session isolation, and close-lifecycle tests against the installed SDK.
4. Connect the agent to Capri UI only after these checks pass.
