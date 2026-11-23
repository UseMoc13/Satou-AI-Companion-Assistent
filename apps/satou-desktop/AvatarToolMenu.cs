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

    internal sealed class SlashButton : Button
    {
        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            float height = Math.Min(14f * DeviceDpi / 96f, ClientSize.Height * 0.54f);
            float centerX = ClientSize.Width / 2f;
            float centerY = ClientSize.Height / 2f;
            e.Graphics.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
            using var ink = new Pen(Enabled ? Color.FromArgb(239, 243, 253) :
                Color.FromArgb(156, 167, 194), 2.2f * DeviceDpi / 96f);
            e.Graphics.DrawLine(ink, centerX - height / 4, centerY + height / 2,
                centerX + height / 4, centerY - height / 2);
        }
    }
}
