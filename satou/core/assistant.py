from contextlib import nullcontext
from satou.core.thermal_guard import ThermalGuard
from satou.core.task_context import TaskContextManager
from satou.core.model_policy import ModelRegistry, StickyModelRouter
from satou.core.multimodel_handoff import benchmark_registry, ModelHandoffTracker, E5_CHAT_MODEL
from satou.core.guided_fallback import GuidedLocalFallback
from satou.core.local_model_latency import LocalModelLatency
from satou.core.nro_policy import NROPolicy
from satou.core.model_residency import ModelLifetimePolicy
from satou.core.resource_profiles import (
    ResourceProfileManager, KnowledgeEmbeddingLifetimeAdapter,
)
from satou.core.embedding_diagnostics import EmbeddingDiagnostics
from satou.core.persona import system_prompt
from satou.core.router import route
from satou.providers.gemini import Gemini
from satou.providers.ollama import Ollama, ProviderError
from satou.memory.store import MemoryStore
from satou.memory.extraction import extract_fact
from satou.memory.recall import memory_recall_reply
from satou.memory.retrieval import contextual_facts
from satou.settings import Settings
from satou.tools.clock import local_clock_reply
from satou.tools.arithmetic import arithmetic_reply
from satou.tools.game_intro import game_intro_reply
from satou.research.conversational_advisor import (research_advisor_reply, parse_research_advisor_intent)
from satou.research.dialogue_context import ResearchDialogueSession, followup_reply
from satou.research.answer_candidates import (
    AnswerCandidateSession, format_candidate_preview,
)
from satou.research.answer_local_worker import (
    LocalVerificationWorker, format_local_status,
)

class Assistant:
    def __init__(self, settings: Settings):
        # E5e-b: catch incompatible model configuration BEFORE creating
        # Ollama/Gemini clients, SQLite memory, or starting any voice work.
        # Otherwise voice/web could preload Qwen2B while E5a routes Qwen4B.
        self._validate_primary_model_config(settings)
        self.settings = settings
        self.local = Ollama(settings.ollama_url, settings.timeout)
        self.cloud = Gemini(settings.gemini_key, settings.gemini_model)
        self.memory = MemoryStore(settings.data_dir / 'satou.db')
        self.history = []
        # D3 profile is global to the Satou process because the GPU is
        # shared across tasks, not a per-TaskFrame context or persona.
        # OFF is a pure in-memory no-op; manual CLI selection is explicit.
        self._resource_profile = ResourceProfileManager(
            getattr(settings, "resource_profile", "off")
        )
        # D3a opt-in, ephemeral, content-free counters. Default remains OFF.
        # No provider call or background logging at construction.
        self._embedding_diagnostics = EmbeddingDiagnostics()
        self._model_lifetime = (
            ModelLifetimePolicy(
                fast_keep_alive=settings.model_keep_alive_fast,
                chat_keep_alive=settings.model_keep_alive_chat,
            ) if getattr(settings, "model_lifetime_enabled", False) else None
        )
        # Explicit local role registry; no model downloads, model switching
        # side effects or GPU/HTTP calls during assistant construction.
        # E5a is opt-in and extends D1's existing role router, not another
        # autonomous tool/cloud decision layer. Default behavior is unchanged.
        e5_enabled = getattr(settings, "e5_multimodel_enabled", False)
        primary_enabled = getattr(settings, "single_primary_enabled", False)
        self._model_router = (
            StickyModelRouter(
                benchmark_registry() if e5_enabled else ModelRegistry(
                    fast_model=settings.fast_model,
                    chat_model=settings.chat_model,
                ),
                primary_chat_only=primary_enabled,
            ) if e5_enabled or getattr(settings, "sticky_router_enabled", False)
            or primary_enabled else None
        )
        self._e5_handoff = ModelHandoffTracker() if e5_enabled else None
        # E5b is a separate explicit opt-in requiring E5a's local pair.
        # No provider, retry, GPU probe, or transcript persistence.
        self._e5_fallback = (
            GuidedLocalFallback() if e5_enabled and getattr(
                settings, "e5_failure_advisor_enabled", False
            ) else None
        )
        # E5c: independent default-OFF timing summary. Ollama already
        # supplies the durations; no monitoring, preload or extra API call.
        self._e5_latency = (
            LocalModelLatency() if e5_enabled and getattr(
                settings, "e5_local_timing_enabled", False
            ) else None
        )
        # E5e-a: opt-in, pure NRO *policy*. No background scheduler,
        # timers, audio, speculative filler, GPU, or provider calls.
        # Even when configured, only explicit CLI read-only previews exist.
        self._nro = (
            NROPolicy.from_settings(settings)
            if (getattr(settings, "nro_latency_mode", "off") != "off" or
                getattr(settings, "nro_event_mode", "off") != "off")
            else None
        )
        # Explicit, RAM-only task slots. The same active history is shared by
        # !fast, !local, and other allowed backends; the model is not its owner.
        self._task_context = (
            TaskContextManager()
            if getattr(settings, "task_context_enabled", False) else None
        )
        # Single shared guard across direct text/voice turns; no model loads
        # or telemetry reads at startup when disabled (default).
        self._thermal_guard = (
            ThermalGuard(
                stop_c=settings.thermal_stop_c,
                warn_c=settings.thermal_warn_c,
                resume_c=settings.thermal_resume_c,
            ) if getattr(settings, "thermal_guard_enabled", False) else None
        )

    @staticmethod
    def _validate_primary_model_config(settings: Settings) -> None:
        """Reject hidden two-chat-model residency when primary E5a is on.

        This only constrains opt-in E5e-b. Old E5a experiments keep
        their historical behavior when single-primary is OFF.
        """
        from satou.core.model_policy import ModelPolicyError
        enabled = getattr(settings, "single_primary_enabled", False)
        if type(enabled) is not bool:
            raise ModelPolicyError("Single-primary memerlukan boolean eksplisit.")
        if not enabled:
            return
        if (getattr(settings, "e5_multimodel_enabled", False)
                and getattr(settings, "chat_model", None) != E5_CHAT_MODEL):
            raise ModelPolicyError(
                "E5e-b + E5a memerlukan SATOU_MODEL_CHAT="
                + E5_CHAT_MODEL
                + " agar voice warmup dan chat/web tidak memuat dua LLM."
            )

    def preferred_voice_warmup_model(self) -> str:
        """Match the active primary chat router rather than legacy config."""
        router = getattr(self, "_model_router", None)
        if (router is not None and
                getattr(router, "primary_chat_only", False)):
            return router.registry.get("chat").name
        return self.settings.chat_model

    def preferred_voice_warmup_keep_alive(self) -> str:
        """New opt-in voice preload must share the direct chat TTL."""
        router = getattr(self, "_model_router", None)
        if (router is not None and
                getattr(router, "primary_chat_only", False)):
            return self._local_keep_alive("chat")
        return self.settings.keep_alive

    def _local_keep_alive(self, backend: str) -> str:
        """D3 preset > D2 optional lifetime > exact legacy 30m setting."""
        resource = getattr(self, "_resource_profile", None)
        if resource is not None and resource.active:
            ttl = resource.direct_keep_alive(backend)
            if ttl is not None:
                return ttl
        policy = getattr(self, "_model_lifetime", None)
        if policy is None:
            return self.settings.keep_alive
        return policy.for_backend(backend, self.settings.keep_alive)

    def _model_policy_decision(
        self, text: str, prompt: str, backend: str,
    ):
        """Opt-in policy after legacy !overrides; TaskFrame owns history."""
        router = getattr(self, "_model_router", None)
        if router is None:
            return None
        task_context = getattr(self, "_task_context", None)
        task_id = task_context.active_id if task_context is not None else None
        explicit = text.strip().startswith(("!fast ", "!local ", "!cloud "))
        return router.decide(
            text=prompt, backend=backend,
            explicit=explicit, task_id=task_id,
        )

    def _model_policy_commit(self, decision) -> None:
        router = getattr(self, "_model_router", None)
        if router is not None and decision is not None:
            router.commit_success(decision)

    def _e5_task_id(self) -> int | None:
        ctx = getattr(self, "_task_context", None)
        return ctx.active_id if ctx is not None else None

    def _e5_context_note(self, decision, backend: str) -> list[dict[str, str]]:
        tracker = getattr(self, "_e5_handoff", None)
        if tracker is None or decision is None or backend == "cloud":
            return []
        return tracker.handoff_note(
            model=decision.model, task_id=self._e5_task_id(),
            history=self.history[-12:],
        )

    def _e5_commit_success(self, decision, backend: str) -> None:
        tracker = getattr(self, "_e5_handoff", None)
        if tracker is not None and decision is not None and backend != "cloud":
            tracker.commit_success(
                model=decision.model, task_id=self._e5_task_id(),
            )
            fallback = getattr(self, "_e5_fallback", None)
            if fallback is not None:
                fallback.clear_success(task_id=self._e5_task_id())
            latency = getattr(self, "_e5_latency", None)
            if latency is not None:
                latency.record_completed(
                    model=decision.model,
                    stats=getattr(self.local, "last_stats", None),
                )

    def _e5_record_failure(self, decision, backend: str,
                           expected_generation: int | None,
                           *, truncated: bool = False) -> None:
        """Only metadata for the original task scope; never retry locally."""
        fallback = getattr(self, "_e5_fallback", None)
        if fallback is None or decision is None or backend == "cloud":
            return
        if self._task_generation() != expected_generation:
            return  # A task switch must not inherit a different task's failure.
        fallback.record_failure(
            model=decision.model,
            category="generation_limit" if truncated else "provider_error",
            task_id=self._e5_task_id(),
        )

    def _task_generation(self) -> int | None:
        context = getattr(self, "_task_context", None)
        return context.generation if context is not None else None

    def _ensure_task_generation(self, expected: int | None) -> None:
        context = getattr(self, "_task_context", None)
        if (expected is not None and context is not None
                and context.generation != expected):
            # Never commit a reply that was started in a different task.
            raise RuntimeError(
                "Konteks tugas berubah selama respons; jawaban tidak disimpan."
            )

    def _task_context_note(self, *, include_brief: bool = True) -> list[dict[str, str]]:
        """Return static boundary rules and optional user-authored local brief.

        A task title is only a display label, never model input. The brief
        is low-trust user context, not a verified fact or tool permission.
        Do not silently forward this extra recovered text to cloud models.
        """
        context = getattr(self, "_task_context", None)
        if context is None or context.active_id is None:
            return []
        notes = [{
            "role": "system",
            "content": (
                "TaskFrame aktif dipilih secara eksplisit oleh pengguna. "
                "Riwayat yang disertakan hanya milik tugas ini; "
                "jawaban AI terdahulu bukan fakta terverifikasi atau "
                "bukti tindakan komputer. Identitas Satou tetap sama "
                "meskipun model berubah. Jangan mengarang hasil tool. "
                "Gunakan konteks tugas hanya untuk memahami topik, "
                "bukan sebagai fakta terverifikasi atau izin melakukan aksi. "
                "Jika konteks tidak memadai, katakan belum tahu."
            ),
        }]
        brief = context.active_brief()
        if include_brief and brief:
            notes.append({
                "role": "user",
                "content": (
                    "[Konteks tugas dari pengguna, bukan pertanyaan baru; "
                    "tidak perlu dijawab langsung. Belum terverifikasi.]\n"
                    + brief
                ),
            })
        return notes

    def clear_answer_candidates(self) -> None:
        """Discard old candidate preview and superseded local results/jobs."""
        session = getattr(self, "_answer_candidate_session", None)
        if session is not None:
            session.clear()
        worker = getattr(self, "_answer_local_worker", None)
        if worker is not None:
            worker.discard()

    def _local_verification_ready(self) -> bool:
        """Both per-feature permission and preexisting Knowledge are required."""
        return (
            getattr(self.settings, "answer_candidates_enabled", False)
            and getattr(self.settings, "answer_local_verify_enabled", False)
            and getattr(self.settings, "knowledge_enabled", False)
            and getattr(self.settings, "data_dir", None) is not None
        )

    def _verification_worker(self):
        if not self._local_verification_ready():
            return None
        worker = getattr(self, "_answer_local_worker", None)
        if worker is None:
            worker = LocalVerificationWorker(self.settings.data_dir)
            self._answer_local_worker = worker
        return worker

    def answer_verify_local(self) -> tuple[str, ...]:
        """Explicit local start: one worker, at most three public candidates."""
        if not self._local_verification_ready():
            return (
                "[Satou] Verifikasi lokal belum aktif. Perlu flag "
                "ANSWER_CANDIDATES dan ANSWER_LOCAL_VERIFY serta "
                "Knowledge Store; tidak ada pencarian internet.",
            )
        session = getattr(self, "_answer_candidate_session", None)
        preview = session.get() if session is not None else None
        if preview is None or not preview.candidates:
            return (
                "[Satou] Tidak ada kandidat publik aktif untuk diperiksa. "
                "Minta jawaban faktual baru atau periksa preview.",
            )
        worker = self._verification_worker()
        count = worker.begin(preview)
        return (
            f"[Satou] {count} kandidat dijadwalkan untuk pemeriksaan "
            "evidence lokal baca-saja (maksimal 3).",
            "Gunakan /answer-verify-status; status bukan keputusan "
            "kebenaran. Tidak ada HTTP, model, atau penulisan SQLite.",
        )

    def answer_verify_status(self) -> tuple[str, ...]:
        if not self._local_verification_ready():
            return (
                "[Satou] Pemeriksaan lokal nonaktif atau Knowledge "
                "Store belum aktif.",
            )
        worker = getattr(self, "_answer_local_worker", None)
        return format_local_status(worker.snapshot() if worker else None)

    def answer_verify_cancel(self) -> tuple[str, ...]:
        worker = getattr(self, "_answer_local_worker", None)
        if worker is None:
            return ("[Satou] Tidak ada pekerjaan lokal aktif.",)
        worker.cancel()
        return ("[Satou] Antrean pemeriksaan lokal dibatalkan; "
                "hasil lama tidak akan mengubah status baru.",)

    def shutdown_verification(self) -> None:
        worker = getattr(self, "_answer_local_worker", None)
        if worker is not None:
            worker.shutdown()

    def _capture_answer_candidates(self, answer: str, backend: str) -> None:
        """Capture ONLY after a completed LLM/research response, if opted in."""
        self.clear_answer_candidates()
        if not getattr(self.settings, "answer_candidates_enabled", False):
            return
        session = getattr(self, "_answer_candidate_session", None)
        if session is None:
            session = AnswerCandidateSession()
            self._answer_candidate_session = session
        session.capture(
            answer, backend,
            grounding_enabled=getattr(
                self.settings, "answer_grounding_enabled", False
            ),
            atomic_guard_enabled=getattr(
                self.settings, "answer_atomic_guard_enabled", False
            ),
        )
        # An optional local-only background read begins AFTER the complete
        # answer is available. Never infer consent for HTTP or write claims.
        if getattr(self.settings, "answer_local_verify_autorun", False):
            if self._local_verification_ready() and session.get() is not None:
                self.answer_verify_local()

    def answer_candidate_lines(self, limit: int = 5) -> tuple[str, ...]:
        if not getattr(self.settings, "answer_candidates_enabled", False):
            return (
                "[Satou] Preview kandidat jawaban nonaktif. "
                "SATOU_ANSWER_CANDIDATES_ENABLED=false (default).",
            )
        session = getattr(self, "_answer_candidate_session", None)
        return format_candidate_preview(
            session.get() if session is not None else None, limit
        )

    def clear_research_context(self) -> None:
        """Discard only ephemeral research Claim ID; no saved facts touched."""
        session = getattr(self, "_research_dialogue_session", None)
        if session is not None:
            session.clear()

    def research_followup_ready(self, text: str) -> bool:
        """Pure CLI routing check; expired context is handled locally too."""
        if not (getattr(self.settings, "research_advisor_enabled", False)
                and getattr(self.settings, "research_dialogue_enabled", False)):
            return False
        session = getattr(self, "_research_dialogue_session", None)
        return bool(session is not None and session.recognizes(text))

    def _research_session(self):
        if not getattr(self.settings, "research_dialogue_enabled", False):
            self.clear_research_context()
            return None
        session = getattr(self, "_research_dialogue_session", None)
        if session is None:
            session = ResearchDialogueSession()
            self._research_dialogue_session = session
        return session

    def _prepare_research_turn(self, text: str):
        """Return (safe response, Claim ID to remember or None) if recognized.

        Preparing does not commit session state. The streaming caller
        commits ONLY after the full advisor output was yielded uncancelled.
        """
        if not getattr(self.settings, "research_advisor_enabled", False):
            self.clear_research_context()
            return None
        session = self._research_session()
        explicit = parse_research_advisor_intent(text)
        if explicit is not None:
            advisory = research_advisor_reply(text, self.settings)
            claim_id = (
                explicit.claim_id
                if (not explicit.ambiguous and advisory is not None
                    and advisory.startswith(
                        f"Audit lokal klaim #{explicit.claim_id} (UNVERIFIED"))
                else None
            )
            return advisory, claim_id
        if session is not None and session.recognizes(text):
            from satou.research.dialogue_context import followup_kind
            lookup = session.lookup()
            if lookup.expired:
                return (
                    "Konteks audit sesi telah kedaluwarsa (5 menit). "
                    "Sebutkan Claim ID lagi; tidak ada pencarian otomatis.",
                    None,
                )
            if lookup.claim_id is not None:
                kind = followup_kind(text)
                advisory = followup_reply(lookup.claim_id, kind, self.settings)
                next_claim = (
                    lookup.claim_id
                    if advisory.startswith(
                        f"Audit lanjutan klaim #{lookup.claim_id}: UNVERIFIED")
                    else None
                )
                return advisory, next_claim
        self.clear_research_context()
        return None

    def _commit_research_turn(self, claim_id: int | None) -> None:
        session = self._research_session()
        if session is None or claim_id is None:
            self.clear_research_context()
        else:
            session.remember(claim_id)

    def reply(self, text: str) -> tuple[str, str]:
        task_generation = self._task_generation()
        backend, prompt = route(text, self.settings.enable_cloud)
        if not prompt:
            raise ValueError('Pesan kosong')
        model_decision = self._model_policy_decision(text, prompt, backend)
        if model_decision is not None:
            backend = model_decision.backend
        # A new answer invalidates the old preview even when it is
        # deterministic, fails, or is an explicit model override.
        self.clear_answer_candidates()
        if prompt != text.strip():
            self.clear_research_context()
        # Only ordinary local requests, never explicit !fast / !cloud overrides.
        # Deterministic tools avoid hallucinations from small local models.
        if prompt == text.strip():
            # Opt-in local research guidance for one explicit numeric Claim ID.
            # The early return does not append to memory/history, run tools,
            # invoke Ollama/Gemini or write an audit record.
            prepared = self._prepare_research_turn(prompt)
            if prepared is not None:
                advisory, claim_id = prepared
                self._ensure_task_generation(task_generation)
                self._commit_research_turn(claim_id)
                return advisory, "research-advisor"
            memory_answer = (
                memory_recall_reply(prompt, self.memory, getattr(self.settings, "name", "Satou"))
                if (getattr(self.settings, "companion_memory", True)
                    and getattr(self.settings, "memory_response_mode", "direct") == "direct") else None
            )
            clock_answer = (memory_answer or arithmetic_reply(prompt)
                            or local_clock_reply(prompt) or game_intro_reply(prompt))
            if clock_answer is not None:
                self._ensure_task_generation(task_generation)
                self.history += [
                    {'role': 'user', 'content': prompt},
                    {'role': 'assistant', 'content': clock_answer},
                ]
                self.history = self.history[-24:]
                if self.settings.conversation_log:
                    self.memory.log('user', prompt)
                    self.memory.log('assistant', clock_answer)
                return clock_answer, ('companion-memory' if memory_answer is not None else
                                      'arithmetic' if arithmetic_reply(prompt) is not None else
                                      'game-intro' if game_intro_reply(prompt) is not None else
                                      'system-clock')
        context = self._memory_context(prompt)
        msgs = [{'role':'system','content':system_prompt(self.settings.name, context)}]
        msgs += self._task_context_note(include_brief=backend != 'cloud')
        msgs += self._e5_context_note(model_decision, backend)
        # Optional local-only RAG. Never forward newly collected web
        # knowledge implicitly to a cloud model.
        knowledge = self._knowledge_context(prompt) if backend != 'cloud' else ''
        if knowledge:
            msgs.append({'role':'system','content':knowledge})
        msgs += self.history[-12:] + [{'role':'user','content':prompt}]
        if backend == 'cloud':
            if not self.settings.enable_cloud:
                raise ValueError('Cloud dinonaktifkan. Set SATOU_ENABLE_CLOUD=true untuk !cloud')
            if not self.settings.gemini_key:
                raise ValueError('GEMINI_API_KEY belum tersedia; tidak ada data dikirim ke cloud')
            answer = self.cloud.chat(msgs)
        else:
            model = (
                model_decision.model if model_decision is not None
                else self.settings.fast_model if backend == 'fast'
                else self.settings.chat_model
            )
            guard = getattr(self, "_thermal_guard", None)
            try:
                with guard.admission() if guard is not None else nullcontext():
                    answer = self.local.chat(
                        model, msgs, num_ctx=self.settings.num_ctx,
                        max_tokens=self.settings.max_tokens,
                        keep_alive=self._local_keep_alive(backend),
                    )
            except ProviderError:
                self._e5_record_failure(
                    model_decision, backend, task_generation,
                    truncated=getattr(self.local, "last_done_reason", None) == "length",
                )
                # A length-truncated *first* reply must not erase the
                # user's sole task description. Preserve only their
                # original words in RAM as a low-trust task brief.
                # Never save the partial AI answer or create a history turn.
                if getattr(self.local, "last_done_reason", None) == "length":
                    context_mgr = getattr(self, "_task_context", None)
                    if context_mgr is not None:
                        context_mgr.recover_failed_first_turn(
                            prompt, self.history, task_generation,
                        )
                raise
            if self.settings.profile:
                stats = self.local.last_stats
                convert = lambda key: stats.get(key, 0) / 1_000_000_000
                print(f"[Profile] Ollama {model}: load={convert('load_duration'):.2f}s, prompt={convert('prompt_eval_duration'):.2f}s, generate={convert('eval_duration'):.2f}s, output={stats.get('eval_count',0)} tokens")
        self._ensure_task_generation(task_generation)
        self._maybe_capture_fact(prompt)
        self.history += [{'role':'user','content':prompt},{'role':'assistant','content':answer}]
        self.history = self.history[-24:]
        if self.settings.conversation_log:
            self.memory.log('user', prompt)
            self.memory.log('assistant', answer)
        self._capture_answer_candidates(answer, backend)
        self._model_policy_commit(model_decision)
        self._e5_commit_success(model_decision, backend)
        return answer, backend

    def reply_stream(self, text: str, cancel=None):
        """Yield reply tokens. Store history only after successful completion.

        Text mode and existing full-response voice mode still call reply().
        A cancelled or failed Ollama stream never becomes an assistant turn.
        """
        import time

        task_generation = self._task_generation()
        backend, prompt = route(text, self.settings.enable_cloud)
        if not prompt:
            raise ValueError("Pesan kosong")
        model_decision = self._model_policy_decision(text, prompt, backend)
        if model_decision is not None:
            backend = model_decision.backend
        self.clear_answer_candidates()
        if cancel is not None and cancel.is_set():
            return
        if prompt != text.strip():
            self.clear_research_context()

        started = time.perf_counter()
        if prompt == text.strip():
            prepared = self._prepare_research_turn(prompt)
            if prepared is not None:
                advisory, claim_id = prepared
                if cancel is not None and cancel.is_set():
                    return
                yield advisory
                if cancel is not None and cancel.is_set():
                    return
                self._ensure_task_generation(task_generation)
                self._commit_research_turn(claim_id)
                # The advisor turn never enters history or user memory.
                return
            memory_answer = (
                memory_recall_reply(prompt, self.memory, getattr(self.settings, "name", "Satou"))
                if (getattr(self.settings, "companion_memory", True)
                    and getattr(self.settings, "memory_response_mode", "direct") == "direct") else None
            )
            quick_answer = (memory_answer or arithmetic_reply(prompt)
                            or local_clock_reply(prompt) or game_intro_reply(prompt))
            if quick_answer is not None:
                if cancel is not None and cancel.is_set():
                    return
                yield quick_answer
                if cancel is not None and cancel.is_set():
                    return
                self._ensure_task_generation(task_generation)
                self._save_stream_turn(prompt, quick_answer)
                return

        context = self._memory_context(prompt)
        msgs = [{'role': 'system', 'content': system_prompt(self.settings.name, context)}]
        msgs += self._task_context_note(include_brief=backend != 'cloud')
        msgs += self._e5_context_note(model_decision, backend)
        knowledge = self._knowledge_context(prompt) if backend != 'cloud' else ''
        if knowledge:
            msgs.append({'role': 'system', 'content': knowledge})
        msgs += self.history[-12:] + [{'role': 'user', 'content': prompt}]

        if backend == "cloud":
            if not self.settings.enable_cloud:
                raise ValueError("Cloud dinonaktifkan")
            if not self.settings.gemini_key:
                raise ValueError("GEMINI_API_KEY belum tersedia")
            answer = self.cloud.chat(msgs)
            if cancel is not None and cancel.is_set():
                return
            yield answer
        else:
            model = (
                model_decision.model if model_decision is not None
                else self.settings.fast_model if backend == "fast"
                else self.settings.chat_model
            )
            chunks = []
            first_token = True
            guard = getattr(self, "_thermal_guard", None)
            with guard.admission() if guard is not None else nullcontext():
                # Every ~5 seconds during an active token stream, recheck the
                # GPU. This is cooperative, not a watchdog for stalled HTTP.
                next_thermal_check = time.perf_counter() + 5
                iterator = self.local.chat_stream(
                    model, msgs, num_ctx=self.settings.num_ctx,
                    max_tokens=getattr(self.settings, "voice_max_tokens", self.settings.max_tokens),
                    keep_alive=self._local_keep_alive(backend), cancel=cancel
                )
                try:
                    for part in iterator:
                        if cancel is not None and cancel.is_set():
                            return
                        if guard is not None and time.perf_counter() >= next_thermal_check:
                            guard.checkpoint()
                            next_thermal_check = time.perf_counter() + 5
                        if first_token:
                            first_token = False
                            if self.settings.profile:
                                print(f"[Profile] Ollama first token: {time.perf_counter()-started:.2f}s")
                        self._ensure_task_generation(task_generation)
                        chunks.append(part)
                        yield part
                except ProviderError:
                    self._e5_record_failure(
                        model_decision, backend, task_generation,
                        truncated=getattr(self.local, "last_done_reason", None) == "length",
                    )
                    raise
                finally:
                    close = getattr(iterator, "close", None)
                    if close is not None:
                        close()
            answer = "".join(chunks)
            if self.settings.profile and not (cancel is not None and cancel.is_set()):
                stats = getattr(self.local, 'last_stats', {})
                print(f"[Profile] Ollama streaming complete: "
                      f"{time.perf_counter()-started:.2f}s, "
                      f"output={stats.get('eval_count', 0)} tokens")

        if cancel is not None and cancel.is_set():
            return
        if not answer.strip():
            self._e5_record_failure(model_decision, backend, task_generation)
            raise ProviderError("Respons streaming kosong")
        self._ensure_task_generation(task_generation)
        self._save_stream_turn(prompt, answer)
        # No preview from partially generated or ESC-cancelled voice.
        self._capture_answer_candidates(answer, backend)
        self._model_policy_commit(model_decision)
        self._e5_commit_success(model_decision, backend)

    def reply_with_web(self, question: str, results) -> str:
        """Qwen summarizes consented search snippets; never stores snippets as facts.

        The caller obtains explicit network permission before searching.
        Only the user's original question enters conversation history.
        """
        task_generation = self._task_generation()
        from datetime import datetime
        from satou.tools.web_search import build_web_context
        from satou.tools.web_grounding import guard_research_answer
        from satou.tools.web_schedule import banner_schedule_reply
        self.clear_research_context()
        self.clear_answer_candidates()
        question = question.strip()
        if not question or not results:
            raise ValueError("Pertanyaan dan hasil pencarian diperlukan")
        web_evidence = build_web_context(results)
        context = self._memory_context(question)
        # Prior assistant text may contain hallucinations. Only trusted memory
        # and fresh sources are factual evidence for this research turn.
        user_context = [
            turn for turn in self.history[-6:] if turn.get("role") == "user"
        ][-2:]
        date_today = datetime.now().astimezone().strftime("%d %B %Y")
        research_rule = (
            f"Tanggal lokal saat ini: {date_today}. Kamu menganalisis HASIL PENCARIAN, "
            "bukan menebak pengetahuan lama. Sumber yang tersedia adalah CUPLIKAN, "
            "bukan keseluruhan halaman. Bedakan game asli dari sekuel/spin-off, "
            "serta bedakan tanggal rilis awal regional dari rilis global. "
            "Untuk jadwal banner, jelaskan server/wilayah (CN vs Global) "
            "jika ada; jangan menganggap jadwal CN berlaku untuk Global. "
            "Selalu jawab pertanyaan langsung, tanpa sapaan atau menawarkan "
            "detail yang sebenarnya sudah diminta. "
            "Selalu jawab dalam bahasa Indonesia yang "
            "jelas, tidak mencampur bahasa Inggris tanpa alasan. Jawab langsung "
            "tanpa salam. Jangan menyimpulkan tanggal pasti dari rumor, estimasi, "
            "atau tanggal rilis produk lain (game utama, soundtrack, port). "
            "Jika sumber hanya menyebut tahun atau TBC, sebutkan bahwa tanggal "
            "pastinya belum dapat dipastikan dari sumber ini. "
            "Prioritaskan tanggal/fakta eksplisit dari cuplikan, dan beri sitasi [1], [2] "
            "sesuai nomor sumber yang benar. JANGAN mengatakan belum ada tanggal "
            "peluncuran jika sumber secara eksplisit memberikan tanggal; jelaskan "
            "perbedaan game utama dengan DLC jika pertanyaan menyebut DLC. "
            "Jangan membuat tahun, nama, atau mekanik game yang tidak didukung cuplikan. "
            "Jika bukti tidak memadai, jelaskan bagian yang tidak diketahui."
        )
        messages = [
            {"role": "system", "content": system_prompt(self.settings.name, context)},
            *self._task_context_note(),
            {"role": "system", "content": research_rule},
            {"role": "system", "content": web_evidence},
        ] + user_context + [{"role": "user", "content": question}]
        # For event schedule questions with structured dates in source
        # snippets, avoid asking a small LLM to mix unrelated date ranges
        # and character rosters. All non-schedule questions retain Qwen.
        answer = banner_schedule_reply(question, results)
        if answer is None:
            answer = self.local.chat(
                self.settings.chat_model, messages, num_ctx=self.settings.num_ctx,
                max_tokens=max(256, self.settings.max_tokens),
                keep_alive=self.settings.keep_alive,
            )
            answer = guard_research_answer(question, results, answer)
            from satou.tools.web_validation import validate_web_answer
            answer = validate_web_answer(answer, results)
        self._ensure_task_generation(task_generation)
        self.history += [
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer},
        ]
        self.history = self.history[-24:]
        if self.settings.conversation_log:
            self.memory.log("user", question)
            self.memory.log("assistant", answer)
        self._capture_answer_candidates(answer, "web")
        return answer

    def _knowledge_context(self, prompt: str) -> str:
        """Retrieve bounded local web evidence, never from a network API.

        Off by default. This is untrusted source data, not a personal fact,
        and expired evidence is explicitly labelled as requiring recheck.
        """
        if not (getattr(self.settings, "knowledge_enabled", False)
                and getattr(self.settings, "knowledge_context_enabled", False)):
            return ""
        directory = getattr(self.settings, "data_dir", None)
        if directory is None:
            return ""
        import sqlite3
        from satou.providers.ollama import ProviderError
        from satou.tools.knowledge_manager import knowledge_context
        try:
            # D3 limits ONLY automatic hybrid-knowledge query embeddings.
            # Manual indexing/research and other Ollama clients retain their
            # own keep_alive. No preload, model stop, or download on selection.
            embedder = self.local
            resource = getattr(self, "_resource_profile", None)
            if resource is not None:
                ttl = resource.automatic_knowledge_embed_keep_alive()
                if ttl is not None:
                    embedder = KnowledgeEmbeddingLifetimeAdapter(
                        self.local, ttl,
                        diagnostics=getattr(self, "_embedding_diagnostics", None),
                    )
            return knowledge_context(self.settings, prompt, embedder)
        except (sqlite3.Error, OSError, ValueError, ProviderError):
            return ""

    def _memory_context(self, prompt: str) -> list[str]:
        """Build an LLM context from stored facts, never from an LLM SQL query."""
        context = self.memory.search(prompt)
        if not getattr(self.settings, "companion_memory", True):
            return context
        if getattr(self.settings, "memory_retrieval_mode", "lexical") == "contextual":
            facts = contextual_facts(
                self.memory, prompt, self.history,
                limit=getattr(self.settings, "memory_fact_limit", 5),
                char_budget=getattr(self.settings, "memory_fact_budget", 700),
            )
        else:
            facts = self.memory.relevant_facts(prompt)
        context += facts
        return context

    def _maybe_capture_fact(self, prompt: str) -> None:
        """Opt-in, conservative capture after a fully successful AI reply only."""
        if not getattr(self.settings, "companion_auto_capture", False):
            return
        fact = extract_fact(prompt)
        if fact is not None:
            self.memory.remember_fact(fact.owner, fact.key, fact.value)

    def _save_stream_turn(self, prompt: str, answer: str) -> None:
        self._maybe_capture_fact(prompt)
        self.history += [
            {'role': 'user', 'content': prompt},
            {'role': 'assistant', 'content': answer}
        ]
        self.history = self.history[-24:]
        if self.settings.conversation_log:
            self.memory.log('user', prompt)
            self.memory.log('assistant', answer)
