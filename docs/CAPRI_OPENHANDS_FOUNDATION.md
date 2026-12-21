# Capri + OpenHands Foundation

## Scope in this commit

This branch adds the first integration foundation only:

- `satou.agent.openhands.personality_bridge.build_agent_instructions()` reuses the active Satou character prompt and appends an explicit untrusted-content and permission boundary.
- `CapabilityDiscovery` reads metadata from the existing `SafeToolRegistry` without executing handlers.
- Skill discovery reads only bounded `*/SKILL.md` files from explicitly supplied local roots and returns frontmatter name/description only. Skill bodies are not returned or executed.
- Focused offline tests cover Capri identity, unmanaged-character rejection, tool metadata, and safe skill metadata discovery.

## Security and authority boundaries

- This is not an OpenHands runtime integration yet. No OpenHands SDK dependency was added.
- No tool is exposed to an agent runtime and no skill is executed.
- Tool discovery is descriptive only. Existing callers remain responsible for approval and execution through Satou's permission gateway.
- Tool descriptors expose permission tier and side effects so Capri can explain capability limits accurately.
- Skill content is untrusted data. Discovery deliberately returns metadata only; a later skill loader must treat instructions as untrusted and must not grant tool access.
- No new cloud routing, network access, workspace write, screen capture, or PC action is enabled.

## Local verification

Run from the repository root on Python 3.12:

```powershell
python -m unittest discover -s tests -p "test_openhands_foundation.py" -v
```

The tests have been added but have not yet been run on the owner's Windows environment. Continue with full regression and native desktop checks before treating this foundation as accepted.

## Next stage

1. Audit OpenHands SDK/API version and supported runtime lifecycle for Python 3.12.
2. Add a separately isolated runtime adapter with no implicit tool grants.
3. Define explicit allowlisted Satou tool adapters and bind each invocation to the existing approval/revocation model.
4. Add session/event translation so Capri can report progress and verified results.
5. Add curated skill manifests and a review/approval path before skill content is passed to an agent.
