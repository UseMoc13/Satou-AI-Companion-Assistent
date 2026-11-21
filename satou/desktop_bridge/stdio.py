"""Run a private, tool-free desktop GUI preview bridge over stdin/stdout.

This is NOT the normal Satou voice or AI runtime. It performs no file writes,
app control, screenshot, microphone access, Ollama calls or network operations.
"""
from __future__ import annotations

import sys
from typing import TextIO

from .protocol import (
    AvatarSettings, MAX_MESSAGE_BYTES, ProtocolError, event, parse_request,
)


def run_bridge(instream: TextIO, outstream: TextIO) -> int:
    avatar = AvatarSettings()

    def send(kind: str, request_id: str, payload: dict[str, object]) -> None:
        outstream.write(event(kind, request_id, payload) + "\n")
        outstream.flush()

    send("bridge.ready", "system", {
        "preview_only": True,
        "permissions": [],
        "avatar": avatar.as_payload(),
    })
    # Bounded reads prevent oversized input from allocating arbitrary memory.
    while True:
        line = instream.readline(MAX_MESSAGE_BYTES + 1)
        if line == "":
            return 0
        if not line.endswith("\n") and len(line.encode("utf-8")) > MAX_MESSAGE_BYTES:
            # Discard the rest of this line before accepting the next request.
            while line and not line.endswith("\n"):
                line = instream.readline(MAX_MESSAGE_BYTES + 1)
            send("bridge.error", "system", {"code": "invalid_size"})
            continue
        try:
            req = parse_request(line)
        except ProtocolError as exc:
            send("bridge.error", "system", {"code": str(exc)})
            continue
        if req.type == "bridge.ping":
            send("bridge.pong", req.request_id, {"alive": True})
        elif req.type == "avatar.preview":
            assert req.avatar is not None
            avatar = req.avatar
            send("avatar.snapshot", req.request_id, avatar.as_payload())
        elif req.type == "bridge.shutdown":
            send("bridge.stopped", req.request_id, {})
            return 0


if __name__ == "__main__":
    raise SystemExit(run_bridge(sys.stdin, sys.stdout))
