"""S11-B: standard-library, read-only validation for local avatar PNG sprite strips.

Artwork is user-supplied under workspace/avatar/{chibi,full}/.
The voice/desktop bridge never accepts manifest paths as commands.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import struct

MAX_MANIFEST_BYTES = 16_384
MAX_PNG_BYTES = 16 * 1024 * 1024
MAX_PNG_PIXELS = 8_388_608
MAX_SHEET_WIDTH = 8192
MAX_SHEET_HEIGHT = 4096
STATES = frozenset({"idle", "recording", "processing", "confirming", "speaking"})
_SAFE_FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.png$")
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


class SpriteManifestError(ValueError):
    """A local asset failed schema, path, size or PNG header validation."""


def _positive_integer(value: object, minimum: int, maximum: int, name: str) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise SpriteManifestError(f"invalid_{name}")
    return value


def png_dimensions(path: Path) -> tuple[int, int]:
    """Validate PNG IHDR safely before letting the Windows GUI decode it."""
    if path.is_symlink() or not path.is_file():
        raise SpriteManifestError("missing_or_linked_png")
    size = path.stat().st_size
    if size < 33 or size > MAX_PNG_BYTES:
        raise SpriteManifestError("invalid_png_file_size")
    with path.open("rb") as handle:
        head = handle.read(33)
    if (head[:8] != _PNG_MAGIC or head[8:12] != b"\x00\x00\x00\x0d"
            or head[12:16] != b"IHDR"):
        raise SpriteManifestError("invalid_png_header")
    width, height = struct.unpack(">II", head[16:24])
    if head[24] != 8 or head[25] != 6:
        raise SpriteManifestError("expected_8_bit_rgba_png")
    if (width < 1 or height < 1 or width > MAX_SHEET_WIDTH
            or height > MAX_SHEET_HEIGHT or width * height > MAX_PNG_PIXELS):
        raise SpriteManifestError("invalid_png_dimensions")
    return width, height


def validate_sprite_manifest(folder: Path) -> dict[str, object]:
    """Return a checked manifest; no writes, network requests or image decoding."""
    folder = Path(folder)
    manifest_path = folder / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise SpriteManifestError("missing_manifest")
    if manifest_path.stat().st_size > MAX_MANIFEST_BYTES:
        raise SpriteManifestError("oversized_manifest")
    def reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise SpriteManifestError("duplicate_manifest_property")
            result[key] = value
        return result

    try:
        data = json.loads(
            manifest_path.read_text(encoding="utf-8"),
            object_pairs_hook=reject_duplicate_keys,
        )
    except (ValueError, UnicodeError) as exc:
        raise SpriteManifestError("invalid_manifest_json") from exc
    if type(data) is not dict or set(data) != {
        "schema_version", "frame_width", "frame_height",
        "anchor_x", "anchor_y", "animations",
    }:
        raise SpriteManifestError("invalid_manifest_fields")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise SpriteManifestError("unsupported_manifest_version")
    width = _positive_integer(data["frame_width"], 1, 2048, "frame_width")
    height = _positive_integer(data["frame_height"], 1, 2048, "frame_height")
    _positive_integer(data["anchor_x"], 0, width, "anchor_x")
    _positive_integer(data["anchor_y"], 0, height, "anchor_y")
    animations = data["animations"]
    if (type(animations) is not dict or not animations
            or "idle" not in animations or set(animations) - STATES):
        raise SpriteManifestError("invalid_animation_states")
    for name, spec in animations.items():
        if type(spec) is not dict or set(spec) != {"file", "frames", "fps"}:
            raise SpriteManifestError("invalid_animation_fields")
        filename = spec["file"]
        if type(filename) is not str or not _SAFE_FILE.fullmatch(filename):
            raise SpriteManifestError("invalid_sprite_filename")
        frames = _positive_integer(spec["frames"], 1, 64, "frames")
        _positive_integer(spec["fps"], 1, 30, "fps")
        image_width, image_height = png_dimensions(folder / filename)
        if image_width != width * frames or image_height != height:
            raise SpriteManifestError("sprite_sheet_dimensions_mismatch")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate local Satou sprite sheets")
    parser.add_argument("folder", nargs="?", default="workspace/avatar/chibi")
    args = parser.parse_args(argv)
    try:
        manifest = validate_sprite_manifest(Path(args.folder))
    except (SpriteManifestError, OSError) as exc:
        print(f"[Satou Avatar] INVALID: {exc}")
        return 1
    print("[Satou Avatar] OK: "
          f"{manifest['frame_width']}x{manifest['frame_height']} frame, "
          f"{len(manifest['animations'])} animation state(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
