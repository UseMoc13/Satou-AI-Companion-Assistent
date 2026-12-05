"""Consent-gated Capri Web Search; user-facing answers are spoken, not raw snippets.

WebSearch uses fixed public queries only. Titles and excerpts are untrusted,
official HTTPS result links are shown separately, and local-only synthesis
can use extracted facts but never raw search results or personal memory.
"""
from dataclasses import dataclass, replace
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
_RECENT_TTL = 300.0
_DECLINE_TTL = 300.0
_SUMMARY_FOLLOWUPS = frozenset({
    "hasilnya", "hasilnya apa", "apa hasilnya", "gimana hasilnya",
    "bagaimana hasilnya", "jadi hasilnya", "kesimpulannya",
    "jadi kesimpulannya", "ringkasnya", "hasil pencariannya",
    "apa hasil pencariannya", "terus hasilnya",
})
_SOURCE_FOLLOWUPS = frozenset({
    "sumbernya", "mana sumbernya", "lihat sumbernya", "link sumbernya",
    "tautan sumbernya", "sumber hasilnya",
})
_FAILURE = "Pencarian web gagal. Aku belum bisa memverifikasi informasi terbarunya."
_EXPLICIT_VERSION_DETAIL = re.compile(
    r"(?i)\b(?:jelaskan|ceritakan|detail|rincian|fitur|perubahan)\b.{0,80}"
    r"\bpython\s+(\d{1,2})\.(\d{1,2})(?:\.(\d{1,2}))?\b"
)
_PYTHON_FACT_VERSION = re.compile(
    r"\bPython\s+(\d{1,2})\.(\d{1,2})(?:\.(\d{1,2}))?\b",
    re.I,
)
_REFERENTIAL_VERSION_DETAIL = re.compile(
    r"(?i)\b(?:jelaskan|terangkan|bahas|detail|rinci|perubahan|fitur)\b"
    r".{0,100}\b(?:versi\s+(?:yang\s+)?(?:ditemukan|tadi|tersebut|itu)|"
    r"rilis\s+(?:yang\s+)?(?:ditemukan|tadi|tersebut|itu))\b"
)
_AFTER_WEB_NO = frozenset({"tidak dulu", "gak dulu", "nggak dulu", "ngga dulu", "nanti saja"})



class WebReply(str):
    """Compatible with old string clients; `spoken` excludes links and consent metadata."""

    def __new__(cls, displayed: str, *, spoken: str | None = None):
        result = str.__new__(cls, displayed)
        result.spoken = displayed if spoken is None else spoken
        return result


@dataclass(frozen=True)
class RecentWebResult:
    public_query: str
    displayed: str
    spoken: str
    captured_at: float


def _detail_from_recent(text: str, recent) -> WebReply | None:
    """Explain only a verified, just-seen public Python version.

    Never ask the ordinary LLM to guess release existence from stale weights.
    A snippet cannot support a release changelog, so do not invent one.
    """
    if recent is None or not recent.public_query.startswith("Python "):
        return None
    requested = _EXPLICIT_VERSION_DETAIL.search(text)
    refers_to_last_version = bool(_REFERENTIAL_VERSION_DETAIL.search(text))
    verified = _PYTHON_FACT_VERSION.search(recent.spoken)
    if verified is None or (requested is None and not refers_to_last_version):
        return None
    if requested is not None and requested.groups() != verified.groups():
        return None
    major, minor, patch = verified.groups()
    version = f"{major}.{minor}" + (f".{patch}" if patch is not None else "")
    meaning = (
        f"Angka {major} adalah versi mayor dan {minor} versi minor."
        if patch is None else
        f"Angka {major} menunjukkan versi mayor, {minor} versi minor, "
        f"dan {patch} versi patch."
    )
    spoken = (
        f"Python {version} tercantum di indeks resmi Python yang baru kita cek. "
        f"{meaning} Cuplikan sumber itu belum memuat rincian fitur barunya, "
        "jadi aku nggak akan menebaknya."
    )
    visible_sources = recent.displayed.partition("\n\nSumber resmi:")[2]
    displayed = spoken + (
        "\n\nSumber resmi:" + visible_sources if visible_sources else ""
    )
    return WebReply(displayed, spoken=spoken)


def _unsupported_explicit_search(decision) -> WebReply:
    if decision.reason == "privacy_veto":
        return WebReply(
            "Permintaan itu menyangkut informasi pribadi atau perangkat. "
            "Aku nggak akan mengirimnya ke internet."
        )
    if decision.mode == "off":
        return WebReply(
            "Web Search sedang dimatikan di Settings. "
            "Aku tidak melakukan pencarian."
        )
    return WebReply(
        "Aku belum bisa mencari topik itu lewat jalur web publik yang "
        "tersedia sekarang. Aku tidak akan mengarang hasil pencarian."
    )


def _web_followup(text: str) -> str:
    if type(text) is not str or not 1 <= len(text) <= 80:
        return ""
    normalized = " ".join(text.casefold().strip(" \t\r\n.,!?").split())
    if normalized in _SUMMARY_FOLLOWUPS:
        return "summary"
    return "sources" if normalized in _SOURCE_FOLLOWUPS else ""


@dataclass
class CapriWebChat:
    pending: tuple[WebOffer, str] | None = None
    recent: RecentWebResult | None = None
    declined: tuple[str, float] | None = None
    requests: int = 0

    def clear_context(self):
        """Forget transient web state on character switch or owner shutdown."""
        self.pending = None
        self.recent = None
        self.declined = None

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
                self.declined = (offer.public_query, time.monotonic() + _DECLINE_TTL)
                return WebReply("Baik, pencarian web dibatalkan.")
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

        if source == "f9":
            # Only a human-confirmed explicit public voice instruction can
            # dispatch a vetted fixed query. F8 is transcript review, not a
            # general permission to send private speech to a provider.
            from satou.tools.capri_web_policy_h39ne1f14a import _EXPLICIT_WEB
            if _EXPLICIT_WEB.search(text) and not _OPTOUT.search(text):
                voice_plan = plan_capri_web_search(
                    settings, text, capability_ready=True)
                # F8-confirmed explicit public wording is per-request consent;
                # the pure policy function itself remains fail-closed/ask.
                if voice_plan.action == "ask" and voice_plan.public_query:
                    voice_plan = replace(
                        voice_plan, action="execute_when_ready",
                        reason="confirmed_explicit_voice_request",
                        needs_approval=False,
                    )
                if voice_plan.action == "execute_when_ready":
                    return self._search(
                        settings, voice_plan, cancel, search,
                        local_rephrase=local_rephrase)
                return _unsupported_explicit_search(voice_plan)
            return None
        if source != "chat":
            return None

        # A one-shot follow-up reuses only the immediately preceding public
        # result, in RAM, without invoking a model, Tavily or saved memory.
        followup = _web_followup(text)
        recent = self.recent
        now = time.monotonic()
        if (followup and recent is not None
                and 0 <= now - recent.captured_at <= _RECENT_TTL):
            if followup == "summary":
                # No duplicate wall of source links for "hasilnya?".
                return WebReply(recent.spoken, spoken=recent.spoken)
            return WebReply(
                recent.displayed,
                spoken="Tautan sumbernya ada di jawaban sebelumnya, di chat.",
            )
        if followup and recent is not None:
            self.recent = None
            return WebReply(
                "Hasil pencarian tadi sudah kedaluwarsa. "
                "Sebut topiknya lagi supaya aku tidak salah menjawab.")
        if followup:
            return None
        if (recent is not None and
                0 <= now - recent.captured_at <= _RECENT_TTL):
            detail = _detail_from_recent(text, recent)
            if detail is not None:
                return detail
            if text.casefold().strip(" \t\r\n.,!?") in _AFTER_WEB_NO:
                self.recent = None
                return WebReply("Oke, kita nggak perlu cari lagi.")

        # Any unrelated turn ends the web follow-up context; the next model
        # turn cannot accidentally resurrect a stale weather/search topic.
        self.recent = None
        if _OPTOUT.search(text):
            return None
        decision = plan_capri_web_search(
            settings, text, capability_ready=True)
        from satou.tools.capri_web_policy_h39ne1f14a import _EXPLICIT_WEB
        # A typed explicit public command is itself the user's one-shot
        # consent. Keep the pure policy result as ask for other callers.
        if (_EXPLICIT_WEB.search(text) and decision.action == "ask"
                and decision.public_query):
            decision = replace(
                decision, action="execute_when_ready",
                reason="explicit_typed_request", needs_approval=False,
            )
        if _EXPLICIT_WEB.search(text) and decision.action == "blocked":
            return _unsupported_explicit_search(decision)
        # Reuse a short-lived response only for the SAME vetted public query.
        # Explicit "cari di internet" always requests a fresh search.
        if (decision.action in {"ask", "execute_when_ready"}
                and recent is not None
                and 0 <= now - recent.captured_at <= _RECENT_TTL
                and recent.public_query == decision.public_query
                and not _EXPLICIT_WEB.search(text)):
            self.recent = recent
            return WebReply(recent.displayed, spoken=recent.spoken)
        if decision.action == "execute_when_ready":
            return self._search(
                settings, decision, cancel, search, local_rephrase=local_rephrase)
        if decision.action == "ask":
            suppressed = self.declined
            if (suppressed is not None and suppressed[0] == decision.public_query
                    and now < suppressed[1] and not _EXPLICIT_WEB.search(text)):
                return WebReply(
                    "Aku belum bisa memastikan info terbaru tanpa pencarian. "
                    "Kita lanjut tanpa web dulu, ya.")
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
        self.recent = None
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

        rephrase = None
        if callable(local_rephrase):
            def rephrase(topic: str, fact: str) -> str:
                if cancel.is_set():
                    raise RuntimeError("cancelled")
                return local_rephrase(topic, fact)
        answer = compose_grounded_web_answer(
            decision.public_query, sources, local_rephrase=rephrase)
        if cancel.is_set():
            return WebReply("Pencarian dibatalkan.")
        print(f"[H39-NE1F14B2] Capri web evidence={answer.status}")
        self.recent = RecentWebResult(
            decision.public_query, answer.displayed, answer.spoken,
            time.monotonic(),
        )
        self.declined = None
        return WebReply(answer.displayed, spoken=answer.spoken)


def _plain(value):
    allowed = re.sub(r"[^\w\s.,;:!?/+%=-]", "", value[:500])
    return " ".join(allowed.split())
