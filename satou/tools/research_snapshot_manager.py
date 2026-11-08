"""Read-only snapshot commands; do not create SQLite stores or export files."""
from __future__ import annotations

from pathlib import Path

from satou.research.snapshot_compare import (
    list_snapshots, compare_snapshots, format_listing, format_comparison,
)


def snapshot_list(settings, limit: int = 10) -> list[str]:
    try:
        directory = getattr(settings, "data_dir", None)
        if directory is None:
            return ["[Satou] Direktori data untuk snapshot tidak tersedia."]
        return format_listing(list_snapshots(Path(directory), limit))
    except (ValueError, OSError, TypeError):
        return [
            "[Satou] Daftar snapshot ditolak: direktori tidak aman "
            "atau limit harus 1-20."
        ]


def snapshot_compare(settings, older_filename: str,
                     newer_filename: str) -> list[str]:
    try:
        directory = getattr(settings, "data_dir", None)
        if directory is None:
            return ["[Satou] Direktori data untuk snapshot tidak tersedia."]
        result = compare_snapshots(
            Path(directory), older_filename, newer_filename
        )
        return format_comparison(result)
    except (ValueError, OSError, TypeError):
        return [
            "[Satou] Perbandingan ditolak: periksa dua nama file JSON "
            "lokal yang sah, urutan A lama lalu B baru, kesamaan "
            "Claim ID, versi skema, hash, atau keamanan folder."
        ]
