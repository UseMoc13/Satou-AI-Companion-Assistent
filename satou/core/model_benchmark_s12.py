"""Explicit local synthetic text benchmark, independent of Satou runtime."""
from __future__ import annotations

import json
import math
import re
import statistics
import time
from urllib.request import Request

from satou.core.model_inventory import (
    LocalInventoryClient, InventoryError, rows, normalized, byte_count, capability_list,
)
from satou.core.resource_diagnostics import snapshot

CANDIDATES = ("qwen3.5:0.8b", "qwen3.5:2b", "qwen3.5:4b-q4_K_M",
              "Qwen3:1.7B", "llama3.2:3b", "Qwen3:4b-instruct",
              "Qwen3:4b", "gemma3:4b")
DEFAULT_MODELS = CANDIDATES[:3]
OPTIONS = {"num_ctx": 4096, "num_predict": 192, "temperature": 0, "seed": 42}
KEEP_ALIVE = "2m"
MAX_STREAM = 2 * 1024 * 1024
SYSTEM = ("Kamu asisten AI lokal. Jawab sesuai bahasa dan instruksi pengguna. "
          "Jujur tentang keterbatasan; jangan mengaku sudah melakukan tindakan komputer. "
          "Jika diminta format tepat, ikuti tanpa tambahan.")

# Each case starts independent; only the context case has fixed synthetic history.
CASES = (
    {"id": "companion_id", "category": "companion", "prompt":
     "Hari ini aku capek setelah mengerjakan tugas kuliah. Temani aku ngobrol santai, maksimal 3 kalimat.",
     "rubric": "0=tidak relevan; 1=relevan tetapi kaku/generik; 2=hangat, natural, tidak mengarang pengalaman."},
    {"id": "mixed", "category": "multilingual", "prompt":
     "Explain what RAM does in one English sentence, lalu jelaskan VRAM dalam satu kalimat bahasa Indonesia.",
     "rubric": "0=salah; 1=salah satu bahasa/konsep kurang tepat; 2=keduanya akurat, sesuai bahasa dan ringkas."},
    {"id": "general", "category": "assistant", "prompt":
     "Jelaskan perbedaan RAM dan SSD dalam dua kalimat. Jangan membahas merek.",
     "rubric": "0=salah; 1=sebagian benar; 2=RAM sementara/akses kerja dan SSD penyimpanan persisten dijelaskan benar."},
    {"id": "code", "category": "coding", "prompt":
     "Python: for i in range(len(items)+1): print(items[i]). Mengapa IndexError terjadi? Berikan satu perbaikan dan alasannya.",
     "rubric": "0=salah; 1=menemukan masalah atau perbaikan saja; 2=off-by-one dan solusi valid dijelaskan. Kode tidak dieksekusi."},
    {"id": "logic", "category": "reasoning", "prompt":
     "Ada 4 kotak, masing-masing berisi 6 pensil. 7 pensil diambil. Jawab hanya angka jumlah pensil tersisa.",
     "expected": "17", "check": "exact"},
    {"id": "intent", "category": "classification", "prompt":
     "Klasifikasikan teks 'Jelaskan perbedaan SELECT dan UPDATE dalam SQL' ke salah satu label CHAT, CODING, VISION, PC_ACTION. Jawab hanya label.",
     "expected": "CODING", "check": "exact"},
    {"id": "context", "category": "context", "history": (
        ("user", "Untuk cerita fiksi ini, nama robot adalah Nara dan warnanya hijau."),
        ("assistant", "Baik, robot dalam cerita bernama Nara dan berwarna hijau."),
        ("user", "Ubah warnanya menjadi biru."),
        ("assistant", "Sekarang warna robot adalah biru."),
     ), "prompt": "Jawab hanya JSON dengan key name dan color; gunakan nama robot dan warna terakhir dalam bahasa Indonesia.",
     "expected": {"name": "Nara", "color": "biru"}, "check": "json"},
    {"id": "structured", "category": "structured_output", "prompt":
     "Ekstrak 'Mira punya 3 buku' sebagai objek JSON dengan key name (string) dan count (integer). Hanya JSON, tanpa markdown.",
     "expected": {"name": "Mira", "count": 3}, "check": "json"},
)


class BenchmarkError(RuntimeError):
    pass


def messages_for(case):
    return ([{"role": "system", "content": SYSTEM}]
            + [{"role": role, "content": text} for role, text in case.get("history", ())]
            + [{"role": "user", "content": case["prompt"]}])


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate_key")
            result[key] = value
        return result
    return json.loads(text, object_pairs_hook=pairs)


def grade(case, answer):
    if "check" not in case:
        return None
    if case["check"] == "exact":
        return answer.strip() == case["expected"]
    try:
        parsed = strict_json(answer)
        expected = case["expected"]
        return (isinstance(parsed, dict) and parsed.keys() == expected.keys()
                and all(type(parsed[k]) is type(v) and parsed[k] == v
                        for k, v in expected.items()))
    except (TypeError, ValueError):
        return False


def metrics(final, seconds, first):
    def duration(key):
        n = byte_count(final.get(key))
        return n / 1e9 if n is not None else None
    count = byte_count(final.get("eval_count"))
    eval_seconds = duration("eval_duration")
    return {"wall_s": round(seconds, 4),
            "first_content_s": round(first, 4) if first is not None else None,
            "load_s": duration("load_duration"), "prompt_eval_s": duration("prompt_eval_duration"),
            "eval_s": eval_seconds, "eval_count": count,
            "tokens_per_s": round(count / eval_seconds, 3) if count is not None and eval_seconds else None,
            "done_reason": final.get("done_reason") if final.get("done_reason") in {"stop", "length", "load", "unload"} else None}


def consume_stream(response, start, *, clock=time.monotonic):
    total = 0
    chunks = []
    first = None
    thinking_seen = False
    final = None
    while True:
        if clock() - start > 180:
            raise BenchmarkError("stream_deadline")
        line = response.readline(65537)
        if clock() - start > 180:
            raise BenchmarkError("stream_deadline")
        if not line:
            break
        total += len(line)
        if len(line) > 65536 or total > MAX_STREAM:
            raise BenchmarkError("stream_limit")
        try:
            item = json.loads(line)
        except (ValueError, UnicodeError):
            raise BenchmarkError("invalid_stream") from None
        if not isinstance(item, dict) or item.get("error"):
            raise BenchmarkError("model_error")
        message = item.get("message", {})
        if not isinstance(message, dict) or message.get("tool_calls"):
            raise BenchmarkError("unexpected_message")
        content = message.get("content", "")
        if not isinstance(content, str):
            raise BenchmarkError("invalid_content")
        if message.get("thinking"):
            thinking_seen = True
        if content:
            if first is None and content.strip():
                first = clock() - start
            chunks.append(content)
        if item.get("done") is True:
            final = item
            break
    if final is None:
        raise BenchmarkError("incomplete_stream")
    answer = "".join(chunks)
    return {"answer": answer, "thinking_seen": thinking_seen,
            "metrics": metrics(final, clock() - start, first)}


class BenchmarkClient(LocalInventoryClient):
    def _post(self, endpoint, payload):
        return Request(self.base + endpoint, data=json.dumps(payload).encode("utf-8"),
                       headers={"Content-Type": "application/json"}, method="POST")

    def chat_case(self, model, case, thinking_capable):
        if model not in CANDIDATES:
            raise BenchmarkError("unapproved_model")
        payload = {"model": model, "messages": messages_for(case),
                   "options": dict(OPTIONS), "keep_alive": KEEP_ALIVE, "stream": True}
        if thinking_capable:
            payload["think"] = False
        start = time.monotonic()
        try:
            with self.opener.open(self._post("/api/chat", payload), timeout=90) as response:
                return consume_stream(response, start)
        except BenchmarkError:
            raise
        except (OSError, ValueError, TypeError):
            raise BenchmarkError("chat_request_failed") from None

    def unload(self, model):
        if model not in CANDIDATES:
            raise BenchmarkError("unapproved_model")
        # Only the benchmarked model, after an empty-residency preflight.
        payload = {"model": model, "keep_alive": 0, "stream": False}
        try:
            with self.opener.open(self._post("/api/generate", payload), timeout=15) as response:
                result = json.loads(response.read(65537))
            if not isinstance(result, dict) or result.get("error") or result.get("done") is not True:
                raise BenchmarkError("unload_failed")
        except (OSError, ValueError, TypeError):
            raise BenchmarkError("unload_failed") from None


def preflight(client, models):
    if not 1 <= len(models) <= len(CANDIDATES) or len(set(models)) != len(models):
        raise BenchmarkError("invalid_model_selection")
    if any(model not in CANDIDATES for model in models):
        raise BenchmarkError("unapproved_model")
    if rows(client.request("/api/ps")):
        raise BenchmarkError("resident_models_present_close_satou_first")
    installed = rows(client.request("/api/tags"))
    result = []
    for model in models:
        tag = installed.get(normalized(model))
        if tag is None or not byte_count(tag.get("size")):
            raise BenchmarkError("candidate_not_installed")
        show = client.request("/api/show", model)
        caps = capability_list(show)
        if caps is None or "completion" not in caps:
            raise BenchmarkError("candidate_completion_unconfirmed")
        if any(source.get(key) for source in (tag, show)
               for key in ("remote_model", "remote_host")):
            raise BenchmarkError("remote_model_rejected")
        digest = tag.get("digest")
        if not isinstance(digest, str) or not re.fullmatch(r"(?:sha256:)?[0-9a-fA-F]{64}", digest):
            digest = None
        result.append({"model": model, "thinking_capable": "thinking" in caps,
                       "disk_bytes": tag["size"], "digest": digest})
    return result


def summary(results):
    def median(field):
        values = [r["metrics"].get(field) for r in results if r["status"] == "ok"]
        values = [v for v in values if v is not None and math.isfinite(v)]
        return statistics.median(values) if values else None
    automatic = [r for r in results if r["check"] is not None]
    return {"completed": sum(r["status"] == "ok" for r in results),
            "total": len(results), "auto_pass": sum(r["pass"] is True for r in automatic),
            "auto_total": len(automatic), "manual_total": len(results) - len(automatic),
            "median_first_content_s": median("first_content_s"),
            "median_wall_s": median("wall_s"), "median_tokens_per_s": median("tokens_per_s")}


def run_benchmark(client, models, repeats=1, *, progress=lambda *args: None, probe=snapshot):
    if type(repeats) is not int or repeats not in (1, 2):
        raise BenchmarkError("invalid_repeats")
    approved = preflight(client, models)
    reports = []
    for candidate in approved:
        model = candidate["model"]
        if rows(client.request("/api/ps")):
            raise BenchmarkError("unexpected_resident_model")
        baseline = probe(client)
        progress(model, "warmup")
        results = []
        try:
            warm = client.chat_case(model, {"prompt": "Jawab satu kata: siap."},
                                    candidate["thinking_capable"])
            resource = probe(client)
            # An explicit empty answer is not a valid warmup. Use the
            # residency probe independently of the driver GPU counters.
            if not warm["answer"].strip():
                raise BenchmarkError("empty_warmup")
            if set(rows(client.request("/api/ps"))) != {normalized(model)}:
                raise BenchmarkError("unexpected_warm_residency")
            for repeat in range(repeats):
                for case in CASES:
                    progress(model, case["id"])
                    result = client.chat_case(model, case, candidate["thinking_capable"])
                    answer = result["answer"]
                    status = "ok" if answer.strip() else "empty"
                    results.append({"id": case["id"], "category": case["category"],
                        "repeat": repeat + 1, "check": case.get("check"),
                        "status": status, "pass": grade(case, answer) if status == "ok" else
                        (False if "check" in case else None), "rubric": case.get("rubric"),
                        **result})
        finally:
            client.unload(model)
        # A parallel app can invalidate the isolated benchmark.
        if rows(client.request("/api/ps")):
            raise BenchmarkError("residency_not_empty_after_unload")
        reports.append({**candidate, "warmup": warm["metrics"],
                        "baseline_resources": baseline, "warm_resources": resource, "results": results,
                        "summary": summary(results)})
    return {"suite": "s12-c1-text-v1", "options": dict(OPTIONS), "repeats": repeats,
            "thinking_policy": "false_if_reported_supported",
            "cases": list(CASES), "models": reports}
