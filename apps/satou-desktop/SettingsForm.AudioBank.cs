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
        panel.Controls.Add(TextLine("Capri Audio Bank // ACE-04A5", 40, true));
        panel.Controls.Add(TextLine("Cache lokal ACE dan CIAE. Daftar diurutkan dari audio terbaru. Filter membantu menemukan dialog aktif, audio baru, dan file bermasalah. Preview menggunakan VoiceEngine yang sama; ESC di terminal menghentikan audio.", 120));
        var status = TextLine("Klik Muat daftar saat Capri idle.", 70);
        var items = new List<(string Id, string Detail, bool Valid, bool Current, string Kind, long ModifiedMs)>();
        var visible = new List<int>();
        var choice = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 430 };
        var filter = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 220 };
        filter.Items.AddRange(new object[] { "Semua audio", "ACE", "CIAE", "Baru dibuat (7 hari)", "Dialog aktif", "Audio bermasalah" });
        filter.SelectedIndex = 0;
        DarkNative(choice);
        DarkNative(filter);
        var detail = TextLine("Belum ada pilihan.", 145);
        string? pending = null;
        int offset = 0, total = 0;
        Button? refresh = null, previous = null, next = null, play = null, delete = null, regenerate = null;
        bool Selected() => choice.SelectedIndex >= 0 && choice.SelectedIndex < visible.Count;
        int SelectedItemIndex() => Selected() ? visible[choice.SelectedIndex] : -1;
        void ApplyFilter()
        {
            int selected = filter.SelectedIndex;
            visible.Clear();
            choice.Items.Clear();
            var nowMs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            for (int i = 0; i < items.Count; i++)
            {
                var item = items[i];
                bool include = selected switch
                {
                    1 => item.Kind == "ACE",
                    2 => item.Kind == "CIAE",
                    3 => item.ModifiedMs > 0 && nowMs - item.ModifiedMs <= 7L * 24 * 60 * 60 * 1000,
                    4 => item.Current,
                    5 => !item.Valid,
                    _ => true
                };
                if (!include) continue;
                visible.Add(i);
                choice.Items.Add(item.Kind + " · " +
                    (item.Valid ? "" : "[Rusak] ") +
                    (item.Current ? item.Detail.Split('\n')[0] : "Fingerprint lama / tidak dikenal") +
                    " · " + item.Id.Substring(item.Id.Length - 8));
            }
            if (choice.Items.Count > 0) choice.SelectedIndex = 0;
            else detail.Text = "Tidak ada audio yang cocok pada halaman ini. Muat halaman lain atau pilih filter Semua audio.";
            UpdateControls();
        }
        void UpdateControls()
        {
            bool idle = pending == null;
            choice.Enabled = idle;
            filter.Enabled = idle;
            int selectedIndex = SelectedItemIndex();
            detail.Text = selectedIndex >= 0 ? items[selectedIndex].Detail :
                (visible.Count == 0 ? "Tidak ada audio yang cocok." : "Belum ada pilihan.");
            if (refresh != null) refresh.Enabled = idle;
            if (previous != null) previous.Enabled = idle && offset > 0;
            if (next != null) next.Enabled = idle && offset + 12 < total;
            if (play != null) play.Enabled = idle && selectedIndex >= 0 && items[selectedIndex].Valid;
            if (delete != null) delete.Enabled = idle && selectedIndex >= 0;
            if (regenerate != null) regenerate.Enabled = idle && selectedIndex >= 0 && items[selectedIndex].Current;
        }
        void Submit(string action, int requestedOffset = 0)
        {
            int selectedIndex = SelectedItemIndex();
            if (pending != null || (action != "bank-list" && selectedIndex < 0)) return;
            var data = new Dictionary<string, object> { ["action"] = action, ["character"] = "capri" };
            if (action == "bank-list") data["offset"] = requestedOffset;
            else data["entry"] = items[selectedIndex].Id;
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
                        long modifiedMs = row.TryGetProperty("modified_ms", out var modified) &&
                            modified.ValueKind == JsonValueKind.Number ? modified.GetInt64() : 0;
                        string date = modifiedMs > 0
                            ? DateTimeOffset.FromUnixTimeMilliseconds(modifiedMs).ToLocalTime().ToString("dd MMM yyyy HH:mm")
                            : "Tanggal tidak tersedia";
                        string label = current ? (cue.Length > 0 ? cue + " · " : "") + phrase : "Fingerprint lama / tidak dikenal";
                        string description = kind + " · " + label + "\n" +
                            (valid ? duration.GetInt32() + " ms" : "WAV rusak / tidak valid") +
                            " · " + row.GetProperty("bytes").GetInt64() + " bytes\n" + date + "\n" + key;
                        items.Add((key, description, valid, current, kind, modifiedMs));
                    }
                    ApplyFilter();
                    status.Text = $"Cache lokal: {total} file · {items.Count} pada halaman terbaru · halaman {offset / 12 + 1}. Filter berlaku pada halaman aktif.";
                }
                else
                {
                    items.Clear();
                    visible.Clear();
                    choice.Items.Clear();
                }
            }
            catch (Exception ex) when (ex is InvalidOperationException or KeyNotFoundException or FormatException or ArgumentException or OverflowException)
            {
                items.Clear();
                visible.Clear();
                choice.Items.Clear();
                status.Text = "Respons Audio Bank tidak valid. Muat daftar lagi.";
            }
            UpdateControls();
        };
        choice.SelectedIndexChanged += (_, _) => UpdateControls();
        filter.SelectedIndexChanged += (_, _) => ApplyFilter();
        refresh = MakeButton("Muat / refresh terbaru", (_, _) => Submit("bank-list", 0));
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
        panel.Controls.Add(SettingRow("Filter audio", "Filter pada 12 audio di halaman aktif.", filter, 76));
        panel.Controls.Add(SettingRow("Daftar audio terbaru", "Urutan terbaru lebih dahulu.", choice, 84));
        panel.Controls.Add(previous);
        panel.Controls.Add(next);
        panel.Controls.Add(detail);
        panel.Controls.Add(play);
        panel.Controls.Add(delete);
        panel.Controls.Add(regenerate);
        panel.Controls.Add(status);
        UpdateControls();
        return page;
    }
}
