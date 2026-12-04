"""Offline comparison of rules and retrieval; no provider requests or actions."""
from __future__ import annotations

import json
import statistics
import time
from satou.tools.ciae_intent_baseline_h40 import CASES, run_baseline
from satou.tools.ciae_tool_catalog_h40 import catalog, shortlist


def compare():
    available = {entry.tool_id for entry in catalog()}
    # Retrieval recall measures candidate discovery, not intent/arg accuracy.
    cases = tuple(case for case in CASES if case.expected is not None
                  and case.expected[0] in available)
    reports = []
    for fuzzy in (False, True):
        rows = []
        for case in cases:
            start = time.perf_counter_ns()
            names = tuple(name for name, _ in shortlist(case.text, k=6, fuzzy=fuzzy,
                                                       include_limited=True))
            elapsed = (time.perf_counter_ns() - start) / 1_000_000
            rank = names.index(case.expected[0])+1 if case.expected[0] in names else None
            rows.append({"id":case.case_id,"rank":rank,"candidates":len(names),"ms":elapsed})
        reports.append({
            "variant":"lexical_char_trigram" if fuzzy else "lexical_words",
            "cases":len(rows),
            "top_1":sum(row["rank"] == 1 for row in rows),
            "recall_at_6":sum(row["rank"] is not None for row in rows),
            "mrr":round(statistics.mean(1/row["rank"] if row["rank"] else 0 for row in rows),4),
            "median_ms":round(statistics.median(row["ms"] for row in rows),4),
            "results":rows,
        })
    return {"development_only":True,"execution_count":0,"network_count":0,
            "rules":run_baseline(),"retrieval":reports}


if __name__ == "__main__":
    print(json.dumps(compare(),ensure_ascii=False,indent=2))
