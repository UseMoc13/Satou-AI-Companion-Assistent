using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

// Unowned independent window. Hiding the avatar never hides the dock or
// destroys the backend's main WinForms message loop.
internal sealed class CompanionDock : Form
{
    private DockPreferences state;
    private readonly Action<DockPreferences> changed;
    private readonly Label grip = new() { Text = "⠿", TextAlign = ContentAlignment.MiddleCenter, Cursor = Cursors.SizeAll };
    private readonly Label name = new() { AutoEllipsis = true, TextAlign = ContentAlignment.MiddleLeft };
    private readonly Label signal = new() { Text = "●", TextAlign = ContentAlignment.MiddleCenter };
    private readonly Button menu = new(), summon = new(), collapse = new();
    private readonly ToolTip tips = new();
    private bool moving, allowClose;
    private Point startMouse, startWindow;

    internal CompanionDock(DockPreferences initial, Action settings, Action chat, Action call, Action<DockPreferences> onChanged)
    {
        state = initial;
        changed = onChanged;
        Text = "Satou Desktop Dock";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = true;
        AutoScaleMode = AutoScaleMode.None;
        Font = new Font("Segoe UI", 9f);
        foreach (var b in new[] { menu, summon, collapse })
        {
            b.FlatStyle = FlatStyle.Flat;
            b.FlatAppearance.BorderSize = 0;
            b.UseVisualStyleBackColor = false;
            b.Cursor = Cursors.Hand;
            b.TabStop = true;
        }
        menu.Text = "☰";
        menu.AccessibleName = "Menu: settings; right click chat";
        summon.AccessibleName = "Panggil atau sembunyikan avatar";
        collapse.AccessibleName = "Ciutkan atau tampilkan dock";
        menu.Click += (_, _) => settings();
        menu.MouseUp += (_, e) => { if (e.Button == MouseButtons.Right) chat(); };
        // Keyboard access to chat without needing a right mouse button.
        menu.KeyDown += (_, e) => { if (e.KeyCode == Keys.Apps || (e.Shift && e.KeyCode == Keys.F10)) { e.SuppressKeyPress = true; chat(); } };
        summon.Click += (_, _) => call();
        collapse.Click += (_, _) => ChangeCollapsed();
        tips.SetToolTip(menu, "Klik kiri: Settings · klik kanan: Chat");
        tips.SetToolTip(summon, "Panggil / sembunyikan karakter");
        tips.SetToolTip(grip, "Geser dock");
        Controls.AddRange(new Control[] { grip, name, signal, menu, summon, collapse });
        foreach (var control in new Control[] { grip, name, signal })
        {
            control.MouseDown += (_, e) => { if (e.Button != MouseButtons.Left) return;
                moving = true; startMouse = MousePosition; startWindow = Location; control.Capture = true; };
            control.MouseMove += (_, _) => { if (!moving) return;
                var p = MousePosition; Location = new Point(startWindow.X + p.X - startMouse.X, startWindow.Y + p.Y - startMouse.Y); };
            control.MouseUp += (_, _) => { if (!moving) return;
                moving = false; control.Capture = false; SavePosition(); };
            control.MouseCaptureChanged += (_, _) => { if (moving && !control.Capture) { moving = false; SavePosition(); } };
        }
        Apply(initial);
        FormClosing += (_, e) => { if (!allowClose && e.CloseReason == CloseReason.UserClosing) {
            e.Cancel = true; if (!state.Collapsed) ChangeCollapsed(); } };
        FormClosed += (_, _) => tips.Dispose();
    }

    private int Px(int value) => Math.Max(1, value * DeviceDpi / 96);

    internal void Apply(DockPreferences value)
    {
        state = value;
        TopMost = value.TopMost;
        var palette = value.Theme switch
        {
            "light" => (Color.FromArgb(240, 242, 246), Color.FromArgb(220, 225, 234), Color.FromArgb(37, 44, 57)),
            "violet" => (Color.FromArgb(43, 34, 64), Color.FromArgb(64, 50, 91), Color.FromArgb(237, 222, 255)),
            "glass" => (Color.FromArgb(50, 55, 62), Color.FromArgb(70, 76, 85), Color.FromArgb(242, 244, 248)),
            _ => (Color.FromArgb(24, 27, 33), Color.FromArgb(42, 47, 57), Color.FromArgb(231, 236, 245)),
        };
        BackColor = palette.Item1;
        ForeColor = palette.Item3;
        foreach (var b in new[] { menu, summon, collapse })
        {
            b.BackColor = palette.Item2; b.ForeColor = palette.Item3;
            b.FlatAppearance.MouseOverBackColor = ControlPaint.Light(palette.Item2);
        }
        grip.ForeColor = name.ForeColor = palette.Item3;
        bool show = !value.Collapsed;
        name.Visible = show && value.ShowName;
        signal.Visible = show;
        menu.Visible = summon.Visible = show;
        collapse.Text = show ? "−" : "+";
        tips.SetToolTip(collapse, show ? "Ciutkan dock" : "Buka dock");
        int x = Px(5), gap = Px(4), h = Px(32), y = Px(5);
        void Place(Control ctl, int w) { ctl.Bounds = new Rectangle(x, y, Px(w), h); x += Px(w) + gap; }
        Place(grip, 20);
        if (show)
        {
            Place(signal, 14);
            if (value.ShowName) Place(name, 126);
            Place(menu, 34); Place(summon, 34);
        }
        Place(collapse, 30);
        Size = new Size(x - gap + Px(5), h + y * 2);
        var area = Screen.PrimaryScreen?.WorkingArea ?? new Rectangle(0, 0, 1280, 720);
        var proposed = value.X.HasValue && value.Y.HasValue
            ? new Point(value.X.Value, value.Y.Value)
            : new Point(area.Right - Width - Px(16), area.Bottom - Height - Px(12));
        Location = AvatarPreferences.ClampToScreens(proposed, Size,
            Array.ConvertAll(Screen.AllScreens, screen => screen.WorkingArea));
        Invalidate();
    }

    internal void UpdateStatus(string model, string phase, bool avatarVisible)
    {
        name.Text = model;
        tips.SetToolTip(name, model);
        summon.Text = avatarVisible ? "↥" : "◇";
        signal.ForeColor = phase switch
        {
            "recording" => Color.FromArgb(55, 190, 123),
            "processing" => Color.FromArgb(224, 166, 65),
            "confirming" => Color.FromArgb(204, 126, 190),
            "speaking" => Color.FromArgb(70, 170, 221),
            _ => Color.FromArgb(135, 144, 160),
        };
        tips.SetToolTip(signal, phase);
    }

    private void SavePosition()
    {
        Location = AvatarPreferences.ClampToScreens(Location, Size,
            Array.ConvertAll(Screen.AllScreens, screen => screen.WorkingArea));
        changed(state with { X = Left, Y = Top });
    }

    private void ChangeCollapsed()
    {
        int oldRight = Right;
        var next = state with { Collapsed = !state.Collapsed, X = Left, Y = Top };
        Apply(next);
        Location = new Point(oldRight - Width, Top);
        SavePosition();
    }

    internal void ResetPosition() => changed(state with { X = null, Y = null, Collapsed = false });
    internal void AllowClose() => allowClose = true;
}
