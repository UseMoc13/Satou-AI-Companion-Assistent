# SATOU v5.10.1 — Evidence Review Reliability & Structured Output

## Kondisi awal

SATOU v5.10 tahap pertama **lulus 432/432 tes Windows**, termasuk
26/26 tes Evidence Review. Database pengujian langsung berisi
15 kandidat klaim, 15 tautan bukti, 4 review tersimpan dari aturan
Python (`insufficient/unsupported_anchor`) dan 11 pasangan pending.
Dua pemanggilan Qwen lokal sebelumnya gagal menghasilkan review
yang dapat disimpan. Tidak ada status klaim yang dipromosikan.
Tavily tetap 12 dan SerpApi tetap 2 percobaan HTTP.

Masalahnya: panggilan Ollama sebelumnya hanya meminta format JSON
lewat prompt, bukan `format` JSON Schema pada API. Semua jenis error
juga hanya dihitung sebagai gagal tanpa alasan khusus. Kita belum
mengetahui penyebab sebenarnya dari dua kegagalan Qwen terdahulu.

## Perubahan v5.10.1

1. `satou/providers/ollama.py`: parameter keyword-only opsional
   `format_schema` pada `Ollama.chat()`. Jika ada, dikirim sebagai
   `format` ke endpoint localhost `/api/chat`. Tanpa parameter,
   payload panggilan biasa tetap seperti sebelumnya. `think=false`
   tetap berlaku. Tidak ada provider eksternal.

2. `satou/memory/evidence_review.py`: JSON Schema membatasi
   `verdict` menjadi `entails`, `contradicts`, atau
   `insufficient`, dengan `reason_code` di daftar tetap dan
   `additionalProperties=false`. Validasi Python tetap memeriksa
   kecocokan pasangan verdict/reason, serta menolak skor confidence,
   status `verified` dan kunci tambahan. Ollama JSON Schema
   membantu format; **tidak menjamin penalaran model benar**.

3. Saat perintah manual `/knowledge-review` gagal karena
   `invalid_json` atau `invalid_schema`, lakukan maksimal
   **satu retry lokal** dengan sumber dan klaim yang sama, plus
   instruksi perbaikan format. Respons mentah sebelumnya **tidak**
   disisipkan dalam prompt retry. Jika retry juga gagal, pasangan
   tetap pending. `model_error`, `storage_error`,
   `stale_evidence`, dan hasil `insufficient` tidak memicu
   retry format. Tidak ada model fallback otomatis.

4. Tabel SQLite baru
   `knowledge_evidence_review_failure_reasons` hanya menyimpan
   ID tautan bukti, model, fingerprint konten, kode alasan tetap,
   dan jumlah kegagalan. Tabel hitungan kegagalan lama dipertahankan.
   Percobaan lama yang tidak memiliki kode ditampilkan sebagai
   `legacy_unknown`, **bukan** direkonstruksi secara spekulatif.

5. Perintah `/knowledge-review-diagnostics` hanya menampilkan
   agregat, tidak mengungkap teks sumber, respons model, URL atau
   isi exception. `/knowledge-review` juga menampilkan
   `format_retries`, `format_recovered` dan alasan kegagalan
   per batch tanpa membocorkan konten.

**Semua kandidat dan empat review lama tetap berada di database
Knowledge Store, tidak dihapus atau ditulis ulang.** Review yang
sudah selesai tidak dipanggil ulang untuk model/fingerprint yang
sama. Semua klaim tetap `candidate`; label `entails`
adalah *assessment* lokal, bukan kebenaran sumber.

## Konfigurasi .env

```dotenv
SATOU_KNOWLEDGE_ENABLED=true
SATOU_KNOWLEDGE_CLAIMS_ENABLED=true
SATOU_KNOWLEDGE_REVIEW_ENABLED=true
SATOU_KNOWLEDGE_REVIEW_MODEL=qwen3.5:2b
SATOU_KNOWLEDGE_REVIEW_FORMAT_RETRY=true
```

Nilai `SATOU_KNOWLEDGE_REVIEW_FORMAT_RETRY=false` mematikan
pemanggilan ulang format. Semua operasi review tetap manual,
melalui `/knowledge-review [1-5]` (default 3).

Jika Ollama versi lokal belum mendukung JSON Schema pada `format`,
penilaian akan gagal dengan kategori `model_error`, tanpa
memaksa output menerima format bebas, membocorkan error, atau
menjalankan cloud diam-diam. Periksa versi Ollama lokal apabila
kategori tersebut mendominasi.

## Uji Windows

```powershell
git switch develop
git pull origin develop

python -m unittest discover -s tests -p "test_evidence_review_reliability.py" -v
python -m unittest discover -s tests -p "test_evidence_review.py" -v
python -m unittest discover -s tests -v

python main.py
```

Basis yang sudah diverifikasi: **432 tes**. Ada **32 tes baru**
untuk v5.10.1, sehingga target suite penuh **464 tes**,
belum diverifikasi di mesin Windows pengguna.

Di prompt `Kamu >`:

```text
/knowledge-claim-stats
/knowledge-review-stats
/knowledge-review-diagnostics
/knowledge-review 3
/knowledge-review-stats
/knowledge-review-diagnostics
/knowledge-reviews 20
/search-usage
```

Review berisi lebih dari satu pasangan per klaim jika klaim
memiliki beberapa sumber yang berbeda. Banyaknya `model_calls`
menghitung panggilan Ollama termasuk retry; `attempted`
menghitung pasangan yang dipilih, bukan permintaan jaringan.

Target kualitatif: review untuk klaim seperti #9
(`action-adventure` dari kutipan refleks) seharusnya cenderung
`insufficient`, sedangkan #13 (Steam menyebut eksplisit
2D action adventure) seharusnya cenderung `entails`.
**Ini ekspektasi evaluasi, belum jaminan hasil Qwen 2B.**
Audit sumber tetap diperlukan. Empat penilaian aturan sebelumnya
harus tetap tersedia dan tidak berubah.

## Perbandingan 2B vs 4B (opsional)

Jika tersedia model lokal `qwen3:4b`, ubah:
`SATOU_KNOWLEDGE_REVIEW_MODEL=qwen3:4b`, restart SATOU,
dan ulangi batch review untuk membandingkan hasil. Hasilnya
terpisah per model dan tidak menghapus penilaian versi 2B.
Model yang lebih besar memakai RAM/VRAM dan waktu lebih banyak.

Gunakan data sintetis/publik untuk menguji; jangan membagikan
DB memori pribadi maupun API key. Tidak ada pencarian web,
cloud, background task, training atau fact promotion pada
v5.10.1.

## Roadmap

**Berikutnya setelah tes Windows dan uji respons Qwen langsung:**
v5.10 tahap kedua — perbandingan fakta lintas sumber,
kontradiksi semantik, pemisahan entitas/region/tanggal/versi,
penilaian kredibilitas sumber dan keputusan terpisah yang
dapat diaudit. Tidak boleh otomatis mempercayai klaim
hanya karena model atau dua situs setuju.
