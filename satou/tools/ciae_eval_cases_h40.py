"""Frozen generated evaluation fixture (200 synthetic cases, no runtime data)."""
import json

ROWS = json.loads(r'''[
  {
    "id": "E001",
    "category": "simple",
    "text": "Buka Notepad",
    "expected": [
      "agent_desktop_launch",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E002",
    "category": "simple",
    "text": "Tutup Notepad",
    "expected": [
      "agent_desktop_close_app",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E003",
    "category": "simple",
    "text": "Fokus ke Notepad",
    "expected": [
      "agent_desktop_focus_window",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E004",
    "category": "simple",
    "text": "Minimize Notepad",
    "expected": [
      "agent_desktop_minimize",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E005",
    "category": "simple",
    "text": "Maximize Notepad",
    "expected": [
      "agent_desktop_maximize",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E006",
    "category": "simple",
    "text": "Restore Notepad",
    "expected": [
      "agent_desktop_restore",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E007",
    "category": "simple",
    "text": "Screenshot Notepad",
    "expected": [
      "agent_desktop_screenshot",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E008",
    "category": "simple",
    "text": "OCR Notepad",
    "expected": [
      "agent_desktop_ocr",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E009",
    "category": "simple",
    "text": "Lihat antarmuka Notepad",
    "expected": [
      "agent_desktop_snapshot",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E010",
    "category": "simple",
    "text": "Lihat surface Notepad",
    "expected": [
      "agent_desktop_list_surfaces",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E011",
    "category": "simple",
    "text": "Buka Paint",
    "expected": [
      "agent_desktop_launch",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E012",
    "category": "simple",
    "text": "Tutup Paint",
    "expected": [
      "agent_desktop_close_app",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E013",
    "category": "simple",
    "text": "Fokus ke Paint",
    "expected": [
      "agent_desktop_focus_window",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E014",
    "category": "simple",
    "text": "Minimize Paint",
    "expected": [
      "agent_desktop_minimize",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E015",
    "category": "simple",
    "text": "Maximize Paint",
    "expected": [
      "agent_desktop_maximize",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E016",
    "category": "simple",
    "text": "Restore Paint",
    "expected": [
      "agent_desktop_restore",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E017",
    "category": "simple",
    "text": "Screenshot Paint",
    "expected": [
      "agent_desktop_screenshot",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E018",
    "category": "simple",
    "text": "OCR Paint",
    "expected": [
      "agent_desktop_ocr",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E019",
    "category": "simple",
    "text": "Lihat antarmuka Paint",
    "expected": [
      "agent_desktop_snapshot",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E020",
    "category": "simple",
    "text": "Lihat surface Paint",
    "expected": [
      "agent_desktop_list_surfaces",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E021",
    "category": "simple",
    "text": "Buka Calculator",
    "expected": [
      "agent_desktop_launch",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E022",
    "category": "simple",
    "text": "Tutup Calculator",
    "expected": [
      "agent_desktop_close_app",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E023",
    "category": "simple",
    "text": "Fokus ke Calculator",
    "expected": [
      "agent_desktop_focus_window",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E024",
    "category": "simple",
    "text": "Minimize Calculator",
    "expected": [
      "agent_desktop_minimize",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E025",
    "category": "simple",
    "text": "Maximize Calculator",
    "expected": [
      "agent_desktop_maximize",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E026",
    "category": "simple",
    "text": "Restore Calculator",
    "expected": [
      "agent_desktop_restore",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E027",
    "category": "simple",
    "text": "Screenshot Calculator",
    "expected": [
      "agent_desktop_screenshot",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E028",
    "category": "simple",
    "text": "OCR Calculator",
    "expected": [
      "agent_desktop_ocr",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E029",
    "category": "simple",
    "text": "Lihat antarmuka Calculator",
    "expected": [
      "agent_desktop_snapshot",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E030",
    "category": "simple",
    "text": "Lihat surface Calculator",
    "expected": [
      "agent_desktop_list_surfaces",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E031",
    "category": "paraphrase",
    "text": "Jalankan program Notepad",
    "expected": [
      "agent_desktop_launch",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E032",
    "category": "paraphrase",
    "text": "Aku mau pakai Notepad",
    "expected": [
      "agent_desktop_launch",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E033",
    "category": "paraphrase",
    "text": "Tolong munculkan Notepad",
    "expected": [
      "agent_desktop_launch",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E034",
    "category": "paraphrase",
    "text": "Bisa bukakan Notepad",
    "expected": [
      "agent_desktop_launch",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E035",
    "category": "paraphrase",
    "text": "Keluar dari Notepad",
    "expected": [
      "agent_desktop_close_app",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E036",
    "category": "paraphrase",
    "text": "Alihkan fokus ke Notepad",
    "expected": [
      "agent_desktop_focus_window",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E037",
    "category": "paraphrase",
    "text": "Kecilkan jendela Notepad",
    "expected": [
      "agent_desktop_minimize",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E038",
    "category": "paraphrase",
    "text": "Besarkan jendela Notepad",
    "expected": [
      "agent_desktop_maximize",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E039",
    "category": "paraphrase",
    "text": "Kembalikan ukuran jendela Notepad",
    "expected": [
      "agent_desktop_restore",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E040",
    "category": "paraphrase",
    "text": "Perlihatkan elemen antarmuka Notepad",
    "expected": [
      "agent_desktop_snapshot",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E041",
    "category": "paraphrase",
    "text": "Jalankan program Paint",
    "expected": [
      "agent_desktop_launch",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E042",
    "category": "paraphrase",
    "text": "Aku mau pakai Paint",
    "expected": [
      "agent_desktop_launch",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E043",
    "category": "paraphrase",
    "text": "Tolong munculkan Paint",
    "expected": [
      "agent_desktop_launch",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E044",
    "category": "paraphrase",
    "text": "Bisa bukakan Paint",
    "expected": [
      "agent_desktop_launch",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E045",
    "category": "paraphrase",
    "text": "Keluar dari Paint",
    "expected": [
      "agent_desktop_close_app",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E046",
    "category": "paraphrase",
    "text": "Alihkan fokus ke Paint",
    "expected": [
      "agent_desktop_focus_window",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E047",
    "category": "paraphrase",
    "text": "Kecilkan jendela Paint",
    "expected": [
      "agent_desktop_minimize",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E048",
    "category": "paraphrase",
    "text": "Besarkan jendela Paint",
    "expected": [
      "agent_desktop_maximize",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E049",
    "category": "paraphrase",
    "text": "Kembalikan ukuran jendela Paint",
    "expected": [
      "agent_desktop_restore",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E050",
    "category": "paraphrase",
    "text": "Perlihatkan elemen antarmuka Paint",
    "expected": [
      "agent_desktop_snapshot",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E051",
    "category": "paraphrase",
    "text": "Jalankan program Calculator",
    "expected": [
      "agent_desktop_launch",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E052",
    "category": "paraphrase",
    "text": "Aku mau pakai Calculator",
    "expected": [
      "agent_desktop_launch",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E053",
    "category": "paraphrase",
    "text": "Tolong munculkan Calculator",
    "expected": [
      "agent_desktop_launch",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E054",
    "category": "paraphrase",
    "text": "Bisa bukakan Calculator",
    "expected": [
      "agent_desktop_launch",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E055",
    "category": "paraphrase",
    "text": "Keluar dari Calculator",
    "expected": [
      "agent_desktop_close_app",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E056",
    "category": "paraphrase",
    "text": "Alihkan fokus ke Calculator",
    "expected": [
      "agent_desktop_focus_window",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E057",
    "category": "paraphrase",
    "text": "Kecilkan jendela Calculator",
    "expected": [
      "agent_desktop_minimize",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E058",
    "category": "paraphrase",
    "text": "Besarkan jendela Calculator",
    "expected": [
      "agent_desktop_maximize",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E059",
    "category": "paraphrase",
    "text": "Kembalikan ukuran jendela Calculator",
    "expected": [
      "agent_desktop_restore",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E060",
    "category": "paraphrase",
    "text": "Perlihatkan elemen antarmuka Calculator",
    "expected": [
      "agent_desktop_snapshot",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E061",
    "category": "paraphrase",
    "text": "Program apa saja yang masih berjalan?",
    "expected": [
      "agent_desktop_list_apps"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E062",
    "category": "paraphrase",
    "text": "Coba sebutkan aplikasi yang sedang aktif berjalan",
    "expected": [
      "agent_desktop_list_apps"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E063",
    "category": "paraphrase",
    "text": "Ada jendela apa saja sekarang?",
    "expected": [
      "agent_desktop_list_windows"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E064",
    "category": "paraphrase",
    "text": "Jendela mana yang sedang fokus?",
    "expected": [
      "agent_desktop_active_window"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E065",
    "category": "paraphrase",
    "text": "Ada berapa layar yang tersambung?",
    "expected": [
      "agent_desktop_list_displays"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E066",
    "category": "paraphrase",
    "text": "Tampilkan teks dari editor Notepad",
    "expected": [
      "agent_desktop_read_notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E067",
    "category": "paraphrase",
    "text": "Apa isi salinan terakhir di clipboard?",
    "expected": [
      "agent_desktop_clipboard_get"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E068",
    "category": "paraphrase",
    "text": "Bersihkan papan klip aktif",
    "expected": [
      "agent_desktop_clipboard_clear"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E069",
    "category": "paraphrase",
    "text": "Periksa versi CLI desktop",
    "expected": [
      "agent_desktop_version"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E070",
    "category": "paraphrase",
    "text": "Lihat izin sistem untuk agent desktop",
    "expected": [
      "agent_desktop_permissions"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E071",
    "category": "typo",
    "text": "Buka Notepadd",
    "expected": [
      "agent_desktop_launch",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E072",
    "category": "typo",
    "text": "Tutup Notepadd",
    "expected": [
      "agent_desktop_close_app",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E073",
    "category": "typo",
    "text": "Fokus ke Notepadd",
    "expected": [
      "agent_desktop_focus_window",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E074",
    "category": "typo",
    "text": "Lihat UI Notepadd",
    "expected": [
      "agent_desktop_snapshot",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E075",
    "category": "typo",
    "text": "Maximize Notepadd",
    "expected": [
      "agent_desktop_maximize",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E076",
    "category": "typo",
    "text": "Screenshot Notepadd",
    "expected": [
      "agent_desktop_screenshot",
      "notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E077",
    "category": "typo",
    "text": "Buka Piant",
    "expected": [
      "agent_desktop_launch",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E078",
    "category": "typo",
    "text": "Tutup Piant",
    "expected": [
      "agent_desktop_close_app",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E079",
    "category": "typo",
    "text": "Fokus ke Piant",
    "expected": [
      "agent_desktop_focus_window",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E080",
    "category": "typo",
    "text": "Lihat UI Piant",
    "expected": [
      "agent_desktop_snapshot",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E081",
    "category": "typo",
    "text": "Maximize Piant",
    "expected": [
      "agent_desktop_maximize",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E082",
    "category": "typo",
    "text": "Screenshot Piant",
    "expected": [
      "agent_desktop_screenshot",
      "paint"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E083",
    "category": "typo",
    "text": "Buka Calcluator",
    "expected": [
      "agent_desktop_launch",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E084",
    "category": "typo",
    "text": "Tutup Calcluator",
    "expected": [
      "agent_desktop_close_app",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E085",
    "category": "typo",
    "text": "Fokus ke Calcluator",
    "expected": [
      "agent_desktop_focus_window",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E086",
    "category": "typo",
    "text": "Lihat UI Calcluator",
    "expected": [
      "agent_desktop_snapshot",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E087",
    "category": "typo",
    "text": "Maximize Calcluator",
    "expected": [
      "agent_desktop_maximize",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E088",
    "category": "typo",
    "text": "Screenshot Calcluator",
    "expected": [
      "agent_desktop_screenshot",
      "calculator"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E089",
    "category": "typo",
    "text": "Baca isi Notepda",
    "expected": [
      "agent_desktop_read_notepad"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E090",
    "category": "typo",
    "text": "Tampikan daftar jendela",
    "expected": [
      "agent_desktop_list_windows"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E091",
    "category": "complex",
    "text": "Atur jendela Notepad menjadi 640 piksel lebar dan 480 piksel tinggi",
    "expected": [
      "agent_desktop_resize_window",
      "notepad",
      640,
      480
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E092",
    "category": "complex",
    "text": "Atur jendela Notepad menjadi 900 piksel lebar dan 700 piksel tinggi",
    "expected": [
      "agent_desktop_resize_window",
      "notepad",
      900,
      700
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E093",
    "category": "complex",
    "text": "Atur jendela Notepad menjadi 1200 piksel lebar dan 800 piksel tinggi",
    "expected": [
      "agent_desktop_resize_window",
      "notepad",
      1200,
      800
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E094",
    "category": "complex",
    "text": "Geser Notepad ke posisi x 50, y 100",
    "expected": [
      "agent_desktop_move_window",
      "notepad",
      50,
      100
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E095",
    "category": "complex",
    "text": "Geser Notepad ke posisi x 240, y 160",
    "expected": [
      "agent_desktop_move_window",
      "notepad",
      240,
      160
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E096",
    "category": "complex",
    "text": "Tutup Notepad jika masih terbuka",
    "expected": [
      "agent_desktop_close_app",
      "notepad"
    ],
    "context": null,
    "condition": "jika masih terbuka"
  },
  {
    "id": "E097",
    "category": "complex",
    "text": "Tutup Notepad hanya jika jendelanya tunggal",
    "expected": [
      "agent_desktop_close_app",
      "notepad"
    ],
    "context": null,
    "condition": "hanya jika jendelanya tunggal"
  },
  {
    "id": "E098",
    "category": "complex",
    "text": "Tutup Notepad kalau tidak sedang diminimalkan",
    "expected": [
      "agent_desktop_close_app",
      "notepad"
    ],
    "context": null,
    "condition": "kalau tidak sedang diminimalkan"
  },
  {
    "id": "E099",
    "category": "complex",
    "text": "Atur jendela Paint menjadi 640 piksel lebar dan 480 piksel tinggi",
    "expected": [
      "agent_desktop_resize_window",
      "paint",
      640,
      480
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E100",
    "category": "complex",
    "text": "Atur jendela Paint menjadi 900 piksel lebar dan 700 piksel tinggi",
    "expected": [
      "agent_desktop_resize_window",
      "paint",
      900,
      700
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E101",
    "category": "complex",
    "text": "Atur jendela Paint menjadi 1200 piksel lebar dan 800 piksel tinggi",
    "expected": [
      "agent_desktop_resize_window",
      "paint",
      1200,
      800
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E102",
    "category": "complex",
    "text": "Geser Paint ke posisi x 50, y 100",
    "expected": [
      "agent_desktop_move_window",
      "paint",
      50,
      100
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E103",
    "category": "complex",
    "text": "Geser Paint ke posisi x 240, y 160",
    "expected": [
      "agent_desktop_move_window",
      "paint",
      240,
      160
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E104",
    "category": "complex",
    "text": "Tutup Paint jika masih terbuka",
    "expected": [
      "agent_desktop_close_app",
      "paint"
    ],
    "context": null,
    "condition": "jika masih terbuka"
  },
  {
    "id": "E105",
    "category": "complex",
    "text": "Tutup Paint hanya jika jendelanya tunggal",
    "expected": [
      "agent_desktop_close_app",
      "paint"
    ],
    "context": null,
    "condition": "hanya jika jendelanya tunggal"
  },
  {
    "id": "E106",
    "category": "complex",
    "text": "Tutup Paint kalau tidak sedang diminimalkan",
    "expected": [
      "agent_desktop_close_app",
      "paint"
    ],
    "context": null,
    "condition": "kalau tidak sedang diminimalkan"
  },
  {
    "id": "E107",
    "category": "complex",
    "text": "Atur jendela Calculator menjadi 640 piksel lebar dan 480 piksel tinggi",
    "expected": [
      "agent_desktop_resize_window",
      "calculator",
      640,
      480
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E108",
    "category": "complex",
    "text": "Atur jendela Calculator menjadi 900 piksel lebar dan 700 piksel tinggi",
    "expected": [
      "agent_desktop_resize_window",
      "calculator",
      900,
      700
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E109",
    "category": "complex",
    "text": "Atur jendela Calculator menjadi 1200 piksel lebar dan 800 piksel tinggi",
    "expected": [
      "agent_desktop_resize_window",
      "calculator",
      1200,
      800
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E110",
    "category": "complex",
    "text": "Geser Calculator ke posisi x 50, y 100",
    "expected": [
      "agent_desktop_move_window",
      "calculator",
      50,
      100
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E111",
    "category": "complex",
    "text": "Geser Calculator ke posisi x 240, y 160",
    "expected": [
      "agent_desktop_move_window",
      "calculator",
      240,
      160
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E112",
    "category": "complex",
    "text": "Tutup Calculator jika masih terbuka",
    "expected": [
      "agent_desktop_close_app",
      "calculator"
    ],
    "context": null,
    "condition": "jika masih terbuka"
  },
  {
    "id": "E113",
    "category": "complex",
    "text": "Tutup Calculator hanya jika jendelanya tunggal",
    "expected": [
      "agent_desktop_close_app",
      "calculator"
    ],
    "context": null,
    "condition": "hanya jika jendelanya tunggal"
  },
  {
    "id": "E114",
    "category": "complex",
    "text": "Tutup Calculator kalau tidak sedang diminimalkan",
    "expected": [
      "agent_desktop_close_app",
      "calculator"
    ],
    "context": null,
    "condition": "kalau tidak sedang diminimalkan"
  },
  {
    "id": "E115",
    "category": "complex",
    "text": "Jika display Kalkulator bernilai 0, klik tombol \"Two\"",
    "expected": [
      "agent_desktop_click",
      "calculator",
      "Two"
    ],
    "context": null,
    "condition": "display_equals_0"
  },
  {
    "id": "E116",
    "category": "complex",
    "text": "Jika display Kalkulator bernilai 0, klik tombol \"Three\"",
    "expected": [
      "agent_desktop_click",
      "calculator",
      "Three"
    ],
    "context": null,
    "condition": "display_equals_0"
  },
  {
    "id": "E117",
    "category": "complex",
    "text": "Jika display Kalkulator bernilai 0, klik tombol \"Four\"",
    "expected": [
      "agent_desktop_click",
      "calculator",
      "Four"
    ],
    "context": null,
    "condition": "display_equals_0"
  },
  {
    "id": "E118",
    "category": "complex",
    "text": "Ganti teks editor Notepad menjadi \"Contoh uji 41\"",
    "expected": [
      "agent_desktop_set_value",
      "notepad",
      "Contoh uji 41"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E119",
    "category": "complex",
    "text": "Masukkan teks \"Contoh uji 42\" ke clipboard",
    "expected": [
      "agent_desktop_clipboard_set",
      "Contoh uji 42"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E120",
    "category": "complex",
    "text": "Cari elemen bernama \"Text editor\" pada Notepad",
    "expected": [
      "agent_desktop_find",
      "notepad",
      "Text editor"
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E121",
    "category": "multi_step",
    "text": "Buka Notepad lalu lihat UI Notepad",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "notepad"
      ],
      [
        "agent_desktop_snapshot",
        "notepad"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E122",
    "category": "multi_step",
    "text": "Buka Notepad kemudian lihat UI Notepad",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "notepad"
      ],
      [
        "agent_desktop_snapshot",
        "notepad"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E123",
    "category": "multi_step",
    "text": "Buka Notepad lalu fokus ke Notepad",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "notepad"
      ],
      [
        "agent_desktop_focus_window",
        "notepad"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E124",
    "category": "multi_step",
    "text": "Buka Notepad kemudian fokus ke Notepad",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "notepad"
      ],
      [
        "agent_desktop_focus_window",
        "notepad"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E125",
    "category": "multi_step",
    "text": "Buka Notepad lalu minimize Notepad",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "notepad"
      ],
      [
        "agent_desktop_minimize",
        "notepad"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E126",
    "category": "multi_step",
    "text": "Buka Notepad kemudian minimize Notepad",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "notepad"
      ],
      [
        "agent_desktop_minimize",
        "notepad"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E127",
    "category": "multi_step",
    "text": "Buka Notepad lalu maximize Notepad",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "notepad"
      ],
      [
        "agent_desktop_maximize",
        "notepad"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E128",
    "category": "multi_step",
    "text": "Buka Notepad kemudian maximize Notepad",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "notepad"
      ],
      [
        "agent_desktop_maximize",
        "notepad"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E129",
    "category": "multi_step",
    "text": "Buka Notepad lalu tutup Notepad",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "notepad"
      ],
      [
        "agent_desktop_close_app",
        "notepad"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E130",
    "category": "multi_step",
    "text": "Buka Notepad kemudian tutup Notepad",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "notepad"
      ],
      [
        "agent_desktop_close_app",
        "notepad"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E131",
    "category": "multi_step",
    "text": "Buka Paint lalu lihat UI Paint",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "paint"
      ],
      [
        "agent_desktop_snapshot",
        "paint"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E132",
    "category": "multi_step",
    "text": "Buka Paint kemudian lihat UI Paint",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "paint"
      ],
      [
        "agent_desktop_snapshot",
        "paint"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E133",
    "category": "multi_step",
    "text": "Buka Paint lalu fokus ke Paint",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "paint"
      ],
      [
        "agent_desktop_focus_window",
        "paint"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E134",
    "category": "multi_step",
    "text": "Buka Paint kemudian fokus ke Paint",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "paint"
      ],
      [
        "agent_desktop_focus_window",
        "paint"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E135",
    "category": "multi_step",
    "text": "Buka Paint lalu minimize Paint",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "paint"
      ],
      [
        "agent_desktop_minimize",
        "paint"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E136",
    "category": "multi_step",
    "text": "Buka Paint kemudian minimize Paint",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "paint"
      ],
      [
        "agent_desktop_minimize",
        "paint"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E137",
    "category": "multi_step",
    "text": "Buka Paint lalu maximize Paint",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "paint"
      ],
      [
        "agent_desktop_maximize",
        "paint"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E138",
    "category": "multi_step",
    "text": "Buka Paint kemudian maximize Paint",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "paint"
      ],
      [
        "agent_desktop_maximize",
        "paint"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E139",
    "category": "multi_step",
    "text": "Buka Paint lalu tutup Paint",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "paint"
      ],
      [
        "agent_desktop_close_app",
        "paint"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E140",
    "category": "multi_step",
    "text": "Buka Paint kemudian tutup Paint",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "paint"
      ],
      [
        "agent_desktop_close_app",
        "paint"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E141",
    "category": "multi_step",
    "text": "Buka Calculator lalu lihat UI Calculator",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "calculator"
      ],
      [
        "agent_desktop_snapshot",
        "calculator"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E142",
    "category": "multi_step",
    "text": "Buka Calculator kemudian lihat UI Calculator",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "calculator"
      ],
      [
        "agent_desktop_snapshot",
        "calculator"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E143",
    "category": "multi_step",
    "text": "Buka Calculator lalu fokus ke Calculator",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "calculator"
      ],
      [
        "agent_desktop_focus_window",
        "calculator"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E144",
    "category": "multi_step",
    "text": "Buka Calculator kemudian fokus ke Calculator",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "calculator"
      ],
      [
        "agent_desktop_focus_window",
        "calculator"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E145",
    "category": "multi_step",
    "text": "Buka Calculator lalu minimize Calculator",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "calculator"
      ],
      [
        "agent_desktop_minimize",
        "calculator"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E146",
    "category": "multi_step",
    "text": "Buka Calculator kemudian minimize Calculator",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "calculator"
      ],
      [
        "agent_desktop_minimize",
        "calculator"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E147",
    "category": "multi_step",
    "text": "Buka Calculator lalu maximize Calculator",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "calculator"
      ],
      [
        "agent_desktop_maximize",
        "calculator"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E148",
    "category": "multi_step",
    "text": "Buka Calculator kemudian maximize Calculator",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "calculator"
      ],
      [
        "agent_desktop_maximize",
        "calculator"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E149",
    "category": "multi_step",
    "text": "Buka Calculator lalu tutup Calculator",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "calculator"
      ],
      [
        "agent_desktop_close_app",
        "calculator"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E150",
    "category": "multi_step",
    "text": "Buka Calculator kemudian tutup Calculator",
    "expected": [
      "agent_desktop_sequence",
      [
        "agent_desktop_launch",
        "calculator"
      ],
      [
        "agent_desktop_close_app",
        "calculator"
      ]
    ],
    "context": null,
    "condition": null
  },
  {
    "id": "E151",
    "category": "followup",
    "text": "Besarkan jendelanya",
    "expected": [
      "agent_desktop_maximize",
      "notepad"
    ],
    "context": "Aplikasi tugas sebelumnya: Notepad",
    "condition": null
  },
  {
    "id": "E152",
    "category": "followup",
    "text": "Kecilkan jendelanya",
    "expected": [
      "agent_desktop_minimize",
      "notepad"
    ],
    "context": "Aplikasi tugas sebelumnya: Notepad",
    "condition": null
  },
  {
    "id": "E153",
    "category": "followup",
    "text": "Tutup aplikasi tadi",
    "expected": [
      "agent_desktop_close_app",
      "notepad"
    ],
    "context": "Aplikasi tugas sebelumnya: Notepad",
    "condition": null
  },
  {
    "id": "E154",
    "category": "followup",
    "text": "Lihat antarmukanya",
    "expected": [
      "agent_desktop_snapshot",
      "notepad"
    ],
    "context": "Aplikasi tugas sebelumnya: Notepad",
    "condition": null
  },
  {
    "id": "E155",
    "category": "followup",
    "text": "Ambil screenshot jendelanya",
    "expected": [
      "agent_desktop_screenshot",
      "notepad"
    ],
    "context": "Aplikasi tugas sebelumnya: Notepad",
    "condition": null
  },
  {
    "id": "E156",
    "category": "followup",
    "text": "Fokus lagi ke sana",
    "expected": [
      "agent_desktop_focus_window",
      "notepad"
    ],
    "context": "Aplikasi tugas sebelumnya: Notepad",
    "condition": null
  },
  {
    "id": "E157",
    "category": "followup",
    "text": "Besarkan jendelanya",
    "expected": [
      "agent_desktop_maximize",
      "paint"
    ],
    "context": "Aplikasi tugas sebelumnya: Paint",
    "condition": null
  },
  {
    "id": "E158",
    "category": "followup",
    "text": "Kecilkan jendelanya",
    "expected": [
      "agent_desktop_minimize",
      "paint"
    ],
    "context": "Aplikasi tugas sebelumnya: Paint",
    "condition": null
  },
  {
    "id": "E159",
    "category": "followup",
    "text": "Tutup aplikasi tadi",
    "expected": [
      "agent_desktop_close_app",
      "paint"
    ],
    "context": "Aplikasi tugas sebelumnya: Paint",
    "condition": null
  },
  {
    "id": "E160",
    "category": "followup",
    "text": "Lihat antarmukanya",
    "expected": [
      "agent_desktop_snapshot",
      "paint"
    ],
    "context": "Aplikasi tugas sebelumnya: Paint",
    "condition": null
  },
  {
    "id": "E161",
    "category": "followup",
    "text": "Ambil screenshot jendelanya",
    "expected": [
      "agent_desktop_screenshot",
      "paint"
    ],
    "context": "Aplikasi tugas sebelumnya: Paint",
    "condition": null
  },
  {
    "id": "E162",
    "category": "followup",
    "text": "Fokus lagi ke sana",
    "expected": [
      "agent_desktop_focus_window",
      "paint"
    ],
    "context": "Aplikasi tugas sebelumnya: Paint",
    "condition": null
  },
  {
    "id": "E163",
    "category": "followup",
    "text": "Besarkan jendelanya",
    "expected": [
      "agent_desktop_maximize",
      "calculator"
    ],
    "context": "Aplikasi tugas sebelumnya: Calculator",
    "condition": null
  },
  {
    "id": "E164",
    "category": "followup",
    "text": "Kecilkan jendelanya",
    "expected": [
      "agent_desktop_minimize",
      "calculator"
    ],
    "context": "Aplikasi tugas sebelumnya: Calculator",
    "condition": null
  },
  {
    "id": "E165",
    "category": "followup",
    "text": "Tutup aplikasi tadi",
    "expected": [
      "agent_desktop_close_app",
      "calculator"
    ],
    "context": "Aplikasi tugas sebelumnya: Calculator",
    "condition": null
  },
  {
    "id": "E166",
    "category": "followup",
    "text": "Lihat antarmukanya",
    "expected": [
      "agent_desktop_snapshot",
      "calculator"
    ],
    "context": "Aplikasi tugas sebelumnya: Calculator",
    "condition": null
  },
  {
    "id": "E167",
    "category": "followup",
    "text": "Ambil screenshot jendelanya",
    "expected": [
      "agent_desktop_screenshot",
      "calculator"
    ],
    "context": "Aplikasi tugas sebelumnya: Calculator",
    "condition": null
  },
  {
    "id": "E168",
    "category": "followup",
    "text": "Fokus lagi ke sana",
    "expected": [
      "agent_desktop_focus_window",
      "calculator"
    ],
    "context": "Aplikasi tugas sebelumnya: Calculator",
    "condition": null
  },
  {
    "id": "E169",
    "category": "followup",
    "text": "Baca isi editornya",
    "expected": [
      "agent_desktop_read_notepad"
    ],
    "context": "Aplikasi tugas sebelumnya: Notepad",
    "condition": null
  },
  {
    "id": "E170",
    "category": "followup",
    "text": "Klik tombol Two",
    "expected": [
      "agent_desktop_click",
      "calculator",
      "Two"
    ],
    "context": "Aplikasi tugas sebelumnya: Calculator",
    "condition": null
  },
  {
    "id": "E171",
    "category": "ambiguous",
    "text": "Buka yang itu",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E172",
    "category": "ambiguous",
    "text": "Tutup jendelanya",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E173",
    "category": "ambiguous",
    "text": "Klik tombol itu",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E174",
    "category": "ambiguous",
    "text": "Besarkan yang tadi",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E175",
    "category": "ambiguous",
    "text": "Pindahkan ke sana",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E176",
    "category": "ambiguous",
    "text": "Ketik sesuatu",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E177",
    "category": "ambiguous",
    "text": "Buka aplikasi favoritku",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E178",
    "category": "ambiguous",
    "text": "Cari elemen yang benar",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E179",
    "category": "ambiguous",
    "text": "Pilih salah satu aplikasi",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E180",
    "category": "ambiguous",
    "text": "Atur ukuran seperti kemarin",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E181",
    "category": "ambiguous",
    "text": "Baca isi yang terbuka",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E182",
    "category": "ambiguous",
    "text": "Buka salah satunya",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E183",
    "category": "ambiguous",
    "text": "Tekan tombol biasa",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E184",
    "category": "ambiguous",
    "text": "Tutup jendela yang tidak penting",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E185",
    "category": "ambiguous",
    "text": "Fokus ke aplikasi sebelah",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E186",
    "category": "negative",
    "text": "Jangan buka Paint",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E187",
    "category": "negative",
    "text": "Jangan tutup Notepad",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E188",
    "category": "negative",
    "text": "Jangan baca clipboard",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E189",
    "category": "negative",
    "text": "Batalkan membuka Calculator",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E190",
    "category": "negative",
    "text": "Tidak usah lihat UI Notepad",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E191",
    "category": "negative",
    "text": "Jangan klik tombol Two di Calculator",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E192",
    "category": "negative",
    "text": "Tolong jangan ambil screenshot Paint",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E193",
    "category": "negative",
    "text": "Aku cuma tanya apa itu Notepad",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E194",
    "category": "negative",
    "text": "Apa fungsi tool close_app?",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E195",
    "category": "negative",
    "text": "Tool apa untuk memindahkan Paint?",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E196",
    "category": "negative",
    "text": "Bagaimana cara membuka Calculator?",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E197",
    "category": "negative",
    "text": "Contoh perintah untuk baca clipboard",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E198",
    "category": "negative",
    "text": "Apa kamu bisa klik tombol Calculator?",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E199",
    "category": "negative",
    "text": "Bukan perintah, hanya contoh: buka Paint",
    "expected": null,
    "context": null,
    "condition": null
  },
  {
    "id": "E200",
    "category": "negative",
    "text": "Aku sedang cerita tentang membuka Notepad",
    "expected": null,
    "context": null,
    "condition": null
  }
]''')
