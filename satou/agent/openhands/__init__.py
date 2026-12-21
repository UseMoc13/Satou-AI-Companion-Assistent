"""OpenHands-facing adapters; Satou remains the authority for identity and permissions."""
from satou.agent.openhands.capability_discovery import CapabilityDiscovery, SkillDescriptor, ToolDescriptor
from satou.agent.openhands.personality_bridge import build_agent_instructions
from satou.agent.openhands.runtime_bridge import OpenHandsRuntimeBridge, RuntimeSession
from satou.agent.openhands.events import AgentUpdate, normalize_event
from satou.agent.openhands.sdk_factory import create_sdk_runtime_factory
from satou.agent.openhands.tool_adapter import SatouToolAdapter, ToolApprovalRequest, ToolApprovalRequired

__all__ = ["AgentUpdate", "CapabilityDiscovery", "OpenHandsRuntimeBridge", "RuntimeSession", "SkillDescriptor", "ToolDescriptor", "build_agent_instructions", "create_sdk_runtime_factory", "normalize_event", "SatouToolAdapter", "ToolApprovalRequest", "ToolApprovalRequired"]
