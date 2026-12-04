using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// G24.5: display-only, locally owned, click-through label. It never hooks
// input, activates a window, changes the cursor or grants gesture consent.
internal sealed class CapriGestureCursorFeedback : Form
{
    private const int WmMouseActivate = 0x21;
    private const int MaNoActivate = 3;
    private const int WsExTransparent = 0x20;
    private const int WsExToolWindow = 0x80;
    private const int WsExNoActivate = 0x08000000;
    private readonly System.Windows.Forms.Timer pulse;
    private string displayText;
    private readonly CapriGesturePreferences labels;
    private readonly string placement;
    private readonly Color accent;
    private readonly Color panel;
    private readonly Color textColor;
    private long visibleUntil;
    private long ratePriorityUntil;
    private bool disposed;

    internal CapriGestureCursorFeedback(CapriGesturePreferences preferences)
    {
        if (preferences is null || !preferences.Valid)
            throw new ArgumentException("Invalid local display settings.", nameof(preferences));
        labels = preferences;
        displayText = preferences.CursorFeedbackText;
        placement = preferences.CursorFeedbackPosition;
        string theme = preferences.CursorFeedbackFontTheme;
        accent = theme == "modern_black"
            ? Color.FromArgb(198, 207, 218) : theme == "terminal"
            ? Color.FromArgb(60, 229, 203) : Color.FromArgb(245, 78, 158);
        panel = theme == "modern_black"
            ? Color.FromArgb(25, 27, 32) : Color.FromArgb(29, 14, 32);
        textColor = Color.FromArgb(245, 241, 247);
        string family = theme switch {
            "modern_black" => "Segoe UI",
            "terminal" => "Consolas",
            "classic" => "Tahoma",
            _ => "Bahnschrift"
        };
        Font = new Font(family, 10.0f, FontStyle.Bold, GraphicsUnit.Point);
        Text = "Capri Gesture State Hint";
        FormBorderStyle = FormBorderStyle.None;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.Manual;
        TopMost = true;
        // WinForms implements Opacity with a layered HWND; combined with
        // WS_EX_TRANSPARENT this makes the entire visual cue hit-test inert.
        Opacity = 0.94;
        BackColor = panel;
        ForeColor = textColor;
        DoubleBuffered = true;
        Padding = Padding.Empty;
        AutoScaleMode = AutoScaleMode.None;
        Size = new Size(
            Math.Clamp(TextRenderer.MeasureText(displayText, Font).Width + 25,
                       80, 320), 33);
        pulse = new System.Windows.Forms.Timer { Interval = 60 };
        pulse.Tick += (_, _) => OnPulse();
    }

    protected override bool ShowWithoutActivation => true;
    protected override CreateParams CreateParams
    {
        get {
            CreateParams cp = base.CreateParams;
            cp.ExStyle |= WsExTransparent | WsExToolWindow | WsExNoActivate;
            return cp;
        }
    }
    protected override void WndProc(ref Message m)
    {
        if (m.Msg == WmMouseActivate) {
            m.Result = (IntPtr)MaNoActivate;
            return;
        }
        base.WndProc(ref m);
    }

    // UI-only preview. The caller must be a real local Settings click.
    // No simulated rate event enters the gesture gate or rate counters.
    internal static bool ShowVisualTest(
        CapriGesturePreferences preferences, string state = "cooldown")
    {
        if (preferences is null || !preferences.Valid ||
            !preferences.CursorFeedbackEnabled ||
            TextForState(preferences, state) is null)
            return false;
        try {
            var hint = new CapriGestureCursorFeedback(preferences);
            _ = hint.Handle;  // constructed on the WinForms UI thread
            hint.NotifyState(state);
            var cleanup = new System.Windows.Forms.Timer { Interval = 2300 };
            cleanup.Tick += (_, _) => {
                cleanup.Stop();
                cleanup.Dispose();
                if (!hint.IsDisposed) hint.Dispose();
            };
            cleanup.Start();
            return true;
        }
        catch (Exception) {
            // Nonessential preview never changes camera or input consent.
            return false;
        }
    }

    // Exact fixed vocabulary only. Never paint raw untrusted stdout.
    // CLEAR hides a stale waiting label as soon as an action/move resumes.
    internal static string? TextForState(
        CapriGesturePreferences preferences, string state) => state switch {
            "rearm" => preferences.CursorFeedbackRearmText,
            "hold" => preferences.CursorFeedbackHoldText,
            "cooldown" => preferences.CursorFeedbackText,
            "rate" => preferences.CursorFeedbackRateText,
            "handoff" => preferences.CursorFeedbackHandoffText,
            _ => null
        };

    internal void NotifyRateLimit() => NotifyState("rate");

    internal void NotifyState(string state)
    {
        if (disposed || IsDisposed || !IsHandleCreated ||
            (state != "clear" && TextForState(labels, state) is null))
            return;
        try {
            BeginInvoke(new Action(() => {
                if (disposed || IsDisposed) return;
                long now = Environment.TickCount64;
                if (state == "clear") {
                    // Keep a genuine rate denial visible briefly, even if
                    // the next frame returns 'rearm'.
                    if (now >= ratePriorityUntil) {
                        pulse.Stop();
                        visibleUntil = 0;
                        Hide();
                    }
                    return;
                }
                if (state != "rate" && now < ratePriorityUntil)
                    return;
                string next = TextForState(labels, state)!;
                if (!string.Equals(displayText, next, StringComparison.Ordinal)) {
                    displayText = next;
                    Size = new Size(Math.Clamp(
                        TextRenderer.MeasureText(displayText, Font).Width + 25,
                        80, 320), 33);
                    Invalidate();
                }
                visibleUntil = now + (state == "rate" ? 1800 : 1100);
                ratePriorityUntil = state == "rate" ? visibleUntil : 0;
                OnPulse();
                if (!pulse.Enabled) pulse.Start();
            }));
        }
        catch (InvalidOperationException) { /* GUI shutting down */ }
    }

    internal void RequestHide()
    {
        if (disposed || IsDisposed || !IsHandleCreated) return;
        try {
            BeginInvoke(new Action(() => {
                if (disposed || IsDisposed) return;
                pulse.Stop();
                visibleUntil = 0;
                ratePriorityUntil = 0;
                Hide();
            }));
        }
        catch (InvalidOperationException) { }
    }

    internal void RequestDispose()
    {
        if (disposed || IsDisposed || !IsHandleCreated) return;
        try {
            BeginInvoke(new Action(() => {
                if (disposed || IsDisposed) return;
                pulse.Stop();
                Hide();
                Dispose();
            }));
        }
        catch (InvalidOperationException) { }
    }

    private void OnPulse()
    {
        if (Environment.TickCount64 >= visibleUntil)
        {
            pulse.Stop();
            Hide();
            return;
        }
        // Screen.FromPoint accounts for secondary monitors and negative XY.
        Point cursor = Cursor.Position; // read only, no Cursor.Position SET
        Rectangle work = Screen.FromPoint(cursor).WorkingArea;
        Location = ChoosePosition(cursor, Size, work, placement);
        if (!Visible) Show();
    }

    // Pure function used by the headless avatar smoke regression.
    // Prefer above; switch side when the label would cross monitor bounds.
    internal static Point ChoosePosition(Point cursor, Size label,
                                         Rectangle work, string preference)
    {
        string[] order = preference switch {
            "bottom" => new[] { "bottom", "top", "right", "left" },
            "left" => new[] { "left", "right", "top", "bottom" },
            "right" => new[] { "right", "left", "top", "bottom" },
            _ => new[] { "top", "bottom", "right", "left" }
        };
        foreach (string direction in order)
        {
            int x = direction switch {
                "left" => cursor.X - label.Width - 16,
                "right" => cursor.X + 20,
                _ => cursor.X - label.Width / 2
            };
            int y = direction switch {
                "top" => cursor.Y - label.Height - 20,
                "bottom" => cursor.Y + 24,
                _ => cursor.Y - label.Height / 2
            };
            if (x >= work.Left + 3 && y >= work.Top + 3 &&
                x + label.Width <= work.Right - 3 &&
                y + label.Height <= work.Bottom - 3)
                return new Point(x, y);
        }
        return new Point(
            Math.Clamp(cursor.X + 16, work.Left,
                       Math.Max(work.Left, work.Right - label.Width)),
            Math.Clamp(cursor.Y + 20, work.Top,
                       Math.Max(work.Top, work.Bottom - label.Height)));
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        using var edge = new Pen(accent, 1.5f);
        using var backing = new SolidBrush(panel);
        using var path = new GraphicsPath();
        var rect = new Rectangle(1, 1, Width - 3, Height - 3);
        const int cut = 7;
        path.AddPolygon(new[] {
            new Point(rect.Left + cut, rect.Top),
            new Point(rect.Right - cut, rect.Top),
            new Point(rect.Right, rect.Top + cut),
            new Point(rect.Right, rect.Bottom - cut),
            new Point(rect.Right - cut, rect.Bottom),
            new Point(rect.Left + cut, rect.Bottom),
            new Point(rect.Left, rect.Bottom - cut),
            new Point(rect.Left, rect.Top + cut)
        });
        e.Graphics.FillPath(backing, path);
        e.Graphics.DrawPath(edge, path);
        TextRenderer.DrawText(e.Graphics, displayText, Font,
            new Rectangle(8, 2, Width - 16, Height - 5),
            textColor, TextFormatFlags.HorizontalCenter |
            TextFormatFlags.VerticalCenter | TextFormatFlags.SingleLine |
            TextFormatFlags.NoPrefix);
    }

    protected override void Dispose(bool disposing)
    {
        disposed = true;
        if (disposing) pulse.Dispose();
        base.Dispose(disposing);
    }
}
