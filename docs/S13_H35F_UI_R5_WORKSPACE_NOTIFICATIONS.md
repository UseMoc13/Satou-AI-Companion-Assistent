# H35-F dan UI-R5

Branch feature/s13-h35f-ui-r5 berasal dari H35-E3b pada b70b7c0.
Implementasi tersedia. Penerimaan GUI dan suara oleh owner masih menunggu.

## Workspace dan izin

- Calendar, Notes, Todo, dan Reminders mendukung tambah, edit, dan hapus. Todo bisa diselesaikan. Reminders menyediakan tunda 10 menit dan abaikan. Edit jadwal pengingat tersedia selama berstatus pending.
- Form edit mengubah judul, isi, serta waktu Calendar/Reminders. Kolom kosong mempertahankan data. Centang Ubah isi untuk mengganti atau mengosongkan isi. Metadata seperti tag, prioritas, checklist dan hubungan ke Todo tetap tersimpan.
- Calendar dan Reminders baru memakai WIB. Perubahan waktu memakai zona item. Pratinjau menampilkan waktu dengan offset dan jumlah bentrok kalender. Perubahan bersamaan membutuhkan pratinjau baru.
- Python memakai layanan SQLite dan migrasi transaksional v1–v4 yang sudah ada. Membuka daftar, membuat pratinjau, dan menolak perubahan tidak membuat database.
- Satu token perubahan aktif per sesi, berlaku 120 detik. Token terikat ke pratinjau, dipakai sekali, dan dibersihkan saat pergantian karakter atau konfirmasi saat sibuk. IPC menolak paket di atas batas, kunci duplikat, field tak dikenal, dan tipe salah.

## Chat dan suara

Chat avatar dan Console Workspace mendukung perintah Indonesia dengan satu tujuan. Jalur suara memakai perintah yang sama setelah review transkrip dengan F8 atau setelah dikoreksi lewat F7. Persetujuan perubahan tetap dilakukan di dialog Workspace.

- Buka catatan
- Tolong buat tugas Kirim laporan
- Tambah catatan Ide desain
- Buat pengingat Minum pada 2026-11-24 13:00
- Buat agenda Rapat pada 2026-11-24 13:00 sampai 2026-11-24 14:00

Waktu relatif dan gabungan beberapa aksi tidak menghasilkan perubahan. Edit, hapus, dan selesai dilakukan pada baris yang dipilih di Workspace. Jalur terminal tanpa avatar memakai perilaku yang sudah ada.

## Notifikasi Windows lokal

Setel SATOU_REMINDER_NOTIFICATIONS=1 sebelum meluncurkan voice + avatar. Default 0.
SATOU_REMINDER_QUIET_HOURS menerima HH:mm-HH:mm menurut jam Windows, default 22:00-07:00. Rentang dapat melintasi tengah malam. Gunakan 00:00-00:00 untuk mematikan jam tenang. Format yang tidak valid menonaktifkan penayangan.

- Frontend mengecek pengingat tiap lima detik saat sesi siap. Pengingat muncul satu per satu sebagai jendela kecil yang tidak mengambil fokus di dekat avatar.
- Jam tenang, fullscreen, dialog modal, dan sesi sibuk menunda penayangan. Guard memeriksa geometri jendela foreground terhadap monitor fisiknya. Pengingat yang belum tampil tetap pending.
- Setelah notice tampil, frontend mengirim tiket sementara. SQLite mencatat delivered jika revisi masih cocok dan waktu sudah jatuh tempo. Pengulangan tiket ack dalam sesi tidak mengubah item lagi. Mutex Windows membatasi scheduler ke satu proses avatar per sesi desktop.
- Tombol Buka mengarah ke Reminders. Tunda dan Abaikan membuka pratinjau perubahan. Tombol X menutup notice dan item delivered tetap tersedia di Workspace. Tunda yang disetujui menjadwalkan revisi baru.
- Jika aplikasi berhenti di antara penayangan dan commit ack, item masih pending dan bisa tampil lagi setelah restart. Setelah ack tersimpan, restart tidak menampilkan ulang revisi itu. Scheduler berjalan selama voice + avatar aktif dan memakai notifikasi dalam aplikasi.

## Penerimaan Windows

Jalankan dari root repo dengan data uji agar item pribadi tidak berubah.

~~~powershell
git fetch origin
git switch --track origin/feature/s13-h35f-ui-r5
python -m unittest discover -s tests -p "test_h35*.py"
python -m unittest discover -s tests -p "test_ui_r*.py"
python -m scripts.run_h21_validation --mode full --deep
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
$env:SATOU_DATA_DIR = Join-Path $env:TEMP ("satou-ui-r5-" + [guid]::NewGuid())
$env:SATOU_REMINDER_NOTIFICATIONS = "1"
$env:SATOU_REMINDER_QUIET_HOURS = "00:00-00:00"
python main.py --voice --avatar --character capri
~~~

1. Buat, edit, hapus, dan batalkan perubahan di keempat tab. Selesaikan Todo. Periksa persistensi setelah restart serta perilaku drag dan gabung tab.
2. Jalankan perintah chat dan suara di atas. Pastikan F8 hanya memverifikasi transkrip dan item baru muncul setelah Setujui. Coba Batal, pratinjau kedaluwarsa, dan pengingat tanpa tanggal yang jelas.
3. Buat dua pengingat mendekati waktu sekarang. Periksa urutan notice, fokus aplikasi lain, tombol Buka, tunda 10 menit, abaikan, dan status setelah restart.
4. Saat reminder jatuh tempo, coba fullscreen di monitor lain dan jam tenang yang mencakup waktu sekarang. Setelah kondisi berakhir, notice muncul. Ulangi dengan notifikasi nonaktif dan pastikan tidak muncul.
5. Ulangi alur kunci dengan Satou, DPI 100%/150%, dan dua monitor. Catat hasil atau langkah reproduksi jika ada kegagalan.

H39–H40 Companion & Stability menjadi fokus aktif berikutnya. H36–H38 dan sisa integrasi opsional ditunda.
