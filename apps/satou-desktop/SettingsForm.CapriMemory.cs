using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
using System.Text.Json;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    // H39-NE1E.7J.4 / K1 — LOCAL direct-input Capri memory consent.
    // The native user sees the exact fact and clicks Konfirmasi or Batal.
    // A one-shot Python challenge is carried internally, never exposed to AI tools.
    private Panel BuildCapriMemoryConsent()
    {
        var page = NewPage("Capri Memory");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("CAPRI MEMORY · KONFIRMASI LOKAL", 44, true));
        panel.Controls.Add(TextLine(
            "Hanya kalimat yang kamu ketik SENDIRI di halaman ini. " +
            "Tidak ada ekstraksi otomatis dari Groq, suara, layar, file, " +
            "tool, atau percakapan sebelumnya. Data tersimpan lokal tanpa enkripsi; " +
            "jangan masukkan rahasia, identitas pribadi, maupun data pekerjaan.", 108));
        panel.Controls.Add(TextLine(
            "Izin menyimpan dan izin berbagi konteks ke Groq adalah DUA " +
            "persetujuan terpisah. Default Groq OFF. Izin dapat dicabut / memori " +
            "dapat dihapus. Status berbagi saja tidak berarti data sudah dikirim.", 88));

        var cloudEnabled = new CheckBox {
            Width = 548, Height = 45,
            Text = "Izinkan konteks memori yang DISETUJUI ke Groq (global OFF default)",
            Checked = initialValues["SATOU_GROQ_MEMORY_CONTEXT_ENABLED"] == "true",
            BackColor = Background, ForeColor = Foreground,
        };
        panel.Controls.Add(cloudEnabled);
        panel.Controls.Add(TextLine(
            "Untuk mengaktifkan, selain tombol ini setiap memori harus " +
            "diizinkan secara terpisah. Mengaktifkan perlu RESTART Capri. " +
            "Menonaktifkan menghentikan penggunaan pada permintaan berikutnya; " +
            "data yang telah terkirim tidak bisa ditarik dari Groq.", 90));
        var saveCloudScope = MakeButton("Simpan izin konteks global", (_, _) => {
            bool enabled = cloudEnabled.Checked;
            if (enabled && MessageBox.Show(this,
                "Jika diterapkan setelah restart, konteks memori yang secara " +
                "terpisah ditandai IZIN GROQ dapat dikirim pada tiap chat cloud.\n" +
                "Teks akan diproses oleh Groq. Tidak ada jaminan filter otomatis " +
                "mampu mengenali semua informasi pribadi.\n\n" +
                "Aktifkan pengaturan ini? Default tetap OFF.",
                "Izin Global Memori Groq",
                MessageBoxButtons.YesNo, MessageBoxIcon.Warning,
                MessageBoxDefaultButton.Button2) != DialogResult.Yes)
            {
                cloudEnabled.Checked = false;
                return;
            }
            if (SafeEnvSettings.TrySave(projectRoot,
                new Dictionary<string, string> {
                    ["SATOU_GROQ_MEMORY_CONTEXT_ENABLED"] =
                        enabled ? "true" : "false"
                }, out var error))
            {
                initialValues["SATOU_GROQ_MEMORY_CONTEXT_ENABLED"] =
                    enabled ? "true" : "false";
                if (!enabled)
                    requestCloudRoute?.Invoke("off");
                MessageBox.Show(this,
                    enabled ? "Pengaturan tersimpan. RESTART Capri untuk mengaktifkan." :
                              "Penggunaan konteks dinonaktifkan. Mode Groq juga diminta OFF.",
                    "Capri Memory", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
            else
                MessageBox.Show(this, error, "Tidak bisa menyimpan",
                    MessageBoxButtons.OK, MessageBoxIcon.Warning);
        });
        panel.Controls.Add(saveCloudScope);

        panel.Controls.Add(TextLine(
            "Recall lokal tanpa model, termasuk saat Groq aktif: ketik atau ucapkan " +
            "‘Capri, cek memori Capri tentang proyek’ atau ‘Apa isi memori Capri?’. " +
            "Maksimal empat catatan relevan; tidak mengubah data atau izin berbagi.", 100));
        var status = TextLine("Muat daftar terlebih dahulu.", 68);
        panel.Controls.Add(status);
        var kind = new ComboBox {
            Width = 240, DropDownStyle = ComboBoxStyle.DropDownList,
            BackColor = Surface, ForeColor = Foreground
        };
        kind.Items.AddRange(new object[] {
            "Preferensi (preference)", "Proyek (project)", "Aktivitas (activity)"
        });
        kind.SelectedIndex = 0;
        DarkNative(kind);
        panel.Controls.Add(TextLine("Jenis memori", 29, true));
        panel.Controls.Add(kind);
        var subject = new TextBox {
            Width = 520, MaxLength = 72, BackColor = Surface,
            ForeColor = Foreground, BorderStyle = BorderStyle.FixedSingle
        };
        DarkNative(subject);
        panel.Controls.Add(TextLine(
            "Fakta pendek yang ditulis sendiri (3–72 karakter). Untuk koreksi, " +
            "pilih catatan lama di bawah dan tulis teks penggantinya di sini.", 60, true));
        panel.Controls.Add(subject);

        var records = new ListBox {
            Width = 540, Height = 180, IntegralHeight = false,
            BackColor = Surface, ForeColor = Foreground
        };
        DarkNative(records);
        panel.Controls.Add(TextLine("Memori Capri tersimpan · pilih satu", 36, true));
        panel.Controls.Add(records);
        var items = new List<(string Id, int Revision, bool Shared)>();
        Button? refresh = null, audit = null, add = null, replace = null, share = null, revoke = null, delete = null;
        var auditReport = new TextBox {
            Width = 540, Height = 185, Multiline = true, ReadOnly = true,
            ScrollBars = ScrollBars.Vertical, WordWrap = true,
            BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle, TabStop = false,
            Text = "Tekan Audit untuk menghitung metadata sumber memori lokal."
        };
        DarkNative(auditReport);
        string? pending = null;
        bool busy = false;

        void EnableControls()
        {
            bool canUse = !busy && getPack() == "capri-desktop";
            kind.Enabled = canUse;
            subject.Enabled = canUse;
            records.Enabled = canUse;
            if (refresh != null) refresh.Enabled = canUse;
            if (audit != null) audit.Enabled = canUse;
            if (add != null) add.Enabled = canUse &&
                subject.Text.Trim().Length >= 3;
            int index = records.SelectedIndex;
            bool hasSelection = canUse && index >= 0 && index < items.Count;
            if (replace != null) replace.Enabled = hasSelection &&
                subject.Text.Trim().Length >= 3;
            if (share != null) share.Enabled = hasSelection && !items[index].Shared;
            if (revoke != null) revoke.Enabled = hasSelection && items[index].Shared;
            if (delete != null) delete.Enabled = hasSelection;
        }

        void Send(string action, Dictionary<string, object>? extra = null)
        {
            if (busy || requestCapriMemory == null || getPack() != "capri-desktop")
            {
                status.Text = "Capri harus aktif; tunggu sesi lokal idle.";
                return;
            }
            if (action == "audit")
                auditReport.Text = "Memuat pemeriksaan read-only terbaru...";
            var values = new Dictionary<string, object> {
                ["character"] = "capri", ["action"] = action
            };
            if (extra != null)
                foreach (var item in extra) values[item.Key] = item.Value;
            string? ident = requestCapriMemory(values);
            if (ident == null)
            {
                status.Text = "VoiceEngine belum siap atau masih sibuk.";
                return;
            }
            pending = ident;
            busy = true;
            status.Text = "Memeriksa izin melalui proses Python lokal...";
            EnableControls();
        }

        void SelectedAction(string operation)
        {
            int i = records.SelectedIndex;
            if (i < 0 || i >= items.Count) return;
            var record = items[i];
            var selection = new Dictionary<string, object> {
                ["record_id"] = record.Id,
                ["revision"] = record.Revision
            };
            if (operation == "replace")
                selection["subject"] = subject.Text.Trim();
            Send("prepare_" + operation, selection);
        }

        receiveCapriMemory = (id, payload) =>
        {
            if (pending != id || IsDisposed) return;
            pending = null;
            busy = false;
            try
            {
                if (!string.Equals(payload.GetProperty("character").GetString(),
                        "capri", StringComparison.Ordinal))
                    throw new FormatException("Character mismatch");
                if (!payload.GetProperty("ok").GetBoolean())
                {
                    status.Text = payload.GetProperty("message").GetString() ??
                        "Ulasan ditolak oleh Python.";
                    if (auditReport.Text == "Memuat pemeriksaan read-only terbaru...")
                        auditReport.Text = "Audit tidak berhasil. Tidak ada laporan baru.";
                    EnableControls();
                    return;
                }
                var profile = payload.GetProperty("profile");
                string stage = profile.GetProperty("stage").GetString() ?? "";
                if (stage == "list")
                {
                    records.Items.Clear();
                    items.Clear();
                    var listed = profile.GetProperty("items");
                    if (listed.GetArrayLength() > 20)
                        throw new FormatException("Too many Capri records");
                    foreach (var entry in listed.EnumerateArray())
                    {
                        string ident = entry.GetProperty("id").GetString() ?? "";
                        string category = entry.GetProperty("kind").GetString() ?? "";
                        string text = entry.GetProperty("subject").GetString() ?? "";
                        int rev = entry.GetProperty("revision").GetInt32();
                        bool shared = entry.GetProperty("share").GetBoolean();
                        if (ident.Length != 32 || !ident.All(Uri.IsHexDigit) ||
                            category is not ("project" or "preference" or "activity") ||
                            rev < 1 || text.Length < 3 || text.Length > 72)
                            throw new FormatException("Invalid Capri record");
                        items.Add((ident, rev, shared));
                        records.Items.Add(
                            (shared ? "[GROQ IZIN] " : "[LOKAL] ") +
                            category + " · " + text);
                    }
                    status.Text = "Daftar diperbarui. Izin Groq OFF pada memori baru.";
                }
                else if (stage == "audit")
                {
                    if (!profile.GetProperty("read_only").GetBoolean() ||
                        profile.GetProperty("scope").GetString() != "capri_shared_plus_unscoped_counts" ||
                        profile.GetProperty("verification").GetString() !=
                            "source_known_fact_unverified" ||
                        profile.GetProperty("age_review_days").GetInt32() != 90)
                        throw new FormatException("Invalid read-only audit");

                    var names = new Dictionary<string, string>(StringComparer.Ordinal) {
                        ["capri_manual"] = "Manual Capri",
                        ["managed_shared"] = "Library bersama",
                        ["managed_capri"] = "Library Capri",
                        ["legacy_user"] = "Fakta lama pengguna",
                        ["legacy_capri"] = "Fakta lama Capri",
                        ["legacy_unscoped"] = "Memori lama tanpa pemilik",
                    };
                    var seen = new HashSet<string>(StringComparer.Ordinal);
                    var output = new List<string> {
                        "AUDIT LOKAL (READ-ONLY) · Fakta belum diverifikasi",
                        "Usia = waktu sejak perubahan catatan, bukan usia kebenaran faktanya.",
                        ""
                    };
                    foreach (var source in profile.GetProperty("sources").EnumerateArray())
                    {
                        string key = source.GetProperty("source").GetString() ?? "";
                        string state = source.GetProperty("status").GetString() ?? "";
                        if (!names.TryGetValue(key, out var label) || !seen.Add(key) ||
                            state is not ("ok" or "missing_file" or "missing_table"))
                            throw new FormatException("Invalid audit source");
                        int scanned = source.GetProperty("scanned").GetInt32();
                        int recent = source.GetProperty("recent").GetInt32();
                        int old30 = source.GetProperty("older_30d").GetInt32();
                        int old90 = source.GetProperty("older_90d").GetInt32();
                        int unknown = source.GetProperty("unknown").GetInt32();
                        int future = source.GetProperty("future").GetInt32();
                        bool partial = source.GetProperty("truncated").GetBoolean();
                        if (scanned < 0 || scanned > 256 || recent < 0 ||
                            old30 < 0 || old90 < 0 || unknown < 0 || future < 0 ||
                            recent + old30 + old90 + unknown + future != scanned)
                            throw new FormatException("Invalid audit counts");
                        output.Add(
                            label + ": " +
                            (state != "ok" ? "belum tersedia (" + state + ")" :
                             scanned + " diperiksa; <30h: " + recent +
                             "; 30–89h: " + old30 + "; ≥90h: " + old90 +
                             "; tgl?: " + unknown + "; masa depan: " + future +
                             (partial ? " [SEBAGIAN]" : "")));
                    }
                    if (seen.Count != 6)
                        throw new FormatException("Incomplete audit sources");
                    var summary = profile.GetProperty("summary");
                    output.Add("");
                    output.Add("Total diperiksa: " +
                        summary.GetProperty("scanned").GetInt32());
                    output.Add("Teks sama lintas sumber (kelompok): " +
                        summary.GetProperty("cross_source_exact_overlap_groups").GetInt32());
                    output.Add("Preferensi berlawanan yang mungkin: " +
                        summary.GetProperty("possible_preference_oppositions").GetInt32());
                    output.Add("Sumber yang belum tersedia: " +
                        summary.GetProperty("source_gaps").GetInt32());
                    output.Add("Sumber hanya dipindai sebagian: " +
                        summary.GetProperty("truncated_sources").GetInt32());
                    output.Add("");
                    output.Add("Tidak ada perubahan memori, migrasi atau pengiriman ke Groq.");
                    auditReport.Text = string.Join(Environment.NewLine, output);
                    status.Text = "Audit metadata selesai. Laporan ini bukan bukti fakta benar.";
                }
                else if (stage == "review")
                {
                    string token = profile.GetProperty("token").GetString() ?? "";
                    string challenge = profile.GetProperty("challenge").GetString() ?? "";
                    string operation = profile.GetProperty("operation").GetString() ?? "";
                    string previewKind = profile.GetProperty("kind").GetString() ?? "";
                    string previewSubject = profile.GetProperty("subject").GetString() ?? "";
                    if (token.Length != 32 || !token.All(Uri.IsHexDigit) ||
                        operation is not ("add" or "replace" or "share" or "revoke" or "delete") ||
                        challenge.Length < 6 || challenge.Length > 60 ||
                        previewSubject.Length < 3 || previewSubject.Length > 72)
                        throw new FormatException("Invalid approval challenge");
                    // Check the selected Settings PAGE, not the inner
                    // scroll layout's Visible state. The scrollbar/reflow
                    // implementation is not an authorization signal and a
                    // transient inner-layout visibility change must not
                    // silently cancel an otherwise valid user review.
                    if (!Visible || !page.Visible || getPack() != "capri-desktop")
                    {
                        Program.LogDesktopLifecycle("caprimem_review_hidden");
                        status.Text = "Ulasan dibatalkan karena halaman tidak aktif.";
                        Send("cancel", new Dictionary<string, object> { ["token"] = token });
                    }
                    else
                    {
                        status.Text = "Menampilkan dialog konfirmasi Capri Memory...";
                        Program.LogDesktopLifecycle("caprimem_review_modal_open");
                        string beforeCorrection = "";
                        if (operation == "replace")
                        {
                            beforeCorrection = profile.GetProperty(
                                "previous_subject").GetString() ?? "";
                            if (beforeCorrection.Length < 3 ||
                                beforeCorrection.Length > 72 ||
                                beforeCorrection == previewSubject)
                                throw new FormatException("Invalid correction review");
                        }
                        string details =
                            "Jenis: " + previewKind + "\r\n" +
                            (operation == "replace"
                                ? "FAKTA LAMA: " + beforeCorrection + "\r\n" +
                                  "FAKTA BARU: " + previewSubject + "\r\n\r\n" +
                                  "KOREKSI LOKAL: menimpa catatan TERPILIH saja. " +
                                  "Revisi naik dan izin GROQ untuk catatan ini " +
                                  "otomatis DICABUT. Konten yang pernah terkirim " +
                                  "ke Groq tidak dapat ditarik kembali."
                                : "Isi PERSIS: " + previewSubject + "\r\n\r\n" +
                            (operation == "share"
                                ? "IZIN GROQ: konten ini boleh dipakai sebagai konteks cloud " +
                                  "setelah pengaturan global aktif. Groq akan memproses teksnya."
                                : operation == "revoke"
                                    ? "CABUT IZIN: hentikan penggunaan fakta ini dalam konteks cloud berikutnya."
                                    : operation == "delete"
                                        ? "HAPUS: hapus memori lokal dan buat tombstone agar tidak otomatis terulang."
                                        : "SIMPAN LOKAL: simpan fakta yang kamu tulis ke database Capri lokal."));
                        bool explicitlyConfirmed =
                            AskCapriMemoryConfirmation(details);
                        Program.LogDesktopLifecycle(explicitlyConfirmed
                            ? "caprimem_review_modal_confirmed"
                            : "caprimem_review_modal_cancelled");
                        if (explicitlyConfirmed)
                            Send("confirm", new Dictionary<string, object> {
                                ["token"] = token, ["challenge"] = challenge
                            });
                        else
                        {
                            status.Text = "Dialog ditutup tanpa konfirmasi. Memori tidak disimpan.";
                            Send("cancel", new Dictionary<string, object> {
                                ["token"] = token
                            });
                        }
                    }
                }
                else if (stage == "recorded")
                {
                    // Any owner mutation invalidates a previous metadata snapshot.
                    auditReport.Text = "Memori berubah. Jalankan audit ulang untuk laporan terbaru.";
                    status.Text = "Keputusan berhasil disimpan di Python lokal.";
                    Send("list");
                }
                else if (stage == "cancelled")
                    status.Text = "Dibatalkan, tidak ada keputusan baru.";
                else
                    throw new FormatException("Unexpected Capri memory stage");
            }
            catch (Exception ex) when (ex is InvalidOperationException or
                KeyNotFoundException or FormatException or ArgumentException or
                OverflowException)
            {
                status.Text = "Respons memori tidak valid. Muat ulang daftar.";
                records.Items.Clear();
                items.Clear();
            }
            EnableControls();
        };

        refresh = MakeButton("Muat daftar Capri", (_, _) => Send("list"));
        audit = MakeButton("Audit asal & usia memori (hanya baca)", (_, _) =>
            Send("audit"));
        add = MakeButton("Tinjau & simpan lokal", (_, _) => {
            string category = kind.SelectedIndex switch {
                1 => "project", 2 => "activity", _ => "preference"
            };
            Send("prepare_add", new Dictionary<string, object> {
                ["kind"] = category, ["subject"] = subject.Text.Trim()
            });
        });
        replace = MakeButton("Koreksi memori terpilih · tinjau dulu", (_, _) =>
            SelectedAction("replace"));
        share = MakeButton("Minta izin berbagi ke Groq", (_, _) => SelectedAction("share"));
        revoke = MakeButton("Cabut izin berbagi", (_, _) => SelectedAction("revoke"));
        delete = MakeButton("Hapus memori terpilih", (_, _) => SelectedAction("delete"));
        panel.Controls.Add(refresh);
        panel.Controls.Add(audit);
        panel.Controls.Add(TextLine(
            "Audit membaca metadata Capri, memori bersama, serta jumlah " +
            "catatan lama tanpa pemilik yang diketahui. Tidak menampilkan isi, " +
            "mengubah data, atau membagikan apa pun ke Groq.", 75));
        panel.Controls.Add(auditReport);
        panel.Controls.Add(add);
        panel.Controls.Add(replace);
        panel.Controls.Add(share);
        panel.Controls.Add(revoke);
        panel.Controls.Add(delete);
        subject.TextChanged += (_, _) => EnableControls();
        records.SelectedIndexChanged += (_, _) => EnableControls();
        EnableControls();
        return page;
    }

    private bool AskCapriMemoryConfirmation(string details)
    {
        // The human confirms with a deliberate native button click.
        // Python's one-shot token + challenge remain inside the managed IPC
        // confirmation, never as text the user must copy or type.
        using var dialog = new Form {
            Text = "Capri · Konfirmasi Memori Lokal",
            Width = 570, Height = 315,
            StartPosition = FormStartPosition.CenterParent,
            FormBorderStyle = FormBorderStyle.FixedDialog,
            MinimizeBox = false, MaximizeBox = false,
            ShowInTaskbar = false, TopMost = true, BackColor = Background,
            ForeColor = Foreground
        };
        var preview = new TextBox {
            Text = details, ReadOnly = true, Multiline = true,
            ScrollBars = ScrollBars.Vertical, WordWrap = true, TabStop = false,
            Left = 20, Top = 18, Width = 510, Height = 166,
            BackColor = Surface, ForeColor = Foreground
        };
        var note = new Label {
            Text = "Periksa isi di atas. Tidak ada perubahan sebelum kamu mengonfirmasi.",
            Left = 20, Top = 193, Width = 510, Height = 26,
            ForeColor = Foreground
        };
        var approved = new Button {
            Text = "Konfirmasi", Left = 230, Top = 227,
            Width = 140, Height = 34, DialogResult = DialogResult.OK
        };
        var cancel = new Button {
            Text = "Batal", Left = 390, Top = 227,
            Width = 140, Height = 34, DialogResult = DialogResult.Cancel
        };
        // No AcceptButton: an unrelated Enter key cannot submit approval.
        dialog.CancelButton = cancel;
        dialog.Controls.AddRange(new Control[] {
            preview, note, approved, cancel
        });
        bool actuallyShown = false;
        bool explicitlyConfirmedByButton = false;
        approved.Click += (_, _) => explicitlyConfirmedByButton = true;
        dialog.Shown += (_, _) => {
            actuallyShown = true;
            Program.LogDesktopLifecycle("caprimem_review_modal_shown");
            dialog.BringToFront();
            dialog.Activate();
            cancel.Focus(); // Initial Enter/Space fails closed; user clicks Konfirmasi deliberately.
        };
        DialogResult result = dialog.ShowDialog(this);
        // Only a real, visible native button action may pass the short-lived
        // internal challenge back to Python. Batal/X/ESC remains fail closed.
        return actuallyShown && explicitlyConfirmedByButton &&
            result == DialogResult.OK;
    }
}
