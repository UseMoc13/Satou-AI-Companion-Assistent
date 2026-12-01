using System;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    private Panel BuildCapriInteraction()
    {
        var page = NewPage("Avatar Interaction");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Avatar Interaction // AIE-01B1", 42, true));
        panel.Controls.Add(TextLine("Preview aset wajah lokal. Belum mengaktifkan interaksi otomatis atau mengganti sprite tubuh Capri.", 76));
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
        panel.Controls.Add(TextLine("Head Pat, Possessed Mode, Mischief, Mood, Music dan Task Reaction belum aktif pada batch ini.", 68));
        return page;
    }
}
