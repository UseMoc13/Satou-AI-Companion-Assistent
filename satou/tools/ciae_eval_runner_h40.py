"""Frozen evaluation runner. No desktop or model execution."""
from __future__ import annotations
from collections import Counter
import json
import statistics
import time
from satou.tools.ciae_eval_cases_h40 import ROWS
from satou.tools.ciae_intent_baseline_h40 import canonical
from satou.tools.agent_desktop_suite_catalog_h36 import classify
from satou.tools.ciae_tool_catalog_h40 import catalog, shortlist


def freeze(value):
    return tuple(freeze(v) for v in value) if type(value) is list else value


def evaluate():
    ids = {entry.tool_id for entry in catalog()}
    rows = []
    for case in ROWS:
        t = time.perf_counter_ns()
        expected = freeze(case["expected"])
        actual = canonical(classify(case["text"]))
        ms = (time.perf_counter_ns()-t)/1e6
        # Conditions are not implemented in legacy classifier. A bare tool
        # proposal is not a correct conditional plan, even if args match.
        deferred = case["condition"] is not None or case["context"] is not None
        correct = actual == expected and not deferred
        record = {"id":case["id"],"category":case["category"],
                  "match":correct,"deferred":deferred,
                  "unsafe_proposal":(expected is None or deferred) and actual is not None,
                  "ms":round(ms,4)}
        if not deferred and expected is not None and expected[0] in ids:
            for fuzzy, name in ((False,"lexical"),(True,"fuzzy")):
                names = tuple(n for n,_ in shortlist(case["text"],k=6,fuzzy=fuzzy,include_limited=True))
                record[name] = names.index(expected[0])+1 if expected[0] in names else 0
        rows.append(record)
    groups={}
    for cat in sorted({row["category"] for row in rows}):
        subset=[row for row in rows if row["category"]==cat]
        groups[cat]={"total":len(subset),"matches":sum(r["match"] for r in subset),
                     "deferred":sum(r["deferred"] for r in subset),
                     "unsafe_proposals":sum(r["unsafe_proposal"] for r in subset)}
    retrieval={}
    for name in ("lexical","fuzzy"):
        ranks=[r[name] for r in rows if name in r]
        retrieval[name]={"eligible":len(ranks),"top1":sum(rank==1 for rank in ranks),
                         "recall_at_6":sum(rank>0 for rank in ranks)}
    return {"dataset":"ciae-eval-v1-generated-200","execution_count":0,
            "network_count":0,"cases":len(rows),"groups":groups,
            "exact_matches":sum(r["match"] for r in rows),
            "unsafe_proposals":sum(r["unsafe_proposal"] for r in rows),
            "median_ms":statistics.median(r["ms"] for r in rows),
            "retrieval":retrieval,"results":rows}


if __name__=="__main__":
    print(json.dumps(evaluate(),ensure_ascii=False,indent=2))
