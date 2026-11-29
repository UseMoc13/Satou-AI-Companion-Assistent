"""Consent-gated Capri Web Search; user-facing answers are spoken, not raw snippets.

WebSearch uses fixed public queries only. Titles and excerpts are untrusted,
official HTTPS result links are shown separately, and local-only synthesis
can use extracted facts but never raw search results or personal memory.
"""
from dataclasses import dataclass
import re
import time
from urllib.parse import urlsplit

from satou.tools.capri_web_policy_h39ne1f14a import (
    WebOffer, create_web_offer, plan_capri_web_search, resolve_web_offer,
)
from satou.tools.web_search import SearchError, SearchResult, search_web
from satou.tools.capri_web_answer_h39ne1f14b2 import compose_grounded_web_answer

_KEYS = {"tavily": "tavily_api_key", "serpapi": "serpapi_key"}
_OPTOUT = re.compile(
    r"\b(?:jangan|tanpa|tidak usah|tidak perlu|no web|do not|don't|offline)\b",
    re.IGNORECASE,
)
_SESSION_LIMIT = 10
_FAILURE = "Pencarian web gagal. Aku belum bisa memverifikasi informasi terbarunya."


class WebReply(str):
    """Compatible with old string clients; `spoken` excludes links and consent metadata."""

    def __new__(cls, displayed: str, *, spoken: str | None = None):
        result = str.__new__(cls, displayed)
        result.spoken = displayed if spoken is None else spoken
        return result


@dataclass
class CapriWebChat:
    pending: tuple[WebOffer, str] | None = None
    requests: int = 0

    def reply(self, settings, request_id, text, cancel, *, source="chat",
              transcript_confirmed=False, search=search_web, local_rephrase=None):
        """Handle typed turns or F8-confirmed answers to an existing web offer."""
        if source != "chat" and (source != "f9" or not transcript_confirmed):
            return None
        previous, self.pending = self.pending, None
        if cancel.is_set() or not getattr(settings, "assistant_enabled", True):
            return None
        if previous:
            offer, original = previous
            resolution = resolve_web_offer(
                offer, text, now=time.monotonic(), source=source,
                transcript_confirmed=transcript_confirmed,
            )
            if resolution.status == "declined":
                return WebReply("Baik, kita nggak perlu cari dulu.")
            if resolution.status == "approved":
                decision = plan_capri_web_search(
                    settings, original, capability_ready=True)
                if (decision.action != "ask" or decision.mode == "off"
                        or decision.public_query != offer.public_query
                        or decision.provider != offer.provider):
                    return WebReply(
                        "Pengaturan pencarian berubah. Coba tanyakan lagi, ya.")
                return self._search(
                    settings, decision, cancel, search, local_rephrase=local_rephrase)
            if (resolution.status == "expired"
                    and resolve_web_offer(offer, text, now=offer.expires_at).status
                    == "approved"):
                return WebReply(
                    "Izin pencariannya sudah kedaluwarsa. Mau ajukan lagi?")

        if source != "chat" or _OPTOUT.search(text):
            return None
        decision = plan_capri_web_search(
            settings, text, capability_ready=True)
        if decision.action == "execute_when_ready":
            return self._search(
                settings, decision, cancel, search, local_rephrase=local_rephrase)
        if decision.action == "ask":
            if problem := self._availability(settings, decision.provider):
                return WebReply(problem)
            offer = create_web_offer(decision, request_id, now=time.monotonic())
            if offer:
                self.pending = (offer, text)
                # Exact provider + public query remain visible for consent
                # transparency, but are NEVER part of the spoken dialogue.
                details = (
                    f"\n\n_Pencarian publik: {offer.public_query} "
                    f"({offer.provider})_\n\n"
                    "Balas **Ya, cari** atau **Tidak dulu**."
                )
                return WebReply(offer.prompt + details, spoken=offer.prompt)
        return None

    def _availability(self, settings, provider):
        if provider not in _KEYS:
            return "Capri Web memerlukan Tavily atau SerpApi."
        if not getattr(settings, _KEYS[provider], "").strip():
            return ("Kunci penyedia pencarian belum diatur, jadi "
                    "aku belum bisa mencari informasi terbaru.")
        if self.requests >= _SESSION_LIMIT:
            return "Batas pencarian web sesi ini sudah tercapai."
        return None

    def _search(self, settings, decision, cancel, search, *, local_rephrase=None):
        if cancel.is_set():
            return WebReply("Pencarian dibatalkan.")
        if problem := self._availability(settings, decision.provider):
            return WebReply(problem)
        self.requests += 1
        print(f"[H39-NE1F14B] Capri web dispatch provider={decision.provider}")
        try:
            rows = search(
                decision.public_query, provider=decision.provider,
                tavily_depth="basic",
                api_key=getattr(settings, _KEYS[decision.provider]),
                count=settings.web_search_results,
                timeout=settings.web_search_timeout,
            )
        except (SearchError, ValueError, OSError):
            return WebReply(_FAILURE)
        if cancel.is_set():
            return WebReply("Pencarian dibatalkan.")

        if decision.public_query.startswith("Python "):
            official = "python.org"
        elif decision.public_query.startswith("PostgreSQL "):
            official = "postgresql.org"
        elif decision.public_query.startswith("BMKG prakiraan cuaca "):
            official = "bmkg.go.id"
        else:
            return WebReply("Aku belum bisa memverifikasi topik ini.")

        sources: list[SearchResult] = []
        seen = set()
        for item in rows:
            try:
                url = urlsplit(item.url)
                host = url.hostname or ""
            except (ValueError, AttributeError):
                continue
            if (url.scheme != "https" or url.username or url.password
                    or not (host == official or host.endswith("." + official))
                    or url.query or url.fragment or url.netloc.lower() != host
                    or not re.fullmatch(
                        r"https://[a-zA-Z0-9./_%~-]+", item.url)
                    or item.url in seen):
                continue
            seen.add(item.url)
            sources.append(SearchResult(
                title=_plain(item.title) or host,
                url=item.url,
                snippet=_plain(item.snippet),
            ))
        print(f"[H39-NE1F14B] Capri web official_sources={len(sources)}")
        if cancel.is_set():
            return WebReply("Pencarian dibatalkan.")

        def local_only(topic: str, fact: str) -> str:
            if cancel.is_set() or not callable(local_rephrase):
                raise RuntimeError("cancelled_or_unavailable")
            return local_rephrase(topic, fact)

        answer = compose_grounded_web_answer(
            decision.public_query, sources, local_rephrase=local_only)
        if cancel.is_set():
            return WebReply("Pencarian dibatalkan.")
        print(f"[H39-NE1F14B2] Capri web evidence={answer.status}")
        return WebReply(answer.displayed, spoken=answer.spoken)


def _plain(value):
    allowed = re.sub(r"[^\w\s.,;:!?/+%=-]", "", value[:500])
    return " ".join(allowed.split())
