# Satou v5.16 — Fase 2: Background Local Evidence Worker

**Status:** implementasi di branch draft, belum diuji di PC Windows.
**Baseline tervalidasi:** Fase 1 = 841 tes (838 lulus, 3 skipped,
0 FAIL/ERROR). Fase ini menambah **46 tes**; target **887 tes**.

## Tujuan dan batasan

Memeriksa apakah *kandidat* klaim dari jawaban Satou memiliki
**kemungkinan kecocokan di Knowledge Store lokal yang sudah ada**.
Ini masih tahap **evidence discovery**, BUKAN fact-check semantik.
Jawaban Ollama/Gemini tidak bisa menjadi sumber bagi dirinya
sendiri; dua URL yang menampilkan satu excerpt tetap dihitung
sebagai **satu item evidence**.

Fase ini tidak menjalankan:
- Pencarian web/Tavily/SerpApi/Brave/Google atau request jaringan lain.
- Ollama/Gemini/embedding model tambahan.
- Migrasi atau INSERT/UPDATE/DELETE SQLite.
- Audit entailment otomatis, perubahan status klaim database,
  verifikasi independensi penerbit, atau pemberitahuan koreksi
  kepada pengguna.
- Perintah PC/file atau tool calling dari konten evidence.

## Arsitektur

1. Fase 1 mendeteksi maksimal lima *candidate sentences*
   dari **jawaban yang telah selesai**, setelah privacy gate.
2. Jika dan hanya jika opsi autorun diaktifkan secara eksplisit,
   Satou membuat **maksimal tiga tugas** untuk jawaban tersebut.
   Bila autorun OFF, pengguna dapat mulai manual dengan
   `/answer-verify-local`.
3. Satu *daemon thread* memproses antrean dalam RAM;
   tidak ada scheduler eksternal atau persistensi.
4. Setiap tugas memakai `KnowledgeStore.search` (FTS lokal)
   melalui adapter SQLite `mode=ro`,
   `PRAGMA query_only=ON` dan progress handler untuk
   menghentikan query saat cancellation/deadline.
5. Pemeriksaan hanya mengenali kemiripan *subject words*
   dan tahun secara konservatif. Tidak membuat klaim
   bahwa sumber *entails* atau *contradicts* jawaban.
6. Hasil hanya berisi indeks kandidat, kode status, jumlah
   item evidence (maks 3), dan jumlah yang belum melewati
   masa freshness. Tidak ada raw candidate/excerpt/URL/title
   di laporan worker.
7. Saat jawaban baru dimulai, pekerjaan dan hasil lama dibuang;
   hasil lama tidak boleh menimpa hasil baru. Batch hasil
   kedaluwarsa setelah 300 detik dan tidak bertahan restart.

**Performa:** concurrency = 1; maks 3 pekerjaan per jawaban;
maks 3 local hit per pekerjaan; SQLite query diberi batas
deadline sekitar 2,5 detik dengan progress handler.
Waktu menunggu lock SQLite dapat sedikit melampaui deadline.
Tidak ada retries, fallback provider atau tambahan koneksi web.

## Status yang boleh keluar

| Kode | Makna |
|---|---|
| `QUEUED` / `RUNNING` | Pemeriksaan masih berjalan; status sementara |
| `POTENTIAL_LOCAL_MATCH_UNVERIFIED` | Ada sumber lokal dengan subject/tahun terkait dan freshness belum habis; **belum** membuktikan klaim |
| `STALE_LOCAL_MATCH_UNVERIFIED` | Ada kecocokan tekstual tetapi item evidence kedaluwarsa |
| `SCOPE_MISMATCH_NEEDS_REVIEW` | Subject terkait, namun tahun tidak cocok / jangkar belum cukup; *bukan* vonis kontradiksi |
| `NO_LOCAL_EVIDENCE` | Pencarian FTS tidak memberi evidence yang cukup relevan, termasuk ketika database kosong |
| `UNAVAILABLE` / `ERROR` | Penyimpanan tidak ada, kandidat tidak aman, query atau pemeriksaan gagal; tidak membuka detail internal |
| `CANCELLED` | Antrean saat itu dibatalkan; tidak ada auto-resume |

**Tidak ada status VERIFIED, TRUE, FALSE, atau SUPPORTED.**
Untuk menilai benar/salah, perlu bukti yang spesifik,
konteks klaim, pemeriksaan sumber asli, dan review lebih lanjut.

## Konfigurasi baru (semua DEFAULT OFF)

Fase ini hanya mengubah `satou/settings.py` dan `.env.example`.
Tidak mengubah file `.env` aktual atau izin internet pengguna.

### Untuk penggunaan manual

```dotenv
SATOU_KNOWLEDGE_ENABLED=true
SATOU_ANSWER_CANDIDATES_ENABLED=true
SATOU_ANSWER_LOCAL_VERIFY_ENABLED=true
SATOU_ANSWER_LOCAL_VERIFY_AUTORUN=false
```

Kemudian jalankan Satou:

```powershell
python main.py
```

```text
Kamu > !local Jelaskan secara singkat sejarah Hollow Knight dan tahun rilisnya.
Satou [chat] > ...  (jawaban model, bisa salah)

Kamu > /answer-candidates 5
[Satou] ... UNVERIFIED ...

Kamu > /answer-verify-local
[Satou] N kandidat dijadwalkan ...

Kamu > /answer-verify-status
[Satou] Kandidat 1: POTENTIAL_LOCAL_MATCH_UNVERIFIED / NO_LOCAL_EVIDENCE / ...

Kamu > /answer-verify-cancel
[Satou] Antrean pemeriksaan lokal dibatalkan ...
```

Status dapat tetap `QUEUED` atau `RUNNING` saat dipanggil
segera; jalankan `/answer-verify-status` sekali lagi.
Tidak perlu input `YA` karena tidak ada internet.

### Untuk background auto local yang terpisah dan opt-in

```dotenv
SATOU_ANSWER_LOCAL_VERIFY_AUTORUN=true
```

Empat flag yang dijelaskan di atas tetap diperlukan.
Satou mulai memeriksa secara lokal setelah setiap jawaban
LLM/research **berhasil selesai**, bukan pada setiap kata.
Perintah status dan cancel tetap berfungsi; pekerjaan ini
tidak memblokir respons model normal dan tidak menghasilkan
balasan kedua secara otomatis.

**Penting:** `SATOU_RESEARCH_BACKGROUND_LOCAL`
merupakan flag lama untuk *research queue* dan tetap
**belum terkait dengan worker ini**. Jangan menganggap
mengubah flag lama tersebut otomatis mengaktifkan verifikasi.

## Proteksi privasi

- Tidak ada data dikirim ke jaringan, cloud, atau log audit baru.
- Kandidat harus lolos ulang deteksi privat dari Fase 1
  sebelum masuk ke antrean.
- Setelah selesai/cancel, teks mentah tidak disimpan dalam
  snapshot hasil. `/reset` dan `/answer-candidates-clear` juga membuang seluruh status lama. Dedupe menggunakan hash per batch.
- Maksimal tiga kandidat singkat tetap berada di RAM selama
  pekerjaan berlangsung; buffer Fase 1 masih punya TTL lima menit.
- Tidak bisa menjamin semua PII terdeteksi oleh regex, karena
  itu **tidak ada pengiriman ke provider eksternal**.
- Jika pengguna sebelumnya mengaktifkan `SATOU_CONVERSATION_LOG`,
  fitur log lama tetap berjalan; worker ini tidak mengubahnya.
- Cache/model/storage yang sudah ada tidak dimodifikasi.

## Tes otomatis

```powershell
git fetch origin
git switch --track origin/feature/v5-16-background-local-verification
python -m unittest discover -s tests -p "test_answer_local_worker.py" -v
python -m unittest discover -s tests -v
```

**Target baru: 46 tes worker; 887 total**. Di Windows yang
tidak memiliki izin symlink, kemungkinan ada **empat skip**:
tiga tes symlink lama ditambah satu skenario symlink
read-only path yang baru. Tidak ada skip diharapkan untuk
tes chat/worker yang non-symlink.

Skenario yang diuji: penyimpanan kosong/tidak ada; schema
tidak berubah; satu item dengan dua URL; freshness;
beda tahun yang tidak dianggap kontradiksi; privasi;
cancel saat berjalan; generasi lama tidak menimpa baru;
bounded queue; dedupe; TTL; shutdown;
model/web tidak dipanggil; voice streaming complete/cancel.

## Pengujian manual tanpa mic

Setelah regresi:
1. Atur flag manual di `.env` jika memang ingin mencoba.
   Gunakan `!local` agar tidak mengaktifkan smart web routing.
2. Ajukan pertanyaan fakta dengan tahun, tunggu respons selesai.
3. `/answer-candidates` lalu `/answer-verify-local`,
   cek `/answer-verify-status` dua kali.
4. Untuk Knowledge kosong, `NO_LOCAL_EVIDENCE` adalah
   hasil yang **valid**. Jangan simpan model output sebagai
   evidence sekadar agar tes mendapat status kecocokan.
5. Uji `/answer-verify-cancel`,
   ajukan pertanyaan lain, dan periksa status baru
   tidak mengandung hasil dari pertanyaan sebelumnya.
6. Coba `/search-usage` sebelum dan sesudah; worker
   tidak boleh menghabiskan kuota apa pun.

Voice boleh **ditunda** karena kondisi mikrofon tidak kondusif.
Tes otomatis untuk stream selesai dan ESC cancel tetap
harus lulus pada fase ini.

## Fase 3 selanjutnya

**Standing Online Consent & Budget Engine**: menentukan
`off`/`ask`/`auto_bounded`, izin berjangka spesifik provider,
budget per jawaban/hari/bulan yang direservasi atomik, dan
perlindungan terhadap query privat. Fase 2 sama sekali tidak
memberikan grant internet dan tidak menggunakan API.

Setelah Fase 3 dan orchestrator adaptif teruji,
Satou dapat menampilkan balasan kedua yang memuat
perbedaan evidence secara jelas, dengan status
tetap membedakan "bukti terkait" vs "fakta terverifikasi".
