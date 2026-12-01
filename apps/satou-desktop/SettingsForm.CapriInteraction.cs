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
        panel.Controls.Add(TextLine("Avatar Interaction // AIE-02A2", 42, true));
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
        panel.Controls.Add(TextLine("GIF tangan, toleransi, teleport penolakan, Possessed Mode, Mischief, Mood, Music dan Task Reaction belum aktif pada batch ini.", 68));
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
