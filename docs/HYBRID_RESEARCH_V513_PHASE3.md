# Satou v5.13 — Fase 3: Source Dependency Candidate Clustering

**Status:** branch eksperimen `feature/v5-13-source-dependency-clustering`, belum diuji di Windows, belum digabung. Baseline fase sebelumnya **569/569** tes lulus.

## Tujuan

Beberapa hasil web menampilkan deskripsi promosi Hollow Knight yang sangat mirip. Satou perlu menunjukkan *kemungkinan hubungan antar sumber*, tanpa menyatakan bahwa situs-situs itu terbukti menyalin, memiliki penerbit yang sama, atau saling mengonfirmasi secara independen.

Perintah baru:

```text
/provenance-clusters 20
```

Mengambil **paling banyak 20 URL tersimpan paling baru** dalam Knowledge Store, lalu memeriksa kandidat relasi secara **lokal, baca-saja**. Tidak ada pencarian internet, Ollama/Gemini, penambahan embedding, extraction, update claim.status, update review, ataupun tulis provenance. Perintah bekerja walau `SATOU_PROVENANCE_MANUAL_ENABLED=false`. `SATOU_KNOWLEDGE_ENABLED=true` tetap diperlukan.

## Sinyal pembentuk edge kandidat

- `same_knowledge_item`: dua URL menunjuk ke **knowledge item/excerpt yang sama**. Ini **satu** item bukti tersimpan; bukan dua konfirmasi independen.
- `shared_12_word_run`: dua cuplikan dengan knowledge item berbeda berbagi **12 kata berurutan** pada 180 token pertama, setelah normalisasi sederhana. Ini tanda redaksi yang digunakan ulang, bukan bukti penyalinan atau kesamaan penerbit.
- `manual_possible_reprint`: anotasi manual `possible_reprint` yang masih sesuai fingerprint sumber, dengan `original_url` yang secara unik cocok ke URL lain dalam sampel.
- `manual_possible_citation`: kondisi serupa untuk `possible_citation`. Ini hanya anotasi pengguna yang **belum diverifikasi**.

Hubungan `unknown` atau `possible_original` **tidak membentuk edge**. `original_url` yang tidak ditemukan dalam sampel atau ambigu karena beberapa versi URL yang sama **tidak** dipakai. Anotasi dengan fingerprint sumber lama juga **diabaikan**.

Hostname yang sama dicatat sebagai **peringatan konteks saja**, **bukan pembentuk klaster**. Contoh: sumber bertopik Arknights dan Hollow Knight dari Wikipedia tidak boleh dianggap saling bergantung hanya karena hostname sama. Label publisher dari anotasi juga bukan bukti independensi atau dependensi.

## Klaster yang aman ditafsirkan

Klaster adalah *connected component* pada graf indikasi. Jika ada edge A–B dan B–C, Satou mengelompokkan A,B,C untuk diperiksa bersama, **tetapi itu tidak berarti A–C memiliki hubungan langsung**. CLI menampilkan setiap pasangan edge dan alasan spesifik agar dapat diaudit manual. Tidak ada skor persentase dan tidak ada label `verified`.

Hasil mencantumkan Source ID dan hostname yang disanitasi, tanpa kutipan, title mentah, alamat URL lengkap, parameter query, anotasi note, atau data memori pribadi.

## Batasan

- Hanya 20 **URL terbaru**, bukan seluruh database ketika terdapat lebih dari 20. Laporan menandai audit parsial.
- Redaksi 12 kata bisa berupa boilerplate atau deskripsi umum. Ini **indikasi**, bukan verifikasi fakta.
- URL yang sama tetapi kontennya telah berubah bisa menghasilkan dua source record berbeda; target original_url ambigu **tidak** boleh dipilih secara otomatis.
- Keberadaan cluster **tidak** menghitung jumlah bukti independen atau memverifikasi klaim.
- Tidak ada relasi baru yang disimpan; fase berikutnya dapat menambahkan **peninjauan manusia** dengan persetujuan sebelum menulis metadata baru.

## Pengujian Windows

Di PowerShell pada folder proyek:

```powershell
git fetch origin
git switch --track origin/feature/v5-13-source-dependency-clustering
python -m unittest discover -s tests -p "test_source_clusters.py" -v
python -m unittest discover -s tests -v
python main.py
```

Di dalam Satou:

```text
/provenance-clusters 20
/provenance-stats
/provenance-list 20
/knowledge-stats
/knowledge-claim-stats
/knowledge-review-stats
/search-usage
```

**Target:** 20 tes baru, total **589 tes** (baseline 569 + 20), **belum dikonfirmasi di Windows**.

Pada baseline pengguna, ada 14 URL, 0 anotasi, 15 kandidat klaim, 15 reviews, 14 embeddings. Perintah ini tidak boleh mengubah angka tersebut. Ledger API Tavily 13 dan SerpApi 2 juga tidak boleh bertambah.

Perintah hanya membaca data lokal, sehingga tidak diperlukan menjalankan `/research-run`, `/knowledge-extract`, `/knowledge-review`, ataupun `/provenance-annotate`.

## File yang diubah

- `satou/research/source_clusters.py` — algoritma graf pasangan sumber, fingerprint check, bounded read-only SQL.
- `satou/tools/provenance_manager.py` — laporan CLI.
- `satou/cli.py` — `/provenance-clusters [1-20]` dan bantuan.
- `tests/test_source_clusters.py` — pengujian sintetis mandiri.
- `docs/HYBRID_RESEARCH_V513_PHASE3.md` — dokumen ini.

## Rencana setelah validasi

Tambah tampilan daftar antrian *manual human review* dan penolakan/approval hubungan sumber, dengan pencatatan versi tanpa menghapus revisi lama. Perubahan tidak akan otomatis mempromosikan status klaim.
