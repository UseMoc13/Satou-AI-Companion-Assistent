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
        panel.Controls.Add(TextLine("Capri Audio Bank // ACE-04A4", 40, true));
        panel.Controls.Add(TextLine("Review cache lokal ACE dan CIAE. Preview menggunakan VoiceEngine yang sama. ESC di terminal menghentikan audio. Audio lama dengan fingerprint berbeda mungkin tidak memiliki label; hapus tidak mengubah pengaturan suara atau chat.", 120));
        var status = TextLine("Klik Muat daftar saat Capri idle.", 95);
        var items = new List<(string Id, string Detail, bool Valid, bool Current)>();
        var choice = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 360 };
        DarkNative(choice);
        var detail = TextLine("Belum ada pilihan.", 135);
        string? pending = null;
        int offset = 0, total = 0;
        Button? refresh = null, previous = null, next = null, play = null, delete = null, regenerate = null;
        bool Selected() => choice.SelectedIndex >= 0 && choice.SelectedIndex < items.Count;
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
        }
        void Submit(string action, int requestedOffset = 0)
        {
            if (pending != null || (action != "bank-list" && !Selected())) return;
            var data = new Dictionary<string, object> { ["action"] = action, ["character"] = "capri" };
            if (action == "bank-list") data["offset"] = requestedOffset;
            else data["entry"] = items[choice.SelectedIndex].Id;
            pending = requestStudio?.Invoke(data);
            status.Text = pending == null ? "Runtime sibuk atau belum siap. Coba lagi saat idle." : "Memproses… ESC di terminal untuk stop audio.";
            UpdateControls();
        }
        bool Confirm(string message) => MessageBox.Show(this, message, "Capri Audio Bank",
            MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) == DialogResult.Yes;
        receiveAudioBank = (id, payload) =>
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
                        string kind = key.StartsWith("ace:", StringComparison.Ordinal) ? "ACE" : "CIAE";
                        string label = current ? (cue.Length > 0 ? cue + " · " : "") + phrase : "Fingerprint lama / tidak dikenal";
                        items.Add((key, kind + " · " + label + "\n" +
                            (valid ? duration.GetInt32() + " ms" : "WAV rusak / tidak valid") +
                            " · " + row.GetProperty("bytes").GetInt64() + " bytes\n" + key, valid, current));
                        choice.Items.Add(kind + " · " + (valid ? "" : "[Rusak] ") + label + " · " + key.Substring(key.Length - 8));
                    }
                    if (choice.Items.Count > 0) choice.SelectedIndex = 0;
                    status.Text = $"Cache lokal: {total} file · halaman {offset / 12 + 1}.";
                }
                else
                {
                    // Always require refresh after any operation; no stale destructive selection.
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
        refresh = MakeButton("Muat / refresh daftar", (_, _) => Submit("bank-list", 0));
        previous = MakeButton("Halaman sebelumnya", (_, _) => Submit("bank-list", Math.Max(0, offset - 12)));
        next = MakeButton("Halaman berikutnya", (_, _) => Submit("bank-list", offset + 12));
        play = MakeButton("▶ Dengarkan audio terpilih", (_, _) => Submit("bank-play"));
        delete = MakeButton("Hapus audio terpilih", (_, _) =>
        {
            if (Selected() && Confirm("Hapus satu WAV cache? Audio dibuat kembali saat cue yang sama diperlukan."))
                Submit("bank-delete");
        });
        regenerate = MakeButton("Buat ulang sekarang + dengarkan", (_, _) =>
        {
            if (Selected() && Confirm("Ganti WAV cache ini dengan sintesis lokal baru? Jika gagal, cue akan dibuat lagi saat digunakan."))
                Submit("bank-regenerate");
        });
        panel.Controls.Add(refresh);
        panel.Controls.Add(previous);
        panel.Controls.Add(next);
        panel.Controls.Add(SettingRow("Audio lokal", "Pilih file cache untuk diperiksa.", choice, 84));
        panel.Controls.Add(detail);
        panel.Controls.Add(play);
        panel.Controls.Add(delete);
        panel.Controls.Add(regenerate);
        panel.Controls.Add(status);
        UpdateControls();
        return page;
    }
}
