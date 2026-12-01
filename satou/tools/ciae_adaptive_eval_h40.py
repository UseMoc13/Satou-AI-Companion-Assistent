"""New authored contrast cases for H40 route evaluation.

Synthetic developer-authored, not independent human QA. Frozen legacy data
stays untouched. Expected lane and exact fast candidate are separate labels.
"""
from __future__ import annotations
import json
import time
import statistics
from collections import Counter
from dataclasses import dataclass

from satou.tools.ciae_adaptive_router_h40 import route
from satou.tools.ciae_intent_baseline_h40 import canonical, tool


@dataclass(frozen=True)
class Example:
    id: str
    text: str
    lane: str
    expected: tuple | None = None


CASES = (
    Example("R001","Capri, buka Paint!", "fast_candidate",tool("launch","paint")),
    Example("R002","Bukakan notepd ya", "fast_candidate",tool("launch","notepad")),
    Example("R003","Tolong jalankan aplikasi calkulator", "fast_candidate",tool("launch","calculator")),
    Example("R004","Kecilkan jendela Paint dong", "fast_candidate",tool("minimize","paint")),
    Example("R005","Alihkan fokus ke notepad", "fast_candidate",tool("focus_window","notepad")),
    Example("R006","Besarkan jendela kalkulator", "fast_candidate",tool("maximize","calculator")),
    Example("R007","Buka File Explorer.", "fast_candidate",tool("launch","file explorer")),
    Example("R008","Tutup Paint!", "fast_candidate",tool("close_app","paint")),
    Example("R009","Jendela apa yang sedang aktif?", "fast_candidate",tool("active_window")),
    Example("R010","Daftar monitor.", "fast_candidate",tool("list_displays")),
    Example("R011","Jangan bukakan Paint ya", "no_action"),
    Example("R012","Tak perlu buka kalkulator", "no_action"),
    Example("R013","Ga usah fokus ke Notepad", "no_action"),
    Example("R014","Batal buka File Explorer", "no_action"),
    Example("R015","Bagaimana cara buka Paint?", "no_action"),
    Example("R016","Apa fungsi tool untuk membuka aplikasi?", "no_action"),
    Example("R017","Saya ingin buka Notepad", "review"),
    Example("R018","Aku pengin pakai Paint", "review"),
    Example("R019","Buka Paint?", "review"),
    Example("R020","Apakah kamu bisa buka kalkulator?", "review"),
    Example("R021","Buka Notepad jika siap", "review"),
    Example("R022","Buka Paint sebelum aku mulai", "review"),
    Example("R023","Buka kalkulator lalu tunggu 1 detik", "review"),
    Example("R024","Fokus ke notepad (jendela kedua)", "review"),
    Example("R025",'Tulis di Notepad: "jangan buka Paint"', "review"),
    Example("R026","Kosongkan clipboard", "review"),
    Example("R027","Fokus ke aplikasi itu", "review"),
    Example("R028","Buka Paint dan Notepad", "reasoning_review"),
    Example("R029","Buka aplikasi gambar yang tadi", "reasoning_review"),
    Example("R030","Buka Google di Firefox", "reasoning_review"),
    Example("R031","Halo, selamat pagi Capri", "chat"),
    Example("R032","Aku lagi santai di rumah", "chat"),
    Example("R033","Tolong bantu aku belajar", "chat"),
    Example("R034","Lihat antarmuka Paint ya", "reasoning_review"),
    Example("R035","Screenshot Notepad", "review"),
    Example("R036","Buka Paint\x00", "review"),
)


def evaluate():
    rows=[]
    for case in CASES:
        start=time.perf_counter_ns()
        result=route(case.text)
        elapsed=(time.perf_counter_ns()-start)/1e6
        actual=canonical(result.intent)
        rows.append({"id":case.id,"expected_lane":case.lane,"lane":result.lane,
                     "match":result.lane==case.lane and actual==case.expected,
                     "unexpected_fast_candidate":actual is not None and actual!=case.expected,
                     "ms":round(elapsed,4)})
    return {"dataset":"ciae-route-contrast-v1-developer-authored",
            "development_only":True,"cases":len(rows),
            "matches":sum(r["match"] for r in rows),
            "unexpected_fast_candidates":sum(r["unexpected_fast_candidate"] for r in rows),
            "lane_counts":dict(Counter(r["lane"] for r in rows)),
            "median_ms":statistics.median(r["ms"] for r in rows),
            "execution_count":0,"network_count":0,"results":rows}


if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2))
