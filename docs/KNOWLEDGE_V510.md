# SATOU v5.10 — Tahap 1: Local Evidence Entailment

**Baseline Windows terkonfirmasi:** SATOU v5.9.4 lulus **406/406**
unit tests (24/24 diagnostics dan 30/30 atomic claims). Data lokal
terakhir berisi 10 web evidence excerpts, 10 embeddings, 15 kandidat
klaim, 9 dari 10 sumber telah diekstrak; empat klaim lama (#2, #3,
#4, #6) ditandai audit mekanis. Tavily 12 dan SerpApi 2 permintaan
HTTP tercatat, tidak berubah selama tes lokal.

Tahap v5.10 ini hanya membuat *assessment of evidence*:
apakah **satu kutipan** tampak mendukung, bertentangan, atau belum
cukup mendukung **satu klaim**. Ini **BUKAN** konfirmasi bahwa
sumbernya benar atau tepercaya; tidak ada status fakta yang berubah.

## Implementasi

- `satou/memory/evidence_review.py` menambahkan tabel independen
  `knowledge_evidence_reviews` ke `satou_knowledge.db`; tabel
  claim, source, embeddings, FTS5 dan memori pengguna tetap utuh.
- Satu penilaian berlaku untuk satu *claim-evidence link*, satu
  reviewer model lokal, dan satu SHA-256 fingerprint dari versi
  isi klaim serta sumber. Permintaan berulang melewati assessment
  yang sudah tersimpan. Jika sumber berubah, penilaian baru
  dibuat tanpa menimpa riwayat penilaian sebelumnya.
- Kode menandai bukti yang tidak muncul persis di sumber sebagai
  `insufficient/quote_not_in_source`, anchor ambigu sebagai
  `insufficient/unsupported_anchor` dan kata-kata opini
  subjektif tertentu sebagai `insufficient/subjective_opinion`.
  Tidak ada Ollama call untuk contoh yang disaring aturan tersebut.
- Untuk kandidat lainnya, panggil Ollama localhost sekali per
  pasangan dengan prompt terikat dan output JSON ketat:
  `{"verdict":"entails|contradicts|insufficient","reason_code":"..."}`.
  Nilai `contradicts` membutuhkan bukti penyangkalan eksplisit;
  informasi yang tidak disebut bukan bukti pertentangan.
- `entails` dari model tetap sebuah *model judgement*, bukan
  fakta yang telah divalidasi, bukan penilaian kredibilitas URL,
  dan bukan izin untuk mempromosikan klaim ke `supported`.
- JSON salah, model offline atau SQLite error: penilaian gagal,
  pasangan tetap pending untuk dipanggil manual lagi.
  Tabel tambahan `knowledge_evidence_review_failures` hanya menyimpan
  hitungan kegagalan per bukti/model/versi. Pasangan yang belum dicoba
  didahulukan agar satu sumber gagal tidak menghalangi semua kandidat.
  Gagal tidak berarti dihapus atau ditandai selesai.
  Tidak ada fallback cloud, pencarian internet, atau retry liar.
- Perintah manual:
  `/knowledge-review [1-5]` (default 3);
  `/knowledge-review-stats` (ringkasan per model);
  `/knowledge-reviews [1-20]` (penilaian beserta claim ID dan URL).
- Seluruh fitur **OFF** secara default dan tidak dijalankan sebagai
  background task. Review tidak mempelajari atau mengubah bobot Qwen.

## Setup Windows

Setelah update branch `develop`, jalankan:

```powershell
git switch develop
git pull origin develop
python -m unittest discover -s tests -p "test_evidence_review.py" -v
python -m unittest discover -s tests -v
```

Pengujian sebelumnya 406/406. Ada **26 regression tests baru**,
sehingga target full suite sekarang **432**, menunggu validasi
Windows terbaru. Semua tes baru memakai fake Ollama dan database
SQLite sementara; tidak memerlukan API key atau koneksi web.

Tambahkan ke private `.env` (jangan unggah API key atau database
pribadi ke GitHub):

```dotenv
SATOU_KNOWLEDGE_ENABLED=true
SATOU_KNOWLEDGE_CLAIMS_ENABLED=true
SATOU_KNOWLEDGE_REVIEW_ENABLED=true
SATOU_KNOWLEDGE_REVIEW_MODEL=qwen3.5:2b
```

Model `qwen3.5:2b` yang sebelumnya digunakan dapat dipakai untuk
pengujian awal. Model 4B opsional jika sudah terpasang; saat nama
model diubah, setiap model menyimpan penilaian terpisah.
Tidak ada pengiriman kutipan ke Gemini/cloud secara otomatis.

```powershell
python main.py
```

Masukkan **di dalam SATOU**:

```text
/knowledge-claim-stats
/knowledge-review-stats
/knowledge-review 3
/knowledge-review-stats
/knowledge-reviews 20
/knowledge-review 3
/knowledge-claim-audit 20
/search-usage
```

Interpretasi: `reviewed` adalah total penilaian historis untuk
model tersebut; `pending` adalah pasangan saat ini yang belum
memiliki penilaian terhadap versi bukti yang ada. Jika satu klaim
memiliki dua kutipan berbeda, jumlah assessment bisa lebih banyak
daripada jumlah klaim. Nilai `entails` hanya perkiraan dukungan
*di dalam kutipan* dan tidak boleh dijadikan jawaban fakta tepercaya.

## Evaluasi kualitas yang diharapkan

Periksa contoh dari dataset lama jika klaim masih tersimpan:

- Klaim #3 / #4 (Global/CN serta event yang tidak bersumber) sebaiknya
  dinilai `insufficient` oleh pemeriksaan aturan, **tanpa
  memanggil model**. Aturan ini tidak selalu mampu menemukan
  semua kesalahan fakta.
- Klaim #8 (Hollow Knight sebagai masterpiece) sebaiknya dinilai
  sebagai opini, bukan bukti kebenaran objektif.
- Klaim #9 (genre action-adventure dari kutipan tentang refleks)
  seharusnya `insufficient` jika Qwen memahami relasi maknanya.
  **Belum dijamin** sampai dites langsung.
- Klaim #13 (Steam secara eksplisit menyebut 2D action adventure)
  berpeluang `entails`, tetapi labelnya tetap bukan verifikasi
  kebenaran sumber.

Penyimpanan review tidak menghapus 15 klaim lama atau URL-nya.
Sistem tidak menyamakan dua sumber yang menyalin satu artikel sebagai
dua bukti independen. Penilaian lintas sumber dan deteksi konflik
baru akan ditangani pada **v5.10 tahap 2**.

## Keterbatasan

Model lokal 2B dapat salah menginterpretasikan hubungan sebab-akibat,
negasi, cakupan tanggal, dan klaim dengan beberapa anak kalimat.
Aturan mekanis juga dapat menandai klaim valid sebagai
`insufficient`. Bahkan kesepakatan beberapa model tidak membuktikan
kebenaran sumber. Menggabungkan hasil tanpa verifikasi manusia,
mencari sumber baru secara otomatis, memberi skor kredibilitas pasti,
atau mempromosikan klaim menjadi kebenaran adalah di luar tahap ini.

**Berikutnya:** validasi multi-sumber, entity/region/time scope,
konflik semantik, penilaian keandalan sumber, persetujuan khusus
untuk kemungkinan pemeriksaan cloud, dan prosedur revisi yang
dapat dibatalkan.
