using System.Collections.Generic;
using System.Drawing;
using System.Text;
using System.Text.Json;
using System.Windows.Forms;

namespace Satou.Desktop;

internal static class WorkspacePreview
{
    private static string Label(string key) => key switch {
        "title" => "Judul", "start_utc" => "Mulai", "end_utc" => "Selesai",
        "trigger_utc" => "Waktu pengingat", "status" => "Status", _ => "Isi"
    };

    internal static Dictionary<string, string>? Edit(IWin32Window owner, string category,
                                                     bool creating, string? title)
    {
        var keys = new List<string> { "title" };
        if (category == "calendar") keys.AddRange(new[] { "start_utc", "end_utc" });
        if (category == "reminders") keys.Add("trigger_utc");
        var body = category switch { "notes" => "body", "reminders" => "message",
                                     _ => "description" };
        keys.Add(body);
        using var form = Dialog(creating ? "Tambah item" : "Edit " + title, 415);
        var layout = new FlowLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(12),
            FlowDirection = FlowDirection.TopDown, WrapContents = false, AutoScroll = true };
        form.Controls.Add(layout);
        var hint = creating ? "Waktu item baru menggunakan WIB." :
            "Kolom kosong dipertahankan. Centang Ubah isi untuk mengganti atau mengosongkan isi.";
        layout.Controls.Add(new Label { Text = hint, MaximumSize = new Size(385, 0), AutoSize = true });
        var inputs = new Dictionary<string, TextBox>();
        var replaceBody = new CheckBox { Text = "Ubah isi", AutoSize = true };
        foreach (string key in keys)
        {
            if (key == body && !creating) layout.Controls.Add(replaceBody);
            string format = key.EndsWith("_utc") ? " (yyyy-MM-dd HH:mm)" : "";
            layout.Controls.Add(new Label { Text = Label(key) + format, AutoSize = true });
            var input = new TextBox { Width = 380, MaxLength = key == body ? 3000 : 120 };
            if (key == body)
            {
                input.Multiline = true;
                input.Height = 65;
                input.ScrollBars = ScrollBars.Vertical;
                input.Enabled = creating;
                replaceBody.CheckedChanged += (_, _) => input.Enabled = replaceBody.Checked;
            }
            inputs[key] = input;
            layout.Controls.Add(input);
        }
        var review = new Button { Text = "Pratinjau", AutoSize = true, DialogResult = DialogResult.OK };
        layout.Controls.Add(review);
        form.AcceptButton = review;
        if (form.ShowDialog(owner) != DialogResult.OK) return null;
        var fields = new Dictionary<string, string>();
        foreach (var pair in inputs)
            if (creating || (pair.Key == body ? replaceBody.Checked : pair.Value.TextLength > 0))
                fields[pair.Key] = pair.Value.Text;
        return fields.Count > 0 ? fields : null;
    }

    internal static bool Review(IWin32Window owner, JsonElement data)
    {
        var action = data.GetProperty("action").GetString() switch {
            "create" => "Tambah", "update" => "Edit", "delete" => "Hapus",
            "complete" => "Selesaikan", "snooze" => "Tunda", _ => "Abaikan"
        };
        var text = new StringBuilder().Append(action).Append(" item ")
            .Append(data.GetProperty("category").GetString()).AppendLine()
            .AppendLine(data.GetProperty("title").GetString());
        if (data.GetProperty("after") is { ValueKind: JsonValueKind.Object } fields)
            foreach (var field in fields.EnumerateObject())
                text.AppendLine().AppendLine(Label(field.Name)).AppendLine(field.Value.ToString());
        if (data.GetProperty("conflicts").GetInt32() is var count && count > 0)
            text.AppendLine().AppendLine($"Bentrok dengan {count} jadwal.");
        if (data.GetProperty("snooze_until") is { ValueKind: JsonValueKind.String } snooze)
            text.AppendLine().AppendLine("Tunda sampai " + snooze.GetString());

        using var form = Dialog("Konfirmasi perubahan lokal", 300);
        var buttons = new FlowLayoutPanel { Dock = DockStyle.Bottom, Height = 40,
                                            FlowDirection = FlowDirection.RightToLeft };
        var cancel = new Button { Text = "Batal", DialogResult = DialogResult.Cancel };
        var confirm = new Button { Text = "Setujui", DialogResult = DialogResult.OK };
        buttons.Controls.Add(cancel);
        buttons.Controls.Add(confirm);
        form.Controls.Add(new TextBox { Dock = DockStyle.Fill, ReadOnly = true, Multiline = true,
            ScrollBars = ScrollBars.Vertical, Text = text.ToString() });
        form.Controls.Add(buttons);
        form.CancelButton = cancel;
        form.ActiveControl = cancel;
        return form.ShowDialog(owner) == DialogResult.OK;
    }

    private static Form Dialog(string title, int height) => new() {
        Text = title, StartPosition = FormStartPosition.CenterParent,
        FormBorderStyle = FormBorderStyle.FixedDialog, ClientSize = new Size(420, height),
        MinimizeBox = false, MaximizeBox = false, ShowInTaskbar = false
    };
}
