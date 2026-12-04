"""Install the audited owner-selected local face archive, without modifying body assets."""
import argparse
import hashlib
import json
import os
import shutil
import stat
import tempfile
from pathlib import Path
from zipfile import ZipFile

from aie_face_asset_audit import audit, PREFIX, MAX_IMAGE

ROOT = Path(__file__).resolve().parents[1]
RELATIVE = Path("workspace/avatar/packs/capri-desktop/interaction")


def no_links(path):
    for part in (path, *path.parents):
        if not part.exists() and not part.is_symlink():
            continue
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & 0x400
        ):
            raise ValueError("linked path is not supported")


def verify_installed(target, catalog):
    no_links(target)
    if not target.is_dir():
        raise ValueError("invalid installation directory")
    expected = set(catalog["assets"]) | {"manifest.json"}
    if {p.name for p in target.iterdir()} != expected:
        raise ValueError("existing installation differs; no overwrite")
    manifest = target / "manifest.json"
    no_links(manifest)
    if not manifest.is_file() or manifest.stat().st_size > 65536:
        raise ValueError("invalid installed manifest")
    if json.loads(manifest.read_text(encoding="utf-8")) != catalog:
        raise ValueError("existing installation manifest differs; no overwrite")
    for name, meta in catalog["assets"].items():
        path = target / name
        no_links(path)
        if not path.is_file() or path.stat().st_size != meta["bytes"]:
            raise ValueError("installed asset size differs")
        with path.open("rb") as stream:
            data = stream.read(MAX_IMAGE + 1)
        if hashlib.sha256(data).hexdigest() != meta["sha256"]:
            raise ValueError("installed asset hash differs")


def install(project_root):
    base = Path(project_root).absolute() / RELATIVE
    source = base / "source" / "capri_sprites_eyemouth.zip"
    target = base / "face-v1"
    no_links(source)
    no_links(target)
    catalog = audit(source)
    if target.exists():
        verify_installed(target, catalog)
        return "already_installed", catalog
    stage = Path(tempfile.mkdtemp(prefix=".face-v1-", dir=base))
    try:
        with ZipFile(source) as archive:
            for name, meta in catalog["assets"].items():
                with archive.open(PREFIX + name) as stream:
                    data = stream.read(MAX_IMAGE + 1)
                if len(data) != meta["bytes"] or hashlib.sha256(data).hexdigest() != meta["sha256"]:
                    raise ValueError("archive changed during import")
                (stage / name).write_bytes(data)
        (stage / "manifest.json").write_text(
            json.dumps(catalog, indent=2), encoding="utf-8"
        )
        verify_installed(stage, catalog)
        if target.exists():
            raise ValueError("installation appeared during import; no overwrite")
        stage.rename(target)
        return "installed", catalog
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true", required=True)
    parser.parse_args()
    try:
        status, catalog = install(ROOT)
        print(json.dumps({"status": status, "eyes": catalog["eyes"],
                          "mouths": catalog["mouths"],
                          "validation": catalog["validation"]}))
    except Exception as error:
        parser.exit(1, f"Face import failed: {type(error).__name__}\n")


if __name__ == "__main__":
    main()
