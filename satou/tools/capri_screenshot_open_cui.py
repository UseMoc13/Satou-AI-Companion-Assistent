"""Open only app-named local PNGs or their containing screenshot folder.
No capture, OCR, arbitrary paths, cloud, or shell command strings.
"""
from pathlib import Path
import re
import stat
from satou.desktop_bridge.capri_screen_cui import result

NAME = re.compile(r"satou-(?:screen|crop|window)-[a-f0-9]{32}\.png")
PNG = b"\x89PNG\r\n\x1a\n"


def ordinary(path, directory=False):
    try:
        s = path.lstat()
        if getattr(s, "st_file_attributes", 0) & 0x400:
            return False
        return stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode)
    except OSError:
        return False


def eligible(path, folder):
    if not NAME.fullmatch(path.name) or not ordinary(path):
        return False
    try:
        if path.resolve().parent != folder or path.stat().st_size <= len(PNG):
            return False
        with path.open("rb") as stream:
            return stream.read(len(PNG)) == PNG
    except OSError:
        return False


def open_screenshot(workspace, scope, launch):
    if scope not in ("latest", "folder"):
        return result("error")
    try:
        root = Path(workspace).resolve(strict=True)
        folder = root / "screenshots"
        if not ordinary(folder, directory=True) or folder.resolve() != folder:
            return result("no_folder")
        if scope == "folder":
            launch(str(folder))
            return result("folder_requested")
        latest = None
        best = None
        for path in folder.iterdir():
            if eligible(path, folder):
                key = (path.stat().st_mtime_ns, path.name)
                if best is None or key > best:
                    best, latest = key, path
        if latest is None:
            return result("no_screenshot")
        # Recheck immediately before dispatch; do not claim viewer opened.
        if not ordinary(folder, directory=True) or folder.resolve() != folder or not eligible(latest, folder):
            return result("unavailable")
        launch(str(latest))
        return result("open_requested", file=latest.name)
    except (OSError, RuntimeError, ValueError):
        return result("unavailable")
