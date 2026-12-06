"""Single entry point; tools only execute on explicit slash commands."""
import argparse
import os
import sqlite3
from time import monotonic
from satou.core.assistant import Assistant
from satou.providers.ollama import ProviderError
from satou.settings import Settings
from satou.tools.pc import open_app, open_website, read_text
from satou.tools.permission_gateway import ToolPermissionGateway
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
)
from satou.tools.knowledge_manager import knowledge_stats, knowledge_search, knowledge_index, maybe_store_web_sources, knowledge_claim_stats, knowledge_extract, knowledge_claim_list, knowledge_claim_audit, knowledge_extract_diagnostics, knowledge_review, knowledge_review_stats, knowledge_review_list, knowledge_review_diagnostics


_ASSISTANT_COMMANDS = frozenset({
    "/app", "/ask", "/open", "/read", "/research", "/route", "/screen",
    "/search", "/tool", "/tools", "/tool-audit", "/tool-receipt",
})


def handle_command(command: str, ai: Assistant) -> bool:
    # A8: manually selected Qwen-only routing blocks unrelated slash
    # commands before ANY experimental Groq path, including shadow QA.
    from satou.core.manual_qwen_terminal_route_s16 import guard_active_slash
    if guard_active_slash(command, ai):
        return True
    # H36-C6B: trusted terminal-only, strict LOCAL review of short typed
    # intents, with source-owned canonical prompt only after per-turn consent.
    # This never connects any proposed tool to GUI or PC execution.
    from satou.core.capri_reviewed_shadow_cli_h36c6b import handle_review_command
    if handle_review_command(command, ai):
        return True
    # H36-C6A: trusted terminal-only, OFF-by-default synthetic Groq
    # proposal diagnostics. Never called from chat, F9/GUI or Agent Desktop.
    from satou.core.capri_tool_shadow_cli_h36c6a import handle_shadow_command
    if handle_shadow_command(command, ai):
        return True
    # H39-B3.20: user-entered slash command only, disabled by default.
    # This preview never changes the real model, tool routes or permissions.
    from satou.core.manual_mode_preview_h39 import handle_mode_preview
    if handle_mode_preview(command, ai):
        return True
    # H39-B3.24: only explicit slash commands; no natural-language mode inference.
    from satou.core.dual_model_chat_runtime_h39 import handle_dual_model_command
    if handle_dual_model_command(command, ai):
        return True
    # H39-B3.27: trusted typed command; no voice, GUI or LLM origin.
    from satou.core.groq_chat_gateway_h39 import handle_groq_command
    if handle_groq_command(command, ai):
        return True
    # A8: exact manually typed opt-in; never changes model defaults.
    from satou.core.manual_qwen_terminal_route_s16 import handle_route_command
    if handle_route_command(command, ai):
        return True
    s = ai.settings
    if command == "/c16-capri-audit":
        # Read only version-controlled Python/C# source markers; no GUI
        # startup, key inspection, microphone, provider or model calls.
        from satou.core.capri_integration_audit_c16 import current_audit_lines
        for line in current_audit_lines():
            print(line)
        return True
    if command == "/s16-readiness":
        # Pure diagnostics; only check the presence of a key, never its value.
        # This cannot activate Groq or upload conversation context.
        import os
        from satou.core.dual_mode_readiness_s16 import handle_readiness_command
        return handle_readiness_command(
            command, s,
            groq_key_present=bool(os.environ.get("GROQ_API_KEY")))
    if command == "/s16-route-audit":
        # Read-only constants. No model startup, network, file, tool or key.
        from satou.core.provider_privacy_contract_s16 import status_lines
        for line in status_lines():
            print(line)
        return True
    if command == "/s16-fallback-audit":
        from satou.core.provider_fallback_policy_s16 import fallback_status_lines
        for line in fallback_status_lines():
            print(line)
        return True
    if command == "/s16-runtime-audit":
        from satou.core.provider_runtime_adapter_s16 import runtime_status_lines
        for line in runtime_status_lines():
            print(line)
        return True
    if command == "/s16-local-check":
        # A5: explicit, local-only GET /api/tags. No generation or model pull.
        from satou.core.local_qwen_health_s16 import (
            probe_local_qwen, local_health_lines,
        )
        for line in local_health_lines(probe_local_qwen(s.ollama_url)):
            print(line)
        return True
    if command == "/s16-local-inference":
        # Explicit trusted typed terminal request, one local Qwen call only.
        from satou.core.local_qwen_inference_s16 import (
            run_local_inference, safe_inference_report,
        )
        print("[S16-A6] Memeriksa Qwen lokal dengan satu prompt sintetis...")
        for line in safe_inference_report(run_local_inference(s.ollama_url)):
            print(line)
        return True
    # A7: explicit, opt-in local Qwen sandbox; no production chat, tools,
    # memory retrieval or Groq routing. Never promoted from ordinary text.
    from satou.core.local_qwen_chat_sandbox_s16 import handle_sandbox_command
    if handle_sandbox_command(command, ai):
        return True
    if command in {'/quit', '/exit'}:
        return False
    if not getattr(s, "assistant_enabled", True):
        name = command.partition(" ")[0]
        if name in _ASSISTANT_COMMANDS or name.startswith(("/knowledge-", "/research-", "/search-")):
            print("[Satou] Mode Assistant nonaktif. Aktifkan SATOU_ASSISTANT_ENABLED untuk memakai tool.")
            return True
    if command == '/help':
        print('Perintah: /help, /models, /reset, /remember TEKS, /memories, /forget ID,')
        print('         /mode-preview [status|assistant|companion] (opt-in, hanya simulasi),')
        print('         /dual-mode [status|assistant|companion|off], /dual-help TEKS (opt-in chat lokal),')
        print('         /groq-mode [on|off|reset|status] (Groq, Qwen-only, atau legacy),')
        print('         /s16-readiness (audit lokal, tidak mengganti model atau mengirim data),')
        print('         /c16-capri-audit (audit source Chat/Mic/bubble tanpa runtime),')
        print('         /s16-route-audit (kontrak offline asal data dan izin cloud),')
        print('         /s16-fallback-audit (simulasi offline 429/timeout/no-key),')
        print('         /s16-runtime-audit (status adaptor mock A4, tanpa aktivasi),')
        print('         /s16-local-check (GET daftar model Ollama lokal, read-only),')
        print('         /s16-local-inference (1 uji Qwen lokal, prompt sintetis),')
        print('         /s16-qwen [on|off|status|say TEKS] (sandbox lokal, RAM saja),')
        print('         /s16-chat [on|off|status|qa] (Qwen lokal + audit persona RAM),')
        print('         /groq-style [A|B|C|status] (opt-in Groq personality A/B test),')
        print('         /groq-intent status (opt-in privacy/intent diagnostics only),')
        print('         /capri-plan status|fixtures|qa|live-synthetic NAMA (H36-C6A, hanya contoh publik),')
        print('         /capri-review status|examples|preview KALIMAT|shadow KALIMAT (H36-C6B),')
        print('         /groq-concept [on|off|status], /groq-concept flex [on|off|status],')
        print('         /open https://..., /app notepad|calculator|explorer, /read NAMA_FILE,')
        print('         /tools, /tools --json, /ask PERMINTAAN, /route PERMINTAAN, /tool-audit,')
        print('         /screen status|capture|crop|crop-ocr,')
        print('         /screen find-text KATA_ATAU_FRASE, /screen find-crop FRASE, /screen windows,')
        print('         /screen ui-find TEKS, /screen ui-inspect, /screen ui-highlight TEKS, /screen find TEKS,')
        print('         /remember-fact PERNYATAAN, /facts, /forget-fact ID,')
        print('         /memory-suggestions, /memory-approve ID, /memory-dismiss ID,')
        print('         /topic-stats, /topic-clear (hitungan topik lokal saja),')
        print('         /perception-stats, /perception-dismiss ID, /perception-clear,')
        print('         /initiative-status, /initiative-check KALIMAT, /initiative-reset,')
        print('         /search KATA_KUNCI, /research PERTANYAAN, /search-usage, /search-cache,')
        print('         /knowledge-stats, /knowledge-search KATA_KUNCI, /knowledge-index [1-12],')
        print('         /knowledge-claim-stats, /knowledge-claims [1-20], /knowledge-extract [1-5],')
        print('         /knowledge-claim-audit [1-20] (baca-saja),')
        print('         /knowledge-extract-diagnostics (ringkasan error, tanpa konten),')
        print('         /knowledge-review [1-5], /knowledge-review-stats, /knowledge-reviews [1-20],')
        print('         /knowledge-review-diagnostics (kode kegagalan, baca-saja),')
        print('         /knowledge-quality-scan [1-20], /knowledge-quality-audit [1-20],')
        print('         /research-status, /research-queue [1-20], /research-plan ID,')
        print('         /research-enqueue ID, /research-local JOB_ID, /research-cancel JOB_ID,')
        print('         /tool-receipt workspace_files (H39-C1 opt-in + izin YA),')
        print('         /tool-receipt read_workspace_file {"path":"notes.txt"} (H39-C2a, izin YA),')
        print('         /tool-receipt match_file_quote {"path":"notes.txt","quote":"teks"} (H39-C2b, izin YA),')
        print('         /tool-receipt reply_file_quote {"path":"notes.txt","quote":"teks","question":"Apa artinya?"} (H39-C3, 2x YA),')
        print('         /tool system_status, /tool workspace_files,')
        print('         /tool read_workspace_file {"path":"notes.txt"}')
        print('         /vocab-add FRASA | NAMA, /vocab-learned, /vocab-forget NOMOR,')
        print('         /voice (demo rekam 5 detik), /exit')
        print('Mode LLM: !fast TEKS, !local TEKS, !cloud TEKS (opt-in)')
        print('Gunakan python main.py --voice untuk F9/ESC voice mode.')
        print('Natural Screen Find (opsional): SATOU_SCREEN_NATURAL_LANGUAGE_ENABLED=true;')
        print('  contoh: Satou, cari tombol Save di layar (teks terminal saja, tetap perlu YA).')
        print('S10.2 local LLM intent (opsional): SATOU_SCREEN_LOCAL_INTENT_ENABLED=true')
        print('  usulan target meminta TARGET, lalu izin screenshot meminta YA terpisah.')
    elif command == '/screen status':
        state = "enabled" if getattr(s, "screen_capture_enabled", False) else "disabled"
        print(f"[Satou] S9.1 screen capture: {state}.")
        print("[Satou] Perintah: /screen capture, /screen crop, /screen crop-ocr, /screen find-text TEKS, /screen find-crop TEKS, /screen windows, /screen windows titles, /screen ui-find TEKS, /screen ui-inspect, /screen ui-highlight TEKS, /screen find TEKS.")
        ocr_state = "enabled" if getattr(s, "screen_ocr_enabled", False) else "disabled"
        print(f"[Satou] Screen OCR: {ocr_state}; crop membutuhkan mouse dan persetujuan YA.")
        windows_state = "enabled" if getattr(s, "window_inspection_enabled", False) else "disabled"
        print(f"[Satou] S9.3-A window inspection: {windows_state}.")
        print("[Satou] Screenshot tersimpan lokal di workspace/screenshots; hapus manual saat tidak dibutuhkan.")
    elif command == '/screen find' or command.startswith('/screen find '):
        from satou.tools.ui_accessibility import validate_ui_query
        from satou.tools.unified_screen_search import (
            UnifiedScreenSearchError, unified_screen_search,
        )
        raw = command[len('/screen find'):].strip()
        query = raw[1:-1] if len(raw) >= 2 and raw.startswith('"') and raw.endswith('"') else raw
        try:
            query = validate_ui_query(query)
        except ValueError as exc:
            print(f"[Satou] {exc}")
            return True
        if not (getattr(s, "window_inspection_enabled", False)
                and getattr(s, "screen_capture_enabled", False)
                and getattr(s, "screen_ocr_enabled", False)):
            print("[Satou] Unified Search memerlukan SATOU_WINDOW_INSPECTION_ENABLED=true, "
                  "SATOU_SCREEN_CAPTURE_ENABLED=true dan SATOU_SCREEN_OCR_ENABLED=true.")
            return True
        mode = getattr(s, "screen_search_mode", "fallback")
        if mode not in {"fallback", "combined"}:
            print("[Satou] SATOU_SCREEN_SEARCH_MODE harus fallback atau combined.")
            return True
        scope = getattr(s, "screen_search_scope", "screen")
        if scope not in {"screen", "window"}:
            print("[Satou] SATOU_SCREEN_SEARCH_SCOPE harus screen atau window.")
            return True
        if scope == "window":
            print("[Satou] Scope window: hasil UIA dan OCR dibatasi pada "
                  "jendela di bawah kursor yang terlihat di monitor utama.")
            print("[Satou] Jendela tertutup sebagian dapat memuat tampilan aplikasi lain "
                  "pada area yang tertutup; pastikan jendela target terlihat.")
        multi_monitor = getattr(s, "screen_multi_monitor_enabled", False)
        if multi_monitor and scope != "window":
            print("[Satou] Multi-monitor memerlukan SATOU_SCREEN_SEARCH_SCOPE=window.")
            return True
        if multi_monitor:
            print("[Satou] Mode multi-monitor eksperimental: screenshot hanya monitor "
                  "target; posisi dapat mencakup koordinat negatif.")
            print("[Satou] Jika geometri DPI/screenshot berbeda, pencarian dibatalkan.")
        if mode == "combined":
            print("[Satou] Mode combined: UIA dan OCR Tesseract lokal selalu "
                  "dijalankan setelah izin, meskipun UIA sudah menemukan hasil.")
        print("[Satou] Unified Find: periksa label UIA jendela di bawah mouse; "
              "jika tidak ditemukan di monitor utama, gunakan OCR Tesseract lokal.")
        print("[Satou] Satou dapat mengambil screenshot monitor target sekali di RAM. "
              "Highlight muncul pada gambar beku, Esc menutup preview.")
        print("[Satou] Tidak ada klik, mengetik, AI/cloud, file gambar, atau memori permanen yang disimpan.")
        print("[Satou] Posisikan kursor di atas aplikasi target sebelum konfirmasi; "
              "layar dan label UI dapat berisi informasi pribadi.")
        if input("Izinkan UIA + screenshot + OCR lokal sekali ini? ketik YA: ").strip() != "YA":
            print("[Satou] Unified Find dibatalkan tanpa membaca layar/UI.")
            return True
        try:
            result = unified_screen_search(
                query, ui_enabled=True, capture_enabled=True, ocr_enabled=True,
                **({"mode": "combined"} if mode == "combined" else {}),
                **({"scope": "window"} if scope == "window" else {}),
                **({"multi_monitor": True} if multi_monitor else {})
            )
        except (UnifiedScreenSearchError, ValueError) as exc:
            print(f"[Satou] Unified Find gagal: {exc}")
        else:
            method = {"uia": "UI Automation", "ocr": "OCR Tesseract",
                      "hybrid": "UIA + OCR (hybrid)"}.get(result.source, "Unknown")
            print(f"[Satou] Metode: {method} | {len(result.matches)} kecocokan "
                  f"| {result.elapsed:.2f}s | {result.nodes} node UIA.")
            if result.monitor_bounds is not None:
                print(f"[Satou] Monitor terpilih: {result.monitor_bounds} "
                      "(koordinat global Windows).")
            if result.scope == "window":
                print(f"[Satou] Area jendela yang dipindai: {result.scan_region}. "
                      "Koordinat highlight dalam ruang desktop Windows.")
            print(f"[Satou] Profil durasi: UIA={result.uia_seconds:.3f}s | "
                  f"capture={result.capture_seconds:.3f}s | "
                  f"OCR={result.ocr_seconds:.3f}s | "
                  f"preview={result.preview_seconds:.3f}s | "
                  f"processing={result.processing_seconds:.3f}s.")
            print("[Satou] Total mencakup waktu preview hingga ditutup; "
                  "processing mengukur waktu sampai hasil siap.")
            if not result.uia_available:
                print("[Satou] UI Automation tidak tersedia untuk target; OCR fallback dipakai.")
            for idx, match in enumerate(result.matches, 1):
                # For OCR results, print only the user-entered query, not
                # surrounding screenshot transcription.
                print(f"  #{idx} [{match.role}] {match.name!r} posisi={match.rectangle}")
            if result.truncated:
                print("[Satou] Batas 240 node UIA tercapai; beberapa elemen mungkin terlewat.")
            if not result.matches:
                print("[Satou] Tidak ditemukan. Coba /screen find-crop untuk area lebih kecil.")
            else:
                from satou.tools.screen_followup_s10 import assistant_screen_context
                context = assistant_screen_context(ai)
                if context is not None:
                    # Only remember a searched label after actual permitted
                    # UIA/OCR execution produced at least one match.
                    context.remember_found_target(query)
                    print("[Satou] S10.5: label pencarian tersedia sementara "
                          "di RAM (maksimum 120 detik); tidak menyimpan hasil OCR.")
            print("[Satou] Selesai tanpa mengubah aplikasi.")
    elif command == '/screen ui-highlight' or command.startswith('/screen ui-highlight '):
        from satou.tools.ui_accessibility import UIAccessibilityError, validate_ui_query
        from satou.tools.ui_highlight import find_and_highlight_ui
        raw = command[len('/screen ui-highlight'):].strip()
        query = raw[1:-1] if len(raw) >= 2 and raw.startswith('"') and raw.endswith('"') else raw
        try:
            query = validate_ui_query(query)
        except ValueError as exc:
            print(f"[Satou] {exc}")
            return True
        if not (getattr(s, "window_inspection_enabled", False)
                and getattr(s, "screen_capture_enabled", False)):
            print("[Satou] UI Highlight memerlukan SATOU_WINDOW_INSPECTION_ENABLED=true "
                  "dan SATOU_SCREEN_CAPTURE_ENABLED=true.")
            return True
        print("[Satou] UI Highlight membaca label UIA jendela di bawah kursor dan "
              "mengambil screenshot monitor utama sementara di RAM jika ada hasil.")
        print("[Satou] Preview berisi gambar layar beku; Esc menutupnya. "
              "Tidak ada klik, ketik, AI/cloud, atau penyimpanan gambar.")
        print("[Satou] Pastikan aplikasi target di bawah mouse; screenshot mungkin "
              "mengandung informasi pribadi.")
        if input("Izinkan UIA + screenshot preview sekali ini? ketik YA: ").strip() != "YA":
            print("[Satou] UI Highlight dibatalkan tanpa membaca UI/layar.")
            return True
        try:
            matches, stats = find_and_highlight_ui(
                query, ui_enabled=True, capture_enabled=True
            )
        except (UIAccessibilityError, ValueError) as exc:
            print(f"[Satou] UI Highlight gagal: {exc}")
        else:
            print(f"[Satou] {len(matches)} elemen pada monitor utama, "
                  f"dari {stats['nodes']} node UIA (maks. 15 hasil).")
            for idx, match in enumerate(matches, 1):
                print(f"  #{idx} [{match.role}] {match.name!r} posisi={match.rectangle}")
            if not matches:
                print("[Satou] Tidak ada hasil terlihat; coba /screen ui-inspect "
                      "atau /screen find-crop.")
            if stats["truncated"]:
                print("[Satou] UIA mencapai batas pemindaian; hasil mungkin tidak lengkap.")
            print("[Satou] Hanya membaca layar; tidak melakukan aksi pada aplikasi.")
    elif command == '/screen ui-inspect':
        from satou.tools.ui_accessibility import UIAccessibilityError, inspect_ui_under_cursor
        if not getattr(s, "window_inspection_enabled", False):
            print("[Satou] UI Accessibility memerlukan SATOU_WINDOW_INSPECTION_ENABLED=true.")
            return True
        print("[Satou] UI Inspect: maksimal 15 label UIA jendela di bawah kursor.")
        print("[Satou] Nama folder/file atau informasi pribadi dapat muncul di terminal.")
        print("[Satou] Posisikan kursor di atas Explorer; tidak ada klik, screenshot atau AI.")
        if input("Izinkan membaca nama elemen UI sekali ini? ketik YA: ").strip() != "YA":
            print("[Satou] Dibatalkan tanpa memeriksa UI.")
            return True
        try:
            found, stats = inspect_ui_under_cursor(None, enabled=True)
        except (UIAccessibilityError, ValueError) as exc:
            print(f"[Satou] UI Inspect gagal: {exc}")
        else:
            print(f"[Satou] {stats['nodes']} node diperiksa, {stats['labeled']} memiliki label.")
            for i, element in enumerate(found, 1):
                print(f"  #{i} [{element.role}] {element.name!r} posisi={element.rectangle}")
            if not found:
                print("[Satou] Tidak ada label UIA yang terbaca pada target ini.")
            if stats["truncated"]:
                print("[Satou] Daftar belum lengkap karena batas pemindaian.")
            print('[Satou] Gunakan /screen ui-find "NAMA ELEMEN" dengan nama yang benar.')
    elif command == '/screen ui-find' or command.startswith('/screen ui-find '):
        from satou.tools.ui_accessibility import (
            UIAccessibilityError, inspect_ui_under_cursor, validate_ui_query,
        )
        raw = command[len('/screen ui-find'):].strip()
        query = raw[1:-1] if len(raw) >= 2 and raw.startswith('"') and raw.endswith('"') else raw
        try:
            query = validate_ui_query(query)
        except ValueError as exc:
            print(f"[Satou] {exc}")
            return True
        if not getattr(s, "window_inspection_enabled", False):
            print("[Satou] UI Accessibility memerlukan SATOU_WINDOW_INSPECTION_ENABLED=true.")
            return True
        print("[Satou] UI Find akan membaca label dan posisi kontrol UI di jendela di bawah kursor.")
        print("[Satou] Tempatkan mouse di atas aplikasi target sebelum menekan Enter untuk persetujuan.")
        print("[Satou] Hanya metadata UIA lokal; tidak klik, ketik, fokus, screenshot, AI atau internet.")
        print("[Satou] Label UI dapat memuat informasi pribadi. Jangan bagikan output mentah sembarangan.")
        if input("Izinkan pemeriksaan UI sekali ini? ketik YA: ").strip() != "YA":
            print("[Satou] Pemeriksaan UI dibatalkan; tidak ada metadata dibaca.")
            return True
        try:
            found, stats = inspect_ui_under_cursor(query, enabled=True)
        except (UIAccessibilityError, ValueError) as exc:
            print(f"[Satou] UI Find gagal: {exc}")
        else:
            print(f"[Satou] {len(found)} elemen cocok (maks. 15) dari {stats['nodes']} node "
                  f"dalam {stats['elapsed']:.2f}s.")
            for idx, element in enumerate(found, 1):
                print(f"  #{idx} [{element.role}] {element.name!r} posisi={element.rectangle}")
            if stats['truncated']:
                print("[Satou] Pemindaian dibatasi; hasil mungkin belum lengkap.")
            if not found:
                print("[Satou] Tidak ada label cocok. Coba /screen ui-inspect untuk melihat nama elemen yang tersedia.")
            print("[Satou] Hasil baca-saja, tidak disimpan dan tidak mengubah aplikasi.")
    elif command == '/screen find-crop' or command.startswith('/screen find-crop '):
        from satou.tools.screen_find_text import (
            ScreenSearchError, find_text_in_selected_crop, validate_search_term,
        )
        raw = command[len('/screen find-crop'):].strip()
        if not raw:
            print('[Satou] Format: /screen find-crop "KATA ATAU FRASE"')
            return True
        query = raw[1:-1] if raw.startswith('"') and raw.endswith('"') else raw
        try:
            query = validate_search_term(query)
        except ValueError as exc:
            print(f"[Satou] {exc}")
            return True
        if not getattr(s, "screen_capture_enabled", False) or not getattr(s, "screen_ocr_enabled", False):
            print("[Satou] Find Crop memerlukan SATOU_SCREEN_CAPTURE_ENABLED=true dan SATOU_SCREEN_OCR_ENABLED=true.")
            return True
        print("[Satou] Find Crop mengambil satu screenshot sementara di memori.")
        print("[Satou] Setelah izin, klik-tarik untuk memilih area; Esc membatalkan.")
        print("[Satou] OCR hanya pada area tersebut. Tidak menyimpan gambar/teks atau menghubungi AI/cloud.")
        if input("Izinkan pencarian teks di area layar kali ini? ketik YA: ").strip() != "YA":
            print("[Satou] Pencarian dibatalkan tanpa membaca layar.")
            return True
        try:
            result = find_text_in_selected_crop(query, enabled=True)
        except (ScreenSearchError, ValueError) as exc:
            print(f"[Satou] Find Crop gagal: {exc}")
        else:
            if result is None:
                print("[Satou] Seleksi dibatalkan; tidak ada OCR yang dijalankan.")
            else:
                matches, elapsed = result
                print(f"[Satou] Ditemukan {len(matches)} kecocokan OCR dalam area pilihan (maks. 15) dalam {elapsed:.2f}s.")
                for i, match in enumerate(matches, 1):
                    print(f"  #{i} koordinat layar (left, top, right, bottom): {match.box}")
                if not matches:
                    print("[Satou] Tidak ditemukan; OCR tidak menjamin semua teks dapat terbaca.")
                print("[Satou] Highlight hanya pada screenshot beku, tidak mengklik aplikasi.")
    elif command.startswith('/screen find-text'):
        from satou.tools.screen_find_text import (
            ScreenSearchError, find_text_on_primary_screen, validate_search_term,
        )
        raw = command[len('/screen find-text'):].strip()
        if not raw:
            print('[Satou] Format: /screen find-text "KATA ATAU FRASE"')
            return True
        query = raw[1:-1] if raw.startswith('"') and raw.endswith('"') else raw
        try:
            query = validate_search_term(query)
        except ValueError as exc:
            print(f"[Satou] {exc}")
            return True
        if not getattr(s, "screen_capture_enabled", False) or not getattr(s, "screen_ocr_enabled", False):
            print("[Satou] Find Text memerlukan SATOU_SCREEN_CAPTURE_ENABLED=true dan SATOU_SCREEN_OCR_ENABLED=true.")
            return True
        print("[Satou] Find Text akan membaca satu screenshot monitor utama di memori dan OCR lokal.")
        print("[Satou] Preview hasil menggunakan gambar layar beku, dapat ditutup dengan Esc.")
        print("[Satou] Tidak menyimpan gambar/teks atau mengirim ke AI/cloud. Konten layar mungkin sensitif.")
        if input("Izinkan pencarian teks di layar kali ini? ketik YA: ").strip() != "YA":
            print("[Satou] Pencarian dibatalkan tanpa membaca layar.")
            return True
        try:
            matches, elapsed = find_text_on_primary_screen(query, enabled=True)
        except (ScreenSearchError, ValueError) as exc:
            print(f"[Satou] Find Text gagal: {exc}")
        else:
            print(f"[Satou] Ditemukan {len(matches)} kecocokan OCR (maks. 15) dalam {elapsed:.2f}s.")
            for i, match in enumerate(matches, 1):
                print(f"  #{i} posisi (left, top, right, bottom): {match.box}")
            if not matches:
                print("[Satou] Tidak ditemukan; OCR dapat melewatkan teks kecil atau tertutup.")
            print("[Satou] Kotak highlight hanya preview; tidak ada klik aplikasi yang dilakukan.")
    elif command in ('/screen windows', '/screen windows titles'):
        if not getattr(s, "window_inspection_enabled", False):
            print("[Satou] Pemeriksaan jendela nonaktif. Set SATOU_WINDOW_INSPECTION_ENABLED=true di .env.")
            return True
        show_titles = command == '/screen windows titles'
        print("[Satou] S9.3-A akan membaca metadata jendela lokal sekali ini; tidak mengambil screenshot.")
        if show_titles:
            print("[Satou] Judul jendela dapat memuat nama file, halaman, atau informasi pribadi.")
        print("[Satou] Data hanya ditampilkan di terminal, tidak dikirim ke AI atau internet.")
        if input("Izinkan pemeriksaan jendela kali ini? ketik YA: ").strip() != "YA":
            print("[Satou] Pemeriksaan dibatalkan; metadata jendela tidak dibaca.")
            return True
        from satou.tools.window_inventory import (
            WindowInventoryError, enumerate_desktop_windows, format_window_report,
        )
        try:
            windows = enumerate_desktop_windows(enabled=True, include_titles=show_titles)
        except WindowInventoryError as exc:
            print(f"[Satou] {exc}")
        else:
            print(f"[Satou] {len(windows)} jendela terdeteksi (maks. 40; termasuk yang diminimalkan).")
            for line in format_window_report(windows, include_titles=show_titles):
                print("  " + line)
            print("[Satou] Hasil tidak disimpan. Windows lain/virtual desktop mungkin ikut terdeteksi.")
    elif command in ('/screen crop', '/screen crop-ocr'):
        if not getattr(s, "screen_capture_enabled", False):
            print("[Satou] Screenshot nonaktif. Set SATOU_SCREEN_CAPTURE_ENABLED=true di .env.")
            return True
        use_ocr = command == '/screen crop-ocr'
        if use_ocr and not getattr(s, "screen_ocr_enabled", False):
            print("[Satou] OCR nonaktif. Set SATOU_SCREEN_OCR_ENABLED=true di .env.")
            return True
        print("[Satou] Screen Tools: screenshot sementara dipakai untuk overlay pemilihan area.")
        print("[Satou] Klik-tarik dengan mouse untuk memilih crop; ESC untuk membatalkan.")
        if use_ocr:
            print("[Satou] Crop akan disimpan ke workspace/screenshots; OCR lokal dapat menampilkan teks sensitif.")
        else:
            print("[Satou] Hanya crop yang dipilih akan disimpan, bukan screenshot penuh.")
        print("[Satou] Tidak ada gambar/teks dikirim ke AI atau internet.")
        if input("Izinkan screenshot crop kali ini? ketik YA: ").strip() != "YA":
            print("[Satou] Screenshot crop dibatalkan tanpa membaca layar.")
            return True
        from satou.tools.screen_crop import ScreenCropError, capture_screen_crop
        try:
            output = capture_screen_crop(s.workspace, enabled=True)
        except ScreenCropError as exc:
            print(f"[Satou] {exc}")
            return True
        if output is None:
            print("[Satou] Seleksi dibatalkan; tidak ada screenshot yang disimpan.")
            return True
        print(f"[Satou] Crop tersimpan lokal: {output}")
        if use_ocr:
            from satou.tools.screen_ocr import LocalOCRError, extract_text, resolve_tesseract
            try:
                binary = resolve_tesseract()
                ocr_text, elapsed = extract_text(output, binary, language="eng", psm=6)
            except (LocalOCRError, ValueError) as exc:
                print(f"[Satou] OCR tidak berhasil: {exc}. Crop tetap tersimpan.")
            else:
                print("[Satou] OCR lokal (belum diverifikasi):")
                print(ocr_text or "(Tidak ada teks yang terbaca)")
                print(f"[Satou] OCR time: {elapsed:.2f}s.")
        print("[Satou] File crop dapat dihapus manual dari workspace/screenshots.")
    elif command == '/screen capture':
        if not getattr(s, "screen_capture_enabled", False):
            print("[Satou] Screenshot nonaktif. Set SATOU_SCREEN_CAPTURE_ENABLED=true di .env.")
            return True
        print("[Satou] Screenshot akan menyimpan tampilan monitor utama ke workspace/screenshots.")
        print("[Satou] Periksa data pribadi di layar. Gambar tidak dikirim ke model atau internet.")
        if input("Izinkan screenshot kali ini? ketik YA: ").strip() != "YA":
            print("[Satou] Screenshot dibatalkan; layar tidak diambil.")
            return True
        from satou.tools.screen_capture import ScreenCaptureError, capture_primary_screen
        try:
            output = capture_primary_screen(s.workspace, enabled=True)
        except ScreenCaptureError as exc:
            print(f"[Satou] {exc}")
        else:
            print(f"[Satou] Screenshot tersimpan lokal: {output}")
            print("[Satou] Hapus file secara manual jika sudah tidak diperlukan.")
    elif command.startswith('/vocab-add '):
        from satou.voice.vocabulary import load_vocabulary
        from satou.voice.vocabulary_learning import save_approved_alias
        parts = command[len('/vocab-add '):].split('|')
        if len(parts) != 2:
            print("[Satou] Format: /vocab-add FRASE_YANG_TERDENGAR | NAMA_YANG_BENAR")
        else:
            heard, canonical = (part.strip() for part in parts)
            if save_approved_alias(heard, canonical, catalog=load_vocabulary()):
                print("[Satou] Alias telah ditambahkan ke kosakata lokal.")
            else:
                print("[Satou] Alias tidak disimpan; nama harus tercantum di katalog, tidak ambigu, dan belum digunakan untuk nama lain.")
    elif command == '/vocab-learned':
        from satou.voice.vocabulary_learning import read_learned_aliases
        items = read_learned_aliases()
        print(f"[Satou] Alias kosakata lokal terkonfirmasi: {len(items)}")
        for index, entry in enumerate(items, start=1):
            print(f'  {index}. {entry["heard"]} -> {entry["canonical"]}')
        print("Gunakan /vocab-forget NOMOR untuk menghapus alias.")
    elif command.startswith('/vocab-forget '):
        from satou.voice.vocabulary_learning import forget_learned_alias
        value = command[len('/vocab-forget '):].strip()
        index = int(value) if value.isascii() and value.isdecimal() else 0
        if forget_learned_alias(index):
            print("[Satou] Alias lokal berhasil dihapus.")
        else:
            print("[Satou] Nomor alias tidak valid atau tidak dapat dihapus.")
    elif command == '/search-usage':
        for line in usage_report(s):
            print(line)
    elif command == '/search-cache':
        for line in cache_report(s):
            print(line)
    elif command == '/knowledge-stats':
        for line in knowledge_stats(s):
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
    elif command.startswith('/research-cancel '):
        value = command[len('/research-cancel '):].strip()
        job_id = int(value) if value.isascii() and value.isdecimal() else 0
        for line in research_cancel(s, job_id):
            print(line)
    elif command == '/research-run' or command.startswith('/research-run '):
        print("[Satou] Consent-gated Web Research belum diimplementasikan.")
        print("  Antrean lokal bukan izin internet. Tidak ada permintaan dikirim.")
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
    elif command in ('/tools', '/tools --json'):
        from satou.tools.catalog import format_tool_catalog
        print(format_tool_catalog(SafeToolRegistry(s.workspace), as_json=command == '/tools --json'))
    elif command == '/tool-audit':
        for name, status, at in ai.memory.recent_tool_audit():
            print(f"  {at} | {name} | {status}")
    elif command == '/route' or command.startswith('/route '):
        import json
        from satou.tools.structured_router_s10 import propose_structured_route
        from satou.tools.terminal_confirmation_s15 import require_exact_terminal_token
        if not getattr(s, "structured_tool_router_enabled", False):
            print("[Satou] Structured Router nonaktif. Atur "
                  "SATOU_STRUCTURED_TOOL_ROUTER_ENABLED=true.")
            return True
        request = command[len('/route'):].strip()
        if not request:
            print("[Satou] Format: /route PERMINTAAN")
            return True
        registry = SafeToolRegistry(s.workspace)
        from satou.tools.screen_followup_s10 import assistant_screen_context
        context = assistant_screen_context(ai)
        try:
            route = propose_structured_route(
                ai.local, getattr(s, "screen_intent_model", s.chat_model),
                request, registry,
                num_ctx=getattr(s, "num_ctx", 4096),
                keep_alive=getattr(s, "keep_alive", "30m"),
                **({"screen_context": context} if context is not None else {}),
            )
        except (ProviderError, RuntimeError, ValueError, OSError):
            print("[Satou] Proposal router gagal divalidasi. Tidak ada tool dijalankan.")
            return True
        if route is None:
            print("[Satou] Tidak ada rencana tool yang aman. "
                  "Gunakan /tools atau /screen find secara manual.")
            return True
        tool, arguments = route.tool, route.arguments
        if tool != "screen_find":
            try:
                gateway = ToolPermissionGateway(
                    registry, tool, arguments,
                    available=lambda: getattr(ai.settings, "assistant_enabled", True),
                )
                preview = gateway.preview
                tool, arguments = preview.tool, preview.arguments
            except (ValueError, TypeError):
                print("[Satou] Proposal tidak valid. Tidak ada tool dijalankan.")
                return True
        if getattr(s, "read_file_provenance_guard_enabled", False):
            from satou.tools.file_provenance_s16 import allow_file_proposal
            source_check = allow_file_proposal(request, tool, arguments)
            if not source_check.accepted:
                print("[Satou] H16: nama file dalam proposal tidak terbukti "
                      "berasal dari permintaan baca isi pengguna. Tidak dijalankan.")
                return True
        print(f"[Satou] Usulan tool: {tool}")
        print("Parameter:", json.dumps(arguments, ensure_ascii=False))
        if tool == "screen_find":
            from satou.tools.ui_accessibility import validate_ui_query
            # Final boundary: even if a future planner accidentally returns
            # an unsafe query, do not interpolate it into a slash command.
            try:
                if set(arguments) != {"query"}:
                    raise ValueError("Unexpected screen parameters")
                raw_query = arguments["query"]
                if (type(raw_query) is not str
                        or any(ord(ch) < 32 for ch in raw_query)
                        or '"' in raw_query or "\\" in raw_query):
                    raise ValueError("Invalid screen query")
                query = validate_ui_query(raw_query)
            except (TypeError, ValueError):
                print("[Satou] Parameter pencarian tidak valid; dibatalkan.")
                return True
            print("[Satou] Usulan ini belum membaca layar. "
                  "Pastikan target pencarian sesuai.")
            if route.inferred:
                print("[Satou] Target disimpulkan model, bukan teks literal pengguna.")
            if not require_exact_terminal_token("Setujui target? ketik TARGET: ", expected="TARGET"):
                print("[Satou] Dibatalkan. Tidak ada akses layar.")
                return True
            try:
                handle_command('/screen find "' + query + '"', ai)
            except (EOFError, OSError, KeyboardInterrupt):
                print("[Satou] Terminal tidak tersedia; pencarian layar dibatalkan.")
            return True
        ai.memory.audit_tool(preview.tool, "proposed")
        print("[Satou] Tool baca-saja dapat memuat informasi workspace lokal.")
        accepted = require_exact_terminal_token("Izinkan menjalankan tool baca-saja ini? ketik YA: ")
        if not gateway.approve(preview, terminal_accepted=accepted):
            ai.memory.audit_tool(preview.tool, "denied")
            print("[Satou] Tool dibatalkan.")
            return True
        ai.memory.audit_tool(preview.tool, "approved")
        try:
            result = gateway.execute(preview)
        except (ValueError, OSError, UnicodeError):
            ai.memory.audit_tool(preview.tool, "failed")
            print("[Satou] Tool gagal; lihat izin dan parameter lokal.")
            return True
        ai.memory.audit_tool(preview.tool, "completed")
        print(json.dumps(result, ensure_ascii=False, indent=2))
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
        try:
            gateway = ToolPermissionGateway(
                registry, plan.name, plan.arguments,
                available=lambda: getattr(ai.settings, "assistant_enabled", True),
            )
            preview = gateway.preview
        except (ValueError, TypeError):
            print("[Satou] Proposal tidak valid. Tidak ada tool dijalankan.")
            return True
        if getattr(s, "read_file_provenance_guard_enabled", False):
            from satou.tools.file_provenance_s16 import allow_file_proposal
            source_check = allow_file_proposal(request, preview.tool, preview.arguments)
            if not source_check.accepted:
                print("[Satou] H16: path baca file belum didukung bukti "
                      "permintaan eksplisit. Tool tidak dijalankan.")
                return True
        ai.memory.audit_tool(preview.tool, "proposed")
        print(f"[Satou] Rencana tool: {preview.tool}")
        print("Parameter:", json.dumps(preview.arguments, ensure_ascii=False))
        print("Alasan:", plan.reason or "(tidak ada)")
        print("Tool ini hanya membaca informasi lokal dan dapat menampilkan isi file.")
        # Explicit human input. No approval is inferred from LLM or microphone.
        from satou.tools.terminal_confirmation_s15 import require_exact_terminal_token
        accepted = require_exact_terminal_token("Setujui menjalankan tool ini? ketik YA: ")
        if not gateway.approve(preview, terminal_accepted=accepted):
            ai.memory.audit_tool(preview.tool, "denied")
            print("[Satou] Tool dibatalkan; tidak ada tool yang dijalankan.")
            return True
        ai.memory.audit_tool(preview.tool, "approved")
        try:
            result = gateway.execute(preview)
        except (ValueError, OSError, UnicodeError) as exc:
            ai.memory.audit_tool(preview.tool, "failed")
            print(f"[Satou] Tool gagal: {exc}")
            return True
        ai.memory.audit_tool(preview.tool, "completed")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif command == '/tool-receipt' or command.startswith('/tool-receipt '):
        if (command == '/tool-receipt reply_file_quote'
                or command.startswith('/tool-receipt reply_file_quote ')):
            from satou.core.trusted_file_evidence_reply_h39 import handle_evidence_reply_command
            handle_evidence_reply_command(command, ai)
        elif (command == '/tool-receipt match_file_quote'
                or command.startswith('/tool-receipt match_file_quote ')):
            from satou.core.trusted_literal_file_evidence_h39 import handle_literal_file_evidence_command
            handle_literal_file_evidence_command(command, ai)
        # H39-C2a1: retain C1's legacy formatting for a missing path;
        # only an actual parameter-bearing read command enters C2a.
        elif command.startswith('/tool-receipt read_workspace_file '):
            from satou.core.trusted_file_content_receipt_h39 import handle_content_receipt_command
            handle_content_receipt_command(command, ai)
        else:
            from satou.core.trusted_workspace_listing_h39 import handle_workspace_receipt_command
            handle_workspace_receipt_command(command, ai)
    elif command.startswith('/tool '):
        import json
        name, args = parse_explicit_tool_command(command)
        result = SafeToolRegistry(s.workspace).execute(name, args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif command == '/reset':
        ai.history.clear()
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
    elif command == '/topic-stats':
        try:
            counts = ai.topic_stats()
        except (OSError, ValueError, sqlite3.Error) as exc:
            print(f"[Satou] Topic Engagement tidak tersedia: {exc}")
        else:
            print("[Satou] Topic Engagement (agregat lokal, bukan kesukaan/persepsi):")
            for item in counts:
                signal = "berulang lintas hari" if item["recurring"] else "belum berulang lintas hari"
                print(f"  {item['label']}: {item['mentions']} pembahasan, "
                      f"{item['days']} hari aktif ({signal})")
            print("[Satou] Tidak menyimpan teks mentah; statistik hanya kategori/hari/jumlah.")
    elif command == '/topic-clear':
        try:
            confirm = input("Hapus SELURUH hitungan Topic Engagement lokal? Ketik HAPUS TOPIK: ")
            if confirm.strip() == "HAPUS TOPIK":
                deleted = ai.clear_topic_stats()
                print("[Satou] Statistik topik lokal telah dikosongkan."
                      if deleted else "[Satou] Tidak ada database topik untuk dihapus.")
            else:
                print("[Satou] Dibatalkan; tidak ada statistik yang diubah.")
        except (OSError, ValueError, sqlite3.Error, EOFError, KeyboardInterrupt) as exc:
            print(f"[Satou] Penghapusan statistik tidak dilakukan: {type(exc).__name__}")
    elif command == '/initiative-status':
        state = ai.initiative_diagnostics()
        mode = state["mode"]
        print(f"[Satou] Natural Contextual Initiative: {mode.upper()} "
              "(OFF = default; gentle/balanced = opt-in).")
        print(f"  Hint hari ini: {state['hints_today']}/{state['hints_limit']} "
              f"| giliran lokal aman selesai: {state['turns']}")
        print(f"  Kuota tersedia: {'ya' if state['quota_ready'] else 'tidak'}")
        ready = [item["label"] for item in state["topics"] if item["ready"]]
        print(f"  Kategori berulang dan tidak ditolak: "
              f"{', '.join(ready) if ready else 'belum ada'}")
        for item in state["topics"]:
            print(f"    {item['label']}: {item['mentions']} pembahasan / "
                  f"{item['days']} hari, "
                  f"{'memenuhi histori' if item['recurring'] else 'belum memenuhi histori'}"
                  + (" (terhalang koreksi)" if item["recurring"] and not item["ready"]
                     else ""))
        print(f"  Siap untuk kalimat relevan berikutnya: "
              f"{'ya' if state['ready'] else 'tidak'}")
        print("[Satou] Tidak semua kalimat memenuhi syarat. "
              "Coba /initiative-check KALIMAT untuk preview tanpa memanggil Qwen "
              "atau menambah kuota. Hint bukan pertanyaan wajib.")
    elif command.startswith('/initiative-check '):
        phrase = command[len('/initiative-check '):].strip()
        if not phrase or len(phrase) > 280:
            print("[Satou] Preview memerlukan kalimat 1–280 karakter.")
            return True
        try:
            state = ai.initiative_diagnostics(phrase)
        except (OSError, ValueError, sqlite3.Error):
            print("[Satou] Preview tidak tersedia.")
            return True
        reason = state["preview"]["reason"]
        reasons = {
            "off": "Mode OFF atau Topic Tracking nonaktif.",
            "quota": "Kuota/jeda belum memungkinkan kesempatan baru.",
            "excluded_input": "Kalimat ini bukan pernyataan aktivitas aman "
                              "yang memenuhi kebijakan inisiatif.",
            "no_allowed_category": "Tidak ada kategori yang dipilih pada kalimat ini.",
            "insufficient_history": "Belum ada kategori yang berulang "
                                    "3 kali pada sedikitnya 2 hari.",
            "topic_not_ready": "Kategori dalam kalimat belum memenuhi histori lintas hari.",
            "dismissed": "Topik terkait terhalang persepsi yang pernah ditolak.",
            "ready": "Boleh menawarkan petunjuk opsional kepada Qwen saat giliran normal.",
        }
        print("[Satou] Preview (baca-saja): "
              + reasons.get(reason, "Belum memenuhi kriteria."))
        if reason == "ready":
            from satou.memory.topic_engagement import TOPIC_LABELS
            category = state["preview"]["topic"]
            print(f"  Kategori: {TOPIC_LABELS.get(category, 'tidak diketahui')}. "
                  "Qwen tetap boleh menjawab tanpa bertanya.")
        print("[Satou] Tidak memanggil AI, tidak menyimpan kalimat, "
              "tidak menambah kuota, dan tidak mengubah Memory Library.")
    elif command == '/initiative-reset':
        try:
            confirm = input("Reset kuota inisiatif lokal? Ketik RESET INISIATIF: ")
            if confirm.strip() == "RESET INISIATIF":
                deleted = ai.clear_initiative_stats()
                print("[Satou] Statistik inisiatif telah direset."
                      if deleted else "[Satou] Tidak ada data inisiatif.")
            else:
                print("[Satou] Dibatalkan; tidak ada perubahan.")
        except (OSError, ValueError, sqlite3.Error, EOFError, KeyboardInterrupt) as exc:
            print(f"[Satou] Reset inisiatif batal: {type(exc).__name__}")
    elif command == '/perception-stats':
        try:
            entries = ai.perception_stats()
        except (OSError, ValueError, sqlite3.Error) as exc:
            print(f"[Satou] Perception Ledger tidak tersedia: {exc}")
        else:
            print("[Satou] Persepsi SEMENTARA (belum fakta, tidak dikirim ke Qwen):")
            if not entries:
                print("  Tidak ada dugaan aktif.")
            for item in entries:
                print(f"  {item['id']} [{item['category']}; keyakinan {item['confidence']}]: "
                      f"{item['perception']}")
                print(f"    Bukti: {item['evidence_code']} | "
                      f"{item['mentions']} pernyataan, {item['active_days']} hari | "
                      f"kedaluwarsa {item['expires_on']}")
            print("[Satou] /perception-dismiss ID = tolak kesan; /perception-clear = hapus semua.")
    elif command.startswith('/perception-dismiss '):
        key = command[len('/perception-dismiss '):].strip()
        try:
            updated = ai.dismiss_perception(key)
            print("[Satou] Persepsi ditolak sementara (tidak jadi fakta)."
                  if updated else "[Satou] Tidak ada persepsi aktif dengan ID tersebut.")
        except (OSError, ValueError, sqlite3.Error):
            print("[Satou] ID persepsi tidak valid atau penyimpanan tidak tersedia.")
    elif command == '/perception-clear':
        try:
            confirmation = input(
                "Hapus SEMUA persepsi sementara dan status penolakannya? "
                "Ketik HAPUS PERSEPSI: ")
            if confirmation.strip() == "HAPUS PERSEPSI":
                deleted = ai.clear_perceptions()
                print("[Satou] Seluruh persepsi sementara telah dikosongkan."
                      if deleted else "[Satou] Tidak ada ledger persepsi.")
            else:
                print("[Satou] Dibatalkan; tidak ada perubahan.")
        except (OSError, ValueError, sqlite3.Error, EOFError, KeyboardInterrupt) as exc:
            print(f"[Satou] Penghapusan persepsi batal: {type(exc).__name__}")
    elif command == '/memory-suggestions':
        try:
            entries = ai.list_memory_suggestions()
        except (OSError, ValueError, sqlite3.Error) as exc:
            print(f"[Satou] Memory suggestion unavailable: {exc}")
        else:
            print(f"[Satou] Pending memory suggestions: {len(entries)} (shared, not yet saved)")
            for entry in entries:
                print(f"  #{entry['id']} [{entry['category']}; from {entry['source_character']}] "
                      f"{entry['title']}: {entry['content']}")
            print("Use /memory-approve ID or /memory-dismiss ID. No automatic approval.")
    elif command.startswith(('/memory-approve ', '/memory-dismiss ')):
        is_approve = command.startswith('/memory-approve ')
        number = command.partition(" ")[2].strip()
        ident = int(number) if number.isascii() and number.isdecimal() else 0
        try:
            pending = ai.list_memory_suggestions()
            item = next((entry for entry in pending if entry["id"] == ident), None)
            if item is None:
                print("[Satou] Suggestion not found; reload /memory-suggestions.")
            else:
                print(f"[Satou] Review #{item['id']} [{item['category']}] "
                      f"{item['title']}: {item['content']}")
                word = "SETUJU" if is_approve else "TOLAK"
                confirm = input(f"Ketik {word} untuk "
                                f"{'menyimpan ke Memory Library' if is_approve else 'menolak usulan'}: ")
                if confirm.strip() != word:
                    print("[Satou] Review cancelled, no changes made.")
                else:
                    ai.review_memory_suggestion(
                        ident, item["content"], approve=is_approve)
                    print("[Satou] " + ("Approved and saved to shared Memory Library."
                                         if is_approve else "Suggestion dismissed."))
        except (OSError, ValueError, sqlite3.Error, EOFError, KeyboardInterrupt) as exc:
            print(f"[Satou] Review not applied: {type(exc).__name__}: {exc}")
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


def maybe_handle_natural_screen_text(text: str, ai: Assistant) -> bool:
    """Typed CLI only. No LLM inference and no screen access without YA.

    A matched utterance follows the exact same /screen find code path.
    A failed/ambiguous parse leaves normal chat behavior unchanged.
    """
    if (not getattr(ai.settings, "assistant_enabled", True)
            or not getattr(ai.settings, "screen_natural_language_enabled", False)):
        return False
    from satou.tools.natural_screen_intent import natural_screen_query
    query = natural_screen_query(text)
    if query is None:
        return False
    print("[Satou] Perintah pencarian layar dikenali (teks yang diketik).")
    print(f"[Satou] Target: {query!r}. Persetujuan YA masih diperlukan.")
    # Serialize a quoted command, preserving double quotes inside the
    # query: handle_command strips only the outer quote pair.
    handle_command('/screen find "' + query + '"', ai)
    return True


def maybe_handle_local_screen_intent(text: str, ai: Assistant) -> bool:
    """S10.2: model may propose; humans authorize target and screenshot.

    Applies only to typed text after the S10.1 direct fast path.
    Ambiguous, invalid or failed LLM proposals never reach screen tools.
    """
    if (not getattr(ai.settings, "assistant_enabled", True)
            or not getattr(ai.settings, "screen_local_intent_enabled", False)):
        return False
    from satou.tools.local_screen_intent import (
        may_request_screen_search, propose_screen_intent,
    )
    if not may_request_screen_search(text):
        return False
    print("[Satou] Memeriksa maksud permintaan menggunakan model lokal saja.")
    try:
        proposal = propose_screen_intent(
            ai.local, getattr(ai.settings, "screen_intent_model", "qwen3.5:2b"),
            text, num_ctx=getattr(ai.settings, "num_ctx", 4096),
            keep_alive=getattr(ai.settings, "keep_alive", "30m"),
        )
    except (ProviderError, RuntimeError, OSError, ValueError):
        print("[Satou] Klasifikasi lokal tidak tersedia; tidak ada akses layar.")
        return True
    if proposal is None:
        print("[Satou] Tidak ada target pencarian layar yang dapat divalidasi.")
        print("[Satou] Gunakan /screen find TEKS untuk menentukan target secara langsung.")
        return True
    print(f"[Satou] Usulan target layar (belum diverifikasi): {proposal.target!r}")
    if proposal.inferred:
        print("[Satou] Target ini adalah interpretasi model, bukan teks persis "
              "yang kamu sebutkan. Periksa sebelum melanjutkan.")
    # A model response can NEVER supply or simulate this terminal-only input.
    if input("Setujui target usulan? ketik TARGET: ").strip() != "TARGET":
        print("[Satou] Target ditolak; tidak ada akses layar.")
        return True
    print("[Satou] Target diterima. Persetujuan YA untuk UIA/screenshot/OCR "
          "tetap diminta terpisah.")
    # Reuse existing, carefully tested consent and permission gates.
    handle_command('/screen find "' + proposal.target + '"', ai)
    return True


def main():
    parser = argparse.ArgumentParser(description='Satou AI Assistant & Companion v0.2')
    parser.add_argument('--doctor', action='store_true', help='Check runtime and model installation')
    parser.add_argument('--voice', action='store_true', help='F9/ESC desktop voice engine (optional deps)')
    parser.add_argument('--dual-start-mode', choices=('assistant', 'companion'),
                        help='Opt-in H39-B3.25: initial manual dual-model mode (text/voice)')
    parser.add_argument('--avatar', action='store_true',
                        help='Optional read-only WinForms status avatar (requires --voice and a prebuilt GUI)')
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--character", choices=("satou", "capri"), help="Select AI, voice and avatar for this session")
    group.add_argument("--choose-character", action="store_true", help="Open a local character picker before startup")
    args = parser.parse_args()
    if args.avatar and not args.voice:
        parser.error('--avatar requires --voice')
    from satou.core.character_session import chat_model_for, configure_character, choose_character
    s = Settings()
    selected = args.character or getattr(s, "character_id", "")
    if args.choose_character:
        try:
            selected = choose_character(selected)
        except KeyboardInterrupt:
            print("\n[Satou] Pemilihan karakter dibatalkan.")
            return
        if selected is None:
            return
    try:
        s = configure_character(s, selected)
    except ValueError as exc:
        parser.error(str(exc))
    character_id = getattr(s, "character_id", "")
    if character_id:
        print(f"[Satou] Active character: {s.name} | {s.tts_backend.capitalize()} | "
              f"preset={character_id} | model={chat_model_for(s)}")
    s.workspace.mkdir(parents=True, exist_ok=True)
    ai = Assistant(s)
    if args.dual_start_mode:
        from satou.core.dual_model_character_voice_h39 import (
            start_dual_model_session, dual_session_label,
        )
        try:
            start_dual_model_session(ai, args.dual_start_mode)
        except ValueError as exc:
            parser.error(str(exc))
        print('[Satou] H39-B3.25 session: ' + dual_session_label(ai))
        print('[Satou] Voice/UI tidak boleh mengganti mode dari ucapan model; '
              'tool permission tidak berubah.')
    if args.doctor:
        print('Satou doctor')
        print("Mode Assistant:", "aktif" if getattr(s, "assistant_enabled", True) else "nonaktif")
        print("Mode Companion:", "aktif" if getattr(s, "companion_enabled", True) else "nonaktif")
        print('Workspace:', s.workspace)
        print('Database:', ai.memory.path)
        try:
            installed = ai.local.models()
            print('Ollama OK. Installed:', ', '.join(installed))
            for model in dict.fromkeys((s.fast_model, chat_model_for(s), s.vision_model)):
                print(model, 'OK' if model in installed else 'BELUM DI-PULL')
        except ProviderError as exc:
            print(str(exc))
        return
    if args.voice:
        from satou.voice.engine import VoiceEngine
        if args.avatar:
            from satou.desktop_bridge.voice_feed import VisualVoiceFeed
            feed = None
            try:
                visual_options = {"character_id": character_id} if character_id else {}
                if not getattr(s, "companion_enabled", True):
                    visual_options["companion_enabled"] = False
                if not getattr(s, "assistant_enabled", True):
                    visual_options["assistant_enabled"] = False
                elif getattr(s, "web_search_mode", "off") == "manual":
                    from satou.tools.web_manager import PROVIDERS
                    provider = getattr(s, "search_provider", "")
                    if provider in PROVIDERS:
                        visual_options["research_provider"] = provider
                visual_options["suggestion_buttons_enabled"] = (
                    getattr(s, "capri_suggestion_buttons", False) is True)
                visual_options["capri_speech_mode"] = getattr(
                    s, "capri_chat_speech_mode", "full")
                # H36: Tool Palette receives its catalog at GUI startup;
                # a /tools response cannot update that static menu.
                visual_options["capri_agent_desktop_tools_enabled"] = (
                    getattr(s, "capri_agent_desktop_tools_enabled", False) is True)
                feed = VisualVoiceFeed.launch(**visual_options)
                if feed is None and os.getenv("SATOU_CAPRI_WINDOWED_LAUNCH") == "1":
                    raise SystemExit(1)
                engine = VoiceEngine(ai, phase_listener=feed.publish if feed else None,
                                     visual_feed=feed)
                if feed is not None:
                    feed.bind_chat_callback(
                        lambda request_id, question: engine.events.put(
                            ("gui_chat", (request_id, question, feed))
                        )
                    )
                    feed.bind_capri_screen_callback(
                        lambda request: engine.events.put(("gui_capri_screen", (request, feed)))
                    )
                    feed.bind_living_voice_callback(
                        lambda ident, action, cue, preview, stamp: engine.events.put(
                            ("gui_living_voice", (ident, action, cue, preview, stamp, feed))
                        )
                    )
                    feed.bind_ace_action_voice_callback(
                        lambda ident, cue, timestamp: engine.events.put(
                            ("gui_ace_action_voice", (ident, cue, timestamp, feed))
                        )
                    )
                    feed.bind_headpat_voice_callback(
                        lambda ident, cue, timestamp: engine.events.put(
                            ("gui_headpat_voice", (ident, cue, timestamp, feed))
                        )
                    )
                    feed.bind_avatar_scene_callback(
                        lambda request_id, pose, surface: engine.events.put(
                            ("gui_avatar_scene",
                             (request_id, pose, surface, feed))
                        )
                    )
                    # Only the managed WinForms control can request this
                    # event; VoiceEngine rechecks real owner-session state.
                    feed.bind_groq_control_callback(
                        lambda ident, command, confirmed: engine.events.put(
                            ("gui_groq_control", (ident, command, confirmed, feed))
                        )
                    )
                    # A trusted local GUI button queues the SAME F9 state
                    # machine on VoiceEngine's single owning thread.
                    feed.bind_capri_exit_callback(
                        lambda: engine.events.put(("gui_capri_exit", feed))
                    )
                    feed.bind_voice_control_callback(
                        lambda ident, action: engine.events.put(
                            ("gui_voice_control", (ident, action, feed))
                        )
                    )
                    # Process identity is created by managed Capri desktop,
                    # not inferred from camera stdout or a gesture pose.
                    feed.bind_gesture_session_callback(
                        lambda event: engine.events.put(
                            ("gui_gesture_session" if event is not None
                             else "gui_gesture_disconnect", (event, feed))
                        )
                    )
                    feed.bind_pc_session_callback(
                        lambda session_event: engine.events.put(
                            ("gui_pc_session" if session_event is not None
                             else "gui_pc_disconnect", (session_event, feed))
                        )
                    )
                    feed.bind_pc_action_callback(
                        lambda event: engine.events.put(
                            ("gui_pc_action", (event, feed))
                        )
                    )
                    feed.bind_command_approval_decision_callback(
                        lambda decision: engine.events.put(
                            ("gui_command_approval_decision", (decision, feed))
                        )
                    )
                    feed.bind_gesture_mic_signal_callback(
                        lambda signal: engine.events.put(
                            ("gui_gesture_mic_signal", (signal, feed))
                        )
                    )
                    feed.bind_voice_confirmation_callback(
                        lambda ident, action, text: engine.events.put(
                            ("gui_voice_confirmation", (ident, action, text, feed))
                        )
                    )
                    feed.bind_catalog_callback(
                        lambda ident, command: engine.events.put(("gui_catalog", (ident, command, feed)))
                    )
                    feed.bind_planner_callback(
                        lambda event: engine.events.put(
                            ("gui_planner", (event, feed))
                        )
                    )
                    feed.bind_tool_callback(
                        lambda ident, tool, args: engine.events.put(
                            ("gui_tool_prepare", (ident, tool, args, feed, monotonic()))
                        )
                    )
                    feed.bind_tool_decision_callback(
                        lambda ident, token, accepted: engine.events.put(
                            ("gui_tool_decision", (ident, token, accepted, feed))
                        )
                    )
                    if "research_provider" in visual_options:
                        feed.bind_research_callback(
                            lambda ident, question, provider: engine.events.put(
                                ("gui_research", (ident, question, provider, feed))
                            )
                        )
                    if character_id:
                        feed.bind_character_callback(
                            lambda ident, current, target: engine.events.put(
                                ("character_switch", (ident, current, target, feed))
                            )
                        )
                        feed.bind_studio_callback(
                            lambda ident, data: engine.events.put(
                                ("studio_request", (ident, data, feed))
                            )
                        )
                        feed.bind_personality_callback(
                            lambda ident, data: engine.events.put(
                                ("personality_request", (ident, data, feed))
                            )
                        )
                        feed.bind_memory_callback(
                            lambda ident, data: engine.events.put(
                                ("memory_request", (ident, data, feed))
                            )
                        )
                        feed.bind_library_callback(
                            lambda ident, data: engine.events.put(
                                ("library_request", (ident, data, feed))
                            )
                        )
                        feed.bind_correction_callback(
                            lambda ident, data: engine.events.put(
                                ("correction_request", (ident, data, feed))
                            )
                        )
                        feed.bind_capri_memory_callback(
                            lambda ident, data: engine.events.put(
                                ("capri_memory_request", (ident, data, feed))
                            )
                        )
                        feed.bind_suggestions_callback(
                            lambda ident, data: engine.events.put(
                                ("suggestions_request", (ident, data, feed))
                            )
                        )
                        feed.bind_perception_callback(
                            lambda ident, data: engine.events.put(
                                ("perception_request", (ident, data, feed))
                            )
                        )
                        feed.bind_productivity_callback(
                            lambda ident, category, offset, month_delta:
                                engine.events.put((
                                    "productivity_request",
                                    (ident, category, offset, month_delta, feed),
                                ))
                        )
                        feed.bind_workspace_callback(
                            lambda ident, data: engine.events.put(
                                ("workspace_change", (ident, data, feed))
                            )
                        )
                        feed.bind_facts_callback(
                            lambda ident, data: engine.events.put(
                                ("facts_request", (ident, data, feed))
                            )
                        )
                engine.run()
            except KeyboardInterrupt:
                print("\n[Satou] Startup voice/avatar dibatalkan.")
            finally:
                if feed is not None:
                    feed.close()
        else:
            try:
                VoiceEngine(ai).run()
            except KeyboardInterrupt:
                print("\n[Satou] Startup voice dibatalkan.")
        return
    print(f'{s.name} v0.2 — /help untuk perintah, /exit untuk keluar')
    while True:
        try:
            text = input('\nKamu > ').strip()
            if not text:
                continue
            if text.startswith('/'):
                if text == '/tool-receipt' or text.startswith('/tool-receipt '):
                    # H39-C1: only a directly typed terminal slash turn can
                    # enter the scoped workspace-receipt experiment.
                    from satou.core.trusted_workspace_listing_h39 import trusted_receipt_terminal_turn
                    with trusted_receipt_terminal_turn():
                        handled = handle_command(text, ai)
                else:
                    handled = handle_command(text, ai)
                if not handled:
                    break
            else:
                # A8 must intercept manual text BEFORE natural screen, tool,
                # web, cloud and legacy Assistant.reply dispatch. Its history
                # never enters main Satou memory, and failures fail closed.
                from satou.core.manual_qwen_terminal_route_s16 import intercept_typed_chat
                if intercept_typed_chat(text, ai):
                    continue
                # Explicit opt-in: typed screen requests bypass the LLM but
                # still require the regular /screen find approval.
                if maybe_handle_natural_screen_text(text, ai):
                    continue
                if maybe_handle_local_screen_intent(text, ai):
                    continue
                # H39-B3.27: explicit cloud session only, after local screen
                # intents and before model/web recommendations; never tool calls.
                from satou.core.groq_chat_gateway_h39 import (
                    state as groq_state, process_typed_turn,
                    process_local_only_turn,
                )
                current_groq = groq_state(ai)
                if ((current_groq.active or current_groq.local_only)
                        and not text.startswith(("!local ", "!fast ", "!cloud "))):
                    if current_groq.active:
                        from satou.core.groq_terminal_scope_h39 import trusted_groq_terminal_turn
                        with trusted_groq_terminal_turn():
                            answer, backend = process_typed_turn(ai, text)
                    else:
                        answer, backend = process_local_only_turn(ai, text)
                    print(f'\n{s.name} [{backend}] > {answer}')
                    continue
                # Smart routing is opt-in and classification is local-only.
                # Reuse existing /research implementation for mandatory YA
                # approval; the model NEVER authorizes network traffic.
                if (getattr(s, "assistant_enabled", True)
                        and getattr(s, "web_search_mode", "off") == "manual"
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
