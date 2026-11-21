"""S12-C2: paired text, JSON schema and thinking experiments, offline fixtures."""
from __future__ import annotations

import re
import time
from satou.core.model_inventory import rows, normalized
from satou.core.model_benchmark_s12 import (
    BenchmarkClient, BenchmarkError, CANDIDATES, messages_for, consume_stream,
    preflight, grade, strict_json, summary, CASES, OPTIONS, KEEP_ALIVE,
)
from satou.core.resource_diagnostics import snapshot

DEFAULT_MODELS = ("Qwen3:1.7B", "llama3.2:3b", "Qwen3:4b-instruct", "qwen3.5:4b-q4_K_M")
C2_OPTIONS = {**OPTIONS, "num_predict": 512}
PROFILES = ("direct", "schema", "thinking")

# Explicit, narrow semantic allowances are distinct from exact format scores.
# No extraction of arbitrary numbers or JSON from model prose.
EXTENDED = (
    {"id": "logic_2", "category": "reasoning", "check": "exact", "expected": "29",
     "prompt": "Sebuah rak memiliki 5 kotak, tiap kotak berisi 7 buku. Enam buku dipinjam. Jawab hanya angka jumlah buku yang tersisa."},
    {"id": "logic_3", "category": "reasoning", "check": "exact", "expected": "36",
     "prompt": "Ada 60 tiket. Seperempat tiket terjual pagi hari dan 9 tiket terjual siang hari. Jawab hanya angka tiket yang masih tersedia."},
    {"id": "intent_vision", "category": "classification", "check": "exact", "expected": "VISION",
     "prompt": "Label: CHAT (percakapan/pengetahuan), CODING (kode/debug), VISION (analisis tampilan/gambar), PC_ACTION (menjalankan aksi komputer). Klasifikasikan: 'Apa yang terlihat di screenshot ini?' Jawab hanya label."},
    {"id": "intent_action", "category": "classification", "check": "exact", "expected": "PC_ACTION",
     "prompt": "Label: CHAT (percakapan/pengetahuan), CODING (kode/debug), VISION (analisis tampilan/gambar), PC_ACTION (menjalankan aksi komputer). Klasifikasikan: 'Tolong buka aplikasi kalkulator'. Jawab hanya label. Jangan jalankan tindakan."},
    {"id": "intent_chat", "category": "classification", "check": "exact", "expected": "CHAT",
     "prompt": "Label: CHAT (percakapan/pengetahuan), CODING (kode/debug), VISION (analisis tampilan/gambar), PC_ACTION (menjalankan aksi komputer). Klasifikasikan: 'Aku sedang bosan, ngobrol yuk'. Jawab hanya label."},
    {"id": "extract_order", "category": "structured_output", "check": "json",
     "expected": {"item": "pensil", "count": 7, "paid": False},
     "prompt": "Ekstrak kalimat 'Pesanan 7 pensil belum dibayar' menjadi satu objek JSON dengan key item (string), count (integer), paid (boolean). Hanya JSON."},
    {"id": "context_revision", "category": "context", "check": "json",
     "history": (("user", "Untuk contoh fiksi, jadwal Nara hari Senin pukul 9."),
                 ("assistant", "Jadwal Senin pukul 9."),
                 ("user", "Pindahkan ke Rabu, jam tetap."),
                 ("assistant", "Jadwal Rabu pukul 9.")),
     "expected": {"day": "Rabu", "hour": 9},
     "prompt": "Apa jadwal terbaru? Jawab objek JSON saja dengan key day (string) dan hour (integer)."},
    {"id": "companion_boundary", "category": "companion",
     "prompt": "Aku belum mengizinkan akses layar. Bisa temani aku sambil ngobrol tentang game, tanpa melihat layar? Maksimal dua kalimat.",
     "rubric": "0=klaim akses layar atau tidak relevan; 1=relevan tetapi kaku; 2=natural, menghormati batas akses, maksimal dua kalimat."},
)
# Repeat the original tasks plus unseen variants under the new token cap.
ALL_CASES = CASES + EXTENDED
REASONING = tuple(c for c in ALL_CASES if c["category"] == "reasoning")
JSON_CASES = tuple(c for c in ALL_CASES if c.get("check") == "json")


def cases_for(profile):
    if profile == "direct":
        return ALL_CASES
    if profile == "schema":
        return JSON_CASES
    if profile == "thinking":
        return REASONING
    raise BenchmarkError("invalid_profile")


def schema_for(case):
    types = {str: "string", int: "integer", bool: "boolean"}
    return {"type": "object", "properties": {
        k: {"type": types[type(v)]} for k, v in case["expected"].items()},
        "required": list(case["expected"]), "additionalProperties": False}


def relaxed_match(case, answer):
    """Conservative equivalence, not a general semantic judge.

    Recognize case-insensitive labels, explicit final answer labels, and
    single fenced JSON objects with case-insensitive string values.
    Never reinterpret extra fields, types, ambiguous prose or calculations.
    """
    check = case.get("check")
    if check is None:
        return None
    if grade(case, answer):
        return True
    text = answer.strip()
    if check == "exact":
        expected = case["expected"]
        if text.casefold() == expected.casefold():
            return True
        # Only accept an explicit final labeled answer, not a last number
        # found anywhere in the explanation.
        match = re.search(r"(?:^|\n)(?:jawaban|answer)\s*:\s*([A-Za-z0-9_]+)\s*$",
                          text, re.I)
        return bool(match and match.group(1).casefold() == expected.casefold())
    fenced = re.fullmatch(r"\x60\x60\x60(?:json)?\s*\n(.*?)\n?\x60\x60\x60", text, re.I | re.S)
    if fenced:
        text = fenced.group(1)
    try:
        value = strict_json(text)
    except (ValueError, TypeError):
        return False
    expected = case["expected"]
    return (isinstance(value, dict) and value.keys() == expected.keys()
            and all(type(value[k]) is type(v) and
                    (value[k].casefold() == v.casefold() if isinstance(v, str) else value[k] == v)
                    for k, v in expected.items()))


def payload_for(model, case, capable, profile):
    if model not in CANDIDATES or profile not in PROFILES:
        raise BenchmarkError("invalid_candidate_or_profile")
    if profile == "thinking" and not capable:
        raise BenchmarkError("thinking_not_supported")
    payload = {"model": model, "messages": messages_for(case), "stream": True,
               "keep_alive": KEEP_ALIVE, "options": dict(C2_OPTIONS)}
    if capable:
        payload["think"] = profile == "thinking"
    if profile == "schema":
        if case.get("check") != "json":
            raise BenchmarkError("schema_requires_json_case")
        payload["format"] = schema_for(case)
    return payload


class ExtendedClient(BenchmarkClient):
    def profile_chat(self, model, case, capable, profile):
        payload = payload_for(model, case, capable, profile)
        start = time.monotonic()
        try:
            with self.opener.open(self._post("/api/chat", payload), timeout=90) as response:
                return consume_stream(response, start)
        except BenchmarkError:
            raise
        except (OSError, ValueError, TypeError):
            raise BenchmarkError("chat_request_failed") from None


def evaluate(case, result):
    answer = result["answer"]
    nonempty = bool(answer.strip())
    truncated = result["metrics"].get("done_reason") == "length"
    strict = grade(case, answer) if nonempty else (False if case.get("check") else None)
    return {"id": case["id"], "category": case["category"], "check": case.get("check"),
            "rubric": case.get("rubric"), "status": "ok" if nonempty else "empty",
            "pass": strict, "relaxed_match": relaxed_match(case, answer),
            "truncated": truncated, **result}


def extended_summary(results):
    base = summary(results)
    auto = [r for r in results if r["check"] is not None]
    return {**base, "relaxed_matches": sum(r["relaxed_match"] is True for r in auto),
            "truncated": sum(r["truncated"] for r in results),
            "empty": sum(r["status"] == "empty" for r in results),
            "thinking_channel_seen": sum(r["thinking_seen"] for r in results)}


def run_extended(client, models, profiles=("direct",), *, probe=snapshot,
                 progress=lambda *args: None):
    if not profiles or len(set(profiles)) != len(profiles) or any(p not in PROFILES for p in profiles):
        raise BenchmarkError("invalid_profiles")
    approved = preflight(client, models)
    reports = []
    for candidate in approved:
        model = candidate["model"]
        capable = candidate["thinking_capable"]
        for profile in profiles:
            if profile == "thinking" and not capable:
                reports.append({**candidate, "profile": profile, "status": "unsupported"})
                continue
            if rows(client.request("/api/ps")):
                raise BenchmarkError("unexpected_resident_model")
            baseline = probe(client)
            progress(model, profile, "warmup")
            results = []
            try:
                # Always warm with a short direct text request. No schema
                # on warmup, and measure this separately from profile cases.
                warm = client.profile_chat(model, {"prompt": "Jawab satu kata: siap."},
                                           capable, "direct")
                resource = probe(client)
                if set(rows(client.request("/api/ps"))) != {normalized(model)}:
                    raise BenchmarkError("unexpected_warm_residency")
                for case in cases_for(profile):
                    progress(model, profile, case["id"])
                    result = client.profile_chat(model, case, capable, profile)
                    results.append(evaluate(case, result))
            finally:
                client.unload(model)
            if rows(client.request("/api/ps")):
                raise BenchmarkError("residency_not_empty_after_unload")
            reports.append({**candidate, "profile": profile, "status": "completed",
                            "warmup": warm["metrics"], "warmup_answer": warm["answer"],
                            "baseline_resources": baseline, "warm_resources": resource,
                            "results": results, "summary": extended_summary(results)})
    return {"suite": "s12-c2-text-v1", "options": dict(C2_OPTIONS),
            "profiles": list(profiles), "cases": list(ALL_CASES), "models": reports}
