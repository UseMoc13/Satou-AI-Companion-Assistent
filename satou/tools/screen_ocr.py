"""S9.3-B: explicit, offline OCR of an already-captured screenshot.

Never captures a new screen, calls a model, uploads data or persists OCR text.
A separate terminal approval is required by the caller on each invocation.
"""
from __future__ import annotations

from pathlib import Path
from io import BytesIO
import re
import shutil
import subprocess
import time

from scripts.vision_offline_benchmark_s9_2 import validate_image


class LocalOCRError(RuntimeError):
    """OCR setup or execution failure without leaking screenshot content."""


def resolve_tesseract(executable: str | None = None) -> Path:
    """Locate a locally installed Tesseract executable, without invoking a shell."""
    candidate = executable or shutil.which("tesseract")
    if not candidate:
        raise LocalOCRError(
            "Tesseract tidak ditemukan. Instal Tesseract OCR di Windows, "
            "lalu gunakan --tesseract PATH bila belum terdaftar di PATH."
        )
    path = Path(candidate).expanduser().resolve()
    if not path.is_file() or path.suffix.lower() != ".exe":
        raise LocalOCRError("Executable Tesseract tidak ditemukan atau bukan file .exe.")
    return path


def extract_text(
    image: Path,
    executable: Path,
    *,
    language: str = "eng",
    psm: int = 11,
    timeout: int = 60,
    region: str = "full",
    scale: int = 1,
) -> tuple[str, float]:
    """Read OCR output in memory; no output files or network requests."""
    if not re.fullmatch(r"[a-z]{3}(?:\+[a-z]{3}){0,2}", language):
        raise ValueError("Bahasa OCR harus seperti eng atau eng+ind.")
    if psm not in (3, 6, 11):
        raise ValueError("PSM hanya boleh 3, 6, atau 11.")
    if not 1 <= timeout <= 120:
        raise ValueError("Timeout OCR harus 1..120 detik.")

    if region not in {"full", "left", "right"}:
        raise ValueError("Region harus full, left atau right.")
    if scale not in {1, 2}:
        raise ValueError("Scale OCR hanya boleh 1 atau 2.")

    prepared_image = None
    if region != "full" or scale != 1:
        prepared_image = prepare_ocr_image(image, region=region, scale=scale)

    command = [
        str(executable),
        "stdin" if prepared_image is not None else str(image),
        "stdout",
        "-l", language,
        "--psm", str(psm),
    ]
    started = time.perf_counter()
    try:
        result = subprocess.run(
            command,
            shell=False,
            capture_output=True,
            timeout=timeout,
            check=False,
            **({"input": prepared_image} if prepared_image is not None else {}),
        )
    except subprocess.TimeoutExpired as exc:
        raise LocalOCRError("OCR melampaui batas waktu.") from exc
    except OSError as exc:
        raise LocalOCRError("Gagal menjalankan Tesseract lokal.") from exc
    if result.returncode:
        # stderr may reveal private filesystem paths. Do not show raw subprocess errors.
        raise LocalOCRError(
            f"Tesseract gagal (kode {result.returncode}); "
            "periksa instalasi dan language data dengan tesseract --list-langs."
        )
    output = result.stdout.decode("utf-8-sig", errors="replace")
    # Bound text returned to terminal, regardless of input complexity.
    normalized = "\n".join(line.strip() for line in output.splitlines() if line.strip())
    return normalized[:6000], time.perf_counter() - started


def prepare_ocr_image(image: Path, *, region: str, scale: int) -> bytes:
    """Crop and enlarge screenshot in memory; never write the crop to disk."""
    if region not in {"full", "left", "right"} or scale not in {1, 2}:
        raise ValueError("Region/scale OCR tidak valid.")
    try:
        from PIL import Image, ImageOps, UnidentifiedImageError
    except ImportError as exc:
        raise LocalOCRError("Pillow belum tersedia. Jalankan pip install -r requirements-screen.txt") from exc
    try:
        with Image.open(image) as original:
            width, height = original.size
            if not (width >= 2 and height >= 2 and width * height <= 20_000_000):
                raise LocalOCRError("Dimensi screenshot tidak didukung (maks. 20 megapiksel).")
            if region == "left":
                box = (0, 0, width // 2, height)
            elif region == "right":
                box = (width // 2, 0, width, height)
            else:
                box = (0, 0, width, height)
            with original.crop(box) as crop:
                gray = ImageOps.grayscale(crop)
                try:
                    if scale == 2:
                        enlarged = gray.resize((gray.width * 2, gray.height * 2), Image.Resampling.LANCZOS)
                        gray.close()
                        gray = enlarged
                    with BytesIO() as output:
                        gray.save(output, format="PNG")
                        return output.getvalue()
                finally:
                    gray.close()
    except (OSError, ValueError, UnidentifiedImageError) as exc:
        raise LocalOCRError("Gagal memproses screenshot untuk OCR lokal.") from exc
