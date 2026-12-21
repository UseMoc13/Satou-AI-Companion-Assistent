"""OpenHands-facing adapters; Satou remains the authority for identity and permissions."""
from satou.agent.openhands.capability_discovery import CapabilityDiscovery, SkillDescriptor, ToolDescriptor
from satou.agent.openhands.personality_bridge import build_agent_instructions

__all__ = ["CapabilityDiscovery", "SkillDescriptor", "ToolDescriptor", "build_agent_instructions"]
