# C16-G21.4 — Trigger, Hold and Cooldown 20 ms + action-pose reliability

**Tanggal:** 27 November 2026 (Asia/Jakarta)  
**Implementasi:** `feature/c16-g21-4-trigger-hold-20ms-pose-reliability`  
**Basis sebelumnya:** `feature/c16-g21-3-17-pose-catalog-emoji-migration`  
**Baseline backup dibuat SEBELUM source berubah:** `bf458ecb14a2143337ac51acbc43fb174f87d2df`, dokumen [C16_G214_PREUPDATE_BASELINE_BACKUP_20261127.md](C16_G214_PREUPDATE_BASELINE_BACKUP_20261127.md).

> **QA BELUM LULUS / PENDING:** source dan tes sudah ditambahkan ke GitHub, tetapi belum dijalankan di Windows pengguna. Angka di bawah TARGET, bukan klaim PASS. Bukti G21.3 sebelumnya dari owner: Python 878/878 PASS; desktop .NET build SUCCESS (CS0649 lama); desktop smoke FAIL pada emoji-label `Program.cs:4494`; Capri Full F9 ready. Bukti kamera native atas pose baru/Drag/F12/STOP belum dikirim.

## Kebutuhan pengguna

1. Nilai minimum `Trigger dwell`, `Hold start` dan **`Cooldown`** yang bisa dipilih harus **20 ms**, bukan lagi 150 / 150 / 200 ms.
2. Ketiga pose yang paling terasa bermasalah—`shaka`, `thumb_index_middle`, `index_middle_ring`—kadang sudah terdeteksi di preview, tetapi aksi tidak terpicu. Pose lain juga mungkin terpengaruh.
3. Sebelum perubahan, dokumentasikan checkpoint pemulihan. Backup pra-update sudah dibuat sebagai commit pertama di branch baru, dan parent G21.3 tidak diubah.
4. Perbaiki kegagalan G21.3 desktop smoke emoji tanpa menghilangkan label atau mengubah ID pose.
5. Tetap pertahankan permission popup Mulai, camera OFF saat start, STOP/F12/takeover, protected release, explicit neutral rearm, batas rate klik/Drag/scroll, dan saved mapping milik owner.

## Source changes

| File | Implementasi |
|---|---|
| `apps/satou-desktop/CapriGestureMappingPreferences.cs` | `TriggerMs`, `HoldStartMs`, `CooldownMs` >=20; batas atas dan default lama tetap; emoji jari manis dan kelingking dipindah ke awal label agar smoke UTF-16 prefix benar |
| `apps/satou-desktop/SettingsForm.cs` | Kontrol Trigger, Hold, Cooldown: minimum 20 ms, increment 10 ms, rentang Trigger/Hold 20–1500 dan Cooldown 20–2000 |
| `satou/control/gesture_mapping_profile_g193.py` | Parser snapshot v1 menerima >=20 untuk tiga field itu, menolak 19 dan tipe invalid; tidak mengubah schema maupun nilai tersimpan otomatis |
| `satou/control/gesture_mapping_gate_g193.py` | Hilangkan hard-coded 150ms pose-age floor untuk mapped actions (20ms minimum); mapped button cooldown kini mengambil nilai valid `rule.cooldown_ms` tanpa floor tersembunyi 1400ms dari G14 legacy. Batas G14 non-mapped tetap |
| `satou/control/gesture_mapping_gate_g193.py` | Toleransi **satu** blip klasifikasi non-aksi maksimum 100 ms hanya sebelum suatu button-action terpicu. Pemeriksaan ditempatkan sebelum branch `disabled`/`cursor_move`, dan sama sekali tidak menunda hand-loss/Open Palm/pause_release, action-to-action switch atau button UP yang sedang aktif |
| `tests/test_c16_g214_low_latency_pose_blip.py` | 19 synthetic-only tests: valid 20 vs invalid 19, timing/hold/cooldown, 3 pose terdampak, no-action single blip, double blip, protected release, bounded Drag, action switch |
| `satou/control/gesture_qa_bundle_g9.py` & `tests/test_c16_g9_offline_qa_bundle.py` | Daftar dan count G9 curated tetap eksplisit; target terbaru 897 (878+19) |
| `apps/satou-desktop-smoke/Program.cs` | Tambah 5 smoke checks: Trigger/Hold/Cooldown 20 accepted, Trigger/Hold/Cooldown 19 rejected; G21.3 emoji prefix smoke juga diperbaiki dari data UI, bukan melemahkan assertion |

**Batasan teknis:** 20 ms adalah batas konfigurasi, **bukan jaminan end-to-end latency 20 ms**. Input baru dievaluasi pada frame berikutnya. `NEUTRAL_DWELL_MS=150` untuk izin/rearm dan `HOVER_SETTLE_MS=250` untuk aksi yang meminta kursor bergerak tetap dipertahankan demi keamanan. Khusus Drag dengan MoveCursor ON, jeda hover dapat menambah latency di atas Hold 20ms. Tick mengharuskan kamera aktif dengan izin operator.

**Tidak diubah:** skema v1 17 pose, migrasi legacy 13→17, 4 gesture tambahan, popup consent, single-popup dropdown, camera reader G19.6, native input methods, Voice/Chat, Mic, 10-min/manual session, F12/STOP, active hold release, physical takeover, quota 12 clicks/30s, 4 drags/30s, scroll 100/60s, MAX_HOLD_MS.

## Windows QA (jalankan di branch G21.4)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g21-4-trigger-hold-20ms-pose-reliability
python -m py_compile satou/control/gesture_mapping_gate_g193.py satou/control/gesture_mapping_profile_g193.py
python -m unittest discover -s tests -p "test_c16_g214_low_latency_pose_blip.py" -v
python -m unittest discover -s tests -p "test_c16_g213_pose_expansion_migration.py" -v
python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

**Target (belum diverifikasi):** focused G214 **19/19**, G213 **18/18**, G193 **27/27**, G9 curated **897/897**, `.NET build SUCCESS` (warning lama CS0649 boleh), Desktop smoke **818 checks / 0 failures** (813 G21.3 + 3 earlier G21.4 + 2 cooldown assertions), Voice/Chat F9 ready.

### Native manual QA

1. Saat kamera belum mendapat izin, Settings Capri → Gesture Mapping: pilih satu pose; putar Trigger, Hold dan Cooldown ke **20 ms** dan Save; tutup-buka Settings, nilai harus persist; nilai lama pose lain jangan berubah. Lihat semua 17 emoji pose; dropdown ESC, outside, switch page dan multiple opens tidak menumpuk.
2. Start gesture melalui popup Batal/Mulai. Secara **terpisah** test Shaka, Jempol+Telunjuk+Tengah, Telunjuk+Tengah+Manis dengan action aman (misal sekali klik ke desktop kosong) dan posisi tangan tidak dekat tombol berbahaya. Perhatikan apakah Status `mapped_requires_neutral`, `mapped_pose_dwell`, `mapped_cooldown`, `mapped_pose_blip_guard`, `mapped_action_rate_limit`, atau `mapped_hover_settle` menjelaskan keterlambatan/aksi tidak terjadi.
3. Klik aman hanya sekali setelah Open Palm/rearm; tahan tidak otomatis menekan berulang; gesture sementara kurang pasti harus memberi kesempatan SATU blip saja; pergantian antar action tetap perlu rearm; 20 ms tidak membuka akses keyboard/Mic/Forward.
4. Hold & Drag: tahan tombol yang disimulasikan lalu pindah pose, hand-loss, Open Palm, F12, STOP, atau gerakkan mouse fisik; verifikasi UP segera, tidak boleh ada stuck down. Jangan uji drag di jendela yang berpotensi merusak/memindahkan data.
5. Kamera preview ON/minimized/OFF, kinerja cursor, scroll dan sesi panjang diuji terpisah; tidak boleh menganggap 20ms sebagai FPS 50Hz atau jaminan respons instant. Jika hasil Windows berbeda, catat alasan state dan jangan naik ke G22.

**Owner local safety:** jangan gunakan `git reset --hard`, `git clean`, `git stash -u`, `git add .`, force push; jangan pernah sentuh .env backup, scratch, JSON mapping lokal, voice manifests.

## Next

Tunggu Windows CLI evidence + manual gesture acceptance untuk G21.4. Koreksi regresi pada branch lanjutan jika ada; **jangan lanjut G22 sebelum gate aman**.
