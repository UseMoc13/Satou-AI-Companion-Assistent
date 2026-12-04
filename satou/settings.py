"""Settings loaded once, paths relative to project root, not current shell directory."""
from dataclasses import dataclass, field
from functools import lru_cache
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

def _voice_idle_seconds(key: str) -> int:
    try:
        seconds = int(os.getenv(key, "0"))
    except ValueError:
        return 0
    return seconds if seconds == 0 or 30 <= seconds <= 3600 else 0


def _path(key: str, default: str) -> Path:
    p = Path(os.environ.get(key, default)).expanduser()
    return (p if p.is_absolute() else ROOT / p).resolve()

@lru_cache(maxsize=1)
def _launch_list_snapshot():
    from satou.tools.ciae_launch_list import snapshot
    return snapshot(ROOT)

@dataclass(frozen=True)
class Settings:
    name: str = os.getenv("SATOU_NAME", "Satou")
    character_id: str = os.getenv("SATOU_CHARACTER", "").strip().lower()
    language: str = os.getenv("SATOU_LANGUAGE", "id")
    ollama_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    fast_model: str = os.getenv("SATOU_MODEL_FAST", "qwen3.5:0.8b")
    chat_model: str = os.getenv("SATOU_MODEL_CHAT", "gemma3:4b")
    vision_model: str = os.getenv("SATOU_MODEL_VISION", "qwen3.5:2b")
    embed_model: str = os.getenv("SATOU_MODEL_EMBED", "embeddinggemma")
    num_ctx: int = int(os.getenv("SATOU_NUM_CTX", "4096"))
    timeout: int = int(os.getenv("SATOU_TIMEOUT", "120"))
    enable_cloud: bool = _flag("SATOU_ENABLE_CLOUD")
    gemini_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    # S13-D2F1: cloud remains opt-in; only free-tier text model IDs are supported.
    gemini_free_only: bool = _flag("SATOU_GEMINI_FREE_ONLY", True)
    # User attests Google AI Studio project is unbilled / Free Tier.
    gemini_free_project_confirmed: bool = _flag("SATOU_GEMINI_FREE_PROJECT_CONFIRMED", False)
    stt_model: str = os.getenv("SATOU_STT_MODEL", "base")
    stt_device: str = os.getenv("SATOU_STT_DEVICE", "cpu")
    stt_compute: str = os.getenv("SATOU_STT_COMPUTE", "int8")
    stt_beam: int = int(os.getenv("SATOU_STT_BEAM", "5"))
    stt_language_mode: str = os.getenv("SATOU_STT_LANGUAGE_MODE", "fixed").strip().lower()
    stt_auto_language_confirmation: bool = _flag("SATOU_STT_AUTO_LANGUAGE_CONFIRMATION", True)
    voice_review_all: bool = _flag("SATOU_VOICE_REVIEW_ALL", False)
    voice_tool_preview: bool = _flag("SATOU_VOICE_TOOL_PREVIEW", False)
    voice_tool_execute: bool = _flag("SATOU_VOICE_TOOL_EXECUTE", False)
    # H36-C5: only explicit "Capri tool" after F8; OFF by default.
    # Selection is not permission; a separate local GUI approval remains required.
    capri_voice_tool_selection_enabled: bool = _flag(
        "SATOU_CAPRI_VOICE_TOOL_SELECTION", False)
    # C7A: preview only, never an execution or consent flag.
    capri_natural_intent_shadow_enabled: bool = (
        os.getenv("SATOU_CAPRI_NATURAL_INTENT_SHADOW", "false") == "true")
    # C7B: local typed routing and independent per-tool standing consent.
    capri_local_tool_mode: str = os.getenv("SATOU_CAPRI_LOCAL_TOOL_MODE", "off")
    capri_local_tool_terms: str = os.getenv("SATOU_CAPRI_LOCAL_TOOL_TERMS", "off")
    capri_local_tool_system: bool = os.getenv("SATOU_CAPRI_LOCAL_TOOL_SYSTEM", "false") == "true"
    capri_local_tool_agent: bool = os.getenv("SATOU_CAPRI_LOCAL_TOOL_AGENT", "false") == "true"
    capri_local_tool_notepad: bool = os.getenv("SATOU_CAPRI_LOCAL_TOOL_NOTEPAD", "false") == "true"
    capri_local_tool_inventory: str = os.getenv("SATOU_CAPRI_LOCAL_TOOL_INVENTORY", "off")
    # Suite grants are independent, exact version receipts, never inherited.
    capri_suite_discovery: str = os.getenv("SATOU_CAPRI_SUITE_DISCOVERY", "off")
    capri_suite_observe: str = os.getenv("SATOU_CAPRI_SUITE_OBSERVE", "off")
    capri_suite_windows: str = os.getenv("SATOU_CAPRI_SUITE_WINDOWS", "off")
    capri_suite_interaction: str = os.getenv("SATOU_CAPRI_SUITE_INTERACTION", "off")
    capri_suite_clipboard: str = os.getenv("SATOU_CAPRI_SUITE_CLIPBOARD", "off")
    capri_suite_notifications: str = os.getenv("SATOU_CAPRI_SUITE_NOTIFICATIONS", "off")
    capri_suite_capture: str = os.getenv("SATOU_CAPRI_SUITE_CAPTURE", "off")
    capri_suite_physical: str = os.getenv("SATOU_CAPRI_SUITE_PHYSICAL", "off")
    capri_suite_orchestration: str = os.getenv("SATOU_CAPRI_SUITE_ORCHESTRATION", "off")
    capri_suite_voice: str = os.getenv("SATOU_CAPRI_SUITE_VOICE", "off")
    capri_suite_browser: str = os.getenv("SATOU_CAPRI_SUITE_BROWSER", "off")
    capri_adaptive_route: str = os.getenv("SATOU_CAPRI_ADAPTIVE_ROUTE", "off")
    capri_suite_app_launch: str = os.getenv("SATOU_CAPRI_SUITE_APP_LAUNCH", "off")
    capri_suite_registered_window: str = os.getenv("SATOU_CAPRI_SUITE_REGISTERED_WINDOW", "off")
    capri_suite_task_plan: str = os.getenv("SATOU_CAPRI_SUITE_TASK_PLAN", "off")
    capri_intent_review: str = os.getenv("SATOU_CAPRI_INTENT_REVIEW", "off")
    capri_launch_list: tuple | None = field(default_factory=_launch_list_snapshot, repr=False)
    capri_context_route: str = os.getenv("SATOU_CAPRI_CONTEXT_ROUTE", "off")
    capri_app_slot_1: str = os.getenv("SATOU_CAPRI_APP_SLOT_1", "off")
    capri_app_slot_2: str = os.getenv("SATOU_CAPRI_APP_SLOT_2", "off")
    capri_app_slot_3: str = os.getenv("SATOU_CAPRI_APP_SLOT_3", "off")
    capri_app_slot_4: str = os.getenv("SATOU_CAPRI_APP_SLOT_4", "off")
    capri_app_slot_5: str = os.getenv("SATOU_CAPRI_APP_SLOT_5", "off")
    capri_app_slot_6: str = os.getenv("SATOU_CAPRI_APP_SLOT_6", "off")
    capri_app_slot_7: str = os.getenv("SATOU_CAPRI_APP_SLOT_7", "off")
    capri_app_slot_8: str = os.getenv("SATOU_CAPRI_APP_SLOT_8", "off")
    capri_browser_firefox_receipt: str = os.getenv("SATOU_CAPRI_BROWSER_FIREFOX_RECEIPT", "off")
    capri_browser_chrome_receipt: str = os.getenv("SATOU_CAPRI_BROWSER_CHROME_RECEIPT", "off")
    capri_browser_msedge_receipt: str = os.getenv("SATOU_CAPRI_BROWSER_MSEDGE_RECEIPT", "off")
    stt_vocabulary_enabled: bool = _flag("SATOU_STT_VOCAB_ENABLED", True)
    stt_contextual_correction: bool = _flag("SATOU_STT_CONTEXTUAL_CORRECTION", True)
    stt_vocabulary_learning: bool = _flag("SATOU_STT_VOCAB_LEARNING", False)
    stt_normalize: bool = _flag("SATOU_STT_NORMALIZE", True)
    stt_min_logprob: float = float(os.getenv("SATOU_STT_MIN_LOGPROB", "-1.2"))
    stt_phrase_correction: bool = _flag("SATOU_STT_PHRASE_CORRECTION", True)
    voice_confirmation: bool = _flag("SATOU_VOICE_CONFIRMATION", True)
    voice_spoken_confirmation: bool = _flag("SATOU_VOICE_SPOKEN_CONFIRMATION", True)
    voice_compact_confirmation: bool = _flag("SATOU_VOICE_COMPACT_CONFIRMATION", False)
    voice_confirm_logprob: float = float(os.getenv("SATOU_VOICE_CONFIRM_LOGPROB", "-0.85"))
    mic_device: str = os.getenv("SATOU_MIC_DEVICE", "").strip()
    # S15-C6.7.4: explicit opt-in only; GUI Mic defaults to manual
    # click-to-start/click-to-submit until real-world VAD is reliable.
    mic_auto_stop_experimental: bool = _flag("SATOU_MIC_AUTO_STOP_EXPERIMENTAL", False)
    stt_prompt: str = os.getenv("SATOU_STT_PROMPT", "Satou, Ollama, Python, Windows, laptop, jam, cuaca, aplikasi.")
    tts_backend: str = os.getenv("SATOU_TTS_BACKEND", "auto")
    # S13-B2: explicit Kokoro CPU backend and optional local Studio effects.
    kokoro_python: str = os.getenv("SATOU_KOKORO_PYTHON", ".venv-kokoro/Scripts/python.exe")
    kokoro_model_dir: str = os.getenv("SATOU_KOKORO_MODEL_DIR", "workspace/voice/capri-voice-1")
    kokoro_speaker: int = int(os.getenv("SATOU_KOKORO_SPEAKER", "53"))
    kokoro_speed: float = float(os.getenv("SATOU_KOKORO_SPEED", "1.10"))
    kokoro_threads: int = int(os.getenv("SATOU_KOKORO_THREADS", "4"))
    kokoro_timeout: int = int(os.getenv("SATOU_KOKORO_TIMEOUT", "90"))
    hybrid_language: str = os.getenv("SATOU_HYBRID_LANGUAGE", "auto").strip().lower()
    voice_studio_enabled: bool = _flag("SATOU_VOICE_STUDIO_ENABLED", False)
    voice_studio_character: str = os.getenv("SATOU_VOICE_STUDIO_CHARACTER", "auto").strip().lower()
    voice_studio_ffmpeg: str = os.getenv("SATOU_VOICE_STUDIO_FFMPEG", "").strip()
    # S8.3 optional isolated Supertonic CPU worker (paths stay outside Git).
    supertonic_python: str = os.getenv("SATOU_SUPERTONIC_PYTHON", "").strip()
    supertonic_source: str = os.getenv("SATOU_SUPERTONIC_SOURCE", "").strip()
    supertonic_assets: str = os.getenv("SATOU_SUPERTONIC_ASSETS", "").strip()
    supertonic_voice: str = os.getenv("SATOU_SUPERTONIC_VOICE", "F1").strip().upper()
    supertonic_language: str = os.getenv("SATOU_SUPERTONIC_LANGUAGE", "auto").strip().lower()
    supertonic_steps: int = int(os.getenv("SATOU_SUPERTONIC_STEPS", "8"))
    # C5.3: explicitly opted-in Capri-only A/B trial; default OFF.
    # Experimental inference steps can change voice quality.
    capri_supertonic_step_experiment: str = os.getenv(
        "SATOU_CAPRI_SUPERTONIC_STEP_EXPERIMENT", "off").strip().lower()
    supertonic_speed: float = float(os.getenv("SATOU_SUPERTONIC_SPEED", "1.05"))
    # NE1F.3: Capri-only, opt-out, speed-only Supertonic speech delivery.
    # off | subtle | expressive. No emotion embeddings or audio content logging.
    capri_emotional_voice_mode: str = os.getenv(
        "SATOU_CAPRI_EMOTIONAL_VOICE_MODE", "subtle").strip().lower()
    # NE1F.6: Capri typed chat only; full preserves existing spoken reply.
    # full | smart_summary | chat_only. Never alters the displayed answer.
    capri_chat_speech_mode: str = os.getenv(
        "SATOU_CAPRI_CHAT_SPEECH_MODE", "full").strip().lower()
    # H39-NE1F9: presentation flags only, NOT speech/agent permission gates.
    # Hide explanation buttons without disabling guided Chat/F9 choices.
    capri_explanation_buttons: bool = _flag(
        "SATOU_CAPRI_EXPLANATION_BUTTONS", True)
    # Opt-in separate UI for bounded, explicit model-suggested choices.
    capri_suggestion_buttons: bool = _flag(
        "SATOU_CAPRI_SUGGESTION_BUTTONS", False)
    supertonic_timeout: int = int(os.getenv("SATOU_SUPERTONIC_TIMEOUT", "90"))
    supertonic_idle_seconds: int = _voice_idle_seconds("SATOU_SUPERTONIC_IDLE_SECONDS")
    whisper_idle_seconds: int = _voice_idle_seconds("SATOU_WHISPER_IDLE_SECONDS")
    # S8.3-C experimental: play each language segment immediately, default OFF.
    supertonic_progressive: bool = _flag("SATOU_SUPERTONIC_PROGRESSIVE", False)
    supertonic_volume_gain: float = float(os.getenv("SATOU_SUPERTONIC_VOLUME_GAIN", "1.0"))
    # S8.3-E opt-in: Ollama token streaming with queued Supertonic WAVs.
    supertonic_live_stream: bool = _flag("SATOU_SUPERTONIC_LIVE_STREAM", False)
    supertonic_cuda_python: str = os.getenv("SATOU_SUPERTONIC_CUDA_PYTHON", "").strip()
    # S8.3-F opt-in only: avoid tiny chunks and repeated mixer initialization.
    supertonic_min_chunk_chars: int = int(os.getenv("SATOU_SUPERTONIC_MIN_CHUNK_CHARS", "0"))
    # NE1F.4B: optional long local Capri answer short-chunk coalescing.
    capri_local_tts_smooth: bool = _flag("SATOU_CAPRI_LOCAL_TTS_SMOOTH", False)
    supertonic_reuse_audio_device: bool = _flag("SATOU_SUPERTONIC_REUSE_AUDIO_DEVICE", False)
    # S8.3-H: preserve transient speech onset / ending at chunk boundaries.
    supertonic_lead_pad_ms: int = int(os.getenv("SATOU_SUPERTONIC_LEAD_PAD_MS", "0"))
    supertonic_tail_pad_ms: int = int(os.getenv("SATOU_SUPERTONIC_TAIL_PAD_MS", "0"))
    # S8.3-I opt-in: normalize only speech text, never displayed LLM text.
    supertonic_speak_code_symbols: bool = _flag("SATOU_SUPERTONIC_SPEAK_CODE_SYMBOLS", False)
    # S8.3-J: 0 = diagnostics only; otherwise retain this much raw edge silence.
    supertonic_trim_edge_silence_ms: int = int(os.getenv("SATOU_SUPERTONIC_TRIM_EDGE_SILENCE_MS", "0"))
    piper_model: str = os.getenv("SATOU_PIPER_MODEL", "")
    voice_profile: str = os.getenv("SATOU_VOICE_PROFILE", "default").strip().lower()
    piper_custom_model: str = os.getenv("SATOU_PIPER_CUSTOM_MODEL", "").strip()
    piper_speed: float = float(os.getenv("SATOU_PIPER_SPEED", "1.0"))
    tts_chunked: bool = _flag("SATOU_TTS_CHUNKED", True)
    llm_streaming: bool = _flag("SATOU_LLM_STREAMING", True)
    tts_chunk_chars: int = int(os.getenv("SATOU_TTS_CHUNK_CHARS", "145"))
    keep_alive: str = os.getenv("SATOU_OLLAMA_KEEP_ALIVE", "30m")
    warmup_voice: bool = _flag("SATOU_VOICE_WARMUP", True)
    profile: bool = _flag("SATOU_PROFILE", True)
    max_tokens: int = int(os.getenv("SATOU_MAX_TOKENS", "128"))
    voice_max_tokens: int = int(os.getenv("SATOU_VOICE_MAX_TOKENS", "256"))
    voice_concise: bool = _flag("SATOU_VOICE_CONCISE", False)
    voice_concise_max_tokens: int = int(os.getenv("SATOU_VOICE_CONCISE_MAX_TOKENS", "160"))
    tts_voice: str = os.getenv("SATOU_TTS_VOICE", "id-ID-GadisNeural")
    # S9.1: screenshots are opt-in and require explicit per-capture terminal approval.
    screen_capture_enabled: bool = _flag("SATOU_SCREEN_CAPTURE_ENABLED", False)
    # S9.3-A: separate opt-in; never enumerate windows during ordinary chat.
    window_inspection_enabled: bool = _flag("SATOU_WINDOW_INSPECTION_ENABLED", False)
    # S9.3-B: independent permission gate for manual local OCR.
    screen_ocr_enabled: bool = _flag("SATOU_SCREEN_OCR_ENABLED", False)
    # S9 v1.5: fallback stays fast; combined explicitly also runs OCR after UIA hits.
    screen_search_mode: str = os.getenv("SATOU_SCREEN_SEARCH_MODE", "fallback").strip().lower()
    # S9 v1.6 opt-in: restrict UIA results and local OCR to selected window.
    screen_search_scope: str = os.getenv("SATOU_SCREEN_SEARCH_SCOPE", "screen").strip().lower()
    # S9 v1.9: experimental per-monitor screenshot & coordinates; OFF by default.
    screen_multi_monitor_enabled: bool = _flag("SATOU_SCREEN_MULTI_MONITOR_ENABLED", False)
    # S10.1: typed conversational screen-find routing; requires fresh YA.
    screen_natural_language_enabled: bool = _flag("SATOU_SCREEN_NATURAL_LANGUAGE_ENABLED", False)
    # S10.2: optional local-only LLM proposal for varied typed screen requests.
    screen_local_intent_enabled: bool = _flag("SATOU_SCREEN_LOCAL_INTENT_ENABLED", False)
    screen_intent_model: str = os.getenv("SATOU_SCREEN_INTENT_MODEL", "qwen3.5:2b").strip()
    # S10.3 explicit /route preview, OFF by default; no autonomous routing.
    structured_tool_router_enabled: bool = _flag("SATOU_STRUCTURED_TOOL_ROUTER_ENABLED", False)
    # S13-D2D3H16: optional stricter grounding for model-selected file reads.
    read_file_provenance_guard_enabled: bool = _flag("SATOU_READ_FILE_PROVENANCE_GUARD_ENABLED", False)
    # S10.4: opt-in microphone -> confirmed transcript -> structured proposal.
    voice_structured_router_enabled: bool = _flag("SATOU_VOICE_STRUCTURED_ROUTER_ENABLED", False)
    # S10.5-C: require a literal named UI target before model-assisted voice screen routing.
    voice_intent_clarity_guard_enabled: bool = _flag("SATOU_VOICE_INTENT_CLARITY_GUARD_ENABLED", False)
    # S10.5-A: volatile 120s target reference, never grants screen access.
    contextual_screen_followups_enabled: bool = _flag("SATOU_CONTEXTUAL_SCREEN_FOLLOWUPS_ENABLED", False)
    workspace: Path = _path("SATOU_WORKSPACE", "./workspace")
    data_dir: Path = _path("SATOU_DATA_DIR", "./data")
    companion_memory: bool = _flag("SATOU_COMPANION_MEMORY", True)
    memory_response_mode: str = os.getenv("SATOU_MEMORY_RESPONSE_MODE", "direct").strip().lower()
    memory_retrieval_mode: str = os.getenv("SATOU_MEMORY_RETRIEVAL_MODE", "lexical").strip().lower()
    memory_fact_limit: int = int(os.getenv("SATOU_MEMORY_FACT_LIMIT", "5"))
    memory_fact_budget: int = int(os.getenv("SATOU_MEMORY_FACT_BUDGET", "700"))
    # H39-NE1E.1: diagnostic only; no changed replies, reads, writes or cloud.
    memory_shadow_enabled: bool = _flag("SATOU_MEMORY_SHADOW_ENABLED", False)
    companion_auto_capture: bool = _flag("SATOU_COMPANION_AUTO_CAPTURE", False)
    # S13-D2C1: opt-in local *review suggestions*, never auto-save to Memory Library.
    memory_suggest_enabled: bool = _flag("SATOU_MEMORY_SUGGEST_ENABLED", False)
    # H39-NE1E.7A: OFF by default, auto-promote only fresh explicit user facts.
    # Requires Memory Suggestions ON and legacy auto-capture OFF.
    memory_safe_auto_approve_enabled: bool = _flag("SATOU_MEMORY_SAFE_AUTO_APPROVE_ENABLED", False)
    # S13-D2C3A: opt-in, grounded follow-up dialogue; no silent durable writes.
    memory_conversational_enabled: bool = _flag("SATOU_MEMORY_CONVERSATIONAL_ENABLED", False)
    # S13-D2C3B: additional, separate user opt-in; does not apply to legacy capture.
    memory_auto_save_enabled: bool = _flag("SATOU_MEMORY_AUTO_SAVE_ENABLED", False)
    memory_embeddings: bool = _flag("SATOU_MEMORY_EMBEDDINGS")
    # S13-D2D1: separate privacy-preserving topic counts, default OFF.
    topic_tracking_enabled: bool = _flag("SATOU_TOPIC_TRACKING_ENABLED", False)
    topic_categories: str = os.getenv("SATOU_TOPIC_CATEGORIES",
                                   "projects,studies,work,coding,games").strip().lower()
    topic_retention_days: int = int(os.getenv("SATOU_TOPIC_RETENTION_DAYS", "7"))
    # D2D2A: tentative impressions in an independent expiring ledger.
    # Requires Topic Tracking too; disabled by default, no LLM access.
    perception_enabled: bool = _flag("SATOU_PERCEPTION_ENABLED", False)
    perception_retention_days: int = int(os.getenv("SATOU_PERCEPTION_RETENTION_DAYS", "3"))
    # S13-D2D3B: optional neutral context hints, never forced questions.
    # Mode OFF by default. Requires Topic Tracking; Perception is optional.
    initiative_mode: str = os.getenv("SATOU_INITIATIVE_MODE", "off").strip().lower()
    # H39-NE1F14-A: staged Capri preference, NOT a web egress grant.
    # The existing Satou/terminal SATOU_WEB_SEARCH_MODE remains independent.
    capri_web_search_mode: str = os.getenv(
        "SATOU_CAPRI_WEB_SEARCH_MODE", "ask_first").strip().lower()
    capri_web_choice_buttons: bool = _flag(
        "SATOU_CAPRI_WEB_CHOICE_BUTTONS", True)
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
    conversation_log: bool = _flag("SATOU_CONVERSATION_LOG")
    assistant_enabled: bool = _flag("SATOU_ASSISTANT_ENABLED", True)
    # H36: Capri-only, OFF by default; enables only consent-gated local read tools.
    capri_agent_desktop_tools_enabled: bool = _flag(
        "SATOU_CAPRI_AGENT_DESKTOP_TOOLS_ENABLED", False)
    # H39-B3.20: optional in-memory /mode-preview, no production routing changes.
    interaction_mode_preview_enabled: bool = _flag("SATOU_INTERACTION_MODE_PREVIEW_ENABLED", False)
    # H39-B3.24: off by default; local chat only, never changes tool permissions.
    dual_model_chat_enabled: bool = _flag("SATOU_DUAL_MODEL_CHAT_ENABLED", False)
    # H39-NE1C: style is a closed enum, not a tool/cloud permission.
    dialogue_tone_satou: str = os.getenv("SATOU_DIALOGUE_TONE_SATOU", "normal")
    dialogue_tone_capri: str = os.getenv("SATOU_DIALOGUE_TONE_CAPRI", "normal")
    # H39-NE1F.5: per-turn locally selected technical tone; no cloud consent.
    capri_technical_style: str = os.getenv(
        "SATOU_CAPRI_TECHNICAL_STYLE", "adaptive").strip().lower()
    # H39-NE1F.6: local Qwen-only response budget; no cloud authorization.
    capri_technical_depth: str = os.getenv(
        "SATOU_CAPRI_TECHNICAL_DEPTH", "auto").strip().lower()
    # H39-B3.27: opt-in, text-terminal Groq session. Separate from legacy cloud.
    groq_chat_enabled: bool = _flag("SATOU_GROQ_CHAT_ENABLED", False)
    groq_voice_transcript_enabled: bool = _flag("SATOU_CAPRI_GROQ_VOICE_TRANSCRIPT_ENABLED", False)
    # H36-C6A: independent OFF-by-default synthetic-only Groq function
    # calling shadow. It NEVER receives live chat/desktop data or runs tools.
    capri_groq_planner_shadow_enabled: bool = _flag(
        "SATOU_CAPRI_GROQ_PLANNER_SHADOW", False)
    # H36-C6B: an additional opt-in for closed-grammar real typed intents,
    # mapped locally to source-owned canonical messages. OFF by default.
    # Neither opt-in provides PC execution or permission to upload UIA data.
    capri_groq_reviewed_shadow_enabled: bool = _flag(
        "SATOU_CAPRI_GROQ_REVIEWED_SHADOW", False)
    # H36-C6C: optional GUI cloud review -> model proposal -> existing
    # local tool preview. This is NOT tool execution consent. OFF by default.
    capri_groq_gui_planner_enabled: bool = _flag(
        "SATOU_CAPRI_GROQ_GUI_PLANNER", False)
    # H36-C6D: independently versioned per-tool standing human consent.
    # Frozen settings only allow NEW grants after restart; live .env check
    # revokes rights immediately before local execution.
    capri_cloud_tool_terms: str = os.getenv(
        "SATOU_CAPRI_CLOUD_TOOL_TERMS", "off").strip()
    capri_cloud_tool_system_status: bool = _flag(
        "SATOU_CAPRI_CLOUD_TOOL_SYSTEM_STATUS", False)
    capri_cloud_tool_agent_status: bool = _flag(
        "SATOU_CAPRI_CLOUD_TOOL_AGENT_STATUS", False)
    # H39-B3.27e: separate explicit permission to compare Groq style profiles.
    groq_personality_ab_enabled: bool = _flag("SATOU_GROQ_PERSONA_AB_ENABLED", False)
    # H39-B3.28a: local, read-only intent diagnostics; never a cloud grant.
    groq_intent_shadow_enabled: bool = _flag("SATOU_GROQ_INTENT_SHADOW_ENABLED", False)
    # H39-B3.28b: separately approved fixed public concepts only, default OFF.
    groq_public_concept_enabled: bool = _flag("SATOU_GROQ_PUBLIC_CONCEPT_ENABLED", False)
    # H39-B3.28c: separate opt-in to exact bounded paraphrase grammar, OFF.
    groq_concept_paraphrase_enabled: bool = _flag("SATOU_GROQ_CONCEPT_PARAPHRASE_ENABLED", False)
    # H39-B3.28d: experimental Qwen fallback evidence hints, OFF by default.
    qwen_device_grounding_enabled: bool = _flag("SATOU_QWEN_DEVICE_GROUNDING_ENABLED", False)
    # H39-C1: opt-in one-turn trusted workspace listing receipts; no cloud.
    workspace_receipts_enabled: bool = _flag("SATOU_WORKSPACE_RECEIPTS_ENABLED", False)
    # H39-C2a: independent opt-in for bounded, local file-content receipts.
    file_content_receipts_enabled: bool = _flag("SATOU_FILE_CONTENT_RECEIPTS_ENABLED", False)
    # H39-C2b: independent explicit terminal opt-in for literal local evidence.
    literal_file_evidence_enabled: bool = _flag("SATOU_LITERAL_FILE_EVIDENCE_ENABLED", False)
    # H39-C3: two-consent terminal-only local evidence explanation (OFF).
    evidence_aware_reply_enabled: bool = _flag("SATOU_EVIDENCE_AWARE_REPLY_ENABLED", False)
    # H39-C3b: opt-in strict source-only review of LOCAL Qwen response.
    # Existing C3a responses remain unchanged when this flag is off.
    evidence_answer_grounding_enabled: bool = _flag("SATOU_EVIDENCE_ANSWER_GROUNDING_ENABLED", False)
    # H39-C3c: opt-in, diagnostic-only one-claim local Qwen shadow review.
    # Never promotes rejected C3b output or grants additional file access.
    evidence_claim_shadow_enabled: bool = _flag("SATOU_EVIDENCE_CLAIM_SHADOW_ENABLED", False)
    companion_enabled: bool = _flag("SATOU_COMPANION_ENABLED", True)
    satou_chat_model: str = os.getenv("SATOU_MODEL_CHAT_SATOU", "").strip()
    capri_chat_model: str = os.getenv("SATOU_MODEL_CHAT_CAPRI", "").strip()
    # H39-B3 opt-in local conversational style experiment.
    # "legacy" is the unchanged production path; "experiment" is social-only.
    personality_runtime_mode: str = os.getenv(
        "SATOU_PERSONALITY_RUNTIME", "legacy"
    ).strip().lower()
