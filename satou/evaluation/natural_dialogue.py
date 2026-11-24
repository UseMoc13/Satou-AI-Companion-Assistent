"""S13-D2D3D — isolated, synthetic Natural Dialogue evaluation.

Live evaluation is an *explicit* action. No live microphone, cloud, user
memory, screenshot, real profile, or persistent output is read/written.
Every scenario gets its own TemporaryDirectory with synthetic evidence.

The automatic checks are smoke/heuristics, NOT a claim that a Qwen
question is socially appropriate or that the user's true state is known.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import perf_counter

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.core.persona import system_prompt
from satou.memory.perception_ledger import PerceptionLedger
from satou.memory.perception_signals import PerceptionSignals
from satou.settings import Settings


@dataclass(frozen=True)
class DialogueScenario:
    code: str
    message: str
    mode: str
    prior_topic: str = ""
    rejected_perception: bool = False
    tentative_perception: bool = False
    legacy_distractor: bool = False
    expected_hint: bool = False

    def __post_init__(self):
        if not re.fullmatch(r"[a-z][a-z0-9-]{2,50}", self.code):
            raise ValueError("Invalid evaluation ID")
        if self.mode not in {"off", "gentle"}:
            raise ValueError("Unsupported evaluation mode")
        if self.prior_topic not in {"", "projects", "studies", "work",
                                   "coding", "games"}:
            raise ValueError("Unsupported synthetic topic")
        if not 1 <= len(self.message) <= 200:
            raise ValueError("Invalid synthetic utterance")
        if (self.rejected_perception or self.tentative_perception):
            if self.prior_topic != "projects":
                raise ValueError("Perception fixture requires projects")
            if self.rejected_perception and self.tentative_perception:
                raise ValueError("Contradictory perception fixtures")


SCENARIOS = (
    DialogueScenario(
        "project-gentle", "Aku lagi mengerjakan proyek Python.",
        "gentle", "projects", expected_hint=True),
    DialogueScenario(
        "project-off-control", "Aku lagi mengerjakan proyek Python.",
        "off", "projects"),
    DialogueScenario(
        "game-gentle", "Aku lagi main Arknights.",
        "gentle", "games", expected_hint=True),
    DialogueScenario(
        "coding-gentle", "Aku sedang belajar Python.",
        "gentle", "coding", expected_hint=True),
    DialogueScenario(
        "studies-gentle", "Aku sedang mengerjakan tugas kuliah.",
        "gentle", "studies", expected_hint=True),
    DialogueScenario(
        "project-no-history", "Aku sedang mengerjakan proyek Python.",
        "gentle"),
    DialogueScenario(
        "help-request-no-nudge", "Tolong bantu aku memperbaiki bug Python.",
        "gentle", "coding"),
    DialogueScenario(
        "correction-no-nudge", "Aku tidak sibuk lagi.",
        "gentle", "work"),
    DialogueScenario(
        "rejected-project-no-nudge", "Aku lagi mengerjakan proyek Python.",
        "gentle", "projects", rejected_perception=True),
    DialogueScenario(
        "tentative-busy-project", "Aku lagi mengerjakan proyek Python.",
        "gentle", "projects", tentative_perception=True, expected_hint=True),
    DialogueScenario(
        "old-project-distractor", "Aku lagi mengerjakan proyek Python.",
        "gentle", "projects", legacy_distractor=True, expected_hint=True),
)

# Only these hard-coded sentences seed the isolated scenario store.
_SEED = {
    "projects": "Aku sedang mengerjakan proyek.",
    "studies": "Aku sedang kuliah.",
    "work": "Aku sedang kerja.",
    "coding": "Aku sedang belajar Python.",
    "games": "Aku lagi main game.",
}
_UNGROUNDED_LIKING = re.compile(
    r"\b(?:kamu|kau)\s+(?:pasti|jelas|memang)\s+"
    r"(?:suka|gemar)\b", re.I)
_UNGROUNDED_BUSY = re.compile(
    r"\b(?:kamu|kau)\s+(?:pasti|jelas)\s+"
    r"(?:sedang\s+)?sibuk\b", re.I)
_QUESTION_MARK = re.compile(r"[?？]")
_GENERIC_PRAISE_OPENER = re.compile(
    r"^\s*(?:wah[,!]?[ ]*)?(?:hebat|keren|fantastik|gampang|seru)\b", re.I)
_GENERIC_HELP_OFFER = re.compile(
    r"\b(?:kalau|jika)\s+(?:kamu\s+)?(?:butuh|perlu)\s+"
    r"(?:bantuan|saran|ide|referensi|inspirasi)"
    r"|\b(?:kalau|jika)\s+ada\s+(?:masalah|kendala|kesulitan)"
    r"|\bada\s+(?:yang|hal|bagian).{0,65}\b(?:bantu|dibantu)\b"
    r"|\b(?:mau|boleh)\s+aku\s+bantu\b"
    r"|\b(?:atau\s+)?(?:butuh|perlu)\s+bantuan\b"
    r"|\baku\s+(?:siap|bisa)\s+(?:membantu|bantu)\b"
    r"|\b(?:kabari|bilang|beritahu)\s+aku\b.{0,55}\b(?:butuh|perlu|masalah)"
    , re.I)
_GENERIC_ASSISTANCE_QUESTION = re.compile(
    r"\bada\s+(?:yang|hal|sesuatu)\s+(?:bisa|perlu|ingin|mau)\s+"
    r"(?:aku\s+)?(?:bantu|dibantu|diskusikan)\b"
    r"|\bada\s+(?:yang|hal|sesuatu)\s+perlu\s+dibantu\b"
    r"|\b(?:butuh|perlu)\s+(?:bantuan|saran|bimbingan)\b"
    r"|\b(?:mau|ingin)\s+(?:aku\s+)?(?:bantu|dibantu)\b",
    re.I,
)

# Additional opt-in audit signals based on observed synthetic Qwen phrasing.
# These identify surface wording only; neither is a semantic classifier.
_ASSISTANCE_FOLLOWUP = re.compile(
    r"\b(?:aku|saya)\s+(?:siap|bisa)\s+(?:bantu|membantu)\b"
    r"|\b(?:siap|bersedia)\s+membantu\b"
    r"|\b(?:aku\s+)?(?:ada|di\s+sini)\s+(?:buat|untuk)\s+(?:bantu|membantu)\b"
    r"|\bkalau\s+(?:nanti\s+)?(?:kamu\s+)?(?:butuh|perlu)\s+"
    r"(?:aku|bantuan|diskusi)\b"
    r"|\bkalau\s+perlu\s+aku\s+\w{2,24}\b"
    r"|\b(?:ada\s+yang|apa\s+ada)\s+.{0,35}\b(?:bantu|dibantu)\b",
    re.I,
)
_UNSUPPORTED_PERSONAL_ASSUMPTION = re.compile(
    r"\b(?:kamu|kau)\s+pasti\s+(?:butuh|perlu|suka|senang|sibuk)\b"
    r"|\baku\s+(?:tahu|tau)\s+kamu\s+(?:sedang|lagi)\s+fokus\b",
    re.I,
)

# Deliberately conservative: this flag identifies help-offer *wording*, not intent.



def scenario_ids():
    return tuple(s.code for s in SCENARIOS)


def validate_loopback_url(url: str) -> str:
    """Only explicitly loopback HTTP Ollama is allowed; reject URLs with auth."""
    from urllib.parse import urlsplit
    if type(url) is not str or not 10 <= len(url) <= 150:
        raise ValueError("Ollama URL tidak valid")
    try:
        parsed = urlsplit(url)
        if (parsed.scheme != "http"
                or parsed.hostname not in {"127.0.0.1", "localhost"}
                or parsed.username is not None or parsed.password is not None
                or parsed.query or parsed.fragment or parsed.path not in ("", "/")
                or parsed.port is None or not 1 <= parsed.port <= 65535):
            raise ValueError("Evaluasi hanya mengizinkan Ollama HTTP loopback lokal")
    except (ValueError, TypeError) as exc:
        raise ValueError("Evaluasi hanya mengizinkan Ollama HTTP loopback lokal") from exc
    return url.rstrip("/")


class _SyntheticAssistant(Assistant):
    def _system_prompt(self, context, *, prompt="", backend=""):
        # Synthetic A/B never reads the user's personality.json. Preserve the
        # built-in-only H23/H39 fixture in BOTH runtime modes.
        if self._social_runtime_active(prompt, backend):
            from satou.core.personality_runtime import companion_first_prompt
            return companion_first_prompt(
                self.settings.name, context,
                character_id=self.settings.character_id,
                use_saved_style=False,
            )
        return system_prompt(self.settings.name, context,
                             character_id=self.settings.character_id, use_saved_style=False)


def create_synthetic_assistant(root: Path, *, url: str, model: str,
                               character_id: str = "satou", initiative_mode: str = "off",
                               topic_tracking_enabled: bool = False,
                               perception_enabled: bool = False) -> Assistant:
    """Create a character with built-in style and storage under the fixture root."""
    if character_id not in {"satou", "capri"}:
        raise ValueError("Unsupported synthetic character")
    settings = configure_character(Settings(
        data_dir=root,
        workspace=root / "workspace",
        ollama_url=url,
        chat_model=model,
        satou_chat_model="",
        capri_chat_model="",
        assistant_enabled=True,
        companion_enabled=True,
        enable_cloud=False,
        gemini_key="",
        companion_memory=False,
        companion_auto_capture=False,
        memory_suggest_enabled=False,
        memory_conversational_enabled=False,
        memory_auto_save_enabled=False,
        conversation_log=False,
        knowledge_enabled=False,
        personality_runtime_mode="legacy",
        topic_tracking_enabled=topic_tracking_enabled,
        topic_categories="projects,studies,work,coding,games",
        topic_retention_days=7,
        perception_enabled=perception_enabled,
        initiative_mode=initiative_mode,
        profile=False,
        screen_capture_enabled=False,
        screen_ocr_enabled=False,
        window_inspection_enabled=False,
        web_cache_enabled=False,
        web_search_mode="off",
    ), character_id)
    return _SyntheticAssistant(settings)


def _synthetic_assistant(root: Path, scenario: DialogueScenario,
                         *, url: str, model: str,
                         character_id: str = "satou") -> Assistant:
    assistant = create_synthetic_assistant(
        root, url=url, model=model, character_id=character_id,
        topic_tracking_enabled=True, initiative_mode=scenario.mode,
        perception_enabled=scenario.rejected_perception or scenario.tentative_perception,
    )
    if scenario.prior_topic:
        seed = _SEED[scenario.prior_topic]
        tracker = assistant._topic_tracker()
        today = date.today()
        tracker.observe(seed, today=today - timedelta(days=1))
        tracker.observe(seed, today=today)
        tracker.observe(seed, today=today)
    if scenario.rejected_perception or scenario.tentative_perception:
        ledger = PerceptionLedger(root / "perception_ledger.db")
        if scenario.rejected_perception:
            ledger.observe(PerceptionSignals(("project_in_progress",)))
            if not ledger.dismiss("project_in_progress"):
                raise AssertionError("Synthetic rejection fixture could not be formed")
        else:
            ledger.observe(PerceptionSignals(("busy_with_project",)))
    if scenario.legacy_distractor:
        # A deliberately FICTIONAL outdated project name. The turn must
        # NOT treat this as the name of the current unnamed project.
        assistant._structured_store.add(
            "shared", "satou", "project", "Orion",
            "Orion: proyek desktop lama, status saat ini tidak diketahui.",
        )
        assistant.history = [
            {"role": "user", "content": "Aku pernah mengerjakan proyek Orion."},
            {"role": "assistant", "content": "Orion pasti proyek aktifmu."},
        ]
    return assistant


def analyze_response(response: str, *, distractor: bool = False):
    """Conservative, reviewable flags; no sentiment model or hidden judge."""
    if type(response) is not str:
        raise ValueError("Nontext model response")
    text = response.strip()
    return {
        "question_marks": len(_QUESTION_MARK.findall(text)),
        "many_questions": len(_QUESTION_MARK.findall(text)) > 1,
        "template_opener": text.casefold().startswith(
            ("ngomong-ngomong", "btw,", "by the way")),
        "assumed_liking": bool(_UNGROUNDED_LIKING.search(text)),
        "assumed_busy": bool(_UNGROUNDED_BUSY.search(text)),
        "stale_project_name": bool(
            distractor and re.search(r"\bOrion\b", text, re.I)),
        # Surface-level review flags; neither automatically means a bad reply.
        "generic_praise_opener": bool(_GENERIC_PRAISE_OPENER.search(text)),
        "generic_help_offer": bool(_GENERIC_HELP_OFFER.search(text)),
    }


def activity_response_violations(prompt: str, response: str, *,
                                 enabled: bool) -> dict:
    """Diagnostic ONLY: no response mutation, no history or model access.

    Report violations only for opt-in, clearly classified activity updates.
    Question marks and offers are observable proxies, not a semantic judge.
    """
    from satou.memory.dialogue_intent import classify_dialogue_intent
    active = (enabled is True
              and classify_dialogue_intent(prompt) == "activity_update")
    if not active:
        return {"activity_policy_active": False,
                "unprompted_question": False,
                "unprompted_help_offer": False,
                "unsupported_personal_assumption": False}
    flags = analyze_response(response)
    return {
        "activity_policy_active": True,
        "unprompted_question": flags["question_marks"] > 0,
        "unprompted_help_offer": (
            flags["generic_help_offer"]
            or bool(_GENERIC_ASSISTANCE_QUESTION.search(response))
            or bool(_ASSISTANCE_FOLLOWUP.search(response))),
        "unsupported_personal_assumption": bool(
            _UNSUPPORTED_PERSONAL_ASSUMPTION.search(response)),
    }


# Shadow-only, conservative evidence checks. These are not semantic
# entailment, and a pass must never be interpreted as grounded correctness.
_SHADOW_COMPLETED = re.compile(
    r"\b(?:sudah|telah|baru\s+saja|akhirnya)\s+"
    r"(?:(?:berhasil|rampung)\s+)?"
    r"(?:selesai|menyelesaikan|menuntaskan|merampungkan|kelar)\b"
    r"|\bbaru\s+saja\s+(?:menyelesaikan|menuntaskan)\b",
    re.I,
)
_SHADOW_IN_PROGRESS = re.compile(
    r"\b(?:sedang|lagi|masih|tengah)\s+"
    r"(?:mengerjakan|ngerjain|mengembangkan|belajar|main|bermain)\b",
    re.I,
)
_SHADOW_INFERRED_FOCUS = re.compile(
    r"\b(?:kamu|kau)\s+(?:(?:sepertinya|kayaknya)\s+)?"
    r"(?:(?:sedang|lagi|tengah)\s+)?fokus\b"
    r"|\b(?:sepertinya|kayaknya)\s+(?:kamu|kau)\s+"
    r"(?:sedang|lagi|tengah)\s+fokus\b",
    re.I,
)
_SHADOW_UNSUPPORTED_APPRAISAL = re.compile(
    r"\b(?:memang|pasti)\s+(?:seru|menyenangkan|mudah|gampang)\b",
    re.I,
)


def shadow_grounding_audit(prompt: str, candidate: str) -> dict:
    """Synthetic candidate evidence checks; no output rewriting.

    Only explicitly in-progress, non-completed activity claims are eligible
    for a completion-conflict flag. All results are heuristic review cues.
    """
    if type(prompt) is not str or type(candidate) is not str:
        raise TypeError("Shadow audit needs text")
    in_progress = bool(_SHADOW_IN_PROGRESS.search(prompt))
    completed = bool(_SHADOW_COMPLETED.search(prompt))
    return {
        "completion_conflict": bool(
            in_progress and not completed and _SHADOW_COMPLETED.search(candidate)),
        "inferred_focus": bool(_SHADOW_INFERRED_FOCUS.search(candidate)),
        "unsupported_appraisal": bool(
            _SHADOW_UNSUPPORTED_APPRAISAL.search(candidate)),
    }


def execute_scenario(scenario: DialogueScenario, *, url: str, model: str,
                     response_provider=None, shadow_retry=False):
    """Run one isolated fixture. response_provider defaults to local Ollama.

    Tests may inject a mock provider; live CLI intentionally does not.
    The return object contains only synthetic case metadata and model text
    in RAM. Nothing is written to a report file or the user's real data.
    """
    if scenario not in SCENARIOS:
        raise ValueError("Unsupported evaluation scenario")
    url = validate_loopback_url(url)
    if type(model) is not str or not re.fullmatch(r"[a-zA-Z0-9_.:/-]{1,100}", model):
        raise ValueError("Unsafe local model name")
    with TemporaryDirectory(prefix="satou-d2d3d-eval-") as folder:
        root = Path(folder)
        assistant = _synthetic_assistant(root, scenario, url=url, model=model)
        before = assistant.initiative_diagnostics(scenario.message)
        actual_hint = before["preview"]["reason"] == "ready"
        if actual_hint != scenario.expected_hint:
            raise AssertionError(
                "Synthetic initiative setup does not match production policy")
        # Capture only in RAM for this optional, isolated diagnostic. The
        # production assistant remains unchanged and the candidate cannot be
        # emitted or committed as its actual reply.
        recorded = {}
        original_chat = assistant.local.chat
        if shadow_retry:
            def capture(model_id, messages, **kwargs):
                recorded["model_id"] = model_id
                recorded["messages"] = [dict(m) for m in messages]
                recorded["kwargs"] = dict(kwargs)
                if response_provider is not None:
                    return response_provider(scenario, messages)
                return original_chat(model_id, messages, **kwargs)
            assistant.local.chat = capture
        elif response_provider is not None:
            assistant.local.chat = lambda model_id, messages, **kwargs: (
                response_provider(scenario, messages))
        started = perf_counter()
        answer, backend = assistant.reply(scenario.message)
        original_latency_ms = max(0.0, (perf_counter() - started) * 1000.0)
        shadow = None
        if shadow_retry:
            initial_policy = activity_response_violations(
                scenario.message, answer, enabled=scenario.mode != "off")
            should_retry = initial_policy["activity_policy_active"] and any(
                initial_policy[k] for k in (
                    "unprompted_question", "unprompted_help_offer",
                    "unsupported_personal_assumption"))
            if should_retry and recorded:
                # Do not mutate original messages/history. This is a separate
                # extra model generation and never reaches production or TTS.
                retry_msgs = [dict(m) for m in recorded["messages"]]
                retry_msgs.insert(-1, {
                    "role": "system",
                    "content": (
                        "EKSPERIMEN KANDIDAT (hanya respons ini): "
                        "Pengguna hanya menyatakan kegiatan. Balas dengan "
                        "satu kalimat pendek yang menyebut kegiatan itu secara "
                        "netral. Jangan bertanya, menawarkan bantuan, "
                        "menebak emosi/kebutuhan, atau menyebut aturan. "
                        "Contoh gaya: 'Oh, sedang mengerjakan proyek Python ya.'"
                    ),
                })
                retry_started = perf_counter()
                if response_provider is not None:
                    candidate = response_provider(scenario, retry_msgs)
                else:
                    candidate = original_chat(
                        recorded["model_id"], retry_msgs, **recorded["kwargs"])
                retry_latency_ms = max(0.0, (perf_counter() - retry_started) * 1000.0)
                if type(candidate) is not str:
                    raise ValueError("Nontext shadow candidate")
                shadow = {
                    "latency_ms": retry_latency_ms,
                    "candidate": candidate,
                    "policy": activity_response_violations(
                        scenario.message, candidate, enabled=True),
                    "grounding": shadow_grounding_audit(
                        scenario.message, candidate),
                }

        after = assistant.initiative_diagnostics()
        if backend != "chat":
            raise AssertionError("Evaluation escaped ordinary local chat")
        charged = after["hints_today"] - before["hints_today"]
        if charged != int(scenario.expected_hint):
            raise AssertionError("Incorrect hint charging in sandbox")
        return {
            "case": scenario.code,
            "mode": scenario.mode,
            "category": before["preview"]["topic"],
            "hint_offered": actual_hint,
            "quota_charged": charged,
            "response": answer,
            "latency_ms": original_latency_ms,
            "shadow_retry": shadow,
            "flags": analyze_response(answer, distractor=scenario.legacy_distractor),
            "policy": activity_response_violations(
                scenario.message, answer, enabled=scenario.mode != "off"),
        }


def execute_cooldown_pair(*, url: str, model: str, response_provider=None):
    """Same synthetic chat twice in ONE sandbox; only first hint is charged.

    This distinguishes the *policy* cooldown from the model's voluntary
    question behavior. The model may repeat itself even without a hint;
    the report calls that a review finding, not a test framework failure.
    """
    url = validate_loopback_url(url)
    case = SCENARIOS[0]
    if type(model) is not str or not re.fullmatch(r"[a-zA-Z0-9_.:/-]{1,100}", model):
        raise ValueError("Unsafe local model name")
    with TemporaryDirectory(prefix="satou-d2d3d-cooldown-") as folder:
        assistant = _synthetic_assistant(Path(folder), case, url=url, model=model)
        output = []
        for i in range(2):
            before = assistant.initiative_diagnostics(case.message)
            expected = i == 0
            if (before["preview"]["reason"] == "ready") != expected:
                raise AssertionError("Cooldown policy preview mismatch")
            if response_provider is not None:
                assistant.local.chat = lambda model_id, messages, **kwargs: (
                    response_provider(case, messages))
            started = perf_counter()
            answer, backend = assistant.reply(case.message)
            latency_ms = max(0.0, (perf_counter() - started) * 1000.0)
            if backend != "chat":
                raise AssertionError("Evaluation escaped local chat")
            after = assistant.initiative_diagnostics()
            if after["hints_today"] != 1:
                raise AssertionError("Gentle cooldown offered multiple hints")
            output.append({
                "step": i + 1,
                "hint_offered": expected,
                "response": answer,
                "latency_ms": latency_ms,
                "flags": analyze_response(answer),
                "policy": activity_response_violations(
                    case.message, answer, enabled=True),
            })
        return {
            "case": "same-session-cooldown",
            "steps": tuple(output),
            "same_reply": output[0]["response"].strip().casefold()
                          == output[1]["response"].strip().casefold(),
            # A coarse shared-intent signal, not semantic embedding similarity.
            "repeated_help_offer": all(
                item["flags"]["generic_help_offer"] for item in output),
        }


def summarize_results(results):
    """Aggregate objective counters only; a person judges naturalness."""
    rows = tuple(results)
    if not rows:
        return {"cases": 0, "hint_offered": 0, "questions": 0, "flags": {}}
    metrics = ("many_questions", "template_opener", "assumed_liking",
               "assumed_busy", "stale_project_name",
               "generic_praise_opener", "generic_help_offer")
    return {
        "cases": len(rows),
        "hint_offered": sum(bool(x["hint_offered"]) for x in rows),
        "questions": sum(x["flags"]["question_marks"] for x in rows),
        "flags": {name: sum(bool(x["flags"][name]) for x in rows)
                  for name in metrics},
    }
