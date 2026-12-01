using System;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    private readonly Func<string, string>? aieProbeCommand;

    private Panel BuildCapriInteraction()
    {
        var page = NewPage("Avatar Interaction");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Avatar Interaction // AIE-02B1", 42, true));
        panel.Controls.Add(TextLine("HEAD PAT", 36, true));
        panel.Controls.Add(TextLine("Klik singkat kepala Capri saat idle atau duduk (Modern). Tubuh menyusut lalu pulih cepat; posisi jendela tetap. Tutup Settings sebelum mencoba.", 76));
        var headPatStatus = TextLine("Head Pat OFF", 44);
        var headPatCheck = new CheckBox { Text = "Aktifkan Head Pat", AutoSize = true,
            ForeColor = Foreground, BackColor = Surface, Enabled = aieProbeCommand != null,
            Checked = aieProbeCommand?.Invoke("headpat-status") == "ON" };
        bool syncingHeadPat = false;
        headPatStatus.Text = headPatCheck.Checked ? "Head Pat ON" : "Head Pat OFF";
        headPatCheck.CheckedChanged += (_, _) => {
            if (syncingHeadPat) return;
            string result = aieProbeCommand?.Invoke(headPatCheck.Checked ? "headpat-on" : "headpat-off") ?? "SAVE_FAILED";
            syncingHeadPat = true;
            try { headPatCheck.Checked = aieProbeCommand?.Invoke("headpat-status") == "ON"; }
            finally { syncingHeadPat = false; }
            headPatStatus.Text = result == "SAVE_FAILED"
                ? "Gagal menyimpan preferensi. Periksa izin folder lokal."
                : "Head Pat " + result;
        };
        panel.Controls.Add(headPatCheck);
        panel.Controls.Add(headPatStatus);
        var tuning = CapriHeadPatPreferences.ParseTuning(aieProbeCommand?.Invoke("headpat-tuning") ?? "");
        int[] durations = {160, 220, 280, 400, 560};
        int[] intensities = {5, 10, 15};
        int[] intervals = {200, 300, 500, 800};
        var speed = MakeChoice(new[] {"Very Fast (160 ms)", "Fast (220 ms)", "Normal (280 ms)", "Slow (400 ms)", "Very Slow (560 ms)"}, Array.IndexOf(durations, tuning.DurationMs));
        var intensity = MakeChoice(new[] {"Soft (5%)", "Normal (10%)", "Strong (15%)"}, Array.IndexOf(intensities, tuning.SquashPercent));
        var interval = MakeChoice(new[] {"200 ms", "300 ms", "500 ms", "800 ms"}, Array.IndexOf(intervals, tuning.IntervalMs));
        var hand = new CheckBox { Text = "Tampilkan GIF tangan", Checked = tuning.HandGif,
            AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        panel.Controls.Add(SettingRow("Head Pat Speed", "Durasi satu animasi squash.", speed, 96));
        panel.Controls.Add(SettingRow("Squash Intensity", "Penyusutan vertikal; kaki tetap pada anchor.", intensity, 96));
        panel.Controls.Add(SettingRow("Head Pat Interval", "Interval dihitung dari awal animasi dan minimal sepanjang durasinya.", interval, 96));
        panel.Controls.Add(hand);
        var tuningStatus = TextLine("", 68);
        void RefreshTuningStatus(string prefix = "")
        {
            tuningStatus.Text = prefix + $"Interval efektif: {tuning.EffectiveInterval} ms. " +
                (aieProbeCommand?.Invoke("headpat-gif-status") ?? "GIF tidak tersedia.");
        }
        bool syncingTuning = false;
        void SaveTuning()
        {
            if (syncingTuning || speed.SelectedIndex < 0 || intensity.SelectedIndex < 0 ||
                interval.SelectedIndex < 0) return;
            var next = new CapriHeadPatTuning(durations[speed.SelectedIndex],
                intensities[intensity.SelectedIndex], intervals[interval.SelectedIndex], hand.Checked);
            string result = aieProbeCommand?.Invoke("headpat-tuning:" +
                CapriHeadPatPreferences.FormatTuning(next)) ?? "SAVE_FAILED";
            if (result == "SAVED") { tuning = next; RefreshTuningStatus("Tersimpan. "); return; }
            syncingTuning = true;
            try
            {
                speed.SelectedIndex = Array.IndexOf(durations, tuning.DurationMs);
                intensity.SelectedIndex = Array.IndexOf(intensities, tuning.SquashPercent);
                interval.SelectedIndex = Array.IndexOf(intervals, tuning.IntervalMs);
                hand.Checked = tuning.HandGif;
            }
            finally { syncingTuning = false; }
            RefreshTuningStatus("Gagal menyimpan. ");
        }
        speed.SelectedIndexChanged += (_, _) => SaveTuning();
        intensity.SelectedIndexChanged += (_, _) => SaveTuning();
        interval.SelectedIndexChanged += (_, _) => SaveTuning();
        hand.CheckedChanged += (_, _) => SaveTuning();
        panel.Controls.Add(MakeButton("Muat ulang GIF lokal", (_, _) => {
            aieProbeCommand?.Invoke("headpat-gif-reload");
            RefreshTuningStatus();
        }));
        panel.Controls.Add(tuningStatus);
        RefreshTuningStatus();
        panel.Controls.Add(TextLine("FACE PREVIEW · aset lokal, tidak mengganti sprite tubuh Capri.", 60));
        panel.Controls.Add(TextLine("Jalankan python scripts/aie_face_asset_import.py --install dari root proyek, lalu klik Muat preview. Jika aset belum terpasang, avatar lama tetap digunakan.", 90));

        var choice = MakeChoice(CapriFacePreviewAssets.Presets.Select(p => p.Label).ToArray(), 0);
        panel.Controls.Add(SettingRow("Expression preset", "Mata dan mulut masih berupa layer terpisah; belum kalibrasi anchor.", choice, 96));
        var status = TextLine("Preview belum dimuat.", 44);
        var eyes = new PictureBox { Height = 112, Width = 550, BackColor = Surface, SizeMode = PictureBoxSizeMode.Zoom };
        var mouth = new PictureBox { Height = 112, Width = 550, BackColor = Surface, SizeMode = PictureBoxSizeMode.Zoom };
        void Clear()
        {
            var oldEyes = eyes.Image;
            var oldMouth = mouth.Image;
            eyes.Image = mouth.Image = null;
            oldEyes?.Dispose();
            oldMouth?.Dispose();
        }
        void LoadPreview()
        {
            Clear();
            if (CapriFacePreviewAssets.TryLoad(projectRoot, choice.SelectedIndex, out var e, out var m))
            {
                eyes.Image = e;
                mouth.Image = m;
                status.Text = "Preview OK · dua sprite lokal diverifikasi dan dibaca.";
            }
            else status.Text = "Preview tidak tersedia. Periksa hasil importer dan file lokal.";
        }
        panel.Controls.Add(MakeButton("Muat preview", (_, _) => LoadPreview()));
        panel.Controls.Add(status);
        panel.Controls.Add(TextLine("EYES", 30, true));
        panel.Controls.Add(eyes);
        panel.Controls.Add(TextLine("MOUTH", 30, true));
        panel.Controls.Add(mouth);
        choice.SelectedIndexChanged += (_, _) => {
            if (eyes.Image != null) LoadPreview();
        };
        page.VisibleChanged += (_, _) => {
            if (!page.Visible) { Clear(); status.Text = "Preview belum dimuat."; }
        };
        page.Disposed += (_, _) => Clear();
        panel.Controls.Add(TextLine("Elusan kontinu, toleransi, teleport penolakan, Possessed Mode, Mischief, Mood, Music dan Task Reaction belum aktif pada batch ini.", 68));
        panel.Controls.Add(TextLine("RUNTIME DIAGNOSTIC", 36, true));
        panel.Controls.Add(TextLine("Uji lifecycle sesi ini saja, tanpa animasi, kontrol desktop, atau model. OFF saat Settings ditutup.", 76));
        var probeStatus = TextLine("OFF · diagnostik sesi.", 52);
        var probeEnabled = new CheckBox { Text = "Aktifkan diagnostik sesi", AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        void Command(string action)
        {
            probeStatus.Text = aieProbeCommand?.Invoke(action) ?? "Diagnostik tidak tersedia.";
        }
        probeEnabled.CheckedChanged += (_, _) => Command(probeEnabled.Checked ? "enable" : "disable");
        panel.Controls.Add(probeEnabled);
        panel.Controls.Add(MakeButton("Uji lease visual (10 detik)", (_, _) => Command("start")));
        panel.Controls.Add(MakeButton("Baca status", (_, _) => Command("status")));
        panel.Controls.Add(MakeButton("Batalkan uji", (_, _) => Command("cancel")));
        panel.Controls.Add(probeStatus);
        page.VisibleChanged += (_, _) => {
            if (!page.Visible && !probeEnabled.IsDisposed) { probeEnabled.Checked = false; Command("disable"); }
        };
        page.Disposed += (_, _) => aieProbeCommand?.Invoke("disable");
        return page;
    }
}
