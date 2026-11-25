#!/usr/bin/env python3
"""Audit locally supplied Capri PNG sheets against the C# clip registry.

Usage:
  python scripts/audit_capri_sprite_contract.py --zip assets.zip
  python scripts/audit_capri_sprite_contract.py --sprites workspace/avatar/packs/capri-desktop/third_party/capri-desktop/assets/sprites

Only stdlib is used; no image modification or external network access.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import struct
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CS = ROOT / "apps/satou-desktop/CapriDesktopAnimations.cs"
MAPPING = ROOT / "docs/capri_sprite_mapping.json"
# All source families whose native shape was checked in the user's assets.zip.
SHAPES = {
    "idle": (60, 116, 384), "idle_blink": (8, 116, 384),
    "idle_blink_glitch": (8, 116, 384),
    "perch": (60, 196, 384), "perch_blink": (8, 196, 384),
    "perch_blink_glitch": (8, 196, 384),
    "perch_talk": (60, 196, 384), "perch_music": (60, 196, 384),
    "perch_glitch": (10, 288, 384), "perch_leave": (12, 288, 384),
    "perch_arrive": (14, 288, 384),
    "laydown": (60, 372, 250), "laydown_blink": (8, 372, 250),
    "laydown_blink_glitch": (8, 372, 250),
    "laydown_talk": (60, 372, 250), "laydown_sleep": (60, 372, 250),
    "laydown_glitch": (10, 440, 250),
    "laydown_leave": (12, 440, 250),
}
NATIVE_PAIRS = tuple(SHAPES)
IGNORED_BY_RUNTIME = {"blink_glitch.png", "click.png", "face.png", "form.png"}


def main() -> int:
    ap = argparse.ArgumentParser()
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--zip", type=pathlib.Path)
    source.add_argument("--sprites", type=pathlib.Path)
    args = ap.parse_args()
    registry = CS.read_text(encoding="utf-8")
    clips = dict(re.findall(
        r'\["([^"]+)"\]\s*=\s*new\("([^"]+\.png)"', registry))
    if not clips:
        raise RuntimeError("Could not parse CapriDesktopAnimations.Clips")

    if args.zip:
        with zipfile.ZipFile(args.zip) as archive:
            available = {
                pathlib.PurePosixPath(n).name: archive.read(n)
                for n in archive.namelist()
                if n.startswith("assets/sprites/") and n.lower().endswith(".png")
            }
    else:
        available = {p.name: p.read_bytes() for p in args.sprites.glob("*.png")}
    errors = []

    mapping = json.loads(MAPPING.read_text(encoding="utf-8"))
    if mapping.get("schema_version") != 1:
        errors.append("Unsupported sprite mapping schema")
    rules = mapping["rules"]
    if (rules["standing"]["normal_direction"], rules["standing"]["flipped_direction"]) != (-1, 1):
        errors.append("Standing facing contract changed unexpectedly")
    if (rules["surface"]["normal_direction"], rules["surface"]["flipped_direction"]) != (1, -1):
        errors.append("Surface facing contract changed unexpectedly")
    for family, details in mapping["families"].items():
        if family not in SHAPES:
            errors.append(f"Mapping family not audited in SHAPES: {family}")
            continue
        expected_frames, width, height = SHAPES[family]
        if (details["frames"], details["cell_width"], details["cell_height"]) != (
                expected_frames, width, height):
            errors.append(f"Mapping grid disagrees with audited shape: {family}")
        for field, key in (("normal", family), ("flipped", family + "_flipped")):
            filename = details.get(field)
            if filename is not None and clips.get(key) != filename:
                errors.append(f"Mapping / C# registry disagreement: {key} -> {filename}")
    for family in SHAPES:
        if family not in mapping["families"]:
            errors.append(f"Audited family missing from mapping: {family}")
    for family, (count, width, height) in SHAPES.items():
        for suffix in ("", "_flipped"):
            key = family + suffix
            file = key + ".png"
            if file not in available:
                if suffix == "":
                    errors.append(f"Missing required sprite: {file}")
                continue
            if key not in clips:
                errors.append(f"Native sprite not registered: {file}")
            blob = available[file]
            if blob[:8] != b"\x89PNG\r\n\x1a\n" or len(blob) < 24:
                errors.append(f"Invalid PNG: {file}")
                continue
            w, h = struct.unpack(">II", blob[16:24])
            if (w, h) != (count * width, height):
                errors.append(
                    f"Wrong grid {file}: got {w}x{h}; "
                    f"expected {count}x{width}x{height}")
    for key, file in clips.items():
        if file not in available:
            errors.append(f"Registered but missing locally: {key} -> {file}")
    unused = sorted(set(available) - set(clips.values()) - IGNORED_BY_RUNTIME)
    print(f"Local PNGs: {len(available)} | Registry clips: {len(clips)}")
    print(f"Other supplied unregistered files: {', '.join(unused) or '(none)'}")
    if errors:
        print("\nFAIL\n" + "\n".join(" - " + e for e in errors))
        return 1
    print("PASS — sprite registry and audited native grid dimensions match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
