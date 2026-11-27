# C16 — Capri Gesture Progress Tracker / Resume Handoff

**Dibuat:** 2026-11-27 (Asia/Jakarta)  
**Branch perencanaan:** `feature/c16-g17-gesture-custom-actions-roadmap`  
**Branch implementasi aktif:** `feature/c16-g17-7-g15-thread-lock-isolation` (G17.7; parent G17.6; G16 baseline dilindungi)  
**Basis yang harus dijaga:** `feature/c16-g16-capri-unified-voice-chat-gesture`  
**Roadmap utama:** [G17–G25 Gesture Custom Actions](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md)  
**Dokumen status lintas proyek:** [PROJECT_STATUS](PROJECT_STATUS.md)

> **Bukti OWNER G17.6:** 10/10 focused, 674/674 gesture offline, 682/682 smoke, .NET build PASS (CS0649 lama). **Diagnosis nyata di Capri saat Voice aktif:** `OFF · DIAG ready | last_stage=landmarker_closed | env_flags=00000000 | camera=OFF`. Ini membuktikan jalur parent WinForms/stdio/import/model tanpa camera, **bukan real G15 Start**. **G17.7** mengisolasi dua perbedaan terakhir (thread Stop dan kunci input G15), source committed; QA Windows **PENDING**. Native G17 tetap BLOCKED; roadmap G18–G25 belum dimulai.

## 1. Status lintas milestone (sumber utama untuk melanjutkan)

| Milestone | Perencanaan | Implementasi | Offline / build | Uji nyata / penerimaan owner | Lanjut dari |
| --- | --- | --- | --- | --- | --- |
| **G16 — Capri Full Voice/Chat/Gesture Settings** | Selesai | Selesai | **5/5** kontrak, **617/617** gesture offline, **653/653** desktop smoke, .NET build sukses (warning lama CS0649) | Mic F9 → Whisper → AI → Supertonic **1 sesi berhasil**; gesture camera/cursor bersamaan voice **belum teruji** | `feature/c16-g16-capri-unified-voice-chat-gesture` |
| **G17 — Cursor/scroll, startup, differential G15** | Selesai | G17.1 cursor/scroll; G17.2 startup+Stop; G17.3–5 dependency/landmarker; G17.6 managed-Voice WinForms no-camera PASS; **G17.7 isolates STOP listener / input lock / combined G15** (code committed) | **G17.6 OWNER:** 10/10, 674/674, 682/682 smoke, .NET build PASS; managed diagnosis `ready; landmarker_closed; env_flags=00000000`. **G17.7 TARGET:** 11 focused, 685 offline, 690 smoke, build; Windows PENDING | **BLOCKED:** no G15 Camera ON/ACTIVE/cursor/scroll acceptance; G17.5 historical 89s `importing_opencv`, G17.6 only no-camera success | `feature/c16-g17-7-g15-thread-lock-isolation` / `C16_G177_G15_STOP_THREAD_LOCK_ISOLATION_QA_20261127.md` |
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

### 2026-11-27 — G17.1 pointer readback/scroll reliability implementation (WINDOWS QA PENDING)

- **Branch / parent:** `feature/c16-g17-1-pointer-scroll-diagnostics` dari `feature/c16-g17-gesture-custom-actions-roadmap`; G16 accepted baseline tetap pada branch sebelumnya dan belum diubah.
- **Source selesai:** `gesture_three_modes_g14.py` OS readback sync ≤6px, SetCursorPos no-retry fail-closed, pembedaan invalid cursor/takeover; fist threshold 0.018→0.014, axis dominance 1.20→1.10, diagonals ambiguous remain idle. `gesture_runtime_g14.py` emits only sanitized bounded counters; `CapriGestureAuditPolicy.cs` and `CapriGestureProcess.cs` decode them to OFF status; `SettingsForm.cs` adds themed legend.
- **Tests ditulis (belum dieksekusi owner):** **11** mock-only Python assertions (`test_c16_g171_cursor_scroll_audit.py`), fixed curated aggregate target **628**, six .NET smoke audit checks bringing target to **659**, .NET build expected. **Actual observed G17.1: PENDING; do not mark PASS.**
- **Native camera/cursor/scroll, F12, hold-release:** **PENDING**. No auto-camera, no new gesture remap, new consent, shortcut, Mic hold, UI preview controls.
- **Safety unchanged:** 6px physical takeover guard, F12, input lease/lock, fail-closed Windows denial, 15s held mouse, 10min session, scroll 85ms min/100 max, separate human typed consent. Cloud remains OFF; no frame, coordinates or private information published.
- **Known issues:** previous `cursor_move_failed`/takeover not confirmed fixed; low-speed user-perceived smoothness and actual app wheel responsiveness need native acceptance. Keep G16 provider routing discrepancy separate.
- **Checkpoint:** NONE until owner confirms G17 native device acceptance.
- **Next:** run the exact tests and optional native scenario from [G17.1 QA](C16_G171_CURSOR_SCROLL_RELIABILITY_QA_20261127.md). If failed, fix G17.1. If all pass and physical input accepted, take checkpoint and continue G18 classifier; otherwise proceed only with mock-safe work.
- **Docs updated:** G17.1 QA, this tracker, PROJECT_STATUS, README. No local untracked files modified by GitHub commits.

### 2026-11-27 — G17.1 owner Windows PASS offline, native STARTING failure (reported)

- **Actual branch:** `feature/c16-g17-1-pointer-scroll-diagnostics` tracking origin. Owner preserved all local untracked items listed in their `git status` and fetched/switch branch without reset/clean.
- **Verified real Windows offline:** G17.1 focused **11 tests PASS** (0.002s), curated gesture **628/628 PASS** with camera OFF, desktop smoke **659 checks / 0 failures**, `dotnet build` PASS (preexisting `CS0649`). The `camera_active` lines appearing inside the fake-only offline suite are **not** real camera activations.
- **Native GUI finding:** `.\\Start-Capri-Full.cmd` reached `Siap menerima input F9`. In Night City Capri Settings the user pressed START after one-session consent, then UI remained `STARTING · Izin terkirim; kamera hanya untuk sesi ini`. After pressing STOP/RELEASE, gesture appeared to begin but stopped immediately. No successful native cursor/scroll session; G17.1 not accepted for native.
- **Source-level issue discovered:** redirected `input(prompt)` in Python could concatenate the first `[C16-G15] camera_active` line with the consent prompt, while WinForms only matches exact lines; this can hide camera status. Also stop was not checked consistently before the slow tracker/camera startup stages. Exact root cause of *all* delay remains unconfirmed without child phases.
- **Separate:** Launcher observed `model=gemma3:4b` (not target Groq companion); not identified as gesture cause.
- **Checkpoint:** NONE; native G17 not accepted. Next: G17.2 start/stop fix and native rerun, not G18.

### 2026-11-27 — G17.2 startup stages, typed-consent stdout and Stop race fix (WINDOWS QA PENDING)

- **Branch / parent:** `feature/c16-g17-2-startup-stop-lifecycle` from G17.1. Do not reset G16, erase untracked files or force-push.
- **Implemented:** G15-only fixed phase markers and elapsed UI, line-delimited `input()` permission handshake (same G15 manually typed phrase), C# whitelist decoder and `stop_at=` diagnostic, Stop checks before model/imports/HandLandmarker and before/after VideoCapture plus before center; cleanup on cooperative stop. Do not claim a real loading-speed optimization.
- **Safety unchanged:** explicit typed per-session permission, F12, STOP, no process Kill that could strand held mouse, local-only camera, cursor safety, G17.1 offline actions, one managed Capri Mic, no AI approval.
- **New tests (code written, not owner-run):** **8** new fake-only G17.2 Python, curated total **636**, desktop smoke +8 -> **667** checks, .NET build. Existing G15 early-stop test changed to assert NO camera opened.
- **Native acceptance:** **PENDING**. If STOP is received before camera open, no future camera window should appear. STOP during uninterruptible native camera-open call may be cleaned after the OS call returns; do not claim literal instant cancellation.
- **Checkpoint:** NONE. **Resume:** run [G17.2 QA](C16_G172_GESTURE_STARTUP_STOP_LIFECYCLE_QA_20261127.md). If startup remains blocked, capture last visible phase + elapsed, reason `OFF · ... stop_at=<phase>` and any audit counters, then investigate exactly that stage before continuing to G18.
- **Docs:** this tracker, PROJECT_STATUS, G17.2 QA and README.

### 2026-11-27 — G17.2 native import hang + count mismatch (owner actual Windows evidence)

- **Branch:** `feature/c16-g17-2-startup-stop-lifecycle`; no destructive reset, untracked files still present.
- **Focused Python:** `test_c16_g172_startup_stop_lifecycle.py` **14 tests PASS**, but **6 imported G14 fixture tests** were collected in addition to 8 intended G17.2 tests. Curated bundle **FAILED** `observed=14 expected=8`, failures=0/errors=0, so **636/636 PASS was NOT observed**.
- **Desktop smoke/build:** **667 checks/0 failures PASS**; .NET build PASS with legacy `CS0649`.
- **Real Capri gesture:** status `STARTING · Memuat OpenCV / MediaPipe · 189s · Masih memuat; STOP dapat membatalkan` after three minutes; NO camera/ACTIVE/cursor/scroll demonstrated. This narrows stall to combined import stage, not specifically OpenCV or MediaPipe.
- **Voice:** launcher reached `Siap menerima input F9`; Groq-vs-legacy model mismatch remains separately tracked.
- **Status:** native G17 BLOCKED; no checkpoint and do not proceed to G18.

### 2026-11-27 — G17.3 isolated dependency diagnostics (source committed; native Windows PENDING)

- **Branch:** `feature/c16-g17-3-import-hang-diagnostics` from G17.2; preserves G16/G17.1/G17.2.
- **Implemented:** G17.2 unittest imports G14 mock **module** to prevent extra test-class discovery; more granular `cv2` vs `mediapipe` phases in Python+Night City status; `_abort_requested` between imports; independent offline-only Python import probe via the gesture venv with a separate subprocess and **30s timeout per module**, no camera/input/cloud.
- **New tests:** G17.2 should now discover **8** (rather than 14), G17.3 adds **10** fake-only tests, total curated **646**, desktop smoke target **671**. **Actual G17.3 Windows results PENDING**, do not mark target counts PASS.
- **Privacy/permissions:** no device access by probe, subprocess stdout/stderr discarded, no pip install/repair, G15 exact manual consent and F12 untouched, no live gesture auto-start. No owner files removed.
- **Next safe command:** checkout G17.3 and run offline tests (see [G17.3 QA](C16_G173_DEPENDENCY_IMPORT_HANG_QA_20261127.md)); then `& ".\\workspace\\.venv-gesture\\Scripts\\python.exe" -m satou.control.gesture_dependency_probe_g173 --offline-import-check`. If a module returns `timeout` or `import_failed`, audit only that dependency before native gesture retest.
- **Checkpoint:** NONE; native G17 still blocked.

### 2026-11-27 — G17.3 owner Windows offline PASS; gesture native still BLOCKED

- **Branch:** `feature/c16-g17-3-import-hang-diagnostics` checked out successfully; owner untracked backups/files untouched.
- **Observed offline tests:** G17.2 focused **8/8 PASS**, G17.3 focused **10/10 PASS**, curated gesture **646/646 PASS** (camera OFF/cursor_moves 0/cloud OFF), smoke **671 checks, 0 failures**, `.NET build` succeeded (old CS0649 only).
- **Gesture Python:** `workspace/.venv-gesture/Scripts/python.exe` version **3.12.4**. G17.3 standalone probe reported `cv2=ready`, `mediapipe=ready`, `result=ready`. These were separate `-I` subprocesses without voice workload.
- **Real Capri:** `.\\Start-Capri-Full.cmd` reaches managed voice ready. User reports **"Masih tidak bisa start"**. This upload did **not** include the newest gesture window's exact phase, OFF reason or native camera evidence. The previous 189-second combined import stall was on G17.2; do not misattribute that exact phase/timing to G17.3.
- **Acceptance:** G17.3 OFFLINE PASS, **native gesture BLOCKED**, no safe G17 checkpoint.
- **Next:** G17.4 bounded offline import matrix before any more native gesture starts.

### 2026-11-27 — G17.4 combined import/environment matrix (source committed; Windows PENDING)

- **Branch:** `feature/c16-g17-4-startup-import-matrix` from G17.3. No production gesture, voice, consent or Night City UI behavior modified.
- **New capability:** `satou.control.gesture_startup_matrix_g174 --offline-matrix`: three bounded (45s per scenario) subprocess import checks using the gesture Python: `isolated_pair` (`-I` cv2 then mediapipe), `normal_pair` (ordinary combined import), `runtime_pair` (Satou gesture runtime module import then cv2 then mediapipe). No hardware, mouse, mic, cloud, or arbitrary input. Only fixed status + last stage exposed.
- **Tests:** 9 mock-only tests added; curated offline target **655**, desktop smoke unchanged **671**. **Windows G17.4 PENDING**, no claim PASS.
- **Next command:** after checkout/test gate, `& ".\\workspace\\.venv-gesture\\Scripts\\python.exe" -m satou.control.gesture_startup_matrix_g174 --offline-matrix`. If all ready while Capri voice OFF, rerun same offline matrix with voice ready **without activating gesture**. See [G17.4 QA](C16_G174_GESTURE_IMPORT_MATRIX_QA_20261127.md).
- **Privacy/rollback:** no source replaces venv packages, no camera or cursor commands, no force-kill gesture sessions, no destructive Git operations. Native G17 still blocked; future pose/mapping changes deferred.

### 2026-11-27 — G17.4 actual Windows import-matrix PASS (owner evidence)

- **Branch:** `feature/c16-g17-4-startup-import-matrix` fetched/tracked; old G17.3 untracked owner files remain unmodified.
- **Focused tests:** **9/9 PASS** G17.4.
- **Curated offline:** **655/655 PASS** (camera OFF/cursor moves 0/cloud OFF).
- **Gesture Python `workspace/.venv-gesture/Scripts/python.exe`:** `isolated_pair=ready`, `normal_pair=ready`, `runtime_pair=ready`, each `last_stage=mediapipe_ready`, so imports succeed even after Satou gesture runtime preloading in the offline probe.
- **Not tested in this log:** G17.4 native camera/ACTIVE, HandLandmarker.create_from_options, actual cursor/scroll. Desktop smoke 671 previously observed in G17.3; not rerun with this latest G17.4 log.
- **Acceptance:** G17.4 *offline import* PASS, native **BLOCKED**. Do not claim 189s G17.2 status is current G17.4 phase.

### 2026-11-27 — G17.5 actual model initialization preflight (source implemented; owner QA pending)

- **Branch:** `feature/c16-g17-5-landmarker-preflight`, based on G17.4. No change to Capri runtime, voice/Chat, gesture permission, camera or UI.
- **Implemented:** `gesture_landmarker_preflight_g175 --offline-landmarker` uses the gesture Python in one bounded 60s child to load the same fixed local hand_landmarker.task model and instantiate/close MediaPipe Tasks HandLandmarker with VIDEO/2 hands. Fixed stage/result tokens, no webcam, synthetic input, microphone or cloud. Timeout kills *only* this diagnostic subprocess, never a live gesture child.
- **Test targets only:** 9 new fake-only checks, **664 curated offline**, desktop smoke remains 671. **G17.5 Windows tests PENDING**.
- **If preflight fails:** no real Start Gesture; use last_stage to separate model invalidity, graph initialization and import. If succeeds with voice off, rerun once while Capri Voice ready but gesture still OFF; then report new exact Settings STARTING phase if native gesture remains blocked.
- **Next read:** [G17.5 QA](C16_G175_LANDMARKER_PREFLIGHT_QA_20261127.md). **No checkpoint**, G17 native still BLOCKED.

### 2026-11-27 — G17.5 owner Windows PASS offline, native Capri OpenCV phase blocked

- **Owner branch:** `feature/c16-g17-5-landmarker-preflight` from G17.4. Untracked local files/backups remain present, not deleted/reset.
- **Observed:** G17.5 focused `test_c16_g175_landmarker_preflight.py` **9/9 PASS**, curated offline **664/664 PASS** (camera OFF/cursor_moves 0/cloud OFF), desktop smoke **671 checks/0 failures PASS**, `.NET build` succeeded from launcher with old CS0649.
- **Actual gesture-venv HandLandmarker model:** `result=ready; last_stage=landmarker_closed` with camera OFF. This proves standalone VIDEO/2-hands task initialization outside full Capri, not a managed voice child or real camera.
- **Real Capri:** `.\\Start-Capri-Full.cmd` reached Voice F9 ready, but Settings image reads **`STARTING · Mengimpor OpenCV (cv2) · 89s`**. Time is cumulative since child start; do not claim direct OpenCV import consumed exactly 89s. No CAMERA ON/ACTIVE or cursor/scroll acceptance.
- **Scope of mismatch:** PowerShell child differs from actual voice→WinForms→gesture env/stdio, G15 stdin listener and desktop input lock. No confirmed singular root cause. **Native G17 BLOCKED**.
- **Checkpoint:** NONE.

### 2026-11-27 — G17.6 managed startup parity doctor in Night City (CODE COMMITTED, WINDOWS QA PENDING)

- **Branch:** `feature/c16-g17-6-managed-startup-audit` based on G17.5, no destructive operations.
- **Source:** new Python `gesture_launch_parity_g176.py` requires fixed **nonconsent** `AUDIT STARTUP G176` token; no camera/frame/mouse/mic/cloud, loads G14+cv2+mediapipe and creates/closes same model task. New C# `CapriGestureStartupDoctor` launches it from **actual Capri WinForms** with same interpreter/working directory/redirected stdin/stdout/parent environment as live gesture. Includes fixed stage grammar, timeout **60s**, sanitary 8-bit env *presence* fingerprint (no values), cancellation and safe diagnostic-only process cleanup. `CapriGestureProcess`, `SettingsForm` and `AvatarForm` route a themed **DIAGNOSA STARTUP · TANPA KAMERA** action. Start is blocked while doctor runs; Stop cancels doctor without killing real gesture.
- **Targets (NOT actual results):** **10** Python fake-only focused cases, **674** curated gesture offline, **682** desktop smoke, .NET build. No native G17.6 doctor result until owner sends one.
- **Safety:** G15 typed per-session approval and F12 unchanged, no additional camera authorization, input lock retained for real gesture; diagnostic-only child may be terminated on timeout (do not copy this to live gesture).
- **Next:** [G17.6 full audit](C16_G176_FULL_GESTURE_STARTUP_AUDIT_20261127.md): run tests; launch full Capri Voice, leave Gesture OFF, press **DIAGNOSA STARTUP · TANPA KAMERA** once, report `OFF · DIAG <result> | last_stage=<phase> | env_flags=<8-bit-or-unknown> | camera=OFF`. If doctor times out, investigate parent env/stdio/voice interaction. If doctor is ready but Start fails, focus on G15 stop listener, lock/timing and true camera stage. **Do not claim native acceptance yet.**
- **Checkpoint:** NONE; G18–G25 remain planned.

### 2026-11-27 — G17.6 owner Windows PASS; actual managed child diagnostic READY

- **Owner branch:** `feature/c16-g17-6-managed-startup-audit` fetched/tracked successfully. Original unrelated untracked files kept.
- **Focused:** **10/10 PASS** `test_c16_g176_launch_parity.py`.
- **Curated gesture:** **674/674 PASS**, with `camera=OFF`, `cursor_moves=0`, `cloud=OFF`.
- **WinForms smoke:** **682 checks / 0 failures PASS**. `dotnet build` PASS; preexisting `SettingsForm.receiveFacts` CS0649 warning.
- **Managed Capri Night City UI with Voice ready:** **`OFF · DIAG ready | last_stage=landmarker_closed | env_flags=00000000 | camera=OFF`**. This confirms G176 no-camera doctor launched from WinForms by the Python-managed voice context, with correct interpreter, pipes, model and imports. The eight environment flags were **absent**; no values checked and no secrets sent.
- **Voice:** launcher reaches F9 ready; provider still reports `model=gemma3:4b` (separate issue). User terminated voice normally; no real G15 START or camera ACTIVE documented in this run.
- **Acceptance:** G17.6 offline+managed diagnostic **PASS**. **Native G15 gesture still BLOCKED**; no accepted native checkpoint.

### 2026-11-27 — G17.7 no-camera G15-only STOP listener/lock differential (CODE COMMITTED, WINDOWS PENDING)

- **Branch:** `feature/c16-g17-7-g15-thread-lock-isolation` from G17.6; G16 Night City/Mic/Chat and G17.1–G17.6 retained.
- **Source gap identified:** Real G15 starts a background redirected-stdin STOP listener, acquires cooperative desktop input byte-lock, then a pure ExclusiveControl lease before model and imports. G176 doctor didn't exercise these. Their causal responsibility is **not yet known**.
- **Implemented:** `gesture_g15_isolation_g177.py` handles fixed harmless `AUDIT G15 G177` token (G15 consent does NOT authorize this), with no camera, cursor, mic, cloud. `CapriGestureG15Doctor.cs` launches `stop_listener`, `input_lock`, `both` **sequential isolated children from actual WinForms**, 45s cap **per child**, stops at first failure, exact phase/result only, safe Kill **only for no-camera child**. Second Night City button `DIAGNOSA G15 · TANPA KAMERA`, managed by same Start/Stop interlock. G15 real process continues cooperative Stop/F12, no forced kill. Input lock temporarily taken during probe but no mouse activity performed.
- **Targets NOT yet owner-run:** **11** new fake-only cases, **685** curated offline, **690** desktop smoke, .NET build. No claim PASS.
- **Next:** [G17.7 QA](C16_G177_G15_STOP_THREAD_LOCK_ISOLATION_QA_20261127.md). Run automated tests and then only the **DIAGNOSA G15 · TANPA KAMERA** button with Voice F9 ready, without clicking START GESTURE. Return `OFF · G15-DIAG <result> | profile=<...> | last_stage=<...> | camera=OFF`.
- **Checkpoint:** NONE; G17 native still blocked. Don't start G18–G25.

## 5. Safe read-only operator commands

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g17-7-g15-thread-lock-isolation
# If a local tracking branch exists:
# git switch feature/c16-g17-7-g15-thread-lock-isolation

# No camera/desktop input:
python -m unittest discover -s tests -p "test_c16_g177_g15_isolation.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Do not start a real camera or OS gesture session during these offline checks.** Existing `.env.backup`, untracked items, custom asset packs, models, virtual environments and other local files belong to the owner and must remain untouched.
