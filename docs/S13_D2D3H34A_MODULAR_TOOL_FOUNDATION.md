# H34 — Panduan pengembangan tool modular

Baseline branch ini adalah H38-A pada `96934d5`, yang memuat roadmap H31
pada `d29b145`. H31 punya pekerjaan terpisah. Fondasi ini dapat diuji
tanpa WinForms, Ollama, jaringan provider, atau database pribadi.

## Jalur kode

`SafeToolRegistry` mendaftarkan tiga implementasi `BaseTool` yang sudah
tersedia. Setiap implementasi memiliki satu `ToolContract` dengan ID,
deskripsi, kategori, tier izin, skema parameter, skema hasil, dan efek
samping. `list_contracts()` memberikan salinan untuk katalog.
`list_tools()` mempertahankan format ringkas untuk CLI dan planner.

| ID | Parameter | Hasil |
| --- | --- | --- |
| `system_status` | Objek kosong | OS, rilis, Python, arsitektur |
| `workspace_files` | Objek kosong | Nama berkas yang diizinkan, maksimal 100, serta status pemotongan jika workspace tersedia |
| `read_workspace_file` | `path` relatif | Path dan isi teks hasil pembacaan |

Planner mengambil nama dan deskripsi dari katalog, lalu memakai
`validate` untuk proposal. Jalur eksekusi memakai handler yang sama dan
memvalidasi ulang parameter. Skema hasil mendokumentasikan kontrak;
postcondition validator generik adalah pekerjaan lanjutan. Tier izin
mendeskripsikan operasi. Persetujuan pengguna masih diperiksa oleh CLI
dan jalur voice yang sudah ada. S10, H15, dan H16 tetap memberi
pembatasan masing-masing.

## Menyiapkan tool berikutnya

1. Salin [template Python](../templates/tool_template.py) ke modul
   pengembangan dan isi ID yang stabil, metadata, serta skema parameter
   dan hasil. Nyatakan tier serta efek samping sesuai operasi sebenarnya.
2. Buat handler stateless. Implementasi dasar `validate` memastikan
   argumen berupa objek dengan tepat kunci yang diwajibkan. Tambahkan
   validasi tipe, batas ukuran, atau scope pada handler. Deklarasi skema
   saja tidak menjalankan pemeriksaan semantik.
3. Uji handler secara terisolasi dengan input sintetis, `TemporaryDirectory`,
   dan mock sesuai kebutuhan. Uji bahwa inspeksi dan validasi proposal
   bebas I/O. Kontrak dapat ditambahkan sebagai kode yang belum terdaftar.
4. Integrasi katalog aktif dilakukan bersama kebijakan izin dan tes
   entry point yang bersangkutan. Registry lama menerima hanya handler
   baca lokal tanpa efek samping. Gunakan template sebagai titik awal
   implementasi dan lakukan review izin sebelum mengaktifkannya.

## Menggunakan katalog dan gateway

`/tools` memberikan ringkasan untuk pengguna. `/tools --json` menampilkan
daftar kontrak aktif dengan ID, deskripsi, kategori, tier izin, skema
argumen, skema hasil, dan efek samping. Keduanya membaca katalog yang sama.
CLI hanya menampilkan katalog saat mode Assistant aktif.

Untuk jalur proposal, pilih tool dari `SafeToolRegistry`, lalu siapkan
`ToolPermissionGateway` dengan status ketersediaan yang masih berlaku.
Jika jalur memakai pemeriksaan H16, terapkan pemeriksaan pada argumen
pratinjau sebelum meminta persetujuan. Contoh di bawah memakai tool
status sistem sehingga argumennya kosong.

```python
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.terminal_confirmation_s15 import require_exact_terminal_token

gateway = ToolPermissionGateway(
    registry, "system_status", {},
    available=lambda: settings.assistant_enabled,
)
preview = gateway.preview
print(preview.tool, preview.arguments)
accepted = require_exact_terminal_token("Izinkan eksekusi? Ketik YA: ")
if gateway.approve(preview, terminal_accepted=accepted):
    result = gateway.execute(preview)
```

`registry` adalah instance `SafeToolRegistry` yang memakai workspace
aktif. Payload di atas diperiksa sebelum pratinjau tersedia. Hasil
konfirmasi harus berasal dari terminal. `execute` menggunakan snapshot
yang ditampilkan dan mengonsumsi persetujuan sebelum dispatch. Jika
eksekusi gagal, permintaan berikutnya perlu pratinjau dan izin baru.

## Pengujian Windows

Gunakan environment Python proyek dari root checkout branch H34-A.

```powershell
python -m unittest discover -s tests -p "test_h34a_tool_contracts.py" -v
python -m scripts.run_h21_validation
python -m scripts.run_h21_validation --mode full --deep
```

Jika ingin memeriksa katalog di CLI, jalankan `python main.py --character capri`,
ketik `/tools`, lalu `/exit`. Katalog yang diharapkan berisi tiga ID pada
tabel. Tes menggunakan mock untuk proposal dan pembacaan isi berkas.
