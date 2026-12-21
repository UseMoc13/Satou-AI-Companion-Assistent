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
- No Satou tools or skills are passed to OpenHands.
- Future tool adapters must route every invocation through Satou's permission gateway.
- File, webpage, tool, and third-party content remain untrusted data.
- Groq is used only by the explicit isolated smoke test at this stage.

## Local offline tests

    .\.venv-openhands\Scripts\python.exe -m unittest tests.test_openhands_sdk_factory -v
    python -m unittest discover -s tests -p "test_openhands_*bridge.py" -v
    python -m unittest discover -s tests -p "test_openhands_foundation.py" -v
    python -m unittest discover -s tests -p "test_openhands_groq_config.py" -v

## Satou tool adapter foundation

- `SatouToolAdapter` exposes metadata for only `system_status`, `workspace_files`, and `read_workspace_file`.
- Every execution is schema-validated, then requires an injected approval callback that returns exactly `True`; missing or denied approval fails closed.
- The adapter dispatches only through `SafeToolRegistry.validate()` and `SafeToolRegistry.execute()`; it does not expose handlers or grant permissions.
- This is an application-side adapter foundation, not yet an OpenHands SDK `ToolDefinition` registration or Capri runtime integration. The approval callback must be connected to the real Satou approval UI/gateway before live use.

## Next stage

1. Verify compact SDK compatibility.
2. Run one Groq smoke request and inspect latency.
3. Verify SDK close and persistence lifecycle.
4. Design explicit Satou-approved tool adapters and approval-gateway integration.
5. Connect the agent to Capri UI only after these checks pass.
