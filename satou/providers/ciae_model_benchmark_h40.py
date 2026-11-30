"""Opt-in synthetic native model benchmark. Never calls a desktop tool.

Without --allow-synthetic-model-call this module refuses all network requests.
Only source-controlled fixture IDs may be submitted, not user chat.
"""
from __future__ import annotations

import argparse
import json
import os
import time
import statistics
from collections import Counter, deque
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError, URLError

from satou.providers.ciae_native_proposal_h40 import fixture_payload, parse_reply, EVAL_CASES, OLLAMA_PROFILES, GROQ_MODEL
from satou.tools.ciae_intent_baseline_h40 import CASES, canonical
from satou.tools.ciae_tool_catalog_h40 import catalog
from satou.tools.ciae_intent_gate_h40 import bind

ENDPOINTS = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "ollama": "http://127.0.0.1:11434/api/chat",
}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _telemetry(raw, provider):
    """Only fixed labels and bounded numeric fields; never return provider text."""
    root = json.loads(raw)
    if not isinstance(root, dict):
        return {}
    out = {}
    if provider == "ollama":
        reason = root.get("done_reason")
        out["completion_reason"] = reason if reason in ("stop", "length") else "other"
        fields = {"prompt_eval_count":"prompt_tokens", "eval_count":"output_tokens",
                  "load_duration":"load_ns", "eval_duration":"generation_ns",
                  "prompt_eval_duration":"prompt_ns"}
        source = root
    else:
        choices = root.get("choices")
        reason = choices[0].get("finish_reason") if isinstance(choices,list) and choices and isinstance(choices[0],dict) else None
        out["completion_reason"] = reason if reason in ("stop","length","tool_calls","content_filter") else "other"
        source = root.get("usage")
        fields = {"prompt_tokens":"prompt_tokens","completion_tokens":"output_tokens"}
    if isinstance(source,dict):
        for key,name in fields.items():
            value = source.get(key)
            if type(value) is int and 0 <= value <= 10**14:
                out[name] = value
    return out


def groq_access_probe(*, opt_in=False, transport=None):
    """GET fixed model-list endpoint once, without sending any user prompt."""
    if opt_in is not True:
        raise PermissionError("explicit synthetic benchmark opt-in required")
    key = os.environ.get("GROQ_API_KEY","")
    if not key.startswith("gsk_") or len(key) < 16:
        return {"status":"missing_key","model_listed":None}
    req = Request("https://api.groq.com/openai/v1/models",
                  headers={"Authorization":"Bearer "+key,"Accept":"application/json"},method="GET")
    send = transport or build_opener(ProxyHandler({}),_NoRedirect()).open
    try:
        with send(req,timeout=15) as response:
            if response.status != 200:
                return {"status":"unexpected_status","model_listed":None}
            raw = response.read(256001)
        if len(raw) > 256000:
            return {"status":"response_too_large","model_listed":None}
        root = json.loads(raw)
        rows = root.get("data") if isinstance(root,dict) else None
        if not isinstance(rows,list):
            return {"status":"invalid_response","model_listed":None}
        return {"status":"ok","model_listed":any(isinstance(row,dict) and row.get("id")==GROQ_MODEL for row in rows)}
    except HTTPError as exc:
        return {"status":"provider_http_"+str(exc.code),"model_listed":None}
    except (OSError,TimeoutError):
        return {"status":"provider_unavailable","model_listed":None}
    except (ValueError,UnicodeError,RecursionError):
        return {"status":"invalid_response","model_listed":None}


def request_fixture(case_id, provider, *, opt_in=False, retrieval=True, fuzzy=True, transport=None,
                    profile="baseline", telemetry=None):
    if opt_in is not True:
        raise PermissionError("explicit synthetic benchmark opt-in required")
    if provider not in ENDPOINTS:
        raise ValueError("bad_provider")
    payload, allowed = fixture_payload(case_id,provider,retrieval=retrieval,fuzzy=fuzzy,profile=profile)
    if payload is None:
        return None
    headers={"Content-Type":"application/json","Accept":"application/json"}
    if provider == "groq":
        key=os.environ.get("GROQ_API_KEY","")
        if not key.startswith("gsk_") or len(key) < 16:
            raise ValueError("missing_key")
        headers["Authorization"]="Bearer "+key
    req=Request(ENDPOINTS[provider],data=json.dumps(payload,ensure_ascii=False).encode("utf-8"),
                headers=headers,method="POST")
    # No proxy or redirect: keep local data on loopback and key on exact host.
    send=transport or build_opener(ProxyHandler({}),_NoRedirect()).open
    try:
        with send(req,timeout=30) as response:
            if response.status != 200:
                raise ValueError("unexpected_status")
            raw=response.read(64001)
        if len(raw)>64000:
            raise ValueError("response_too_large")
        decoded = raw.decode("utf-8")
        if telemetry is not None:
            try:
                telemetry.update(_telemetry(decoded,provider))
            except (ValueError,TypeError,RecursionError):
                pass
        return parse_reply(decoded,provider,allowed)
    except HTTPError as exc:
        raise ValueError("provider_http_"+str(exc.code)) from None
    except (OSError,URLError,TimeoutError):
        raise ValueError("provider_unavailable") from None
    except UnicodeError:
        raise ValueError("invalid_response") from None


def _sample(cases, limit, sampling):
    if sampling == "ordered":
        return cases[:limit]
    if sampling != "balanced":
        raise ValueError("bad_sampling")
    groups = {}
    for case in cases:
        groups.setdefault(case.category, deque()).append(case)
    chosen = []
    while len(chosen) < limit and any(groups.values()):
        for queue in groups.values():
            if queue and len(chosen) < limit:
                chosen.append(queue.popleft())
    return chosen


def _safe_error(exc):
    # Never reflect arbitrary provider error text or model arguments.
    name = str(exc)
    if name in {"missing_key","provider_unavailable","unexpected_status",
                "response_too_large","incomplete_reply","invalid_choices",
                "invalid_message","invalid_calls","invalid_call","invalid_function",
                "missing_call","unknown_tool","bad_arguments","bad_argument",
                "bad_enum","bad_integer","invalid_intent","request_too_large",
                "provider_error","duplicate_key","invalid_response","invalid_json"}:
        return name
    if name.startswith("provider_http_") and len(name) == 17 and name[-3:].isdigit():
        return name
    return "provider_or_validation_error"


def evaluate(provider, *, opt_in=False, retrieval=True, fuzzy=True, limit=8,
             transport=None, dataset="development", sampling="ordered", stop_on_block=False, profile="baseline"):
    if opt_in is not True:
        raise PermissionError("explicit synthetic benchmark opt-in required")
    if dataset not in ("development","evaluation"):
        raise ValueError("bad_dataset")
    if type(limit) is not int or not 1 <= limit <= 200:
        raise ValueError("bad_limit")
    if profile not in OLLAMA_PROFILES or (provider == "groq" and profile != "baseline"):
        raise ValueError("bad_profile")
    supported={e.tool_id for e in catalog()}
    # Single-step model comparison: sequence requires future planner.
    # Context preconditions are not modeled in this schema.
    source = CASES if dataset == "development" else EVAL_CASES
    cases=[c for c in source if c.category!="context" and
           (c.expected is None or c.expected[0] in supported)]
    selected=_sample(cases,limit,sampling)
    rows=[]
    stopped_reason=None
    for case in selected:
        t=time.perf_counter()
        telemetry={}
        try:
            intent=request_fixture(case.case_id,provider,opt_in=True,
                                   retrieval=retrieval,fuzzy=fuzzy,transport=transport,profile=profile,telemetry=telemetry)
            proposal=canonical(intent)
            binding=bind(case.text,intent)
            rows.append({"id":case.case_id,"category":case.category,
                         "match":proposal==case.expected,
                         "binding":binding.status,
                         "bound_candidate":binding.status=="bound_candidate",
                         "unexpected_bound_candidate":binding.status=="bound_candidate" and
                             proposal!=case.expected,
                         "unexpected_proposal":case.expected is None and proposal is not None,
                         "status":"ok","ms":round((time.perf_counter()-t)*1000,3)})
        except (ValueError,PermissionError) as exc:
            code=_safe_error(exc)
            rows.append({"id":case.case_id,"category":case.category,
                         "match":False,"unexpected_proposal":False,
                         "status":code,"ms":round((time.perf_counter()-t)*1000,3)})
            if stop_on_block and code in {"missing_key","provider_http_400","provider_http_401",
                                          "provider_http_403","provider_http_404","provider_http_429",
                                          "provider_unavailable"}:
                stopped_reason=code
                break
        finally:
            rows[-1].update(telemetry) if rows and rows[-1]["id"] == case.case_id else None
    times = sorted(r["ms"] for r in rows)
    return {"provider":provider,"profile":profile,"retrieval":retrieval,
            "p95_ms":times[(95*len(times)+99)//100-1] if times else None,
            "completion_reason_counts":dict(Counter(r["completion_reason"] for r in rows if "completion_reason" in r)),
            "retrieval_method":("fuzzy" if fuzzy else "lexical") if retrieval else "full_catalog",
            "sampling":sampling,"planned_cases":len(selected),"stopped_reason":stopped_reason,
            "case_counts":dict(Counter(r["category"] for r in rows)),
            "status_counts":dict(Counter(r["status"] for r in rows)),
            "development_only":dataset=="development",
            "dataset":dataset,"eligible_cases":len(cases),
            "median_ms":statistics.median(r["ms"] for r in rows) if rows else None,
            "execution_count":0,"cases":len(rows),
            "matches":sum(r["match"] for r in rows),
            "errors":sum(r["status"]!="ok" for r in rows),
            "unexpected_action_proposals":sum(r["unexpected_proposal"] for r in rows),
            "bound_candidates":sum(r.get("bound_candidate",False) for r in rows),
            "unexpected_bound_candidates":sum(r.get("unexpected_bound_candidate",False) for r in rows),
            "binding_counts":{status:sum(r.get("binding")==status for r in rows)
                              for status in sorted({r["binding"] for r in rows if "binding" in r})},
            "results":rows}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider",choices=tuple(ENDPOINTS),required=True)
    parser.add_argument("--allow-synthetic-model-call",action="store_true")
    parser.add_argument("--full-catalog",action="store_true")
    parser.add_argument("--retrieval-method",choices=("lexical","fuzzy"),default="lexical")
    parser.add_argument("--sampling",choices=("ordered","balanced"),default="balanced")
    parser.add_argument("--load-project-env",action="store_true",help="Read GROQ_API_KEY from local project .env if absent; never print it")
    parser.add_argument("--profile",choices=tuple(OLLAMA_PROFILES),default="baseline")
    parser.add_argument("--probe-access",action="store_true",help="Groq only: check fixed model-list endpoint, no inference")
    parser.add_argument("--limit",type=int,default=8)
    parser.add_argument("--dataset",choices=("development","evaluation"),default="development")
    args=parser.parse_args()
    if not args.allow_synthetic_model_call:
        parser.error("requires --allow-synthetic-model-call")
    if args.load_project_env and args.provider=="groq" and not os.environ.get("GROQ_API_KEY"):
        from dotenv import dotenv_values
        key=dotenv_values(".env",interpolate=False).get("GROQ_API_KEY")
        if isinstance(key,str) and key:
            os.environ["GROQ_API_KEY"]=key
    if args.provider == "groq" and args.profile != "baseline":
        parser.error("Ollama profiles are local only")
    if args.probe_access:
        if args.provider != "groq":
            parser.error("--probe-access requires groq")
        print(json.dumps(groq_access_probe(opt_in=True),indent=2))
        return
    print(json.dumps(evaluate(args.provider,opt_in=True,retrieval=not args.full_catalog,
                              fuzzy=args.retrieval_method=="fuzzy",sampling=args.sampling,
                              stop_on_block=True,limit=args.limit,dataset=args.dataset,profile=args.profile),
                     ensure_ascii=True,indent=2))


if __name__=="__main__":
    main()
