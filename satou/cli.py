"""Single entry point; tools only execute on explicit slash commands."""
import argparse
import sqlite3
from satou.core.assistant import Assistant
from satou.core.task_context import TaskContextError
from satou.core.model_policy import ModelRegistry, StickyModelRouter, ModelPolicyError
from satou.core.router import route
from satou.core.resource_profiles import (
    ResourceProfileManager, ResourceProfileError,
)
from satou.core.embedding_diagnostics import EmbeddingDiagnostics
from satou.providers.ollama import ProviderError
from satou.settings import Settings
from satou.tools.pc import open_app, open_website, read_text
from satou.tools.registry import SafeToolRegistry, parse_explicit_tool_command
from satou.tools.planner import propose_tool
from satou.memory.extraction import extract_fact
from satou.tools.web_search import search_web, validate_query, SearchError
from satou.tools.web_grounding import should_offer_web_search
from satou.tools.web_router import needs_web_search
from satou.tools.web_manager import search_with_consent, usage_report, cache_report
from satou.tools.web_context import resolve_search_context
from satou.tools.research_manager import (
    quality_scan, quality_audit, research_status, research_list,
    research_plan, research_enqueue, research_local, research_cancel,
    research_source_audit, research_evidence_audit, research_assessment,
    research_timeline, research_next_steps, research_report,
)
from satou.tools.research_runner import run_research_job
from satou.tools.research_export_manager import research_export
from satou.tools.research_snapshot_manager import snapshot_list, snapshot_compare
from satou.research.conversational_advisor import parse_research_advisor_intent
from satou.tools.dependency_review_manager import (dependency_review_stats, dependency_review_list, dependency_review_show, dependency_review_write)
from satou.tools.evidence_ledger_manager import (
    evidence_ledger_status, evidence_ledger_inspect,
    evidence_ledger_history, evidence_ledger_review,
)
from satou.research.grounded_answer_contract import (
    grounded_status, grounded_answer,
)
from satou.research.grounded_evidence_presentation import (
    presentation_status, grounded_presentation,
)
from satou.tools.provenance_manager import (provenance_stats, provenance_list, provenance_show, provenance_history, provenance_annotate, provenance_clusters)
from satou.tools.knowledge_manager import knowledge_stats, knowledge_search, knowledge_index, maybe_store_web_sources, knowledge_claim_stats, knowledge_extract, knowledge_claim_list, knowledge_claim_audit, knowledge_extract_diagnostics, knowledge_review, knowledge_review_stats, knowledge_review_list, knowledge_review_diagnostics


def _provenance_int(text: str) -> int:
    """Reject pathological CLI integer strings before int() / SQLite."""
    return (int(text) if (text.isascii() and text.isdecimal()
                        and 1 <= len(text) <= 18) else 0)


def _task_id(raw: str) -> int:
    """Strict small decimal IDs; no Python int() on unbounded input."""
    if not (1 <= len(raw) <= 8 and raw.isascii() and raw.isdecimal()):
        raise TaskContextError("ID tugas harus bilangan positif.")
    ident = int(raw)
    if ident < 1:
        raise TaskContextError("ID tugas harus bilangan positif.")
    return ident


def _task_command(command: str, ai: Assistant) -> None:
    """Manual text-CLI commands only. Never callable from microphone text."""
    ctx = getattr(ai, "_task_context", None)
    if ctx is None:
        print("[Satou] TaskFrame nonaktif. Set SATOU_TASK_CONTEXT_ENABLED=true "
              "secara eksplisit lalu restart Satou.")
        return
    if command in ("/task-list", "/task-status"):
        for line in ctx.list_tasks(ai.history):
            print(line)
        return
    try:
        prior_active = ctx.active_id
        closed_task_id = None
        if command.startswith("/task-start "):
            title = command[len("/task-start "):]
            ident, next_history = ctx.start(title, ai.history)
            message = f"[Satou] Task #{ident} dibuat dan aktif. Riwayat tugas lain terpisah."
            changed_scope = True
        elif command.startswith("/task-switch "):
            ident = _task_id(command[len("/task-switch "):].strip())
            next_history = ctx.switch(ident, ai.history)
            message = f"[Satou] Beralih ke Task #{ident}."
            changed_scope = prior_active != ident
        elif command == "/task-pause":
            next_history = ctx.pause(ai.history)
            message = "[Satou] Tugas ditangguhkan. Kembali ke percakapan umum."
            changed_scope = True
        elif command.startswith("/task-close "):
            ident = _task_id(command[len("/task-close "):].strip())
            next_history = ctx.close(ident, ai.history)
            message = f"[Satou] Task #{ident} ditutup dari RAM."
            changed_scope = prior_active == ident
            closed_task_id = ident
        elif command.startswith("/task-brief "):
            ctx.set_brief(command[len("/task-brief "):])
            next_history = list(ai.history)
            message = (
                "[Satou] Konteks tugas pengguna disimpan di RAM, "
                "terpisah dari riwayat jawaban AI."
            )
            changed_scope = True
        elif command == "/task-brief-clear":
            ctx.clear_brief()
            next_history = list(ai.history)
            message = "[Satou] Konteks singkat tugas aktif dibersihkan."
            changed_scope = True
        else:
            print("[Satou] Perintah: /task-start JUDUL, /task-list, "
                  "/task-switch ID, /task-pause, /task-close ID, "
                  "/task-brief TEKS, /task-brief-clear.")
            return
    except TaskContextError as exc:
        print(f"[Satou] TaskFrame ditolak: {exc}")
        return

    # A suspended task's independent context is restored only by explicit
    # switch. Stale research claim IDs/candidate previews never cross tasks.
    if changed_scope:
        clear_research = getattr(ai, "clear_research_context", None)
        if callable(clear_research):
            clear_research()
        clear_candidates = getattr(ai, "clear_answer_candidates", None)
        if callable(clear_candidates):
            clear_candidates()
    ai.history = next_history
    if closed_task_id is not None:
        router = getattr(ai, "_model_router", None)
        if router is not None:
            router.forget_task(closed_task_id)
        handoff = getattr(ai, "_e5_handoff", None)
        if handoff is not None:
            handoff.forget_task(closed_task_id)
        advisor = getattr(ai, "_e5_fallback", None)
        if advisor is not None:
            advisor.forget_task(closed_task_id)
    print(message)


def _model_command(command: str, ai: Assistant) -> None:
    """Deterministic manual diagnostics, no HTTP, GPU probe, or model call."""
    router = getattr(ai, "_model_router", None)
    settings = ai.settings
    if command == "/model-registry":
        registry = router.registry if router is not None else ModelRegistry(
            fast_model=settings.fast_model, chat_model=settings.chat_model
        )
        for line in registry.lines():
            print(line)
        if router is None:
            print("[Satou] Sticky router: OFF (default).")
        return
    if router is None:
        print("[Satou] Sticky Router nonaktif (default). "
              "Set SATOU_STICKY_ROUTER_ENABLED=true secara eksplisit.")
        return

    task_context = getattr(ai, "_task_context", None)
    task_id = task_context.active_id if task_context is not None else None
    if command == "/model-status":
        for line in router.status_lines(task_id):
            print(line)
        return
    if command.startswith("/model-preview "):
        raw = command[len("/model-preview "):].strip()
        backend, prompt = route(raw, getattr(settings, "enable_cloud", False))
        try:
            decision = router.decide(
                text=prompt, backend=backend,
                explicit=raw.startswith(("!fast ", "!local ", "!cloud ")),
                task_id=task_id,
            )
        except ModelPolicyError as exc:
            print(f"[Satou] Route preview ditolak: {exc}")
            return
        # Print only policy, not the user-provided message or task brief.
        model = decision.model if decision.model is not None else "remote (hanya simulasi)"
        print(f"[Satou] PREVIEW TANPA EKSEKUSI: {decision.backend} — "
              f"{model}; alasan={decision.reason}; "
              f"scope={'general' if task_id is None else f'task #{task_id}'}.")
        print("[Satou] Tidak ada inferensi, unduhan model, atau izin cloud.")
        return
    if command.startswith("/model-pin "):
        role = command[len("/model-pin "):].strip()
        try:
            router.pin(role, task_id)
        except ModelPolicyError as exc:
            print(f"[Satou] Pin ditolak: {exc}")
            return
        print(f"[Satou] Model role {role} dipilih secara manual hanya "
              "untuk scope aktif (RAM, bukan izin tool/cloud).")
        return
    if command == "/model-unpin":
        router.unpin(task_id)
        print("[Satou] Pin model scope aktif dihapus. Kembali ke kebijakan konservatif.")
        return
    print("[Satou] Perintah: /model-registry, /model-status, "
          "/model-preview TEKS, /model-pin fast|chat, /model-unpin.")


def _embedding_diagnostics_command(command: str, ai: Assistant) -> None:
    """RAM-only counters; no model, GPU, web, DB or HTTP calls."""
    diag = getattr(ai, "_embedding_diagnostics", None)
    if command in ("/embedding-diagnostics", "/embedding-diagnostics status"):
        for line in (diag or EmbeddingDiagnostics()).status_lines():
            print(line)
        return
    if command == "/embedding-diagnostics on":
        if diag is None:
            diag = EmbeddingDiagnostics()
            ai._embedding_diagnostics = diag
        diag.enable()  # reset on opt-in; never retain old private session data
        print("[Satou] Embedding diagnostics ON (RAM; penghitung mulai nol).")
        return
    if command == "/embedding-diagnostics off":
        if diag is not None:
            diag.disable()  # clear immediately, including after an in-flight call
        print("[Satou] Embedding diagnostics OFF; penghitung RAM dihapus.")
        return
    if command == "/embedding-diagnostics reset":
        if diag is not None:
            diag.reset()
        print("[Satou] Embedding diagnostics: penghitung RAM di-reset.")
        return
    print("[Satou] Gunakan /embedding-diagnostics "
          "status|on|off|reset (tanpa argumen tambahan).")


def _resource_profile_command(command: str, ai: Assistant) -> None:
    """Explicit, process-wide RAM-only selection; no Ollama/GPU action."""
    manager = getattr(ai, "_resource_profile", None)
    if manager is None:
        manager = ResourceProfileManager("off")
    if command == "/resource-profiles":
        for line in manager.list_lines():
            print(line)
        return
    if command in ("/resource-profile", "/resource-profile status"):
        d2 = getattr(ai, "_model_lifetime", None)
        fallback = (
            "D2 keep_alive (diaktifkan secara terpisah)"
            if d2 is not None else "SATOU_OLLAMA_KEEP_ALIVE (legacy)"
        )
        for line in manager.status_lines(fallback=fallback):
            print(line)
        return
    if command.startswith("/resource-profile "):
        selected = command[len("/resource-profile "):].strip()
        try:
            manager.select(selected)
        except ResourceProfileError as exc:
            print(f"[Satou] Resource Profile ditolak: {exc}")
            return
        # Explicitly selected by user only; no .env/SQLite writes.
        ai._resource_profile = manager
        print(f"[Satou] Resource Profile -> {manager.name} (RAM sesi ini).")
        print("[Satou] Hanya permintaan BERIKUTNYA yang memakai kebijakan ini.")
        return
    print("[Satou] Gunakan /resource-profiles, /resource-profile status, "
          "atau /resource-profile interactive|low-memory|off.")


def handle_command(command: str, ai: Assistant) -> bool:
    s = ai.settings
    if command in {'/quit', '/exit'}:
        shutdown = getattr(ai, "shutdown_verification", None)
        if callable(shutdown):
            shutdown()
        return False
    if command == '/help':
        print('Perintah: /help, /models, /reset, /remember TEKS, /memories, /forget ID,')
        print('         /open https://..., /app notepad|calculator|explorer, /read NAMA_FILE,')
        print('         /tools, /ask PERMINTAAN, /tool-audit,')
        print('         /remember-fact PERNYATAAN, /facts, /forget-fact ID,')
        print('         /search KATA_KUNCI, /research PERTANYAAN, /search-usage, /search-cache,')
        print('         /knowledge-stats, /knowledge-audit (E1 baca-saja),')
        print('         /knowledge-search KATA_KUNCI, /knowledge-index [1-12],')
        print('         /knowledge-claim-stats, /knowledge-claims [1-20], /knowledge-extract [1-5],')
        print('         /knowledge-claim-audit [1-20] (baca-saja),')
        print('         /knowledge-extract-diagnostics (ringkasan error, tanpa konten),')
        print('         /knowledge-review [1-5], /knowledge-review-stats, /knowledge-reviews [1-20],')
        print('         /knowledge-review-diagnostics (kode kegagalan, baca-saja),')
        print('         /knowledge-quality-scan [1-20], /knowledge-quality-audit [1-20],')
        print('         /research-status, /research-queue [1-20], /research-plan ID,')
        print('         /research-enqueue ID, /research-local JOB_ID, /research-cancel JOB_ID,')
        print('         /research-run JOB_ID (manual, izin YA sebelum HTTP),')
        print('         /research-source-audit JOB_ID (analisis redaksi lokal),')
        print('         /research-evidence-audit CLAIM_ID (bukti tertaut lokal),')
        print('         /research-assessment CLAIM_ID (audit terpadu baca-saja),')
        print('         /research-timeline CLAIM_ID [1-30] (kronologi lokal),')
        print('         /research-next-steps CLAIM_ID (saran deterministik, tanpa eksekusi),')
        print('         /research-report CLAIM_ID [1-30] (laporan gabungan lokal),')
        print('         /research-export CLAIM_ID json|md [1-30] (file lokal, izin YA),')
        print('         /research-snapshot-list [1-20] (file JSON lokal baca-saja),')
        print('         /research-snapshot-compare OLD.json NEW.json (klaim sama, baca-saja),')
        print('         /provenance-stats, /provenance-list [1-20], /provenance-show SOURCE_ID,')
        print('         /provenance-history SOURCE_ID [1-20],')
        print('         /provenance-clusters [1-20] (indikasi klaster lokal baca-saja),')
        print('         /dependency-review-stats, /dependency-review-list [1-20],')
        print('         /dependency-review-show SOURCE_A SOURCE_B [1-20],')
        print('         /dependency-review SOURCE_A SOURCE_B DECISION (manual, izin YA),')
        print('         /evidence-ledger-status (agregat read-only),')
        print('         /evidence-ledger-inspect CLAIM_ID EVIDENCE_ID (lihat teks lokal),')
        print('         /evidence-ledger-history CLAIM_ID EVIDENCE_ID [1-20],')
        print('         /evidence-ledger-review CLAIM_ID EVIDENCE_ID supports_quote|contradicts_quote|insufficient_quote (izin YA),')
        print('         /grounded-status (E3 read-only, OFF default),')
        print('         /grounded-answer CLAIM_ID EVIDENCE_ID PERTANYAAN (E3 opt-in, tanpa model/web),')
        print('         /grounded-presentation-status (E3b OFF default, read-only),')
        print('         /grounded-brief CLAIM_ID EVIDENCE_ID PERTANYAAN (E3b opt-in),')
        print('         /grounded-panel CLAIM_ID EVIDENCE_ID PERTANYAAN (tampilkan kutipan lokal),')
        print('         /provenance-annotate SOURCE_ID {"publisher":"..."} (manual, izin YA),')
        print('         /tool system_status, /tool workspace_files,')
        print('         /tool read_workspace_file {"path":"notes.txt"}')
        print('         /thermal-status (sensor GPU lokal, baca-saja),')
        print('         /model-registry, /model-status, /model-preview TEKS,')
        print('         /model-pin fast|chat, /model-unpin (router OFF default)')
        print('         /e5-status (E5a benchmark candidates; default OFF)')
        print('         /e5-fallback-status (E5b manual-only, default OFF)')
        print('         /e5-timing-status (E5c Ollama latency, default OFF)')
        print('         /nro-status, /nro-preview loading-work|loading-casual|loading-interrupted|event-idle|event-busy')
        print('         E5e-a NRO: hanya SIMULASI, tidak ada timer/event/audio otomatis.')
        print('         /residency-status (Ollama /api/ps + GPU, baca-saja), /residency-policy')
        print('         /resource-profiles, /resource-profile status|interactive|low-memory|off')
        print('         /embedding-diagnostics status|on|off|reset (RAM, konten tidak disimpan)')
        print('         /task-start JUDUL, /task-list, /task-switch ID, /task-pause, /task-close ID')
        print('         /task-brief TEKS, /task-brief-clear (konteks pengguna, RAM saja)')
        print('         TaskFrame: SATOU_TASK_CONTEXT_ENABLED=true (default OFF; RAM only).')
        print('         /voice (demo rekam 5 detik), /exit')
        print('Mode research advisor: SATOU_RESEARCH_ADVISOR_ENABLED=true (default OFF).')
        print('Research dialogue: SATOU_RESEARCH_DIALOGUE_ENABLED=true (default OFF).')
        print('Answer candidates: SATOU_ANSWER_CANDIDATES_ENABLED=true (default OFF).')
        print('  /answer-candidates [1-5], /answer-candidates-clear (manual, local, no write).')
        print('  /answer-verify-local, /answer-verify-status, /answer-verify-cancel')
        print('  Local verifier: SATOU_ANSWER_LOCAL_VERIFY_ENABLED=true (default OFF).')
        print('  Optional autorun: SATOU_ANSWER_LOCAL_VERIFY_AUTORUN=true (default OFF).')
        print('  Setelah audit klaim 13, coba: apa kekurangannya? / apa langkah berikutnya?')
        print('Contoh: cek bukti klaim 13; apa kekurangan bukti untuk klaim nomor 13?')
        print('Mode LLM: !fast TEKS, !local TEKS, !cloud TEKS (opt-in)')
        print('Gunakan python main.py --voice untuk F9/ESC voice mode.')
    elif command == '/answer-candidates' or command.startswith('/answer-candidates '):
        args = command[len('/answer-candidates'):].strip().split()
        limit = (_provenance_int(args[0]) if len(args) == 1
                 else 5 if not args else 0)
        if not 1 <= limit <= 5:
            print('[Satou] Limit kandidat harus 1-5, tanpa argumen tambahan.')
        else:
            for line in ai.answer_candidate_lines(limit):
                print(line)
    elif command == '/answer-candidates-clear':
        clear = getattr(ai, "clear_answer_candidates", None)
        if callable(clear):
            clear()
        print('[Satou] Preview kandidat jawaban di RAM dibersihkan.')
    elif command == '/answer-verify-local':
        action = getattr(ai, "answer_verify_local", None)
        if callable(action):
            for line in action():
                print(line)
        else:
            print('[Satou] Pemeriksaan lokal belum tersedia.')
    elif command == '/answer-verify-status':
        action = getattr(ai, "answer_verify_status", None)
        if callable(action):
            for line in action():
                print(line)
        else:
            print('[Satou] Pemeriksaan lokal belum tersedia.')
    elif command == '/answer-verify-cancel':
        action = getattr(ai, "answer_verify_cancel", None)
        if callable(action):
            for line in action():
                print(line)
        else:
            print('[Satou] Pemeriksaan lokal belum tersedia.')
    elif command.startswith('/task-'):
        _task_command(command, ai)
    elif command == '/nro-status':
        nro = getattr(ai, "_nro", None)
        if nro is None:
            print("[Satou] E5e-a NRO: OFF (default), tidak ada event/voice.")
        else:
            for line in nro.status_lines():
                print(line)
        e5g_visual = (
            nro is not None and nro.config.latency_mode != "off" and
            getattr(getattr(ai, "settings", None),
                    "nro_live_visual_enabled", False) is True
        )
        print("[Satou] E5g-a quiet visual progress: "
              + ("configured ON" if e5g_visual else "OFF")
              + "; hanya saat --voice, satu status terminal, tanpa TTS.")
    elif command.startswith('/nro-preview'):
        nro = getattr(ai, "_nro", None)
        if nro is None:
            print("[Satou] E5e-a NRO: OFF; preview tidak tersedia.")
        else:
            key = command[len('/nro-preview'):].strip()
            if key == 'loading-work':
                plan = nro.loading_preview(
                    elapsed_ms=nro.config.feedback_after_ms, context="work"
                )
            elif key == 'loading-casual':
                plan = nro.loading_preview(
                    elapsed_ms=nro.config.feedback_after_ms, context="casual"
                )
            elif key == 'loading-interrupted':
                plan = nro.loading_preview(
                    elapsed_ms=nro.config.feedback_after_ms, context="casual",
                    user_speaking=True
                )
            elif key == 'event-idle':
                plan = nro.event_preview(
                    idle_ms=120_000, activity="idle", user_present=True,
                    request_pending=False, user_speaking=False,
                    visual_available=True, now_ms=120_000, roll=0.10,
                )
            elif key == 'event-busy':
                plan = nro.event_preview(
                    idle_ms=120_000, activity="focused", user_present=True,
                    request_pending=True, user_speaking=False,
                    visual_available=True, now_ms=120_000, roll=0.10,
                )
            else:
                print("[Satou] Preview: loading-work, loading-casual, "
                      "loading-interrupted, event-idle, event-busy.")
                return True
            print(f"[Satou] SIMULASI NRO: kind={plan.kind}, "
                  f"channel={plan.channel}, reason={plan.reason}.")
            print("[Satou] Tidak ada event atau suara dieksekusi, "
                  "tidak memanggil provider, dan tidak merekam aktivitas.")
    elif command == '/e5-timing-status':
        latency = getattr(ai, "_e5_latency", None)
        if latency is None:
            print("[Satou] E5c local model timing: OFF (default).")
        else:
            for line in latency.status_lines():
                print(line)
    elif command == '/e5-fallback-status':
        advisor = getattr(ai, "_e5_fallback", None)
        if advisor is None:
            print("[Satou] E5b guided local fallback: OFF (default).")
        else:
            task_context = getattr(ai, "_task_context", None)
            active_task = task_context.active_id if task_context is not None else None
            for line in advisor.status_lines(active_task):
                print(line)
    elif command == '/e5-status':
        tracker = getattr(ai, "_e5_handoff", None)
        if tracker is None:
            print("[Satou] E5a multi-model: OFF (default).")
        else:
            task_context = getattr(ai, "_task_context", None)
            active_task = task_context.active_id if task_context is not None else None
            for line in tracker.status_lines(active_task):
                print(line)
    elif command.startswith('/model-'):
        _model_command(command, ai)
    elif command == '/resource-profiles' or command == '/resource-profile' or command.startswith('/resource-profile '):
        _resource_profile_command(command, ai)
    elif command == '/embedding-diagnostics' or command.startswith('/embedding-diagnostics '):
        _embedding_diagnostics_command(command, ai)
    elif command == '/residency-policy':
        resource = getattr(ai, "_resource_profile", None)
        if resource is not None and resource.active:
            for line in resource.status_lines(fallback="tidak dipakai saat profil aktif"):
                print(line)
            print("[Satou] Resource Profile memiliki prioritas atas lifetime D2 "
                  "untuk direct chat dan automatic knowledge embedding.")
        else:
            policy = getattr(ai, "_model_lifetime", None)
            if policy is None:
                print("[Satou] Model lifetime: OFF (default). "
                      "Direct chat/stream memakai SATOU_OLLAMA_KEEP_ALIVE.")
            else:
                for line in policy.lines():
                    print(line)
    elif command == '/residency-status':
        from satou.core.model_residency import (
            ResidencyError, ResidencyMonitor, format_residency_lines,
        )
        from satou.core.thermal_guard import read_gpu_snapshot
        try:
            snapshot = ResidencyMonitor(s.ollama_url).snapshot()
        except ResidencyError as exc:
            print(f"[Satou] Snapshot Ollama gagal: {exc} "
                  "Tidak ada model dihentikan.")
        else:
            gpu = read_gpu_snapshot()
            for line in format_residency_lines(snapshot, gpu_snapshot=gpu):
                print(line)
    elif command == '/thermal-status':
        from satou.core.thermal_guard import read_gpu_snapshot
        snapshot = read_gpu_snapshot()
        if snapshot is None:
            print('[Satou] Sensor NVIDIA tidak tersedia; tidak ada model dijalankan.')
        else:
            print(f'[Satou] GPU: {snapshot.temperature_c}°C | '
                  f'VRAM {snapshot.memory_mib} MiB | '
                  f'Daya {snapshot.power_w:.1f} W (snapshot, bukan peak).')
        guard = getattr(ai, '_thermal_guard', None)
        if guard is None:
            print('[Satou] Thermal admission: OFF (default).')
        else:
            decision = guard.status()
            print(f'[Satou] Thermal admission: {decision.state}; '
                  f'{"READY" if decision.allowed else "BLOCKED"}.')
    elif command == '/search-usage':
        for line in usage_report(s):
            print(line)
    elif command == '/search-cache':
        for line in cache_report(s):
            print(line)
    elif command == '/knowledge-stats':
        for line in knowledge_stats(s):
            print(line)
    elif command == '/knowledge-audit':
        from satou.tools.knowledge_integrity_audit import knowledge_integrity_audit
        for line in knowledge_integrity_audit(s):
            print(line)
    elif command.startswith('/knowledge-search '):
        phrase = command[len('/knowledge-search '):].strip()
        for line in knowledge_search(s, phrase, embedder=ai.local):
            print(line)
    elif command == '/knowledge-index' or command.startswith('/knowledge-index '):
        value = command[len('/knowledge-index'):].strip()
        batch = int(value) if value.isascii() and value.isdecimal() else (10 if not value else 0)
        for line in knowledge_index(s, ai.local, limit=batch):
            print(line)
    elif command == '/knowledge-claim-stats':
        for line in knowledge_claim_stats(s):
            print(line)
    elif command == '/knowledge-extract' or command.startswith('/knowledge-extract '):
        value = command[len('/knowledge-extract'):].strip()
        batch = int(value) if value.isascii() and value.isdecimal() else (3 if not value else 0)
        for line in knowledge_extract(s, ai.local, limit=batch):
            print(line)
    elif command == '/knowledge-claims' or command.startswith('/knowledge-claims '):
        value = command[len('/knowledge-claims'):].strip()
        count = int(value) if value.isascii() and value.isdecimal() else (10 if not value else 0)
        for line in knowledge_claim_list(s, limit=count):
            print(line)
    elif command == '/knowledge-claim-audit' or command.startswith('/knowledge-claim-audit '):
        value = command[len('/knowledge-claim-audit'):].strip()
        count = int(value) if value.isascii() and value.isdecimal() else (20 if not value else 0)
        for line in knowledge_claim_audit(s, limit=count):
            print(line)
    elif command == '/knowledge-extract-diagnostics':
        for line in knowledge_extract_diagnostics(s):
            print(line)
    elif command == '/knowledge-review-stats':
        for line in knowledge_review_stats(s):
            print(line)
    elif command == '/knowledge-review-diagnostics':
        for line in knowledge_review_diagnostics(s):
            print(line)
    elif command == '/knowledge-review' or command.startswith('/knowledge-review '):
        value = command[len('/knowledge-review'):].strip()
        batch = int(value) if value.isascii() and value.isdecimal() else (3 if not value else 0)
        for line in knowledge_review(s, ai.local, limit=batch):
            print(line)
    elif command == '/knowledge-reviews' or command.startswith('/knowledge-reviews '):
        value = command[len('/knowledge-reviews'):].strip()
        count = int(value) if value.isascii() and value.isdecimal() else (10 if not value else 0)
        for line in knowledge_review_list(s, limit=count):
            print(line)
    elif command == '/knowledge-quality-scan' or command.startswith('/knowledge-quality-scan '):
        value = command[len('/knowledge-quality-scan'):].strip()
        count = int(value) if value.isascii() and value.isdecimal() else (20 if not value else 0)
        for line in quality_scan(s, limit=count):
            print(line)
    elif command == '/knowledge-quality-audit' or command.startswith('/knowledge-quality-audit '):
        value = command[len('/knowledge-quality-audit'):].strip()
        count = int(value) if value.isascii() and value.isdecimal() else (20 if not value else 0)
        for line in quality_audit(s, limit=count):
            print(line)
    elif command == '/grounded-presentation-status':
        for line in presentation_status(s):
            print(line)
    elif (command in ('/grounded-brief', '/grounded-panel')
          or command.startswith('/grounded-brief ')
          or command.startswith('/grounded-panel ')):
        is_panel = command == '/grounded-panel' or command.startswith('/grounded-panel ')
        prefix = '/grounded-panel' if is_panel else '/grounded-brief'
        args = command[len(prefix):].strip().split(maxsplit=2)
        if len(args) != 3:
            print('[Satou E3b] Gunakan ' + prefix + ' CLAIM_ID EVIDENCE_ID PERTANYAAN.')
        else:
            claim_id = _provenance_int(args[0])
            evidence_id = _provenance_int(args[1])
            print(grounded_presentation(
                s, claim_id, evidence_id, args[2],
                style='panel' if is_panel else 'brief',
            ).response)
    elif command == '/grounded-status':
        for line in grounded_status(s):
            print(line)
    elif command == '/grounded-answer' or command.startswith('/grounded-answer '):
        # Explicitly selected pair and exact question, no implicit selection
        # or search. Never route to model or web; refusal is side-effect-free.
        args = command[len('/grounded-answer'):].strip().split(maxsplit=2)
        if len(args) != 3:
            print('[Satou E3] Gunakan /grounded-answer CLAIM_ID EVIDENCE_ID PERTANYAAN.')
        else:
            claim_id = _provenance_int(args[0])
            evidence_id = _provenance_int(args[1])
            print(grounded_answer(s, claim_id, evidence_id, args[2]).response)
    elif command == '/evidence-ledger-status':
        for line in evidence_ledger_status(s):
            print(line)
    elif command == '/evidence-ledger-inspect' or command.startswith('/evidence-ledger-inspect '):
        parts = command[len('/evidence-ledger-inspect'):].strip().split()
        a = _provenance_int(parts[0]) if len(parts) > 0 else 0
        b = _provenance_int(parts[1]) if len(parts) > 1 else 0
        if len(parts) == 2:
            evidence_ledger_inspect(s, a, b)
        else:
            print('[Satou] Gunakan /evidence-ledger-inspect CLAIM_ID EVIDENCE_ID.')
    elif command == '/evidence-ledger-history' or command.startswith('/evidence-ledger-history '):
        parts = command[len('/evidence-ledger-history'):].strip().split()
        a = _provenance_int(parts[0]) if len(parts) > 0 else 0
        b = _provenance_int(parts[1]) if len(parts) > 1 else 0
        count = _provenance_int(parts[2]) if len(parts) > 2 else 10
        if 2 <= len(parts) <= 3:
            evidence_ledger_history(s, a, b, count)
        else:
            print('[Satou] Gunakan /evidence-ledger-history CLAIM_ID EVIDENCE_ID [1-20].')
    elif command == '/evidence-ledger-review' or command.startswith('/evidence-ledger-review '):
        parts = command[len('/evidence-ledger-review'):].strip().split()
        a = _provenance_int(parts[0]) if len(parts) > 0 else 0
        b = _provenance_int(parts[1]) if len(parts) > 1 else 0
        if len(parts) == 3:
            evidence_ledger_review(s, a, b, parts[2], approve=input, emit=print)
        else:
            print('[Satou] Gunakan /evidence-ledger-review CLAIM_ID EVIDENCE_ID DECISION.')
    elif command == '/dependency-review-stats':
        for line in dependency_review_stats(s):
            print(line)
    elif command == '/dependency-review-list' or command.startswith('/dependency-review-list '):
        raw = command[len('/dependency-review-list'):].strip()
        limit = _provenance_int(raw) if raw else 20
        for line in dependency_review_list(s, limit):
            print(line)
    elif command == '/dependency-review-show' or command.startswith('/dependency-review-show '):
        parts = command[len('/dependency-review-show'):].strip().split()
        a = _provenance_int(parts[0]) if len(parts) > 0 else 0
        b = _provenance_int(parts[1]) if len(parts) > 1 else 0
        limit = (_provenance_int(parts[2]) if len(parts) == 3
                 else 10 if len(parts) == 2 else 0)
        for line in dependency_review_show(s, a, b, limit):
            print(line)
    elif command == '/dependency-review' or command.startswith('/dependency-review '):
        parts = command[len('/dependency-review'):].strip().split()
        a = _provenance_int(parts[0]) if len(parts) > 0 else 0
        b = _provenance_int(parts[1]) if len(parts) > 1 else 0
        decision = parts[2] if len(parts) == 3 else ""
        dependency_review_write(s, a, b, decision, approve=input, emit=print)
    elif command == '/provenance-clusters' or command.startswith('/provenance-clusters '):
        raw = command[len('/provenance-clusters'):].strip()
        count = _provenance_int(raw) if raw else 20
        for line in provenance_clusters(s, count):
            print(line)
    elif command == '/provenance-stats':
        for line in provenance_stats(s):
            print(line)
    elif command == '/provenance-list' or command.startswith('/provenance-list '):
        value = command[len('/provenance-list'):].strip()
        count = _provenance_int(value) if value else 20
        for line in provenance_list(s, count):
            print(line)
    elif command == '/provenance-show' or command.startswith('/provenance-show '):
        value = command[len('/provenance-show'):].strip()
        source_id = _provenance_int(value)
        for line in provenance_show(s, source_id):
            print(line)
    elif command == '/provenance-history' or command.startswith('/provenance-history '):
        value = command[len('/provenance-history'):].strip().split()
        source_id = _provenance_int(value[0]) if value else 0
        count = (_provenance_int(value[1]) if len(value) == 2
                 else 5 if len(value) == 1 else 0)
        for line in provenance_history(s, source_id, count):
            print(line)
    elif command == '/provenance-annotate' or command.startswith('/provenance-annotate '):
        value = command[len('/provenance-annotate'):].strip()
        pieces = value.split(None, 1)
        source_id = _provenance_int(pieces[0]) if pieces else 0
        annotation_json = pieces[1] if len(pieces) == 2 else ""
        provenance_annotate(s, source_id, annotation_json, approve=input, emit=print)
    elif command == '/research-status':
        for line in research_status(s):
            print(line)
    elif command == '/research-queue' or command.startswith('/research-queue '):
        value = command[len('/research-queue'):].strip()
        count = int(value) if value.isascii() and value.isdecimal() else (20 if not value else 0)
        for line in research_list(s, limit=count):
            print(line)
    elif command.startswith('/research-plan '):
        value = command[len('/research-plan '):].strip()
        claim_id = int(value) if value.isascii() and value.isdecimal() else 0
        for line in research_plan(s, claim_id):
            print(line)
    elif command.startswith('/research-enqueue '):
        value = command[len('/research-enqueue '):].strip()
        claim_id = int(value) if value.isascii() and value.isdecimal() else 0
        for line in research_enqueue(s, claim_id):
            print(line)
    elif command.startswith('/research-local '):
        value = command[len('/research-local '):].strip()
        job_id = int(value) if value.isascii() and value.isdecimal() else 0
        for line in research_local(s, job_id):
            print(line)
    elif command == '/research-source-audit' or command.startswith('/research-source-audit '):
        value = command[len('/research-source-audit'):].strip()
        job_id = int(value) if value.isascii() and value.isdecimal() else 0
        for line in research_source_audit(s, job_id):
            print(line)
    elif command == '/research-timeline' or command.startswith('/research-timeline '):
        parts = command[len('/research-timeline'):].strip().split()
        cid = _provenance_int(parts[0]) if len(parts) > 0 else 0
        limit = (_provenance_int(parts[1]) if len(parts) == 2
                 else 15 if len(parts) == 1 else 0)
        for line in research_timeline(s, cid, limit):
            print(line)
    elif command == '/research-next-steps' or command.startswith('/research-next-steps '):
        parts = command[len('/research-next-steps'):].strip().split()
        cid = _provenance_int(parts[0]) if len(parts) == 1 else 0
        for line in research_next_steps(s, cid):
            print(line)
    elif command == '/research-snapshot-list' or command.startswith('/research-snapshot-list '):
        args = command[len('/research-snapshot-list'):].strip().split()
        limit = (_provenance_int(args[0]) if len(args) == 1
                 else 10 if not args else 0)
        for line in snapshot_list(s, limit):
            print(line)
    elif command == '/research-snapshot-compare' or command.startswith('/research-snapshot-compare '):
        args = command[len('/research-snapshot-compare'):].strip().split()
        first, second = (args if len(args) == 2 else ("", ""))
        for line in snapshot_compare(s, first, second):
            print(line)
    elif command == '/research-export' or command.startswith('/research-export '):
        args = command[len('/research-export'):].strip().split()
        claim_id = _provenance_int(args[0]) if len(args) > 0 else 0
        file_format = args[1] if len(args) in (2, 3) else ""
        count = (_provenance_int(args[2]) if len(args) == 3
                 else 15 if len(args) == 2 else 0)
        research_export(s, claim_id, file_format, count,
                        approve=input, emit=print)
    elif command == '/research-report' or command.startswith('/research-report '):
        parts = command[len('/research-report'):].strip().split()
        cid = _provenance_int(parts[0]) if len(parts) > 0 else 0
        limit = (_provenance_int(parts[1]) if len(parts) == 2
                 else 15 if len(parts) == 1 else 0)
        for line in research_report(s, cid, limit):
            print(line)
    elif command == '/research-assessment' or command.startswith('/research-assessment '):
        raw = command[len('/research-assessment'):].strip()
        claim_id = _provenance_int(raw)
        for line in research_assessment(s, claim_id):
            print(line)
    elif command == '/research-evidence-audit' or command.startswith('/research-evidence-audit '):
        value = command[len('/research-evidence-audit'):].strip()
        claim_id = int(value) if value.isascii() and value.isdecimal() else 0
        for line in research_evidence_audit(s, claim_id):
            print(line)
    elif command.startswith('/research-cancel '):
        value = command[len('/research-cancel '):].strip()
        job_id = int(value) if value.isascii() and value.isdecimal() else 0
        for line in research_cancel(s, job_id):
            print(line)
    elif command == '/research-run' or command.startswith('/research-run '):
        value = command[len('/research-run'):].strip()
        job_id = int(value) if value.isascii() and value.isdecimal() else 0
        run_research_job(s, job_id, search_fn=search_web,
                         approve=input, emit=print)
    elif command.startswith('/search ') or command.startswith('/research '):
        research = command.startswith('/research ')
        phrase = command[len('/research ') if research else len('/search '):].strip()
        if getattr(s, "web_search_mode", "off") != "manual":
            print("[Satou] Pencarian web dinonaktifkan. Set SATOU_WEB_SEARCH_MODE=manual.")
            return True
        phrase = validate_query(phrase)
        # All providers share the same consent-gated search orchestration.
        # Pass dependencies explicitly so old CLI tests can mock network.
        # Resolve implicit game subject from previous USER text only.
        # The expanded exact query is always displayed before authorization.
        search_question, subject = resolve_search_context(
            phrase, getattr(ai, "history", []),
        )
        if subject:
            print(f"[Satou] Konteks dari pertanyaan sebelumnya: {subject}")
        results = search_with_consent(
            search_question, s, search_fn=search_web, approve=input, emit=print,
            required_entity=subject,
        )
        if not results:
            return True
        # The user authorized the web request already. Only explicitly
        # opted-in local knowledge capture occurs; no new API call.
        # Knowledge saving failures must not break the research answer.
        try:
            stored = maybe_store_web_sources(s, results)
            if stored is not None:
                print(f"[Satou] Knowledge lokal: {stored[0]} catatan baru, "
                      f"{stored[1]} relasi sumber baru.")
        except (ValueError, OSError, RuntimeError, sqlite3.Error):
            print("[Satou] Penyimpanan Knowledge Store dilewati karena gagal.")
        for index, result in enumerate(results, 1):
            print(f"  [{index}] {result.title}")
            print(f"      {result.url}")
            print(f"      {result.snippet}")
        if research:
            try:
                answer = ai.reply_with_web(phrase, results)
            except (ProviderError, ValueError, RuntimeError, OSError) as exc:
                print(f"[Satou] Gagal merangkum hasil: {exc}")
                return True
            print(f"\n{s.name} [web+chat] > {answer}")
            print("[Satou] URL sumber tercantum di atas; verifikasi klaim penting pada halaman aslinya.")
    elif command == '/tools':
        for spec in SafeToolRegistry(s.workspace).list_tools():
            print(f"  {spec.name} — {spec.description} (parameter: {spec.parameter})")
    elif command == '/tool-audit':
        for name, status, at in ai.memory.recent_tool_audit():
            print(f"  {at} | {name} | {status}")
    elif command.startswith('/ask '):
        import json
        request = command[5:].strip()
        registry = SafeToolRegistry(s.workspace)
        plan = propose_tool(
            ai.local, s.chat_model, request, registry,
            num_ctx=s.num_ctx, keep_alive=s.keep_alive
        )
        if plan is None:
            print("Satou tidak menemukan tool read-only yang sesuai. "
                  "Coba percakapan biasa atau /tools.")
            return True
        ai.memory.audit_tool(plan.name, "proposed")
        print(f"[Satou] Rencana tool: {plan.name}")
        print("Parameter:", json.dumps(plan.arguments, ensure_ascii=False))
        print("Alasan:", plan.reason or "(tidak ada)")
        print("Tool ini hanya membaca informasi lokal dan dapat menampilkan isi file.")
        # Explicit human input. No approval is inferred from LLM or microphone.
        response = input("Setujui menjalankan tool ini? ketik YA: ").strip()
        if response != "YA":
            ai.memory.audit_tool(plan.name, "denied")
            print("[Satou] Tool dibatalkan; tidak ada tool yang dijalankan.")
            return True
        ai.memory.audit_tool(plan.name, "approved")
        try:
            # Validation is performed again at execution, after approval.
            result = registry.execute(plan.name, plan.arguments)
        except (ValueError, OSError, UnicodeError) as exc:
            ai.memory.audit_tool(plan.name, "failed")
            print(f"[Satou] Tool gagal: {exc}")
            return True
        ai.memory.audit_tool(plan.name, "completed")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif command.startswith('/tool '):
        import json
        name, args = parse_explicit_tool_command(command)
        result = SafeToolRegistry(s.workspace).execute(name, args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif command == '/reset':
        ctx = getattr(ai, "_task_context", None)
        if ctx is not None:
            ctx.reset()
        model_router = getattr(ai, "_model_router", None)
        if model_router is not None:
            model_router.reset()
        handoff = getattr(ai, "_e5_handoff", None)
        if handoff is not None:
            handoff.reset()
        advisor = getattr(ai, "_e5_fallback", None)
        if advisor is not None:
            advisor.reset()
        latency = getattr(ai, "_e5_latency", None)
        if latency is not None:
            latency.reset()
        nro = getattr(ai, "_nro", None)
        if nro is not None:
            nro.reset()
        ai.history.clear()
        clear = getattr(ai, "clear_answer_candidates", None)
        if callable(clear):
            clear()
        print('Konteks sesi direset (memori permanen tetap ada).')
    elif command == '/models':
        print('Model Ollama:', ', '.join(ai.local.models()) or '(tidak ada)')
    elif command.startswith('/remember '):
        print('Disimpan.' if ai.memory.remember(command[10:]) else 'Sudah ada / kosong.')
    elif command.startswith('/remember-fact '):
        statement = command[len('/remember-fact '):].strip()
        fact = extract_fact(statement)
        if fact is None:
            print('Pernyataan belum cocok dengan format fakta aman. Contoh: Nama saya Budi.')
        else:
            stored = ai.memory.remember_fact(fact.owner, fact.key, fact.value)
            print('Fakta disimpan.' if stored else 'Fakta tersebut sudah ada.')
    elif command == '/facts':
        facts = ai.memory.list_facts()
        if not facts:
            print('(Belum ada fakta companion yang disimpan)')
        for ident, owner, category, value in facts:
            print(f'  {ident}. [{owner}/{category}] {value}')
    elif command.startswith('/forget-fact '):
        ident = int(command[len('/forget-fact '):].strip())
        print('Fakta dihapus.' if ai.memory.forget_fact(ident) else 'ID tidak ditemukan.')
    elif command == '/memories':
        for ident, content in ai.memory.all_memories():
            print(f'  {ident}. {content}')
    elif command.startswith('/forget '):
        print('Dihapus.' if ai.memory.forget(int(command[8:].strip())) else 'ID tidak ditemukan.')
    elif command.startswith('/open '):
        print(open_website(command[6:].strip()))
    elif command.startswith('/app '):
        print(open_app(command[5:].strip()))
    elif command.startswith('/read '):
        print(read_text(command[6:].strip(), s.workspace))
    elif command == '/voice':
        from satou.voice.basic import listen, speak
        utterance = listen(s)
        if not utterance:
            print('Tidak ada suara terdeteksi.')
            return True
        print('Kamu:', utterance)
        response, backend = ai.reply(utterance)
        print(f'{s.name} [{backend}]: {response}')
        speak(response, s)
    else:
        print('Command tidak dikenal, ketik /help')
    return True


def main():
    parser = argparse.ArgumentParser(description='Satou AI Assistant & Companion v0.2')
    parser.add_argument('--doctor', action='store_true', help='Check runtime and model installation')
    parser.add_argument('--voice', action='store_true', help='F9/ESC desktop voice engine (optional deps)')
    args = parser.parse_args()
    s = Settings()
    s.workspace.mkdir(parents=True, exist_ok=True)
    ai = Assistant(s)
    if args.doctor:
        print('Satou doctor')
        print('Workspace:', s.workspace)
        print('Database:', ai.memory.path)
        try:
            installed = ai.local.models()
            print('Ollama OK. Installed:', ', '.join(installed))
            for model in [s.fast_model, s.chat_model, s.vision_model]:
                print(model, 'OK' if model in installed else 'BELUM DI-PULL')
            if getattr(s, "e5_multimodel_enabled", False):
                from satou.core.multimodel_handoff import (
                    E5_FAST_MODEL, E5_CHAT_MODEL,
                )
                print("E5a opt-in: periksa nama terpasang; digest belum diverifikasi:")
                for model in (E5_FAST_MODEL, E5_CHAT_MODEL):
                    print(model, "OK" if model in installed else "BELUM DI-PULL")
        except ProviderError as exc:
            print(str(exc))
        return
    if args.voice:
        from satou.voice.engine import VoiceEngine
        VoiceEngine(ai).run()
        return
    print(f'{s.name} v0.2 — /help untuk perintah, /exit untuk keluar')
    while True:
        try:
            text = input('\nKamu > ').strip()
            if not text:
                continue
            if text.startswith('/'):
                # A slash command switches away from conversational
                # research context; no implied follow-up after manual tools.
                clear = getattr(ai, "clear_research_context", None)
                if callable(clear):
                    clear()
                if not handle_command(text, ai):
                    break
            else:
                # v5.15: opt-in explicit Claim ID advisory takes precedence
                # over the smart web router; it never requests or initiates
                # HTTP searches, and only reads the preexisting SQLite data.
                if (getattr(s, "research_advisor_enabled", False)
                        and (parse_research_advisor_intent(text) is not None
                             or (getattr(s, "research_dialogue_enabled", False)
                                 and getattr(
                                     ai, "research_followup_ready",
                                     lambda _: False
                                 )(text) is True))):
                    answer, backend = ai.reply(text)
                    print(f'\n{s.name} [{backend}] > {answer}')
                    continue
                # The smart web router can answer/ask consent BEFORE
                # Assistant.reply() is called. Clear a previous research
                # context here for any other topic or explicit model route.
                clear = getattr(ai, "clear_research_context", None)
                if callable(clear):
                    clear()
                # Smart routing is opt-in and classification is local-only.
                # Reuse existing /research implementation for mandatory YA
                # approval; the model NEVER authorizes network traffic.
                if (getattr(s, "web_search_mode", "off") == "manual"
                        and not text.lstrip().startswith(("!local ", "!fast ", "!cloud "))):
                    router_mode = getattr(s, "web_router_mode", "suggest")
                    if router_mode == "smart":
                        research_needed = needs_web_search(
                            ai.local, s.chat_model, text,
                            num_ctx=s.num_ctx, keep_alive=s.keep_alive,
                        )
                        if research_needed:
                            print("[Satou] Informasi ini sebaiknya diperiksa di internet. "
                                  "Aku akan meminta izin sebelum mencari.")
                            handle_command("/research " + text, ai)
                            continue
                    elif router_mode == "suggest" and should_offer_web_search(text):
                        print("[Satou] Pertanyaan ini membutuhkan informasi terbaru. "
                              "Aku belum mencari internet pada pesan ini.")
                        print(f"[Satou] Untuk menelusuri sumber Google dengan izinmu, "
                              f"gunakan: /research {text}")
                        continue
                answer, backend = ai.reply(text)
                print(f'\n{s.name} [{backend}] > {answer}')
        except (EOFError, KeyboardInterrupt):
            print('\nSampai jumpa!')
            break
        except (ValueError, RuntimeError, OSError, ProviderError) as exc:
            print('Error:', exc)


if __name__ == '__main__':
    main()
