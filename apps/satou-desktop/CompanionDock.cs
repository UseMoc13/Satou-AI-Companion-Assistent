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
    private readonly Label grip = new() { Text = "", TextAlign = ContentAlignment.MiddleCenter, Cursor = Cursors.SizeAll };
    private readonly Label name = new() { AutoEllipsis = true, TextAlign = ContentAlignment.MiddleLeft };
    private readonly Label signal = new() { Text = "", TextAlign = ContentAlignment.MiddleCenter };
    private readonly DockButton menu = new("menu"), summon = new("summon"), collapse = new("collapse");
    private readonly ToolTip tips = new();
    private bool moving, allowClose, layingOut;
    private Point startMouse, startWindow;
    private Font? scaledFont;
    private double fitFactor = 1;
    private DockGeometry? currentLayout;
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
        // Right-click the minus/plus to toggle the compact layout directly.
        collapse.MouseUp += (_, e) => { if (e.Button == MouseButtons.Right) ChangeCompact(); };
        tips.SetToolTip(menu, "Klik kiri: Settings · klik kanan: Chat");
        tips.SetToolTip(summon, "Panggil / sembunyikan karakter");
        tips.SetToolTip(grip, "Geser dock");
        Controls.AddRange(new Control[] { grip, name, signal, menu, summon, collapse });
        grip.Paint += (_, e) =>
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            using var dots = new SolidBrush(chip ? Color.FromArgb(193,159,176) : ink);
            float scale = Math.Max(0.7f, Math.Min(grip.Width,grip.Height)/30f);
            float x = grip.Width/2f, y = grip.Height/2f;
            float r = 1.6f*scale;
            for(int col=0;col<2;col++)
                for(int row=0;row<3;row++)
                    e.Graphics.FillEllipse(dots,x+(col==0?-4f:4f)*scale-r,
                        y+(row-1)*6f*scale-r,r*2,r*2);
        };
        signal.Paint += (_, e) =>
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            float r = Math.Max(2f,Math.Min(signal.Width,signal.Height)*.20f);
            using var glow = new SolidBrush(Color.FromArgb(45,phaseColor));
            using var core = new SolidBrush(phaseColor);
            e.Graphics.FillEllipse(glow,signal.Width/2f-r*1.5f,signal.Height/2f-r*1.5f,r*3,r*3);
            e.Graphics.FillEllipse(core,signal.Width/2f-r,signal.Height/2f-r,r*2,r*2);
        };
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
        tips.SetToolTip(collapse, show
            ? "Klik kiri: ciutkan · klik kanan: Normal/Compact"
            : "Klik kiri: buka dock · klik kanan: buka Compact/Normal");
        foreach (var b in new[] { menu, summon, collapse })
            b.Configure(controlColor, ink, accent, chip, value.Glow);
        grip.BackColor = panelColor;
        signal.BackColor = panelColor;
        name.Invalidate();
        name.BackColor = state.Theme == "capricorn" ? Color.FromArgb(54,20,37) :
            state.Theme == "cyberchip" ? Color.FromArgb(17,43,48) : panelColor;
        name.ForeColor = ink;
        grip.Invalidate();
        signal.Invalidate();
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
            var geometry = DockLayout.Calculate(state, DeviceDpi, work.Size);
            currentLayout = geometry;
            fitFactor = geometry.FontScale * 100d / state.ScalePercent;
            var font = new Font("Segoe UI", Math.Max(4.5f, 9f * geometry.FontScale));
            var oldFont = scaledFont;
            scaledFont = font;
            foreach (var ctl in new Control[] { grip, name, signal, menu, summon, collapse })
                ctl.Font = font;
            oldFont?.Dispose();
            name.TextAlign = geometry.Vertical ? ContentAlignment.MiddleCenter : ContentAlignment.MiddleLeft;
            name.Padding = geometry.Vertical ? Padding.Empty : new Padding(Px(4),0,0,0);

            void Place(Control control, Rectangle bounds)
            {
                control.Bounds = bounds.IsEmpty ? new Rectangle(-100,-100,1,1) : bounds;
                control.Visible = !bounds.IsEmpty;
            }
            Place(grip,geometry.Grip);
            Place(signal,geometry.Status);
            Place(name,geometry.Name);
            Place(menu,geometry.Menu);
            Place(summon,geometry.Summon);
            Place(collapse,geometry.Collapse);
            Size = geometry.Size;
            using (var outline = Outline(ClientRectangle, chip ? Px(9) : Px(6), chip))
            {
                var previousRegion = Region;
                Region = new Region(outline);
                previousRegion?.Dispose();
            }
            var area = Screen.PrimaryScreen?.WorkingArea ?? new Rectangle(0,0,1280,720);
            var point = proposed ?? new Point(area.Right - Width - Px(16),
                area.Bottom - Height - Px(12));
            if (preserveFarEdge) point = new Point(previous.Right-Width,
                previous.Bottom-Height);
            Location = AvatarPreferences.ClampToScreens(point,Size,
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

    // Draw the industrial shell around the native hit targets; the artwork
    // never receives input and never blocks Menu, Summon or Collapse.
    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        var r = ClientRectangle;
        if (r.Width < 4 || r.Height < 4) return;
        using var path = Outline(new Rectangle(1,1,r.Width-2,r.Height-2),
            Px(chip ? 9 : 6),chip);
        using (var metal = new LinearGradientBrush(r,
            ControlPaint.Light(panelColor,.12f),
            ControlPaint.Dark(panelColor,.12f),
            state.Orientation == "vertical" ? 0f : 90f))
            g.FillPath(metal,path);
        using (var edge = new Pen(chip ? Color.FromArgb(176,177,191) : rail,
                   Math.Max(1f,Px(1))))
            g.DrawPath(edge,path);
        if (!chip) return;
        var layout = currentLayout;
        if (layout == null) return;
        bool vertical = layout.Vertical;
        int inset = Px(7), band = Math.Max(2,Px(5)), lip = Px(21);
        using var pink = new SolidBrush(accent);
        using var crimson = new SolidBrush(Color.FromArgb(172,42,83));
        using var pin = new SolidBrush(Color.FromArgb(140,146,161));
        using var trace = new Pen(Color.FromArgb(204,119,148),Math.Max(1f,Px(1)));
        if (vertical)
        {
            // Two illuminated rails frame the vertical panel, not its controls.
            g.FillRectangle(pink,inset,lip,band,Math.Max(1,Height-2*lip));
            g.FillRectangle(crimson,Width-inset-band,lip,band,Math.Max(1,Height-2*lip));
            for(int n=0;n<4;n++)
                g.FillRectangle(pin,Px(8)+n*Px(7),Px(3),Px(5),Px(5));
            if (!layout.Name.IsEmpty)
            {
                int x = layout.Name.Left+Px(3);
                int y = layout.Name.Top-Px(3);
                g.DrawLines(trace,new[]{new Point(x,y),new Point(x+Px(14),y),
                    new Point(x+Px(19),y+Px(3)),new Point(Math.Min(Width-Px(18),x+Px(70)),y+Px(3))});
            }
        }
        else
        {
            // Pink top rail, crimson underlay and metallic contacts reproduce
            // the *layout language* of the user's reference, not its art.
            g.FillRectangle(pink,lip,inset,Math.Max(1,Width-2*lip),band);
            g.FillRectangle(crimson,lip,Height-inset-band,
                Math.Max(1,Width-2*lip),band);
            for(int n=0;n<4;n++)
                g.FillRectangle(pin,Px(3),Px(13)+n*Px(8),Px(11),Px(5));
            if (!layout.Name.IsEmpty)
            {
                var plate = layout.Name;
                int top = Math.Max(inset+band,plate.Top-Px(5));
                int bottom = Math.Min(Height-inset-band,plate.Bottom+Px(5));
                using var enamel = new SolidBrush(Color.FromArgb(109,28,56));
                g.FillRectangle(enamel,plate.Left-Px(3),top,
                    plate.Width+Px(6),Math.Max(1,bottom-top));
                int sx = Math.Max(lip,plate.Left-Px(18));
                g.DrawLines(trace,new[]{new Point(sx,top+Px(2)),
                    new Point(plate.Left+Px(23),top+Px(2)),
                    new Point(plate.Left+Px(29),top+Px(6)),
                    new Point(Math.Min(Width-lip,plate.Right+Px(8)),top+Px(6))});
                g.DrawLines(trace,new[]{new Point(sx,bottom-Px(2)),
                    new Point(plate.Left+Px(23),bottom-Px(2)),
                    new Point(plate.Left+Px(29),bottom-Px(6)),
                    new Point(Math.Min(Width-lip,plate.Right+Px(8)),bottom-Px(6))});
            }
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
        signal.Invalidate();
        tips.SetToolTip(signal, phase);
    }

    private void SavePosition()
    {
        LayoutDock(Location, false);
        changed(state with { X = Left, Y = Top });
    }

    private void ChangeCompact()
    {
        var next = state with { Compact = !state.Compact, Collapsed = false,
            X = Left, Y = Top };
        var bounds = Bounds;
        Apply(next);
        Location = AvatarPreferences.ClampToScreens(
            new Point(bounds.Right-Width,bounds.Bottom-Height),Size,
            Array.ConvertAll(Screen.AllScreens,scr => scr.WorkingArea));
        SavePosition();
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
            if ((hover && alpha > 0) || Focused)
            {
                using var edge = new Pen(Color.FromArgb(Focused ? 240 : alpha, highlight), 1.4f);
                g.DrawPath(edge,shape);
            }
            else if (angular)
            {
                using var edge = new Pen(Color.FromArgb(105,highlight),1.0f);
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
