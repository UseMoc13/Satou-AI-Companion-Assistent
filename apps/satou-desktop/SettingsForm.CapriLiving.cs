using System;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    private Panel BuildCapriLiving()
    {
        var page = NewPage("Living Companion");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("CAPRI // LIVING COMPANION", 38, true));
        panel.Controls.Add(TextLine("Capri punya dua inisiatif spontan yang terpisah. Random Expression adalah idle chatter: celetukan pendek, godaan, komentar receh, atau reaksi ringan yang tidak menuntut balasan. Random Conversation lebih jarang dan membuka topik yang bisa kamu lanjutkan. Keduanya hanya berjalan saat Capri idle dan menggunakan audio lokal Supertonic; tidak memakai Groq atau membaca layar.", 116));

        var p = CapriLivingPreferences.Load(projectRoot);
        var start = new CheckBox { Text = "Sapa saat startup", Checked = p.Startup, AutoSize = true, BackColor = Surface, ForeColor = Foreground };
        var talk = new CheckBox { Text = "Random Conversation", Checked = p.Speech, AutoSize = true, BackColor = Surface, ForeColor = Foreground };
        var expression = new CheckBox { Text = "Random Expression / Idle Chatter", Checked = p.Expression, AutoSize = true, BackColor = Surface, ForeColor = Foreground };
        panel.Controls.Add(SettingRow("Startup greeting", "Sekali per proses Capri, minimal 2 detik setelah VoiceEngine siap. Aktivitas prioritas tetap memblokir salam (maksimum 90 detik).", start, 104));
        panel.Controls.Add(SettingRow("Random conversation", "Default ON. Ajakan lebih bermakna, pertanyaan terbuka, dan topik yang dapat dilanjutkan. Tidak sering muncul.", talk, 94));
        panel.Controls.Add(SettingRow("Random expression / idle chatter", "Default ON. Dialog receh dan singkat, misalnya menggoda, mengeluh, komentar spontan, atau candaan kecil; Face/Body dapat memberi reaksi visual singkat. Tidak membuat undangan percakapan.", expression, 100));

        NumericUpDown Number(int min, int max, int value)
        {
            var n = new NumericUpDown {
                Minimum = min, Maximum = max, Increment = 1, Value = value,
                Width = 118, Height = 30, BackColor = Surface, ForeColor = Foreground,
                TextAlign = HorizontalAlignment.Center
            };
            DarkNative(n);
            return n;
        }

        var speechMin = Number(1, 60, p.SpeechMinMinutes);
        var speechMax = Number(1, 180, p.SpeechMaxMinutes);
        var chatterMin = Number(10, 600, p.ExpressionMinSeconds);
        var chatterMax = Number(10, 900, p.ExpressionMaxSeconds);
        panel.Controls.Add(TextLine("RANDOM CONVERSATION · INTERVAL", 32, true));
        panel.Controls.Add(SettingRow("Jeda minimum (menit)", "Default 3 menit. Dihitung ulang setelah aktivitas pengguna atau pause.", speechMin, 82));
        panel.Controls.Add(SettingRow("Jeda maksimum (menit)", "Default 8 menit. Jeda maksimum 180 menit.", speechMax, 82));
        panel.Controls.Add(TextLine("RANDOM EXPRESSION · IDLE CHATTER", 32, true));
        panel.Controls.Add(SettingRow("Jeda minimum (detik)", "Default 30 detik. Celetukan pendek tanpa menuntut jawaban.", chatterMin, 82));
        panel.Controls.Add(SettingRow("Jeda maksimum (detik)", "Default 100 detik. Jeda maksimum 900 detik.", chatterMax, 82));

        var status = TextLine("Simpan untuk menerapkan; preview tidak mengubah izin.", 110);
        panel.Controls.Add(status);
        var pauseMinutes = Number(1, 1440, 5);
        panel.Controls.Add(SettingRow("Jeda inisiatif spontan", "Menghentikan Random Expression dan Random Conversation; chat langsung tetap aktif. Maksimum 24 jam.", pauseMinutes, 88));
        panel.Controls.Add(MakeButton("DIAMKAN CAPRI SEMENTARA", (_, _) =>
        {
            status.Text = aieProbeCommand?.Invoke("living-pause:" + ((int)pauseMinutes.Value * 60).ToString()) ?? "UNAVAILABLE";
        }));
        panel.Controls.Add(MakeButton("IZINKAN CAPRI BERBICARA LAGI", (_, _) =>
        {
            status.Text = aieProbeCommand?.Invoke("living-resume") ?? "UNAVAILABLE";
        }));
        panel.Controls.Add(MakeButton("SIMPAN LIVING COMPANION", (_, _) =>
        {
            var next = new CapriLivingPreferences(start.Checked, talk.Checked, expression.Checked,
                (int)speechMin.Value, (int)speechMax.Value, (int)chatterMin.Value, (int)chatterMax.Value);
            status.Text = !next.Valid ? "INVALID · periksa batas minimum dan maksimum setiap interval"
                : aieProbeCommand?.Invoke("living-save:" + next.Format()) ?? "UNAVAILABLE";
        }));
        panel.Controls.Add(MakeButton("PREVIEW SALAM STARTUP", (_, _) => status.Text = aieProbeCommand?.Invoke("living-preview-start") ?? "UNAVAILABLE"));
        panel.Controls.Add(MakeButton("PREVIEW RANDOM CONVERSATION", (_, _) => status.Text = aieProbeCommand?.Invoke("living-preview-talk") ?? "UNAVAILABLE"));
        panel.Controls.Add(MakeButton("PREVIEW RANDOM IDLE CHATTER", (_, _) => status.Text = aieProbeCommand?.Invoke("living-preview-chatter") ?? "UNAVAILABLE"));
        panel.Controls.Add(MakeButton("PREVIEW VISUAL FACE / BODY", (_, _) => status.Text = aieProbeCommand?.Invoke("living-preview-expression") ?? "UNAVAILABLE"));
        panel.Controls.Add(MakeButton("BACA STATUS & COUNTDOWN", (_, _) => status.Text = aieProbeCommand?.Invoke("living-status") ?? "UNAVAILABLE"));
        panel.Controls.Add(MakeButton("STOP / RESET COUNTDOWN", (_, _) => status.Text = aieProbeCommand?.Invoke("living-stop") ?? "UNAVAILABLE"));
        panel.Controls.Add(TextLine("Jika Random Expression dan Random Conversation jatuh tempo bersamaan, Conversation mendapat prioritas; idle chatter yang tertunda menunggu sampai audio selesai. Audio mengikuti Avatar Control response mode (Silent mematikan suara). Perintah: “Capri, tolong diam 5 menit” atau “Capri, kamu bisa berbicara sekarang”. Pause menghentikan kedua inisiatif tetapi Capri tetap menjawab chat dan perintah langsung. ESC atau STOP membatalkan audio Living. Gesture, PC Control, fullscreen dan Settings memblokir event otomatis baru.", 132));
        return page;
    }
}
