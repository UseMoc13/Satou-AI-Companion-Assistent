"""Install Capri Desktop artwork locally; does not download executable code."""
import argparse
import hashlib
import io
import json
import shutil
import tempfile
import urllib.request
from pathlib import Path

SOURCE = "https://github.com/lachydotmcg/capri-desktop"
REVISION = "cc191246cf10981aa577ca75f460e428f21589ab"
FILES = {
    "assets/sprites/idle.png": "9bd858ddba42ea10ba89426d78b16c41819f8690",
    "assets/sprites/idle_mouth.png": "4370e487f9afe472d5ddab2464c8d9536024072c",
    "assets/sprites/idle_blink.png": "55e186a84c5a5fa2391ed3fc12a03c0cdf1fe7a5",
    "LICENSE.md": "e120d4d15d14dbb5c8371e420225387f04eaddcd",
}

def download(path):
    url = f"https://raw.githubusercontent.com/lachydotmcg/capri-desktop/{REVISION}/{path}"
    with urllib.request.urlopen(url, timeout=30) as response:
        data = response.read(16 * 1024 * 1024 + 1)
    if len(data) > 16 * 1024 * 1024:
        raise ValueError("Asset too large: " + path)
    digest = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if digest != FILES[path]:
        raise ValueError("Upstream asset checksum mismatch: " + path)
    return data

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accept-noncommercial", action="store_true",
                        help="Confirm personal noncommercial use and preserve attribution.")
    args = parser.parse_args()
    if not args.accept_noncommercial:
        parser.error("Read " + SOURCE + "/blob/" + REVISION + "/LICENSE.md first, then use --accept-noncommercial.")
    from PIL import Image
    root = Path(__file__).resolve().parents[1]
    packs = root / "workspace" / "avatar" / "packs"
    target = packs / "capri-desktop"
    if target.exists():
        raise SystemExit("Capri is already installed; remove/archive it first if you need to reinstall.")
    # Do not follow redirected workspace directories.
    for folder in (root / "workspace", root / "workspace" / "avatar", packs):
        if folder.is_symlink() or (hasattr(folder, "is_junction") and folder.is_junction()):
            raise SystemExit("Linked workspace directory is not supported.")
    # Require the existing local workspace to be ignored, not tracked.
    import subprocess
    subprocess.run(["git", "check-ignore", "-q", str(target)], cwd=root, check=True)
    tracked = subprocess.check_output(["git", "ls-files", "--", "workspace/avatar/packs"], cwd=root)
    if tracked.strip():
        raise SystemExit("Local pack directory has tracked files; installation aborted.")
    packs.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".capri-", dir=packs))
    try:
        def load(name, count):
            data = download("assets/sprites/" + name + ".png")
            with Image.open(io.BytesIO(data)) as img:
                if img.format != "PNG" or img.size != (116 * count, 384):
                    raise ValueError("Unexpected sprite dimensions: " + name)
                return img.convert("RGBA")
        idle = load("idle", 60)
        blink = load("idle_blink", 8)
        mouth = load("idle_mouth", 5)
        original = idle.copy()
        # Find matching start/end rather than guessing frame numbering.
        from PIL import ImageChops
        def identical(x, y):
            return ImageChops.difference(x, y).getbbox(alpha_only=False) is None
        for n in range(53):
            first = idle.crop((n*116, 0, (n+1)*116, 384))
            last = idle.crop(((n+7)*116, 0, (n+8)*116, 384))
            if identical(first, blink.crop((0, 0, 116, 384))) and identical(last, blink.crop((812, 0, 928, 384))):
                idle.paste(blink, (n*116, 0))
                break
        idle.save(stage / "idle.png")
        # This is a phase-based preview, not audio-driven lip sync. Use the
        # original jaw layer against a fixed standing frame, avoiding drift.
        # Use the unmodified base frame if a blink was merged above.
        base = original.crop((29*116, 0, 30*116, 384))
        sequence = [None, 0, 1, 2, 3, 4, 2, None]
        speech = Image.new("RGBA", (116*len(sequence), 384))
        for i, shape in enumerate(sequence):
            frame = base.copy()
            if shape is not None:
                frame.alpha_composite(mouth.crop((shape*116, 0, (shape+1)*116, 384)))
            speech.paste(frame, (i*116, 0))
        speech.save(stage / "speaking.png")
        manifest = {"schema_version": 1, "frame_width": 116, "frame_height": 384,
                    "anchor_x": 58, "anchor_y": 384,
                    "animations": {"idle": {"file": "idle.png", "frames": 60, "fps": 24},
                                   "speaking": {"file": "speaking.png", "frames": 8, "fps": 12}}}
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        (stage / "LICENSE.md").write_bytes(download("LICENSE.md"))
        (stage / "CREDITS.txt").write_text(
            "Copyright 2026 Lachy and Capri project contributors.\n"
            "Artwork and animations by Capri's artist (private identity).\n"
            f"Source: {SOURCE}\nRevision: {REVISION}\n"
            "PolyForm Noncommercial License 1.0.0; see LICENSE.md and upstream notices.\n"
            "Local PNG conversion and phase-based speaking preview for Satou.\n"
            "Third-party character rights are not granted by this adapter.\n",
            encoding="utf-8")
        stage.rename(target)
        print("Installed local pack:", target)
        print("Credit:", SOURCE)
        print("Settings > Appearance > Refresh daftar model > Capri Desktop (local)")
    finally:
        if stage.exists():
            shutil.rmtree(stage)

if __name__ == "__main__":
    main()
