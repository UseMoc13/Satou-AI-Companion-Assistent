# Satou v5.14 — Fase 2: Evidence Audit Timeline & Research Recommendations

**Status:** branch eksperimen, belum merge dan belum diuji di Windows.
**Baseline v5.14 Fase 1:** 644/644 tes berhasil pada PC pengguna.

## Tujuan

Menjadikan assessment lokal dari Fase 1 lebih dapat ditindaklanjuti melalui
kronologi audit, rekomendasi deterministik, dan laporan gabungan di CLI.

Fase ini **bukan** fact verification, task scheduler, konektor web,
maupun promosi otomatis ke claim.status=supported/verified.

## Perintah baru

```text
/research-timeline CLAIM_ID [1-30]
/research-next-steps CLAIM_ID
/research-report CLAIM_ID [1-30]
```

Contoh:

```text
/research-timeline 13 15
/research-next-steps 13
/research-report 13 15
/research-assessment 13
/search-usage
```

Perintah tidak memerlukan izin manual, tidak menjalankan riset,
tidak mengakses Tavily/SerpApi, tidak memanggil Ollama/Gemini,
tidak membuat tabel/berkas laporan, dan tidak mengubah database.

Hanya dapat dijalankan dengan Knowledge Store + Atomic Claims aktif
serta file `satou_knowledge.db` yang **sudah ada**.

## Audit Timeline

Event hanya berasal dari klaim `candidate` yang melewati privacy
validation Fase 1, bersama evidence/URL yang **benar-benar tertaut**
pada klaim tersebut:

| Event | Waktu dan makna |
| --- | --- |
| `claim_recorded` | `knowledge_claims.created_at`: pencatatan kandidat klaim pada sistem lokal |
| `source_first_seen` | `knowledge_sources.first_seen_at`: URL pertama kali disimpan; **bukan** tanggal publikasi |
| `evidence_review` | `knowledge_evidence_reviews.reviewed_at`: penilaian lokal, `entails` / `contradicts` / `insufficient` |
| `provenance_annotation` | `knowledge_source_provenance.recorded_at`: versi anotasi manusia, tetap `manual_unverified` |
| `dependency_review` | `knowledge_source_dependency_reviews.reviewed_at`: versi keputusan manusia pada pasangan URL terkait |

Tidak ada kolom waktu pembuatan hubungan `knowledge_claim_evidence`,
jadi Satou **tidak mengarang tanggal** ketika evidence ditautkan.

Waktu ditampilkan sebagai UTC. Review/provenance yang tidak cocok
dengan fingerprint sumber terbaru diberi label `stale`.
Versi manusia yang telah digantikan diberi label `superseded`.
Review pasangan sumber yang edge-nya tak tersedia lagi dapat tampil
`stale_or_outside_window`; itu **tidak membuktikan dua sumber independen**.

## Batas pembacaan

- Maksimal **5 evidence** tertaut sesuai Unified Assessment Fase 1.
- Maksimal **40 URL terbaru** yang tertaut pada evidence yang diperiksa.
- Audit kandidat graph tetap menggunakan **20 URL tersimpan terbaru**.
- Timeline menampilkan **1–30 event**, default **15**.
- Maksimal **80 event dibaca per jenis review/anotasi**; jumlah event yang
  diketahui ditampilkan terpisah dari jumlah yang benar-benar dicetak.
- Timeline diurutkan dari event paling baru berdasarkan timestamp
  penyimpanan/review. Jika data terlalu banyak, tampil `CAKUPAN TERBATAS`.
- Beberapa pembacaan SQLite bukan snapshot transaksional global saat
  proses luar menyunting DB bersamaan; laporan adalah audit observasi.

Tidak menampilkan teks klaim, cuplikan sumber, query web, URL lengkap,
token, catatan anotasi atau data memori pribadi. Hanya ID, jenis
event, tanggal, kode keputusan yang di-allowlist, dan status historis.

## Research Gap Recommendations

`/research-next-steps` memetakan flag Fase 1 menjadi saran
**tanpa mengeksekusi perintah yang ditampilkan**:

| Flag | Saran |
| --- | --- |
| `needs_more_evidence` | Cari secara manual evidence primer lain; audit evidence tertaut |
| `possible_source_dependency` | Baca riwayat pasangan sumber yang menjadi kandidat |
| `human_review_required` | Periksa scope, label review dan anotasi lama |
| `audit_partial` | Tinjau keterbatasan cakupan; jangan simpulkan tidak ada edge |
| `independence_unconfirmed` | Jangan menyatakan sumber-sumber independen hanya karena tidak ditemukan edge |

Saran menyebut **perintah baca-saja**, seperti
`/research-evidence-audit CLAIM_ID` dan
`/dependency-review-show SOURCE_A SOURCE_B`. Tidak ada eksekusi
`/research-run`, perubahan research queue, izin otomatis atau tambahan
tagihan API.

## Unified Research Report

`/research-report CLAIM_ID [1-30]` menggabungkan:
1. Output assessment Fase 1 (flag, evidence yang tertaut, status review).
2. Timeline versi dan perubahan metadata.
3. Rekomendasi tindakan manusia yang tidak dijalankan.

**Laporan hanya dicetak di terminal, tidak diekspor ke disk**
pada fase ini. Semua ringkasan adalah diagnostik, bukan ringkasan
fakta yang sudah terverifikasi.

## Validasi Windows

Di terminal PowerShell, dari folder repository Satou:

```powershell
git fetch origin
git switch --track origin/feature/v5-14-audit-timeline-next-steps
python -m unittest discover -s tests -p "test_audit_timeline.py" -v
python -m unittest discover -s tests -v
python main.py
```

Kemudian di Satou:

```text
/research-timeline 13 15
/research-next-steps 13
/research-report 13 15
/research-assessment 13
/dependency-review-stats
/provenance-stats
/knowledge-stats
/knowledge-claim-stats
/knowledge-review-stats
/search-usage
```

**Target: 28 tes tambahan; total 672** (644 sebelumnya + 28).
Ini adalah **target, bukan pengujian Windows yang sudah berhasil**.

Pada baseline Claim #13 memiliki satu evidence tertaut, satu URL
Source #7 (Steam), dan penilaian lokal `entails`. Belum ada
provenance/review dependensi manual. Dengan demikian, timeline
diperkirakan menampilkan event pencatatan klaim, sumber pertama
disimpan dan satu evidence review; rekomendasi diperkirakan meminta
bukti tambahan serta menahan klaim independensi. Output aktual
perlu diperiksa dari PC pengguna.

Baseline database: 14 knowledge, 14 source URLs, 14 embeddings,
15 klaim, 15 review evidence, 10 pasangan kandidat graph, 0 anotasi
provenance dan 0 dependency review. Perintah audit tidak boleh
mengubah angka tersebut. Ledger web juga harus tetap Tavily 13,
SerpApi 2 bila belum ada pencarian lain.

## Catatan keamanan dan pengembangan selanjutnya

Tidak ada perubahan skema SQLite, sistem persetujuan, atau command
yang dapat mengubah data. Fase berikutnya dapat menambahkan ekspor
laporan hanya setelah desain privasi dan persetujuan ekspor disetujui,
tetap tanpa promosi klaim otomatis.
