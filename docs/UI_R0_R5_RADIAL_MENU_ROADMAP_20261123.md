# UI-R — Avatar Radial Interaction System (23 November 2026)

## Tujuan dan scope

Desain input baru: tahan klik kanan pada avatar sekitar 480 ms, gerakkan kursor
ke kategori radial, lalu lepaskan untuk membuka menu box kategori. Klik kanan
singkat tetap membuka chat. Klik kiri dan drag tetap menjadi gesture gerak avatar.
Melepas di pusat/dead zone, di luar lingkaran, atau tanpa gerakan yang cukup
**membatalkan**; tidak boleh memicu aksi secara tidak sengaja.

Cabang UI-R terpisah dari H35-D2 (Local Reminders). Fondasi menu hanya
mengganti UI navigasi: tidak mengubah model, memory, izin tools, atau database
SQLite. Semua kategori harus menghormati fitur yang benar-benar tersedia.

## Enam kategori (urutan searah jarum jam dari atas)

1. **Pose:** animasi, duduk, berbaring, tidur, berpindah, walking, dan opsi
   diam (memakai menu emote/guard yang sudah ada).
2. **Tools:** jalur tools di chat; setiap tindakan tetap melewati kontrak
   tools dan permission gateway. Tidak boleh memberi izin dari pilihan UI.
3. **Productivity:** Calendar, Notes, Todo, Reminders. Nonaktif hingga jalur
   GUI / chat tersedia dan disetujui pada H35-E/F.
4. **Chat/Voice:** chat dan fungsi suara yang benar-benar aktif.
5. **Character:** pergantian Satou/Capri mengikuti guard dan acknowledgement.
6. **Settings:** membuka pengaturan aplikasi yang sudah ada.

## Roadmap

| Milestone | Ruang lingkup | Acceptance |
| --- | --- | --- |
| UI-R0 | Audit input lama; rancang gesture, six-category contract dan safety | Dokumen roadmap, tanpa merusak H35 |
| UI-R1 | Normal radial HUD, geometry pure, hover, dead zone, pointer release, cancel, clamp layar, fallback | Short-right chat, long-right radial, highlight benar, release hanya membuka kategori, tidak auto-execute |
| UI-R2 | Menu box kategori yang konsisten, Pose lengkap, tools registered/disabled, GUI shortcuts, keyboard accessibility | Tidak kehilangan emote dan tetap menghormati izin, Escape/focus loss |
| UI-R3 | Theme engine: Normal, Cyberpunk, Persona-inspired (original styling, no copyrighted assets) | Fungsi dan gesture identik antar tema, rendering stabil |
| UI-R4 | Setting ukuran, hold delay, animasi, posisi, reduced motion, persistensi | Data pengaturan valid, migrasi dan fallback aman |
| UI-R5 | Notifikasi pengingat lokal dan integrasi H35 Workspace tersedia. H36 dan integrasi opsional ditunda. | [Penerimaan Windows menunggu](S13_H35F_UI_R5_WORKSPACE_NOTIFICATIONS.md) |

## UI-R1 (cabang implementasi)

- Overlay WinForms tampil tanpa aktivasi dan melewatkan klik (transparan
  terhadap hit-test) supaya input avatar/dock tidak tertahan.
- Input release dipantau selama overlay hidup untuk mencegah menu tertinggal
  bila mouse bergerak ke luar avatar ketika tombol kanan dilepas.
- Pilihan memerlukan **pergerakan dari lokasi awal**, berada dalam ring luar,
  dan tidak berada dalam inner dead zone. Tidak ada dispatch tindakan sampai
  menu kategori terpilih.
- Pose memanfaatkan ContextMenuStrip lama agar aksi tidak hilang. Kategori
  lain menampilkan menu box dasar: Tools mengarah ke chat dan tool approval,
  Productivity dinonaktifkan hingga H35-E/F, Character memakai runtime
  guard lama, Settings dan Chat membuka panel lama. Refinement menjadi UI-R2.
- Ini bukan UI final: belum ada tema Cyberpunk/Persona, configurable hold,
  shortcut keyboard lengkap, atau panel Productivity.

## Pengujian Windows

Jalankan dari root repository di branch UI-R1:

```powershell
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest discover -s tests -p "test_ui_r1_radial_contract.py" -v
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

Manual smoke:

1. Klik kanan singkat di avatar => chat; klik kiri drag => avatar bergerak normal.
2. Tahan kanan 480 ms => radial muncul, tanpa membuka chat.
3. Gerakkan ke masing-masing dari enam sektor; periksa hover dan menu box
   setelah lepas. Pilih Pose dan jalankan emote normal.
4. Lepaskan pada pusat, tanpa menggeser, atau di luar ring => tidak ada
   menu kategori atau aksi. Periksa event tidak terduplikasi.
5. Tahan kanan dari tombol summon dock; lepas saat pointer berada di ring;
   pastikan tidak melakukan quick hide.
6. Tools tidak boleh mengeksekusi action sebelum approval; Productivity
   yang belum aktif tetap disabled.
7. Uji dekat setiap tepi layar, di dekat taskbar, display scaling 100%/150%,
   serta dua monitor jika tersedia. Gerakkan kursor keluar avatar saat
   menahan; setelah lepas overlay harus hilang.
8. Tutup aplikasi ketika radial terbuka; pastikan tidak ada form tertinggal
   dan tidak crash.

Tes Python khusus UI-R1 hanya memeriksa kontrak source/wiring. Tes tersebut
**bukan** pengganti build .NET dan verifikasi interaksi Windows nyata.


## UI-R2 — Category menu box (feature branch)

Branch `feature/s13-ui-r2-category-menu-box` extends UI-R1 at `ea7891b`.
Category selection opens a reusable dark WinForms box with header, section
titles, readable descriptions, status-aware rows, keyboard Tab/Enter/Escape,
a close button, and scrolling. It clamps the box to the current monitor's
working area and closes on focus loss. A second right hold replaces the prior
menu. The same callback-based permission rules are checked both at preview
time and when a row is clicked.

All prior Pose commands, including both walking/teleport toggles, use
`RunEmoteAction` (no new pose implementation); fallback retains the old
context menu. Tools opens the *existing* ChatPanel slash palette, which still
routes through the approved backend. Productivity items remain disabled
until H35-E/F; choosing a category never executes a tool or writes SQLite.

This stage does not implement themes, voice commands, Notes/Todo UI, or
background reminder delivery. The source smoke tests only verify integration
contracts; build and manual Windows testing are still required.

Windows validation:

```powershell
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

Manual acceptance: short-right chat, long-right radial, select each of six
categories; ensure Pose actions work and are disabled where unsupported;
Tools opens the chat permission palette; Productivity rows cannot be clicked.
Escape, close X and outside-click close the box. Test scrolling, focused
keyboard navigation, edge placement, changing character/voice state, and
mixed-DPI Windows monitor layouts.


## UI-R2B — Compact category box, avatar-centered transparent ring

Owner Windows evidence 2026-11-23: UI-R2 .NET 10 build PASS and radial
visible; full run had **one test failure** in the UI-R1 source contract,
because it still expected a deleted R1-only ContextMenuStrip string.
UI-R2 Pose menu was too tall, its first entries scrolled/cut under the
header, and the radial had an opaque "BATAL" center covering Capri.

The UI-R2B branch implements:
- menu width about 300px and maximum height about 440px at 96 DPI;
  row heights 42px, group heights 20px, real scroll viewport;
- fixed nonoverlapping header/body bounds; on opening, initial scroll reset
  to top and focus placed on the header close control;
- category box opens next to the selection, flips left/up before clamping
  to the active monitor working area;
- radial drawn as six annular GraphicsPath segments, no opaque center,
  allowing the animated sprite to show through the TransparencyKey hole;
- radial center follows the visual center of the avatar if invoked on it;
  Dock-triggered radial stays near the Dock press; near edges it may
  shift partially, capped to keep the avatar within the hole;
- UI-R1 source test updated to assert current behavior, *not* removed
  R1 presentation strings; new UI-R2B static contracts added.

Windows acceptance: build .NET 10, run all test_ui_r*.py and full H21,
then visually confirm header and both top toggles are never clipped;
scroll to last Pose item; try all six radial sectors, center cancel,
avatar and Dock holds, multiple display scales and near-taskbar placement.
Source tests are not runtime GUI tests. The virtual-screen edge can
still clip the external ring when the avatar touches the extreme corner.


## UI-R2C — Independent opacity + extra compact configurable menu

Owner's Windows UI-R2B results (2026-11-23):
`dotnet build` PASS, `test_ui_r*.py` 18/18 PASS, full H21 2,287 tests
(2 skipped; no failures); 243/243 mock audit PASS. Visual feedback:
ring covers a large screen area; box is still too big. Opacity of the
outer ring and the center must be individually adjustable.

Branch `feature/s13-ui-r2c-radial-opacity-compact`:
- New safe, local `RadialMenuPreferences` JSON, validated and atomic saved.
  Defaults OuterOpacity=78%, InnerOpacity=0%, BoxWidth=252px,
  BoxHeight=310px. Allowed opacity 0–100%, width 220–400px,
  height 240–480px. Preferences live under
  `workspace/avatar/radial-menu-preferences.json`.
- WinForms Appearance has numeric controls for both opacities and
  both box dimensions. Changes apply to the *next* right-hold/menu open.
- True independent opacity uses premultiplied 32-bit ARGB
  `UpdateLayeredWindow`, the same native approach already used by
  DockTransitOverlay. Avoid `TransparencyKey` or global Form.Opacity:
  both would fail to preserve a fully transparent avatar-centered hole
  while independently fading other pixels. Overlay is prepainted before
  Show and remains click-through; native failures fall back to the
  prior local emote menu without AI/tool execution.
- Category box uses smaller fixed 52px header, 35px rows, 18px
  category headings, independent scrollable body and monitor edge clamp.
  Reuses all existing pose actions and backend permissions.
- Added UI-R2C source tests and updated old presentation-sensitive
  assertions (R1/R2B) to match actual functional contracts.

Windows acceptance commands from repository root:

```powershell
git fetch origin
git switch --track origin/feature/s13-ui-r2c-radial-opacity-compact
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

Manual acceptance:
1. Appearance: test Outer 0/50/78/100% with Inner 0%, avatar must remain
   visible at the center and labels legible; then test Inner 0/40/100%.
2. Change Width to 220 and Height to 240, reopen menu and confirm
   compact dimensions, unclipped header, natural scrollbar and last item.
3. Restart app; settings persist locally; no voice/memory/backend change.
4. Right-click short→chat, hold→radial, hover/release→category; center
   cancel, Dock long-right, near-screen edge and 100/150% display scaling.
5. Verify Tools still requires backend consent and inactive Productivity
   remains disabled. No duplicated pose action or accidental click-through
   invocation of desktop context menu.

UI-R2C remains **pending .NET 10 build and Windows acceptance**.
Source-only assertions are not evidence that Windows DWM alpha
composition and mouse gesture are correct.


## UI-R2D — Minimal Context Menu Style

The user confirmed UI-R2C's functionality and asked the category
menu to resemble the reference Capri quick context menu: title-only
items, no descriptive text, no long group headings, much smaller box.

Branch: `feature/s13-ui-r2d-minimal-context-menu` based on
`feature/s13-ui-r2c-radial-opacity-compact`.

Changes:
- Compact header title and glyph (38px), no subtitle.
- Single-line item buttons (27px) with ellipsis; descriptions are
  preserved in `AccessibleDescription` only.
- Section headings replaced by thin 1px separators (~9px total with
  margins), avoiding a long vertically stacked list.
- Default box size 210×250px at 100% DPI; customizable width
  180–400px, maximum height 200–480px. Long Pose lists remain
  vertically scrollable and the opening position flips/clamps.
- `MenuLayoutVersion=2` marks newly persisted preferences. For old
  UI-R2C JSON lacking this marker, 252px/310px untouched prior
  defaults migrate to 210px/250px. Custom sizes and outer/inner
  opacity are preserved; no user data files are rewritten on load.
- The radial annulus, independent opacity, avatar visibility, pose
  implementations, backend tool consent and disabled Productivity
  categories remain unchanged.
- The existing UI-R2B/R2C geometry-specific source tests were
  updated and seven dedicated UI-R2D source tests added.

Windows validation commands:

```powershell
git fetch origin
git switch --track origin/feature/s13-ui-r2d-minimal-context-menu
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

Visual checks: Pose header + first item fully visible; long menu
scrolls until last row; no subtext or group labels; toggles show
their checked state; disabled actions cannot run; tool selection
opens the existing consent pipeline. Check near taskbar, extreme
screen edges, alternate DPI, keyboard Tab/Escape, and persistence
after restart. This branch has not yet passed Windows build or
manual acceptance.


## UI-R3A — Persona-inspired, Cyberpunk and Normal (implementation, not mockup)

Branch: feature/s13-ui-r3-persona-radial-theme, based on UI-R2D f3f7d341.
WinForms C# now has a real theme selector in Settings > Appearance > Radial Menu;
the initial theme on this prototype branch is persona, with Normal and
Cyberpunk selectable. Settings remain local in workspace/avatar JSON.
Legacy settings missing Theme are migrated without resetting opacity or sizes.

Persona-inspired draws original red/black/white angular GDI+ wedge polygons,
red burst shards, halftone shading, glyphs and slanted label plates on a
per-pixel ARGB layered window. The center remains transparent by default.
Each hovered wedge grows outward for about 145 ms; hit-test sectors, dead
zone, press/release and tool authorization remain unchanged. No licensed
game UI artwork is embedded.

Category box uses existing single-line actions, a modest Persona-only
+24 logical px width and +54 logical px height adjustment, angular
border/header, a drawn hover expansion without changing real button hit
areas, and GraphicScrollRail over the native scroll track. Wheel, keyboard,
focus, paging and scroll position are still owned by FlowLayoutPanel.
Cyberpunk uses cyan/pink accents; Normal uses the unchanged original renderer.

New tests/test_ui_r3_persona_theme.py adds eight source contracts. These
tests and static review are not a Windows .NET build or real GUI evidence.

Windows validation commands from project root:
  git fetch origin
  git switch --track origin/feature/s13-ui-r3-persona-radial-theme
  dotnet build apps/satou-desktop/Satou.Desktop.csproj
  python -m unittest discover -s tests -p "test_ui_r*.py" -v
  python -m scripts.run_h21_validation --mode full --deep
  python main.py --voice --avatar --character capri

Manual acceptance: inspect 6 wedges and hover enlargement; center
cancel and short-right chat; Pose row hover and scrolling all the way to
last entry; no subtitle; Settings theme + opacity persistence; tablet/dual
monitor, DPI 100/150%, taskbar edges; Tools must still require backend
approval and disabled Productivity cannot activate. Windows build, real
mouse capture and visual pass are pending owner verification.


## UI-R3B — Persona-inspired lettering refinement (23 Nov 2026)

Owner's Windows results for UI-R3: .NET 10 desktop build succeeded;
39/39 UI-R tests passed; H21 full passed 2,308 tests with 2 skips.
Visual acceptance revealed that the ring geometry looks good but the
category words are small, flat, and disconnected from its sharp design.

New branch: feature/s13-ui-r3b-persona-typography (based on UI-R3).
Only AvatarRadialMenu.cs presentation, source tests and documentation change.

- Enlarged font on Persona sectors to 21 px baseline at 100% DPI,
  with smaller but readable long CHARACTER (15.8px) / SETTINGS (17.3px).
- Top/bottom words use a restrained ~-9/+8 degree tilt, while the
  four side labels follow the ring tangent at about +/-48 degrees.
  This avoids long CHARACTER/SETTINGS labels being cut by the avatar hole.
  Type uses system Arial bold/italic fallback. Cyberpunk follows the
  radial arc with neon accents; Normal rendering stays unchanged.
- Rotated asymmetrical black label plates with a second offset red layer,
  crisp white edges, red diagonal registration bars, and outlined vector
  letterforms with a tight shadow create a game-like printed sticker feel.
- On sector hover, type and label plate scale +11% over ~145ms, changing
  to a high-contrast white panel with black type in Persona styling.
  This is rendering only; hit-test radius, pointer movement threshold,
  dead zone, click-through and right-mouse release routing are unchanged.
- Numbered corner marks 01–06 now live within the corresponding label.
  The old glyphs no longer float detached at the outside of the ring.
- Text size uses measured GraphicsPath bounds with affine centering;
  all label painting is clipped to the sector GraphicsPath, preventing
  overspill into the avatar's transparent hole or the adjacent wedge.
- No downloaded game assets, licensed game font, custom font files,
  model/voice changes, tool calls, memory changes or new permissions.
- Seven new source contracts in tests/test_ui_r3b_persona_typography.py
  supplement the existing UI-R1/R2/R3 regression tests.

Windows validation from repo root:
  git fetch origin
  git switch --track origin/feature/s13-ui-r3b-persona-typography
  dotnet build apps/satou-desktop/Satou.Desktop.csproj
  python -m unittest discover -s tests -p "test_ui_r*.py" -v
  python -m scripts.run_h21_validation --mode full --deep
  python main.py --voice --avatar --character capri

Visual checklist: confirm POSE/TOOLS/PLAN/CHAT/CHARACTER/SETTINGS are
noticeably larger and readable at 100% and 150% display scale, labels
tilt without touching the character, top and side label words do not
clip noticeably, and hover appears white-black with pop-out growth.
Also validate screen edges, Dock radial invocation, mouse-up selection
vs cancellation, and all three themes. Existing category box, scrollbar,
pose dispatcher and tool permissions must remain unchanged.

Status: implementation committed; Windows build/visual tests for R3B
are pending owner verification. Prior UI-R3 Windows results do not
constitute test evidence for this new branch.


## UI-R4 — Persona Shatter (varian Burst, terpisah dari Persona Ring)

Branch `feature/s13-ui-r4-persona-shatter` berasal dari
`feature/s13-ui-r3b-persona-typography` (`d80575a9`). User
meminta alternatif pie menu Persona 5 yang tidak melingkar penuh,
menyerupai panel-panel meledak/pecah dengan tulisan bergaya game.

**Sudah diimplementasikan pada kode WinForms (belum diverifikasi di Windows):**
- `persona_shatter` ditambahkan sebagai opsi keempat pada
  `Settings > Appearance > Radial Menu`. Default `persona`
  dipertahankan, begitu juga `normal` dan `cyberpunk`.
- Enam bilah poligon asimetris yang memancar dari avatar, dengan
  profil ujung luar berbeda per kategori dan celah nyata antar-bilah.
  Shards dekoratif tidak menjadi target klik. Tidak ada outline lingkaran
  utuh pada varian ini.
- `PersonaShatterGeometry.CreateSlice` adalah sumber geometri bersama
  untuk penggambaran dan target klik; `HitTest` memakai
  `GraphicsPath.IsVisible`. Mouse-up di bagian tengah, sela, di luar
  poligon, maupun bilah dekoratif menghasilkan cancel. Posisi pointer
  diperiksa setelah ambang gerak yang sama seperti mode sebelumnya.
- Bentuk hover dapat melebar hanya secara visual; enam GraphicsPath
  dasar dibuat sekali untuk hit-test dan dilepas saat Form dispose.
  Label dan shadow meminjam renderer tipografi vektor UI-R3B dan tetap
  di-clip ke poligon masing-masing. Pengaturan opacity outer/inner tetap.
- Menu box Persona yang sedikit lebih tinggi, animasi hover, scrollbar
  khusus, backend authorization tools, dan gesture right-hold/release
  dari tahap sebelumnya tidak diubah.

File utama: `apps/satou-desktop/PersonaShatterGeometry.cs`,
`AvatarRadialMenu.cs`, `RadialMenuPreferences.cs`,
`SettingsForm.cs`, `AvatarCategoryMenu.cs`.
Regresi lama `test_ui_r3_persona_theme.py` diperbarui untuk opsi
keempat dan tes sumber baru `test_ui_r4_persona_shatter.py` berisi
11 kontrak untuk geometri, cancel, hover, disposal, opacity, dan izin.

### Validasi dari owner Windows

```powershell
git fetch origin
git switch --track origin/feature/s13-ui-r4-persona-shatter
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

1. Pilih Persona Shatter dari Settings > Appearance > Radial Menu.
   Periksa bentuk tidak bulat, 6 bilah, tulisan besar, avatar di tengah.
2. Tahan klik kanan, arahkan pada masing-masing panel lalu lepaskan;
   cek enam kategori benar. Lepaskan pada tengah/antar-panel/ujung
   shard dekorasi harus membatalkan pilihan.
3. Hover memperbesar panel namun mouse-up di luar bentuk asli tidak
   memilih aksi. Klik kanan singkat tetap membuka chat.
4. Uji ketika avatar dekat taskbar, tiap sudut layar, ukuran avatar
   kecil/besar, DPI 100%/150%, serta multi-monitor.
5. Ganti kembali ke Persona Ring, Cyberpunk, dan Normal; pastikan
   tampilannya tidak berubah. Menu box/scrollbar tetap bekerja, Tools
   tetap butuh izin backend dan Productivity belum bisa dipicu.

**Status:** Kode telah dikomit, source review dilakukan, dan simulasi
geometri dalam JavaScript untuk 6 bentuk menunjukkan: center 0 hit,
6 titik tengah sektor tepat satu hit, 6 celah antar sektor 0 hit,
900 sampel sudut tanpa overlap. Ini tidak menggantikan build .NET,
pengujian GDI+ dan mouse Windows yang belum dilakukan pada branch R4.


## UI-R4B — Koreksi visual: detached Persona Burst Collage

**Alasan revisi:** owner melaporkan screenshot UI-R4 masih terlihat
seperti cincin. Penyebabnya: \`CreateSlice\` menggambar enam bilah
berdasarkan sudut 60 derajat dengan busur/garis radius dalam yang sama,
sehingga gerigi di luar tidak benar-benar mengubah layout menjadi
kolase acak seperti gambar referensi.

**Perubahan di branch**
\`feature/s13-ui-r4b-persona-burst-collage\`:
- \`PersonaShatterGeometry\` tidak lagi memiliki sektor, busur,
  \`CreateSlice\`, atau annulus. Setiap kategori sekarang sebuah
  \`PersonaBurstCard\` dengan *koordinat, radius, ukuran, kemiringan*
  berbeda, dan bentuk kartu enam titik bersudut/tak beraturan.
- \`DrawShatterFrame\` tidak membuat wedge. Ia menggambar potongan
  merah dekoratif yang memancar dari pusat, *enam banner hitam/putih
  dengan backplate merah* berposisi tidak simetris, huruf Arial
  bold/italic berskala besar dan sedikit nomor label. Tidak ada
  lingkaran luar atau garis pembatas sektor. Area avatar tetap
  transparan secara default dan dilindungi dari drawing oleh
  \`Graphics.SetClip(..., CombineMode.Exclude)\`.
- Hit testing memakai \`CreatePlate\` yang sama dengan renderer
  depan; bukan hit-test radius/sudut terdekat. Ini tidak menambah
  permission atau memengaruhi dispatcher Python. Di sela kartu,
  tengah avatar, dan di luar seluruh kartu adalah cancel.
  Jika ada overlap, kartu yang digambar belakangan dipilih.
- Hover memperbesar/menjauhkan banner hanya secara visual;
  hit area precomputed yang stabil tidak berubah. Tooltip/palette
  dan klik kanan singkat tidak diubah.
- Nested menu row dan scrollbar khusus sekarang menganggap
  \`persona_shatter\` sebagai varian Persona (sebelumnya sempat
  jatuh ke gaya non-Persona).
- Tes sumber \`tests/test_ui_r4_persona_shatter.py\` diganti:
  sekarang 15 tests, termasuk pemeriksaan numerik geometri
  untuk memastikan pusat avatar kosong, 6 label dapat diklik
  secara independen, dan layout tidak berupa cincin yang tersambung.
- Tema \`persona\` ring, \`cyberpunk\` dan \`normal\` tetap utuh.
  Shatter adalah pilihan terpisah di Settings.

Windows owner sebelumnya: **UI-R4 57 source tests OK, H21 FULL
2326 OK**, berdasarkan hasil yang dikirim owner. Itu adalah baseline
R4, **bukan** hasil validasi R4B. R4B masih harus di-build dan
diuji pada Windows 11.

**Uji Windows:**

\`\`\`powershell
git fetch origin
git switch --track origin/feature/s13-ui-r4b-persona-burst-collage
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
\`\`\`

Pilih tema \`Persona-inspired / Shattered Burst\`, tahan klik kanan
pada avatar, lalu lepaskan kursor di tiap banner, sela banner,
avatar, dan luar menu. Periksa teks bergerak/hit test tepat,
menu box panjang/scroll, transparansi, avatar tetap terlihat,
serta tepi layar dan DPI 100%/150%. Kirim screenshot hasil
sebelum menyatakan desain selesai.

UI-R4B geometry final: enam banner disusun bertingkat kiri/kanan (3 + 3) dengan sudut dan radius tak beraturan, bukan enam posisi 60° yang merata. Tes sumber sekarang mencakup 15 kontrak termasuk larangan pola orbit simetris. Build dan visual Windows tetap perlu validasi owner.


## UI-R4C — Persona Fan Layout (revisi setelah screenshot R4B)

**Tujuan:** mengganti posisi menu R4B yang masih terlalu berjauhan
dan abstrak menjadi dua kipas padat berisi tiga banner di kiri
(POSE, SETTINGS, CHARACTER) dan tiga di kanan (TOOLS, PLAN, CHAT),
tanpa kehilangan karakter visual Persona-inspired.

Implementasi dalam branch `feature/s13-ui-r4c-persona-fan-layout`:
- `PersonaShatterGeometry.cs` sekarang memakai enam `CardCenters`
  kartesian manual X/Y, bukan sudut/radius orbital. Posisi kiri
  dan kanan mempunyai pola atas–tengah–bawah yang rapat, miring ke
  pusat seperti dua kipas. Lebar, tinggi, dan rotasi tiap banner
  tetap unik, sesuai category index yang ada.
- `GetCard` menggunakan `avatarClearRadius - 95f * scale` sebagai
  penyesuaian arah X bagi avatar kecil/besar. Setiap banner memakai
  `scale` DPI; ruang avatar tidak ditutupi.
- Hover diperhalus menjadi maksimum +6% lebar, +5% tinggi,
  offset +2.2% menjauhi pusat. Hit-test tetap menggunakan
  `CreatePlate` dasar statis, bukan visual hover; celah
  antarkartu dan pusat avatar tetap tidak memicu aksi.
- `DrawBurstSplashes` di `AvatarRadialMenu.cs` diubah dari
  29 garis + 9 pecahan besar menjadi **14 garis + 5 fragmen**,
  pendek dan lebih terfokus sehingga tombol lebih dominan.
- Tidak mengubah right-hold/release, menu box, scrollbar,
  permission Python, widget chat, atau tiga tema lain.

**Pemeriksaan internal:** formula poligon dihitung ulang untuk
skala 0.5–2.1 dan berbagai radius pusat; tidak ditemukan overlap
antarbanner atau penutupan pusat dalam pemeriksaan sampel.
Pemeriksaan konsistensi source C# dan tes selesai, tetapi itu
**belum menggantikan build .NET maupun tes visual di Windows**.

Tes: `test_ui_r4_persona_shatter.py` disesuaikan (15 kontrak)
untuk `CardCenters`, plus `test_ui_r4c_persona_fan.py` (8 kontrak)
untuk dua kelompok kiri/kanan, keamanan hit-test di berbagai
ukuran avatar/DPI, hover, pecahan, dan izin.

Uji di Windows dari root repo:

```powershell
git fetch origin
git switch --track origin/feature/s13-ui-r4c-persona-fan-layout
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

Pilih `Persona-inspired / Shattered Burst` di Settings > Appearance.
Periksa enam banner benar membentuk *dua kipas*, jarak antartombol
lebih rapat, tidak menutupi avatar; hover tidak mendesak tombol lain;
menu normal/cyberpunk/persona ring dan menu box tetap berfungsi.
Uji juga pointer release di setiap banner, sela dan pusat,
DPI 100%/150%, tepi monitor, dan multi-monitor. Jika screenshot
masih tampak terlalu renggang, koreksi hanya array `CardCenters`
dan `CardTilts` tanpa menyentuh dispatcher atau perizinan.
