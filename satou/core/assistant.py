import sqlite3
from satou.core.character_session import chat_model_for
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
from satou.tools.time_math import local_time_math_reply
from satou.tools.arithmetic import arithmetic_reply
from satou.tools.game_intro import game_intro_reply

class Assistant:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.local = Ollama(settings.ollama_url, settings.timeout)
        self.cloud = Gemini(settings.gemini_key, settings.gemini_model)
        # Prevent repeated Gemini calls while the free quota is unavailable.
        self._cloud_retry_at = 0.0
        character_id = getattr(settings, "character_id", "")
        self.memory = (MemoryStore(settings.data_dir / "satou.db", character_id=character_id)
                       if character_id else MemoryStore(settings.data_dir / "satou.db"))
        self.history = []
        # At most two bounded in-process histories; providers remain shared.
        self._character_histories = {}
        self._persistent_context = None
        self._structured_store = None
        self._suggestion_store = None
        self._game_conversation = None
        self._topic_engagement_store = None
        self._perception_ledger = None
        self._initiative_cadence = None
        if character_id:
            try:
                from satou.memory.structured_memory import StructuredMemory
                self._structured_store = StructuredMemory(settings.data_dir / 'satou.db')
            except (OSError, ValueError, sqlite3.Error):
                print('[Satou] Structured memory unavailable; continuing without it.')
        if character_id:
            try:
                from satou.memory.character_context import CharacterContext
                self._persistent_context = CharacterContext(settings.data_dir / "character_context.db")
                if getattr(settings, "companion_enabled", True):
                    self.history = self._persistent_context.history(character_id)
                    if getattr(settings, "profile", False):
                        print(f"[Profile] Character context restored: {character_id}, {len(self.history)//2} turns")
            except (OSError, ValueError, sqlite3.Error):
                self._persistent_context = None
                print("[Satou] Persistent context unavailable; continuing in session memory.")

    def prepare_character_switch(self, target):
        """Prepare memory and settings without changing the current turn state."""
        from satou.core.character_session import configure_character
        current = getattr(self.settings, "character_id", "")
        if current not in {"satou", "capri"} or target not in {"satou", "capri"}:
            raise ValueError("Character switching requires a managed session")
        settings = configure_character(self.settings, target)
        memory = MemoryStore(settings.data_dir / "satou.db", character_id=target)
        history = list(self._character_histories.get(target, []))[-24:]
        if (getattr(settings, "companion_enabled", True)
                and target not in self._character_histories and self._persistent_context is not None):
            try:
                history = self._persistent_context.history(target)
                if getattr(settings, "profile", False):
                    print(f"[Profile] Character context restored: {target}, {len(history)//2} turns")
            except (OSError, ValueError, sqlite3.Error):
                print("[Satou] Saved context unavailable for selected character.")
        return settings, memory, history

    def activate_character(self, prepared):
        """Main event loop only, after an idle check and accepted GUI ack."""
        settings, memory, history = prepared
        self._character_histories[self.settings.character_id] = self.history[-24:]
        self.settings, self.memory, self.history = settings, memory, history
        # A clarification is bound to one active character and one live turn.
        # A switch cancels it; no stale consent crosses the character boundary.
        self._game_conversation = None
        # Never retain a previous character's direct-memory audit snapshot.
        # The optional report contains counters only, not memory payloads.
        self.__dict__.pop("_direct_memory_shadow_last", None)
        return settings

    def manage_character_context(self, character, action):
        """Called only by an idle, explicitly requested local control action."""
        from satou.memory.character_context import validate_character
        validate_character(character)
        if self._persistent_context is None or not getattr(self.settings, "character_id", ""):
            raise ValueError("Persistent context unavailable")
        if action == "enable":
            self._persistent_context.configure(character, True)
        elif action in ("disable", "clear"):
            if action == "disable":
                self._persistent_context.configure(character, False)
            else:
                self._persistent_context.clear(character)
            # Clear live conversation context too; never erase facts or logs.
            if character == self.settings.character_id:
                self.history = []
            self._character_histories.pop(character, None)
        elif action != "load":
            raise ValueError("Unknown context action")
        return self._persistent_context.summary(character)

    @staticmethod
    def _no_memory_requested(prompt):
        from satou.memory.memory_consent import no_memory_requested
        return no_memory_requested(prompt)

    def _topic_tracker(self):
        """Opt-in aggregate store; only local completed user turns."""
        if (not getattr(self.settings, "topic_tracking_enabled", False)
                or getattr(self.settings, "character_id", "") not in {"satou", "capri"}):
            return None
        tracker = getattr(self, "_topic_engagement_store", None)
        if tracker is None:
            from satou.memory.topic_engagement import TopicEngagement
            tracker = TopicEngagement(
                self.settings.data_dir / "topic_engagement.db",
                categories=getattr(self.settings, "topic_categories", ""),
                retention_days=getattr(self.settings, "topic_retention_days", 7),
            )
            self._topic_engagement_store = tracker
        return tracker

    def topic_stats(self):
        """Explicit read-only request; never forwarded to a model."""
        tracker = self._topic_tracker()
        if tracker is None:
            raise ValueError("Topic Engagement nonaktif atau tanpa karakter terkelola.")
        return tracker.summary()

    def clear_topic_stats(self):
        """Explicit reset remains available even AFTER tracking is disabled."""
        from satou.memory.topic_engagement import TopicEngagement
        location = self.settings.data_dir / "topic_engagement.db"
        if not location.is_file():
            return False
        tracker = TopicEngagement(location)
        tracker.clear()
        return True

    def _perception_store(self, *, for_write=False):
        """Separate, opt-in perception DB; only finite hypotheses are accepted."""
        if (getattr(self.settings, "character_id", "") not in {"satou", "capri"}
                or (for_write and not getattr(self.settings, "topic_tracking_enabled", False))
                or (for_write and not getattr(self.settings, "perception_enabled", False))):
            return None
        location = self.settings.data_dir / "perception_ledger.db"
        if not for_write and not location.is_file():
            return None
        store = getattr(self, "_perception_ledger", None)
        if store is None:
            from satou.memory.perception_ledger import PerceptionLedger
            store = PerceptionLedger(
                location,
                retention_days=getattr(self.settings, "perception_retention_days", 3),
            )
            self._perception_ledger = store
        return store

    def perception_stats(self):
        """Transparent read-only view: never injected into Qwen's prompt."""
        store = self._perception_store()
        return [] if store is None else store.list_hypotheses()

    def dismiss_perception(self, key):
        """Explicit user correction; works while auto-detection is disabled."""
        store = self._perception_store()
        return False if store is None else store.dismiss(key)

    def clear_perceptions(self):
        """Erases every hypothesis and correction tombstone; no other DB edits."""
        location = self.settings.data_dir / "perception_ledger.db"
        if not location.is_file():
            return False
        from satou.memory.perception_ledger import PerceptionLedger
        PerceptionLedger(location).clear()
        return True

    def manage_perception_review_gui(self, request):
        """Bounded GUI list/dismiss; no access to confirmed user facts."""
        from satou.memory.perception_gui import validate_perception_payload
        data = validate_perception_payload(request)
        if (data is None or getattr(self.settings, "character_id", "")
                not in {"satou", "capri"}
                or data["character"] != self.settings.character_id):
            raise ValueError("Invalid perception review request")
        store = self._perception_store()
        if data["action"] == "dismiss":
            if store is None or not store.dismiss_if_current(
                data["perception_id"],
                data["expected_last_day"],
                data["expected_mentions"],
            ):
                raise ValueError("Persepsi telah berubah atau tidak tersedia; muat ulang.")
        # Existing ledger is readable even when capture was disabled.
        items = [] if store is None else store.list_hypotheses()[:5]
        return {"enabled": bool(getattr(self.settings, "perception_enabled", False)
                                and getattr(self.settings, "topic_tracking_enabled", False)),
                "items": items}


    def _observe_user_topic(self, prompt, *, enabled=False, backend="local"):
        if not enabled or backend == "cloud" or self._no_memory_requested(prompt):
            return
        try:
            tracker = self._topic_tracker()
            if tracker is None:
                return
            tracker.observe(prompt)
        except (OSError, ValueError, sqlite3.Error):
            return  # Topic count cannot interrupt a successful reply.
        # D2D2A never inspects model replies, external tool text, or histories.
        # Only a completed local user turn may generate a tentative signal.
        if not getattr(self.settings, "perception_enabled", False):
            return
        try:
            from satou.memory.perception_signals import (
                PerceptionSignals, detect_perception_signals,
            )
            from satou.memory.topic_engagement import parse_categories
            signal = detect_perception_signals(prompt)
            categories = parse_categories(getattr(self.settings, "topic_categories", ""))
            enabled_keys = {"busy_recently"}
            if "projects" in categories:
                enabled_keys.update({"project_in_progress", "busy_with_project"})
            if "studies" in categories:
                enabled_keys.update({"academic_project", "coursework_in_progress"})
            signal = PerceptionSignals(
                observations=tuple(x for x in signal.observations if x in enabled_keys),
                corrections=tuple(x for x in signal.corrections if x in enabled_keys),
            )
            if signal.observations or signal.corrections:
                store = self._perception_store(for_write=True)
                if store is not None:
                    store.observe(signal)
        except (OSError, ValueError, sqlite3.Error):
            return  # Perception is advisory; never break an assistant reply.

    def _persist_turn(self, prompt, answer, *, backend="local", topic_eligible=False):
        if not getattr(self.settings, "companion_enabled", True):
            return
        self._observe_user_topic(prompt, enabled=topic_eligible, backend=backend)
        # User veto overrides persistent Character Memory, regardless of mode.
        if (getattr(self, "_persistent_context", None) is None or backend == "cloud"
                or self._no_memory_requested(prompt)):
            return
        try:
            self._persistent_context.append(self.settings.character_id, prompt, answer)
        except (OSError, ValueError, sqlite3.Error):
            print("[Satou] Persistent context write unavailable; turn kept in session only.")

    def _history_for(self, backend):
        # All sessions (managed and unmanaged) keep prior dialogue local.
        # Only the current explicitly submitted !cloud prompt is sent.
        if backend == "cloud":
            return []
        return self.history[-12:]

    def manage_structured_memory(self, data):
        """Explicit idle GUI CRUD only; no LLM-initiated writes."""
        if (getattr(self.settings, "character_id", "") not in {"satou", "capri"}
                or getattr(self, "_structured_store", None) is None):
            raise ValueError("Structured memory unavailable")
        store = self._structured_store
        character, scope, action = data["character"], data["scope"], data["action"]
        if action == "add":
            store.add(scope, character, data["category"], data["title"], data["content"])
        elif action == "edit":
            store.edit(scope, character, data["entry_id"], data["category"], data["title"], data["content"])
        elif action == "delete":
            store.delete(scope, character, data["entry_id"])
        elif action != "list":
            raise ValueError("Unknown library operation")
        return {"scope": scope, "character": character,
                "items": store.list_entries(scope, character)}

    def manage_legacy_facts(self, data):
        """Manage the original fact table in place. User request only, no migration."""
        from satou.memory.legacy_facts_admin import validate_facts_request, duplicate_hints
        import json
        validated = validate_facts_request(json.dumps({
            "version": 1, "type": "facts.request", "request_id": "facts-internal",
            "payload": data,
        }, ensure_ascii=False))
        if validated is None or getattr(self.settings, "character_id", "") not in {"satou", "capri"}:
            raise ValueError("Invalid legacy facts request")
        target, owner, action, page = (data["character"], data["owner"],
                                       data["action"], data["page"])
        store = MemoryStore(self.settings.data_dir / "satou.db", character_id=target)
        if action == "edit":
            store.edit_fact_checked(data["entry_id"], owner, data["key"], data["value"],
                                    expected_value=data["expected_value"])
        elif action == "delete":
            store.delete_fact_checked(data["entry_id"], owner, data["key"],
                                      expected_value=data["expected_value"])
        elif action != "list":
            raise ValueError("Unknown legacy action")
        result = store.list_fact_details(owner, page=page)
        result["character"] = target
        return duplicate_hints(result, target, self._structured_store)

    def _memory_suggestions(self):
        if getattr(self.settings, "character_id", "") not in {"satou", "capri"}:
            raise ValueError("Memory suggestions require a managed character")
        if self._suggestion_store is None:
            from satou.memory.suggestions import MemorySuggestions
            self._suggestion_store = MemorySuggestions(self.settings.data_dir / "satou.db")
        return self._suggestion_store

    def list_memory_suggestions(self):
        """CLI review only: drafts are never included in LLM retrieval."""
        return self._memory_suggestions().pending(self.settings.character_id)

    def review_memory_suggestion(self, ident, expected_content, *, approve=False):
        """Explicit human CLI action, never callable through LLM/tool routing."""
        store = self._memory_suggestions()
        if approve:
            store.approve(self.settings.character_id, ident, expected_content=expected_content)
        else:
            store.dismiss(self.settings.character_id, ident, expected_content=expected_content)

    def manage_memory_suggestions_gui(self, data):
        """One idle, validated human GUI action; suggestions are never model tools."""
        from satou.memory.suggestions_gui import validate_suggestions_payload
        payload = validate_suggestions_payload(data)
        if payload is None:
            raise ValueError("Permintaan review memori tidak valid.")
        character = getattr(self.settings, "character_id", "")
        if payload["character"] != character or character not in {"satou", "capri"}:
            raise ValueError("Karakter aktif tidak cocok. Muat ulang daftar.")
        if not getattr(self.settings, "memory_suggest_enabled", False):
            raise ValueError("Memory Suggestions nonaktif; aktifkan SATOU_MEMORY_SUGGEST_ENABLED=true dan restart.")
        store = self._memory_suggestions()
        action = payload["action"]
        if action == "approve":
            store.approve(character, payload["suggestion_id"],
                          expected_content=payload["expected_content"])
        elif action == "dismiss":
            store.dismiss(character, payload["suggestion_id"],
                          expected_content=payload["expected_content"])
        return {"items": store.pending(character), "enabled": True}

    def _initiative_mode(self):
        """Separate user opt-in; topic counts required, perception optional."""
        from satou.memory.natural_initiative import MODES
        mode = getattr(self.settings, "initiative_mode", "off")
        if (not getattr(self.settings, "companion_enabled", True)
                or type(mode) is not str or mode not in MODES
                or not getattr(self.settings, "topic_tracking_enabled", False)
                or getattr(self.settings, "character_id", "") not in {"satou", "capri"}):
            return "off"
        return mode

    def _initiative_store(self, *, create=False):
        location = self.settings.data_dir / "initiative_cadence.db"
        if not create and not location.is_file():
            return None
        tracker = getattr(self, "_initiative_cadence", None)
        if tracker is None:
            from satou.memory.natural_initiative import InitiativeCadence
            tracker = InitiativeCadence(location)
            self._initiative_cadence = tracker
        return tracker

    def initiative_stats(self):
        """Read-only local cadence summary. No transcript or preferences."""
        mode = self._initiative_mode()
        try:
            store = self._initiative_store()
            if store is not None:
                return store.snapshot(mode)
        except (ValueError, OSError, sqlite3.Error):
            pass
        cap = {"off": 0, "gentle": 1, "balanced": 2}.get(mode, 0)
        return {"mode": mode, "turns": 0, "hints_today": 0,
                "hints_limit": cap, "last_topic": "", "eligible": bool(cap)}

    def initiative_diagnostics(self, prompt=None):
        """Local aggregate diagnostic. Optional input is NEVER stored or sent to Qwen.

        Unlike the old /initiative-status, this separates available quota
        from the multi-day topic requirement. Reading existing stores may
        prune expired rows according to their prior retention policy.
        """
        if prompt is not None and (type(prompt) is not str
                                   or not prompt.strip() or len(prompt) > 280):
            raise ValueError("Kalimat preview tidak valid")
        from satou.memory.natural_initiative import (
            recurring_ready_topics, diagnose_opportunity,
        )
        from satou.memory.topic_engagement import (
            TOPICS, TOPIC_LABELS, parse_categories,
        )
        state = self.initiative_stats()
        mode = state["mode"]
        allowed = parse_categories(getattr(self.settings, "topic_categories", ""))
        counts = []
        perceptions = ()
        try:
            if (getattr(self.settings, "topic_tracking_enabled", False)
                    and (self.settings.data_dir / "topic_engagement.db").is_file()):
                tracker = self._topic_tracker()
                if tracker is not None:
                    counts = tracker.summary()
            if (getattr(self.settings, "perception_enabled", False)
                    and (self.settings.data_dir / "perception_ledger.db").is_file()):
                store = self._perception_store()
                if store is not None:
                    perceptions = store.list_hypotheses(include_dismissed=True)
        except (OSError, ValueError, sqlite3.Error):
            # Missing or damaged local metadata is not evidence for a hint.
            counts, perceptions = [], ()
        by_topic = {x["topic"]: x for x in counts
                    if type(x) is dict and x.get("topic") in TOPICS}
        ready = frozenset(recurring_ready_topics(counts, perceptions))
        state = dict(state)
        state["quota_ready"] = state["eligible"]
        state["ready"] = bool(mode != "off" and state["quota_ready"] and ready)
        state["topics"] = [
            {"topic": code, "label": TOPIC_LABELS[code],
             "mentions": int(by_topic.get(code, {}).get("mentions", 0)),
             "days": int(by_topic.get(code, {}).get("days", 0)),
             "recurring": bool(by_topic.get(code, {}).get("recurring", False)),
             "ready": code in ready}
            for code in TOPICS if code in allowed
        ]
        if prompt is not None:
            state["preview"] = diagnose_opportunity(
                prompt, counts, perceptions,
                categories=getattr(self.settings, "topic_categories", ""),
                mode=mode, quota_eligible=state["quota_ready"],
            )
        return state

    def clear_initiative_stats(self):
        """Explicitly erase only initiative cadence even if mode is now OFF."""
        store = self._initiative_store()
        if store is None:
            return False
        store.clear()
        return True

    def _initiative_opportunity(self, prompt, backend, *, unmodified=True):
        """Offer a safe, local hint without creating stores before a turn ends."""
        if (self._initiative_mode() == "off" or backend != "chat"
                or not unmodified or self._no_memory_requested(prompt)):
            return None
        try:
            from satou.memory.natural_initiative import (
                neutral_opportunity, is_eligible_local_utterance,
            )
            # Avoid any SQLite initialization for questions, commands,
            # sensitive utterances, or other ineligible prompts.
            if not is_eligible_local_utterance(prompt):
                return None
            store = self._initiative_store()  # Never create quota on a preview.
            if store is not None and not store.snapshot(
                    self._initiative_mode())["eligible"]:
                return None
            # A new Topic Engagement store has no past multi-day evidence.
            # Creating it before model success would violate cancellation
            # and provider-failure privacy guarantees.
            if not (self.settings.data_dir / "topic_engagement.db").is_file():
                return None
            tracker = self._topic_tracker()
            if tracker is None:
                return None
            perception = (self._perception_store() if getattr(
                self.settings, "perception_enabled", False) else None)
            # Only prior completed turns; old rejected impressions remain vetoes.
            opportunity = neutral_opportunity(
                prompt, tracker.summary(),
                perception.list_hypotheses(include_dismissed=True)
                if perception is not None else (),
                categories=getattr(self.settings, "topic_categories", ""),
            )
            if opportunity is not None and getattr(self.settings, "profile", False):
                print(f"[Profile] Natural initiative hint prepared: "
                      f"{opportunity[0]} (optional, not a forced question)")
            return opportunity
        except (OSError, ValueError, sqlite3.Error):
            return None

    def _initiative_naturalness_hint(self, prompt, backend, opportunity, *,
                                     unmodified=True):
        """Short privacy-preserving style cue, only in opted-in local chat."""
        if (self._initiative_mode() == "off" or backend != "chat"
                or not unmodified or self._no_memory_requested(prompt)):
            return ""
        from satou.memory.dialogue_naturalness import natural_activity_guidance
        from satou.memory.dialogue_intent import activity_response_policy
        return (natural_activity_guidance(
            prompt, self.history, hint_offered=opportunity is not None,
        ) + activity_response_policy(prompt))

    def _initiative_complete(self, prompt, backend, topic_eligible, opportunity):
        """Charge quotas after successful LOCAL response, never on cancellation."""
        if (self._initiative_mode() == "off" or backend != "chat"
                or not topic_eligible or self._no_memory_requested(prompt)):
            return
        try:
            from satou.memory.topic_engagement import is_safe_activity_utterance
            if is_safe_activity_utterance(prompt):
                store = self._initiative_store(create=True)
                store.completed(hint_topic=opportunity[0] if opportunity else None)
        except (OSError, ValueError, sqlite3.Error):
            pass  # The feature must never break normal chat.

    def _conversation_engine(self):
        """Disabled unless BOTH local suggestion and conversational opt-ins are set."""
        if (not getattr(self.settings, "companion_enabled", True)
                or getattr(self.settings, "character_id", "") not in {"satou", "capri"}
                or not getattr(self.settings, "memory_suggest_enabled", False)
                or not getattr(self.settings, "memory_conversational_enabled", False)):
            return None
        engine = getattr(self, "_game_conversation", None)
        if engine is None:
            from satou.memory.conversational_game import GameConversation
            engine = GameConversation(self.settings.data_dir / "satou.db")
            self._game_conversation = engine
        return engine

    def _conversational_control(self, prompt, backend):
        if backend == "cloud":
            return None
        engine = self._conversation_engine()
        if engine is None:
            return None
        from satou.memory.memory_consent import auto_memory_authorized
        return engine.control_reply(
            prompt, self.settings.character_id,
            auto_save=auto_memory_authorized(self.settings))

    def _abort_conversational_on_override(self, raw, prompt, backend):
        """No suspended clarification across explicit model-routing commands."""
        if backend == "cloud" or prompt != raw.strip():
            engine = getattr(self, "_game_conversation", None)
            if engine is not None:
                engine.clear()

    def _finish_auto_memory(self):
        engine = getattr(self, "_game_conversation", None)
        if engine is None:
            return None
        from satou.memory.memory_consent import auto_memory_authorized
        if not auto_memory_authorized(self.settings):
            return None
        return engine.finish_auto_reply(self.settings.character_id)

    def _conversational_followup(self, prompt, answer, backend):
        # New opt-in freeform initiative replaces rigid game questions.
        # Existing explicit clarification control is not changed.
        if (backend == "cloud" or self._initiative_mode() != "off"
                or self._no_memory_requested(prompt)):
            return None
        engine = self._conversation_engine()
        if engine is None:
            return None
        try:
            return engine.followup(prompt, answer, memory=self.memory,
                                   structured=self._structured_store, history=self.history)
        except (ValueError, sqlite3.Error, OSError):
            return None  # Memory never blocks a normal reply.

    def _proactive_game_followup(self, prompt, backend):
        """In Auto mode ask a grounded question BEFORE Qwen asks an unrelated one.

        This path is deliberately narrow: one direct current-game statement,
        one independently grounded previous game, no cloud/tool override and
        no persistent write until a future clear user clarification.
        """
        from satou.memory.memory_consent import auto_memory_authorized
        if (backend == "cloud" or self._initiative_mode() != "off"
                or not auto_memory_authorized(self.settings)
                or self._no_memory_requested(prompt)):
            return None
        return self._conversational_followup(prompt, "", backend)

    def _private_turn_answer(self, prompt, backend, *, stream=False,
                             cancel=None, voice_concise=False,
                             ordinary_turn=True):
        """Opt-out reply with no memory read/write, previous history or LLM claims.

        For ordinary statements, do not load an LLM at all. For substantive
        questions, give the model only the CURRENT user turn and strict
        privacy guidance. Streaming buffers the private turn before
        revealing any text so a false memory-save claim cannot leak.
        """
        from satou.memory.privacy_turn import (
            privacy_statement_reply, guard_privacy_answer, PRIVACY_GUIDANCE,
        )
        ack = privacy_statement_reply(prompt)
        if ack is not None:
            return ack, "companion-privacy"
        messages = [
            {"role": "system", "content": self._system_prompt([]) + PRIVACY_GUIDANCE},
            {"role": "user", "content": prompt},
        ]
        request_backend = backend  # preserve explicit override on cloud fallback
        if backend == "cloud":
            answer = self._free_cloud_chat(messages)
            if answer is not None:
                return guard_privacy_answer(answer), "cloud"
            backend = "chat"  # explicit cloud failed; use isolated local model
        model = self.settings.fast_model if backend == "fast" else chat_model_for(self.settings)
        from satou.core.dual_model_chat_runtime_h39 import select_chat_backend
        selected = select_chat_backend(
            self, backend=backend, runtime_backend=request_backend,
            ordinary_turn=ordinary_turn)
        client, model = selected if selected is not None else (self.local, model)
        if not stream:
            answer = client.chat(
                model, messages, num_ctx=self.settings.num_ctx,
                max_tokens=self.settings.max_tokens,
                keep_alive=self.settings.keep_alive,
            )
            return guard_privacy_answer(answer), backend
        from satou.voice.response_budget import voice_budget
        budget = voice_budget(
            getattr(self.settings, "voice_max_tokens", self.settings.max_tokens),
            getattr(self.settings, "voice_concise_max_tokens", 160),
            enabled=voice_concise,
        )
        iterator = client.chat_stream(
            model, messages, num_ctx=self.settings.num_ctx,
            max_tokens=budget, keep_alive=self.settings.keep_alive,
            cancel=cancel,
        )
        chunks = []
        try:
            for part in iterator:
                if cancel is not None and cancel.is_set():
                    return None, backend
                chunks.append(part)
        finally:
            close = getattr(iterator, "close", None)
            if close is not None:
                close()
        if cancel is not None and cancel.is_set():
            return None, backend
        return guard_privacy_answer("".join(chunks)), backend

    def _save_conversational_reply(self, prompt, answer):
        # An explicit veto must not survive even in this process's session
        # history; the response may still be shown in the chatbox.
        if not self._no_memory_requested(prompt):
            self.history += [
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": answer},
            ]
            self.history = self.history[-24:]
        self._persist_turn(prompt, answer, backend="local", topic_eligible=True)
        if self.settings.conversation_log and not self._no_memory_requested(prompt):
            self.memory.log("user", prompt)
            self.memory.log("assistant", answer)

    def _maybe_suggest_memory(self, prompt, *, backend="local", allow_auto=False):
        if (not getattr(self.settings, "companion_enabled", True)
                or backend == "cloud" or self._no_memory_requested(prompt)
                or not getattr(self.settings, "memory_suggest_enabled", False)
                or getattr(self.settings, "character_id", "") not in {"satou", "capri"}):
            return
        try:
            store = self._memory_suggestions()
            fresh_id = store.enqueue(self.settings.character_id, prompt)
            # Only NEW candidates from completed, ordinary local user turns.
            # Model output, existing queue items, tools and cloud have no path.
            if (fresh_id is not None and allow_auto
                    and getattr(self.settings, "memory_safe_auto_approve_enabled", False)
                    and getattr(self.settings, "companion_auto_capture", False) is False):
                from satou.memory.safe_auto_approve_h39ne1e7a import (
                    approve_fresh_explicit_user_fact,
                )
                approve_fresh_explicit_user_fact(
                    store, self.settings.character_id, prompt, fresh_id)
        except (OSError, ValueError, sqlite3.Error):
            if getattr(self.settings, "profile", False):
                print("[Satou] Memory suggestion unavailable; no memory added.")

    def _structured_recall(self, prompt):
        store = getattr(self, "_structured_store", None)
        if store is None or getattr(self.settings, "character_id", "") not in {"satou", "capri"}:
            return None
        try:
            answer = store.direct_recall(prompt, self.settings.character_id)
        except (sqlite3.Error, ValueError, OSError):
            return None
        if answer is not None and getattr(self.settings, "profile", False):
            print("[Profile] Managed structured recall: user-curated entry")
        return answer

    def _structured_context(self, prompt, backend):
        store = getattr(self, "_structured_store", None)
        if (backend == "cloud" or store is None
                or getattr(self.settings, "character_id", "") not in {"satou", "capri"}):
            return []
        try:
            result = store.relevant(prompt, self.settings.character_id)
        except (sqlite3.Error, ValueError, OSError):
            return []
        if result and getattr(self.settings, "profile", False):
            print(f"[Profile] Managed structured memory matches: {len(result)}")
        return result

    def _dialogue_recall(self, prompt):
        if getattr(self.settings, "character_id", "") not in {"satou", "capri"}:
            return None
        from satou.memory.dialogue_recall import dialogue_recall_reply
        answer = dialogue_recall_reply(prompt, self.history)
        if answer is not None and getattr(self.settings, "profile", False):
            print("[Profile] Character dialogue recall: grounded user message")
        return answer

    def _dialogue_guidance(self, backend):
        if (backend == "cloud" or getattr(self.settings, "character_id", "") not in {"satou", "capri"}):
            return ""
        from satou.memory.dialogue_recall import dialogue_guidance
        history = self._history_for(backend)
        if getattr(self.settings, "profile", False):
            print(f"[Profile] Character dialogue context: {self.settings.character_id}, {len(history)} messages")
        return "\n" + dialogue_guidance(history)

    def _model_turn_context(self, prompt, backend):
        """Single evidence boundary for local text, voice and cloud fallback.

        A present-tense unnamed activity is not an assertion that an old
        named project is active. We avoid showing old project records,
        old assistant guesses, or raw prior history to Qwen for this turn.
        This does not alter storage preferences or conversation history.
        """
        if backend == "cloud":
            return [], [], "", False
        from satou.memory.activity_grounding import (
            needs_current_activity_scope, CURRENT_ACTIVITY_GUIDANCE,
        )
        if needs_current_activity_scope(prompt):
            if getattr(self.settings, "profile", False):
                print("[Profile] Current activity grounding: old memory/dialogue withheld")
            return [], [], CURRENT_ACTIVITY_GUIDANCE, True
        if not getattr(self.settings, "companion_enabled", True):
            return [], self._history_for(backend), "", False
        context = self._memory_context(prompt)
        context += self._structured_context(prompt, backend)
        history = self._history_for(backend)
        self._observe_memory_shadow(prompt, context, history)
        return context, history, self._dialogue_guidance(backend), False

    def _observe_memory_shadow(self, prompt, context, history):
        """Optional local-only diagnostics; cannot alter model messages.

        Inspect only the snippets *already selected* by the existing local
        retrievers, and never read SQLite, cloud data or perception tables.
        Last report contains aggregate counters only (no raw user text).
        """
        if (getattr(self.settings, "memory_shadow_enabled", False) is not True
                or getattr(self.settings, "character_id", "") not in {"satou", "capri"}):
            return
        try:
            from satou.memory.evidence_shadow_v2_h39ne1e import inspect_local_memory_v2
            report = inspect_local_memory_v2(prompt, context, history)
            self._memory_shadow_last = report
            if getattr(self.settings, "profile", False):
                print(report.safe_log().replace("[H39-NE1E.1]", "[H39-NE1E.3]", 1))
        except (ValueError, TypeError, OverflowError, RecursionError):
            # Optional observability must not break an otherwise valid reply.
            if getattr(self.settings, "profile", False):
                print("[H39-NE1E.1] memory shadow skipped (invalid diagnostics)")

    def _observe_direct_recall_shadow(self, prompt, backend, source):
        """Observe local direct-recall source disagreements WITHOUT rewriting.

        Unlike _observe_memory_shadow, this audit looks across the existing
        user legacy and SHARED curated stores, but ONLY for known direct
        recall patterns after a successful local direct-memory answer.
        No private data is retained on its result or printed to logs.
        """
        if (backend == "cloud" or source != "companion-memory"
                or getattr(self.settings, "memory_shadow_enabled", False) is not True
                or getattr(self.settings, "character_id", "") not in {"satou", "capri"}
                or not getattr(self.settings, "companion_enabled", True)
                or not getattr(self.settings, "companion_memory", True)):
            return
        try:
            from satou.memory.direct_recall_shadow_h39ne1e4 import (
                observe_direct_recall_sources,
            )
            report = observe_direct_recall_sources(
                prompt, self.settings.character_id, self.memory,
                getattr(self, "_structured_store", None),
            )
            if report is None:
                return
            self._direct_memory_shadow_last = report
            if getattr(self.settings, "profile", False):
                print(report.safe_log())
        except (sqlite3.Error, OSError, ValueError, TypeError,
                OverflowError, RecursionError):
            # Diagnostics never prevent an existing direct-memory answer.
            if getattr(self.settings, "profile", False):
                print("[H39-NE1E.4] direct memory shadow skipped (unavailable)")

    def _identity_reply(self, prompt):
        from satou.core.character_session import identity_reply
        return identity_reply(
            prompt, getattr(self.settings, "character_id", ""),
            companion_enabled=getattr(self.settings, "companion_enabled", True),
        )

    def _social_runtime_active(self, prompt, backend):
        from satou.core.personality_runtime import experimental_social_mode
        return experimental_social_mode(self.settings, prompt, backend)

    def _log_personality_route(self, prompt, backend):
        # Diagnostics only; no prompt/history contents or private tokens printed.
        if (getattr(self.settings, "profile", False)
                and getattr(self.settings, "personality_runtime_mode",
                            "legacy") == "experiment"):
            mode = ("personality-first" if self._social_runtime_active(
                prompt, backend) else "legacy")
            print(f"[H39-B3] response_runtime={mode}; "
                  f"character={getattr(self.settings, 'character_id', '')}; "
                  f"backend={backend}")

    def _local_sampling_kwargs(self, prompt, backend):
        # Keep existing provider call signatures when experiment is disabled,
        # or when handling tools, private requests, cloud, or technical tasks.
        if not self._social_runtime_active(prompt, backend):
            return {}
        from satou.core.personality_runtime import sampling_for_social
        return {"sampling_options": sampling_for_social(self.settings.character_id)}

    def _social_context_hint(self, prior, prompt, backend):
        if not self._social_runtime_active(prompt, backend):
            return ""
        from satou.core.personality_runtime import social_context_guidance
        from satou.core.conversation_state_planner import plan_social_turn
        # One derived turn purpose replaces the overlapping calibration and
        # reference prompts. This remains inside the opt-in local chat gate.
        return (
            social_context_guidance(prior, prompt)
            + plan_social_turn(prior, prompt).guidance()
        )

    def _social_model_history(self, prior, prompt, backend):
        """Experiment-only model-view history. Never alters persisted context."""
        if not self._social_runtime_active(prompt, backend):
            return prior
        from satou.core.personality_runtime import scoped_social_history
        return scoped_social_history(prior, prompt)

    def _system_prompt(self, context, *, prompt="", backend=""):
        character_id = getattr(self.settings, "character_id", "")
        assistant_enabled = getattr(self.settings, "assistant_enabled", True)
        companion_enabled = getattr(self.settings, "companion_enabled", True)
        from satou.core.dialogue_tone_h39ne1c import tone_from_settings
        tone = tone_from_settings(self.settings, character_id)
        if self._social_runtime_active(prompt, backend):
            from satou.core.personality_runtime import companion_first_prompt
            return companion_first_prompt(
                self.settings.name, context, character_id=character_id,
                dialogue_tone=tone,
            )
        if not (assistant_enabled and companion_enabled):
            return system_prompt(self.settings.name, context, character_id=character_id,
                                 assistant_enabled=assistant_enabled, companion_enabled=companion_enabled,
                                 dialogue_tone=tone)
        if character_id:
            return system_prompt(self.settings.name, context, character_id=character_id,
                                 dialogue_tone=tone)
        return system_prompt(self.settings.name, context)

    def _direct_reply(self, prompt) -> tuple[str, str] | None:
        from satou.tools.web_schedule import is_banner_schedule
        if is_banner_schedule(prompt):
            answer = "Jadwal banner itu belum terverifikasi di chat ini."
            if (getattr(self.settings, "assistant_enabled", True)
                    and getattr(self.settings, "web_search_mode", "off") == "manual"):
                answer += " Periksa sumber lewat Riset web di avatar atau /research di terminal."
            return answer, "web-evidence-needed"
        companion_enabled = getattr(self.settings, "companion_enabled", True)
        answer = self._identity_reply(prompt)
        if not answer and companion_enabled:
            answer = self._structured_recall(prompt) or (
                memory_recall_reply(prompt, self.memory, getattr(self.settings, "name", "Satou"))
                if (getattr(self.settings, "companion_memory", True)
                    and getattr(self.settings, "memory_response_mode", "direct") == "direct") else None
            ) or self._dialogue_recall(prompt)
        if answer:
            return answer, "companion-memory"
        if getattr(self.settings, "assistant_enabled", True):
            answer = arithmetic_reply(prompt)
            if answer:
                return answer, "arithmetic"
            answer = local_clock_reply(prompt)
            if answer:
                return answer, "system-clock"
            answer = local_time_math_reply(prompt)
            if answer:
                return answer, "local-time-math"
        if companion_enabled:
            answer = game_intro_reply(prompt)
            if answer:
                return answer, "game-intro"
        return None

    def _free_cloud_chat(self, messages):
        """Explicit, free-tier-gated Gemini; transient failures use local fallback."""
        import time
        from satou.core.cloud_policy import (
            validate_cloud_request, is_transient_cloud_error,
            cloud_backoff_seconds,
        )
        validate_cloud_request(self.settings)
        if time.monotonic() < getattr(self, "_cloud_retry_at", 0.0):
            print("[Satou] Gemini Free Tier masih cooldown; menggunakan Ollama lokal.")
            return None
        try:
            return self.cloud.chat(messages)
        except Exception as exc:
            if not is_transient_cloud_error(exc):
                raise
            self._cloud_retry_at = time.monotonic() + cloud_backoff_seconds(exc)
            print("[Satou] Gemini Free Tier tidak tersedia (kuota/jaringan/server); "
                  "menggunakan Ollama lokal. Tidak ada retry cloud otomatis.")
            return None

    def reply(self, text: str) -> tuple[str, str]:
        backend, prompt = route(text, self.settings.enable_cloud)
        runtime_backend = backend  # Preserve explicit !cloud/!fast routing on fallback.
        if not prompt:
            raise ValueError('Pesan kosong')
        if backend!="cloud" and prompt==text.strip():
            from satou.memory.capri_memory_recall_mi01 import recall_reply
            recalled=recall_reply(self,prompt)
            if recalled is not None:
                return recalled,"local-capri-memory"
        topic_eligible = backend == "chat" and prompt == text.strip()
        auto_memory_kwargs = (
            {"allow_auto": True}
            if (topic_eligible and getattr(
                self.settings, "memory_safe_auto_approve_enabled", False))
            else {}
        )
        private_turn = self._no_memory_requested(prompt)
        self._abort_conversational_on_override(text, prompt, backend)
        # Only ordinary local requests, never explicit !fast / !cloud overrides.
        # Deterministic tools avoid hallucinations from small local models.
        if backend != "cloud" and prompt == text.strip():
            control_reply = self._conversational_control(prompt, backend)
            if control_reply is not None:
                warning = self._finish_auto_memory()
                if warning:
                    control_reply += " " + warning
                self._save_conversational_reply(prompt, control_reply)
                return control_reply, "companion-dialogue"
            proactive = self._proactive_game_followup(prompt, backend)
            if proactive is not None:
                question, draft = proactive
                self._game_conversation.commit_question(draft)
                self._save_conversational_reply(prompt, question)
                return question, "companion-dialogue"
        if private_turn:
            # No live clarification intercepted this veto. Do not read old
            # memory as evidence or let Qwen assert that it saved anything.
            controller = getattr(self, "_game_conversation", None)
            if controller is not None:
                controller.clear()
            return self._private_turn_answer(
                prompt, backend, ordinary_turn=(prompt == text.strip()))
        if prompt == text.strip():
            direct = self._direct_reply(prompt)
            if direct is not None:
                answer, source = direct
                self._observe_direct_recall_shadow(prompt, backend, source)
                self.history += [
                    {'role': 'user', 'content': prompt},
                    {'role': 'assistant', 'content': answer},
                ]
                self.history = self.history[-24:]
                self._maybe_suggest_memory(prompt, backend=backend, **auto_memory_kwargs)
                self._persist_turn(prompt, answer, backend=backend,
                                   topic_eligible=topic_eligible)
                if self.settings.conversation_log and not self._no_memory_requested(prompt):
                    self.memory.log('user', prompt)
                    self.memory.log('assistant', answer)
                return answer, source
        # Never upload personal memory, knowledge snippets or prior dialogue.
        context, prior, dialogue_hint, scoped = self._model_turn_context(prompt, backend)
        initiative_plan = self._initiative_opportunity(
            prompt, backend, unmodified=prompt == text.strip())
        natural_hint = self._initiative_naturalness_hint(
            prompt, backend, initiative_plan, unmodified=prompt == text.strip())
        from satou.memory.dialogue_intent import compatible_initiative_guidance
        initiative_hint = compatible_initiative_guidance(prompt, initiative_plan)
        self._log_personality_route(prompt, runtime_backend)
        msgs = [{'role':'system','content':self._system_prompt(
            context, prompt=prompt, backend=runtime_backend
        ) + dialogue_hint + initiative_hint + natural_hint
        + self._social_context_hint(prior, prompt, runtime_backend)}]
        knowledge = self._knowledge_context(prompt) if backend != 'cloud' and not scoped else ''
        if knowledge:
            msgs.append({'role':'system','content':knowledge})
        msgs += self._social_model_history(prior, prompt, runtime_backend) + [{'role':'user','content':prompt}]
        used_local_fallback = False
        if backend == 'cloud':
            answer = self._free_cloud_chat(msgs)
            if answer is None:
                used_local_fallback = True
                backend = 'chat'
                local_context, prior, hint, fallback_scoped = self._model_turn_context(prompt, backend)
                msgs = [{'role':'system','content':self._system_prompt(
                    local_context, prompt=prompt, backend=runtime_backend
                ) + hint}]
                local_knowledge = '' if fallback_scoped else self._knowledge_context(prompt)
                if local_knowledge:
                    msgs.append({'role':'system','content':local_knowledge})
                msgs += prior + [{'role':'user','content':prompt}]
        if backend != 'cloud':
            model = self.settings.fast_model if backend == 'fast' else chat_model_for(self.settings)
            from satou.core.dual_model_chat_runtime_h39 import select_chat_backend
            selected = select_chat_backend(
                self, backend=backend, runtime_backend=runtime_backend,
                ordinary_turn=(prompt == text.strip()))
            client, model = selected if selected is not None else (self.local, model)
            answer = client.chat(
                model, msgs, num_ctx=self.settings.num_ctx,
                max_tokens=self.settings.max_tokens,
                keep_alive=self.settings.keep_alive,
                **self._local_sampling_kwargs(prompt, runtime_backend),
            )
            if self.settings.profile:
                stats = client.last_stats
                convert = lambda key: stats.get(key, 0) / 1_000_000_000
                print(f"[Profile] Ollama {model}: load={convert('load_duration'):.2f}s, prompt={convert('prompt_eval_duration'):.2f}s, generate={convert('eval_duration'):.2f}s, output={stats.get('eval_count',0)} tokens")
        proposal = (self._conversational_followup(prompt, answer, backend)
                    if prompt == text.strip() else None)
        if proposal:
            addition, draft = proposal
            answer = answer.rstrip() + " " + addition
            self._game_conversation.commit_question(draft)
        if backend != 'cloud' and not self._no_memory_requested(prompt):
            self._maybe_capture_fact(prompt)
        self._maybe_suggest_memory(prompt, backend=backend, **auto_memory_kwargs)
        self.history += [{'role':'user','content':prompt},{'role':'assistant','content':answer}]
        self.history = self.history[-24:]
        self._persist_turn(prompt, answer, backend=backend,
                           topic_eligible=topic_eligible)
        self._initiative_complete(prompt, backend, topic_eligible, initiative_plan)
        if self.settings.conversation_log and not self._no_memory_requested(prompt):
            self.memory.log('user', prompt)
            self.memory.log('assistant', answer)
        return answer, ('local-fallback' if used_local_fallback else backend)

    def reply_stream(self, text: str, cancel=None, *, voice_concise: bool = False):
        """Yield reply tokens. Store history only after successful completion.

        Text mode and existing full-response voice mode still call reply().
        A cancelled or failed Ollama stream never becomes an assistant turn.
        """
        import time

        backend, prompt = route(text, self.settings.enable_cloud)
        runtime_backend = backend  # A failed cloud request must not opt in.
        if not prompt:
            raise ValueError("Pesan kosong")
        topic_eligible = backend == "chat" and prompt == text.strip()
        auto_memory_kwargs = (
            {"allow_auto": True}
            if (topic_eligible and getattr(
                self.settings, "memory_safe_auto_approve_enabled", False))
            else {}
        )
        if cancel is not None and cancel.is_set():
            return
        if backend!="cloud" and prompt==text.strip():
            from satou.memory.capri_memory_recall_mi01 import recall_reply
            recalled=recall_reply(self,prompt)
            if recalled is not None:
                if cancel is None or not cancel.is_set():
                    yield recalled
                return
        private_turn = self._no_memory_requested(prompt)
        if cancel is not None and cancel.is_set():
            return
        self._abort_conversational_on_override(text, prompt, backend)

        if backend != "cloud" and prompt == text.strip():
            # A consumed clarification changes state to awaiting consent.
            # If its spoken response is cancelled or the generator is closed,
            # restore the previous clarification; no unasked consent prompt.
            from copy import copy
            controller = self._conversation_engine()
            old_pending = copy(controller.pending) if controller is not None else None
            control_reply = self._conversational_control(prompt, backend)
            if control_reply is not None:
                consumed = False
                try:
                    if cancel is not None and cancel.is_set():
                        return
                    yield control_reply
                    if cancel is not None and cancel.is_set():
                        return
                    warning = self._finish_auto_memory()
                    if warning:
                        yield " " + warning
                        if cancel is not None and cancel.is_set():
                            return
                        control_reply += " " + warning
                    self._save_conversational_reply(prompt, control_reply)
                    consumed = True
                finally:
                    if (not consumed and old_pending is not None
                            and old_pending.stage == "clarify"
                            and controller is not None
                            and controller.pending is not None
                            and controller.pending.stage in {"consent", "auto_ready"}):
                        controller.pending = old_pending
                return

            proactive = self._proactive_game_followup(prompt, backend)
            if proactive is not None:
                question, draft = proactive
                if cancel is not None and cancel.is_set():
                    return
                yield question
                if cancel is not None and cancel.is_set():
                    return
                self._game_conversation.commit_question(draft)
                self._save_conversational_reply(prompt, question)
                return

        if private_turn:
            controller = getattr(self, "_game_conversation", None)
            if controller is not None:
                controller.clear()
            answer, _ = self._private_turn_answer(
                prompt, backend, stream=True, cancel=cancel,
                voice_concise=voice_concise,
                ordinary_turn=(prompt == text.strip()),
            )
            if answer is not None and not (cancel is not None and cancel.is_set()):
                yield answer
            # No history, topic counters, suggestions or persistent logs.
            return

        started = time.perf_counter()
        if prompt == text.strip():
            direct = self._direct_reply(prompt)
            if direct is not None:
                quick_answer, direct_source = direct
                if cancel is not None and cancel.is_set():
                    return
                yield quick_answer
                if cancel is not None and cancel.is_set():
                    return
                self._observe_direct_recall_shadow(prompt, backend, direct_source)
                # Preserve the pre-D2D1 call shape when tracking is disabled.
                # This matters to existing voice integrations and their mocks.
                if (topic_eligible and getattr(self.settings,
                                               "topic_tracking_enabled", False)):
                    self._save_stream_turn(prompt, quick_answer, backend=backend,
                                           topic_eligible=True, **auto_memory_kwargs)
                else:
                    self._save_stream_turn(prompt, quick_answer, backend=backend, **auto_memory_kwargs)
                return

        from satou.voice.response_budget import (
            CONCISE_VOICE_RULE, VOICE_NATURALNESS_RULE, is_explicit_detailed_request,
        )
        concise_budget = voice_concise and not is_explicit_detailed_request(prompt)
        context, prior, dialogue_hint, scoped = self._model_turn_context(prompt, backend)
        initiative_plan = self._initiative_opportunity(
            prompt, backend, unmodified=prompt == text.strip())
        natural_hint = self._initiative_naturalness_hint(
            prompt, backend, initiative_plan, unmodified=prompt == text.strip())
        from satou.memory.dialogue_intent import compatible_initiative_guidance
        initiative_hint = compatible_initiative_guidance(prompt, initiative_plan)
        self._log_personality_route(prompt, runtime_backend)
        msgs = [
            {'role': 'system', 'content': self._system_prompt(
                context, prompt=prompt, backend=runtime_backend
            ) + dialogue_hint + initiative_hint + natural_hint
              + self._social_context_hint(prior, prompt, runtime_backend)},
            {'role': 'system', 'content': VOICE_NATURALNESS_RULE},
        ]
        if getattr(self.settings, "character_id", "") in {"satou", "capri"}:
            msgs.append({"role": "system", "content":
                "Untuk audio yang responsif, awali jawaban dengan satu kalimat inti yang pendek dan lengkap. "
                "Lanjutkan detail dalam kalimat berikutnya. Jangan menambahkan sapaan atau filler hanya untuk mempercepat audio. "
                "Tetap ikuti format, jumlah butir, dan panjang yang diminta pengguna; jangan memecah kutipan persis."})
        from satou.voice.response_budget import voice_sleep_guidance
        sleep_hint = voice_sleep_guidance(prompt)
        if sleep_hint:
            msgs.append({'role': 'system', 'content': sleep_hint})
        if voice_concise:
            from satou.voice.response_budget import voice_list_guidance
            msgs.append({'role': 'system', 'content': CONCISE_VOICE_RULE})
            list_hint = voice_list_guidance(prompt)
            if list_hint:
                msgs.append({'role': 'system', 'content': list_hint})
        # S8.3-G: prevent needlessly verbose ID/EN voice replies from
        # exhausting the token budget; explicit detailed requests are exempt.
        from satou.voice.response_budget import voice_bilingual_guidance
        bilingual_hint = voice_bilingual_guidance(prompt)
        if bilingual_hint:
            msgs.append({'role': 'system', 'content': bilingual_hint})
        knowledge = self._knowledge_context(prompt) if backend != 'cloud' and not scoped else ''
        if knowledge:
            msgs.append({'role': 'system', 'content': knowledge})
        msgs += self._social_model_history(prior, prompt, runtime_backend) + [{'role': 'user', 'content': prompt}]

        if backend == "cloud":
            answer = self._free_cloud_chat(msgs)
            if cancel is not None and cancel.is_set():
                return
            if answer is None:
                # Rebuild full LOCAL context only after the cloud call fails.
                backend = "chat"
                local_context, prior, hint, fallback_scoped = self._model_turn_context(prompt, backend)
                msgs[0] = {'role': 'system', 'content':
                           self._system_prompt(
                               local_context, prompt=prompt, backend=runtime_backend
                           ) + hint}
                local_knowledge = '' if fallback_scoped else self._knowledge_context(prompt)
                if local_knowledge:
                    msgs.insert(-1, {'role': 'system', 'content': local_knowledge})
                msgs[-1:-1] = self._social_model_history(prior, prompt, runtime_backend)
            else:
                yield answer
        if backend != "cloud":
            model = self.settings.fast_model if backend == "fast" else chat_model_for(self.settings)
            from satou.core.dual_model_chat_runtime_h39 import select_chat_backend
            selected = select_chat_backend(
                self, backend=backend, runtime_backend=runtime_backend,
                ordinary_turn=(prompt == text.strip()))
            client, model = selected if selected is not None else (self.local, model)
            chunks = []
            first_token = True
            from satou.voice.response_budget import voice_budget
            iterator = client.chat_stream(
                model, msgs, num_ctx=self.settings.num_ctx,
                max_tokens=(
                    voice_budget(
                        getattr(self.settings, "voice_max_tokens", self.settings.max_tokens),
                        getattr(self.settings, "voice_concise_max_tokens", 160),
                        enabled=concise_budget,
                    )
                ),
                keep_alive=self.settings.keep_alive, cancel=cancel,
                **self._local_sampling_kwargs(prompt, runtime_backend),
            )
            try:
                for part in iterator:
                    if cancel is not None and cancel.is_set():
                        return
                    if first_token:
                        first_token = False
                        if self.settings.profile:
                            print(f"[Profile] Ollama first token: {time.perf_counter()-started:.2f}s")
                    chunks.append(part)
                    yield part
            finally:
                close = getattr(iterator, "close", None)
                if close is not None:
                    close()
            answer = "".join(chunks)
            if self.settings.profile and not (cancel is not None and cancel.is_set()):
                stats = getattr(client, 'last_stats', {})
                print(f"[Profile] Ollama streaming complete: "
                      f"{time.perf_counter()-started:.2f}s, "
                      f"output={stats.get('eval_count', 0)} tokens")

        if cancel is not None and cancel.is_set():
            return
        if not answer.strip():
            raise ProviderError("Respons streaming kosong")
        proposal = (self._conversational_followup(prompt, answer, backend)
                    if prompt == text.strip() else None)
        if proposal:
            addition, draft = proposal
            chunk = " " + addition
            yield chunk
            if cancel is not None and cancel.is_set():
                return
            answer += chunk
            self._game_conversation.commit_question(draft)
        if backend == 'cloud':
            self._save_stream_turn(prompt, answer, backend='cloud')
        elif topic_eligible and getattr(self.settings, "topic_tracking_enabled", False):
            self._save_stream_turn(prompt, answer, topic_eligible=True, **auto_memory_kwargs)
        else:
            # Existing call contract for opt-out/default voice behavior.
            self._save_stream_turn(prompt, answer, **auto_memory_kwargs)
        self._initiative_complete(prompt, backend, topic_eligible, initiative_plan)

    def reply_with_web(self, question: str, results, *, cancel=None) -> str:
        """Qwen summarizes consented search snippets; never stores snippets as facts.

        The caller obtains explicit network permission before searching.
        Only the user's original question enters conversation history.
        """
        if not getattr(self.settings, "assistant_enabled", True):
            raise ValueError("Mode Assistant nonaktif.")
        from datetime import datetime
        from satou.tools.web_search import build_web_context
        from satou.tools.web_grounding import guard_research_answer
        from satou.tools.web_schedule import banner_schedule_reply
        question = question.strip()
        if not question or not results:
            raise ValueError("Pertanyaan dan hasil pencarian diperlukan")
        web_evidence = build_web_context(results)
        context = (self._memory_context(question)
                   if getattr(self.settings, "companion_enabled", True) else [])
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
            {"role": "system", "content": self._system_prompt(context)},
            {"role": "system", "content": research_rule},
            {"role": "system", "content": web_evidence},
        ] + user_context + [{"role": "user", "content": question}]
        # For event schedule questions with structured dates in source
        # snippets, avoid asking a small LLM to mix unrelated date ranges
        # and character rosters. All non-schedule questions retain Qwen.
        answer = banner_schedule_reply(question, results)
        if answer is None:
            answer = self.local.chat(
                chat_model_for(self.settings), messages, num_ctx=self.settings.num_ctx,
                max_tokens=max(256, self.settings.max_tokens),
                keep_alive=self.settings.keep_alive,
            )
            answer = guard_research_answer(question, results, answer)
            from satou.tools.web_validation import validate_web_answer
            answer = validate_web_answer(answer, results)
        if cancel is not None and cancel.is_set():
            return ""
        self.history += [
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer},
        ]
        self.history = self.history[-24:]
        if self.settings.conversation_log and not self._no_memory_requested(question):
            self.memory.log("user", question)
            self.memory.log("assistant", answer)
        return answer

    def _knowledge_context(self, prompt: str) -> str:
        """Retrieve bounded local web evidence, never from a network API.

        Off by default. This is untrusted source data, not a personal fact,
        and expired evidence is explicitly labelled as requiring recheck.
        """
        if not (getattr(self.settings, "assistant_enabled", True)
                and getattr(self.settings, "knowledge_enabled", False)
                and getattr(self.settings, "knowledge_context_enabled", False)):
            return ""
        directory = getattr(self.settings, "data_dir", None)
        if directory is None:
            return ""
        import sqlite3
        from satou.providers.ollama import ProviderError
        from satou.tools.knowledge_manager import knowledge_context
        try:
            # Local Ollama embeddings only, never cloud or web APIs.
            return knowledge_context(self.settings, prompt, self.local)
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
        if getattr(self.settings, "character_id", ""):
            facts = [fact for fact in facts if not fact.startswith("assistant.name:")]
        context += facts
        return context

    def _maybe_capture_fact(self, prompt: str) -> None:
        """Opt-in, conservative capture after a fully successful AI reply only."""
        if (not getattr(self.settings, "companion_enabled", True)
                or not getattr(self.settings, "companion_auto_capture", False)
                or self._no_memory_requested(prompt)):
            return
        fact = extract_fact(prompt)
        if (fact is not None and not (getattr(self.settings, "character_id", "")
                and fact.owner == "assistant" and fact.key == "name")):
            self.memory.remember_fact(fact.owner, fact.key, fact.value)

    def _save_stream_turn(self, prompt: str, answer: str, *, backend='local',
                          topic_eligible=False, allow_auto=False) -> None:
        if backend != 'cloud' and not self._no_memory_requested(prompt):
            self._maybe_capture_fact(prompt)
        if allow_auto:
            self._maybe_suggest_memory(prompt, backend=backend, allow_auto=True)
        else:
            self._maybe_suggest_memory(prompt, backend=backend)
        if not self._no_memory_requested(prompt):
            self.history += [
                {'role': 'user', 'content': prompt},
                {'role': 'assistant', 'content': answer}
            ]
            self.history = self.history[-24:]
        self._persist_turn(prompt, answer, backend=backend,
                           topic_eligible=topic_eligible)
        if self.settings.conversation_log and not self._no_memory_requested(prompt):
            self.memory.log('user', prompt)
            self.memory.log('assistant', answer)
