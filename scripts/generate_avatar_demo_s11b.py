"""Create original procedural Satou DEMO sprites without third-party assets/Pillow.

Run manually from repo root: python scripts/generate_avatar_demo_s11b.py
Writes only workspace/avatar/<mode> (ignored by Git). Existing art is
never overwritten unless the user explicitly passes --overwrite.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
import zlib

STATES = ("idle", "recording", "processing", "confirming", "speaking")
FRAME_COUNT = 4


def _paint_ellipse(canvas: bytearray, width: int, height: int,
                   bounds: tuple[float, float, float, float],
                   color: tuple[int, int, int, int]) -> None:
    left, top, right, bottom = bounds
    rx = (right - left) / 2
    ry = (bottom - top) / 2
    if rx <= 0 or ry <= 0:
        return
    cx, cy = (left + right) / 2, (top + bottom) / 2
    x0, x1 = max(0, int(left)), min(width, int(right) + 1)
    y0, y1 = max(0, int(top)), min(height, int(bottom) + 1)
    for y in range(y0, y1):
        dy = ((y + .5 - cy) / ry) ** 2
        if dy > 1:
            continue
        for x in range(x0, x1):
            if ((x + .5 - cx) / rx) ** 2 + dy <= 1:
                o = (y * width + x) * 4
                canvas[o:o + 4] = bytes(color)


def _draw_frame(width: int, height: int, state: str, frame: int) -> bytes:
    pixels = bytearray(width * height * 4)
    sx, sy = width / 160.0, height / 200.0
    bob = (-2 if frame in (1, 2) else 0)

    def shape(x0, y0, x1, y1, color):
        _paint_ellipse(
            pixels, width, height,
            (x0 * sx, (y0 + bob) * sy, x1 * sx, (y1 + bob) * sy), color,
        )

    skin = (246, 210, 198, 255)
    hair = (75, 65, 105, 255)
    jacket = (66, 65, 96, 255)
    shirt = (222, 213, 230, 255)
    accent = {
        "idle": (90, 150, 170, 255),
        "recording": (52, 179, 121, 255),
        "processing": (231, 177, 70, 255),
        "confirming": (203, 118, 184, 255),
        "speaking": (65, 181, 215, 255),
    }[state]
    # Every layer is original programmatic geometry, independent of Capri art.
    shape(56, 146, 76, 194, jacket)
    shape(87, 146, 107, 194, jacket)
    shape(45, 116, 115, 174, jacket)
    shape(66, 120, 94, 152, shirt)
    shape(35, 117, 54, 154, skin)
    shape(106, 117, 125, 154, skin)
    shape(28, 18, 132, 130, hair)
    shape(39, 31, 121, 126, skin)
    shape(20, 43, 48, 142, hair)
    shape(112, 43, 140, 142, hair)
    shape(53, 15, 107, 57, hair)
    # Brows and blinking.
    eyes_closed = state == "idle" and frame == 3
    if eyes_closed:
        shape(52, 92, 69, 95, accent)
        shape(91, 92, 108, 95, accent)
    else:
        shape(55, 83, 68, 108, accent)
        shape(92, 83, 105, 108, accent)
        shape(59, 86, 64, 91, (255, 255, 255, 255))
        shape(96, 86, 101, 91, (255, 255, 255, 255))
    if state == "speaking":
        shape(75, 110, 87, 116 + (frame % 3) * 3, (139, 68, 86, 255))
    elif state == "processing":
        shape(76, 116, 87, 118, (139, 68, 86, 255))
    else:
        shape(75, 112, 87, 115, (139, 68, 86, 255))
    return bytes(pixels)


def _chunk(tag: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def _encode_png(width: int, height: int, frames: list[bytes]) -> bytes:
    strip_width = width * len(frames)
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # PNG filter method: None
        a = y * width * 4
        b = a + width * 4
        for frame in frames:
            raw.extend(frame[a:b])
    header = struct.pack(">IIBBBBB", strip_width, height, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" +
            _chunk(b"IHDR", header) +
            _chunk(b"IDAT", zlib.compress(raw, level=6)) +
            _chunk(b"IEND", b""))


def generate(folder: Path, *, mode: str = "chibi",
             overwrite: bool = False) -> list[Path]:
    if mode not in {"chibi", "full"}:
        raise ValueError("mode must be chibi or full")
    width, height = (160, 200) if mode == "chibi" else (320, 400)
    outputs = [folder / (state + ".png") for state in STATES]
    outputs.append(folder / "manifest.json")
    if not overwrite and any(file.exists() for file in outputs):
        raise FileExistsError("Avatar assets exist. Use --overwrite only for demo files.")
    folder.mkdir(parents=True, exist_ok=True)
    animations = {}
    for state in STATES:
        frames = [_draw_frame(width, height, state, i)
                  for i in range(FRAME_COUNT)]
        (folder / (state + ".png")).write_bytes(_encode_png(width, height, frames))
        animations[state] = {
            "file": state + ".png", "frames": FRAME_COUNT,
            "fps": 12 if state in {"speaking", "recording"} else 6,
        }
    manifest = {
        "schema_version": 1,
        "frame_width": width, "frame_height": height,
        "anchor_x": width // 2, "anchor_y": height - 5,
        "animations": animations,
    }
    (folder / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8",
    )
    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate original local demo avatar")
    parser.add_argument("--mode", choices=("chibi", "full"), default="chibi")
    parser.add_argument("--overwrite", action="store_true",
                        help="Replace only the demo sprite filenames in workspace/avatar/<mode>")
    args = parser.parse_args()
    folder = Path("workspace") / "avatar" / args.mode
    try:
        files = generate(folder, mode=args.mode, overwrite=args.overwrite)
    except (OSError, ValueError) as exc:
        print(f"[Satou Avatar] Tidak menulis aset: {exc}")
        return 1
    print(f"[Satou Avatar] Demo {args.mode} dibuat di {folder} ({len(files)} file).")
    print("Buka ulang GUI atau gunakan menu 'Reload local sprites'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
