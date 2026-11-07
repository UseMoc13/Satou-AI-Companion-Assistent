"""Single entry point; tools only execute on explicit slash commands."""
import argparse
from satou.core.assistant import Assistant
from satou.providers.ollama import ProviderError
from satou.settings import Settings
from satou.tools.pc import open_app, open_website, read_text
from satou.tools.registry import SafeToolRegistry, parse_explicit_tool_command
from satou.tools.planner import propose_tool
from satou.memory.extraction import extract_fact
from satou.tools.web_search import search_web, validate_query, SearchError
from satou.tools.web_grounding import should_offer_web_search
from satou.tools.web_router import needs_web_search
from satou.tools.web_intent import prepare_web_query, filter_web_results


def handle_command(command: str, ai: Assistant) -> bool:
    s = ai.settings
    if command in {'/quit', '/exit'}:
        return False
    if command == '/help':
        print('Perintah: /help, /models, /reset, /remember TEKS, /memories, /forget ID,')
        print('         /open https://..., /app notepad|calculator|explorer, /read NAMA_FILE,')
        print('         /tools, /ask PERMINTAAN, /tool-audit,')
        print('         /remember-fact PERNYATAAN, /facts, /forget-fact ID,')
        print('         /search KATA_KUNCI, /research PERTANYAAN (butuh izin YA),')
        print('         /tool system_status, /tool workspace_files,')
        print('         /tool read_workspace_file {"path":"notes.txt"}')
        print('         /voice (demo rekam 5 detik), /exit')
        print('Mode LLM: !fast TEKS, !local TEKS, !cloud TEKS (opt-in)')
        print('Gunakan python main.py --voice untuk F9/ESC voice mode.')
    elif command.startswith('/search ') or command.startswith('/research '):
        research = command.startswith('/research ')
        phrase = command[len('/research ') if research else len('/search '):].strip()
        if getattr(s, "web_search_mode", "off") != "manual":
            print("[Satou] Pencarian web dinonaktifkan. Set SATOU_WEB_SEARCH_MODE=manual.")
            return True
        phrase = validate_query(phrase)
        provider = getattr(s, "search_provider", "brave")
        keys = {
            "tavily": getattr(s, "tavily_api_key", ""),
            "serpapi": getattr(s, "serpapi_key", ""),
            "google_legacy": getattr(s, "google_search_api_key", ""),
            "brave": getattr(s, "brave_search_api_key", ""),
        }
        if provider not in keys:
            print("[Satou] Provider tidak dikenal. Pilih tavily, serpapi, google_legacy, atau brave.")
            return True
        api_key = keys[provider]
        if not api_key:
            key_name = {
                "tavily": "TAVILY_API_KEY",
                "serpapi": "SERPAPI_KEY",
                "google_legacy": "GOOGLE_SEARCH_API_KEY",
                "brave": "BRAVE_SEARCH_API_KEY",
            }[provider]
            print(f"[Satou] {key_name} belum dikonfigurasi; tidak ada permintaan dikirim.")
            return True
        if provider == "google_legacy" and not getattr(s, "google_search_cx", ""):
            print("[Satou] GOOGLE_SEARCH_CX belum dikonfigurasi; tidak ada permintaan dikirim.")
            return True
        search_query = prepare_web_query(phrase)
        print(f"[Satou] Pencarian internet via {provider} untuk kueri: {search_query}")
        print("Tidak mengirim memori SQLite atau isi file; pencarian hanya membaca cuplikan hasil.")
        if input("Izinkan akses internet untuk kueri ini? ketik YA: ").strip() != "YA":
            print("[Satou] Pencarian dibatalkan.")
            return True
        try:
            options = {}
            if provider != "brave":
                options["provider"] = provider
            if provider == "google_legacy":
                options["google_cx"] = s.google_search_cx
            if provider == "tavily":
                options["tavily_depth"] = getattr(s, "tavily_depth", "basic")
            results = search_web(
                search_query, api_key=api_key,
                count=getattr(s, "web_search_results", 4),
                timeout=getattr(s, "web_search_timeout", 10),
                **options,
            )
        except SearchError as exc:
            print(f"[Satou] Pencarian gagal: {exc}")
            return True
        results = filter_web_results(phrase, results)
        if not results:
            print("[Satou] Tidak ditemukan sumber yang benar-benar sesuai dengan objek pertanyaan.")
            print("[Satou] Tidak membuat jawaban berdasarkan hasil yang tidak relevan; coba /search dengan judul lengkap.")
            return True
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
                if not handle_command(text, ai):
                    break
            else:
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
