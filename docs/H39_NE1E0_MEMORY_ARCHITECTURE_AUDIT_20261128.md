# H39-NE1E.0 — Audit arsitektur memori dan kesinambungan (2026-11-28)

**Basis kode:** `feature/h39-ne1d1-startup-provider-lifecycle`, setelah acceptance 638 tes H39 OK (1 skipped) dan Groq aktif pada dua startup dari log owner. Dokumen ini merupakan **audit, bukan migrasi**. Tidak ada SQLite, .env, consent, GUI, routing, atau prompt produksi yang diubah pada milestone ini. Tes audit sintetis ditambahkan dan memerlukan Windows QA.

## Jawaban atas pertanyaan: apakah ada lima sistem memori?

Ada **lima kelompok fungsi** yang masuk akal bagi pengguna, tetapi bukan lima database yang seragam atau lima sumber fakta yang sama kuat. Nama file/tabel di bawah adalah kondisi implementasi, bukan rancangan baru.

| Lapisan pengguna | Implementasi/simpan | Menulis kapan | Konsumen dan catatan |
| --- | --- | --- | --- |
| 1. Character Memory (percakapan terakhir) | `satou/memory/character_context.py`, `character_context.db`; plus `Assistant.history` RAM | Hanya giliran lokal selesai, jika aktif; per karakter | `Assistant._history_for` memberi hingga 12 pesan (6 pasangan) ke lokal. DB menyimpan max 12 pasangan; kutipan lama dari pengguna bukan fakta terverifikasi. Tidak dipasok ke Groq. |
| 2. Legacy memories & facts | `satou/memory/store.py`, tabel `memories`, `companion_facts`, `interactions` di `satou.db` | Perintah `/remember`, `/remember-fact`, auto-capture legacy opsional, log opsional | `MemoryStore.search` max 5 memo; `relevant_facts` max 5 atau `contextual_facts` limit/budget. `interactions` bukan prompt recall otomatis. `memories` bebas tetap terpisah dari `companion_facts`. |
| 3. Structured Memory Library | `satou/memory/structured_memory.py`, tabel `managed_memory` dalam `satou.db` | CRUD pengguna di Settings atau proposal yang telah di-review | Shared User untuk dua karakter, Character Experience terpisah. `relevant()` max 3 / 560 karakter; `direct_recall()` dapat mengambil kategori tertentu. |
| 4. Memory Review / Conversational Auto | `memory_suggestions`, `confirmed_game_activity`, `MemorySuggestions`, `GameConversation` (state klarifikasi RAM), dalam `satou.db` | Usulan terbatas setelah giliran lokal selesai; simpan hanya setelah approval atau mode Conversational Auto yang dipilih sadar | **Draft tidak dimasukkan ke prompt model.** Yang disetujui masuk `managed_memory`; jurnal adalah provenance, bukan memori aktif kedua. Legacy `SATOU_COMPANION_AUTO_CAPTURE` adalah jalur tulis tambahan yang sebaiknya OFF. |
| 5. Topic Awareness / Perception / Initiative | `topic_engagement.db`, `perception_ledger.db`, `initiative_cadence.db` | Opt-in, hanya sinyal/kategori dari giliran lokal sukses | Tidak menjadi confirmed user facts. Topic/perception **bisa** memengaruhi peluang hint/pertanyaan lewat `_initiative_opportunity` jika mode initiative ON; bukan dump teks ke prompt. |
 
**Di luar lima kelompok:** `satou_knowledge.db` menyimpan *evidence web*, bukan fakta pribadi; `GroqChatState.history` adalah riwayat singkat **cloud session saja** (bukan Character Memory). `MemoryStore.interactions` adalah log terpisah, bukan retrieval otomatis. Tidak boleh mencampurkan semuanya sebagai “fakta”.

## Jalur aktif berdasarkan kode

### Local `Assistant.reply` / `reply_stream`

1. Perintah langsung dapat mengambil identitas, `StructuredMemory.direct_recall`, `memory_recall_reply` (bila memory response direct), atau `dialogue_recall_reply`. **Urutan tersebut memutuskan jawaban langsung**, tidak memeriksa sumber lain untuk konflik.
2. Pada jawaban model lokal, `_model_turn_context` mengambil `_memory_context` (freeform legacy + legacy facts), menambahkan `_structured_context`, lalu `_history_for` (6 pasangan terakhir) dan `_dialogue_guidance`. Pemeriksaan current-unnamed-activity memang bisa menahan memori lama untuk pertanyaan spesifik; ini guard yang penting, jangan dihapus.
3. Legacy freeform `MemoryStore.search()` dan legacy facts `contextual_facts()` punya ranking sendiri; Structured Library punya ranking sendiri. Gabungan daftar masuk `_system_prompt`, bukan satu ranking lintas sumber.
4. Secara terpisah, bila initiative opt-in aktif, topik/persepsi dapat dipakai untuk *decision* menghasilkan hint netral. Itu **bukan izin** untuk mempromosikan dugaan ke fakta.

### Capri managed Groq typed chat

`VoiceEngine._process_gui_chat` ketika `GroqChatState.active` memanggil `process_typed_turn`, **bukan** `Assistant.reply`. `_bounded_messages` menggunakan persona publik dan maksimum beberapa pasangan dari riwayat cloud konsensual itu sendiri; **tidak** menyalin `satou.db`, `character_context.db`, memori tersimpan, file, tool atau riwayat lokal ke Groq.

Akibatnya, **perbaikan retrieval SQLite lokal tidak akan otomatis meningkatkan kesinambungan chat Groq**. Ini keterbatasan arsitektur yang disengaja untuk privasi. Jangan menonaktifkan pemisahan ini hanya demi membuat Capri terlihat lebih ingat. Qwen fallback pada route Groq juga memakai pesan sintetis saat itu, bukan otomatis membaca seluruh memori lokal.

## Risiko yang ditemukan (bukan klaim bahwa semua sudah terjadi)

**P1 — Benturan sumber kebenaran / priority tidak eksplisit.**
`companion_facts`, `memories`, dan `managed_memory` dapat semuanya relevan ke pertanyaan yang sama dan masuk prompt sekaligus. Dedup ada pada level judul/entri dan saat approval tertentu, tetapi **tidak ada rekonsiliasi semantik global pada tahap retrieval**. Contoh sintetis: legacy mencatat `proyek Aurora: fase awal`, Library mencatat `Aurora: fase baru`; model dapat melihat keduanya sebagai aktif tanpa metadata urutan/kepercayaan yang jelas. Pengguna memang telah mengamati kebingungan nama proyek; jangan asumsikan dua catatan berarti kontradiksi tanpa bukti waktu.

**P1 — Fragmentasi kontinuitas Local vs Groq.**
Memori panjang lokal dan percakapan cloud sesi terpisah oleh desain. Kontinuitas LLM Groq terikat history sementara, dan restart menghilangkannya meskipun izin Cloud telah diingat. Izin koneksi Groq **bukan** izin mengunggah memori personal.

**P2 — Belum ada satu budget konteks lintas semua memori.**
Legacy freeform (maks. 5 item tetapi `remember` tidak membatasi panjangnya), legacy facts (maks. 5 / opsional 700 karakter), structured (maks. 3 / 560 karakter), dan history (12 pesan) memakai batas berbeda. Tanpa satu budget gabungan, prompt kecil bisa menerima konteks terlalu banyak, kurang relevan atau berulang.

**P2 — Bukti yang berbeda bisa tampak setara.**
Kutipan dialog sebelumnya adalah apa yang dikatakan pengguna, belum tentu fakta stabil; sedangkan Library adalah catatan yang disetujui. `_system_prompt` menyebut semua sebagai konteks memori namun tidak selalu melabeli sumber, timestamp dan status kepastian per kandidat.

**P2 — Banyak jalur penulisan bila semua toggle dinyalakan.**
Legacy direct auto-capture, suggestions/review, conversational auto, Character Memory, Topic/Perception, dan optional interaction log memiliki lifecycle independen. Beberapa menulis ke tabel berbeda dari pesan sama. Perlu aturan policy per sumber, bukan hanya menambah toggle. Review mode GUI sudah menghindari auto-capture legacy, tetapi pengaturan manual .env bisa berbeda.

**Batas yang SUDAH baik:** scope per karakter, review eksplisit, penyaring sensitif, veto `jangan diingat`, penghapusan terarah, penolakan tool/cloud untuk memori otomatis, confidence perception yang sementara, dan grounded-activity withholding. Jangan dibongkar tanpa acceptance khusus.

## Rekomendasi arsitektur: tiga lapisan konseptual, satu pengumpul bukti lokal

1. **Working context**: dialog terakhir dan rujukan satu sesi; TTL/retensi pendek, tidak otomatis menjadi fakta.
2. **Curated long-term memory**: `managed_memory` menjadi sumber fakta jangka panjang *utama untuk write baru*. `companion_facts` dan `memories` masuk *legacy read-only compatibility* dahulu, dengan penanda asal. Migrasi/edit/hapus hanya lewat approval dan preview pengguna, **tidak ada silent merge**.
3. **Observation + draft**: suggestions, topic, perception, cadence dan jurnal aktivitas. Jangan muncul sebagai fakta. Hanya output yang telah disetujui dapat masuk curated; dugaan tetap berstatus tentative.

Tambahkan satu **Local Memory Evidence Resolver** yang hanya membaca kandidat dari berbagai sumber, lalu menegakkan: provenance, relevansi, recency/kesegaran, status approval, pemisahan karakter, batas konteks gabungan, dedup, deteksi konflik dan abstain. **Prioritas usulan**: koreksi eksplisit pengguna terbaru > fakta Library terkonfirmasi yang relevan > legacy fakta eksplisit > kutipan dialog terbaru (bukti ujaran, bukan status kebenaran) > hipotesis tentative (tidak sebagai fakta). Ini **rancangan** yang belum berlaku; tidak setiap pernyataan baru otomatis membatalkan preferensi lama (misalnya menyukai dua game).

**Cloud tetap terpisah:** untuk Groq gunakan hanya riwayat cloud sementara yang disetujui. Jika nanti ingin Groq “ingat” lintas restart, butuh *mekanisme persetujuan terpisah per fakta/per item* atau ringkasan aman yang eksplisit dipilih pengguna; jangan mengirim `satou.db` atau Character Memory otomatis, dan jangan menyamakan izin Groq sekali dengan izin mengirim semua memori.

## Keputusan implementasi milestone ini

- **Tidak menambah sistem memori keenam**, database atau model tambahan.
- **Tidak menghapus/migrasi** satou.db, character_context.db, topic_engagement.db atau perception_ledger.db.
- Audit dan tes sintetis untuk membuktikan overlapping candidates, isolasi karakter, dan cloud boundary; tes bukan evaluasi naturalness LLM.
- **Langkah sesudah Windows QA**: H39-NE1E.1 local resolver **read-only/shadow terlebih dahulu**, merekam jumlah kandidat/duplikat/konflik/terpilih tanpa menyimpan teks pengguna dan tanpa mengubah jawaban. Bandingkan pada skenario konflik proyek lama vs aktivitas sekarang, permainan disukai vs sedang dimainkan, legacy duplicate, dan dua karakter. Baru ketika shadow selaras, rencanakan opt-in penggunaan resolver di jawaban lokal.

## QA (tidak menyentuh database pribadi)

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1e0-memory-architecture-audit
python -m unittest discover -s tests -p "test_h39ne1e0_memory_architecture_audit.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Semua tes menggunakan `tempfile.TemporaryDirectory()`; **jangan menjalankan tes destruktif pada data/memory milik pengguna**. Dalam sesi ini source telah ditinjau tetapi Windows build/test milestone baru belum dijalankan oleh asisten.
