# Capri + OpenHands Foundation

## Scope in this commit

This branch adds the first integration foundation only:

- `satou.agent.openhands.personality_bridge.build_agent_instructions()` reuses the active Satou character prompt and appends an explicit untrusted-content and permission boundary.
- `CapabilityDiscovery` reads metadata from the existing `SafeToolRegistry` without executing handlers.
- Skill discovery reads only bounded `*/SKILL.md` files from explicitly supplied local roots and returns frontmatter name/description only. Skill bodies are not returned or executed.
- `OpenHandsRuntimeBridge` owns one injected conversation lifecycle, constrains workspaces to an approved root, serializes turns, and waits for active work before closing.
- `normalize_event()` converts selected SDK events into safe, bounded companion updates; unknown event payloads are ignored and observer errors cannot crash the run loop.
- `create_sdk_runtime_factory()` lazily constructs the real SDK `Agent` and `Conversation` from an explicitly supplied LLM. It persists sessions and enables only `FinishTool` by default (no terminal, file editor, MCP, or other execution tools). Capri instructions are appended through `AgentContext.system_message_suffix`, preserving the SDK base system prompt.
- Focused offline tests cover persona, tool/skill discovery, runtime lifecycle, workspace containment, and event normalization.

## Security and authority boundaries

- The SDK factory is implemented but not yet exercised against an installed SDK or live model. No OpenHands SDK dependency was added; the application must supply an explicitly configured SDK LLM instance and install the SDK in an isolated optional environment.
- No tool is exposed to an agent runtime by this bridge and no skill is executed. The injected factory must only construct an agent with a Satou-approved tool allowlist; do not pass the SDK built-in terminal/file-editor tools by default.
- Tool discovery is descriptive only. Existing callers remain responsible for approval and execution through Satou's permission gateway.
- Tool descriptors expose permission tier and side effects so Capri can explain capability limits accurately.
- Skill content is untrusted data. Discovery deliberately returns metadata only; a later skill loader must treat instructions as untrusted and must not grant tool access.
- No new cloud routing, network access, workspace write, screen capture, or PC action is enabled.

## Optional SDK environment verification

Keep OpenHands isolated from Satou's main virtual environment. From the repository root on Windows PowerShell:

```powershell
py -3.12 -m venv .venv-openhands
.\.venv-openhands\Scripts\python.exe -m pip install --upgrade pip
.\.venv-openhands\Scripts\python.exe -m pip install -r requirements-openhands.txt
.\.venv-openhands\Scripts\python.exe scripts/check_openhands_sdk.py
```

The check imports the SDK and verifies the public constructor signatures only. It does not call an LLM, read API keys, or enable execution tools. Do not activate this environment as Satou's default runtime.

## Local verification

Run from the repository root on Python 3.12:

```powershell
python -m unittest discover -s tests -p "test_openhands_*bridge.py" -v
python -m unittest discover -s tests -p "test_openhands_sdk_factory.py" -v
python -m unittest discover -s tests -p "test_openhands_foundation.py" -v
```

The tests have been added but have not yet been run on the owner's Windows environment. Continue with full regression and native desktop checks before treating this foundation as accepted.

## Next stage

1. Run the isolated SDK compatibility check above.
2. Add a separately configured, no-tool LLM smoke test with an explicit cost cap; do not put credentials in source control or the main environment.
2. Add a separately isolated runtime adapter with no implicit tool grants.
3. Define explicit allowlisted Satou tool adapters and bind each invocation to the existing approval/revocation model.
4. Add session/event translation so Capri can report progress and verified results.
5. Add curated skill manifests and a review/approval path before skill content is passed to an agent.
