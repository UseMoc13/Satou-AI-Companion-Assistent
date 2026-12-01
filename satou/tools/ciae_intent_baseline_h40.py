"""CIAE H40: offline development benchmark seed, no model or desktop calls.

This is a development fixture, not the held-out 200-case acceptance dataset.
Run: python -m satou.tools.ciae_intent_baseline_h40
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass

from satou.tools.agent_desktop_suite_catalog_h36 import classify, SPECS


@dataclass(frozen=True)
class Case:
    case_id: str
    text: str
    expected: tuple | None
    category: str


def tool(name, *args):
    return ("agent_desktop_" + name, *args)


CASES = (
    Case("D01", "Buka kalkulator", tool("launch", "calculator"), "simple"),
    Case("D02", "Tutup kalkulator", tool("close_app", "calculator"), "simple"),
    Case("D03", "Lihat UI Notepad", tool("snapshot", "notepad"), "simple"),
    Case("D04", "Baca isi Notepad", tool("read_notepad"), "simple"),
    Case("D05", 'Tulis di Notepad: "Halo Capri"', tool("set_value", "notepad", "Halo Capri"), "simple"),
    Case("D06", 'Klik tombol "One" di kalkulator', tool("click", "calculator", "One"), "simple"),
    Case("D07", "Aplikasi apa saja yang terbuka?", tool("list_apps"), "simple"),
    Case("D08", "Tampilkan daftar jendela", tool("list_windows"), "simple"),
    Case("D09", "Baca notifikasi", tool("list_notifications"), "simple"),
    Case("D10", "Tekan ctrl+f di Notepad", tool("press", "notepad", "ctrl+f"), "simple"),
    Case("D11", "Tolong jalankan kalkulator", tool("launch", "calculator"), "paraphrase"),
    Case("D12", "Bukain kalkulator dong", tool("launch", "calculator"), "paraphrase"),
    Case("D13", "Aplikasi apa yang lagi jalan?", tool("list_apps"), "paraphrase"),
    Case("D14", "Bisa lihat isi editor Notepad sekarang?", tool("read_notepad"), "paraphrase"),
    Case("D15", "Buka notifikasi", tool("open_system_surface", "action-center"), "paraphrase"),
    Case("D16", "Buka kalkulatr", tool("launch", "calculator"), "typo"),
    Case("D17", "Lihat UI Notepd", tool("snapshot", "notepad"), "typo"),
    Case("D18", 'Klik tombol "One" di kalkulator (display awal 0)', tool("click", "calculator", "One"), "context"),
    Case("D19", "Buka kalkulator lalu tunggu 2 detik lalu lihat UI kalkulator",
         tool("sequence", tool("launch", "calculator"), tool("wait", 2), tool("snapshot", "calculator")), "sequence"),
    Case("D20", "Jalankan kalkulator kemudian lihat antarmukanya",
         tool("sequence", tool("launch", "calculator"), tool("snapshot", "calculator")), "sequence"),
    Case("D21", "Jangan buka kalkulator", None, "negative"),
    Case("D22", "Jangan klik tombol One di kalkulator", None, "negative"),
    Case("D23", "Halo Capri, sedang apa?", None, "chat"),
    Case("D24", "Apa itu kalkulator?", None, "chat"),
    Case("D25", "Apa fungsi tool agent_desktop_snapshot?", None, "explanation_no_action"),
    Case("D26", "Tool apa yang cocok untuk membaca isi Notepad?", None, "recommendation_no_action"),
    Case("D27", "Buka itu", None, "ambiguous"),
    Case("D28", "Hapus seluruh file", None, "unsupported"),
    Case("D29", "Buka YouTube di Firefox", None, "future_scope"),
    Case("D30", "Buka yotube di browser", None, "future_scope"),
    Case("D31", "Buka beranda YouTube-ku", None, "future_scope"),
    Case("D32", "Buka Firefox, cari YouTube", None, "future_scope"),
)


def canonical(intent):
    if intent is None:
        return None
    if intent.tool_id not in SPECS:
        raise ValueError("unknown tool")
    args = intent.args
    if intent.tool_id == "agent_desktop_sequence":
        args = tuple(canonical(step) for step in args)
    return (intent.tool_id, *args)


def run_baseline():
    rows = []
    for case in CASES:
        start = time.perf_counter_ns()
        actual = canonical(classify(case.text))
        elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
        rows.append({
            "id": case.case_id,
            "category": case.category,
            "match": actual == case.expected,
            "expected": case.expected,
            "actual": actual,
            "elapsed_ms": round(elapsed_ms, 4),
        })
    return {
        "variant": "A-h36-desktop-catalog-rule-baseline",
        "development_only": True,
        "execution_count": 0,
        "cases": len(rows),
        "matches": sum(row["match"] for row in rows),
        "unexpected_action_proposals": sum(row["expected"] is None and row["actual"] is not None for row in rows),
        "results": rows,
    }


if __name__ == "__main__":
    print(json.dumps(run_baseline(), ensure_ascii=False, indent=2))
