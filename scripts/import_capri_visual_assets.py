#!/usr/bin/env python3
"""Fetch Capri visual artwork into the gitignored Satou workspace only.

No images are committed to Satou or included in builds. The two source
repositories have different licenses; read their copied notices before use.
Python stdlib + locally installed git required; no pip packages needed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid

REPOS = {
    "capri-desktop": (
        "https://github.com/lachydotmcg/capri-desktop.git",
        "cc191246cf10981aa577ca75f460e428f21589ab",
        ["assets/sprites"],
    ),
    "CapriCore": (
        "https://github.com/CapriChooms/CapriCore.git",
        "828f27243df3d1b9669cbe1a5d16633b68c1108a",
        [
            "assets/capri/sprites/v1",
            "assets/capri/sprites/poses-v2",
            "assets/capri/intro-v1",
            "assets/default",
        ],
    ),
}

# These source-controlled visual files are inert and may only be read as art.
ALLOWED = {".png", ".webp", ".gif", ".json", ".md", ".txt"}
MAX_ONE = 20 * 1024 * 1024
MAX_ALL = 180 * 1024 * 1024
MAX_FILES = 300


def clean_source(src: Path) -> None:
    if not src.is_dir() or src.is_symlink():
        raise RuntimeError(f"Invalid source directory: {src}")


def materialize_repository(label: str, staging: Path, supplied: str | None) -> Path:
    if supplied:
        path = Path(supplied).resolve()
        clean_source(path)
        return path
    url, sha, sparsity = REPOS[label]
    target = staging / ("checkout-" + label)
    subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:none",
                    "--sparse", "--branch", "main", url, str(target)],
                   check=True)
    result = subprocess.check_output(
        ["git", "-C", str(target), "rev-parse", "HEAD"], text=True).strip()
    if result != sha:
        raise RuntimeError(f"{label}: upstream commit changed ({result}); "
                           "review changes before updating pinned importer")
    subprocess.run(["git", "-C", str(target),
                    "sparse-checkout", "set", *sparsity], check=True)
    return target


def copy_files(src: Path, dst: Path, relative: str, budget: list[int]) -> None:
    folder = src / relative
    if not folder.is_dir() or folder.is_symlink():
        raise RuntimeError("Missing expected Capri asset directory: " + relative)
    for item in sorted(folder.rglob("*")):
        if item.is_symlink():
            raise RuntimeError(f"Symlink rejected: {item}")
        if not item.is_file():
            continue
        if item.suffix.lower() not in ALLOWED:
            continue
        size = item.stat().st_size
        if size <= 0 or size > MAX_ONE:
            raise RuntimeError(f"Unexpected Capri asset size: {item}")
        budget[0] += size
        budget[1] += 1
        if budget[0] > MAX_ALL or budget[1] > MAX_FILES:
            raise RuntimeError("Asset import exceeds size or count budget")
        target = dst / relative / item.relative_to(folder)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(item, target)


def copy_notices(src: Path, dst: Path, label: str) -> None:
    for name in ("LICENSE.md", "LICENSE", "README.md", "CREDITS.txt"):
        origin = src / name
        if origin.is_file() and not origin.is_symlink() and origin.stat().st_size <= 100_000:
            (dst / name).write_bytes(origin.read_bytes())
    (dst / "ORIGIN.txt").write_text(
        f"Source: {REPOS[label][0]}\nCommit: {REPOS[label][1]}\n"
        "LOCAL NONCOMMERCIAL STUDY/TESTING ONLY. DO NOT REDISTRIBUTE ARTWORK.\n"
        "Check source license, third-party credits and character rights.\n",
        encoding="utf-8")


def validate_catalog(root: Path) -> tuple[int, int, int]:
    """Verify every hashed PNG referenced by the core runtime catalogs."""
    # CapriCore's expression catalog is schema v2; the separate pose and
    # intro catalogs are schema v1. Do not accept arbitrary versions.
    specs = [
        ("assets/capri/sprites/v1/runtime-sprite-set.json", "sprites",
         "assets/capri/sprites/v1/", 2),
        ("assets/capri/sprites/poses-v2/runtime-poses.json", "sprites",
         "assets/capri/sprites/poses-v2/PNG/", 1),
        ("assets/capri/intro-v1/runtime-intro.json", "frames",
         "assets/capri/intro-v1/", 1),
    ]
    counts = []
    for catalog, collection, directory, expected_version in specs:
        data = json.loads((root / catalog).read_text(encoding="utf-8"))
        actual_version = data.get("schemaVersion")
        if type(actual_version) is not int or actual_version != expected_version:
            raise RuntimeError(
                f"Unsupported CapriCore catalog: {catalog} "
                f"(expected schemaVersion={expected_version}, got {actual_version!r})"
            )
        entries = data[collection]
        if not isinstance(entries, list) or not 1 <= len(entries) <= 100:
            raise RuntimeError(f"Invalid catalog entry count: {catalog}")
        for entry in entries:
            name = entry["file"]
            if not isinstance(name, str) or Path(name).is_absolute() or ".." in Path(name).parts:
                raise RuntimeError(f"Unsafe catalog filename: {name}")
            expected = entry["sha256"]
            file = (root / directory / name).resolve()
            if not file.is_relative_to(root.resolve()) or not file.is_file():
                raise RuntimeError(f"Missing CapriCore artwork: {name}")
            got = hashlib.sha256(file.read_bytes()).hexdigest()
            if got.lower() != expected.lower():
                raise RuntimeError(f"CapriCore hash mismatch: {name}")
        counts.append(len(entries))
    return tuple(counts)


def run(project: Path, desktop_source: str | None, core_source: str | None) -> None:
    if not (project / "satou" / "settings.py").is_file():
        raise RuntimeError("Run from a Satou checkout or pass --project.")
    target = project / "workspace" / "avatar" / "packs" / "capri-desktop"
    if not (target / "manifest.json").is_file():
        raise RuntimeError("Import the original capri-desktop pack first; "
                           "this importer will not replace its idle/speaking assets.")
    for parent in (target, target.parent, target.parent.parent, target.parent.parent.parent):
        if parent.is_symlink():
            raise RuntimeError("Linked workspace path rejected.")
    target.mkdir(parents=True, exist_ok=True)
    old = target / "third_party"
    with tempfile.TemporaryDirectory(prefix="capri-visual-import-") as scratch:
        scratch = Path(scratch)
        staging = scratch / "third_party"
        staging.mkdir()
        total = [0, 0]
        for label, source_dir in (("capri-desktop", desktop_source),
                                  ("CapriCore", core_source)):
            source = materialize_repository(label, scratch, source_dir)
            dst = staging / label
            dst.mkdir()
            for relative in REPOS[label][2]:
                copy_files(source, dst, relative, total)
            copy_notices(source, dst, label)
            if label == "CapriCore":
                catalog_sizes = validate_catalog(dst)
        staged = target / (".third-party-" + uuid.uuid4().hex)
        backup = target / (".third-party-backup-" + uuid.uuid4().hex)
        shutil.copytree(staging, staged)
        moved = False
        try:
            if old.exists():
                if old.is_symlink():
                    raise RuntimeError("Linked destination rejected")
                old.rename(backup)
                moved = True
            staged.rename(old)
        except Exception:
            if moved and not old.exists():
                backup.rename(old)
            raise
        finally:
            if staged.exists():
                shutil.rmtree(staged)
        if backup.exists():
            shutil.rmtree(backup)
        print(f"PASS: imported {total[1]} local visual files ({total[0]/1048576:.1f} MiB).")
        print("CapriCore verified: %d expressions, %d poses, %d intro frames." % catalog_sizes)
        print("Artwork stays ignored under:", old)
        print("Restart Satou to load the optional expression renderer.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path,
                        default=Path(__file__).resolve().parents[1])
    parser.add_argument("--desktop-source", help="Use already-cloned capri-desktop checkout")
    parser.add_argument("--core-source", help="Use already-cloned CapriCore checkout")
    args = parser.parse_args()
    try:
        run(args.project.resolve(), args.desktop_source, args.core_source)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"FAIL: {exc}\n")


if __name__ == "__main__":
    main()
