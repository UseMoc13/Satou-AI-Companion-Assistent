# S15 C5.7 — Accepted baseline, konfigurasi, dan panduan pemulihan

**Tanggal penerimaan:** 26 November 2026 (WIB). **Pemilik proyek mengonfirmasi C5.7 "sudah aman"**, dan meminta menyimpan progress serta panduan pemulihan untuk pengembangan berikutnya.

- Branch baseline: `feature/s15-c5-7-bubble-consistent-bottom-spacing`
- Commit kode C5.7 **sebelum dokumentasi recovery ini**: `9d7f0c91a009e96114d075e6ce947ca5f2f877c4`
- Dokumen teknis per tahap: `docs/S15_C5_3_BUILD_SMOKE_FIX.md`, `docs/S15_C5_4_TAIL_EXPAND_PARAGRAPH.md`, `docs/S15_C5_5_ATTACHED_EXPAND_JUSTIFIED_TEXT.md`, `docs/S15_C5_6_COMPACT_SPACING_EXPAND_TAB.md`, `docs/S15_C5_7_CONSISTENT_BUBBLE_BOTTOM_SPACING.md`
- Referensi alur fitur: `docs/S15_CAPRI_NIGHTCITY_CHAT_STAGE_PLAN.md`
- **Jenis acceptance:** pernyataan pemilik bahwa tampilan C5.7 aman. Log build dan smoke *terakhir yang benar-benar dikirim* berasal dari **C5.5**: `dotnet build` sukses dengan satu warning `CS0649 SettingsForm.receiveFacts`; `[AVATAR SMOKE] checks=586 | failures=0`; startup voice/avatar dan pemutaran Supertonic berjalan. **Tidak ada log angka build/smoke C5.6 atau C5.7 dalam percakapan ini**, jadi jangan mengklaim 586 pemeriksaan dijalankan untuk C5.7.
- **Scope:** antarmuka Capri Night City saja. **Jangan ubah routing model/Ollama/Groq, `.env`, STT/TTS, aturan privasi, memori, izin tools, sprite physics**, atau desain Satou dark-minimal saat memperbaiki bubble.

## 1. Fitur yang harus dipertahankan

1. Hover tiga ikon (Chat, All Chat, Mic) mengikuti **visible sprite alpha bounds**, bukan ukuran form transparan. Quick Input terpisah memakai tombol `/`; full ChatPanel tetap pemilik riwayat percakapan serta konfirmasi tool.
2. Speech bubble Capri mengikuti posisi Capri dan area monitor, menghindari hover/Quick Input. **Preferred above:** above → kiri → kanan → below; preferred below: below dahulu lalu side-fallback. Ekor bubble selalu menghadap Capri: bubble atas → tail bawah; bubble bawah → tail atas; bubble kiri → tail kanan; bubble kanan → tail kiri.
3. Bubble compact menampilkan **paragraf terbaru** (streaming mengikuti teks terbaru) dengan **justify** untuk baris yang bukan baris terakhir; jawaban lengkap tetap ada di All Chat.
4. Tombol `↗/↙` memperbesar/mengecilkan bubble **itu sendiri**, bukan membuka chatbox lama. Tab kecil menyatu pada tepi kanan-bawah badan bubble, dan tetap mengikuti arah ekor.
5. Ukuran compact terukur dari teks yang benar-benar ditampilkan; teks terpotong tidak meninggalkan area kosong tersembunyi untuk tombol expand. Expanded menggunakan ruang baca yang lebih lebar dan dibatasi monitor.
6. `Settings → Chat` (Capri Night City) menyimpan dan menerapkan font, opacity, ukuran, gap, preferred side, timer, dan timing kemunculan jawaban. Tidak mengubah pengaturan eksklusif Satou.

## 2. Konstanta visual C5.7 (nilai kode, bukan file preferensi pengguna)

Berdasarkan `apps/satou-desktop/CapriAnswerBubblePolicy.cs`, `CapriAnswerBox.cs` dan `CapriChatPlacement.cs`:

| Parameter | Baseline |
| --- | --- |
| `TextTopPadding` | **10 px** |
| `TextBottomPadding` | **8 px** |
| `VerticalPadding` | **18 px** (atas + bawah) |
| `HorizontalPadding` | **24 px** (gabungan) |
| `TailHeight` | **14 px** |
| `FooterHeight` | **18 px** (terpisah dari badan teks) |
| Tab expand | **26 × 24 px**, overlap **6 px** pada body |
| Tombol ikon expand | **16 × 15 px**, font **Segoe UI Symbol 8 pt** |
| Compact default `MinWidth/MaxWidth` | **168 / 250 px** |
| Compact default `MinHeight/MaxHeight` | **58 / 132 px** |
| Expanded | `Reflow()` menargetkan width sampai **660 px**, height sampai **480 px** (masih dikunci ukuran monitor dan policy measure) |
| Posisi tail | Mengikuti `CapriChatPlacement.AnswerWithTail` dan `CapriBubbleTailPolicy` |

**Alasan C5.7:** C5.6 menyisakan hanya sekitar 2 px di bawah teks saat normal/expanded (top 10 dari padding 12); pada jawaban terpotong, pemotongan lama masih menyisihkan internal `ExpandRowHeight` 18 px walaupun tombol sudah berada di footer luar dan mengembalikan `maxHeight` penuh. C5.7 menyatukan padding pengukuran/gambar dan menghitung tinggi dari fragment yang benar-benar terlihat. **Jangan mengembalikan pengurangan internal `ExpandRowHeight` atau `maxHeight` paksa**, kecuali ada desain baru yang diuji secara khusus.

## 3. Preferensi Chat — default dan lokasi penyimpanan

**File runtime:** `workspace/avatar/chat-preferences.json` (dibuat/disimpan oleh `ChatPreferences.Save`). Dibaca `ChatPreferences.Load`; file tidak ada, invalid atau >4096 byte dapat kembali ke default. Setelah Settings → Chat → **Terapkan perubahan**, nilai baru tersimpan dan langsung diterapkan tanpa restart. Tombol **Reset tampilan chat** mengembalikan defaults; ini *bukan* metode backup.

| Kunci pada JSON ChatPreferences | Default aplikasi | Rentang/pilihan |
| --- | --- | --- |
| `RevealMode` | `instant` | `instant`, `sync`, `after`, `immediate`, `typewriter` |
| `RevealSpeed` | 18 | 5–60 |
| `SizeMode` | `fixed` | `fixed` / `adaptive` |
| `Width`, `Height`, `AdaptiveMinHeight` | 450, 420, 210 | width 330–1100; heights 180–900 |
| `VoiceOpenMode`, `ReopenMode` | `legacy`, `keep` | `legacy/recording/answer/manual`; `keep/blank/clear` |
| `AutoOpenVoice` | `true` | boolean; dipakai jika mode `legacy` |
| `HoverHideSeconds`, `ChatHideSeconds` | 2, 25 | 1–15, 0–300 |
| `AnswerHideSeconds`, `ComposerHideSeconds` | 6, 18 | 0–300; 0 menonaktifkan auto-hide |
| `AnswerHideRevision` | 1 | 0 atau 1; migrasi legacy 20s → 6s hanya bila rev 0 |
| `BubbleMinWidth`, `BubbleMaxWidth` | 168, 250 | 140–220, 200–380 (max ≥ min) |
| `BubbleMinHeight`, `BubbleMaxHeight` | 58, 132 | 52–90, 100–200 (max ≥ min) |
| `BubbleFontTenths` | 90 (9.0 pt) | 80–120 (8–12 pt) |
| `BubbleOpacityPercent` | 100 | 60–100% |
| `BubbleGap`, `BubblePreferredSide` | 6, `above` | 2–30 px; `above/below` |

**Penting:** ini snapshot *default dari source*, **bukan dump pengaturan aktual komputer pemilik**. Pengaturan kustom di PC hanya tersimpan pada JSON lokal; jangan menyalin isinya ke GitHub tanpa peninjauan. File `.env` berpotensi menyimpan API key—**tidak pernah** diunggah ke `docs`/commit.

## 4. Inventaris settings lokal untuk dicadangkan

Path relatif root repository (sumber: kelas `*Preferences.cs`):

| File lokal | Apa yang dipulihkan |
| --- | --- |
| `workspace/avatar/chat-preferences.json` | Mode teks, dimensi chat, font, opacity, bubble, timer |
| `workspace/avatar/preferences.json` | Ukuran, posisi dan mode dasar avatar |
| `workspace/avatar/dock-preferences.json` | Posisi, tampilan, tema dan orientasi dock |
| `workspace/avatar/behavior-preferences.json` | Pose Capri, efek/transit, glitch, shadow, motion/event |
| `workspace/avatar/radial-menu-preferences.json` | Tema radial, opacity, ukuran kotak kategori |

Semua file itu berada pada folder `workspace/avatar/` yang merupakan data lokal. Simpan backup di **luar repository**, bukan di `docs` atau folder yang akan di-stage Git. File yang tidak ada cukup dilewati; tidak berarti perlu dibuat manual.

### Backup manual sebelum upgrade/eksperimen (PowerShell)

**Tutup proses avatar/Settings dahulu**, lalu jalankan di root repository. Script hanya menyalin lima file visual dan tidak menyentuh `.env`, log percakapan, memori atau key:

```powershell
$src = Join-Path (Get-Location).Path 'workspace\avatar'
$dst = Join-Path $env:USERPROFILE ('Satou-settings-backups\S15-C5.7-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $dst -Force | Out-Null
$names = @(
    'chat-preferences.json',
    'preferences.json',
    'dock-preferences.json',
    'behavior-preferences.json',
    'radial-menu-preferences.json'
)
foreach ($name in $names) {
    $file = Join-Path $src $name
    if (Test-Path -LiteralPath $file -PathType Leaf) {
        if ((Get-Item -LiteralPath $file).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            Write-Warning "Skip reparse point: $name"
        } else {
            Copy-Item -LiteralPath $file -Destination (Join-Path $dst $name)
        }
    }
}
Write-Host "Snapshot lokal tersimpan di: $dst"
Get-ChildItem -LiteralPath $dst -File | Select-Object Name,Length
```

Ini prosedur yang disimpan dalam dokumentasi; **backup di komputer pengguna belum dijalankan oleh ChatGPT**.

### Restore settings bila rusak/ter-reset

1. **Keluar dari Satou/Capri dan Settings**, jangan memulihkan saat aplikasi masih menulis JSON.
2. Pilih path snapshot lokal yang benar dan periksa isinya. Backup lagi keadaan saat ini jika masih ada.
3. Pulihkan **hanya** file yang benar-benar diperlukan, satu per satu. Contoh untuk Chat (silakan ganti `<folder-snapshot>` dengan path nyata):

```powershell
$backup = '<folder-snapshot>'
$target = Join-Path (Get-Location).Path 'workspace\avatar'
New-Item -ItemType Directory -Path $target -Force | Out-Null
$current = Join-Path $target 'chat-preferences.json'
if (Test-Path -LiteralPath $current) {
    Copy-Item -LiteralPath $current -Destination ($current + '.before-restore') -Force
}
Copy-Item -LiteralPath (Join-Path $backup 'chat-preferences.json') -Destination $current -Force
```

4. Jalankan ulang avatar dan buka Settings → Chat untuk memeriksa nilainya. Jika file snapshot berasal dari versi aplikasi berbeda, nilai invalid akan ditolak dan default digunakan; gunakan UI Settings untuk menyetel ulang sesuai rentang di atas.

**Jangan** memulihkan seluruh `workspace` atau menyalin backup milik orang lain; jangan memakai `git clean -fd`, `git reset --hard`, atau force checkout untuk menyelesaikan masalah tampilan. User pernah memiliki banyak file **untracked** penting dalam working tree.

## 5. Pulihkan kode baseline tanpa menghapus pekerjaan lokal

```powershell
git status --short --branch
git fetch origin
# Jika branch C5.7 sudah ada di lokal:
git switch feature/s15-c5-7-bubble-consistent-bottom-spacing
# Jika belum ada:
# git switch --track origin/feature/s15-c5-7-bubble-consistent-bottom-spacing
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Jika Git menolak pindah branch karena perubahan lokal, **jangan paksa**; simpan perubahan dulu atau commit di branch terpisah. Untuk mengidentifikasi snapshot kode awal yang dilaporkan stabil, lihat commit `9d7f0c91a009e96114d075e6ce947ca5f2f877c4` (dokumen recovery ditambahkan sesudahnya). Prefer berpindah branch atau `git worktree` terpisah; jangan reset branch aktif tanpa backup.

## 6. Titik kelanjutan sesudah C5.7

- **S15 C5.7:** diterima pemilik secara visual. Bekukan constants dan aturan footer/padding di atas sebelum membuat iterasi baru.
- **S15 selanjutnya:** QA integrasi Settings, bubble dan Quick Input pada DPI/multi-monitor, windows/taskbar, idle/perch/laydown, hover/streaming, ekspansi, no-focus dan auto-hide. Tambah regression test hanya bila ada masalah nyata; jangan refactor ulang algoritma positioning/padding tanpa kebutuhan.
- **C6 (belum dianggap selesai):** penyempurnaan integrasi GUI, interaksi voice/mic (Mic ikon hover masih petunjuk F9, bukan tombol merekam langsung), ekosistem tools dan full history dengan consent/permission yang sudah ada.
- **Pekerjaan terpisah yang sengaja ditunda:** routing Companion cloud Groq + fallback Qwen, serta roadmap memory/Knowledge Store/assistant tools; jangan mengubahnya hanya karena UI bubble sudah aman.
- **Pekerjaan avatar lain:** verifikasi fitur fisika/perch/window-follow/dock mengikuti dokumen S13 masing-masing, tanpa menganggap seluruh milestone otomatis diterima oleh acceptance bubble C5.7.

### Checklist sebelum meneruskan

- [ ] Cek `git status` (jangan sentuh file untracked pengguna)
- [ ] Buat snapshot settings lokal di luar repo
- [ ] Pastikan baseline C5.7 tersedia, build dan smoke berjalan
- [ ] Jalankan 3 mode bubble: normal pendek, compact truncated + tab, expanded
- [ ] Periksa 4 arah tail, monitor/taskbar serta hover/Quick Input
- [ ] Periksa Settings → Chat tanpa mengubah personal memory/model routing
- [ ] Catat log Windows aktual dan screenshot jika menemukan regresi

**Prinsip recovery:** source GitHub menyimpan **kode + default/kontrak**, sementara snapshot manual menyimpan **nilai setting kustom nyata** di PC. Keduanya diperlukan bila ingin memulihkan tampilan yang benar-benar sama.
