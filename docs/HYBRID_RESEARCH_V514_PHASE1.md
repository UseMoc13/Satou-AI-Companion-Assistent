# Satou v5.14 — Fase 1: Unified Evidence Assessment

**Status:** branch eksperimen, draft PR, BELUM dijalankan di Windows.
Baseline pengguna: v5.13 Fase 4, **619/619 tes OK**.

## Tujuan

Mengintegrasikan empat jalur audit:
1. Klaim kandidat serta evidence yang benar-benar tertaut (knowledge_claim_evidence).
2. Penilaian model/rule lokal yang masih sesuai fingerprint evidence terkini.
3. URL yang tertaut pada evidence dan metadata provenance manual yang tidak kedaluwarsa.
4. Indikasi dependensi antarsumber dan riwayat keputusan manusia.

Seluruh hasil **diagnosis**, bukan fact check, klaim benar/salah,
independensi sumber, ataupun perubahan status verified.

## CLI

```text
/research-assessment CLAIM_ID
```

Hanya membutuhkan:
`SATOU_KNOWLEDGE_ENABLED=true` dan
`SATOU_KNOWLEDGE_CLAIMS_ENABLED=true`. Tidak memerlukan Hybrid
Research Queue, izin anotasi, izin review manusia, atau web API.
Jika database belum tersedia, perintah **tidak membuat database baru**.

## Flag audit konservatif

| Flag | Makna |
| --- | --- |
| `needs_more_evidence` | Kurang dari dua evidence tertaut dengan review lokal terkini. Banyak URL untuk satu knowledge item tetap satu evidence. |
| `possible_source_dependency` | Ada pasangan edge langsung antara dua URL yang *keduanya* benar-benar tertaut pada klaim dalam jendela 20 URL terbaru. Tidak membuktikan penyalinan. |
| `human_review_required` | Terdapat masalah scope, review fingerprint lama/berbeda, metadata provenance stale, keputusan manual yang memerlukan tinjauan, atau review historis pada edge yang tidak terdeteksi lagi. |
| `audit_partial` | Sampel terpotong: lebih dari lima evidence, lebih dari empat puluh URL terkait, atau URL terkait di luar jendela klaster. |
| `independence_unconfirmed` | Tidak ada edge langsung dalam sampel. **Bukan bukti** sumber independen. |

Satu klaim dapat memiliki beberapa flag sekaligus; tidak ada
label verified/supported/independent otomatis.

## Batasan, privasi, keamanan

- Periksa status `candidate` dan validasi privasi
  `public_query_from_claim` sebelum melakukan penilaian.
- Maksimal **5 evidence**, **40 URL tertaut terbaru**, serta graph
  kandidat yang memeriksa **20 URL terbaru** di Knowledge Store.
- Hanya URL dengan knowledge ID yang ditautkan secara eksplisit ke
  klaim yang dapat membentuk pasangan laporan. Kemiripan dengan
  hasil pencarian yang tidak tertaut **tidak dihitung**.
- Anotasi provenance `manual_unverified` yang masih sesuai
  fingerprint hanya dilaporkan sebagai jumlah; penulis, penerbit,
  tanggal publikasi dan original_url tidak dicetak/dipercaya.
- Pasangan dengan review manusia menampilkan ID, fixed signal,
  keputusan terbaru, versi dan status stale. Keputusan
  `rejected_hypothesis` tidak membuktikan independensi dan
  tidak menghapus edge.
- Jika review lama masih ada tetapi edge sudah hilang, jumlah
  riwayat tanpa edge tetap dilaporkan agar tidak dilupakan.
- Hasil tidak memuat raw claim, cuplikan, URL lengkap/query
  string, identitas pengguna, atau catatan anotasi manual.
- **Baca-saja:** tidak membuat tabel baru, tidak mengubah claim.status,
  knowledge, evidence, review, provenance, research jobs, memori
  pribadi, ataupun search ledger.
- **Tidak ada HTTP, Tavily, SerpApi, Ollama, Gemini, atau
  background research**.
- Proses adalah pengamatan dari beberapa query lokal, bukan
  snapshot atomik lintas semua modul jika database dimodifikasi
  proses lain pada saat audit.

## Pengujian Windows

```powershell
git fetch origin
git switch --track origin/feature/v5-14-unified-evidence-assessment
python -m unittest discover -s tests -p "test_unified_assessment.py" -v
python -m unittest discover -s tests -v
python main.py
```

Di Satou:

```text
/research-assessment 13
/research-evidence-audit 13
/provenance-clusters 20
/dependency-review-stats
/provenance-stats
/knowledge-stats
/knowledge-claim-stats
/knowledge-review-stats
/search-usage
```

**Target tes: 644** (619 baseline + 25 tes baru), bukan hasil
pengujian yang sudah dikonfirmasi. Jangan merge PR sebelum validasi.

Database terakhir memiliki 14 URL tersimpan, 15 kandidat klaim,
15 review evidence, 10 edge kandidat, 0 anotasi provenance/manual
dependency review, Tavily 13 percobaan dan SerpApi 2 percobaan HTTP.
Angka tersebut seharusnya tidak berubah karena perintah assessment.

Dengan satu evidence yang tertaut pada Claim #13, flag
`needs_more_evidence` diharapkan muncul. Ini **prediksi** berdasarkan
snapshot sebelumnya; periksa output lokal untuk kondisi sesungguhnya.

## Fase berikutnya

Laporan timeline lintas modul, tinjauan manusia terhadap hasil
assessment, dan ekspor manual yang aman. Tidak ada keputusan atau
promosi klaim secara otomatis.
