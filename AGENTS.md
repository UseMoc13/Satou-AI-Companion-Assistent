# Instruksi kerja Satou AI Assistant & Companion

- Mulai dengan membaca [status dan roadmap aktif](docs/PROJECT_STATUS.md).
  Periksa `git status --short --branch`, `git log`, dan `git worktree list`.
  Cari commit atau perubahan lokal yang relevan sebelum mengulang pekerjaan.
  Pertahankan perubahan pengguna. Gunakan branch feature untuk perubahan
  signifikan dan pertahankan ref baseline yang sudah diverifikasi.
- Ikuti urutan analisis, rencana, implementasi, testing, review, dokumentasi,
  lalu commit. Review diff dan stage hanya file yang termasuk lingkup tugas.
  Catat keputusan, bukti pengujian, dan keterbatasannya di dokumen aktif.
- Target utama adalah Windows 11 dengan Python 3.11–3.12. Frontend WinForms
  memerlukan .NET 10. Verifikasi konfigurasi dari `satou/settings.py`,
  `.env.example`, dan nilai runtime yang aman dilaporkan. Nilai aktual
  dapat dipengaruhi environment, konfigurasi lokal, atau profil karakter.
- Pertahankan pemisahan kandidat intent, proposal, persetujuan, serta
  eksekusi. Routing eksperimen dimulai di shadow offline. Pertahankan
  allowlist, validasi registry, guard H16, dan konfirmasi per tindakan.
  Konfirmasi transkrip hanya memverifikasi teks.
- Gunakan mock untuk pemeriksaan berisiko. Akses nyata ke mikrofon, layar,
  jaringan provider, atau PC tool memerlukan persetujuan yang sesuai.
  Perubahan atau penghapusan file milik pengguna memerlukan izin eksplisit.
- Simpan transkrip, rating pribadi, `.env`, database lokal, token,
  screenshot, rekaman, dan aset pribadi di luar Git. Stage file secara
  eksplisit. Evaluasi sintetis harus dibedakan dari data independen.
  Laporkan metrik kandidat, abstain, dan kegagalan secara terpisah dari
  status test dan keamanan.
- Jalankan tes cepat, lalu full regression, masing-masing dalam satu
  proses unittest. Lihat command di status aktif. Jalankan build dan
  smoke Windows saat menyentuh jalur WinForms. Catat OS dan keterbatasan
  perangkat. Validasi live STT, TTS, GPU, UIA/OCR, dan avatar dilakukan di
  Windows dengan data yang disetujui.
- Pilih pekerjaan yang memperbaiki pengalaman pengguna dan pertahankan
  kompatibilitas. Gunakan audit untuk memilih dan memverifikasi perbaikan
  yang terukur.
