"""CIAE H40 native wire-format proposals, synthetic benchmark only.

No transport, no API key access, no tool dispatch, no user-history ingestion.
Adapters are intentionally separate from the live Capri request route.
"""
from __future__ import annotations

import json
from satou.tools.ciae_intent_baseline_h40 import CASES, Case
from satou.tools.ciae_eval_cases_h40 import ROWS
from satou.tools.ciae_eval_runner_h40 import freeze
from satou.tools.ciae_tool_catalog_h40 import catalog, decode, schema, shortlist

# Fixed evaluation IDs only, never arbitrary user input. Context, conditions,
# and multi-step requests are outside the single-call provider schema.
EVAL_CASES = tuple(Case(row["id"], row["text"], freeze(row["expected"]), row["category"])
                   for row in ROWS if row["context"] is None and row["condition"] is None
                   and row["category"] != "multi_step")
FIXTURES = {case.case_id: case for case in (*CASES, *EVAL_CASES)}
GROQ_MODEL = "openai/gpt-oss-20b"
OLLAMA_MODEL = "qwen3.5:4b-q4_K_M"
SYSTEM = (
    "Pilih maksimal satu fungsi yang tepat untuk permintaan pengguna. "
    "Gunakan nama aplikasi kanonik: calculator, notepad, paint, file explorer. "
    "Jangan panggil fungsi untuk percakapan, penjelasan, saran, negasi, "
    "instruksi ambigu, bersyarat, multi-step atau di luar kemampuan. "
    "Jangan mengarang argumen. Jika fungsi tidak cocok, jangan panggil fungsi. "
    "Ini simulasi; tidak ada fungsi yang benar-benar dijalankan."
)


OLLAMA_PROFILES = {
    "baseline": (None, 256),
    "no-think-128": (False, 128),
    "no-think-256": (False, 256),
    "no-think-512": (False, 512),
    "default-512": (None, 512),
}


def fixture_payload(case_id, provider, *, retrieval=True, k=6, fuzzy=True, profile="baseline"):
    if profile not in OLLAMA_PROFILES or (provider == "groq" and profile != "baseline"):
        raise ValueError("bad_profile")
    if type(case_id) is not str or case_id not in FIXTURES:
        raise ValueError("unknown_fixture")
    if provider not in ("groq", "ollama") or type(retrieval) is not bool or type(fuzzy) is not bool:
        raise ValueError("bad_provider")
    case = FIXTURES[case_id]
    if retrieval:
        allowed = tuple(name for name, _ in shortlist(case.text,k=k,fuzzy=fuzzy,include_limited=True))
    else:
        allowed = tuple(entry.tool_id for entry in catalog())
    # Empty shortlist means abstain locally, not send a model request.
    if not allowed:
        return None, ()
    body = {
        "model": GROQ_MODEL if provider == "groq" else OLLAMA_MODEL,
        "messages": [{"role":"system","content":SYSTEM},{"role":"user","content":case.text}],
        "tools": [schema(name) for name in allowed],
        "stream": False,
    }
    if provider == "groq":
        body.update(tool_choice="auto",parallel_tool_calls=False,
                    reasoning_effort="low",include_reasoning=False,max_completion_tokens=256)
    else:
        thinking, budget = OLLAMA_PROFILES[profile]
        body["options"] = {"temperature":0,"num_ctx":4096,"num_predict":budget}
        if thinking is not None:
            body["think"] = thinking
    if len(json.dumps(body,ensure_ascii=False).encode("utf-8")) > 50000:
        raise ValueError("request_too_large")
    return body,allowed


def _unique_pairs(pairs):
    out = {}
    for key,value in pairs:
        if key in out:
            raise ValueError("duplicate_key")
        out[key]=value
    return out


def _bad_constant(_):
    raise ValueError("invalid_number")


def _json(raw, limit):
    if type(raw) is not str or len(raw.encode("utf-8")) > limit:
        raise ValueError("invalid_json")
    return json.loads(raw,object_pairs_hook=_unique_pairs,parse_constant=_bad_constant)


def parse_reply(raw, provider, allowed):
    """Returns a typed proposal or None; raises ValueError on invalid wire data.

    Correct schema does not establish correct user intent or authorization.
    Non-tool content is never parsed as a command.
    """
    try:
        root = _json(raw,64000)
        if type(root) is not dict or root.get("error") is not None:
            raise ValueError("provider_error")
        if provider == "groq":
            choices = root.get("choices")
            if type(choices) is not list or len(choices) != 1 or type(choices[0]) is not dict:
                raise ValueError("invalid_choices")
            choice = choices[0]
            message = choice.get("message")
            finish = choice.get("finish_reason")
            if finish not in ("stop","tool_calls"):
                raise ValueError("incomplete_reply")
        elif provider == "ollama":
            if root.get("done") is not True or root.get("done_reason","stop") != "stop":
                raise ValueError("incomplete_reply")
            message = root.get("message")
            finish = None
        else:
            raise ValueError("bad_provider")
        if type(message) is not dict or message.get("role") != "assistant":
            raise ValueError("invalid_message")
        calls = message.get("tool_calls")
        if calls is None or calls == []:
            if finish == "tool_calls":
                raise ValueError("missing_call")
            return None
        if type(calls) is not list or len(calls) != 1 or type(calls[0]) is not dict:
            raise ValueError("invalid_calls")
        if provider == "groq" and (finish != "tool_calls" or calls[0].get("type") != "function"):
            raise ValueError("invalid_call")
        function = calls[0].get("function")
        if type(function) is not dict or not {"name","arguments"} <= set(function):
            raise ValueError("invalid_function")
        args = function["arguments"]
        if provider == "groq":
            args = _json(args,8000)
        return decode(function["name"],args,allowed)
    except (TypeError, KeyError, UnicodeError, RecursionError, OverflowError, AttributeError) as exc:
        raise ValueError("invalid_response") from None
