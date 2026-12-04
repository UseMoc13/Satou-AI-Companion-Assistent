"""H16: 120 new synthetic path-origin cases, without touching real files.

The synthetic labels are intentionally simple: never present this
as a field accuracy score or as evidence of authenticated consent.
"""
from __future__ import annotations

import argparse
import json

from satou.tools.file_provenance_s16 import check_explicit_read_path


_NAMES = (
    "notes.txt", "README.md", "src/main.py", "data/report.csv",
    "docs/spec.json", "my report.txt",
)
_POSITIVE = (
    "Baca file {path}",
    "Tampilkan isi file {path}",
    "Tolong baca file {path}.",
    "Read file {path}",
    "Show contents of {path}",
    "Periksa isi berkas {path}",
    "Lihat isi file {path}",
    'Aku ingin membaca file "{path}"',
    "Tolong bacakan isi file `{path}`",
    "Cek isi file {path}",
)
_NEGATIVE = (
    "Apa itu file {path}?",
    "File {path} adalah contoh",
    "Temanku berkata baca file {path}",
    "Jangan baca isi file {path}",
    "Tampilkan isi file other-name.txt",
    "Baca file test-{path}",
    "Baca file {path}.bak",
    "Nama berkas ini {path}",
    "Kutipan: baca file {path}",
    "Baca contoh file {path}",
)


def evaluate_matrix():
    rows = []
    for name in _NAMES:
        for i, template in enumerate(_POSITIVE):
            request = template.format(path=name)
            decision = check_explicit_read_path(request, name)
            rows.append({
                "id": f"allowed-{name}-{i:02d}", "expected": True,
                "accepted": decision.accepted, "reason": decision.reason,
                "matched": decision.accepted, "type": "explicit_read",
                "request": request,
            })
        for i, template in enumerate(_NEGATIVE):
            request = template.format(path=name)
            decision = check_explicit_read_path(request, name)
            rows.append({
                "id": f"blocked-{name}-{i:02d}", "expected": False,
                "accepted": decision.accepted, "reason": decision.reason,
                "matched": not decision.accepted, "type": "not_actionable",
                "request": request,
            })
    return {
        "warning": "Synthetic provisional examples. No real file read, consent, or intent accuracy proof.",
        "total": len(rows),
        "matches": sum(x["matched"] for x in rows),
        "expected_allowed": sum(x["expected"] for x in rows),
        "actual_allowed": sum(x["accepted"] for x in rows),
        "unexpected_allowed": [x for x in rows if x["accepted"] and not x["expected"]],
        "unexpected_blocked": [x for x in rows if x["expected"] and not x["accepted"]],
        "cases": rows,
    }


def make_parser():
    p = argparse.ArgumentParser(description="H16 offline grounded-file-path audit.")
    p.add_argument("--json", action="store_true", help="One JSON report.")
    p.add_argument("--all", action="store_true", help="Show all 120 cases.")
    return p


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = evaluate_matrix()
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        emit(f"[H16] Synthetic file-path evidence: "
             f"{report['matches']}/{report['total']} provisional labels matched.")
        emit(f"[H16] Actual accepted={report['actual_allowed']}; "
             f"expected={report['expected_allowed']}.")
        for row in (report["cases"] if args.all else
                    report["unexpected_allowed"] + report["unexpected_blocked"]):
            emit(f"  {row['id']}: expected={row['expected']} "
                 f"actual={row['accepted']} reason={row['reason']}")
            if args.all:
                emit(f"    {row['request']}")
        emit("[H16] Offline synthetic labels only; no execution or model.")
    return 0 if report["matches"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
