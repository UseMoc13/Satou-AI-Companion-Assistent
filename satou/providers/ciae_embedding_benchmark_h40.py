"""Synthetic-only local Ollama embedding retrieval experiment.

No arbitrary user input, cloud requests, download, or desktop actions.
The embedding model must already be installed.
"""
from __future__ import annotations
import json
import math
import statistics
import time
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import URLError, HTTPError

from satou.tools.ciae_tool_catalog_h40 import catalog, ALIASES, PREFIX, shortlist
from satou.tools.ciae_eval_cases_h40 import ROWS
from satou.tools.ciae_intent_baseline_h40 import CASES

ENDPOINT = "http://127.0.0.1:11434/api/embed"
MODEL = "embeddinggemma"


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _vectors(raw, count):
    if type(raw) is not bytes or len(raw)>8_000_000:
        raise ValueError("invalid_embedding_response")
    root=json.loads(raw)
    if type(root) is not dict or root.get("model") not in (MODEL,MODEL+":latest"):
        raise ValueError("embedding_model_mismatch")
    vectors=root.get("embeddings")
    if type(vectors) is not list or len(vectors)!=count:
        raise ValueError("embedding_count")
    dim=None
    normalized=[]
    for vector in vectors:
        if type(vector) is not list or not 1<=len(vector)<=4096:
            raise ValueError("embedding_dimensions")
        if dim is None:
            dim=len(vector)
        if len(vector)!=dim or any(type(x) not in (int,float) or not math.isfinite(x)
                                   or abs(x)>1e6 for x in vector):
            raise ValueError("embedding_invalid_vector")
        norm=math.sqrt(sum(x*x for x in vector))
        if not norm or not math.isfinite(norm):
            raise ValueError("embedding_zero_vector")
        normalized.append(tuple(x/norm for x in vector))
    return tuple(normalized)


def _embed(inputs, send):
    if not inputs or len(inputs)>256 or any(type(t) is not str or not 1<=len(t)<=2000 for t in inputs):
        raise ValueError("embedding_input")
    req=Request(ENDPOINT,data=json.dumps({"model":MODEL,"input":inputs,"truncate":False,
                                           "keep_alive":"0"}).encode("utf-8"),
                headers={"Content-Type":"application/json"},method="POST")
    try:
        with send(req,timeout=120) as res:
            if res.status!=200:
                raise ValueError("embedding_status")
            raw=res.read(8_000_001)
        return _vectors(raw,len(inputs))
    except (HTTPError,URLError,OSError,UnicodeError,OverflowError):
        raise ValueError("embedding_unavailable") from None


def _fuse(lexical, semantic, *, k=6):
    """Equal-weight reciprocal rank fusion, ranks only, fixed before experiment."""
    scores={}
    for ranking in (lexical,semantic):
        for rank,name in enumerate(ranking,1):
            scores[name]=scores.get(name,0.0)+1/(60+rank)
    return sorted(scores,key=lambda name:(-scores[name],name))[:k]


def _metrics(results,key):
    return {"top1":sum(r[key]==1 for r in results),
            "recall_at_6":sum(r[key]>0 for r in results),
            "mrr_at_6":sum(1/r[key] if r[key] else 0 for r in results)/len(results) if results else 0.0}


def evaluate(*, opt_in=False, dataset="evaluation", limit=200, transport=None):
    if opt_in is not True:
        raise PermissionError("explicit local embedding benchmark opt-in required")
    if dataset not in ("development","evaluation") or type(limit) is not int or not 1<=limit<=200:
        raise ValueError("bad_dataset")
    entries=catalog()
    names=[e.tool_id for e in entries]
    docs=[e.description+" "+e.example+" "+ALIASES.get(e.tool_id.removeprefix(PREFIX),"") for e in entries]
    if dataset=="evaluation":
        rows=[(r["id"],r["text"],r["expected"][0]) for r in ROWS
              if r["expected"] is not None and r["expected"][0] in names
              and r["context"] is None and r["condition"] is None]
    else:
        rows=[(r.case_id,r.text,r.expected[0]) for r in CASES
              if r.expected is not None and r.expected[0] in names and r.category!="context"]
    rows=rows[:limit]
    send=transport or build_opener(ProxyHandler({}),_NoRedirect()).open
    start=time.perf_counter()
    all_vectors=_embed(docs+[r[1] for r in rows],send)
    elapsed=(time.perf_counter()-start)*1000
    doc_vectors=all_vectors[:len(docs)]
    results=[]
    ranking_start=time.perf_counter()
    for row, query in zip(rows,all_vectors[len(docs):]):
        ranked=sorted(zip(names,doc_vectors),key=lambda x:(-sum(a*b for a,b in zip(query,x[1])),x[0]))
        top=[x[0] for x in ranked[:6]]
        rank=top.index(row[2])+1 if row[2] in top else 0
        lexical=[name for name,_ in shortlist(row[1],k=12,fuzzy=False,include_limited=True)]
        fuzzy=[name for name,_ in shortlist(row[1],k=12,fuzzy=True,include_limited=True)]
        hybrid=_fuse(lexical,[x[0] for x in ranked[:12]])
        def rank_in(items):
            items=items[:6]
            return items.index(row[2])+1 if row[2] in items else 0
        results.append({"id":row[0],"rank":rank,"lexical_rank":rank_in(lexical),
                        "fuzzy_rank":rank_in(fuzzy),"hybrid_rank":rank_in(hybrid)})
    return {"model":MODEL,"dataset":dataset,"eligible":len(rows),
            "top1":sum(r["rank"]==1 for r in results),
            "recall_at_6":sum(r["rank"]>0 for r in results),
            "comparison":{name:_metrics(results,key) for name,key in
                          (("semantic","rank"),("lexical","lexical_rank"),
                           ("fuzzy","fuzzy_rank"),("hybrid","hybrid_rank"))},
            "ranking_total_ms":round((time.perf_counter()-ranking_start)*1000,3),
            "batch_ms":round(elapsed,3),"execution_count":0,"results":results}


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-local-embedding",action="store_true")
    parser.add_argument("--dataset",choices=("development","evaluation"),default="evaluation")
    parser.add_argument("--limit",type=int,default=200)
    args=parser.parse_args()
    if not args.allow_local_embedding:
        parser.error("requires --allow-local-embedding")
    print(json.dumps(evaluate(opt_in=True,dataset=args.dataset,limit=args.limit),indent=2))
