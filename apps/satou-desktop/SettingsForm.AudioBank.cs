using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    private Panel BuildAudioBank()
    {
        var page = NewPage("Audio Bank");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("CAPRI // AUDIO BANK", 40, true));
        panel.Controls.Add(TextLine("Cari cache suara berdasarkan ID, cue, atau kalimat. Pilih kategori ACE/Living atau CIAE. Untuk memperbaiki kalimat, buka editor dialog dari audio terpilih, simpan teks, lalu sintesis ulang dari Voice Dialogue Bank. Semua audio tetap lokal dan memakai VoiceEngine Capri.", 112));
        var status = TextLine("Cari atau muat daftar saat Capri idle.", 78);
        var items = new List<(string Id, string Cue, string Detail, bool Valid, bool Current)>();
        var query = new TextBox { Width = 360, MaxLength = 120, PlaceholderText = "Cari kalimat, cue, atau ID…", BackColor = Surface, ForeColor = Foreground };
        var kind = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 180, BackColor = Surface, ForeColor = Foreground };
        kind.Items.AddRange(new object[] { "Semua kategori", "ACE / Living", "CIAE" });
        kind.SelectedIndex = 0;
        var choice = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 430 };
        DarkNative(query); DarkNative(kind); DarkNative(choice);
        var detail = TextLine("Belum ada pilihan.", 135);
        string? pending = null;
        int offset = 0, total = 0;
        Button? refresh = null, previous = null, next = null, play = null, delete = null, regenerate = null, editDialogue = null;
        bool Selected() => choice.SelectedIndex >= 0 && choice.SelectedIndex < items.Count;
        string SelectedKind() => kind.SelectedIndex switch { 1 => "ace", 2 => "ciae", _ => "all" };
        void UpdateControls()
        {
            bool idle = pending == null;
            choice.Enabled = idle;
            bool selected = Selected();
            detail.Text = selected ? items[choice.SelectedIndex].Detail : "Belum ada pilihan.";
            if (refresh != null) refresh.Enabled = idle;
            if (previous != null) previous.Enabled = idle && offset > 0;
            if (next != null) next.Enabled = idle && offset + 12 < total;
            if (play != null) play.Enabled = idle && selected && items[choice.SelectedIndex].Valid;
            if (delete != null) delete.Enabled = idle && selected;
            if (regenerate != null) regenerate.Enabled = idle && selected && items[choice.SelectedIndex].Current;
            if (editDialogue != null) editDialogue.Enabled = idle && selected &&
                items[choice.SelectedIndex].Id.StartsWith("ace:", StringComparison.Ordinal) &&
                items[choice.SelectedIndex].Current && items[choice.SelectedIndex].Cue.Length > 0;
        }
        void Submit(string action, int requestedOffset = 0)
        {
            if (pending != null || (action != "bank-list" && !Selected())) return;
            var data = new Dictionary<string, object> { ["action"] = action, ["character"] = "capri" };
            if (action == "bank-list")
            {
                data["offset"] = requestedOffset;
                data["query"] = query.Text.Trim();
                data["kind"] = SelectedKind();
            }
            else data["entry"] = items[choice.SelectedIndex].Id;
            pending = requestStudio?.Invoke(data);
            status.Text = pending == null ? "Runtime sibuk atau belum siap. Coba lagi saat idle." : "Memproses…";
            UpdateControls();
        }
        bool Confirm(string message) => MessageBox.Show(this, message, "Capri Audio Bank",
            MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) == DialogResult.Yes;
        receiveAudioBank += (id, payload) =>
        {
            if (id != pending || page.IsDisposed) return;
            pending = null;
            try
            {
                status.Text = payload.GetProperty("message").GetString() ?? "";
                if (payload.GetProperty("ok").GetBoolean() && payload.TryGetProperty("bank", out var bank))
                {
                    items.Clear();
                    choice.Items.Clear();
                    offset = bank.GetProperty("offset").GetInt32();
                    total = bank.GetProperty("total").GetInt32();
                    foreach (var row in bank.GetProperty("entries").EnumerateArray())
                    {
                        string key = row.GetProperty("id").GetString() ?? "";
                        string cue = row.GetProperty("cue").GetString() ?? "";
                        string phrase = row.GetProperty("text").GetString() ?? "";
                        bool current = row.GetProperty("current").GetBoolean();
                        var duration = row.GetProperty("duration_ms");
                        bool valid = duration.ValueKind == JsonValueKind.Number;
                        string bankName = key.StartsWith("ace:", StringComparison.Ordinal) ? "ACE" : "CIAE";
                        string label = current ? (cue.Length > 0 ? cue + " · " : "") + phrase : "Fingerprint lama / tidak dikenal";
                        string detailText = bankName + " · " + label + "\n" +
                            (valid ? duration.GetInt32() + " ms" : "WAV rusak / tidak valid") +
                            " · " + row.GetProperty("bytes").GetInt64() + " bytes\n" + key;
                        items.Add((key, cue, detailText, valid, current));
                        string shortText = phrase.Length > 64 ? phrase[..64] + "…" : phrase;
                        choice.Items.Add(bankName + " · " + (valid ? "" : "[Rusak] ") +
                            (current ? shortText : "Fingerprint lama") + " · " + key.Substring(key.Length - 8));
                    }
                    if (choice.Items.Count > 0) choice.SelectedIndex = 0;
                    status.Text = $"Ditemukan {total} cache · halaman {offset / 12 + 1}.";
                }
                else
                {
                    items.Clear();
                    choice.Items.Clear();
                }
            }
            catch (Exception ex) when (ex is InvalidOperationException or KeyNotFoundException or FormatException or ArgumentException or OverflowException)
            {
                items.Clear();
                choice.Items.Clear();
                status.Text = "Respons Audio Bank tidak valid. Muat daftar lagi.";
            }
            UpdateControls();
        };
        choice.SelectedIndexChanged += (_, _) => UpdateControls();
        refresh = MakeButton("CARI / MUAT DAFTAR", (_, _) => Submit("bank-list", 0));
        previous = MakeButton("HALAMAN SEBELUMNYA", (_, _) => Submit("bank-list", Math.Max(0, offset - 12)));
        next = MakeButton("HALAMAN BERIKUTNYA", (_, _) => Submit("bank-list", offset + 12));
        play = MakeButton("▶ DENGARKAN AUDIO", (_, _) => Submit("bank-play"));
        delete = MakeButton("HAPUS AUDIO TERPILIH", (_, _) =>
        {
            if (Selected() && Confirm("Hapus satu WAV cache? Audio dapat dibuat lagi saat cue digunakan."))
                Submit("bank-delete");
        });
        regenerate = MakeButton("BUAT ULANG AUDIO CACHE", (_, _) =>
        {
            if (Selected() && Confirm("Ganti WAV cache ini dengan sintesis lokal baru?"))
                Submit("bank-regenerate");
        });
        editDialogue = MakeButton("EDIT KALIMAT DIALOG TERPILIH", (_, _) =>
        {
            if (!Selected()) return;
            string cue = items[choice.SelectedIndex].Cue;
            if (cue.Length == 0) return;
            prepareDialogueBankCue?.Invoke(cue);
            selectDialogueBankPage?.Invoke();
        });
        panel.Controls.Add(SettingRow("Cari audio", "Ketik potongan kalimat, nama cue, atau ID cache. Maksimum 120 karakter.", query, 82));
        panel.Controls.Add(SettingRow("Kategori", "ACE mencakup dialog Living dan suara aksi; CIAE mencakup respons aksi PC.", kind, 76));
        panel.Controls.Add(refresh);
        panel.Controls.Add(previous);
        panel.Controls.Add(next);
        panel.Controls.Add(SettingRow("Hasil pencarian", "Pilih satu audio untuk preview atau perbaikan.", choice, 82));
        panel.Controls.Add(detail);
        panel.Controls.Add(play);
        panel.Controls.Add(editDialogue);
        panel.Controls.Add(delete);
        panel.Controls.Add(regenerate);
        panel.Controls.Add(status);
        UpdateControls();
        return page;
    }
}
