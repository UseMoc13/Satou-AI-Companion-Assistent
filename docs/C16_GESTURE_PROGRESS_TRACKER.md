# C16 — Capri Gesture Progress Tracker / Resume Handoff

**Dibuat:** 2026-11-27 (Asia/Jakarta)  
**Branch dokumentasi:** `feature/c16-g17-gesture-custom-actions-roadmap`  
**Basis yang harus dijaga:** `feature/c16-g16-capri-unified-voice-chat-gesture`  
**Roadmap utama:** [G17–G25 Gesture Custom Actions](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md)  
**Dokumen status lintas proyek:** [PROJECT_STATUS](PROJECT_STATUS.md)

> Ini merupakan **catatan fakta implementasi**, bukan daftar fitur yang otomatis dianggap selesai. Pekerjaan pada G17–G25 belum dimulai secara runtime di branch roadmap ini. Semua tes G16 di bawah berasal dari log owner Windows; tidak dijalankan ulang oleh pembuat dokumentasi.

## 1. Status lintas milestone (sumber utama untuk melanjutkan)

| Milestone | Perencanaan | Implementasi | Offline / build | Uji nyata / penerimaan owner | Lanjut dari |
| --- | --- | --- | --- | --- | --- |
| **G16 — Capri Full Voice/Chat/Gesture Settings** | Selesai | Selesai | **5/5** kontrak, **617/617** gesture offline, **653/653** desktop smoke, .NET build sukses (warning lama CS0649) | Mic F9 → Whisper → AI → Supertonic **1 sesi berhasil**; gesture camera/cursor bersamaan voice **belum teruji** | `feature/c16-g16-capri-unified-voice-chat-gesture` |
| **G17 — Cursor/scroll reliability** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING; error G14.4 `cursor_move_failed` / `manual_pointer_takeover` terbuka | Branch implementasi baru dari G16 atau milestone terverifikasi terakhir |
| **G18 — Extended pose recognizer** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah gate G17 |
| **G19 — Custom mapping + Night City preview settings** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah G18; preview ON/OFF, posisi, ukuran, tema |
| **G20 — Slash / + Night City popup consent** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah G19; frasa ketik **Mulai Gesture** diverifikasi ganda |
| **G21 — Mouse+scroll action dispatcher** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah G17 safety dan G19 mappings |
| **G22 — Forward/backward** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah G21 |
| **G23 — Gesture hold Capri Mic** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah G20/21 dan VoiceEngine concurrency QA |
| **G24 — Five keyboard shortcuts** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah input safety dan per-capability confirmation |
| **G25 — Full integration / Night City acceptance** | Selesai didokumentasikan | **Belum mulai** | PENDING | PENDING | Setelah feature gates diterima |

Khusus G19–G20: frasa `Mulai Gesture` adalah **persyaratan produk yang telah didokumentasikan**, belum menggantikan izin G15 dalam kode. Saat ini WinForms `CapriGestureProcess.Consent` dan Python runtime masih menggunakan `IZINKAN KONTROL GESTUR DESKTOP G15`; jangan memberi instruksi pemakaian frasa baru sebelum commit implementasi G20 lolos tes.

**Daftar blocker nyata:** G14.4 `cursor_move_failed`, `manual_pointer_takeover`, micro-jitter cursor pelan/scroll, belum ada concurrent real camera + Mic QA; output model Capri runtime `gemma3:4b` / `response_runtime=legacy` tidak sesuai target arsitektur Groq Companion, ditangani sebagai audit provider yang **terpisah**.

## 2. Baseline dan keputusan desain yang tidak boleh mundur

1. **G16 terbukti Windows engineering** oleh owner: 5/5 G16 offline source contracts, 617/617 offline gesture suite, 653/653 desktop smoke; .NET build sukses dengan warning lama CS0649. Voice F9 satu sesi selesai dengan transkrip dan TTS. Jangan menyebut gesture native dan concurrent voice sudah lulus.
2. Capri Full diluncurkan lewat `.\Start-Capri-Full.cmd`. Python VoiceEngine menjadi satu-satunya pemilik mic; avatar WinForms Night City tetap mempunyai Chat, All Chat, toolbar Mic serta Gesture Settings.
3. Kamera gesture **tidak menyala saat startup, menyimpan profil, atau membuka Settings**; butuh persetujuan manual per sesi. F12 dan Stop/Release tetap jalur keluar independen. Cloud dan AI tidak menerima frame/kursor/keyboard/izin alat.
4. Default G14.4/G15 dipertahankan ketika bermigrasi: ✊ scroll universal, cursor diam; 👍+👆 left hold OFF; ✌️ right hold OFF; 🖐️ pause/release; pose lain cursor-only; 150ms neutral readiness; startup center sekali; batas gesture/input yang sudah diuji tetap.
5. New poses: 🤙 shaka, 👌 OK, 👍 thumb, 🤘 horns, 🤟 ILY, jari manis, dan opsi tanpa aksi/cursor-only; tidak menyalakan aksi tanpa pemetaan/persetujuan.
6. New action types: klik kiri/kanan, hold, drag, scroll universal/up/down, forward/backward, middle click, Capri Mic hold-to-talk, serta **5 slot keyboard**. Semuanya opt-in yang tidak termasuk default aktif.
7. **Camera preview:** ON default untuk menjaga behavior display lama; OFF berarti **hanya jendela tersembunyi** sementara sesi kamera/deteksi yang sudah diizinkan berjalan, dengan indikator jelas + Stop/F12. Posisi corner/custom, ukuran dan aspect ratio, multi-monitor/DPI. Preview termasuk dalam penerimaan tema Night City/Dock. `cv2.imshow` yang masih dipakai sekarang belum memenuhi final tema dan harus dipisahkan dari stop lifecycle.
8. **Konfirmasi baru** yang direncanakan: user mengetik tepat `Mulai Gesture`, lalu klik **Mulai** di popup Night City; perubahan dua sisi Python/C# harus atomik, versioned, fail closed. Tidak boleh disamakan dengan slash chat teks, output AI, atau persetujuan tersimpan.
9. Semua UI khusus Capri harus konsisten tema Night City/Dock: editor, scrollbar, kamera preview, menu `/`, popups, peringatan izin, notifikasi, status. Satou non-Capri tetap modern dark minimalis sesuai desain yang dibedakan sebelumnya.

## 3. Wajib dilakukan SETIAP update, sub-milestone atau acceptance

**Sebelum mengubah kode:** `git status --short --branch`, `git fetch origin`, baca branch terverifikasi terakhir, roadmap, status dan file QA milestone. Jangan menimpa perubahan lokal; jangan `git reset --hard`, `git clean`, `git add -A` atau force-push. Gunakan branch fitur kecil; catat parent & diff sebelum perubahan.

**Setelah bagian kecil selesai:** commit kode dan tes terbatas; kirim ke GitHub branch terkait. Update **file ini**, `docs/PROJECT_STATUS.md`, dan QA milestone terkait dalam **commit dokumentasi pada branch sama**. Bila UI/launcher berubah, update `README.md` dan langkah menjalankan. Catat sebagai `IMPLEMENTED (NOT YET VERIFIED)` bila belum ada owner result.

**Setelah user mengirim hasil tes:** tulis versi/perintah, observed count vs expected, PASS/FAIL/pending, apakah kamera/keyboard/mouse/voice sungguhan, sanitized failure reason, perubahan lain yang mungkin regresi, serta `next safe command`. Ubah status ke **NATIVE OWNER ACCEPTED** hanya untuk kemampuan yang benar-benar diverifikasi. Jangan mengubah status seluruh milestone karena subset lulus. Bila diterima, buat checkpoint ref eksplisit tanpa menghapus branch lama.

**Saat pindah chat/sesi:** gunakan format entry di bawah. Dokumentasi ini, roadmap, `PROJECT_STATUS.md`, dan commit branch adalah sumber utama; jangan mengandalkan riwayat percakapan saja.

### Template log update (copy for each increment)

```md
### YYYY-MM-DD HH:MM WIB — Gxx.<sub> <singkat>
- Branch / parent / current commit SHA:
- Scope selesai: (nama fitur dan file yang benar-benar berubah)
- Unchanged baseline & safety:
- Test offline: command, expected, observed, PASS/FAIL/PENDING
- Test Windows build/smoke: command, expected, observed, PASS/FAIL/PENDING
- Native owner device/UI: device, operation, observed, PASS/FAIL/PENDING
- Known issues / regression / blocked:
- Approved checkpoint ref: (only after owner acceptance; otherwise NONE)
- Resume next: branch + command + next atomic task
- Updated docs: this tracker, PROJECT_STATUS, milestone QA, README (if applicable)
```

## 4. Recorded updates

### 2026-11-27 — G16 Windows owner logs received

- **Branch / basis:** `feature/c16-g16-capri-unified-voice-chat-gesture`; source unchanged by documentation.
- **Offline:** `test_c16_g16_unified_voice_gesture_source_contract.py` **5/5 PASS**; `gesture_qa_bundle_g9 --offline` **617/617 PASS**, reported camera OFF, cursor moves 0, cloud OFF.
- **Desktop smoke/build:** **653/653 PASS**, .NET build success with old CS0649 warning.
- **Native voice:** manual F9 -> Whisper transcription `Hello.` -> AI response -> Supertonic output completed; only one observed session.
- **Native gesture + concurrent voice:** **NOT PROVIDED**; stop conditions & pointer reliability unproven. Do not mark G17 or camera+mic interaction as accepted.
- **Open:** previous G14.4 errors; separate provider routing discrepancy.
- **Updated docs:** G16 QA, PROJECT_STATUS and G17–G25 roadmap.
- **Resume:** G17 pointer/scroll reason-coded audit, not keyboard/mic injection.

### 2026-11-27 — G17–G25 plan expanded with camera preview / confirmation / Night City

- **Branch / parent:** `feature/c16-g17-gesture-custom-actions-roadmap` based on G16.
- **Scope:** docs-only design acceptance target: Preview ON/OFF, selectable on-screen corner or custom draggable placement, small/medium/large/custom display size, local status overlay, themed local preview, `Mulai Gesture` typed permission, popup shared by Settings and Capri `/`.
- **Source runtime changed:** **NONE**. In current G15/G16, OpenCV camera preview is always shown and G15 consent is still active.
- **Tests:** none required for documentation-only change. No new source tests executed.
- **Milestone status:** G17–G25 **PLANNED**, not implemented; owner acceptance pending.
- **Resume:** create a focused G17 reliability implementation branch from G16, run owner-verified offline QA, then collect careful native evidence before OS action expansion. Keep this tracker up to date on each successive branch.

## 5. Safe read-only operator commands

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-gesture-custom-actions-roadmap
# If a local tracking branch exists:
# git switch feature/c16-g17-gesture-custom-actions-roadmap

# No camera/desktop input:
python -m unittest discover -s tests -p "test_c16_g16_unified_voice_gesture_source_contract.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**Do not start a real camera or OS gesture session during these offline checks.** Existing `.env.backup`, untracked items, custom asset packs, models, virtual environments and other local files belong to the owner and must remain untouched.
