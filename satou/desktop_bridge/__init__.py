"""Read-only, local desktop companion preview bridge.

This package does not own AI turns, voice capture, screen reads, or tool permissions.
"""
from .protocol import AvatarSettings, ProtocolError, parse_request

__all__ = ["AvatarSettings", "ProtocolError", "parse_request"]
