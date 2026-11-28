"""G24.2: frozen, allowlisted keyboard slot presets (NO OS imports).

Five saved slots hold one of these fixed shortcut IDs. Never interpret
arbitrary strings as keystrokes, scripts, scan codes or programs.
No system keys (Win), function keys (F9/F12), Alt chords, text typing,
or Ctrl+Alt+Delete. Input is sent only after existing gesture lease and
explicit session consent by a separate Windows backend.
"""
from __future__ import annotations

from types import MappingProxyType

KEYBOARD_ACTIONS = frozenset(f"keyboard_slot_{i}" for i in range(1, 6))
DEFAULT_SLOTS = ("none",) * 5
# Virtual-key codes. A combination is pressed in order and released in
# reverse order; this is an allowlist, NOT a customizable raw VK sequence.
CTRL = 0x11
SHIFT = 0x10
PRESETS = MappingProxyType({
    "none": (),
    "ctrl_c": (CTRL, 0x43),
    "ctrl_v": (CTRL, 0x56),
    "ctrl_x": (CTRL, 0x58),
    "ctrl_z": (CTRL, 0x5A),
    "ctrl_y": (CTRL, 0x59),
    "ctrl_a": (CTRL, 0x41),
    "ctrl_s": (CTRL, 0x53),
    "ctrl_f": (CTRL, 0x46),
    "ctrl_t": (CTRL, 0x54),
    "ctrl_shift_t": (CTRL, SHIFT, 0x54),
    "tab": (0x09,),
    "enter": (0x0D,),
    "space": (0x20,),
    "escape": (0x1B,),
    "up": (0x26,),
    "down": (0x28,),
    "left": (0x25,),
    "right": (0x27,),
})
# Key guard includes all potentially pressed modifier variants and F12.
PROTECTED_VKS = (0x10, 0x11, 0x12, 0x5B, 0x5C, 0x7B,
                 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5)
MIN_ACTION_COOLDOWN_MS = 1200


def keyboard_slot_index(action) -> int | None:
    if type(action) is not str or action not in KEYBOARD_ACTIONS:
        return None
    return int(action[-1]) - 1


def valid_slots(value) -> bool:
    return (type(value) in (tuple, list) and len(value) == 5 and
            all(type(item) is str and item in PRESETS for item in value))


def shortcut_keys(preset) -> tuple[int, ...] | None:
    """Never return a non-allowlisted or no-op chord as an action."""
    if type(preset) is not str or preset == "none":
        return None
    return PRESETS.get(preset)


def keyboard_rule_allowed(rule, slots) -> bool:
    index = keyboard_slot_index(getattr(rule, "action", None))
    return (index is not None and valid_slots(slots) and
            getattr(rule, "enabled", False) is True and
            getattr(rule, "trigger", False) is True and
            getattr(rule, "hold", False) is False and
            getattr(rule, "move_cursor", True) is False and
            shortcut_keys(slots[index]) is not None)
