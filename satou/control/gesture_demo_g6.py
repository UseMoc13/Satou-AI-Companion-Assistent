"""C16 Gesture G6: synthetic-only deterministic preview, no devices.

Runs only with --synthetic-demo. Never loads camera, tracking model, or mouse.
"""
from __future__ import annotations

import sys

from satou.control.exclusive_modes_c16 import (
    ControlMode, ExclusiveControl, NextStep,
)
from satou.control.gesture_intent_g6 import (
    GestureIntentPreview, NormalizedPoint,
)


def _fixture(pinched: bool) -> list[NormalizedPoint]:
    hand = [NormalizedPoint(0.5, 0.5) for _ in range(21)]
    hand[9] = NormalizedPoint(0.5, 0.75)
    hand[4] = NormalizedPoint(0.5, 0.4)
    hand[8] = NormalizedPoint(0.52 if pinched else 0.69, 0.4)
    return hand


def synthetic_demo(args: list[str] | None = None) -> int:
    args = sys.argv[1:] if args is None else args
    if args != ["--synthetic-demo"]:
        print("Usage: python -m satou.control.gesture_demo_g6 --synthetic-demo")
        print("[C16-G6] Webcam, pointer and cloud remain OFF.")
        return 2

    owner = ExclusiveControl()
    if owner.request(ControlMode.GESTURE) is not NextStep.START_NEW:
        print("[C16-G6] blocked")
        return 1
    lease = owner.acknowledge_started(ControlMode.GESTURE)
    engine = GestureIntentPreview()
    frames = [
        (100, [_fixture(False)]),
        (200, [_fixture(True)]),
        (450, [_fixture(True)]),
        (560, [_fixture(True)]),
        (650, [_fixture(False)]),
        (700, [_fixture(True)]),
        (980, [_fixture(True)]),
        (1150, [_fixture(True)]),
        (1260, []),
    ]
    counts: dict[str, int] = {}
    try:
        for timestamp, hands in frames:
            preview = engine.evaluate(hands, timestamp,
                                      control=owner, lease=lease)
            counts[preview.kind] = counts.get(preview.kind, 0) + 1
    finally:
        engine.reset()
        if owner.fail_closed() is NextStep.STOP_OLD:
            owner.acknowledge_stopped(ControlMode.GESTURE)

    # No frame, coordinate, image or personal data printed or persisted.
    print("[C16-G6] Local synthetic motion preview complete.")
    print(f"[C16-G6] frames={len(frames)}; "
          f"click_previews={counts.get('click_preview', 0)}; "
          f"move_previews={counts.get('move_preview', 0)}; "
          f"hold_previews={counts.get('hold_preview', 0)}; "
          f"paused={counts.get('paused', 0)}.")
    print("[C16-G6] Physical clicks=0; camera=OFF; "
          "PC Control=OFF; cloud=OFF.")
    return 0 if counts.get("click_preview", 0) == 2 else 1


if __name__ == "__main__":
    raise SystemExit(synthetic_demo())
