# Satou Voice Engine v3.4 — Ollama token streaming + Piper

**Status:** Eksperimental pada branch `develop`. v3.3 tetap tersedia
sebagai fallback. Tidak ada perubahan pada Whisper base CPU int8, alokasi
GPU Qwen3.5 2B, model Piper ataupun jam sistem.

## Apa yang berbeda?

v3.3: **STT → Ollama menjawab lengkap → Piper memecah jawaban → suara**.

v3.4: **STT → Ollama mengalirkan token → buffer kalimat → Piper membuat
WAV → playback**. Generasi kalimat berikutnya dan playback dapat terjadi
secara bersamaan. Teks lengkap tetap dicetak di terminal ketika generasi
berhasil selesai dan audio diputar tanpa dibatalkan.

Piper tetap menggunakan CPU, dan Ollama tetap menggunakan GPU/CPU sesuai
konfigurasi Ollama. Piper model tetap dimuat sekali lalu disimpan di RAM.

## 1. Install / update

```powershell
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
```

Tidak diperlukan paket baru khusus streaming: permintaan Ollama memakai
NDJSON melalui Python stdlib.

## 2. Konfigurasi .env

```dotenv
SATOU_LLM_STREAMING=true
SATOU_TTS_BACKEND=piper
SATOU_TTS_CHUNKED=true
SATOU_TTS_CHUNK_CHARS=145
SATOU_PROFILE=true
```

Path `SATOU_PIPER_MODEL` tetap seperti konfigurasi Piper sebelumnya.

Untuk **mengembalikan jalur v3.3 tanpa perubahan kode**:

```dotenv
SATOU_LLM_STREAMING=false
```

Jika backend bukan Piper, atau `SATOU_TTS_CHUNKED=false`, voice akan
menggunakan jalur full-response lama, bukan streaming token.

## 3. Pengujian suara

```powershell
python main.py --voice
```

Tanyakan sesuatu yang membutuhkan beberapa kalimat, misalnya
"Jelaskan tiga fungsi utama Python untuk pemula secara singkat".

Log baru yang diharapkan:

```text
[Profile] STT: ...s
[Profile] Ollama first token: ...s
[Profile] Ollama-to-Piper first audio: ...s
[Profile] Live TTS chunk 1: synth=...s, playback=...s
[Profile] Ollama streaming complete: ...s, output=... tokens
[Profile] Live TTS chunks: .../...
[Profile] Live TTS elapsed: ...s
[Satou] Siap. F9 untuk bicara.
```

`Ollama-to-Piper first audio` dihitung sejak streaming dimulai, bukan
sejak tombol F9 ditekan. Ini meliputi waktu sampai kalimat pertama dapat
disintesis dan WAV siap, **bukan** waktu playback selesai.

Coba ESC ketika kalimat pertama sedang diputar. Playback harus berhenti
dan potongan yang sudah mengantre tidak boleh dibacakan.

## 4. Batasan dan keselamatan

- `ESC` menghentikan playback melalui flag pembatalan; iterasi Ollama
  dihentikan pada token berikutnya dan koneksi HTTP ditutup saat generator
  selesai. Permintaan HTTP yang sedang tertahan menunggu data tidak selalu
  bisa diputus seketika.
- Inferensi ONNX Piper yang sedang berjalan tidak dapat langsung
  diinterupsi. Thread menunggu chunk selesai sebelum menghapus WAV
  sementara (menghindari `WinError 32`).
- Riwayat percakapan hanya ditambah setelah event `done=true` dari
  Ollama. Respons yang terputus di tengah generasi **tidak disimpan**.
  Jika AI sudah selesai menghasilkan teks tetapi pengguna kemudian
  menghentikan playback, teks lengkap mungkin sudah tersimpan.
- Jika generator/HTTP gagal di tengah respons, audio yang sudah
  terputar tidak dapat ditarik kembali; Satou akan melaporkan kesalahan,
  bukan mengklaim jawaban tersebut lengkap.
- Waktu mulai suara bergantung pada kapan Ollama menghasilkan kalimat
  pertama; jawaban tanpa tanda baca dapat baru diputar setelah batas
  karakter atau stream selesai.
- Pygame masih dapat menimbulkan sedikit jeda antarpotongan.
- Kualitas Whisper/STT tidak diubah dalam tahap ini. Jika hasil
  pengenalan suara masih keliru sesekali, evaluasi ulang secara terpisah.

## 5. Troubleshooting

Jika streaming menghasilkan error, gunakan `SATOU_LLM_STREAMING=false`
dan ulangi voice mode untuk membandingkan dengan v3.3. Kirimkan log
`[Profile]`, pesan `Voice error` bila muncul, dan catatan apakah
kalimat pertama dimulai sebelum respons lengkap tersedia.

Sistem ini belum menjalankan perintah PC dari teks transkripsi.
