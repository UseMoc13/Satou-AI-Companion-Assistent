# Satou v5.16 — Fase 1: Answer Claim Candidate Preview

**Status:** implementasi draft, belum diuji pada Windows dan belum merge.
**Baseline:** v5.15 Fase 2 menjalankan **795 tes: 792 passed,
3 skipped, 0 failed**. Fase ini menambah **45 tes sintetis**;
target regresi **840 total**, belum dikonfirmasi.

## Tujuan

Memulai pembangunan Answer Verification Engine tanpa langsung
mengaktifkan background worker atau internet. Ketika pengguna
memilih untuk mengaktifkan opsi, Satou dapat mengidentifikasi
**kandidat pernyataan faktual** dari *jawaban yang baru selesai*
dihasilkan Chat/Ollama, mode Fast, Gemini melalui `!cloud`, atau
jawaban riset web yang sudah lebih dahulu diizinkan.

Tahap ini hanya preview. Kalimat yang diusulkan:
- **belum memiliki evidence yang dipautkan**,
- **bukan** `knowledge_claims`, tidak memiliki Claim ID database,
- tidak boleh disebut valid, didukung, terbukti, atau independen,
- tidak dikirim untuk pencarian atau ekstraksi lanjutan,
- tidak menghasilkan status permanent atau skor akurasi.

## Cara kerja

1. Jawaban assistant harus **selesai sepenuhnya**.
2. Bila `SATOU_ANSWER_CANDIDATES_ENABLED=true`, fungsi
   deterministik `extract_answer_candidates` memeriksa
   maksimum 8.000 karakter dan 60 kalimat dari paling banyak
   150 baris output, tanpa memanggil LLM atau HTTP lagi.
3. Aturan *konservatif* memilih kalimat dengan kata kerja faktual
   dan jangkar tahun, angka/ukuran, atau entitas+lokasi.
   Sumber opinional, perkiraan, pertanyaan, referensi tidak
   jelas, blok kode, dan markup/tautan dilewati.
4. Maksimal **5 kandidat** disimpan sebagai string pendek di RAM
   selama **5 menit** sejak jawaban selesai.
5. Pengguna dapat **meminta preview secara manual**. Tidak ada
   penulisan file/SQLite atau permintaan izin web.
6. Saat jawaban baru dimulai, buffer lama dihapus. Saat voice
   dibatalkan/diputus sebelum selesai, buffer tidak di-commit.
   `/reset` dan `/answer-candidates-clear` menghapus preview.

## Default OFF (tidak mengubah .env aktual)

Contoh untuk pengujian setelah fitur divalidasi:

```dotenv
SATOU_ANSWER_CANDIDATES_ENABLED=true
```

Restart aplikasi setelah memodifikasi .env di komputer sendiri.
**Branch ini hanya menambah deklarasi di settings dan
.env.example**, tidak mengubah .env pribadi atau izin online.

CLI manual:

```text
/answer-candidates
/answer-candidates 3
/answer-candidates-clear
```

`/answer-candidates` menampilkan kandidat dari **jawaban
model/research TERAKHIR yang selesai di sesi itu**, maksimal 5.
Tidak menelusuri ulang riwayat, tidak memilih pesan lama dan
tidak menjalankan model untuk mengekstrak. Command tetap manual.

Contoh (kalimat sintetis, bukan hasil fact check):

```text
Kamu > Jelaskan sejarah Hollow Knight untuk PC
Satou [chat] > Hollow Knight dirilis pada 2017 untuk Windows.

Kamu > /answer-candidates
[Satou] Kandidat klaim dari jawaban LLM terakhir (chat; preview lokal saja).
  1. [UNVERIFIED, belum memiliki evidence] Hollow Knight dirilis pada 2017 untuk Windows
  Deteksi heuristik dapat melewatkan klaim atau salah memilih kalimat.
  Jawaban model bukan bukti sumber; ...
```

Jika model menjawab sesuatu yang tidak sesuai aturan heuristik,
Satou akan melaporkan "Tidak ditemukan kalimat faktual ...".
Ini **bukan** jaminan respons tidak mengandung klaim faktual.

## Batas privasi

- Opt-in sebelum mulai menangkap kandidat; tidak menyalin
  *seluruh* output model ke buffer kandidat.
- Pemeriksaan seluruh jawaban sebelum menyimpan fragmen:
  pola email, password/token/API key, nomor telepon,
  nomor identitas atau rekening, path Windows sensitif,
  dan karakter kontrol/Unicode bidi => **tolak seluruh preview**.
- Pemeriksaan bersifat heuristik. **Tidak menjamin semua bentuk PII
  terdeteksi**. Karena itu, hanya preview di RAM dan tidak ada
  penulisan/log baru atau layanan eksternal dari fitur ini.
- Status tidak dimasukkan ke Knowledge Store, research queue,
  memory personal, report, snapshot, maupun database lain.
  Catatan: aplikasi Satou masih dapat menyimpan transkrip chat
  melalui **fitur conversation_log lama** bila pengguna
  sebelumnya mengaktifkannya; fitur ini tidak mengubah log tersebut.
- Sanitasi menghindari output ANSI escape/bidi yang berisiko
  menyebabkan terminal menampilkan instruksi palsu.
- Saat jawaban baru gagal, dimatikan, atau streaming dibatalkan,
  preview lama tidak diwariskan sebagai respons saat ini.
- Satu objek `Assistant` tidak membagikan buffer dengan objek
  `Assistant` lain. Preview hilang setelah restart.

## Pengujian Windows (wajib)

```powershell
git fetch origin
git switch --track origin/feature/v5-16-answer-claim-candidates

python -m unittest discover -s tests -p "test_answer_candidates.py" -v
python -m unittest discover -s tests -v
```

Target 45 tes baru (tanpa skipped) dan **840 total**, dengan
kemungkinan tiga tes symlink Windows masih skipped.
Angka tersebut adalah **target, bukan hasil yang sudah lulus**.

Pengujian manual (setelah menyalakan flag secara sengaja):

```powershell
python main.py
```

1. Ketik pertanyaan yang menghasilkan jawaban faktual dari Qwen
   (contoh sejarah game, perangkat lunak atau teknologi).
2. Jalankan `/answer-candidates 5`; periksa apakah ada kandidat
   berlabel UNVERIFIED. Tidak semua jawaban wajib punya kandidat.
3. Jalankan `/answer-candidates-clear`; hasil preview harus kosong.
4. Coba ulang pada `python main.py --voice` dan batalkan
   stream dengan ESC. Tidak boleh menyimpan kandidat parsial.
5. Verifikasi `/search-usage` dan status Knowledge; perintah
   preview saja tidak boleh menambah kredit atau mengubah DB.

## Keterbatasan yang sengaja dipertahankan

- Ini **bukan** model ekstraksi semantik. Heuristik menuntut
  penanda spesifik, sehingga bisa melewatkan fakta yang valid;
  lebih aman melewatkan daripada mengarang klaim.
- Tidak otomatis menjalankan `/knowledge-extract` atau
  `/research-*`. Tidak menyimpan raw answer sebagai evidence.
- Tidak menghubungkan kandidat ke sumber web yang kebetulan
  disebutkan model. Pemilihan dan audit evidence harus
  dilakukan lewat pipeline terpisah yang terikat sumber.
- Belum ada background check, balasan kedua, notifikasi,
  penghentian job, atau automatic online request.
- Perubahan mode "adaptive", budget harian/bulanan dan
  standing online consent tetap dalam milestone terpisah.

## Tahap selanjutnya

**v5.16 Fase 2 — Background Local Verification Worker**
dimulai dari desain queue *bounded* serta kemampuan
mengaitkan kandidat dengan evidence lokal yang benar-benar
tersimpan (bukan output LLM). Sebelum mengeksekusi pekerjaan
otomatis, perlu pengujian privacy gate, scheduler cancel/timeout,
dedupe dan resource limit. Default tetap OFF.
