"""S9.3-B: compare a previously captured screen against offline Tesseract OCR.

Manual, one-shot opt-in. OCR output is printed only to terminal, not added
to model history, memory, knowledge store or automatic PC control.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from satou.settings import Settings
from satou.tools.screen_ocr import LocalOCRError, extract_text, resolve_tesseract
from scripts.vision_offline_benchmark_s9_2 import validate_image


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Satou S9.3-B manual offline OCR benchmark")
    parser.add_argument("--image", required=True, help="Existing PNG under workspace/screenshots")
    parser.add_argument("--tesseract", help="Absolute path to locally installed tesseract.exe")
    parser.add_argument("--lang", default="eng", help="Installed Tesseract languages, e.g. eng or eng+ind")
    parser.add_argument("--psm", type=int, choices=[3, 6, 11], default=11)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--region", choices=["full", "left", "right"], default="full",
                        help="Crop region: full screen or half of the existing screenshot")
    parser.add_argument("--scale", type=int, choices=[1, 2], default=1,
                        help="Upscale OCR image in memory (1x or 2x)")
    args = parser.parse_args(argv)

    settings = Settings()
    if not settings.screen_ocr_enabled:
        parser.error("OCR nonaktif; set SATOU_SCREEN_OCR_ENABLED=true di .env.")
    try:
        image = validate_image(args.image, settings.workspace)
        executable = resolve_tesseract(args.tesseract)
        if args.lang not in {"eng", "ind", "eng+ind", "ind+eng"}:
            parser.error("Bahasa OCR hanya eng, ind, eng+ind, atau ind+eng.")
    except (LocalOCRError, ValueError) as exc:
        parser.error(str(exc))

    print("[Satou] File screenshot yang dipilih:", image.name)
    print(f"[Satou] Region: {args.region} | scale: {args.scale}x (crop tidak disimpan).")
    print("[Satou] OCR akan berjalan menggunakan Tesseract lokal tanpa menghubungi Ollama/cloud.")
    print("[Satou] Output OCR dapat memuat informasi sensitif dari gambar dan hanya dicetak di terminal.")
    if input("Izinkan OCR screenshot ini sekali saja? ketik YA: ").strip() != "YA":
        print("[Satou] Dibatalkan; proses OCR tidak dijalankan.")
        return 0
    try:
        text, duration = extract_text(
            image, executable, language=args.lang, psm=args.psm, timeout=args.timeout,
            **({"region": args.region, "scale": args.scale}
               if args.region != "full" or args.scale != 1 else {}),
        )
    except (LocalOCRError, ValueError) as exc:
        print("[Satou] OCR gagal:", exc)
        return 1

    print("\n[Satou] OCR output (belum diverifikasi):")
    print(text or "(Tidak ada teks yang terbaca)")
    print(f"[Satou] OCR time: {duration:.2f}s | characters: {len(text)} | psm: {args.psm}")
    print("[Satou] Tidak ada teks atau gambar baru yang disimpan oleh script ini.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
