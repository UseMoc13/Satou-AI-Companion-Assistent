"""Consent-first multi-provider web search orchestration.

No network call occurs before an explicit uppercase YA for each provider.
Cache is opt-in and contains only source snippets (not chat memory or keys).
"""
from __future__ import annotations

from pathlib import Path

from satou.tools.web_budget import SearchLedger
from satou.tools.web_intent import filter_web_results, prepare_web_query
from satou.tools.web_relevance import relevant_web_results
from satou.tools.web_search import SearchError, search_web, validate_query

PROVIDERS = {
    "tavily": ("tavily_api_key", "TAVILY_API_KEY"),
    "serpapi": ("serpapi_key", "SERPAPI_KEY"),
    "google_legacy": ("google_search_api_key", "GOOGLE_SEARCH_API_KEY"),
    "brave": ("brave_search_api_key", "BRAVE_SEARCH_API_KEY"),
}


def _ledger(settings):
    data_dir = getattr(settings, "data_dir", None)
    return SearchLedger(Path(data_dir)) if data_dir is not None else None


def search_with_consent(question, settings, *, search_fn=search_web,
                        approve=input, emit=print, required_entity="", exact_query=False):
    """Return relevant sources, or [] if denied/error/insufficient.

    The local cache may satisfy a query without a network prompt, but users
    never authorize a different query or provider implicitly.
    """
    question = validate_query(question)
    # The desktop confirms the exact query and one provider in advance.
    query = question if exact_query else prepare_web_query(question)
    primary = getattr(settings, "search_provider", "brave")
    if primary not in PROVIDERS:
        emit("[Satou] Provider tidak dikenal. Pilih tavily, serpapi, google_legacy, atau brave.")
        return []
    fallback = getattr(settings, "web_fallback_provider", "off")
    providers = [primary]
    if not exact_query and fallback in PROVIDERS and fallback != primary:
        providers.append(fallback)
    ledger = _ledger(settings)
    cache_enabled = bool(getattr(settings, "web_cache_enabled", False)) and ledger is not None
    relevance_enabled = bool(getattr(settings, "web_relevance_filter", True))
    # Context from prior USER requests is mandatory, even if lexical filtering
    # is disabled. Unrelated same-category results may share banner/date words.
    def enforce_subject(rows):
        if not required_entity:
            return rows
        needle = required_entity.casefold()
        return [row for row in rows if needle in (row.title + " " + row.snippet).casefold()]

    count = getattr(settings, "web_search_results", 4)
    timeout = getattr(settings, "web_search_timeout", 10)
    limit = max(0, int(getattr(settings, "web_monthly_request_limit", 0)))
    ttl = int(getattr(settings, "web_cache_ttl", 3600))

    for index, provider in enumerate(providers):
        attr, key_name = PROVIDERS[provider]
        api_key = getattr(settings, attr, "")
        if not api_key:
            emit(f"[Satou] {key_name} belum dikonfigurasi; tidak ada permintaan dikirim.")
            # Missing primary key is a configuration error, not permission to
            # silently move to a paid fallback.
            return []
        if provider == "google_legacy" and not getattr(settings, "google_search_cx", ""):
            emit("[Satou] GOOGLE_SEARCH_CX belum dikonfigurasi; tidak ada permintaan dikirim.")
            return []
        depth = getattr(settings, "tavily_depth", "basic") if provider == "tavily" else ""
        if provider == "tavily" and depth not in {"basic", "advanced"}:
            emit("[Satou] SATOU_TAVILY_DEPTH harus basic atau advanced.")
            return []
        if cache_enabled:
            cached = ledger.get(provider, query, count, depth)
            if cached is not None:
                emit(f"[Satou] Cache lokal ({provider}): tidak memakai kuota API.")
                filtered = filter_web_results(question, cached)
                if relevance_enabled:
                    filtered = relevant_web_results(question, filtered)
                filtered = enforce_subject(filtered)
                if filtered:
                    return filtered
                # Old cache with off-topic evidence is never passed to Qwen.
        if ledger is not None and limit > 0 and ledger.usage(provider)[0] >= limit:
            emit(f"[Satou] Batas lokal {provider}: {limit} permintaan bulan ini tercapai.")
            if index == len(providers) - 1:
                return []
            continue

        if index > 0:
            emit(f"[Satou] Sumber pertama tidak tersedia/relevan; opsi cadangan: {provider}.")
            emit("[Satou] Provider cadangan memakai kuotanya sendiri dan perlu izin baru.")
        emit(f"[Satou] Pencarian internet via {provider} untuk kueri: {query}")
        emit("Tidak mengirim memori SQLite atau isi file; pencarian hanya membaca cuplikan hasil.")
        if approve("Izinkan akses internet untuk kueri ini? ketik YA: ").strip() != "YA":
            emit("[Satou] Pencarian dibatalkan.")
            return []
        if ledger is not None:
            # Record attempted requests conservatively. Vendor billing could
            # still differ on failed requests or Tavily credit plan changes.
            ledger.record_attempt(provider, depth)
        options = {}
        if provider != "brave":
            options["provider"] = provider
        if provider == "google_legacy":
            options["google_cx"] = settings.google_search_cx
        if provider == "tavily":
            options["tavily_depth"] = depth
        try:
            results = search_fn(
                query, api_key=api_key, count=count, timeout=timeout, **options,
            )
        except SearchError as exc:
            emit(f"[Satou] Pencarian gagal ({provider}): {exc}")
            if index == len(providers) - 1:
                return []
            continue

        if cache_enabled:
            ledger.put(provider, query, count, depth, results, ttl)
        results = filter_web_results(question, results)
        if relevance_enabled:
            results = relevant_web_results(question, results)
        results = enforce_subject(results)
        if results:
            return results
        emit("[Satou] Tidak ditemukan sumber yang benar-benar sesuai dengan objek pertanyaan.")
        if index == len(providers) - 1:
            emit("[Satou] Tidak membuat jawaban dari hasil yang tidak relevan.")
    return []



def cache_report(settings) -> list[str]:
    """Display local cache status without showing query hashes or snippets."""
    enabled = bool(getattr(settings, "web_cache_enabled", False))
    lines = [f"[Satou] Cache pencarian lokal: {'aktif' if enabled else 'nonaktif'}."]
    if not enabled:
        lines.append("Aktifkan SATOU_WEB_CACHE=true di .env untuk menyimpan cuplikan sementara.")
        return lines
    ledger = _ledger(settings)
    if ledger is None:
        return lines + ["[Satou] SATOU_DATA_DIR belum disetel; statistik tidak tersedia."]
    valid, expired = ledger.cache_stats()
    ttl = int(getattr(settings, "web_cache_ttl", 3600))
    lines.append(f"  Entri aktif: {valid} | Entri kedaluwarsa: {expired}")
    lines.append(f"  TTL konfigurasi: {ttl} detik (pencarian lama tidak diperpanjang).")
    lines.append("  Hanya statistik; tidak menampilkan query, URL, cuplikan, atau API key.")
    return lines


def usage_report(settings) -> list[str]:
    ledger = _ledger(settings)
    if ledger is None:
        return ["[Satou] SATOU_DATA_DIR belum disetel; tidak ada catatan penggunaan."]
    lines = ["[Satou] Catatan penggunaan lokal bulan ini (estimasi, bukan kuota vendor):"]
    for provider in PROVIDERS:
        attempts, credits = ledger.usage(provider)
        lines.append(f"  {provider}: {attempts} percobaan HTTP, ~{credits} kredit")
    return lines
