"""Offline smoke test for the pinned OpenHands SDK + Satou read-only tool binding.

No network, API key, or destructive tool is used. The approval callback is an
explicit test-only confirmation for a local system_status read.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from openhands.sdk.tool import resolve_tool

from satou.agent.openhands.sdk_tool_binding import create_sdk_tool_binding
from satou.agent.openhands.tool_adapter import SatouToolAdapter
from satou.tools.registry import SafeToolRegistry


def main() -> int:
    with TemporaryDirectory(prefix="satou-openhands-tool-") as tmp:
        registry = SafeToolRegistry(Path(tmp))
        adapter = SatouToolAdapter(
            registry,
            confirm_preview=lambda preview: True,
            available=lambda: True,
        )
        binding = create_sdk_tool_binding(adapter)
        executor = None
        try:
            resolved = resolve_tool(binding.tool_spec, None)
            if len(resolved) != 1:
                raise RuntimeError(f"Expected one resolved tool, got {len(resolved)}")
            tool = resolved[0]
            executor = tool.executor
            action = tool.action_type(tool_id="system_status", arguments={})
            observation = executor(action)
            if observation.is_error or '"os"' not in observation.text:
                raise RuntimeError(f"Unexpected tool observation: {observation.text}")
            print("PASS: SDK Tool spec resolved to one session-bound executor.")
            print("PASS: Satou approval gateway authorized a read-only system_status call.")
            print("PASS: SDK executor returned a structured observation.")
        finally:
            if executor is not None:
                executor.close()
            binding.close()

        try:
            resolve_tool(binding.tool_spec, None)
        except Exception as exc:
            if type(exc).__name__ not in {"UnknownSessionToken", "PermissionError"}:
                raise
            print("PASS: closed session token is rejected during tool resolution.")
        else:
            raise RuntimeError("Closed session token unexpectedly resolved.")

    print("PASS: OpenHands-Satou SDK tool smoke test completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
