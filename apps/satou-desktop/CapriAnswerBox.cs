using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// Read-only presentation of the same turn kept by ChatPanel. No independent
// chat log, tool permission state, transport, or capture of keyboard focus.
internal sealed class CapriAnswerBox : Form
{
    private readonly DockVisualStyle theme;
    private readonly Label header;
    private readonly TextBox answer;
    private readonly System.Windows.Forms.Timer expiry = new() { Interval = 400 };
    private readonly Action openHistory;
    private long finalAt = -1;
    private bool final;
    private int hideSeconds;
    protected override bool ShowWithoutActivation => true;

    internal CapriAnswerBox(string dockTheme, int answerHideSeconds,
        Action showAllChat)
    {
        hideSeconds = answerHideSeconds;
        openHistory = showAllChat;
        theme = DockVisualStyle.ForTheme(
            dockTheme is "capricorn" or "cyberchip" ? dockTheme : "capricorn");
        Text = "Capri Answer";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        TopMost = true;
        BackColor = theme.ShellBase;
        ForeColor = theme.Text;
        ClientSize = new Size(278, 214);
        Padding = new Padding(13, 10, 13, 14);
        AutoScaleMode = AutoScaleMode.Dpi;
        SetStyle(ControlStyles.AllPaintingInWmPaint |
            ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint |
            ControlStyles.ResizeRedraw, true);

        var layout = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 2,
            BackColor = theme.ShellBase, Padding = Padding.Empty,
            Margin = Padding.Empty
        };
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 28));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 28));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        Controls.Add(layout);

        header = new Label {
            Text = "CAPRI  //  REPLY", Dock = DockStyle.Fill,
            TextAlign = ContentAlignment.MiddleLeft,
            Font = new Font("Segoe UI", 8f, FontStyle.Bold),
            ForeColor = theme.RailPrimary,
            BackColor = theme.ShellBase
        };
        layout.Controls.Add(header, 0, 0);
        var history = new Button {
            Text = "≡", Dock = DockStyle.Fill,
            Font = new Font("Segoe UI Symbol", 11f, FontStyle.Bold),
            FlatStyle = FlatStyle.Flat, TabStop = false,
            BackColor = theme.ButtonFill, ForeColor = theme.Text,
            Cursor = Cursors.Hand, AccessibleName = "Buka semua chat",
            Margin = new Padding(2, 1, 2, 1)
        };
        history.FlatAppearance.BorderSize = 0;
        history.FlatAppearance.MouseOverBackColor = theme.ButtonHover;
        history.Click += (_, _) => openHistory();
        layout.Controls.Add(history, 1, 0);

        answer = new TextBox {
            Dock = DockStyle.Fill, Multiline = true, ReadOnly = true,
            BorderStyle = BorderStyle.None, TabStop = false,
            ScrollBars = ScrollBars.Vertical,
            Font = new Font("Segoe UI", 9.5f),
            ForeColor = theme.Text, BackColor = theme.ShellBase,
            Text = "", AccessibleName = "Jawaban terbaru Capri",
            Margin = new Padding(2, 5, 2, 0)
        };
        layout.SetColumnSpan(answer, 2);
        layout.Controls.Add(answer, 0, 1);
        expiry.Tick += (_, _) => {
            if (!Visible || !final || finalAt < 0 || hideSeconds == 0) return;
            if (Bounds.Contains(Control.MousePosition)) return;
            if (Environment.TickCount64 - finalAt >= hideSeconds * 1000L) Hide();
        };
        expiry.Start();
        Resize += (_, _) => Round();
        Round();
    }

    internal void ApplyAnswer(string text, bool completed, bool isError,
        int autoHideSeconds)
    {
        hideSeconds = Math.Clamp(autoHideSeconds, 0, 300);
        // Keep text selected and manually scrollable; display no HTML/scripts.
        var displayed = text.Length > 5000 ? text[..5000] : text;
        if (answer.Text != displayed)
        {
            answer.Text = displayed;
            answer.SelectionStart = 0;
            answer.SelectionLength = 0;
            answer.ScrollToCaret();
        }
        header.Text = isError ? "CAPRI  //  NOTICE" :
            completed ? "CAPRI  //  REPLY" : "CAPRI  //  TYPING";
        if (!completed)
        {
            final = false;
            finalAt = -1;
        }
        else if (!final)
        {
            final = true;
            finalAt = Environment.TickCount64;
        }
    }

    internal void Follow(Rectangle visibleSprite, Rectangle workArea)
    {
        Point target = CapriChatPlacement.Answer(visibleSprite, Size, workArea);
        if (Location != target) Location = target;
    }

    internal void ShowAnswerNear(Rectangle visibleSprite, Rectangle workArea, Form owner)
    {
        Follow(visibleSprite, workArea);
        if (!Visible) Show(owner);
    }

    private static GraphicsPath Shape(Rectangle r, int corner)
    {
        var path = new GraphicsPath();
        path.AddPolygon(new[] {
            new Point(r.Left + corner, r.Top),
            new Point(r.Right - corner, r.Top),
            new Point(r.Right, r.Top + corner),
            new Point(r.Right, r.Bottom - corner),
            new Point(r.Right - corner, r.Bottom),
            new Point(r.Left + corner, r.Bottom),
            new Point(r.Left, r.Bottom - corner),
            new Point(r.Left, r.Top + corner)
        });
        return path;
    }

    private void Round()
    {
        if (Width <= 2 || Height <= 2) return;
        using var shape = Shape(new Rectangle(0, 0, Width, Height), 11);
        var old = Region;
        Region = new Region(shape);
        old?.Dispose();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        using var outline = new Pen(theme.Border, 1f);
        using var rail = new Pen(theme.RailPrimary, 2f);
        using var shape = Shape(new Rectangle(0, 0, Width - 1, Height - 1), 11);
        e.Graphics.DrawPath(outline, shape);
        e.Graphics.DrawLine(rail, 14, 4, Width - 15, 4);
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            expiry.Stop();
            expiry.Dispose();
            answer.Font.Dispose();
            header.Font.Dispose();
        }
        base.Dispose(disposing);
    }
}
