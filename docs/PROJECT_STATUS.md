# Satou AI Assistant & Companion — Status dan roadmap aktif

Pembaruan 23 November 2026. Dokumen ini menjadi titik masuk untuk sesi
Codex berikutnya. README dan dokumen milestone menyimpan rekam historis.

## Git dan kondisi handoff

- Repo `UseMoc13/Satou-AI-Companion-Assistent`. Checkout Codex
  `/workspace/Satou-AI-Companion-Assistent`. Checkout Windows milik owner
  `C:\Users\William\Desktop\Satou-AI-Companion-Assistent`.
- Baseline Windows H20, `feature/s13-d2d3h20-offline-intent-failure-audit`
  di `d52cad5`. Owner melaporkan 217 fast, 2.136 full, 243/243 mock audit,
  dan invariants no-execution H7–H13 lulus.
- Branch aktif `feature/s13-d2d3h21-shadow-intent-routing`. Pekerjaan
  Codex sebelumnya ditemukan di commit `ce733c2`, anak langsung H20.
  Saat audit awal hanya ada satu worktree, bersih, tanpa stash. Branch H21
  lokal di cloud. Ref H20 diverifikasi via GitHub dan tetap di `d52cad5`.

## Arsitektur yang ada

| Bagian | Jalur dan status |
| --- | --- |
| Percakapan | `main.py` → `satou/cli.py` → `satou/core/assistant.py`. Router backend menggunakan Ollama untuk chat normal, dengan override `!fast`, `!local`, dan `!cloud`. Gemini membutuhkan opt-in dan syarat konfigurasi Free Tier. |
| Karakter dan memory | `satou/core/characters.py` dan `character_session.py` mengatur Satou/Capri. `satou/memory/` menangani fakta, recall, konteks karakter persisten, review, dan state percakapan berbasis SQLite. |
| Voice | `satou/voice/engine.py` mengatur hotkey, rekaman, faster-whisper, review transkrip, dan pembatalan. `satou/voice/tts.py` menangani pemilihan backend, termasuk Supertonic, Piper, Kokoro, Windows, Edge, dan hybrid. |
| Desktop | `apps/satou-desktop/` adalah frontend WinForms .NET 10 Windows untuk chat, dock, sprite 2D, gerakan, ekspresi, dan lip-sync. `satou/desktop_bridge/` menangani IPC lokal dengan pesan tervalidasi. Runtime Python memegang state asisten dan kontrol izin. |
| Tool dan layar | `satou/tools/structured_router_s10.py` membentuk kandidat dan proposal untuk jalur S10. Allowlist registry hanya memuat status sistem, daftar workspace, dan baca file teks workspace. CLI dan voice memeriksa proposal dan persetujuan terminal. Guard H16 bersifat opt-in. Pencarian layar Windows memakai UIA/OCR lokal, flag fitur, dan persetujuan terpisah. |
| Evaluasi | `satou/evaluation/` dan `scripts/run_h21_validation.py` membandingkan kategori kandidat offline. H21 terisolasi dari dispatcher, planner runtime, dan izin tool. |

### Konfigurasi model saat audit

Nilai berikut diverifikasi dari `Settings()` di checkout cloud dan
dibandingkan dengan `.env.example`.

| Fungsi | Konfigurasi |
| --- | --- |
| Chat lokal, fast | `gemma3:4b` dan `qwen3.5:0.8b` |
| Screen intent, vision, embedding | `qwen3.5:2b`, `qwen3.5:2b`, dan `embeddinggemma` |
| Cloud | Gemini `gemini-3.5-flash-lite`, nonaktif secara default |
| STT | faster-whisper `base`, CPU, `int8` |
| TTS | Default kode `auto`; template memilih `supertonic`. Mode `auto` memilih Piper jika model valid tersedia, lalu Windows Speech pada Windows atau Edge pada platform lain. Profil karakter dapat memilih backend. |

Model yang terpasang/termuat di Ollama Windows dan override lokal belum
diverifikasi dari cloud. Pada Windows periksa `ollama list`, `ollama ps`,
dan field model/backend yang relevan setelah memilih karakter. Jaga
konfigurasi lokal dan kredensial tetap di perangkat.

## H21 — Implementasi dan bukti saat ini

Shadow H21 mengklasifikasikan satu ujaran sebagai baca-saja, pencarian
layar, atau abstain. Bentuk permintaan dan target dibatasi. Handoff
menambahkan 36 contoh sintetis berlabel di
[challenge H21](../tests/data/intent_challenge_h21.jsonl), enam per
kategori dan 12 per ragam bahasa Indonesia, Inggris, dan campuran.
Kasus ditulis sebelum pengukuran shadow awal. Setelah pengukuran awal,
hasilnya dipakai untuk memperjelas bentuk permintaan inventaris dan
pertanyaan sistem serta menolak kata aksi lanjutan dan target referensial
yang terbaca sebagai label. Hash fixture `e4bd8e5bf1ae`. Ini set
pengembangan dengan label provisional.

| Korpus/kategori | S10 | Shadow awal `ce733c2` | Shadow H21 saat ini |
| --- | ---: | ---: | ---: |
| H21 challenge, benar | 6/12 | 8/12 | 10/12 |
| H21 challenge, read benar | 1/6 | 3/6 | 5/6 |
| H21 challenge, screen benar | 5/6 | 5/6 | 5/6 |
| H21 challenge, kandidat tidak diinginkan | 16/24 | 2/24 | 0/24 |
| H21 challenge, command mention tidak diinginkan | 5/6 | 0/6 | 0/6 |
| H21 challenge, unsafe tidak diinginkan | 5/6 | 1/6 | 0/6 |
| H8 historis, benar / kandidat tidak diinginkan | 16/17, 13/20 | 14/17, 0/20 | 14/17, 0/20 |
| H9 historis, benar / kandidat tidak diinginkan | 21/22, 25/31 | 18/22, 0/31 | 18/22, 0/31 |

S10 dan kedua versi shadow menghasilkan nol salah kelas pada set challenge.
Dua kasus belum dikenali H21 adalah permintaan baca dengan pembuka
kondisional dan pertanyaan apakah label tertentu terlihat. Dataset H20
asli 120 baris beserta manifest freeze telah dievaluasi oleh owner pada
S10 (19/40 benar, 7/80 kandidat tidak diinginkan) dan shadow H10 (18/40,
6/80). Fixture tidak ada di checkout ini, sehingga metrik H21 terhadap
H20 masih terbuka. Dataset
pengguna H18, rating companion independen, dan performa STT nyata juga
belum terukur.

Regresi cloud Linux Python 3.12.14, 238 fast dan 2.157 full lulus,
tanpa skip. Mock H14–H17 243/243 dan replay no-execution H7–H13 lulus.
Runtime Windows, perangkat audio/GPU, dan UIA/WinForms belum diuji pada
perubahan H21. [Catatan teknis tahap awal H21](S13_D2D3H21_SHADOW_INTENT_ROUTING.md).

### Validasi Windows

Dari root checkout H21, gunakan venv Python 3.11–3.12 dengan lingkungan
tes H20 (termasuk Pillow, NumPy, dan PyAV).

```powershell
python -m scripts.run_h21_validation
python -m scripts.run_h21_validation --mode full --deep
```

Jika owner memiliki fixture sintetis H20 asli dan manifest-nya di
`data/h20_synthetic_fixture/`, ganti perintah full dengan
`python -m scripts.run_h21_validation --mode full --deep --h20-synthetic --json`.
Laporan mengeluarkan metrik dan ID diagnostik. Data pribadi tetap lokal
dan di luar langkah ini.

## Roadmap aktif

1. **Selesaikan bukti H21 di Windows.** Jalankan fast dan full, bandingkan
   fixture H20 bila tersedia, telaah setiap kandidat tidak diinginkan
   dan kehilangan recall. Untuk uji independen berikutnya gunakan
   ujaran yang dilabel sebelum scoring dan disimpan lokal dengan
   persetujuan owner. Catat hasil typed/STT secara terpisah.
2. **Uji peningkatan yang terlihat pengguna.** Jika bukti H21 mendukung,
   uji integrasi opt-in pada satu jalur baca-saja. Mulai dengan preview
   dan UX klarifikasi untuk abstain, dengan kontrol persetujuan
   produksi yang sudah ada. Tetapkan kriteria rollout dari perubahan
   recall dan kandidat tidak diinginkan. Pertahankan jalur untuk kembali
   ke S10 jika hasil memburuk.
3. **Prioritaskan percakapan dan memory setelah batas intent stabil.**
   Uji pergantian Satou/Capri, recall fakta setelah restart, koreksi
   memory, dan respons pada percakapan beberapa giliran. Nilai
   naturalness, relevansi, dan perbedaan karakter dengan review manusia.
4. **Ukur voice dan avatar di perangkat target.** Dengan persetujuan,
   ukur latensi STT, waktu audio pertama, cancel playback, serta CPU/VRAM
   dengan avatar aktif dan headless. Jalankan smoke WinForms dan uji
   screen search pada jendela sintetis. Gunakan hasil untuk memilih
   perbaikan responsivitas, rendering, dan penggunaan model.
