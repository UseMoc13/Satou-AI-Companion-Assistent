# Piper TTS — Setup Windows untuk Satou 2.0

**Tujuan:** suara Bahasa Indonesia lokal tanpa ketergantungan Edge-TTS/Bing.
Piper dijalankan di **CPU**, sedangkan RTX 3050 4 GB tetap diprioritaskan
untuk model Qwen3.5 2B di Ollama.

## 1. Ambil perubahan

```powershell
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git switch develop
git pull origin develop
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-piper.txt
```

Jika virtual environment belum tersedia, buat dahulu dengan
`py -3.12 -m venv .venv`. Periksa paket dengan:
`python -m pip show piper-tts`.

## 2. Dapatkan voice Indonesia

Model rekomendasi: **id_ID-news_tts-medium**, dua file berikut harus
berada dalam folder yang sama:

- `id_ID-news_tts-medium.onnx` (model, ~63 MB)
- `id_ID-news_tts-medium.onnx.json` (konfigurasi, ~5 KB)

Model resmi: https://huggingface.co/rhasspy/piper-voices/tree/main/id/id_ID/news_tts/medium

Unduh kedua file dari halaman tersebut, lalu tempatkan misalnya di:

```text
Satou-AI-Companion-Assistent/
  models/
    piper/
      id_ID-news_tts-medium.onnx
      id_ID-news_tts-medium.onnx.json
```

Jika sudah punya kedua file dari proyek Satou v1, boleh langsung
gunakan lokasinya; tidak perlu mengunduh ulang. File `models/`
diabaikan oleh Git (`.gitignore`).

## 3. Atur .env

```dotenv
SATOU_TTS_BACKEND=piper
SATOU_PIPER_MODEL=C:/Users/William/Desktop/Satou-AI-Companion-Assistent/models/piper/id_ID-news_tts-medium.onnx
SATOU_PIPER_SPEED=1.0
SATOU_PROFILE=true
```

Gunakan path yang benar-benar ada pada PC. `SATOU_PIPER_SPEED`
adalah **length_scale**, bukan multiplier biasa: angka lebih kecil
membuat suara lebih cepat. Rentang yang diterima: 0.7–1.5.

`SATOU_TTS_BACKEND=auto` tetap boleh: menggunakan Piper jika kedua
file ada, atau Windows SAPI jika tidak ada. Pilihan `piper` secara
eksplisit akan melaporkan error jika model tidak lengkap.

## 4. Tes suara tanpa AI/mikrofon

```powershell
python -m scripts.test_piper --play
```

Atau uji teks khusus:

```powershell
python -m scripts.test_piper --text "Halo! Aku Satou, asisten desktop kamu." --play
```

Audio output tersimpan di `workspace/piper_test.wav` agar dapat
didengarkan ulang. Tidak ada teks maupun audio yang dikirim ke server.

Log yang diharapkan:

```text
[Profile] Piper model load: ...s
[Profile] Piper synthesis: ...s
[Profile] WAV duration: ...s
[Profile] Playback: ...s
```

Tes otomatis (tanpa model):

```powershell
python -m unittest discover -s tests -v
```

## 5. Jalankan Satou Voice

```powershell
python main.py --voice
```

Awal proses akan memuat Qwen3.5 2B, Whisper dan Piper **sekali**.
Selanjutnya setiap respons Piper menggunakan model yang sama.

Waktu `Piper synthesis` menunjukkan durasi membuat audio.
Waktu `Audio playback` menunjukkan durasi memutar audio, **bukan**
beban sintesis. Pada mode full-WAV audio diputar setelah seluruh WAV selesai dibuat;
Voice v3 mengaktifkan pipelined TTS per kalimat secara default.\nMatikan dengan `SATOU_TTS_CHUNKED=false` jika ingin tetap menggunakan\nfull-WAV mode. Rincian ada di [Voice v3](VOICE_V3.md).

## 6. Catatan performa dan keamanan

- Jangan mengaktifkan CUDA untuk Piper: RTX 3050 hanya memiliki 4 GB VRAM;
  lebih baik simpan alokasi GPU untuk Qwen3.5.
- ESC menghentikan playback; inferensi ONNX Piper yang sudah berjalan
  belum dapat diinterupsi secara langsung, tetapi hasilnya akan dibuang
  jika dibatalkan sebelum diputar.
- Suara ini model Bahasa Indonesia standar, **bukan voice cloning**.
- Windows SAPI masih dapat digunakan dengan
  `SATOU_TTS_BACKEND=windows` jika instalasi Piper bermasalah.
- Periksa lisensi model suara sebelum distribusi ulang; simpan model
  dan dataset secara terpisah dari repo GitHub.

Panduan API resmi: https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/API_PYTHON.md
