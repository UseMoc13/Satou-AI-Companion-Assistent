using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
using System.Text.Json;
using System.Windows.Forms;

namespace Satou.Desktop;

internal static class AvatarToolMenu
{
    internal sealed record Entry(string Id, string Description, bool NeedsPath);

    internal static IReadOnlyList<Entry> ReadCatalog(string json)
    {
        if (json.Length is 0 or > 16000) return Array.Empty<Entry>();
        var entries = new List<Entry>();
        try
        {
            using var document = JsonDocument.Parse(json);
            if (document.RootElement.ValueKind != JsonValueKind.Array) return entries;
            foreach (var item in document.RootElement.EnumerateArray())
            {
                if (item.ValueKind != JsonValueKind.Object ||
                    !item.TryGetProperty("tool_id", out var id) || id.ValueKind != JsonValueKind.String ||
                    !item.TryGetProperty("description", out var description) || description.ValueKind != JsonValueKind.String ||
                    !item.TryGetProperty("permission_tier", out var tier) || tier.ValueKind != JsonValueKind.String ||
                    tier.GetString() != "local_read" ||
                    !item.TryGetProperty("parameter_schema", out var schema) || schema.ValueKind != JsonValueKind.Object ||
                    !schema.TryGetProperty("required", out var required) || required.ValueKind != JsonValueKind.Array)
                    continue;
                bool needsPath = required.GetArrayLength() == 1 && required[0].ValueKind == JsonValueKind.String &&
                    required[0].GetString() == "path";
                if (required.GetArrayLength() != 0 && !needsPath) continue;
                var name = id.GetString()!;
                var summary = description.GetString()!;
                if (name.Length is 0 or > 60 || summary.Length is 0 or > 160 ||
                    name.Any(char.IsControl) || summary.Any(char.IsControl)) continue;
                entries.Add(new Entry(name, summary, needsPath));
            }
        }
        catch (JsonException) { return Array.Empty<Entry>(); }
        return entries;
    }

    internal sealed class Row : ToolStripMenuItem
    {
        private readonly string description;

        internal Row(string title, string description, int width, int height)
        {
            Text = title;
            this.description = description;
            AccessibleName = title;
            AccessibleDescription = description;
            ToolTipText = description;
            AutoSize = false;
            Size = new Size(width, height);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var background = Selected ? Color.FromArgb(62, 75, 106) : Color.FromArgb(32, 36, 46);
            var title = Enabled ? Color.FromArgb(239, 243, 253) : Color.FromArgb(155, 164, 181);
            var hint = Color.FromArgb(172, 184, 206);
            using var fill = new SolidBrush(background);
            using var heading = new Font(Font, FontStyle.Bold);
            e.Graphics.FillRectangle(fill, new Rectangle(2, 1, Width - 4, Height - 2));
            var flags = TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis |
                TextFormatFlags.SingleLine | TextFormatFlags.NoPrefix;
            TextRenderer.DrawText(e.Graphics, Text, heading, new Rectangle(12, 2, Width - 24, Height / 2), title, flags);
            TextRenderer.DrawText(e.Graphics, description, Font,
                new Rectangle(12, Height / 2, Width - 24, Height / 2 - 1), hint, flags);
        }
    }

    internal static string? PromptPath(IWin32Window owner)
    {
        using var dialog = new Form {
            Text = "Baca berkas workspace", ClientSize = new Size(400, 125),
            AutoScaleMode = AutoScaleMode.Dpi, StartPosition = FormStartPosition.CenterParent,
            FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false,
            ShowInTaskbar = false, Padding = new Padding(12),
            BackColor = Color.FromArgb(32, 36, 46), ForeColor = Color.FromArgb(239, 243, 253),
        };
        var layout = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 3 };
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.Controls.Add(new Label { Text = "Path relatif di dalam workspace", AutoSize = true });
        var path = new TextBox {
            Dock = DockStyle.Fill, MaxLength = 300, AccessibleName = "Path relatif",
            BackColor = Color.FromArgb(45, 51, 66), ForeColor = dialog.ForeColor,
        };
        layout.Controls.Add(path);
        var buttons = new FlowLayoutPanel { FlowDirection = FlowDirection.RightToLeft, Dock = DockStyle.Top, AutoSize = true };
        var next = new Button { Text = "Lanjut", AutoSize = true, DialogResult = DialogResult.OK, Enabled = false };
        var cancel = new Button { Text = "Batal", AutoSize = true, DialogResult = DialogResult.Cancel };
        path.TextChanged += (_, _) => next.Enabled = !string.IsNullOrWhiteSpace(path.Text);
        buttons.Controls.Add(next);
        buttons.Controls.Add(cancel);
        layout.Controls.Add(buttons);
        dialog.Controls.Add(layout);
        dialog.AcceptButton = next;
        dialog.CancelButton = cancel;
        return dialog.ShowDialog(owner) == DialogResult.OK ? path.Text.Trim() : null;
    }
}
