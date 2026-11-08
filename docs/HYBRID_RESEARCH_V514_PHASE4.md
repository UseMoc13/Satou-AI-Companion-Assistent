# Satou v5.14 — Fase 4: Research Snapshot Comparison

**Status:** branch eksperimen, belum merge, belum dijalankan di Windows.
Baseline dari pengguna: **703 tes dijalankan pada Fase 3, 702 lulus, 1 skipped, 0 failed**.

## Tujuan

Membandingkan **dua snapshot audit JSON** yang sudah disimpan pada fase 3,
dengan Claim ID yang sama, tanpa membaca ulang database Knowledge Store,
menghubungi web/LLM, membuat file baru, atau menyimpulkan kebenaran klaim.

Semua hasil adalah **perbedaan metadata diagnostik yang tersimpan**,
bukan perubahan fakta di dunia nyata. File Markdown tetap untuk dibaca
manusia, **tidak diparse oleh pembanding** agar skema input tetap ketat.

## Perintah CLI

```text
/research-snapshot-list [1-20]
/research-snapshot-compare OLD.json NEW.json
```

`/research-snapshot-list 20` hanya menampilkan paling banyak 20
nama file JSON, diurutkan berdasarkan timestamp pada nama file.
Tanda `hash_dan_skema_cocok` berarti konsistensi internal file,
bukan legitimasi penerbit, validasi fakta atau otentisitas file.

`/research-snapshot-compare` harus menerima **nama file JSON saja**,
bukan path lengkap, glob, relative path, URL, JSON tempelan,
atau nama file Markdown. Copy nama persis dari
`/research-snapshot-list`, letakkan snapshot lebih lama sebagai
argumen pertama dan yang lebih baru sebagai argumen kedua.

File hanya dibaca dari direktori lokal tetap:

```text
SATOU_DATA_DIR/research_reports/
```

Fitur **tidak membutuhkan** `SATOU_RESEARCH_EXPORT_ENABLED=true`
karena bukan operasi tulis; flag ekspor tetap memerlukan izin `YA`
untuk *membuat* snapshot baru. Pembandingan tidak memunculkan prompt.

## Apa yang dibandingkan

- Flag Phase 1 yang bertambah/hilang (contoh `human_review_required`).
- Jumlah evidence tertaut, URL terkait, status provenance dan cakupan klaster.
- Evidence ID yang muncul/tidak muncul pada sampel bounded,
  perubahan verdict lokal, scope warning, stale reviews, dan jumlah URL.
- Pasangan sumber secara langsung, sinyal heuristik, keputusan review
  manusia, nomor versi dan stale status.
- Total/displays/omissions dalam timeline, event historis yang
  terlihat di masing-masing file, dan perubahan status/diagnostic.
- Kode rekomendasi pemeriksaan yang bertambah atau hilang.

Perbandingan tidak mengecek apakah dua bukti sungguh independen,
tidak memanggil pemroses klaim atau mempromosikan status
`candidate` menjadi `verified` atau `supported`.

**Pembatasan semantik:**
- Event "absent in later bounded snapshot" **tidak berarti**
  event dihapus dari SQLite. Timeline bisa memuat hanya 1–30
  event terbaru, sehingga event lama keluar dari tampilan.
- File dengan hash sama tetapi waktu ekspor berbeda dilaporkan
  `identik` pada **isi audit tersaring** saja.
- Ketika ada data di luar sampel audit, hasil memuat peringatan
  `CAKUPAN TERBATAS`: 5 evidence, 40 URL, jendela klaster 20 URL,
  dan jumlah timeline yang dipilih dapat membatasi interpretasi.
- Aturan penilaian dapat berubah di versi aplikasi mendatang;
  fase ini hanya menerima skema `satou.research.audit.v1`.

## Validasi file dan keamanan

Pembanding menolak sebelum menampilkan data:
- nama file tidak cocok pola keluaran generator, path traversal,
  link simbolik file/direktori, file non-regular dan file berukuran
  lebih dari 64 KiB;
- JSON rusak, bukan UTF-8, key duplikat, field tambahan
  (termasuk klaim mentah atau catatan pribadi), tipe tidak valid,
  kode yang bukan anggota allowlist;
- ketidakcocokan schema v1, status selain `unverified`,
  tanggal/Claim ID pada nama file yang berbeda dari isi,
  atau hash konten canonical yang tidak cocok;
- ID klaim berbeda, file yang sama, atau urutan terbalik.

**SHA-256 dapat dihitung ulang oleh siapa pun.** Itu hanya
pemeriksaan konsistensi internal dan bukan tanda tangan digital.
File JSON yang direkayasa dengan hash baru **tidak dapat dianggap
asli**. Pembanding tidak mengklaim membuktikan otentisitas.

Daftar folder dibatasi **500 entri** untuk mencegah scanning tidak
terbatas, dan menandai ketika hasil parsial. Setiap laporan perbandingan
menampilkan maksimal **40 baris perubahan**, serta menghitung sisanya.

Tidak membuka file di luar direktori tetap, tidak menampilkan raw
JSON, tidak menyimpan ulang hasil perbandingan, tidak menyunting
snapshot, tidak membuat SQLite, tidak mengirim data ke jaringan.

## Pengujian Windows

```powershell
git fetch origin
git switch --track origin/feature/v5-14-research-snapshot-comparison
python -m unittest discover -s tests -p "test_snapshot_compare.py" -v
python -m unittest discover -s tests -v
python main.py
```

**Target pengujian: 32 tes baru, 735 total** (703 + 32).
Ini target, **bukan hasil tes Windows yang telah dikonfirmasi**.
Tes symlink mungkin di-*skip* pada Windows tanpa hak membuat link.

Pengguna saat ini memiliki satu snapshot JSON untuk Claim #13 dan
satu Markdown. Untuk mencoba perbandingan dengan **dua JSON**:

1. Pastikan fitur ekspor aktif hanya saat akan menulis.
2. Jalankan `/research-export 13 json 15` dan ketik `YA`.
3. Jalankan `/research-snapshot-list 20`, lalu pilih dua filename
   JSON ber-Claim #13, **yang lama dahulu**.
4. Jalankan `/research-snapshot-compare OLD.json NEW.json` dengan
   kedua nama file lengkap (tanpa direktori).
5. Jika data audit belum berubah, seharusnya dilaporkan
   `Konten audit tersaring: identik`.
6. Bandingkan `/search-usage`, `/knowledge-stats` dan
   `/knowledge-claim-stats`. Operasi compare tidak boleh
   menambah kredit API atau mengubah database.

File Markdown Fase 3 **tidak dapat dibandingkan langsung**,
walau SHA-256 yang tercantum sama dengan JSON.

## Dependensi dan status

PR Fase 4 ini berbasis branch Fase 3
`feature/v5-14-research-audit-export` (draft PR #9),
yang berurutan di atas #8, #7, #6, #5, #4, #3, #2.
Tidak ada merge otomatis ke `develop`.

Tahap selanjutnya dapat mempertimbangkan perbandingan *batch*
klaim dengan izin dan perlindungan privasi yang sama.
