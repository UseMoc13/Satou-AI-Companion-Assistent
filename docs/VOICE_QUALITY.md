# Satou Voice v3.2 — Akurasi Mic dan TTS Tanpa Emoji

## Perubahan

1. Visual text dan spoken text dipisahkan: jawaban Qwen tetap ditampilkan
   utuh di terminal, tetapi emoji, simbol format Markdown, dan URL mentah
   dibersihkan sebelum Piper/Windows/Edge menerima teks.
2. Voice recorder tetap F9 start/stop. Rekaman mono PCM16 mendapat
   normalisasi amplitudo ringan **hanya bila terlalu pelan**.
3. Saat SATOU_PROFILE=true, log menampilkan RMS, peak, gain, serta
   average log probability dari Whisper.
4. Transkripsi sangat tidak meyakinkan (avg logprob di bawah ambang)
   tidak langsung dikirim ke model; Satou meminta pengguna mengulang.
5. System prompt meminta model mengakui ketidakjelasan, bukan
   mengarang maksud dari ucapan yang terdengar aneh.

## Update dan uji

```powershell
cd C:\Users\William\Desktop\Satou-AI-Companion-Assistent
git switch develop
git pull origin develop
python -m unittest discover -s tests -v
python main.py --voice
```

## .env yang direkomendasikan

```dotenv
SATOU_STT_MODEL=base
SATOU_STT_DEVICE=cpu
SATOU_STT_COMPUTE=int8
SATOU_STT_BEAM=5
SATOU_STT_NORMALIZE=true
SATOU_STT_MIN_LOGPROB=-1.2
SATOU_MIC_DEVICE=
SATOU_TTS_BACKEND=piper
SATOU_TTS_CHUNKED=true
```

Untuk mencoba kualitas STT lebih tinggi (dengan konsekuensi
model dan transkripsi lebih lambat):

```dotenv
SATOU_STT_MODEL=small
```

Coba gunakan `base` dahulu, lalu bandingkan 5 kalimat yang sama
dengan `small`. Ukur akurasi teks dan `[Profile] STT` keduanya.
Model small dapat memerlukan pengunduhan sekali saat pertama digunakan.

## Diagnostik mikrofon

Lihat daftar perangkat rekaman:

```powershell
python -m sounddevice
```

Masukkan indeks perangkat mikrofon (contoh, jangan disalin mentah):

```dotenv
SATOU_MIC_DEVICE=2
```

Kosongkan untuk memakai mikrofon default Windows.

Log saat rekaman:

```text
[Mic] RMS=..., peak=..., gain=...x
[Profile] Whisper confidence (avg logprob): ...
```

RMS sangat rendah menandakan sinyal pelan; peak mendekati 1.0
dapat mengindikasikan clipping. Periksa pengaturan Input Volume
Windows. Hindari noise suppression ganda yang terlalu agresif.

Jika normalisasi memperkeras suara kipas atau kebisingan, gunakan:

```dotenv
SATOU_STT_NORMALIZE=false
```

Jika ucapan benar sering ditolak, ubah `SATOU_STT_MIN_LOGPROB`
ke nilai lebih rendah seperti `-1.5`. Ambang confidence adalah
heuristik, bukan jaminan bahwa kata-kata benar; model dapat salah
meski skor tinggi.

## Uji emoji dan TTS

Coba ucapkan perintah singkat. Jawaban terminal masih dapat berisi
emoji, tetapi Piper tidak seharusnya menyebut "wajah tertawa" untuk
emoji. Semua backend menerima hasil normalisasi `speech_text()`.

Tes skrip tanpa model/hotkey:

```powershell
python -c "from satou.voice.text_cleaner import speech_text; print(speech_text('Halo 😂 aku Satou 😊'))"
```

Output yang diharapkan: `Halo aku Satou`.

## Batasan yang belum berubah

- STT masih menggunakan Whisper base atau small sesuai pilihan, CPU int8.
- Penguatan amplitudo bukan noise cancellation dan tidak memperbaiki
  kalimat yang memang tidak jelas.
- ESC tidak dapat langsung menghentikan inference Ollama/Piper yang
  sudah masuk eksekusi, tetapi dapat menghentikan playback.
- Peringatan versi dependency `requests` terpisah dari STT/TTS;
  jika muncul, audit `python -m pip check` dalam virtual environment.
