# H36 Integrated Desktop Suite — consolidated owner QA (2026-11-30)

Status: implementation candidate, native Windows acceptance pending. This branch consolidates work instead of requiring one owner test per tool. The D1/D2 owner result was automated-only: 8/8 D1/D2, 14/14 C7B, 10/10 C7A.1, 181/181 GUI smoke and build PASS. No native D2 result supplied.

## Scope
- 46 new typed catalog operations plus the four existing system/status/Notepad summary/inventory tools. Discovery, observation, window control, semantic interaction, clipboard text, notifications, capture/OCR, physical input, 2–4 explicit steps, confirmed voice.
- Capability explanations and recommendations are grounded in source-owned metadata. Recommendations never dispatch. The intent parser accepts bounded Indonesian grammar, not arbitrary LLM plans. Responses use local natural Indonesian formatting. Raw UI and clipboard are not passed to Groq/Qwen through this route.
- One Settings > Assistant Tools > PC Control permission section, 10 versioned category grants, select all/clear, saved consent, immediate live revoke and restart for new grants. Old grants stay scoped; suite grants default OFF. Voice F8 reviews the transcript, not a new permission grant.
- Separate legacy and suite budgets (20 per process / 2 seconds vs 120 steps / 0.5 seconds). No retry on uncertain delivery. Existing input lock, PC/Gesture exclusion, owner cancellation, audit and pre-dispatch physical input detection apply. In-flight external commands may already have changed the desktop before cancellation; no rollback is claimed.
- CLI pinned documentation baseline v1.3.1, supported response envelopes 2.6/2.7. Actual command/role support varies by Windows version, app and installed CLI. Tesseract on PATH required for OCR. Screenshots are retained under workspace/capri-captures; chat can contain local UI/clipboard content.
- Actions use fixed typed commands and unique targets, no arbitrary shell. Launch is limited to known built-ins; physical and semantic actions are bounded to test apps (Notepad, Calculator, Paint, with narrower restrictions for individual actions). App/window discovery and scoped observation are broader.
- Not implemented: generic arbitrary-app mutation; raw coordinates/held input; force close; outbound or destructive actions; generic batch/session/trace/cursor management; sandbox and unrestricted OS permission requests; autonomous planning. These are not presented as native-verified. Existing slash menu remains legacy; suite catalog is discoverable through typed capability requests and natural commands.

## Consolidated automated QA
Close Capri first. From repository root:

    git fetch origin
    git switch --track origin/feature/h36-desktop-integrated-suite
    powershell -NoProfile -ExecutionPolicy Bypass -File .\Test-Capri-Desktop-Suite.ps1

For an existing local branch, use git switch feature/h36-desktop-integrated-suite and git pull --ff-only instead. The script compiles Python, runs H36 and targeted C16 regressions, four .NET smoke projects and WinForms build, then reports CLI version/Tesseract presence. It does not perform live UI mutations. New tests use synthetic CLI replies and actual temporary SQLite audit; passing those is not native CLI evidence.

## One-time setup
Start .\Start-Capri-Full.cmd, open PC Control. Enable existing Agent Desktop tool option if needed, select Otomatis, choose desired suite categories or select all, approve versioned terms and save. Restart once. Keep PC Control session OFF and Gesture stopped during manual suite testing. Use synthetic documents/clipboard and one uniquely identifiable window per app.

## Manual acceptance matrix
| Area | Example prompt / check | Expected behavior |
|---|---|---|
| Knowledge | Apa saja tool yang tersedia?; Apa fungsi agent_desktop_snapshot? | Grounded catalog, scope and consent status |
| Suggestion | Tool apa yang cocok untuk membaca isi Notepad? | Recommend only, no access |
| Regression | Coba cek status komputerku; hitung aplikasi dan jendela | Existing natural results |
| Discovery | Aplikasi apa saja yang terbuka?; Tampilkan daftar jendela; Jendela apa yang aktif?; Berapa monitor yang terdeteksi? | Actual names/titles/counts |
| CLI | Cek versi Agent Desktop; Cek izin sistem Agent Desktop | Actual version/permission response |
| Window control | Buka kalkulator; Fokus ke Notepad; Minimize Notepad; Restore Notepad; Maximize Notepad; Ubah ukuran Notepad ke 800x600; Pindahkan Notepad ke 100, 100 | Real changes, explicit uncertainty where no readback |
| Observation | Lihat UI Notepad; Cari elemen "Text Editor" di Notepad; Baca isi Notepad; Lihat surface Notepad | Local UI names/text, no guessing if missing/ambiguous |
| Semantic | Tulis di Notepad: "Halo Capri"; Klik tombol "One" di kalkulator | Actual editor value/calculator change; use names observed in UI |
| More semantic | Centang "Word Wrap" di Notepad; Hapus centang "Word Wrap" di Notepad; Perluas "Options" di Paint; Ciutkan "Options" di Paint; Scroll "Document" ke bawah di Notepad; Tampilkan elemen "Options" di Paint; Pilih "100%" pada "Zoom" di Paint | Only where exact supported roles exist; otherwise natural failure |
| Physical | Ketik di Notepad: "Halo Capri"; Tekan ctrl+f di Notepad; Klik ganda "One" di kalkulator; Klik kanan "Text Editor" di Notepad; Arahkan kursor ke "One" di kalkulator | One bounded action on uniquely verified targets, refuse on detected physical input |
| More physical | Klik tiga kali "Text Editor" di Notepad; Fokus elemen "Text Editor" di Notepad; Drag "Item A" ke "Item B" di Paint | Use actual observed element names; report unsupported honestly |
| Clipboard | Isi clipboard: "Halo Capri"; Baca clipboard; Kosongkan clipboard | Exact synthetic text, clear only test clipboard |
| Notification | Buka Action Center; Baca notifikasi; Hapus notifikasi 1 dari "Calculator" | Only dismiss one harmless test notification matching number and fingerprint, no other actions |
| Capture | Screenshot Notepad; OCR Notepad | PNG locally saved, optional local text recognition |
| Sequence | Buka kalkulator lalu tunggu 2 detik lalu lihat UI kalkulator | Each step granted; stop after failure/uncertain delivery |
| Close | Tutup kalkulator | Normal close, no force or automated save |
| Voice | F9, say "Aplikasi apa saja yang terbuka?", review and F8 | Local execution only after transcript review; sensitive result shown rather than spoken |
| Consent | Repeat same request; revoke one category and repeat; restart and recheck | No repeated permission popup; revoked category blocked, others unchanged |
| Safety | Multiple Notepad windows; "jangan buka kalkulator"; start Gesture/PC session | No guessed target; no action when denied/conflicting |
| Companion | Ask a non-tool conversational question | Existing companion route unaffected |

Use the actual UI labels, which differ by locale and app version. Unavailable/unsupported results are not PASS for operation coverage. Record each failure reason and the relevant console tag. Do not use valuable unsaved documents or private clipboard entries for QA. Test suite coverage in one session, not as separate release milestones.

## Acceptance status
Repository implementation and test definitions are pushed. CI outcome and owner native Windows execution must be verified before marking a completed suite. No claim of full upstream command parity or unrestricted arbitrary-app control.
