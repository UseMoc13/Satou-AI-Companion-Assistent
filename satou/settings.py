"""Settings loaded once, paths relative to project root, not current shell directory."""
from dataclasses import dataclass
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

def _flag(key: str, default: bool = False) -> bool:
    return os.environ.get(key, str(default)).lower() in {"true", "1", "yes", "on"}

def _path(key: str, default: str) -> Path:
    p = Path(os.environ.get(key, default)).expanduser()
    return (p if p.is_absolute() else ROOT / p).resolve()

@dataclass(frozen=True)
class Settings:
    name: str = os.getenv("SATOU_NAME", "Satou")
    language: str = os.getenv("SATOU_LANGUAGE", "id")
    ollama_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    fast_model: str = os.getenv("SATOU_MODEL_FAST", "qwen3.5:0.8b")
    chat_model: str = os.getenv("SATOU_MODEL_CHAT", "qwen3.5:2b")
    vision_model: str = os.getenv("SATOU_MODEL_VISION", "qwen3.5:2b")
    embed_model: str = os.getenv("SATOU_MODEL_EMBED", "embeddinggemma")
    num_ctx: int = int(os.getenv("SATOU_NUM_CTX", "4096"))
    timeout: int = int(os.getenv("SATOU_TIMEOUT", "120"))
    enable_cloud: bool = _flag("SATOU_ENABLE_CLOUD")
    gemini_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    stt_model: str = os.getenv("SATOU_STT_MODEL", "base")
    stt_device: str = os.getenv("SATOU_STT_DEVICE", "cpu")
    stt_compute: str = os.getenv("SATOU_STT_COMPUTE", "int8")
    stt_beam: int = int(os.getenv("SATOU_STT_BEAM", "5"))
    stt_normalize: bool = _flag("SATOU_STT_NORMALIZE", True)
    stt_min_logprob: float = float(os.getenv("SATOU_STT_MIN_LOGPROB", "-1.2"))
    stt_phrase_correction: bool = _flag("SATOU_STT_PHRASE_CORRECTION", True)
    voice_confirmation: bool = _flag("SATOU_VOICE_CONFIRMATION", True)
    # E5g-d0: allow F7 one-line typed correction only in voice confirmation.
    # Does NOT write a speech lexicon or enable any PC/shell commands.
    voice_typed_correction_enabled: bool = _flag("SATOU_VOICE_TYPED_CORRECTION_ENABLED", False)
    # Optional review EVERY spoken turn (including high-confidence STT).
    # Only effective when SATOU_VOICE_CONFIRMATION is enabled. Default OFF.
    voice_review_all: bool = _flag("SATOU_VOICE_REVIEW_ALL", False)
    # E5g-d1: on ESC while streaming voice, optionally display only the
    # generated model text (complete or marked PARTIAL) in the local terminal.
    # No new LLM or voice call, transcript DB write or audio resume.
    voice_show_interrupted_text: bool = _flag("SATOU_VOICE_SHOW_INTERRUPTED_TEXT", False)
    voice_spoken_confirmation: bool = _flag("SATOU_VOICE_SPOKEN_CONFIRMATION", True)
    voice_confirm_logprob: float = float(os.getenv("SATOU_VOICE_CONFIRM_LOGPROB", "-0.85"))
    mic_device: str = os.getenv("SATOU_MIC_DEVICE", "").strip()
    stt_prompt: str = os.getenv("SATOU_STT_PROMPT", "Satou, Ollama, Python, Windows, laptop, jam, cuaca, aplikasi.")
    # E5g-d2: no extra model. Only append curated hints based on a manually
    # configured topic or an explicitly F7/F8-approved previous turn.
    # 'auto' never trusts unconfirmed Whisper text. Default OFF.
    stt_context_hints_enabled: bool = _flag("SATOU_STT_CONTEXT_HINTS_ENABLED", False)
    stt_context_topic: str = os.getenv("SATOU_STT_CONTEXT_TOPIC", "auto").strip().lower()
    # Separate opt-in: small, audited patterns ask for F7/F8 review rather
    # than guessing replacement words. Still requires voice_confirmation.
    stt_selective_review_enabled: bool = _flag("SATOU_STT_SELECTIVE_REVIEW_ENABLED", False)
    # E5g-d3: deliberately small observed named-entity near-miss review.
    # Never rewrite unknown terms; only ask existing F7/F8/F9/ESC.
    stt_entity_review_enabled: bool = _flag("SATOU_STT_ENTITY_REVIEW_ENABLED", False)
    tts_backend: str = os.getenv("SATOU_TTS_BACKEND", "auto")
    piper_model: str = os.getenv("SATOU_PIPER_MODEL", "")
    piper_speed: float = float(os.getenv("SATOU_PIPER_SPEED", "1.0"))
    # Opt-in second LOCAL voice for whole English TTS phrases.
    # Technical names inside Indonesian sentences keep the original voice.
    piper_english_enabled: bool = _flag("SATOU_PIPER_ENGLISH_ENABLED", False)
    piper_english_model: str = os.getenv("SATOU_PIPER_ENGLISH_MODEL", "")
    # E5f-a optional CPU-only silent synthetic warmup at voice startup.
    # Disabled by default. Adds startup synthesis cost, no playback.
    piper_prime_enabled: bool = _flag("SATOU_PIPER_PRIME_ENABLED", False)
    tts_chunked: bool = _flag("SATOU_TTS_CHUNKED", True)
    llm_streaming: bool = _flag("SATOU_LLM_STREAMING", True)
    tts_chunk_chars: int = int(os.getenv("SATOU_TTS_CHUNK_CHARS", "145"))
    # v5.17-D3: opt-in named residency presets, global RAM policy.
    # OFF preserves D2's existing opt-in behavior (or legacy keep_alive).
    # This never automatically pulls/stops models or modifies GPU controls.
    resource_profile: str = os.getenv("SATOU_RESOURCE_PROFILE", "off").strip().lower()
    # v5.17-D2: bounded keep_alive values for local DIRECT chat/stream ONLY.
    # Default OFF. 0 requests unload after this reply; not a global Ollama
    # stop and does not affect voice warmup/embedding/manual research processes.
    model_lifetime_enabled: bool = _flag("SATOU_MODEL_LIFETIME_ENABLED", False)
    model_keep_alive_fast: str = os.getenv("SATOU_MODEL_KEEP_ALIVE_FAST", "0")
    model_keep_alive_chat: str = os.getenv("SATOU_MODEL_KEEP_ALIVE_CHAT", "30s")
    # v5.17-D: opt-in deterministic local model registry and sticky router.
    # No model downloads, cloud escalation, automatic alternate family, or
    # GPU power/clock changes; explicit !fast/!local/!cloud still take priority.
    sticky_router_enabled: bool = _flag("SATOU_STICKY_ROUTER_ENABLED", False)
    # E5a: explicit multi-family local pair + scoped model handoff.
    # OFF by default; uses D1 router and C TaskFrames, never downloads models.
    e5_multimodel_enabled: bool = _flag("SATOU_E5_MULTIMODEL_ENABLED", False)
    # E5b requires E5a; metadata-only guided recovery, never auto-retry.
    e5_failure_advisor_enabled: bool = _flag("SATOU_E5_FAILURE_ADVISOR_ENABLED", False)
    # E5c: bounded, RAM-only Ollama timing observations for direct local replies.
    e5_local_timing_enabled: bool = _flag("SATOU_E5_LOCAL_TIMING_ENABLED", False)
    # E5e-b: one local primary chat model on automatic turns only;
    # explicit !fast and /model-pin fast still work. OFF preserves D1/E5a.
    # Never downloads models, switches automatically to cloud, or unloads GPU.
    single_primary_enabled: bool = _flag("SATOU_SINGLE_PRIMARY_ENABLED", False)
    # E5e-a NRO: policy-only phase. No automatic replies, voice or timer.
    # All intrusive behaviors are independently opt-in; DND defaults ON.
    nro_latency_mode: str = os.getenv(
        "SATOU_NRO_LATENCY_MODE", "off"
    ).strip().lower()
    nro_feedback_after_ms: int = int(os.getenv(
        "SATOU_NRO_FEEDBACK_AFTER_MS", "3000"
    ))
    nro_voice_feedback: bool = _flag("SATOU_NRO_VOICE_FEEDBACK", False)
    nro_event_mode: str = os.getenv(
        "SATOU_NRO_EVENT_MODE", "off"
    ).strip().lower()
    nro_proactive_voice: bool = _flag("SATOU_NRO_PROACTIVE_VOICE", False)
    nro_event_cooldown_min: int = int(os.getenv(
        "SATOU_NRO_EVENT_COOLDOWN_MIN", "20"
    ))
    nro_do_not_disturb: bool = _flag("SATOU_NRO_DO_NOT_DISTURB", True)
    # E5g-a: ONE quiet terminal status if a user-requested voice
    # reply has not begun playback after NRO threshold. No audio/TTS
    # event, no background model or thread. Requires latency mode != off.
    nro_live_visual_enabled: bool = _flag("SATOU_NRO_LIVE_VISUAL_ENABLED", False)
    # v5.17-C: explicit user-created RAM-only TaskFrames for topic switching.
    # Default OFF; no automatic topic classifier or persistent task store.
    task_context_enabled: bool = _flag("SATOU_TASK_CONTEXT_ENABLED", False)
    # v5.17-B: optional, local NVIDIA preflight for direct LLM replies.
    # Disabled by default; thresholds are cautious user-configurable policy,
    # never manufacturer damage limits. No auto clock/fan/power changes.
    thermal_guard_enabled: bool = _flag("SATOU_THERMAL_GUARD_ENABLED", False)
    thermal_warn_c: int = int(os.getenv("SATOU_THERMAL_WARN_C", "80"))
    thermal_stop_c: int = int(os.getenv("SATOU_THERMAL_STOP_C", "85"))
    thermal_resume_c: int = int(os.getenv("SATOU_THERMAL_RESUME_C", "75"))
    keep_alive: str = os.getenv("SATOU_OLLAMA_KEEP_ALIVE", "30m")
    warmup_voice: bool = _flag("SATOU_VOICE_WARMUP", True)
    profile: bool = _flag("SATOU_PROFILE", True)
    max_tokens: int = int(os.getenv("SATOU_MAX_TOKENS", "128"))
    voice_max_tokens: int = int(os.getenv("SATOU_VOICE_MAX_TOKENS", "256"))
    tts_voice: str = os.getenv("SATOU_TTS_VOICE", "id-ID-GadisNeural")
    workspace: Path = _path("SATOU_WORKSPACE", "./workspace")
    data_dir: Path = _path("SATOU_DATA_DIR", "./data")
    companion_memory: bool = _flag("SATOU_COMPANION_MEMORY", True)
    memory_response_mode: str = os.getenv("SATOU_MEMORY_RESPONSE_MODE", "direct").strip().lower()
    memory_retrieval_mode: str = os.getenv("SATOU_MEMORY_RETRIEVAL_MODE", "lexical").strip().lower()
    memory_fact_limit: int = int(os.getenv("SATOU_MEMORY_FACT_LIMIT", "5"))
    memory_fact_budget: int = int(os.getenv("SATOU_MEMORY_FACT_BUDGET", "700"))
    companion_auto_capture: bool = _flag("SATOU_COMPANION_AUTO_CAPTURE", False)
    memory_embeddings: bool = _flag("SATOU_MEMORY_EMBEDDINGS")
    # v5.4: explicit read-only Brave search, no automatic network access
    web_search_mode: str = os.getenv("SATOU_WEB_SEARCH_MODE", "off").strip().lower()
    # v5.5: suggest (legacy), smart (local Qwen classifier + consent prompt)
    web_router_mode: str = os.getenv("SATOU_WEB_ROUTER_MODE", "suggest").strip().lower()
    search_provider: str = os.getenv("SATOU_SEARCH_PROVIDER", "serpapi").strip().lower()
    tavily_api_key: str = os.getenv("TAVILY_API_KEY", "").strip()
    tavily_depth: str = os.getenv("SATOU_TAVILY_DEPTH", "basic").strip().lower()
    serpapi_key: str = os.getenv("SERPAPI_KEY", "").strip()
    google_search_api_key: str = os.getenv("GOOGLE_SEARCH_API_KEY", "").strip()
    google_search_cx: str = os.getenv("GOOGLE_SEARCH_CX", "").strip()
    brave_search_api_key: str = os.getenv("BRAVE_SEARCH_API_KEY", "").strip()
    web_search_results: int = int(os.getenv("SATOU_WEB_SEARCH_RESULTS", "4"))
    web_search_timeout: int = int(os.getenv("SATOU_WEB_SEARCH_TIMEOUT", "10"))
    # v5.7: local cache opt-in; fallback always requires independent YA consent.
    web_relevance_filter: bool = _flag("SATOU_WEB_RELEVANCE_FILTER", True)
    web_cache_enabled: bool = _flag("SATOU_WEB_CACHE", False)
    web_cache_ttl: int = int(os.getenv("SATOU_WEB_CACHE_TTL", "3600"))
    web_fallback_provider: str = os.getenv("SATOU_WEB_FALLBACK_PROVIDER", "off").strip().lower()
    web_monthly_request_limit: int = int(os.getenv("SATOU_WEB_MONTHLY_LIMIT", "0"))
    # v5.8 opt-in knowledge evidence, separate from cache and personal memory.
    knowledge_enabled: bool = _flag("SATOU_KNOWLEDGE_ENABLED", False)
    knowledge_auto_save: bool = _flag("SATOU_KNOWLEDGE_AUTO_SAVE", False)
    knowledge_context_enabled: bool = _flag("SATOU_KNOWLEDGE_CONTEXT", False)
    knowledge_fresh_days: int = int(os.getenv("SATOU_KNOWLEDGE_FRESH_DAYS", "30"))
    # v5.9 opt-in: manual local embedding index; hybrid retrieval optional.
    knowledge_semantic_enabled: bool = _flag("SATOU_KNOWLEDGE_SEMANTIC_ENABLED", False)
    knowledge_retrieval_mode: str = os.getenv(
        "SATOU_KNOWLEDGE_RETRIEVAL_MODE", "lexical"
    ).strip().lower()
    # v5.9.2 manual candidate claim extraction; never auto-verify/trust.
    knowledge_claims_enabled: bool = _flag("SATOU_KNOWLEDGE_CLAIMS_ENABLED", False)
    knowledge_extract_model: str = os.getenv(
        "SATOU_KNOWLEDGE_EXTRACT_MODEL", "qwen3.5:2b"
    ).strip()
    # v5.9.4: only for manually requested extraction. One local JSON-only retry.
    knowledge_extract_format_retry: bool = _flag(
        "SATOU_KNOWLEDGE_EXTRACT_FORMAT_RETRY", True
    )
    # v5.10 stage 1: manual, local-only evidence judgement, OFF by default.
    knowledge_review_enabled: bool = _flag(
        "SATOU_KNOWLEDGE_REVIEW_ENABLED", False
    )
    knowledge_review_model: str = os.getenv(
        "SATOU_KNOWLEDGE_REVIEW_MODEL", "qwen3.5:2b"
    ).strip()
    # v5.10.1: one extra local call ONLY for invalid JSON/schema.
    knowledge_review_format_retry: bool = _flag(
        "SATOU_KNOWLEDGE_REVIEW_FORMAT_RETRY", True
    )
    # v5.11: local-first research queue; no automatic web implementation.
    research_mode: str = os.getenv(
        "SATOU_RESEARCH_MODE", "off"
    ).strip().lower()
    research_local_queue: bool = _flag(
        "SATOU_RESEARCH_LOCAL_QUEUE", False
    )
    # Reserved for a later local-only worker; currently NO scheduler runs.
    research_background_local: bool = _flag(
        "SATOU_RESEARCH_BACKGROUND_LOCAL", False
    )
    research_web_mode: str = os.getenv(
        "SATOU_RESEARCH_WEB_MODE", "manual"
    ).strip().lower()
    research_max_jobs_per_session: int = int(
        os.getenv("SATOU_RESEARCH_MAX_JOBS_PER_SESSION", "5")
    )
    research_max_web_requests_per_run: int = int(
        os.getenv("SATOU_RESEARCH_MAX_WEB_REQUESTS_PER_RUN", "1")
    )
    # v5.13 phase 2: manual annotations must be explicitly enabled.
    # All provenance read commands are local and available when Knowledge is ON.
    provenance_manual_enabled: bool = _flag(
        "SATOU_PROVENANCE_MANUAL_ENABLED", False
    )
    # v5.13 phase 4: opt-in local human review of candidate source pairs.
    dependency_review_enabled: bool = _flag(
        "SATOU_DEPENDENCY_REVIEW_ENABLED", False
    )
    # E2: distinct human claim-evidence assessment; default-OFF.
    # Writes require this flag AND uppercase YA for each review.
    evidence_ledger_write_enabled: bool = _flag(
        "SATOU_EVIDENCE_LEDGER_WRITE_ENABLED", False
    )
    # E3: separate deterministic one-claim answer contract; default OFF.
    # Does not turn on human-ledger writes, normal AI replies or cloud.
    grounded_answer_enabled: bool = _flag(
        "SATOU_GROUNDED_ANSWER_ENABLED", False
    )
    # E3b: separate read-only presentation gate; requires E3 also ON.
    # No LLM, source changes, or human-ledger write activation.
    grounded_presentation_enabled: bool = _flag(
        "SATOU_GROUNDED_PRESENTATION_ENABLED", False
    )
    # v5.14 phase 3: audited report export is separate, opt-in and
    # additionally requires an exact uppercase YA for every file.
    research_export_enabled: bool = _flag(
        "SATOU_RESEARCH_EXPORT_ENABLED", False
    )
    # v5.15 phase 1: deterministic local-only research advisor for an
    # explicitly mentioned numeric Claim ID, OFF by default.
    research_advisor_enabled: bool = _flag(
        "SATOU_RESEARCH_ADVISOR_ENABLED", False
    )
    # v5.15 phase 2: ephemeral Claim ID dialogue (5-minute TTL).
    # Never on by default and never grants web/worker permission.
    research_dialogue_enabled: bool = _flag(
        "SATOU_RESEARCH_DIALOGUE_ENABLED", False
    )
    # v5.16 phase 1: safe, manual-only preview from completed LLM output.
    # No model, web, persisted claim or background worker is introduced.
    answer_candidates_enabled: bool = _flag(
        "SATOU_ANSWER_CANDIDATES_ENABLED", False
    )
    # v5.16 phase 2.1: strict same-answer subject grounding and bounded
    # clause decomposition; OFF by default, does not verify truth.
    answer_grounding_enabled: bool = _flag(
        "SATOU_ANSWER_GROUNDING_ENABLED", False
    )
    # v5.16 phase 2.2: extra conservative facet split (maker vs year).
    # Only usable with the separate Phase 2.1 grounding opt-in.
    answer_atomic_guard_enabled: bool = _flag(
        "SATOU_ANSWER_ATOMIC_GUARD_ENABLED", False
    )
    # v5.16 phase 2: local read-only evidence discovery (one daemon worker).
    # Two independent opt-ins: manual command and automatic post-answer.
    # Neither grants internet/LLM access or persists candidate strings.
    answer_local_verify_enabled: bool = _flag(
        "SATOU_ANSWER_LOCAL_VERIFY_ENABLED", False
    )
    answer_local_verify_autorun: bool = _flag(
        "SATOU_ANSWER_LOCAL_VERIFY_AUTORUN", False
    )
    conversation_log: bool = _flag("SATOU_CONVERSATION_LOG")
