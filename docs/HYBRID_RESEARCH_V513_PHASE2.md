# Satou v5.13 Fase 2 — Manual Source Provenance Registry

**Experimental stacked branch; belum merge, belum diuji di Windows.**
Baseline v5.13 Fase 1: 537/537 tes lulus di Windows.

## Tujuan

Knowledge Store menyimpan satu atau beberapa **URL sumber** untuk setiap
cuplikan, tetapi hostname dan tanggal pertama disimpan tidak bisa
membuktikan penulis, penerbit, tanggal publikasi, asal kutipan, atau
independensi sumber. Fase 2 menambahkan **catatan manual yang belum
diverifikasi** untuk URL tertentu, dengan versi yang tidak menimpa
versi lama.

Tabel baru aditif di dalam `satou_knowledge.db`:

`knowledge_source_provenance` berisi `source_id` (foreign key ke
`knowledge_sources`), `version`, `publisher`, `author`,
`published_on`, `original_url`, `relationship`, `note`,
`method='manual_unverified'`, `source_fingerprint`, dan `recorded_at`.

Satu source ID adalah **URL record ID**, berbeda dari knowledge ID,
claim ID, evidence ID, dan research job ID.
Perintah `/research-evidence-audit CLAIM_ID` sekarang juga menampilkan
`source_id=` untuk URL pertama yang tertaut dengan evidence tersebut;
jika satu evidence mempunyai lebih dari satu URL, gunakan
`/provenance-list` untuk melihat seluruh Source ID.

- Perubahan ditambahkan sebagai **snapshot versi baru**; perintah
  tidak menimpa atau menghapus versi lama.
- Relasi yang diizinkan bersifat hipotesis:
  `unknown`, `possible_original`, `possible_reprint`,
  `possible_citation`. Tidak ada pilihan `verified` atau `independent`.
- Publisher, author, published_on **hanya anotasi pengguna**, tidak
  diambil otomatis dari URL atau cuplikan web.
- Tidak ada crawling, pemanggilan Tavily/SerpApi, Gemini, Ollama,
  background job, knowledge extraction, maupun fact promotion.
- Anotasi baru membutuhkan perintah eksplisit dan konfirmasi **YA**
  (huruf besar). `TIDAK`, `ya`, EOF, atau Enter tidak menyimpan.
- Source fingerprint mengikat anotasi ke URL+judul+knowledge ID. Jika
  sumber berubah, metadata sebelumnya diberi peringatan. Untuk
  mengoreksi sumber yang berubah, harus memasukkan semua enam field,
  dan yang tidak diketahui boleh `null`.

Riwayat **append-only melalui aplikasi**, bukan penyimpanan tamper-proof.
Jika URL record sumber dihapus langsung dari SQLite, anotasi ikut
terhapus oleh foreign key `ON DELETE CASCADE`. Tidak ada perintah CLI
hapus anotasi dalam fase ini.

## Pengaturan .env

Untuk mengaktifkan penulisan metadata:

`SATOU_PROVENANCE_MANUAL_ENABLED=true`

Default `false`. Perintah baca tersedia jika `SATOU_KNOWLEDGE_ENABLED=true`
dan tidak memerlukan flag anotasi. Restart Satou sesudah mengubah .env.

## Perintah

Jalankan `python main.py` lalu:

```text
/provenance-stats
/provenance-list 20
/provenance-show SOURCE_ID
/provenance-history SOURCE_ID 5
/provenance-annotate SOURCE_ID {"publisher":"Penerbit Contoh"}
```

**Ambil SOURCE_ID dari /provenance-list**, jangan gunakan angka 13
hanya karena ada Claim #13 atau Evidence #13.

Contoh untuk ID dari hasil list, misalnya ID 2:

```text
/provenance-annotate 2 {"publisher":"Penerbit Contoh","published_on":"2026-11-07","relationship":"unknown"}
```

Ini contoh sintaks, **bukan klaim** bahwa sumber mana pun diterbitkan
oleh organisasi tersebut atau pada tanggal itu. Isikan hanya setelah
pemeriksaan manual sumber.

Untuk menjadikan field belum diketahui di versi berikutnya:

```text
/provenance-annotate 2 {"published_on":null}
```

Field yang tidak disebut mempertahankan nilai sebelumnya selama
fingerprint sumber tidak berubah.

Jangan simpan data sensitif dalam field manual. Email, token,
kredensial, nomor panjang, dan path Windows yang terdeteksi ditolak.
`original_url` hanya menerima URL HTTPS publik tanpa query,
fragment, atau kredensial, dan tidak pernah diakses oleh program.

## Validasi Windows

```powershell
git fetch origin
git switch --track origin/feature/v5-13-manual-provenance-registry
python -m unittest discover -s tests -p "test_provenance_registry.py" -v
python -m unittest discover -s tests -v
python main.py
```

Di prompt Satou, perintah aman baca-saja:

```text
/provenance-stats
/provenance-list 20
/knowledge-stats
/knowledge-claim-stats
/knowledge-review-stats
/research-evidence-audit 13
/search-usage
```

Untuk menguji penolakan izin, setelah mengaktifkan flag manual dan
melihat Source ID dari list, jalankan:

```text
/provenance-annotate SOURCE_ID {"publisher":"Contoh Pengujian"}
```

Saat Satou meminta izin, ketik `TIDAK`. Lalu cek
`/provenance-stats` dan `/provenance-history SOURCE_ID 5`.
Tidak diperlukan menulis anotasi sungguhan untuk tes penolakan.

**Target keseluruhan 569 unit test** (537 sebelumnya + 32 baru),
bukan angka yang sudah diuji pada PC pengguna.

## Fase lanjutan

Integrasi metadata provenance ke audit bukti, pengelompokan
ketergantungan sumber dengan tinjauan manusia, pemeriksaan perbedaan
scope fakta (tahun/platform/region), dan keputusan eksplisit tanpa
promosi otomatis status klaim.
