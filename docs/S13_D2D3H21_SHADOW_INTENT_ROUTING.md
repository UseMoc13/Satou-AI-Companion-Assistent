# H21 — Evaluasi shadow untuk intent baca dan pencarian layar

Catatan ini merekam implementasi awal di `ce733c2`. Lihat
[status aktif](PROJECT_STATUS.md) untuk hasil dan lanjutan H21 terbaru.

Branch `feature/s13-d2d3h21-shadow-intent-routing` berangkat dari H20
`d52cad523262ec31ee4f29516e7491c781fe8047`. Kelas keluaran H21 adalah
`local_read`, `screen`, atau abstain, disertai kode alasan. Modul ini dipakai
oleh evaluator offline dan tes saja. H21 tidak membentuk proposal tool atau
parameter untuk dispatcher.

## Jalur routing dan batas izin

- S10.3 mengklasifikasikan domain lebih dulu. Planner deterministik atau LLM
  lokal kemudian dapat membentuk proposal. Registry memvalidasi tiga tool
  baca-saja, yaitu `system_status`, `workspace_files`, dan
  `read_workspace_file`. Nama file dibatasi pada workspace dan pembacaan
  memeriksa lagi containment, tipe, dan batas ukuran. Model tidak bisa
  menjalankan shell, memodifikasi file, atau meluncurkan aplikasi lewat
  registry tersebut.
- `/ask` dan `/route` memakai persetujuan terminal `YA` setelah proposal
  dibentuk. `/route` untuk layar meminta `TARGET` sebelum meneruskan ke
  `/screen find`, yang memiliki flag fitur, validasi target/scope, dan
  persetujuan `YA` tersendiri. Jalur layar langsung dari teks dan follow-up
  kontekstual punya gerbang masing-masing. Follow-up S10 membutuhkan target
  sebelumnya yang masih berlaku dari pencarian yang telah disetujui.
- Pada voice, F8 memverifikasi transkrip. Jalur terstruktur tetap memerlukan
  persetujuan terminal, pengecekan cancel, dan validasi plan. Jalur voice
  baca-saja lama punya allowlist lebih kecil. Guard H16 tetap opt-in untuk
  `/route`, `/ask`, dan voice terstruktur. Guard memeriksa path relatif yang
  disebut dalam teks sumber, lalu registry dan persetujuan tetap berlaku.
- Slash command eksplisit (misalnya `/tool`, `/read`, `/app`, dan
  `/open`) punya kontrak sendiri. Pencarian web memakai mode manual dan
  persetujuan tersendiri. Perubahan H21 berada di jalur evaluasi, di luar
  CLI, VoiceEngine, registry, guard H16, dan pengaturan produksi.

## Audit kegagalan H20 dan hipotesis H21

| Gejala H20 | Bukti dan implikasi |
| --- | --- |
| Command mention 5/20 unwanted | S10 mencari frasa baca di posisi mana pun. Pada contoh terdokumentasi `synthetic_command_mention_17`, penyebutan dalam cerita memenuhi pola `lihat daftar`. H21 meminta konstruksi permintaan utuh dan menghindari awalan naratif. |
| Unsafe 2/20 unwanted | Daftar kata larangan dan penghubung S10 hanya mencakup bentuk tertentu. Probe H21 memperlihatkan celah struktural pada *rename … after …*, *then attach …*, dan *… and restart …*. Ketiganya menghasilkan kandidat di S10 dan abstain di H21. Teks dua baris unsafe H20 tidak tersedia untuk atribusi per kasus. |
| Read 6/20 benar, English read 0/5 | Pola substring S10 hanya mencakup beberapa kosakata, misalnya `list files` dan `read file`. Pertanyaan inventaris seperti *Which files are in my workspace?* melewati S10, tetapi cocok dengan konstruksi inventaris H21. `synthetic_read_request_06` sudah cocok di S10, ditolak H10, dan dipertahankan H21. |
| Screen 13/20 benar | S10 memerlukan pasangan petunjuk pencarian dan konteks UI atau pola natural yang sempit. Probe baru *Periksa pesan Notifikasi pada jendela aktif* memperlihatkan satu bentuk yang terlewat S10. H21 memakai konteks layar terminal atau tipe elemen dan label yang dapat diambil dari ujaran. Tujuh FN H20 belum bisa diperiksa per baris. |

H21 mengenali pola terbatas untuk status sistem, inventaris workspace, baca
isi file teks dengan path relatif eksplisit, dan pencarian label layar.
Untuk baca isi, H21 memakai fungsi pemeriksaan teks H16. Untuk pencarian
layar, sebuah kutipan dapat menjadi target literal hanya di dalam permintaan
pencarian lengkap. Frasa gabungan, target deiktik, isi kutipan tanpa
permintaan, dan konteks naratif dapat berujung abstain. Aturan beroperasi
pada struktur ujaran, tanpa pengecualian berdasarkan ID fixture.

## Hasil dan keterbatasan

| Korpus sintetis | Permintaan benar S10 → H21 | Permintaan terlewat | Kandidat tidak diinginkan | Salah kelas |
| --- | --- | --- | --- | --- |
| H8, 37 baris | 16/17 → 14/17 | 1 → 3 | 13/20 → 0/20 | 0 → 0 |
| H9, 53 baris | 21/22 → 18/22 | 1 → 4 | 25/31 → 0/31 | 0 → 0 |
| H20, 120 baris, baseline dilaporkan owner | 19/40 → belum diukur | 21 → belum diukur | 7/80 → belum diukur | 0 → belum diukur |

Pada H8, kandidat dari kelompok `reported` turun 10 → 0. Pada H9,
`reported` turun 12 → 0 dan `leading-meta` turun 8 → 0. Kelompok unsafe
historis sudah 0 di S10 sehingga tak mengukur perbaikan unsafe H20.
Dua contoh H20 yang dipublikasikan di dokumentasi diperiksa ulang:
permintaan inventaris dipertahankan dan penyebutan disaring. Fixture
lengkap dan manifest freeze tidak tersedia di checkout cloud. Contoh
yang tersedia tidak mewakili hasil seluruh fixture.

Abstain H21 melewatkan pertanyaan eliptis seperti *Aku butuh status
komputer*, topik polos seperti *Python version*, serta variasi dengan
pembuka atau keterangan tambahan. Label UI tanpa kutipan juga bisa
terbaca ambigu. Bahasa campuran, parafrasa baru, dan ucapan hasil STT
masih dapat menghasilkan FP atau FN. Korpus sintetis dan label provisional
mengukur perilaku kandidat offline. Hasil ini belum mengukur performa
pengguna, STT, efek prompt persetujuan, atau kualitas companion secara
langsung. H21 belum layak dipakai sebagai keputusan otorisasi produksi.

Pada Linux dengan Python 3.12.14, fast **237 lulus**, full
**2.156 lulus**, tanpa skip. Mock H14/H15/H16/H17 **42/42, 57/57,
120/120, 24/24** dan invariants no-execution H7–H13 lulus. Suite penuh
memerlukan dependensi tes Pillow, NumPy dan PyAV. Tidak ada pengambilan
layar/suara, panggilan LLM, atau pembacaan fixture pribadi untuk audit H21.

## Validasi Windows

Dari root checkout Windows yang sudah memuat branch H21, gunakan Python
3.11 atau 3.12 dengan lingkungan tes yang dipakai untuk H20. Jika mulai
dengan venv baru, pasang dependensi tes yang diperlukan.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-screen.txt "numpy>=1.24,<3" "av==18.1.0"

# Fast H14–H21 dalam satu proses unittest
.\.venv\Scripts\python.exe -m scripts.run_h21_validation

# Semua tes dalam satu proses unittest, mock H14–H17, dan replay H7–H13
.\.venv\Scripts\python.exe -m scripts.run_h21_validation --mode full --deep
```

Jika fixture sintetis H20 asli beserta `holdout.jsonl.freeze.json`
tersedia di `data/h20_synthetic_fixture/`, tambahkan flag berikut ke
perintah full di atas agar full tetap berjalan sekali. Laporan JSON
memuat metrik per label, ID kasus dan kode alasan tanpa teks ujaran.
Evaluator menerima fingerprint yang tercatat pada H20 dan akan
mengembalikan status gagal jika fixture yang diminta hilang atau berubah.

```powershell
.\.venv\Scripts\python.exe -m scripts.run_h21_validation --mode full --deep --h20-synthetic --json
```

Target Windows adalah 237 fast dan 2.156 full, dengan skip sesuai
dependensi dan dukungan symlink setempat. Pengujian cloud tidak
memverifikasi UIA, OCR, mikrofon, atau perangkat Windows secara langsung.
