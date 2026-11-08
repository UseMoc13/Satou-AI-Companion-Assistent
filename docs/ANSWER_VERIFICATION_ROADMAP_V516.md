# Satou — Roadmap Answer Verification Engine (Rancangan, belum diaktifkan)

**Tanggal rancangan:** 2026-11-08  
**Preferensi pengguna:** adaptive answer mode, background local verification,
automatic online checks **hanya setelah izin kebijakan terukur**
(atau prompt izin per permintaan). **Tidak ada perubahan pada .env aktual,
persetujuan jaringan, kuota vendor, atau perintah otomatis dari dokumen ini.**

## Prinsip desain yang disarankan

1. **Jawaban tidak otomatis "benar" karena LLM menyatakannya.**
   Bedakan:
   - `UNVERIFIED`: belum diperiksa atau bukti tidak mencukupi,
   - `SUPPORTED_BY_SOURCES`: sumber yang diperiksa mendukung
     pernyataan tertentu, bukan kepastian absolut,
   - `CONFLICTING_EVIDENCE`: sumber yang tersedia bertentangan,
   - `STALE_OR_INCOMPLETE`: bukti mungkin usang/kurang.
   Status adalah *diagnostik untuk satu klaim*, bukan promosi
   `knowledge_claims.status` atau angka keyakinan palsu.
2. **Model output != source evidence.** Jawaban model tidak boleh
   menjadi sumber bagi dirinya sendiri. Ekstraksi hanya menghasilkan
   kandidat; validasi dilakukan dengan sumber terikat dan audit.
3. **Pencarian internet otomatis memerlukan persetujuan berulang
   yang spesifik** dengan masa berlaku, daftar provider, batas
   konsumsi, ruang lingkup konten publik, dan kemampuan mencabut izin.
   Preferensi "otomatis" **belum** merupakan izin mengirim query.
4. **Fail closed** untuk prompt berisi data pribadi, token, alamat,
   konten file/layar pribadi, perintah komputer, informasi belum
   diklasifikasi, atau saat filter privasi ragu. Jangan mencoba
   provider cadangan tanpa otorisasi baru.
5. **Jawaban awal dan hasil audit bisa berbeda.** Setelah verifikasi,
   munculkan koreksi sebagai peristiwa terpisah dengan tautan ke
   original answer ID; jangan menyunting transcript diam-diam.
   Jawaban awal harus berlabel provisional untuk fakta yang
   sedang menunggu audit.

## Urutan dan prioritas implementasi

| Prioritas | Milestone | Deliverable | Syarat kelulusan |
|---|---|---|---|
| P0 | **v5.15 Fase 2 — Context-Aware Research Dialogue** | Claim ID aktif selama maksimal 5 menit di RAM; follow-up tetap offline dan read-only; clear pada topik baru/perintah/timeout | Tes scope, expiry, voice cancel, tidak ada penyimpanan/HTTP/model; **PR draft fase ini** |
| P1 | **v5.16 Fase 1 — Answer Candidate Capture** | **Windows validated (841 total, 838 pass, 3 skip).** Opt-in deterministic candidate preview from completed Qwen/Gemini/research replies, 5-minute in-memory expiry, manual `/answer-candidates [1-5]` | No model-output evidence promotion; 46 new synthetic tests passed on Windows; no background HTTP |
| P1 | **v5.16 Fase 2 — Local Verification Worker** | **Implemented in draft (Windows tests pending):** in-RAM one-thread worker, up to 3 claims and 3 local hits, read-only FTS source discovery with cancel/expiry, CLI start/status/cancel, optional post-answer autorun | Evidence similarity is NOT a fact verdict; no HTTP/LLM/SQLite writes, 46 new synthetic regression tests |
| P1 | **v5.16 Fase 2.1 — Claim Grounding & Decomposition** | **Implemented in draft, tests pending:** conservative same-answer title-case antecedent resolution, bounded clause split and strict same-excerpt date/platform/developer scope guards | 51 new synthetic/offline tests; no internet, LLM, DB writes or claim promotion |
| P1 | **v5.16 Fase 2.2 — Atomic Claim Quality Guard** | **Implemented in stacked draft (Windows tests pending):** split strict developer identity vs development-year facets from one mixed candidate, keep genre/classification withheld, year-matching must occur within the same excerpt | Default OFF, 45 new synthetic/offline tests; no provider/HTTP/claim promotion |
| P1 | **v5.16 Fase 3 — Standing Online Consent & Budget** | Pengaturan izin `off` / `ask` / `auto_bounded` yang baru; ledger permintaan persisten, reservation atomik, durasi izin dan revokasi | Tanpa izin aktif ⇒ **0 HTTP**; melewati batas ⇒ **ask/deny**, tidak auto-fallback, audit tidak menyimpan query sensitif |
| P2 | **v5.16 Fase 4 — Adaptive Verification Orchestrator** | Pilihan answer-first untuk risiko rendah, provisional+update untuk menengah, verify-first untuk info terkini/berisiko tinggi | Tes klasifikasi fail-closed, informasi kedaluwarsa, multiple claims, indikator pending/result |
| P2 | **v5.16 Fase 5 — Manual Answer Check & Correction UX** | Perintah `/verify-last`, `/verify-answer ID`, `/verification-status`, `/verification-cancel`; hasil kedua dengan sumber dan koreksi | Memilih jawaban secara eksplisit; tidak mencampur history; retry/online harus tetap tunduk izin |
| P3 | **v5.17 — Companion polish** | UX voice/notifikasi, progress UI, policy review dan tuning performa lokal | Tidak mengganggu F9, ESC, TTS, memory dan fallback mode |

Prioritas P0 merupakan landasan agar "cek jawaban tadi" tidak
salah mengaitkan klaim. P1 mulai dari pemeriksaan lokal lebih dahulu;
pencarian online otomatis bukan tahap pertama karena perlu izin
dan pembatas kuota yang diaudit.

## Rekomendasi mode adaptive (rancangan perilaku)

| Kelas pertanyaan | Urutan yang disarankan |
|---|---|
| Sapaan, penjelasan konsep relatif stabil, tugas kreatif | Jawab langsung; tidak buat job |
| Fakta risiko rendah dengan evidence lokal | Jawaban awal berlabel provisional → audit lokal latar belakang → pembaruan bila ada perubahan substantif |
| Fakta penting/menengah tanpa evidence memadai | Jawaban awal dengan ketidakpastian jelas → audit lokal → tawarkan online jika diperlukan |
| Info terbaru/berubah (harga, jadwal, berita, rilis) | Utamakan **verify-first**; jika izin online tidak ada, minta izin dan tahan klaim spesifik |
| Kesehatan/keuangan/hukum/keamanan/data pribadi | **verify-first** dan kehati-hatian ekstra; tidak otomatis mengirim data sensitif |
| Setelah pemeriksaan gagal/tidak lengkap | Terangkan keterbatasan; **jangan** menebak sumber atau menyebut `verified` |

Mode background local tidak berarti harus membuat worker untuk semua
pertanyaan. Gunakan **queue bounded** yang memprioritaskan kandidat
faktual, bukannya memeriksa setiap kata dari percakapan.

## Kebijakan "auto online dengan batas" yang diusulkan

**Semua nilai ini rekomendasi desain, belum berlaku.**
Pengguna akan memilih sendiri sebelum konfigurasi diaktifkan.

- Default `online_mode=ask` atau `off`; pilihan
  `auto_bounded` hanya sah setelah *grant* eksplisit,
  mencakup **provider**, jenis klaim publik yang boleh dicari,
  kuota, masa berlaku, dan kemampuan revoke.
- **Contoh awal konservatif:** maksimum **1 HTTP per jawaban**,
  **3 per hari**, **30 per bulan**, concurrency **1**,
  tanpa automatic retry, tanpa fallback provider tanpa
  persetujuan spesifik, grant berlaku maksimal **30 hari**.
  Ini bukan kuota vendor sebenarnya. Jika vendor lebih
  ketat, gunakan limit minimum.
- Catat dan reservasi konsumsi *sebelum* panggilan HTTP
  secara atomik agar worker paralel/restart tidak melewati kuota.
  Upaya gagal/time-out tetap dihitung konservatif
  sampai dapat dibuktikan tidak mengonsumsi kredit.
- Cache valid dan sesuai scope digunakan terlebih dahulu;
  cache usang harus tetap diberi peringatan freshness.
- Saat batas harian/bulanan habis, izin kedaluwarsa, query
  terindikasi privat, server bermasalah, atau halaman tak
  memadai: **jangan cari otomatis**. Tawarkan persetujuan
  manual untuk kasus publik yang aman, atau tetap offline.
- **Izin sekali pakai tidak diwariskan** ke job berikutnya;
  tidak boleh menafsirkan instruksi dari hasil search atau
  konten prompt sebagai izin menjalankan tool.
- Ledger hanya memuat agregat izin/provider/waktu/status/biaya
  estimasi; hindari menyimpan token, API key, raw query,
  jawaban pribadi atau cuplikan sebagai log audit.

Kebijakan sementara di v5.15: **belum ada worker atau
automatic internet**; `SATOU_RESEARCH_WEB_MODE` tetap mengikuti
jalur perizinan lama. Jangan menyalakan flag eksperimen
`SATOU_RESEARCH_BACKGROUND_LOCAL` dengan asumsi worker sudah siap.

## Arsitektur yang dituju (bukan kode yang sudah berjalan)

```text
user question
  -> router (risk/freshness/privacy/intent)
  -> LLM response [provisional when relevant]
  -> candidate extractor (bounded, local-first)
  -> verification orchestrator
       -> local queue (1 worker, timeout, cancel)
          -> Knowledge Store + Claim Audit + Provenance
       -> online policy gate (explicit standing grant)
          -> budget reservation -> approved provider
       -> evidence review + discrepancy detection
  -> verification event: supported by checked sources /
     conflicting evidence / insufficient / stale / error
  -> correction or second reply, linked to original turn
```

## Keamanan dan acceptance criteria lintas fase

- Tidak ada internet di background saat default OFF, grant tidak ada,
  atau budget habis. Pengujian membuat fake provider serta
  memeriksa **0 panggilan** pada semua jalur tersebut.
- Tidak ada auto-merge atau perubahan `.env` saat membuat branch PR.
- Semua tabel baru dibuat hanya pada migrasi/fitur tulis yang disetujui;
  Fase 2 context memakai RAM dan SQLite `mode=ro` saja.
- Tak ada klaim menjadi `supported` secara permanen hanya
  dari satu model review. Ketergantungan sumber dan metadata
  penerbit tetap diperlakukan sebagai keterbatasan.
- Batas job/HTTP/CPU/timeout dibahas dan diuji sebelum worker aktif.
- Tes integrasi harus meliputi WinError 32, cancel ESC,
  voice stream, bertukar topik, context timeout, shutdown,
  dua permintaan bersamaan, kuota harian/bulanan, serta privasi.

## Keputusan yang telah dipakai / yang belum

**Dipakai untuk rancangan roadmap:** mode adaptive, local background
verification sebagai arah pengembangan, dan opsi automatic online
berbatas dengan alternatif permintaan izin.

**BELUM disetujui untuk aktivasi:** angka kuota final, provider
otomatis, grant persisten, retensi, aturan kategori sensitif, serta
pembelian atau penggunaan API tanpa izin eksplisit yang berlaku.

## Status implementation addendum — v5.16 Phase 1 (2026-11-08)

Fase 1 sekarang memiliki kode pada branch `feature/v5-16-answer-claim-candidates`, belum di-merge dan **belum lulus tes Windows**. Pratinjau manual `/answer-candidates [1-5]` tidak membuat klaim database; hanya mengusulkan kalimat dari jawaban yang telah selesai dengan label `UNVERIFIED`.

Ekstraksi semantik yang lebih luas, pencocokan evidence tersimpan, worker verifikasi lokal otomatis, dan izin online terbatas **belum aktif**. Seluruh batas dan izin online yang tertulis di atas tetap usulan yang membutuhkan keputusan eksplisit pengguna.

## Addendum 2026-11-08 — Fase 2 Worker Lokal

Implementasi worker lokal *baru* berada di `feature/v5-16-background-local-verification`, dengan konfigurasi default OFF (`SATOU_ANSWER_LOCAL_VERIFY_ENABLED=false` dan `SATOU_ANSWER_LOCAL_VERIFY_AUTORUN=false`). Status hanya metadata, tidak ada raw source/URL/claim atau verdict benar-salah. Lihat `docs/ANSWER_VERIFICATION_V516_PHASE2.md`. Fase 2 menambah **46 tes**, target keseluruhan **887 tes**; pengujian Windows masih menunggu. Belum ada balasan kedua otomatis atau adaptive verification routing.

Keputusan izin online berjangka, batas per vendor dan anggaran tetap **belum diterapkan** dan akan menjadi milestone terpisah. `SATOU_RESEARCH_BACKGROUND_LOCAL` tetap flag lama research queue dan tidak mengaktifkan worker ini.

## Addendum 2026-11-08 — Fase 2.1

Fase 2 regresi Windows telah **lulus: 887 total, 883 pass, 4 symlink skip, 0 failure**. Rekaman manual Hollow Knight menunjukkan Qwen 2B masih menghalusinasikan nama developer dan mencampur tanggal/platform dalam satu klausa; lexical source discovery dapat memberi `POTENTIAL_LOCAL_MATCH_UNVERIFIED` terhadap kecocokan parsial. Untuk mengatasi risiko ini, branch draft `feature/v5-16-claim-grounding-decomposition` menambahkan pemeriksaan batas klaim dan penjagaan scope dalam **satu excerpt**, serta label metadata klausa ditahan. Lihat `docs/ANSWER_VERIFICATION_V516_PHASE21.md`. Target setelah 51 tes baru: **938 total**. Ini belum mengubah aturan izin internet.

## Addendum v5.16 Phase 2.2 (2026-11-08)

Following user-confirmed Phase 2.1 regression (**938 total, 934 pass, 4 skipped, 0 failures**), the synthetic/real Hollow Knight example continued to combine classification, developer and year. The new *draft* branch `feature/v5-16-atomic-claim-quality-guard` isolates strictly recognized developer identity and development-year facets. **Neither facet is fact-checked**. A developer identity may lack a year only under a strict Team/Studio pattern, with existing candidate privacy checks; the worker requires a development year to appear inside the same local evidence excerpt, never just in a source title. Full details: `docs/ANSWER_VERIFICATION_V516_PHASE22.md`. 45 new tests => target **983 total**, still pending Windows validation. All online consent/budget decisions remain **unimplemented** and no real `.env` was modified.
