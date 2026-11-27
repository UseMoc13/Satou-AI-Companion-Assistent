"""C16 G19.3a: strict, local-only one-session gesture mapping snapshot.

This module has NO camera, input, OS automation, cloud or file I/O imports.
The parent Capri GUI validates its saved v1 mapping and passes a bounded
Base64(JSON) snapshot after an explicit G15 consent. Editing Settings after
START cannot mutate an active session.

Only existing G14 mouse/cursor/scroll and G22.1 strictly scoped XBUTTON
navigation primitives are eligible. Mic, keyboard, shell, arbitrary window
control, URL operations and arbitrary commands stay BLOCKED.
"""
from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
import json
from types import MappingProxyType

# G21.3: keep the exact old 13 IDs as a legacy subset and append only
# four new distinct poses. A 13-row v1 snapshot is upgraded in memory,
# never granted an action for the absent poses.
LEGACY_POSE_IDS = frozenset((
    "neutral_none", "open_palm", "fist", "thumb_index", "peace",
    "index_only", "thumb_only", "ring_only", "shaka", "ok",
    "horns", "ily", "cursor_only",
))
NEW_POSE_IDS = frozenset((
    "middle_only", "pinky_only", "thumb_index_middle", "index_middle_ring",
))
POSE_IDS = LEGACY_POSE_IDS | NEW_POSE_IDS
ALL_ACTION_IDS = frozenset((
    "none", "cursor_move", "pause_release", "left_click", "right_click",
    "left_hold", "right_hold", "drag", "scroll_universal", "scroll_up",
    "scroll_down", "middle_click", "forward", "backward",
    "capri_mic_hold", "keyboard_slot_1", "keyboard_slot_2",
    "keyboard_slot_3", "keyboard_slot_4", "keyboard_slot_5",
))
# Explicit bounded G14 mouse/scroll and G22.1 guarded XBUTTON navigation.
# Unsupported enabled Mic/keyboard/action rows block START before camera.
SUPPORTED_RUNTIME_ACTIONS = frozenset((
    "none", "cursor_move", "pause_release", "left_click", "right_click",
    "left_hold", "right_hold", "drag", "scroll_universal", "scroll_up", "scroll_down",
    "middle_click", "forward", "backward",
))
ROW_KEYS = frozenset((
    "PoseId", "ActionId", "Enabled", "TriggerMs", "HoldStartMs",
    "MaxHoldMs", "CooldownMs", "RepeatMs", "MoveCursor",
    "TriggerEnabled", "HoldEnabled",
))
MAX_SNAPSHOT_BYTES = 16384


@dataclass(frozen=True)
class PoseRule:
    pose: str
    action: str
    enabled: bool
    trigger: bool
    hold: bool
    move_cursor: bool
    trigger_ms: int
    hold_start_ms: int
    max_hold_ms: int
    cooldown_ms: int
    repeat_ms: int


@dataclass(frozen=True)
class MappingSnapshot:
    # A MappingProxyType instance is used at construction so no per-frame
    # reader can mutate or swap the active session's pose table.
    rules: object

    def for_pose(self, pose: str) -> PoseRule | None:
        return self.rules.get(pose)


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def _bounded_int(value, minimum: int, maximum: int) -> bool:
    return type(value) is int and minimum <= value <= maximum


def _parse_row(obj, *, permitted_mic_pose=None) -> PoseRule | None:
    if not isinstance(obj, dict) or set(obj) - ROW_KEYS:
        return None
    pose = obj.get("PoseId")
    action = obj.get("ActionId", "none")
    enabled = obj.get("Enabled", False)
    trigger = obj.get("TriggerEnabled", True)
    hold = obj.get("HoldEnabled", False)
    move = obj.get("MoveCursor", False)
    tm = obj.get("TriggerMs", 300)
    hm = obj.get("HoldStartMs", 400)
    mh = obj.get("MaxHoldMs", 3000)
    cd = obj.get("CooldownMs", 500)
    rm = obj.get("RepeatMs", 350)
    if (type(pose) is not str or pose not in POSE_IDS
            or type(action) is not str or action not in ALL_ACTION_IDS
            or any(type(x) is not bool for x in (
                enabled, trigger, hold, move))
            or not _bounded_int(tm, 20, 1500)
            or not _bounded_int(hm, 20, 1500)
            or not _bounded_int(mh, 500, 15000)
            or not _bounded_int(cd, 20, 2000)
            or not _bounded_int(rm, 150, 2000)
            or (enabled and not (trigger or hold))
            or (enabled and action not in SUPPORTED_RUNTIME_ACTIONS
                and not (action == "capri_mic_hold" and
                         pose == permitted_mic_pose and
                         not trigger and hold and not move))
            or (enabled and action == "capri_mic_hold"
                and (pose != permitted_mic_pose or trigger or
                     not hold or move or pose in (
                         "neutral_none", "open_palm", "cursor_only")))
            # A middle click is a single wheel-button DOWN+UP, NOT a hold
            # and NOT scroll_wheel. Unsupported hold must fail before START.
            or (enabled and action == "middle_click"
                and (not trigger or hold))
            # G22 navigation is one-shot mouse side-button only. Never
            # Hold or move the cursor; unknown foreground is blocked live.
            or (enabled and action in ("forward", "backward")
                and (not trigger or hold or move))
            # G21.2 Drag is a LEFT-DOWN + bounded pointer motion +
            # LEFT-UP. It is NEVER a Trigger click and must move cursor.
            # Disabled legacy drafts remain editable without auto-grants.
            or (enabled and action == "drag"
                and (trigger or not hold or not move))
            or (action in ("scroll_universal", "scroll_up", "scroll_down")
                and move)
            or (pose in ("open_palm", "neutral_none")
                and not (action == "pause_release" and enabled
                         and trigger and not hold and not move))
            or (pose == "cursor_only" and action not in (
                "none", "cursor_move", "pause_release"))):
        return None
    if enabled and action == "capri_mic_hold":
        # The mic action is handled by the separately consented pose-edge
        # detector, NOT by the OS mouse gesture dispatcher.
        return PoseRule(pose, "none", False, trigger, hold,
                        False, tm, hm, mh, cd, rm)
    return PoseRule(pose, action, enabled, trigger, hold,
                    move, tm, hm, mh, cd, rm)


def parse_mapping_snapshot(encoded: str, *, permitted_mic_pose=None) -> MappingSnapshot | None:
    """Never raise, never open camera/input, never read mutable disk config.

    Rejects oversized payloads, unknown/duplicate keys, unknown future
    schema, unsupported active action, invalid modes and protected release.
    This does not grant consent; the exact G15 typed approval remains required
    in gesture_runtime_g14.main before any camera/input.
    """
    if (type(encoded) is not str or not encoded
            or len(encoded) > 22000 or not encoded.isascii()):
        return None
    try:
        raw = base64.b64decode(encoded, validate=True)
        if not raw or len(raw) > MAX_SNAPSHOT_BYTES:
            return None
        document = json.loads(raw.decode("utf-8"),
                              object_pairs_hook=_unique_pairs)
        if (type(document) is not dict or set(document) != {
                "SchemaVersion", "Poses", "RuntimeEnabled"}
                or type(document["SchemaVersion"]) is not int
                or document["SchemaVersion"] != 1
                or document["RuntimeEnabled"] is not True
                or type(document["Poses"]) is not list
                or len(document["Poses"]) not in (
                    len(POSE_IDS), len(LEGACY_POSE_IDS))):
            return None
        if sum(type(row) is dict and row.get("Enabled") is True and
               row.get("ActionId") == "capri_mic_hold"
               for row in document["Poses"]) > 1:
            return None
        rows = [_parse_row(item, permitted_mic_pose=permitted_mic_pose)
                for item in document["Poses"]]
        if any(row is None for row in rows):
            return None
        if sum(row.enabled and row.action == "capri_mic_hold"
               for row in rows) > 1:
            return None
        rules = {row.pose: row for row in rows}
        ids = set(rules)
        if len(rules) != len(rows) or ids not in (
                POSE_IDS, LEGACY_POSE_IDS):
            return None
        if ids == LEGACY_POSE_IDS:
            # Strictly the complete older 13-ID set, never a truncated
            # arbitrary set. New poses default OFF with no OS action.
            for pose in NEW_POSE_IDS:
                rules[pose] = PoseRule(
                    pose, "none", False, True, False, False,
                    300, 400, 3000, 500, 350)
        return MappingSnapshot(MappingProxyType(rules))
    except (ValueError, TypeError, UnicodeError, binascii.Error,
            json.JSONDecodeError):
        return None
