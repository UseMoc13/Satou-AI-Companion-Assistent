"""Owner-controlled, typed Capri web retrieval for public release questions."""
from dataclasses import dataclass
import re
import time
from urllib.parse import urlsplit

from satou.tools.capri_web_policy_h39ne1f14a import (
    WebOffer, create_web_offer, plan_capri_web_search, resolve_web_offer,
)
from satou.tools.web_search import SearchError, search_web

_KEYS = {"tavily": "tavily_api_key", "serpapi": "serpapi_key"}
_OPTOUT = re.compile(
    r"\b(?:jangan|tanpa|tidak usah|tidak perlu|no web|do not|don't|offline)\b",
    re.IGNORECASE,
)
_SESSION_LIMIT = 10
_FAILURE = "Pencarian web gagal. Aku belum bisa memverifikasi informasi terbarunya."


@dataclass
class CapriWebChat:
    pending: tuple[WebOffer, str] | None = None
    requests: int = 0

    def reply(self, settings, request_id, text, cancel, *, source="chat", transcript_confirmed=False, search=search_web):
        """Handle a typed turn or confirmation of an existing offer by voice."""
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
                return "Baik, pencarian web dibatalkan."
            if resolution.status == "approved":
                decision = plan_capri_web_search(settings, original, capability_ready=True)
                if (decision.action != "ask" or decision.mode == "off"
                        or decision.public_query != offer.public_query
                        or decision.provider != offer.provider):
                    return "Pengaturan pencarian berubah. Silakan ajukan pertanyaan lagi."
                return self._search(settings, decision, cancel, search)
            if (resolution.status == "expired"
                    and resolve_web_offer(offer, text, now=offer.expires_at).status
                    == "approved"):
                return "Izin pencarian sudah kedaluwarsa. Silakan ajukan pertanyaan lagi."

        if source != "chat" or _OPTOUT.search(text):
            return None
        decision = plan_capri_web_search(settings, text, capability_ready=True)
        if decision.action == "execute_when_ready":
            return self._search(settings, decision, cancel, search)
        if decision.action == "ask":
            if problem := self._availability(settings, decision.provider):
                return problem
            offer = create_web_offer(decision, request_id, now=time.monotonic())
            if offer:
                self.pending = (offer, text)
                return (f"{offer.prompt}\n\n"
                        f"Provider: {offer.provider}\n\nKueri publik: {offer.public_query}\n\n"
                        "Ketik **Ya, cari** atau **Tidak dulu**. "
                        "Jika konfirmasi suara aktif, kamu juga bisa memakai F9 "
                        "dan mengonfirmasi transkrip dengan F8.")
        return None

    def _availability(self, settings, provider):
        if provider not in _KEYS:
            return "Capri Web memerlukan provider Tavily atau SerpApi."
        if not getattr(settings, _KEYS[provider], "").strip():
            return f"API key {provider} belum diatur. Informasi terbaru belum bisa diverifikasi."
        if self.requests >= _SESSION_LIMIT:
            return "Batas pencarian web sesi ini tercapai."
        return None

    def _search(self, settings, decision, cancel, search):
        if cancel.is_set():
            return "Pencarian dibatalkan."
        if problem := self._availability(settings, decision.provider):
            return problem
        self.requests += 1
        print(f"[H39-NE1F14B] Capri web dispatch provider={decision.provider}")
        try:
            rows = search(
                decision.public_query, provider=decision.provider, tavily_depth="basic",
                api_key=getattr(settings, _KEYS[decision.provider]),
                count=settings.web_search_results, timeout=settings.web_search_timeout,
            )
        except (SearchError, ValueError, OSError):
            return _FAILURE
        if cancel.is_set():
            return "Pencarian dibatalkan."
        official = "postgresql.org" if decision.public_query.startswith("PostgreSQL") else "python.org"
        sources = []
        seen = set()
        for item in rows:
            try:
                url = urlsplit(item.url)
                host = url.hostname or ""
            except ValueError:
                continue
            if (url.scheme != "https" or url.username or url.password
                    or not (host == official or host.endswith("." + official))
                    or url.query or url.fragment or url.netloc.lower() != host
                    or not re.fullmatch(r"https://[a-zA-Z0-9./_%~-]+", item.url)
                    or item.url in seen):
                continue
            seen.add(item.url)
            title = _plain(item.title) or host
            excerpt = _plain(item.snippet)
            sources.append(f"- [{title}]({item.url})" + (f" — {excerpt}" if excerpt else ""))
        print(f"[H39-NE1F14B] Capri web official_sources={len(sources)}")
        if not sources:
            return "Pencarian selesai, tetapi aku belum menemukan sumber resmi yang bisa ditampilkan."
        return ("Hasil pencarian dari sumber resmi. Cuplikan berasal dari indeks pencarian "
                "dan dapat merujuk ke rilis lama.\n\n" + "\n".join(sources))


def _plain(value):
    allowed = re.sub(r"[^\w\s.,;:!?/+%=-]", "", value[:500])
    return " ".join(allowed.split())
