using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// Capri-only non-activating quick actions. No chat transcript, voice bridge,
// or tool permissions live here; all actions route to existing owners.
internal sealed class CapriHoverBar : Form
{
    private readonly ToolTip hints = new();
    private readonly Font glyphFont = new("Segoe UI Symbol", 12f);
    private readonly Font labelFont = new("Segoe UI", 8f, FontStyle.Bold);
    protected override bool ShowWithoutActivation => true;

    public CapriHoverBar(Action openChat, Action openAllChat, Action microphone)
    {
        Text = "Capri Night City Quick Actions";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        TopMost = true;
        AutoScaleMode = AutoScaleMode.Dpi;
        BackColor = Color.FromArgb(17, 23, 38);
        ClientSize = new Size(190, 47);
        Padding = new Padding(7, 5, 7, 5);
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint |
            ControlStyles.OptimizedDoubleBuffer, true);

        var row = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 3, RowCount = 1,
            BackColor = BackColor, Margin = Padding.Empty, Padding = Padding.Empty
        };
        for (int i = 0; i < 3; i++)
            row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100f / 3f));
        row.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        Controls.Add(row);
        Add(row, 0, "◌", "Chat", openChat, "Buka percakapan");
        Add(row, 1, "☷", "All", openAllChat, "Lihat semua percakapan");
        Add(row, 2, "♫", "Mic", microphone, "Voice menggunakan F9 di terminal");
        Resize += (_, _) => RoundCorners();
        RoundCorners();
    }

    private void Add(TableLayoutPanel row, int column, string glyph,
        string label, Action click, string hint)
    {
        var button = new Button {
            Text = glyph + " " + label,
            Dock = DockStyle.Fill,
            FlatStyle = FlatStyle.Flat,
            BackColor = Color.FromArgb(35, 48, 76),
            ForeColor = Color.FromArgb(197, 218, 255),
            Font = labelFont, Cursor = Cursors.Hand, TabStop = false,
            Margin = new Padding(2, 1, 2, 1),
            AccessibleName = hint,
        };
        button.FlatAppearance.BorderSize = 0;
        button.FlatAppearance.MouseOverBackColor = Color.FromArgb(55, 76, 116);
        button.FlatAppearance.MouseDownBackColor = Color.FromArgb(75, 101, 143);
        button.Click += (_, _) => click();
        hints.SetToolTip(button, hint);
        row.Controls.Add(button, column, 0);
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        using var border = new Pen(Color.FromArgb(91, 126, 192), 1f);
        using var path = MakePath(new Rectangle(0, 0, Width - 1, Height - 1), 18);
        e.Graphics.DrawPath(border, path);
    }

    private static GraphicsPath MakePath(Rectangle rect, int radius)
    {
        var p = new GraphicsPath();
        int d = Math.Min(radius * 2, Math.Min(rect.Width, rect.Height));
        p.AddArc(rect.Left, rect.Top, d, d, 180, 90);
        p.AddArc(rect.Right - d, rect.Top, d, d, 270, 90);
        p.AddArc(rect.Right - d, rect.Bottom - d, d, d, 0, 90);
        p.AddArc(rect.Left, rect.Bottom - d, d, d, 90, 90);
        p.CloseFigure();
        return p;
    }

    private void RoundCorners()
    {
        if (Width < 2 || Height < 2) return;
        using var path = MakePath(new Rectangle(0, 0, Width, Height), 18);
        var previous = Region;
        Region = new Region(path);
        previous?.Dispose();
    }

    public void Follow(Rectangle avatar, Rectangle workingArea)
    {
        var next = CapriChatPlacement.Hover(avatar, Size, workingArea);
        if (Location != next) Location = next;
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) { hints.Dispose(); glyphFont.Dispose(); labelFont.Dispose(); }
        base.Dispose(disposing);
    }
}
