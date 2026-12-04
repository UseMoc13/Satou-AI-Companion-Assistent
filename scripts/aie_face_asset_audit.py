"""AIE-01: read-only local audit of the owner-selected face ZIP.

No extraction, installation, network, or modification of existing body sprites.
PNG header validation and SHA-256 inventory, not a full decode/render test.
"""
import argparse
import hashlib
import json
import stat
import struct
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

EYES = """angry blink bored_1 bored_2 cross default dizzy excited flirty happy
heart laugh loading look_down look_down_left look_down_right look_left look_right
look_up look_up_left look_up_right offline roll sad scared sleepy smug sparkle
spiral squint static surprised suspicious suspicious_2 suspicious_3 target
warning x_1 x_2""".split()
MOUTHS = """bite closed frown grin half laugh open pout round smile smirk tongue wide""".split()
EXPECTED = {f"eyes_{name}.png" for name in EYES} | {
    f"mouth_{name}.png" for name in MOUTHS
}
PREFIX = "capri_sprites_eyemouth/sprites/eyes_mouth/"
MAX_ARCHIVE = 32 * 1024 * 1024
MAX_IMAGE = 1024 * 1024
MAX_TOTAL = 16 * 1024 * 1024


def audit(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > MAX_ARCHIVE:
        raise ValueError("missing or oversized archive")
    entries = {}
    total = 0
    with ZipFile(path) as archive:
        infos = archive.infolist()
        if len(infos) > 128:
            raise ValueError("too many archive entries")
        seen = set()
        for info in infos:
            name = info.filename
            parts = PurePosixPath(name).parts
            if (name in seen or name.startswith("/") or "\\" in name or
                    ".." in parts or ":" in name or
                    stat.S_ISLNK(info.external_attr >> 16)):
                raise ValueError("unsafe or duplicate archive member")
            seen.add(name)
            if info.is_dir():
                continue
            if not name.startswith(PREFIX):
                # README, CSV and preview are not runtime image assets.
                if name not in {
                    "capri_sprites_eyemouth/sprites/README.txt",
                    "capri_sprites_eyemouth/sprites/sprite_rects.csv",
                    "capri_sprites_eyemouth/sprites/_preview_eyes_mouth.png",
                }:
                    raise ValueError("unexpected non-face archive member")
                continue
            asset = name[len(PREFIX):]
            if asset not in EXPECTED or asset in entries:
                raise ValueError("unexpected or duplicate face asset")
            if not 0 < info.file_size <= MAX_IMAGE:
                raise ValueError("invalid asset size")
            total += info.file_size
            if total > MAX_TOTAL:
                raise ValueError("face inventory exceeds budget")
            with archive.open(info) as stream:
                data = stream.read(MAX_IMAGE + 1)
            if len(data) != info.file_size or len(data) < 33:
                raise ValueError("invalid asset payload")
            if data[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
                raise ValueError("invalid PNG header")
            width, height, depth, color = struct.unpack(">IIBB", data[16:26])
            if (width != 1024 or height not in (339, 341, 342) or
                    depth != 8 or color != 6):
                raise ValueError("unexpected face dimensions or format")
            entries[asset] = {"width": width, "height": height,
                              "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if set(entries) != EXPECTED:
        raise ValueError("incomplete face inventory")
    return {"schemaVersion": 1, "eyes": len(EYES), "mouths": len(MOUTHS),
            "totalBytes": total, "validation": "header_and_hash_only",
            "assets": dict(sorted(entries.items()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.archive), indent=2))
    except Exception as error:
        # Do not echo arbitrary ZIP member names or private paths.
        parser.exit(1, f"Face archive audit failed: {type(error).__name__}\n")


if __name__ == "__main__":
    main()
