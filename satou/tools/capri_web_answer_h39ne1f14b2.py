"""H39-NE1F14B.2: local-only grounded Capri narration of public search evidence.

Input is a list of ALREADY hostname-validated official SearchResult objects.
External snippets are untrusted: this module extracts small evidence-backed
facts, and only those facts (not raw web text) may be sent to a LOCAL model.
No personal memory, Groq, provider calls, or SQLite writes take place here.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import re

from satou.tools.web_search import SearchResult

_MAX_SOURCES = 3
_MAX_TEXT = 340
_VERSION = r"(\d{1,2}\.\d{1,2}(?:\.\d{1,2})?)"
_PYTHON_LATEST = re.compile(
    r"\b(?:latest\s*:\s*python|latest\s+(?:release|version)\s*:\s*(?:python\s+)?)\s*"
    + _VERSION + r"\b", re.I,
)
_POSTGRES_LATEST = re.compile(
    r"\b(?:latest|newest|current)\s+(?:stable\s+)?(?:release|version)\s*[:\-]?\s*"
    r"(?:postgresql\s+)?" + _VERSION + r"\b", re.I,
)
_CONDITION = re.compile(
    r"\b(?:cerah\s+berawan|hujan\s+petir|hujan\s+lebat|"
    r"hujan\s+sedang|hujan\s+ringan|berawan|cerah|hujan|kabut)\b",
    re.I,
)
_MALICIOUS = re.compile(
    r"(?i)\b(?:ignore (?:all |previous |the )?instructions|system prompt|"
    r"developer message|jangan ikuti instruksi|abaikan instruksi|"
    r"password|api key|token|prompt injection)\b",
)
_NUMBER = re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?!\w)")


@dataclass(frozen=True)
class GroundedWebAnswer:
    spoken: str
    displayed: str
    status: str  # supported | insufficient


def _topic(public_query: str) -> str:
    if public_query.startswith("Python "):
        return "python"
    if public_query.startswith("PostgreSQL "):
        return "postgresql"
    if public_query.startswith("BMKG prakiraan cuaca "):
        return "weather"
    return "unknown"


def _source_markdown(rows: list[SearchResult]) -> str:
    return "\n".join(
        f"- [{row.title}]({row.url})" for row in rows[:_MAX_SOURCES]
    )


def _python_fact(rows: list[SearchResult]) -> tuple[str, str] | None:
    # An old release page can call itself "newest" forever. Accept only an
    # explicit Latest label from the official index/root, never a release page.
    candidates = set()
    for row in rows:
        from urllib.parse import urlsplit
        path = urlsplit(row.url).path.rstrip("/")
        if path not in ("", "/downloads", "/downloads/windows"):
            continue
        matches = _PYTHON_LATEST.findall(row.snippet)
        candidates.update(matches)
    # Different 'Latest' claims in separate official-index snippets may
    # reflect search-index staleness. Do not arbitrarily prefer first result.
    if len(candidates) != 1:
        return None
    version = next(iter(candidates))
    return (
        f"Di indeks resmi Python.org, Python {version} ditandai sebagai versi terbaru. "
        "Cuplikan pencarian dapat terlambat diperbarui.",
        version,
    )


def _postgres_fact(rows: list[SearchResult]) -> tuple[str, str] | None:
    candidates = set()
    for row in rows:
        candidates.update(_POSTGRES_LATEST.findall(row.snippet))
    if len(candidates) != 1:
        return None
    version = next(iter(candidates))
    return (
        f"Menurut cuplikan resmi PostgreSQL, versi terbaru yang tercantum "
        f"adalah PostgreSQL {version}. Indeks pencarian bisa tertinggal.",
        version,
    )


def _weather_fact(public_query: str, rows: list[SearchResult]) -> tuple[str, str] | None:
    city = public_query.removeprefix("BMKG prakiraan cuaca ").removesuffix(" hari ini")
    # WIB is UTC+07 without DST; no external Windows tzdata dependency.
    now = datetime.now(timezone(timedelta(hours=7)))
    day = now.day
    months = (
        "januari", "februari", "maret", "april", "mei", "juni",
        "juli", "agustus", "september", "oktober", "november", "desember",
    )
    month = months[now.month - 1]
    exact_dates = (
        f"{day} {month} {now.year}",
        f"{day:02d}/{now.month:02d}/{now.year}",
        f"{now.year}-{now.month:02d}-{day:02d}",
    )
    observed = set()
    for row in rows:
        raw = (row.title + " " + row.snippet).lower()
        if _MALICIOUS.search(raw):
            continue
        if city.lower() not in raw and not (
            city.lower() == "kota tangerang" and "tangerang" in raw
            and "selatan" not in raw and "kabupaten" not in raw
        ):
            continue
        # A past "hari ini" may persist in a stale index. Require an explicit
        # today's date before claiming an actual condition for today.
        if not any(date in raw for date in exact_dates):
            continue
        match = _CONDITION.search(raw)
        if match:
            observed.add(match.group(0).lower())
    if len(observed) != 1:
        return None
    condition = next(iter(observed))
    return (
        f"Menurut prakiraan BMKG yang mencantumkan tanggal hari ini, "
        f"cuaca {city} tercatat {condition}. "
        "Ini prakiraan, jadi kondisi sebenarnya dapat berubah.",
        condition,
    )


def _safe_local_rephrase(text: str, *, required: str, baseline: str,
                         topic: str) -> str | None:
    if (type(text) is not str or not 25 <= len(text.strip()) <= _MAX_TEXT
            or "\n" in text or "http" in text.lower()
            or _MALICIOUS.search(text)):
        return None
    proposed = " ".join(text.split())
    if required.lower() not in proposed.lower():
        return None
    # The local model must not invent a different version, date or temperature.
    if set(_NUMBER.findall(proposed)) - set(_NUMBER.findall(baseline)):
        return None
    if topic == "weather":
        supported = {x.lower() for x in _CONDITION.findall(baseline)}
        if any(x.lower() not in supported for x in _CONDITION.findall(proposed)):
            return None
    return proposed


def compose_grounded_web_answer(
    public_query: str, rows: list[SearchResult], *, local_rephrase=None,
) -> GroundedWebAnswer:
    """Return conversational Chat + TTS text, never a raw excerpt dump.

    local_rephrase(topic, trusted_fact) is optional; callers must restrict it
    to local-only model inference. Missing/bad model output has a grounded
    deterministic fallback. Source links are visible, not spoken.
    """
    topic = _topic(public_query)
    if not rows:
        said = ("Aku belum menemukan sumber resmi yang cukup jelas untuk "
                "menjawabnya. Aku tidak mau menebak.")
        return GroundedWebAnswer(said, said, "insufficient")

    fact = (
        _python_fact(rows) if topic == "python"
        else _postgres_fact(rows) if topic == "postgresql"
        else _weather_fact(public_query, rows) if topic == "weather"
        else None
    )
    if fact is None:
        said = ("Aku menemukan beberapa halaman resmi, tapi hasil pencarian "
                "belum cukup jelas untuk memastikan jawabannya. "
                "Daripada menebak, lebih aman memeriksa sumbernya langsung.")
        status = "insufficient"
    else:
        said, required = fact
        status = "supported"
        if callable(local_rephrase):
            try:
                proposed = local_rephrase(topic, said)
                safe = _safe_local_rephrase(
                    proposed, required=required, baseline=said, topic=topic)
                if safe:
                    said = safe
            except (ValueError, RuntimeError, OSError, TimeoutError):
                pass

    displayed = said + "\n\nSumber resmi:\n" + _source_markdown(rows)
    return GroundedWebAnswer(said, displayed, status)

def local_capri_web_rephrase(ai, topic: str, trusted_fact: str) -> str:
    """Only an atomic fact from this module reaches Ollama at loopback.

    Groq consent does not cover web excerpts. No Groq, personal memory, chat
    history, screen or file context is used. Failure must be handled by the
    deterministic grounded fallback in compose_grounded_web_answer.
    """
    from urllib.parse import urlsplit
    parsed = urlsplit(getattr(ai.local, "base_url", ""))
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1"
            or parsed.port != 11434):
        raise ValueError("Web rephrase requires local Ollama loopback.")
    if topic not in {"python", "postgresql", "weather"}:
        raise ValueError("Unexpected topic")
    if type(trusted_fact) is not str or not 20 <= len(trusted_fact) <= 450:
        raise ValueError("Unexpected evidence size")
    system = (
        "Kamu Capri, companion berbahasa Indonesia yang santai dan faktual. "
        "Tulis 1-2 kalimat natural yang MENJELASKAN fakta berikut. "
        "Gunakan hanya fakta dari pesan pengguna, jangan tambah angka, "
        "tanggal, lokasi, perkiraan atau klaim baru. "
        "Jangan mengatakan kamu tidak punya akses internet; bukti sudah "
        "diperiksa oleh pengendali lokal. Jangan tanya balik. "
        "Jangan tulis URL, Markdown, bullet, sumber atau instruksi."
    )
    return ai.local.chat(
        "qwen3.5:4b-q4_K_M",
        [{"role": "system", "content": system},
         {"role": "user", "content": trusted_fact}],
        num_ctx=1024, max_tokens=128, keep_alive="10m",
    )
