"""C16 G10.1: zero-device synthetic Gesture status feed for UI development.

This is NOT a camera/cursor launcher. It produces only fixed whitelisted
status JSON, suitable for testing desktop status parsing without permissions.
"""
from __future__ import annotations

import sys
from satou.control.gesture_runtime_status_g101 import LocalGestureStatusObserver


def synthetic_statuses() -> tuple[str, ...]:
    events: list[str] = []
    status = LocalGestureStatusObserver(events.append)
    status.begin(consent_confirmed=True, lease_valid=True, lock_held=True)
    status.stable()
    status.observe_gate(status="paused", reason="waiting_for_hand")
    status.observe_gate(status="armed", reason="first_open_frame")
    status.observe_gate(status="moved", reason="bounded_motion")
    status.observe_gate(status="paused", reason="reacquiring_hand")
    status.observe_gate(status="armed", reason="first_open_frame")
    status.stop("emergency_f12")
    status.cleaned_up(released=True)
    return tuple(events)


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args != ["--synthetic"]:
        print("Usage: python -m satou.control.gesture_status_demo_g101 --synthetic")
        print("[C16-G10.1] Camera OFF; cursor OFF; no permissions granted.")
        return 2
    for event in synthetic_statuses():
        print("[C16-G10.1] " + event)
    print("[C16-G10.1] synthetic_only; camera=OFF; cursor_moves=0; cloud=OFF.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
