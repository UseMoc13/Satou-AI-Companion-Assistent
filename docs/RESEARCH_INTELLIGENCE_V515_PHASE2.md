# Satou v5.15 — Fase 2: Context-Aware Research Dialogue

**Status:** branch eksperimen baru, belum merge dan belum
dijalankan pada PC pengguna. Dibangun di atas v5.15 Fase 1 (PR #11).
Baseline terakhir: **764 tes total, 761 lulus, 3 skipped, 0 failed**.

## Ringkasan

Sesudah Satou berhasil menjalankan audit eksplisit atas
`cek bukti klaim 13`, pertanyaan berikut seperti
`Apa kekurangannya?` atau `Apa langkah berikutnya?` dapat
memakai Claim ID #13 dari **konteks RAM yang sementara**,
tanpa mengulangi nomornya.

Fitur **tidak** menyimpan percakapan atau bukti baru,
tidak memanggil model, internet, scheduler atau tools;
hanya membaca metadata diagnostik klaim kandidat publik
dari SQLite yang sudah ada. Status tetap `UNVERIFIED`.

## Opsi baru — tidak aktif secara default

```dotenv
SATOU_RESEARCH_ADVISOR_ENABLED=true
SATOU_RESEARCH_DIALOGUE_ENABLED=true
SATOU_KNOWLEDGE_ENABLED=true
SATOU_KNOWLEDGE_CLAIMS_ENABLED=true
```

Nilai di atas merupakan *contoh konfigurasi jika suatu saat
pemilik PC memilih mengaktifkannya*, **BUKAN instruksi untuk
mengubah .env saat ini**. Fase 2 hanya menambahkan deklarasi
konfigurasi default-OFF ke `satou/settings.py` dan `.env.example`.
Branch ini tidak mengubah `.env` aktual atau membuat grant internet.

Fase 1 tetap berjalan biasa bila `SATOU_RESEARCH_DIALOGUE_ENABLED=false`.

## Contoh alur chat / streaming voice

```text
Kamu > cek bukti klaim 13
Satou [research-advisor] > Audit lokal klaim #13 (UNVERIFIED) ...

Kamu > Apa kekurangannya?
Satou [research-advisor] > Audit lanjutan klaim #13:
  UNVERIFIED ... [flag/peringatan dari audit lokal]

Kamu > Apa langkah berikutnya?
Satou [research-advisor] > Audit lanjutan klaim #13:
  UNVERIFIED ... [saran manual dari rule engine]

Kamu > Bagaimana sumbernya?
Satou [research-advisor] > Audit lanjutan klaim #13:
  UNVERIFIED ... [evidence vs URL + keterbatasan independensi]
```

Penanganan eksplisit *selalu* membutuhkan ID numerik.
Fase 2 hanya mengenali daftar follow-up pendek yang persis,
dengan empat jenis: kekurangan, langkah berikutnya, sumber,
dan status. Kalimat panjang, topik/identitas lain, klaim baru
tanpa ID, perintah slash, atau override `!local`/`!cloud`/
`!fast` tidak menumpang konteks diam-diam.

## Aturan sesi

- Konteks disimpan hanya dalam `ResearchDialogueSession`
  per instance `Assistant`: satu **Claim ID numerik**
  dan satu timestamp monotonic.
- **TTL 300 detik** sejak audit eksplisit/follow-up berhasil.
  Setelah timeout, satu follow-up yang relevan mendapat pesan
  "konteks kedaluwarsa"; tidak menjalankan model maupun HTTP.
- Pergantian topik, ID invalid/non-candidate/privat,
  dua ID eksplisit sekaligus, slash command,
  explicit model override dan jawaban web
  akan menghapus konteks yang lama.
- ID baru menggantikan ID lama hanya setelah audit yang
  sah dan lengkap. Tidak menerima klaim dengan status
  non-`candidate` atau berisi data privat.
- Alur streaming suara **baru mengingat ID setelah output
  selesai di-yield tanpa cancel**. Jika ESC membatalkan,
  tidak ada konteks baru yang di-commit.
- Tak ada kutipan klaim, nama sumber, excerpt, URL, notes,
  transkrip user, ID eksternal, atau jawaban LLM di state.
  Tidak ada persistensi restart.

## Batas privasi

Fase 2 memanfaatkan fungsi `assess_claim` (v5.14),
`recommend_next_steps`, serta adapter SQLite
`mode=ro` + `PRAGMA query_only=ON` dari Fase 1.
Seluruh respons dibentuk dari fixed labels, bounded counts,
dan rekomendasi yang sudah didefinisikan aplikasi.
Maksimal 5 evidence, 40 URL, dan jendela kandidat
20 sumber. Banyak URL bukan bukti independensi.
Tidak membuat DB baru atau tabel tambahan.

## Pengujian

31 tes di `tests/test_research_dialogue.py` mencakup:
strict follow-up grammar; local-only metadata; TTL,
clock rollback, ID ambigu; switching topic (termasuk web router); explicit
`!local` override; stream cancel; no history/log;
input privat/non-candidate; missing DB; beda
Assistant instance; dan CLI smart web router bypass.

```powershell
git fetch origin
git switch --track origin/feature/v5-15-research-dialogue-session
python -m unittest discover -s tests -p "test_research_dialogue.py" -v
python -m unittest discover -s tests -v
```

**Target tes: 31 tes baru; 795 total (764 + 31)**.
Hasil aktual masih memerlukan konfirmasi dari PC Windows.
Tiga tes symlink terdahulu dapat tetap skipped.

## Tahap berikutnya

Baca `docs/ANSWER_VERIFICATION_ROADMAP_V516.md`.
Urutan utama: ekstraksi candidate claim dari jawaban (manual/local
dulu), background local worker berbatas, izin online berjangka
dan budget secara eksplisit, kemudian adaptive answer routing
dan antarmuka koreksi. Tidak ada izin pencarian otomatis
dari branch fase ini.
