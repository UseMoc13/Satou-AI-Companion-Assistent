using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// Independent window; the avatar remains the lifetime owner of the app.
// Layout is scaled with DPI and user preferences. Only paint on actual changes.
internal sealed class CompanionDock : Form
{
    private DockPreferences state;
    private readonly Action<DockPreferences> changed;
    private readonly Label grip = new() { Text = "⠿", TextAlign = ContentAlignment.MiddleCenter, Cursor = Cursors.SizeAll };
    private readonly Label name = new() { AutoEllipsis = true, TextAlign = ContentAlignment.MiddleLeft };
    private readonly Label signal = new() { Text = "●", TextAlign = ContentAlignment.MiddleCenter };
    private readonly DockButton menu = new("menu"), summon = new("summon"), collapse = new("collapse");
    private readonly ToolTip tips = new();
    private bool moving, allowClose, layingOut;
    private Point startMouse, startWindow;
    private Font? scaledFont;
    private double fitFactor = 1;
    private Color panelColor, controlColor, ink, accent, rail;
    private Color phaseColor = Color.FromArgb(135,144,160);
    private bool chip => state.Theme is "capricorn" or "cyberchip";

    internal CompanionDock(DockPreferences initial, Action settings, Action chat, Action call, Action<DockPreferences> onChanged)
    {
        state = initial;
        changed = onChanged;
        Text = "Satou Desktop Dock";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = true;
        AutoScaleMode = AutoScaleMode.None;
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer |
                 ControlStyles.UserPaint | ControlStyles.ResizeRedraw, true);
        menu.AccessibleName = "Menu: settings; right click chat";
        summon.AccessibleName = "Panggil atau sembunyikan avatar";
        collapse.AccessibleName = "Ciutkan atau tampilkan dock";
        menu.Click += (_, _) => settings();
        menu.MouseUp += (_, e) => { if (e.Button == MouseButtons.Right) chat(); };
        menu.KeyDown += (_, e) => { if (e.KeyCode == Keys.Apps || (e.Shift && e.KeyCode == Keys.F10)) { e.SuppressKeyPress = true; chat(); } };
        summon.Click += (_, _) => call();
        collapse.Click += (_, _) => ChangeCollapsed();
        tips.SetToolTip(menu, "Klik kiri: Settings · klik kanan: Chat");
        tips.SetToolTip(summon, "Panggil / sembunyikan karakter");
        tips.SetToolTip(grip, "Geser dock");
        Controls.AddRange(new Control[] { grip, name, signal, menu, summon, collapse });
        foreach (var control in new Control[] { grip, name, signal, this })
        {
            control.MouseDown += (_, e) => {
                if (e.Button != MouseButtons.Left || state.LockPosition) return;
                moving = true; startMouse = MousePosition; startWindow = Location; control.Capture = true;
            };
            control.MouseMove += (_, _) => {
                if (!moving) return;
                var p = MousePosition;
                Location = new Point(startWindow.X + p.X - startMouse.X, startWindow.Y + p.Y - startMouse.Y);
            };
            control.MouseUp += (_, _) => {
                if (!moving) return;
                moving = false; control.Capture = false; SavePosition();
            };
            control.MouseCaptureChanged += (_, _) => {
                if (moving && !control.Capture) { moving = false; SavePosition(); }
            };
        }
        Apply(initial);
        // Reflow also after the handle acquires the monitor's DPI. Do not
        // reposition under the cursor while dragging across monitors.
        Shown += (_, _) => LayoutDock(state.X.HasValue ? Location : null, preserveFarEdge: false);
        DpiChanged += (_, _) => {
            if (!moving && !layingOut && !IsDisposed)
                BeginInvoke((Action)(() => { if (!IsDisposed && !moving) LayoutDock(Location, false); }));
        };
        FormClosing += (_, e) => {
            if (!allowClose && e.CloseReason == CloseReason.UserClosing) {
                e.Cancel = true; if (!state.Collapsed) ChangeCollapsed();
            }
        };
        Disposed += (_, _) => { tips.Dispose(); scaledFont?.Dispose(); };
    }

    private int Px(int value) => Math.Max(1, (int)Math.Round(state.Pixels(value, DeviceDpi) * fitFactor));

    internal DockPreferences Apply(DockPreferences value)
    {
        if (!value.Valid || IsDisposed) return state;
        var old = state;
        bool alreadyLaidOut = scaledFont != null;
        var oldBounds = Bounds;
        state = value;
        TopMost = value.TopMost;
        Opacity = value.OpacityPercent / 100.0;
        (panelColor, controlColor, ink, accent, rail) = value.Theme switch
        {
            "capricorn" => (Color.FromArgb(39,26,36), Color.FromArgb(103,29,57), Color.FromArgb(255,236,244), Color.FromArgb(255,94,151), Color.FromArgb(159,164,179)),
            "cyberchip" => (Color.FromArgb(23,34,37), Color.FromArgb(32,54,58), Color.FromArgb(230,253,248), Color.FromArgb(87,228,204), Color.FromArgb(115,136,140)),
            "light" => (Color.FromArgb(240,242,246), Color.FromArgb(220,225,234), Color.FromArgb(37,44,57), Color.FromArgb(92,117,160), Color.FromArgb(186,194,209)),
            "violet" => (Color.FromArgb(43,34,64), Color.FromArgb(64,50,91), Color.FromArgb(237,222,255), Color.FromArgb(190,152,255), Color.FromArgb(110,91,145)),
            "glass" => (Color.FromArgb(50,55,62), Color.FromArgb(70,76,85), Color.FromArgb(242,244,248), Color.FromArgb(157,185,202), Color.FromArgb(100,109,123)),
            _ => (Color.FromArgb(24,27,33), Color.FromArgb(42,47,57), Color.FromArgb(231,236,245), Color.FromArgb(167,184,219), Color.FromArgb(75,84,103)),
        };
        BackColor = panelColor;
        ForeColor = ink;
        grip.ForeColor = name.ForeColor = ink;
        signal.ForeColor = phaseColor;
        grip.Cursor = name.Cursor = signal.Cursor = value.LockPosition ? Cursors.Default : Cursors.SizeAll;
        tips.SetToolTip(grip, value.LockPosition ? "Posisi terkunci" : "Geser dock");
        bool show = !value.Collapsed;
        // Assign Visible on every layout, rather than deriving it from the
        // parent's visibility (which is false during initial construction).
        name.Visible = show && value.ShowName;
        signal.Visible = show && value.ShowStatus;
        menu.Visible = summon.Visible = show;
        collapse.SetExpanded(show);
        tips.SetToolTip(collapse, show ? "Ciutkan dock" : "Buka dock");
        foreach (var b in new[] { menu, summon, collapse })
            b.Configure(controlColor, ink, accent, chip, value.Glow);
        // Position resets (null coordinate) go back to the primary corner.
        // Appearance-only changes preserve the dock's bottom-right edge.
        bool samePosition = old.X == value.X && old.Y == value.Y;
        bool preserve = alreadyLaidOut && samePosition && (value.X.HasValue || value.Y.HasValue);
        Point? proposed = value.X.HasValue && value.Y.HasValue
            ? (preserve ? oldBounds.Location : new Point(value.X.Value, value.Y.Value))
            : null;
        LayoutDock(proposed, preserve);
        if (value.X.HasValue) state = value with { X = Left, Y = Top };
        return state;
    }

    private void LayoutDock(Point? proposed, bool preserveFarEdge)
    {
        if (layingOut || IsDisposed) return;
        layingOut = true;
        SuspendLayout();
        try
        {
            var previous = Bounds;
            var work = proposed.HasValue ? Screen.FromPoint(proposed.Value).WorkingArea :
                Screen.PrimaryScreen?.WorkingArea ?? new Rectangle(0, 0, 1280, 720);
            // Bound extreme combinations of high DPI, scale and small monitors
            // without changing the preference. Use ample rounding slack.
            bool verticalPreview = state.Orientation == "vertical";
            int edgeUnits = chip ? 12 : 5;
            int mainUnits = edgeUnits * 2 + 20 + 30 + 4;
            if (!state.Collapsed)
            {
                mainUnits += 34 * 2 + 8;
                if (state.ShowName) mainUnits += (verticalPreview ? 32 : 126) + 4;
                if (state.ShowStatus) mainUnits += (verticalPreview ? 18 : 14) + 4;
            }
            int crossUnits = edgeUnits * 2 + (verticalPreview && !state.Collapsed && state.ShowName ? 138 : 32);
            int needWidth = state.Pixels(verticalPreview ? crossUnits : mainUnits, DeviceDpi);
            int needHeight = state.Pixels(verticalPreview ? mainUnits : crossUnits, DeviceDpi);
            fitFactor = Math.Min(1.0, Math.Min(Math.Max(1, work.Width - 24)/(double)needWidth,
                Math.Max(1, work.Height - 24)/(double)needHeight));
            var font = new Font("Segoe UI", Math.Max(4f, 9f * state.ScalePercent / 100f * (float)fitFactor));
            var oldFont = scaledFont;
            scaledFont = font;
            foreach (var ctl in new Control[] { grip, name, signal, menu, summon, collapse }) ctl.Font = font;
            oldFont?.Dispose();
            bool vertical = state.Orientation == "vertical";
            bool expanded = !state.Collapsed;
            int edge = Px(chip ? 12 : 5), gap = Px(4), row = Px(32);
            int pos = edge;
            int cross = vertical && expanded && state.ShowName ? Px(138) : row;
            void Place(Control ctl, int extent, bool wide = false)
            {
                int main = Px(extent);
                if (vertical)
                {
                    int w = wide ? cross : Math.Min(cross, row);
                    ctl.Bounds = new Rectangle(edge + (cross - w) / 2, pos, w, main);
                }
                else ctl.Bounds = new Rectangle(pos, edge, main, row);
                pos += main + gap;
            }
            Place(grip, 20);
            if (expanded)
            {
                if (state.ShowStatus) Place(signal, vertical ? 18 : 14);
                if (state.ShowName)
                {
                    name.TextAlign = vertical ? ContentAlignment.MiddleCenter : ContentAlignment.MiddleLeft;
                    Place(name, vertical ? 32 : 126, true);
                }
                Place(menu, 34); Place(summon, 34);
            }
            Place(collapse, 30);
            int length = pos - gap + edge;
            Size = vertical ? new Size(cross + edge * 2, length) : new Size(length, row + edge * 2);
            using (var outline = Outline(ClientRectangle, chip ? Px(8) : Px(5), chip))
            {
                var oldRegion = Region;
                Region = new Region(outline);
                oldRegion?.Dispose();
            }
            var area = Screen.PrimaryScreen?.WorkingArea ?? new Rectangle(0, 0, 1280, 720);
            var point = proposed ?? new Point(area.Right - Width - Px(16), area.Bottom - Height - Px(12));
            if (preserveFarEdge) point = new Point(previous.Right - Width, previous.Bottom - Height);
            Location = AvatarPreferences.ClampToScreens(point, Size,
                Array.ConvertAll(Screen.AllScreens, screen => screen.WorkingArea));
            Invalidate(true);
        }
        finally { ResumeLayout(); layingOut = false; }
    }

    // Original industrial chip silhouette; no external artwork or animation.
    private static GraphicsPath Outline(Rectangle bounds, int corner, bool angular)
    {
        var path = new GraphicsPath();
        float x = bounds.Left, y = bounds.Top, w = Math.Max(1,bounds.Width), h = Math.Max(1,bounds.Height);
        float c = Math.Min(corner, Math.Min(w,h)/2);
        if (angular)
        {
            path.AddPolygon(new[] {new PointF(x+c,y),new PointF(x+w-c,y),new PointF(x+w,y+c),
                new PointF(x+w,y+h-c),new PointF(x+w-c,y+h),new PointF(x+c,y+h),
                new PointF(x,y+h-c),new PointF(x,y+c)});
        }
        else
        {
            float dia = Math.Max(1,c*2);
            path.AddArc(x,y,dia,dia,180,90); path.AddArc(x+w-dia,y,dia,dia,270,90);
            path.AddArc(x+w-dia,y+h-dia,dia,dia,0,90); path.AddArc(x,y+h-dia,dia,dia,90,90);
            path.CloseFigure();
        }
        return path;
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        var r = ClientRectangle;
        if (r.Width < 4 || r.Height < 4) return;
        using var border = new Pen(rail, Px(1));
        using var path = Outline(new Rectangle(1,1,r.Width-2,r.Height-2), Px(chip ? 8 : 5), chip);
        g.DrawPath(border,path);
        if (!chip) return;
        // Red/pink core rails and etched traces stay outside button hitboxes.
        int inset = Px(4), band = Px(3), tab = Px(10);
        bool vertical = state.Orientation == "vertical";
        using var core = new SolidBrush(accent);
        using var metal = new SolidBrush(rail);
        using var trace = new Pen(Color.FromArgb(180,accent), Px(1));
        if (vertical)
        {
            g.FillRectangle(core,inset,tab,band,Math.Max(1,Height-tab*2));
            g.FillRectangle(core,Width-inset-band,tab,band,Math.Max(1,Height-tab*2));
            g.DrawLines(trace,new[]{new Point(inset+band,tab),new Point(inset+band,Height-tab-Px(12)),new Point(inset+band+Px(3),Height-tab-Px(9))});
            for(int i=0;i<3;i++) g.FillRectangle(metal,inset+Px(4)+i*Px(5),Px(3),Px(3),Px(5));
        }
        else
        {
            g.FillRectangle(core,tab,inset,Math.Max(1,Width-tab*2),band);
            g.FillRectangle(core,tab,Height-inset-band,Math.Max(1,Width-tab*2),band);
            g.DrawLines(trace,new[]{new Point(tab,inset+band),new Point(Width-tab-Px(12),inset+band),new Point(Width-tab-Px(9),inset+band+Px(3))});
            for(int i=0;i<3;i++) g.FillRectangle(metal,Px(3),inset+Px(4)+i*Px(5),Px(5),Px(3));
        }
    }

    internal void UpdateStatus(string model, string phase, bool avatarVisible)
    {
        name.Text = model;
        tips.SetToolTip(name, model);
        summon.SetExpanded(avatarVisible);
        phaseColor = phase switch
        {
            "recording" => Color.FromArgb(55,190,123),
            "processing" => Color.FromArgb(224,166,65),
            "confirming" => Color.FromArgb(204,126,190),
            "speaking" => Color.FromArgb(70,170,221),
            _ => Color.FromArgb(135,144,160)
        };
        signal.ForeColor = phaseColor;
        tips.SetToolTip(signal, phase);
    }

    private void SavePosition()
    {
        LayoutDock(Location, false);
        changed(state with { X = Left, Y = Top });
    }

    private void ChangeCollapsed()
    {
        var next = state with { Collapsed = !state.Collapsed, X = Left, Y = Top };
        var oldBounds = Bounds;
        Apply(next);
        Location = new Point(oldBounds.Right - Width, oldBounds.Bottom - Height);
        SavePosition();
    }

    internal void ResetPosition() => changed(state with { X = null, Y = null, Collapsed = false });
    internal void AllowClose() => allowClose = true;

    // Standard Button supplies hit-testing, keyboard activation and accessibility;
    // only rendering is custom. No WFO designer-serialized runtime properties.
    private sealed class DockButton : Button
    {
        private readonly string kind;
        private bool expanded = true, hover, pressed, angular;
        private Color surface, foreground, highlight;
        private string glow = "medium";

        internal DockButton(string kind)
        {
            this.kind = kind;
            FlatStyle = FlatStyle.Flat;
            FlatAppearance.BorderSize = 0;
            UseVisualStyleBackColor = false;
            Cursor = Cursors.Hand;
            TabStop = true;
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
        }
        internal void Configure(Color background, Color text, Color accent, bool isAngular, string level)
        {
            surface = background; foreground = text; highlight = accent;
            angular = isAngular; glow = level; BackColor = background; ForeColor = text;
            Invalidate();
        }
        internal void SetExpanded(bool value) { if (expanded != value) { expanded = value; Invalidate(); } }
        protected override void OnMouseEnter(EventArgs e) { base.OnMouseEnter(e); hover = true; Invalidate(); }
        protected override void OnMouseLeave(EventArgs e) { base.OnMouseLeave(e); hover = pressed = false; Invalidate(); }
        protected override void OnMouseDown(MouseEventArgs e) { base.OnMouseDown(e); pressed = true; Invalidate(); }
        protected override void OnMouseUp(MouseEventArgs e) { base.OnMouseUp(e); pressed = false; Invalidate(); }
        protected override void OnGotFocus(EventArgs e) { base.OnGotFocus(e); Invalidate(); }
        protected override void OnLostFocus(EventArgs e) { base.OnLostFocus(e); pressed = false; Invalidate(); }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.Clear(Parent?.BackColor ?? surface);
            var rect = new Rectangle(1,1,Math.Max(1,Width-2),Math.Max(1,Height-2));
            using var shape = Outline(rect, Math.Max(2, Math.Min(Width,Height)/7), angular);
            using var fill = new SolidBrush(pressed ? ControlPaint.Dark(surface) : hover ? ControlPaint.Light(surface) : surface);
            g.FillPath(fill,shape);
            int alpha = glow switch { "off" => 0, "low" => 75, "high" => 230, _ => 145 };
            if (hover && alpha > 0 || Focused)
            {
                using var edge = new Pen(Color.FromArgb(Focused ? 240 : alpha, highlight), 1.4f);
                g.DrawPath(edge,shape);
            }
            float x=Width/2f,y=Height/2f,r=Math.Min(Width,Height)*0.22f;
            using var pen = new Pen(foreground,Math.Max(1.3f,r/4.1f)) { StartCap=LineCap.Round,EndCap=LineCap.Round,LineJoin=LineJoin.Round };
            if(kind=="menu")
            {
                for(int i=-1;i<=1;i++) g.DrawLine(pen,x-r,y+i*r*.65f,x+r,y+i*r*.65f);
            }
            else if(kind=="collapse")
            {
                g.DrawLine(pen,x-r,y,x+r,y);
                if(!expanded) g.DrawLine(pen,x,y-r,x,y+r);
            }
            else if(expanded)
            {
                g.DrawLine(pen,x,y+r,x,y-r);
                g.DrawLines(pen,new[]{new PointF(x-r*.65f,y-r*.2f),new PointF(x,y-r),new PointF(x+r*.65f,y-r*.2f)});
                g.DrawLine(pen,x-r,y+r*1.25f,x+r,y+r*1.25f);
            }
            else
            {
                g.DrawPolygon(pen,new[]{new PointF(x,y-r),new PointF(x+r,y),new PointF(x,y+r),new PointF(x-r,y)});
            }
        }
    }
}
