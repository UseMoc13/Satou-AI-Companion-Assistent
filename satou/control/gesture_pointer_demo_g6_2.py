"""C16-G6.2 synthetic-only desktop pointer preview demo.

No OS coordinates read, no webcam or system input. Screen 3200x1080 with a
negative left origin is fabricated and never used as a real desktop target.
"""
from __future__ import annotations

import sys

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl, NextStep
from satou.control.gesture_intent_g6 import GesturePreview
from satou.control.gesture_pointer_mapping_g6_2 import (
    ScreenRect, map_pointer_preview,
)


def synthetic_demo(args: list[str] | None = None) -> int:
    args = sys.argv[1:] if args is None else args
    if args != ["--synthetic-demo"]:
        print("Usage: python -m satou.control.gesture_pointer_demo_g6_2 --synthetic-demo")
        return 2
    owner = ExclusiveControl()
    if owner.request(ControlMode.GESTURE) is not NextStep.START_NEW:
        return 1
    lease = owner.acknowledge_started(ControlMode.GESTURE)
    bounds = ScreenRect(-1280, 0, 3200, 1080)
    samples = (
        GesturePreview("move_preview", "open", 0.12, 0.12),
        GesturePreview("hold_preview", "pinch_start", 0.5, 0.5),
        GesturePreview("hold_preview", "pinch_pending", 0.5, 0.5),
        GesturePreview("click_preview", "pinch_confirmed", 0.5, 0.5),
        GesturePreview("move_preview", "open", 0.88, 0.88),
        GesturePreview("paused", "no_hand"),
    )
    counts: dict[str, int] = {}
    try:
        for event in samples:
            mapped = map_pointer_preview(event, bounds,
                                         control=owner, lease=lease)
            counts[mapped.kind] = counts.get(mapped.kind, 0) + 1
            if mapped.kind not in (
                    "pointer_preview", "hold_preview",
                    "pinch_candidate", "paused"):
                return 1
    finally:
        if owner.fail_closed() is NextStep.STOP_OLD:
            owner.acknowledge_stopped(ControlMode.GESTURE)
    print("[C16-G6.2] synthetic screen-space preview completed.")
    print(f"[C16-G6.2] frames={len(samples)}; "
          f"pointer_previews={counts.get('pointer_preview', 0)}; "
          f"hold_previews={counts.get('hold_preview', 0)}; "
          f"pinch_candidates={counts.get('pinch_candidate', 0)}; "
          f"paused={counts.get('paused', 0)}.")
    print("[C16-G6.2] Webcam=OFF; OS mouse moves=0; physical clicks=0; cloud=OFF.")
    return 0 if counts.get("pinch_candidate") == 1 else 1


if __name__ == "__main__":
    raise SystemExit(synthetic_demo())
