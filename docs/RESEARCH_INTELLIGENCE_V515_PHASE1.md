# Satou v5.15 — Fase 1: Conversational Research Advisor

**Status:** implementasi eksperimen dalam branch terpisah, belum merge.
Baseline terakhir dari pengguna: **736 tes dijalankan**, **733 lulus**,
**3 skipped** karena keterbatasan izin symlink di Windows, **0 gagal**.

## Tujuan

Membawa kemampuan audit evidence v5.14 lebih dekat ke percakapan
Satou tanpa menjalankan tindakan otomatis. Pengguna tidak perlu
menghafal semua perintah `/research-*` jika hanya ingin mendapatkan
**ringkasan keterbatasan bukti** dari satu klaim kandidat yang sudah
memiliki **Claim ID numerik**.

Fase ini **tidak** mencari klaim berdasarkan topik/teks bebas,
melakukan fact-check otomatis, menyatakan suatu sumber independen,
memanggil model, memulai research job, atau mengizinkan web API.

## Aktivasi

Default **OFF**. Tambahkan ke `.env` lokal:

```dotenv
SATOU_RESEARCH_ADVISOR_ENABLED=true
SATOU_KNOWLEDGE_ENABLED=true
SATOU_KNOWLEDGE_CLAIMS_ENABLED=true
```

Restart Satou dengan `python main.py` atau `python main.py --voice`.

Contoh percakapan biasa (tanpa slash):

```text
cek bukti klaim 13
Apa kekurangan bukti untuk klaim nomor 13?
Apakah sumber klaim 13 independen?
Klaim 13 sudah cukup bukti belum?
Apakah klaim 13 benar?
```

Satou mengembalikan ringkasan lokal berlabel **UNVERIFIED**,
jumlah evidence tertaut dan review terkini, URL pada evidence yang
diperiksa, flag konservatif, dan maksimal tiga saran pemeriksaan.
Di akhir respons terdapat pilihan perintah manual
`/research-assessment 13` atau `/research-report 13 15`.
Tidak ada perintah yang dijalankan otomatis.

### Batas interpretasi

- Harus ada kata `klaim` atau `claim` diikuti ID angka positif
  eksplisit; menerima `klaim 13`, `klaim #13` dan
  `klaim nomor 13`.
- Kalimat tanpa ID, input terlalu panjang (lebih dari 220 karakter),
  instruksi yang tidak jelas, dan pertanyaan yang tidak terkait
  pemeriksaan evidence **tidak diambil alih**.
- Dua ID berbeda (`cek klaim 13 dan klaim 14`) menghasilkan
  petunjuk memilih satu klaim; Satou tidak menggabungkannya
  atau memilih ID pertama.
- Pecahan/rentang ID seperti `13/14`, `13.5` atau `13-14`
  tidak ditafsirkan sebagai ID tunggal yang valid.
- Override `!cloud` / `!local` / `!fast` dan semua perintah
  `/research-*` tetap mengikuti jalur eksplisit yang sudah ada.
- Mengucapkan nomor dengan kata (contoh `klaim tiga belas`),
  menyimpulkan ID dari percakapan sebelumnya, dan pencocokan
  klaim berbasis semantik **belum didukung** pada fase ini.
  Ini disengaja untuk mencegah salah memilih klaim.

## Integrasi chat dan voice

1. `Assistant.reply` memeriksa intent lokal pada jalur chat biasa
   sebelum pencarian memori, context RAG, dan pemanggilan LLM.
2. `Assistant.reply_stream` melakukan pemeriksaan sama untuk jalur
   streaming suara. Interupsi ESC tetap membatalkan output.
3. CLI `main` memprioritaskan intent v5.15 sebelum smart
   web router; pertanyaan audit dengan ID yang valid tidak
   berubah menjadi permintaan pencarian internet.
4. Output normal dibentuk dari `assess_claim` dan
   `recommend_next_steps` v5.14 menggunakan pemetaan
   kalimat lokal yang tetap, bukan teks yang dihasilkan model.

Untuk menjaga privasi, jalur advisor ini **tidak** menambahkan
prompt/respons ke history, log percakapan, atau personal memory.
Transkripsi voice yang sudah ditampilkan oleh voice engine tidak
dijadikan bukti faktual. Tidak ada auto-capture evidence.

## Perlindungan penyimpanan

Modul baru menggunakan adapter SQLite `mode=ro` dan
`PRAGMA query_only=ON`. Adapter memeriksa bahwa
`SATOU_DATA_DIR/satou_knowledge.db` benar-benar sudah ada,
lalu membaca melalui `_connect`. Tidak memanggil konstruktor
`KnowledgeStore` yang menjalankan `CREATE TABLE IF NOT EXISTS`,
sehingga tidak membuat FTS, trigger atau tabel apabila skema
legacy belum lengkap.

Sebelum merangkum suatu klaim, audit lama tetap menjalankan
validasi `status=candidate` dan `public_query_from_claim` untuk
melarang data pribadi. Kesalahan SQLite, tabel tidak lengkap,
klaim yang tidak tersedia/non-candidate/privat ditangani dengan
pesan umum; tidak ada raw claim, URL, snippet, secret atau
exception yang dicetak.

Untuk satu klaim:
- Batas audit = **5** evidence, **40** URL terkait evidence yang
  diperiksa, kandidat dependensi dalam jendela **20** URL terbaru.
- Label `entails` dari reviewer lokal **bukan** verifikasi fakta.
- Flag `independence_unconfirmed` berarti independensi **belum
  dibuktikan**, bukan berarti sumber sudah independen.
- Rekomendasi hanya panduan manusia; tidak memanggil
  `/research-run`, mengubah status klaim, atau membelanjakan
  kredit Tavily/SerpApi.
- Pertanyaan biasa tanpa intent jelas tetap masuk ke perilaku
  chat/voice sebelumnya. Saat opsi OFF, tidak ada perubahan
  pada alur percakapan lama.

## Pengujian Windows

Dari folder repo Satou:

```powershell
git fetch origin
git switch --track origin/feature/v5-15-local-research-advisor
python -m unittest discover -s tests -p "test_conversational_advisor.py" -v
python -m unittest discover -s tests -v
python main.py
```

**Target: 28 tes baru, 764 keseluruhan** (736 + 28).
Ini target, **belum merupakan hasil Windows yang dikonfirmasi**.
Tes symlink lama dapat tetap di-skip karena keterbatasan izin.

Pengujian manual yang dianjurkan:

1. Dengan flag OFF, ketik `cek bukti klaim 13`. Advisor tidak
   boleh aktif (chat biasa tetap berjalan).
2. Aktifkan flag v5.15 bersama Knowledge/Claims, lalu restart.
3. Ketik `cek bukti klaim 13`; seharusnya ada label
   `research-advisor` dan peringatan `UNVERIFIED`.
4. Ketik `Apa kekurangan bukti untuk klaim nomor 13?`;
   hasil berdasarkan **data klaim 13 yang sama**, tanpa LLM.
5. Ketik `cek klaim 13 dan klaim 14`; seharusnya tidak
   memilih klaim secara otomatis.
6. Pastikan `/research-assessment 13` masih berfungsi,
   lalu cek `/search-usage` dan `/knowledge-claim-stats`.

Berdasarkan hasil terakhir Claim #13 punya **1** evidence,
**1** URL, satu review lokal `entails`, dan flag
`needs_more_evidence` serta `independence_unconfirmed`.
Ini data baseline sebelumnya; bukan hasil percakapan
v5.15 yang sudah diuji. Model/kuota tidak boleh bertambah
karena perintah advisor.

## Tahap lanjutan yang belum termasuk

Fase berikutnya dapat mengembangkan pemilihan Claim ID secara
eksplisit dari daftar lokal, navigasi dialog bertahap, dan UI
companion. Namun tidak boleh otomatis mengeluarkan permintaan
internet atau menampilkan isi klaim pribadi tanpa izin.
