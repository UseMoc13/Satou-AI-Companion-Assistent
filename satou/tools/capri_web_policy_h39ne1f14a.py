"""H39-NE1F14-A — Capri Web Search *policy*, before retrieval integration.

This module NEVER searches, fetches URLs, reads personal memory, writes
knowledge, calls an LLM or transmits a query. B will implement the actual
explicit network dispatch against the existing satou.tools.web_manager and
satou.memory.knowledge/evidence_review interfaces. Until then every normal
runtime decision is 'staged' and cannot generate a misleading search offer.

A search-setting preference is NOT egress permission. The eventual network
owner must separately supply capability_ready=True after enforcing all
existing tool, provider and privacy gates. The decision cannot be used as a
consent or a tool token by itself.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re
import time

from satou.tools.web_grounding import should_offer_web_search
from satou.tools.web_search import validate_query

MODES = frozenset({"off", "manual", "ask_first", "automatic"})
PROVIDERS = frozenset({"tavily", "serpapi", "google_legacy", "brave"})
MAX_QUERY_CHARS = 220
OFFER_TTL_SECONDS = 180.0

# Deliberately limited to ordinary PUBLIC knowledge/version questions.
# A future source-verification milestone must broaden coverage through a
# reviewed, non-LLM public-query sanitizer, not by copying user context.
_TOPICS = (
    ("postgresql", re.compile(r"\b(?:postgresql|postgres)\b", re.I),
     "PostgreSQL official release and documentation"),
    ("python", re.compile(r"\bpython\b", re.I),
     "Python latest stable release official python.org"),
)
_PRIVATE = re.compile(
    r"\b(?:"
    r"(?:di|dari)\s+(?:laptop|komputer|pc|perangkat)(?:ku| saya)?|"
    r"(?:file|folder|dokumen|repo(?:sitory)?|project|proyek|layar|"
    r"screenshot|kamera|memor(?:i|y)|ingatan|database|log)\s*"
    r"(?:ku|saya|pribadi|internal)?|"
    r"password|passphrase|api[\s_-]?key|secret|token|"
    r"akun(?:ku| saya)?|nomor\s+(?:telepon|rekening)|"
    r"alamat\s+(?:rumah|email)|private|personal|credential"
    r")\b", re.I,
)
# These words indicate the question itself contains a private or third-party
# input. Even public names in such a question do not permit auto search.
_PRIVATE_LOCATION_SCOPE = re.compile(
    r"\b(?:di\s+rumah(?:ku|\s+saya)?|di\s+(?:kos|kost|kontrakan|kantor)(?:ku|\s+saya)?|"
    r"(?:rumah|kos|kost|kontrakan|kantor|lokasi|posisi)(?:ku|\s+saya)|"
    r"gps|koordinat|latitude|longitude|alamat\s+lengkap)\b", re.I,
)
_PRIVATE_EXTRA = re.compile(
    r"\b(?:di\s+(?:file|folder|layar|database)|dari\s+(?:chat|catatan|"
    r"memori|history)|yang\s+(?:kusimpan|kucatat|aku\s+pakai)|"
    r"versi\s+python\s+(?:di\s+laptop(?:ku)?|yang\s+kupakai)|"
    r"proyekku|repo(?:sitory)?ku)\b", re.I,
)
_EXPLICIT_WEB = re.compile(
    r"\b(?:cari(?:kan)?\s+(?:di\s+)?(?:internet|web|google)|"
    r"cek\s+(?:di\s+)?internet|search\s+(?:the\s+)?web|"
    r"coba\s+(?:search|browsing)|browsing)\b", re.I,
)
# Weather dispatch is deliberately scoped to reviewed PUBLIC city names.
# Provider queries are constant strings; no raw private input can enter HTTP.
_WEATHER_CITIES = (
    (re.compile(r"\b(?:kota\s+)?tangerang\s+selatan\b", re.I),
     "BMKG prakiraan cuaca Tangerang Selatan hari ini"),
    (re.compile(r"\bkabupaten\s+tangerang\b", re.I),
     "BMKG prakiraan cuaca Kabupaten Tangerang hari ini"),
    (re.compile(r"\b(?:kota\s+)?tangerang\b", re.I),
     "BMKG prakiraan cuaca Kota Tangerang hari ini"),
    (re.compile(r"\bjakarta\b", re.I), "BMKG prakiraan cuaca Jakarta hari ini"),
    (re.compile(r"\bbandung\b", re.I), "BMKG prakiraan cuaca Bandung hari ini"),
    (re.compile(r"\bbogor\b", re.I), "BMKG prakiraan cuaca Bogor hari ini"),
    (re.compile(r"\bbekasi\b", re.I), "BMKG prakiraan cuaca Bekasi hari ini"),
    (re.compile(r"\bdepok\b", re.I), "BMKG prakiraan cuaca Depok hari ini"),
    (re.compile(r"\bsurabaya\b", re.I), "BMKG prakiraan cuaca Surabaya hari ini"),
    (re.compile(r"\byogyakarta\b", re.I),
     "BMKG prakiraan cuaca Yogyakarta hari ini"),
)
_WEATHER_INTENT = re.compile(r"\b(?:cuaca|prakiraan\s+cuaca|weather|forecast)\b", re.I)
_WEATHER_TODAY = re.compile(r"\b(?:hari\s+ini|sekarang|saat\s+ini|today|now)\b", re.I)
_WEATHER_OTHER_DAY = re.compile(
    r"\b(?:besok|lusa|kemarin|minggu\s+depan|tomorrow|yesterday)\b", re.I,
)
_PUBLIC_WEATHER_QUERIES = frozenset(query for _, query in _WEATHER_CITIES)

def _is_public_query(query: str) -> bool:
    return query in _PUBLIC_WEATHER_QUERIES or any(
        query == safe_query for _, _, safe_query in _TOPICS)

# Preflight must not pretend to know an answer. If no usable grounded
# answer is available, ask briefly. A later owner-controlled chat path may
# prepend a *separate* model answer before this invitation.
_REQUEST_ID = re.compile(r"^chat-[a-zA-Z0-9-]{4,72}$")
_YES = frozenset({
    "iya", "ya", "yes", "boleh", "silakan", "ok", "oke", "lanjut",
    "iya cari", "ya cari", "cari", "cari di web", "cari di internet",
    "cek internet", "coba cari", "ya boleh", "boleh cek",
    "cari sekarang", "setuju", "cari web",
})
_NO = frozenset({
    "tidak", "nggak", "gak", "ga", "ngga", "enggak", "skip",
    "jangan", "tidak dulu", "nanti", "nanti saja", "batal",
    "cukup", "tidak usah", "gak usah", "nggak usah",
})
_PUNCT = re.compile(r"[\s.,!?]+")
_CHOICES = (
    "Informasiku belum cukup untuk memastikan jawabannya. Mau aku cari di internet?",
    "Aku belum punya data terbarunya. Mau aku cek di internet?",
    "Aku belum yakin informasi ini masih berlaku. Boleh aku periksa sumbernya?",
    "Untuk memastikan jawabannya, mau aku cek internet dulu?",

)


@dataclass(frozen=True)
class WebPolicyDecision:
    mode: str
    action: str  # local | staged | ask | execute_when_ready | blocked
    reason: str  # fixed identifier, NEVER raw user text
    public_query: str = ""
    provider: str = ""
    needs_approval: bool = False


@dataclass(frozen=True)
class WebOffer:
    request_id: str
    public_query: str
    provider: str
    expires_at: float
    prompt: str


@dataclass(frozen=True)
class WebOfferResolution:
    status: str  # approved | declined | ignored | expired | invalid_voice
    # These values are exact owner-approved public-only destination inputs.
    public_query: str = ""
    provider: str = ""


def _configured_mode(settings) -> str:
    mode = getattr(settings, "capri_web_search_mode", "ask_first")
    return mode if type(mode) is str and mode in MODES else "off"


def is_private_or_ambiguous(text: str) -> bool:
    """Conservative local veto on any personally scoped question."""
    if type(text) is not str or not text or len(text) > MAX_QUERY_CHARS:
        return True
    if any(ord(c) < 32 and c not in "\t\n" for c in text):
        return True
    return bool(_PRIVATE.search(text) or _PRIVATE_EXTRA.search(text) or
                _PRIVATE_LOCATION_SCOPE.search(text) or
                "@" in text or "\\" in text or "/" in text or
                re.search(r"\b(?:\d{3}[-.\s]?\d{3}[-.\s]?\d{3,}|"
                          r"(?:[a-z]:\\|/home/|c:\\users\\))", text, re.I))


def public_search_candidate(user_text: str) -> tuple[str, str]:
    """Map allowlisted public subject -> fixed query. No prompt data egress.

    Crucially, even explicitly requested searches cannot ship arbitrary
    excerpts, memory, private identifiers or model-generated query strings.
    """
    if is_private_or_ambiguous(user_text):
        return "", "privacy_veto"
    if _WEATHER_INTENT.search(user_text):
        # Do not silently answer 'tomorrow' using today's weather evidence.
        if _WEATHER_OTHER_DAY.search(user_text):
            return "", "unsupported_weather_day"
        for city_pattern, safe_query in _WEATHER_CITIES:
            if city_pattern.search(user_text):
                return safe_query, "public_weather"
        return "", "unsupported_weather_location"
    for _, pattern, safe_query in _TOPICS:
        if pattern.search(user_text):
            return safe_query, "public_technical"
    return "", "unsupported_subject"


def plan_capri_web_search(
    settings, user_text: str, *, capability_ready: bool = False
) -> WebPolicyDecision:
    """Pure preflight for future B retrieval; no implicit consent or network.

    capability_ready=False in NE1F14-A production, so even Automatic does
    nothing until B connects a validated provider, safe owner execution,
    cancel and audit receipts. Mode never overrides legacy web_search_mode.
    """
    mode = _configured_mode(settings)
    if getattr(settings, "character_id", None) != "capri":
        return WebPolicyDecision(mode, "blocked", "not_capri")
    if mode == "off":
        return WebPolicyDecision(mode, "blocked", "disabled")
    if type(user_text) is not str or len(user_text) > MAX_QUERY_CHARS:
        return WebPolicyDecision(mode, "blocked", "invalid_input")
    query, reason = public_search_candidate(user_text)
    if not query:
        return WebPolicyDecision(mode, "blocked", reason)
    provider = getattr(settings, "search_provider", "")
    if provider not in PROVIDERS:
        return WebPolicyDecision(mode, "blocked", "unknown_provider")
    explicit = bool(_EXPLICIT_WEB.search(user_text))
    # "Apa versi Python sekarang?" is a freshness question even without
    # the literal word "terbaru"; never let the ordinary LLM invent a number.
    current_version = bool(
        re.search(r"\b(?:versi|version)\b", user_text, re.I)
        and re.search(
            r"\b(?:sekarang|saat ini|terkini|terbaru|paling baru|latest|"
            r"current)\b", user_text, re.I,
        )
        and reason == "public_technical"
    )
    relevant = (explicit or current_version
                or bool(should_offer_web_search(user_text))
                or bool(_WEATHER_INTENT.search(user_text)
                        and _WEATHER_TODAY.search(user_text)))
    if not relevant:
        return WebPolicyDecision(mode, "local", "no_web_needed")
    if mode == "manual" and not explicit:
        return WebPolicyDecision(mode, "local", "manual_only")
    if not capability_ready:
        return WebPolicyDecision(mode, "staged", "retrieval_not_connected")
    # A fixed, allowlisted public-city weather request explicitly asking
    # to check the internet is a direct one-shot instruction in every
    # enabled mode. The destination is a constant BMKG query, never raw text.
    # This narrow exception prevents explicit weather requests falling
    # through to generic chat without broadening Manual technical search.
    if explicit and reason == "public_weather":
        return WebPolicyDecision(
            mode, "execute_when_ready", "explicit_public_weather_request",
            query, provider, False,
        )
    # Explicit technical searches dispatch directly only in Automatic.
    # Manual and Ask First keep the one-shot approval step for these topics.
    if explicit and mode == "automatic":
        return WebPolicyDecision(
            mode, "execute_when_ready", "explicit_user_request",
            query, provider, False,
        )
    # Automatic may dispatch reviewed public freshness/weather queries
    # without a separate offer. Manual never auto-dispatches implicit asks.
    if mode == "automatic":
        return WebPolicyDecision(
            mode, "execute_when_ready", "safe_public_auto",
            query, provider, False,
        )
    return WebPolicyDecision(mode, "ask", "consent_required",
                             query, provider, True)


def create_web_offer(
    decision: WebPolicyDecision, request_id: str, *, now: float,
) -> WebOffer | None:
    """Only future B may call this after capability_ready=True preflight."""
    if (type(decision) is not WebPolicyDecision or decision.action != "ask" or
            not decision.needs_approval or
            type(request_id) is not str or not _REQUEST_ID.fullmatch(request_id) or
            type(now) not in (int, float) or now < 0 or
            decision.provider not in PROVIDERS or
            not _is_public_query(decision.public_query)):
        return None
    # Phrases vary deterministically by turn, without a model making up
    # a reason or repeating the same question every time.
    digest = hashlib.sha256(request_id.encode("ascii")).digest()
    prompt = _CHOICES[digest[0] % len(_CHOICES)]
    return WebOffer(request_id, decision.public_query,
                    decision.provider, float(now) + OFFER_TTL_SECONDS, prompt)


def resolve_web_offer(
    offer: WebOffer | None, user_text: str, *, now: float,
    source: str = "chat", transcript_confirmed: bool = False,
) -> WebOfferResolution:
    """One-shot typed / confirmed-F9 choice parser, never executes search.

    The caller MUST clear its RAM offer after ANY non-pending result and
    MUST recheck mode, provider, privacy and readiness immediately before
    real B dispatch. No evidence/memory writes or implicit subsequent search.
    """
    if type(offer) is not WebOffer:
        return WebOfferResolution("ignored")
    if type(now) not in (int, float) or now > offer.expires_at or now < 0:
        return WebOfferResolution("expired")
    if source not in ("chat", "f9"):
        return WebOfferResolution("ignored")
    if source == "f9" and transcript_confirmed is not True:
        return WebOfferResolution("invalid_voice")
    if type(user_text) is not str or not 1 <= len(user_text) <= 80:
        return WebOfferResolution("ignored")
    norm = _PUNCT.sub(" ", user_text.casefold().strip()).strip()
    if norm in _NO:
        return WebOfferResolution("declined")
    if norm in _YES:
        return WebOfferResolution("approved", offer.public_query, offer.provider)
    return WebOfferResolution("ignored")


def evidence_destination_policy(settings) -> tuple[str, str, str]:
    """Document integration targets, never writes to these stores.

    KnowledgeStore remains an optional PUBLIC-EVIDENCE store; existing
    EvidenceReviewStore decisions remain assessments, not truth.
    Personal memory is deliberately excluded regardless of toggles.
    """
    return ("satou.memory.knowledge.KnowledgeStore:manual_review_only",
            "satou.memory.evidence_review.EvidenceReviewStore:local_assessment",
            "personal_memory:excluded")
