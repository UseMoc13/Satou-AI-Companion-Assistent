"""Read-only offline diagnosis of Tesseract search on an existing local crop.

Explicit CLI invocation only. Never captures the screen, writes files, sends data
to LLMs or prints OCR text unless --show-text is supplied by the user.
"""
from __future__ import annotations

import argparse
import csv
from io import BytesIO, StringIO
from pathlib import Path
import subprocess
import unicodedata

from PIL import Image

from satou.tools.screen_find_text import find_matches_in_tsv, validate_search_term
from satou.tools.screen_ocr import resolve_tesseract


def _normal(word: str) -> str:
    return unicodedata.normalize("NFKC", word).casefold().strip('.,:;!?"“”‘’')


def summarize_tsv(tsv: str, term: str) -> dict[str, int]:
    """Counts only; no OCR transcript or extra vocabulary escapes."""
    words = []
    for row in csv.DictReader(StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row.get("level") == "5" and row.get("text", "").strip():
            words.append(row["text"])
    targets = [_normal(w) for w in term.split()]
    return {
        "words": len(words),
        "first_word": sum(_normal(w) == targets[0] for w in words),
        "last_word": sum(_normal(w) == targets[-1] for w in words),
        "phrase_matches": len(find_matches_in_tsv(tsv, term)),
    }


def diagnose(image_path: Path, term: str, *, show_text: bool = False):
    term = validate_search_term(term)
    root = (Path.cwd() / "workspace" / "screenshots").resolve()
    file_path = image_path.expanduser().resolve(strict=True)
    if (image_path.expanduser().is_symlink() or file_path.parent != root or file_path.suffix.lower() != ".png"
            or file_path.is_symlink() or file_path.stat().st_size > 12_000_000):
        raise ValueError("Pilih PNG yang sudah tersimpan di workspace/screenshots (maks. 12 MB).")

    exe = resolve_tesseract()
    with Image.open(file_path) as original:
        if original.format != "PNG" or not 2 <= original.width <= 10000 or not 2 <= original.height <= 10000:
            raise ValueError("Gambar harus PNG valid.")
        if original.width * original.height > 20_000_000:
            raise ValueError("Gambar terlalu besar.")
        with original.convert("RGB") as base:
            for psm, scale in ((11, 1), (6, 1), (3, 1), (11, 2)):
                if scale == 2 and base.width * base.height > 2_000_000:
                    print("[diagnose] psm=11 scale=2x dilewati: crop >2 megapiksel.")
                    continue
                prepared = base if scale == 1 else base.resize((base.width * 2, base.height * 2), Image.Resampling.LANCZOS)
                try:
                    with BytesIO() as data:
                        prepared.save(data, "PNG")
                        raw = data.getvalue()
                    process = subprocess.run(
                        [str(exe), "stdin", "stdout", "-l", "eng", "--psm", str(psm), "tsv"],
                        input=raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        shell=False, timeout=25, check=False,
                    )
                    if process.returncode != 0:
                        print(f"[diagnose] psm={psm} scale={scale}x: OCR gagal (kode {process.returncode}).")
                        continue
                    if len(process.stdout) > 1_500_000:
                        print(f"[diagnose] psm={psm} scale={scale}x: TSV melebihi batas.")
                        continue
                    tsv = process.stdout.decode("utf-8-sig", errors="replace")
                    summary = summarize_tsv(tsv, term)
                    print(f"[diagnose] psm={psm} scale={scale}x: "
                          f"words={summary['words']} | first={summary['first_word']} | "
                          f"last={summary['last_word']} | matched={summary['phrase_matches']}")
                    if show_text:
                        # Explicit opt-in: may reveal sensitive screen content.
                        for row in list(csv.DictReader(StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE))[:1000]:
                            if row.get("level") == "5" and row.get("text", "").strip():
                                print(f"    {row['text'][:100]}")
                finally:
                    if prepared is not base:
                        prepared.close()


def main():
    parser = argparse.ArgumentParser(description="Diagnostik OCR untuk file crop lokal yang SUDAH ada.")
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--term", required=True)
    parser.add_argument("--show-text", action="store_true",
                        help="Cetak token OCR (berpotensi sensitif); jangan bagikan tanpa pemeriksaan.")
    args = parser.parse_args()
    try:
        diagnose(args.image, args.term, show_text=args.show_text)
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        # No raw OCR stderr or screenshot contents revealed by errors.
        print(f"[diagnose] Tidak selesai: {type(exc).__name__}.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
