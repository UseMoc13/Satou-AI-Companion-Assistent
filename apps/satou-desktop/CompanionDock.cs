using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Collections.Generic;
using System.Globalization;
using System.Windows.Forms;

namespace Satou.Desktop;

// Standalone, data-only themed dock. Hiding the avatar must never hide this
// window or stop the existing voice and chat backend.
internal sealed class CompanionDock : Form
{
    private DockPreferences state;
    private readonly Action<DockPreferences> changed;
    private readonly Label grip = new() { Text = "", TextAlign = ContentAlignment.MiddleCenter };
    private readonly DockNameplate name = new();
    private readonly Label signal = new() { Text = "", TextAlign = ContentAlignment.MiddleCenter };
    private readonly DockButton menu = new("menu"), summon = new("summon"), collapse = new("collapse");
    private readonly DockButton chatButton=new("chat"),toolsButton=new("tools");
    private readonly CapriCommandPreviewTextBox dockInput=new(){MaxLength=500,BorderStyle=BorderStyle.FixedSingle};
    private bool inputOpen, inlineChatMode;
    [System.ComponentModel.DesignerSerializationVisibility(System.ComponentModel.DesignerSerializationVisibility.Hidden)]
    internal bool InlineChatMode => Modular && state.Orientation != "vertical" && inlineChatMode;
    [System.ComponentModel.DesignerSerializationVisibility(System.ComponentModel.DesignerSerializationVisibility.Hidden)]
    internal bool DockInputOpen => inputOpen;
    internal void SetDockInputAvailable(bool available)
    {
        dockInput.Enabled=available;
        if(!available)dockInput.SetPreview(null);
    }
    internal void SetInlineChatMode(bool enabled)
    {
        inlineChatMode=enabled && Modular && state.Orientation!="vertical";
        // Mode selection is independent of opening/closing the editor.
        name.SetChatMode(InlineChatMode);
        UpdateChatHints();
        RefreshDockCommandPreview();
    }
    private void UpdateChatHints()
    {
        name.AccessibleName=Modular && state.Orientation!="vertical"
            ? (InlineChatMode ? "Capri · mode chat Dock aktif · toggle ke Chatbox penuh"
                : "Capri · mode Chatbox penuh · toggle ke chat Dock")
            : sourceModel;
        chatButton.AccessibleName=InlineChatMode
            ? "Input Dock · kiri: tanpa awalan · kanan: capri, "
            : "Chatbox · kiri: tanpa awalan · kanan: capri, ";
        menu.AccessibleName=Modular?"Settings · klik kanan preset perintah Capri":"Menu: klik kiri settings; klik kanan chat";
        tips.SetToolTip(menu, Modular
            ? "Klik kiri: Settings · klik kanan: preset perintah Capri"
            : "Klik kiri: Settings · klik kanan: Chat");
    }
    private string inputDraft="";
    private Func<string,bool>? submitDockInput;
    private string? commandDiscoveryRoot;
    internal void BindDockInput(Func<string,bool> submit,string? root=null)
    {
        submitDockInput=submit;
        commandDiscoveryRoot=root;
        RefreshDockCommandPreview();
    }
    private void RefreshDockCommandPreview()
    {
        if(!InlineChatMode||!inputOpen||!dockInput.Enabled||!dockInput.Focused)
        {dockInput.SetPreview(null);return;}
        CapriSlashCatalog.Entry? preview=null;
        foreach(var entry in CapriCommandDiscovery.Search(dockInput.Text,commandDiscoveryRoot))
            if(CapriCommandSuggestionPolicy.PreviewSuffix(dockInput.Text,entry.Id).Length>0)
            {preview=entry;break;}
        dockInput.SetPreview(preview);
    }
    private bool TryAcceptDockCommandPreview()
    {
        if(!InlineChatMode||!inputOpen||!dockInput.Focused||!dockInput.HasInlinePreview||
            dockInput.PreviewEntry is not { } entry)return false;
        if(!CapriCommandDiscovery.TrySelect(dockInput.Text,entry,commandDiscoveryRoot,out string draft))
        {RefreshDockCommandPreview();return false;}
        dockInput.Text=draft;
        dockInput.SelectionStart=dockInput.TextLength;
        dockInput.SelectionLength=0;
        inputDraft=draft;
        dockInput.SetPreview(null);
        return true;
    }
    internal void OpenDockInput(bool addressed)
    {
        if(!InlineChatMode||state.Collapsed)return;
        if(!inputOpen){inputOpen=true;dockInput.Text=inputDraft;}
        if(!addressed&&dockInput.Text.Trim().Equals("capri,",StringComparison.OrdinalIgnoreCase))
            dockInput.Clear();
        if(addressed&&dockInput.TextLength==0)dockInput.Text="capri, ";
        LayoutDock(Location,false);Activate();
        dockInput.SelectionStart=dockInput.TextLength;dockInput.SelectionLength=0;dockInput.Focus();
        RefreshDockCommandPreview();
    }
    internal void CloseDockInput(bool clear=false)
    {
        if(!inputOpen){if(clear)inputDraft="";return;}
        inputDraft=clear?"":dockInput.Text;
        inputOpen=false;dockInput.Text="";
        dockInput.SetPreview(null);
        LayoutDock(Location,false);
    }
    private void SubmitDockDraft()
    {
        if(!inputOpen||!dockInput.Enabled||submitDockInput==null)return;
        string text=dockInput.Text.Trim();
        if(text.Length==0||text.Equals("capri,",StringComparison.OrdinalIgnoreCase))return;
        if(submitDockInput(text)){dockInput.Clear();inputDraft="";}
    }
    private readonly Action<string>? moduleAction;
    private bool Modular=>moduleAction!=null && state.Modular &&
        sourceModel is ("Capri Desktop" or "Capri Face");
    // Retain existing status descriptions, but never display hover popups.
    private readonly ToolTip tips = new() { Active = false };
    private readonly System.Windows.Forms.Timer summonHold = new() { Interval = 480 };
    private bool summonRightPending, summonRightHeld;
    private Point summonRightScreen;
    private bool moving, allowClose, layingOut;
    private Point startMouse, startWindow;
    private Font? scaledFont;
    // Keep fonts alive while controls may still receive paint messages.
    private readonly Dictionary<int, Font> fontCache = new();
    private string sourceModel = "Satou";
    [System.ComponentModel.DesignerSerializationVisibility(System.ComponentModel.DesignerSerializationVisibility.Hidden)]
    internal int NamePaintFailures => name.PaintFailures;
    private double fitFactor = 1;
    private DockGeometry? currentLayout;
    private Size shellRegionSize;
    private int shellRegionCorner;
    private bool shellRegionAngular;
    private DockVisualStyle visual = DockVisualStyle.ForTheme("dark");
    private Color phaseColor = Color.FromArgb(135, 144, 160);
    // G10.1: local display only. The microphone/chat signal retains its
    // original phase color; gesture status is shown in the tooltip, not by
    // replacing voice indicators or starting any desktop input operation.
    private GestureStatusView? gestureDisplay;
    private readonly GestureStatusStreamMonitor gestureStatusStream = new();

    /// <summary>Display-only. Called on UI thread by a future trusted local
    /// process-owner adapter; consumes exactly one sanitized CLI status line.
    /// Never opens a camera or starts a desktop input subprocess.</summary>
    internal bool ApplyGestureStatusLine(string? localLine)
    {
        if (InvokeRequired ||
            !gestureStatusStream.TryConsume(localLine, out var safe) ||
            safe is null)
            return false;
        gestureDisplay = safe;
        RefreshSignalHint();
        return true;
    }

    internal void GestureStatusTransportEnded()
    {
        if (InvokeRequired) return;
        gestureDisplay = gestureStatusStream.TransportEndedUnexpectedly();
        RefreshSignalHint();
    }

    internal void GestureStatusOwnerConfirmedCleanup()
    {
        if (InvokeRequired) return;
        gestureStatusStream.ResetAfterExplicitCleanup();
        gestureDisplay = gestureStatusStream.Current;
        RefreshSignalHint();
    }
    private string lastVoicePhase = "idle";
    private string lastExpression = "neutral";

    private void RefreshSignalHint()
    {
        string hint = lastVoicePhase + " · " + lastExpression;
        if (gestureDisplay is not null)
            hint += " | " + gestureDisplay.Caption;
        tips.SetToolTip(signal, hint);
    }

    // Future LOCAL adapter only. No network, webcam, or Win32 control APIs.
    // Invalid/non-whitelisted JSON must not overwrite the last trusted hint.
    internal bool ApplyGestureStatusJson(string? json)
    {
        if (InvokeRequired ||
            !GestureStatusPolicy.TryParse(json, out var parsed) ||
            parsed is null)
            return false;
        gestureDisplay = parsed;
        RefreshSignalHint();
        return true;
    }


    // Exact on-screen endpoint of the summon control, even when the dock is
    // vertical. Collapsed mode uses the dock's center as a safe fallback.
    internal Point SummonPoint()
    {
        if (summon.IsHandleCreated &&
            ClientRectangle.IntersectsWith(summon.Bounds))
            return summon.PointToScreen(new Point(summon.Width / 2,
                summon.Height / 2));
        return new Point(Left + Width / 2, Top + Height / 2);
    }

    internal Rectangle SettingsButtonScreenBounds =>
        menu.IsHandleCreated && menu.Visible
            ? menu.RectangleToScreen(menu.ClientRectangle)
            : Rectangle.Empty;

    internal CompanionDock(DockPreferences initial, Action settings, Action chat,
        Action call, Action quickHide, Action<Point> showEmotes,
        Action<DockPreferences> onChanged, Action<string>? onModule=null)
    {
        moduleAction=onModule;
        state = initial;
        changed = onChanged;
        Text = "Satou Desktop Dock";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = true;
        AutoScaleMode = AutoScaleMode.None;
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer |
                 ControlStyles.UserPaint | ControlStyles.ResizeRedraw, true);

        menu.AccessibleName = "Menu: klik kiri settings; klik kanan chat";
        summon.AccessibleName = "Klik kiri: panggil/recall; klik kanan Capri: Body/Face; Shift+klik kanan: hide; tahan kanan: emote";
        collapse.AccessibleName = "Ciutkan atau tampilkan dock";
        menu.Click += (_, _) => settings();
        menu.MouseUp += (_, e) => {
            if (e.Button != MouseButtons.Right) return;
            if (Modular) moduleAction?.Invoke("command-presets");
            else chat();
        };
        menu.KeyDown += (_, e) =>
        {
            if (e.KeyCode == Keys.Apps || (e.Shift && e.KeyCode == Keys.F10))
            {
                e.SuppressKeyPress = true;
                if (Modular) moduleAction?.Invoke("command-presets");
                else chat();
            }
        };
        // Mouse buttons have distinct semantics; do not let a right click
        // inadvertently invoke the ordinary left-click summon/recall.
        summon.MouseClick += (_, e) => {
            if (e.Button == MouseButtons.Left) call();
        };
        summon.KeyDown += (_, e) => {
            if (e.KeyCode is Keys.Enter or Keys.Space) {
                e.Handled = true;
                e.SuppressKeyPress = true;
                call();
            }
        };
        summonHold.Tick += (_, _) => {
            summonHold.Stop();
            if (!summonRightPending ||
                (Control.MouseButtons & MouseButtons.Right) == 0) return;
            summonRightHeld = true;
            summonRightPending = false;
            showEmotes(summonRightScreen);
        };
        summon.MouseDown += (_, e) => {
            if (e.Button != MouseButtons.Right) return;
            summonRightScreen = summon.PointToScreen(e.Location);
            summonRightHeld = false;
            summonRightPending = true;
            summonHold.Stop();
            summonHold.Start();
        };
        summon.MouseUp += (_, e) => {
            if (e.Button != MouseButtons.Right) return;
            summonHold.Stop();
            bool quick = summonRightPending && !summonRightHeld;
            summonRightPending = false;
            summonRightHeld = false;
            if (quick) quickHide();
        };
        collapse.Click += (_, _) => { if(inputOpen)CloseDockInput();else ChangeCollapsed(); };
        collapse.MouseUp += (_, e) =>
        {
            if (e.Button == MouseButtons.Right)
            {
                if(inputOpen)CloseDockInput();else ChangeCompact();
            }
        };
        tips.SetToolTip(menu, Modular ? "Klik kiri: Settings · klik kanan: preset perintah Capri" : "Klik kiri: Settings · klik kanan: Chat");
        tips.SetToolTip(summon, "Klik kiri: panggil/recall · klik kanan Capri: Body/Face · Shift+kanan: hide · tahan kanan: emote");
        tips.SetToolTip(grip, "Klik kiri: geser dock · klik kanan: redup/normal");
        grip.MouseUp += (_, e) =>
        {
            if (e.Button == MouseButtons.Right && !moving)
                changed(state.ToggleDim());
        };
        chatButton.AccessibleName="Chat";
        toolsButton.AccessibleName="Desktop Tools: klik kiri Tools; klik kanan Music";
        // One mouse dispatch path: right-click must never also invoke left-click.
        chatButton.MouseUp+=(_,e)=>{
            if(!chatButton.ClientRectangle.Contains(e.Location))return;
            if(e.Button==MouseButtons.Left)moduleAction?.Invoke("chat");
            else if(e.Button==MouseButtons.Right)moduleAction?.Invoke("capri-chat");
        };
        chatButton.KeyDown+=(_,e)=>{
            if(e.KeyCode is Keys.Enter or Keys.Space)
            {e.Handled=true;e.SuppressKeyPress=true;moduleAction?.Invoke("chat");}
            else if(e.KeyCode==Keys.Apps||(e.Shift&&e.KeyCode==Keys.F10))
            {e.Handled=true;e.SuppressKeyPress=true;moduleAction?.Invoke("capri-chat");}
        };
        toolsButton.MouseUp+=(_,e)=>{
            if(!toolsButton.ClientRectangle.Contains(e.Location))return;
            if(e.Button==MouseButtons.Left)moduleAction?.Invoke("tools");
            else if(e.Button==MouseButtons.Right)moduleAction?.Invoke("music-toggle");
        };
        toolsButton.KeyDown+=(_,e)=>{
            if(e.KeyCode is Keys.Enter or Keys.Space)
            {e.Handled=true;e.SuppressKeyPress=true;moduleAction?.Invoke("tools");}
            else if(e.KeyCode==Keys.Apps||(e.Shift&&e.KeyCode==Keys.F10))
            {e.Handled=true;e.SuppressKeyPress=true;moduleAction?.Invoke("music-toggle");}
        };
        name.MouseClick+=(_,e)=>{
            if(!Modular||state.Orientation=="vertical")return;
            if(e.Button is MouseButtons.Left or MouseButtons.Right)
                SetInlineChatMode(!InlineChatMode);
        };
        dockInput.TextChanged+=(_,_)=>{
            if(inputOpen)inputDraft=dockInput.Text;
            RefreshDockCommandPreview();
        };
        dockInput.Enter+=(_,_)=>RefreshDockCommandPreview();
        dockInput.Leave+=(_,_)=>dockInput.SetPreview(null);
        dockInput.KeyDown+=(_,e)=>{
            if(e.KeyCode==Keys.Enter){e.SuppressKeyPress=true;SubmitDockDraft();}
            else if(e.KeyCode==Keys.Escape){e.SuppressKeyPress=true;CloseDockInput();}
        };
        UpdateChatHints();
        tips.SetToolTip(toolsButton,"Desktop Tools · buka panel");
        dockInput.AccessibleName="Input chat Dock; Capri, untuk rekomendasi perintah, Tab untuk menerima, Enter untuk kirim, Escape untuk batal";
        Controls.AddRange(new Control[] { grip, name, signal, menu, summon, collapse,chatButton,toolsButton,dockInput });

        grip.Paint += (_, e) =>
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            using var dots = new SolidBrush(visual.ContactMetal);
            float scale = Math.Max(.7f, Math.Min(grip.Width, grip.Height) / 30f);
            float x = grip.Width / 2f, y = grip.Height / 2f, r = 1.6f * scale;
            for (int col = 0; col < 2; col++)
                for (int row = 0; row < 3; row++)
                    e.Graphics.FillEllipse(dots, x + (col == 0 ? -4f : 4f) * scale - r,
                        y + (row - 1) * 6f * scale - r, r * 2, r * 2);
        };
        signal.Paint += (_, e) =>
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            float r = Math.Max(2f, Math.Min(signal.Width, signal.Height) * .20f);
            using var glow = new SolidBrush(Color.FromArgb(45, phaseColor));
            using var core = new SolidBrush(phaseColor);
            e.Graphics.FillEllipse(glow, signal.Width / 2f - r * 1.5f,
                signal.Height / 2f - r * 1.5f, r * 3, r * 3);
            e.Graphics.FillEllipse(core, signal.Width / 2f - r,
                signal.Height / 2f - r, r * 2, r * 2);
        };

        foreach (var control in new Control[] { grip, name, signal, this })
        {
            control.MouseDown += (_, e) =>
            {
                if (e.Button != MouseButtons.Left || state.LockPosition || (control==name&&Modular)) return;
                moving = true;
                startMouse = MousePosition;
                startWindow = Location;
                control.Capture = true;
            };
            control.MouseMove += (_, _) =>
            {
                if (!moving) return;
                var p = MousePosition;
                Location = new Point(startWindow.X + p.X - startMouse.X,
                    startWindow.Y + p.Y - startMouse.Y);
            };
            control.MouseUp += (_, _) =>
            {
                if (!moving) return;
                moving = false;
                control.Capture = false;
                SavePosition();
            };
            control.MouseCaptureChanged += (_, _) =>
            {
                if (moving && !control.Capture)
                {
                    moving = false;
                    SavePosition();
                }
            };
        }

        Apply(initial);
        Shown += (_, _) => LayoutDock(state.X.HasValue ? Location : null, false);
        DpiChanged += (_, _) =>
        {
            if (!moving && !layingOut && !IsDisposed)
                BeginInvoke((Action)(() =>
                {
                    if (!IsDisposed && !moving) LayoutDock(Location, false);
                }));
        };
        FormClosing += (_, e) =>
        {
            if (!allowClose && e.CloseReason == CloseReason.UserClosing)
            {
                e.Cancel = true;
                if (!state.Collapsed) ChangeCollapsed();
            }
        };
        Disposed += (_, _) =>
        {
            summonHold.Stop();
            summonHold.Dispose();
            tips.Dispose();
            foreach (var cached in fontCache.Values) cached.Dispose();
            fontCache.Clear();
        };
    }

    private int Px(int value) =>
        Math.Max(1, (int)Math.Round(state.Pixels(value, DeviceDpi) * fitFactor));

    internal DockPreferences Apply(DockPreferences value)
    {
        if (!value.Valid || IsDisposed) return state;
        var old = state;
        // Opacity-only edits should never resize or move the dock.
        if (scaledFont != null && old.OnlyOpacityDiffers(value))
        {
            state = value;
            UpdateGripOpacity();
            return state;
        }
        bool alreadyLaidOut = scaledFont != null;
        var oldBounds = Bounds;
        if(inputOpen&&(!value.Modular||value.Collapsed||value.Orientation=="vertical"))
        {inputDraft=dockInput.Text;inputOpen=false;dockInput.Clear();}
        state = value;
        if(!Modular||state.Orientation=="vertical")inlineChatMode=false;
        name.SetChatMode(InlineChatMode);
        UpdateChatHints();
        visual = DockVisualStyle.ForTheme(value.Theme);
        TopMost = value.TopMost;
        BackColor = visual.ShellBase;
        ForeColor = visual.Text;
        grip.BackColor = visual.ShellBase;
        signal.BackColor = visual.ShellBase;
        grip.ForeColor = visual.Text;
        signal.ForeColor = phaseColor;
        name.Configure(visual, value.Orientation == "vertical",
            value.VerticalTextDirection);
        name.Text = value.DisplayName(sourceModel);
        grip.Cursor = name.Cursor = signal.Cursor =
            value.LockPosition ? Cursors.Default : Cursors.SizeAll;
        UpdateGripOpacity();

        bool expanded = !value.Collapsed;
        collapse.SetExpanded(expanded);
        tips.SetToolTip(collapse, expanded
            ? "Klik kiri: ciutkan · klik kanan: Normal/Compact"
            : "Klik kiri: buka dock · klik kanan: Normal/Compact");
        dockInput.BackColor=visual.NamePlate;dockInput.ForeColor=visual.Text;
        foreach (var button in new[] { menu, summon, collapse,chatButton,toolsButton })
            button.Configure(visual, value.Glow);

        bool samePosition = old.X == value.X && old.Y == value.Y;
        bool preserve = alreadyLaidOut && samePosition && value.X.HasValue;
        Point? proposed = value.X.HasValue && value.Y.HasValue
            ? (preserve ? oldBounds.Location : new Point(value.X.Value, value.Y.Value))
            : null;
        LayoutDock(proposed, preserve);
        if (value.X.HasValue)
            state = value with { X = Left, Y = Top };
        grip.Invalidate();
        signal.Invalidate();
        return state;
    }

    private void UpdateGripOpacity()
    {
        Opacity = state.EffectiveOpacityPercent / 100.0;
        tips.SetToolTip(grip, (state.LockPosition ? "Posisi terkunci" : "Klik kiri: geser dock") +
            (state.Dimmed ? " · klik kanan: opacity normal" : " · klik kanan: redupkan dock") +
            " (" + state.EffectiveOpacityPercent + "%)");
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
            var geometry = DockLayout.Calculate(state, DeviceDpi, work.Size,Modular,inputOpen);
            currentLayout = geometry;
            fitFactor = geometry.FontScale * 100d / state.ScalePercent;

            // Previously we disposed oldFont on every layout change. Paint
            // messages can still refer to it, producing GDI+ "Parameter is
            // not valid" during Graphics.DrawString. Reuse fonts until close.
            Font CachedFont(float points)
            {
                int key = (int)Math.Round(points * 100f);
                if (!fontCache.TryGetValue(key, out var cached))
                {
                    cached = new Font("Segoe UI", points);
                    fontCache[key] = cached;
                }
                return cached;
            }
            var font=CachedFont(Math.Max(4.5f,9f*geometry.FontScale));
            scaledFont = font;
            foreach (var control in new Control[] { grip, signal, menu, summon, collapse,chatButton,toolsButton })
                if (!ReferenceEquals(control.Font, font)) control.Font = font;
            var inputFont=CachedFont(Math.Max(5.5f,11.5f*geometry.FontScale));
            if(!ReferenceEquals(dockInput.Font,inputFont))dockInput.Font=inputFont;
            name.Configure(visual, geometry.Vertical, state.VerticalTextDirection,
                geometry.FontScale);

            void Place(Control control, Rectangle bounds)
            {
                var target=bounds.IsEmpty ? new Rectangle(-100,-100,1,1) : bounds;
                if(control.Bounds!=target)control.Bounds=target;
                // Visible getter is inherited from the parent; always set the local intent.
                control.Visible=!bounds.IsEmpty;
            }
            Place(grip, geometry.Grip);
            Place(signal, geometry.Status);
            Place(name, geometry.Name);
            Place(menu, geometry.Menu);
            Place(summon, geometry.Summon);
            Place(collapse, geometry.Collapse);
            Place(chatButton,geometry.Chat);Place(toolsButton,geometry.Tools);
            if(inputOpen&&Modular&&!geometry.Input.IsEmpty)
            {
                var r=geometry.Input;
                int h=Math.Min(r.Height,dockInput.PreferredHeight);
                Place(dockInput,new Rectangle(r.X,r.Y+(r.Height-h)/2,r.Width,h));
            }
            else Place(dockInput,Rectangle.Empty);
            collapse.SetCancelMode(!geometry.Input.IsEmpty);
            name.Cursor=Modular?Cursors.Hand:(state.LockPosition?Cursors.Default:Cursors.SizeAll);
            if(Size!=geometry.Size)Size=geometry.Size;
            int corner=Px(visual.Angular?9:6);
            // Do not replace the native shell region on a mode-only change.
            if(Region==null||shellRegionSize!=ClientSize||shellRegionCorner!=corner||
                shellRegionAngular!=visual.Angular)
            {
                using var outline=Outline(ClientRectangle,corner,visual.Angular);
                var oldRegion=Region;
                Region=new Region(outline);
                oldRegion?.Dispose();
                shellRegionSize=ClientSize;shellRegionCorner=corner;
                shellRegionAngular=visual.Angular;
            }
            var area = Screen.PrimaryScreen?.WorkingArea ?? new Rectangle(0, 0, 1280, 720);
            var point = proposed ?? new Point(area.Right - Width - Px(16),
                area.Bottom - Height - Px(12));
            if (preserveFarEdge)
                point = new Point(previous.Right - Width, previous.Bottom - Height);
            var clamped=AvatarPreferences.ClampToScreens(point,Size,
                Array.ConvertAll(Screen.AllScreens,screen=>screen.Bounds));
            if(Location!=clamped)Location=clamped;
            Invalidate(true);
        }
        finally
        {
            ResumeLayout();
            layingOut = false;
        }
    }

    // Shared industrial shape: the renderer uses one silhouette in both axes.
    private static GraphicsPath Outline(Rectangle bounds, int corner, bool angular)
    {
        var path = new GraphicsPath();
        float x = bounds.Left, y = bounds.Top,
            w = Math.Max(1, bounds.Width), h = Math.Max(1, bounds.Height);
        float c = Math.Min(corner, Math.Min(w, h) / 2);
        if (angular)
        {
            path.AddPolygon(new[] {
                new PointF(x + c,y),new PointF(x + w - c,y),new PointF(x + w,y + c),
                new PointF(x + w,y + h - c),new PointF(x + w - c,y + h),
                new PointF(x + c,y + h),new PointF(x,y + h - c),new PointF(x,y + c)
            });
        }
        else
        {
            float diameter = Math.Max(1, c * 2);
            path.AddArc(x,y,diameter,diameter,180,90);
            path.AddArc(x + w - diameter,y,diameter,diameter,270,90);
            path.AddArc(x + w - diameter,y + h - diameter,diameter,diameter,0,90);
            path.AddArc(x,y + h - diameter,diameter,diameter,90,90);
            path.CloseFigure();
        }
        return path;
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var graphics = e.Graphics;
        graphics.SmoothingMode = SmoothingMode.AntiAlias;
        var bounds = ClientRectangle;
        if (bounds.Width < 4 || bounds.Height < 4) return;

        using var path = Outline(new Rectangle(1,1,bounds.Width-2,bounds.Height-2),
            Px(visual.Angular ? 9 : 6), visual.Angular);
        using (var fill = new LinearGradientBrush(bounds, visual.ShellShade,
                   visual.ShellBase, state.Orientation == "vertical" ? 0f : 90f))
            graphics.FillPath(fill, path);
        using (var edge = new Pen(visual.Border, Math.Max(1f, Px(1))))
            graphics.DrawPath(edge, path);

        var layout = currentLayout;
        if (layout == null) return;
        if (state.Theme == "capricorn") DrawCapricornShell(graphics, layout);
        else if (state.Theme == "cyberchip") DrawCyberchipShell(graphics, layout);
    }

    private void DrawCapricornShell(Graphics g, DockGeometry layout)
    {
        DrawIndustrialShell(g, layout, false);
    }

    private void DrawCyberchipShell(Graphics g, DockGeometry layout)
    {
        DrawIndustrialShell(g, layout, true);
    }

    // Both themes have identical control order and shape in either axis.
    // Only the theme-provided rails, trace and metal pigments change.
    private void DrawIndustrialShell(Graphics g, DockGeometry layout, bool cyber)
    {
        int inset = Px(7), band = Math.Max(2,Px(4)), lip = Px(21);
        using var primary = new SolidBrush(visual.RailPrimary);
        using var secondary = new SolidBrush(visual.RailSecondary);
        using var contact = new SolidBrush(visual.ContactMetal);
        using var trace = new Pen(visual.Trace, Math.Max(1f,Px(1)));
        if (layout.Vertical)
        {
            g.FillRectangle(primary,inset,lip,band,Math.Max(1,Height-2*lip));
            g.FillRectangle(secondary,Width-inset-band,lip,band,
                Math.Max(1,Height-2*lip));
            for (int i=0;i<4;i++)
                g.FillRectangle(contact,Px(8)+i*Px(7),Px(3),Px(5),Px(5));
            if (!layout.Name.IsEmpty)
            {
                var plate = layout.Name;
                int y = plate.Top + Px(8);
                int x = plate.Left - Px(3);
                g.DrawLines(trace,new[] {
                    new Point(x,y),new Point(x,y+Px(18)),
                    new Point(x-Px(3),y+Px(23)),
                    new Point(x-Px(3),Math.Min(Height-lip,plate.Bottom-Px(5)))
                });
                if (cyber) g.DrawLine(trace,plate.Right+Px(3),plate.Top+Px(8),
                    plate.Right+Px(3),plate.Bottom-Px(8));
            }
        }
        else
        {
            g.FillRectangle(primary,lip,inset,Math.Max(1,Width-2*lip),band);
            g.FillRectangle(secondary,lip,Height-inset-band,
                Math.Max(1,Width-2*lip),band);
            for (int i=0;i<4;i++)
                g.FillRectangle(contact,Px(3),Px(12)+i*Px(8),Px(11),Px(5));
            var horizontalPlate=layout.Input.IsEmpty?layout.Name:layout.Input;
            if (!horizontalPlate.IsEmpty)
            {
                var plate = horizontalPlate;
                int y = plate.Top-Px(4);
                int x = plate.Left-Px(8);
                g.DrawLines(trace,new[] {
                    new Point(x,y),new Point(plate.Left+Px(17),y),
                    new Point(plate.Left+Px(22),y+Px(4)),
                    new Point(Math.Min(Width-lip,plate.Right+Px(8)),y+Px(4))
                });
                if (cyber)
                    g.DrawLine(trace,plate.Left,plate.Bottom+Px(3),
                        Math.Min(Width-lip,plate.Right+Px(7)),plate.Bottom+Px(3));
            }
        }
    }

    protected override bool ProcessCmdKey(ref Message msg,Keys keyData)
    {
        if(keyData==Keys.Tab&&dockInput.Focused&&dockInput.HasInlinePreview)
        {
            TryAcceptDockCommandPreview();
            return true;
        }
        return base.ProcessCmdKey(ref msg,keyData);
    }

    internal void UpdateStatus(string model, string phase, bool avatarVisible,
        string expression = "neutral")
    {
        bool wasModular=Modular;
        sourceModel = model;
        if(wasModular!=Modular)
        {
            if(!Modular){SetInlineChatMode(false);CloseDockInput(true);}
            LayoutDock(Location,true);
        }
        name.Text = state.DisplayName(model);
        name.Invalidate();
        UpdateChatHints();
        summon.SetExpanded(avatarVisible);
        phaseColor = phase switch
        {
            "recording" => Color.FromArgb(55,190,123),
            "processing" => Color.FromArgb(224,166,65),
            "confirming" => Color.FromArgb(204,126,190),
            "speaking" => Color.FromArgb(70,170,221),
            _ => Color.FromArgb(135,144,160)
        };
        signal.Invalidate();
        lastVoicePhase = phase;
        lastExpression = expression;
        RefreshSignalHint();
    }

    private void SavePosition()
    {
        var monitor=Screen.FromRectangle(Bounds);
        var snapped=CapriChatPlacement.SnapTaskbar(Location,Size,monitor.Bounds,monitor.WorkingArea,
            Math.Max(4,12*DeviceDpi/96));
        if(Location!=snapped)Location=snapped;
        LayoutDock(Location, false);
        changed(state with { X = Left, Y = Top });
    }

    private void ChangeCompact()
    {
        var next = state with { Compact = !state.Compact, Collapsed = false,
            X = Left, Y = Top };
        var previous = Bounds;
        Apply(next);
        Location = AvatarPreferences.ClampToScreens(
            new Point(previous.Right-Width,previous.Bottom-Height),Size,
            Array.ConvertAll(Screen.AllScreens,s => s.Bounds));
        SavePosition();
    }

    private void ChangeCollapsed()
    {
        var next = state with { Collapsed = !state.Collapsed, X = Left, Y = Top };
        var previous = Bounds;
        Apply(next);
        Location = AvatarPreferences.ClampToScreens(
            new Point(previous.Right-Width,previous.Bottom-Height),Size,
            Array.ConvertAll(Screen.AllScreens,s => s.Bounds));
        SavePosition();
    }

    internal void ResetPosition() =>
        changed(state with { X = null, Y = null, Collapsed = false });

    internal void AllowClose() => allowClose = true;

    // A painted data plate retains the same hit-test as the previous Label.
    // In vertical mode its text rotates; it never forces a wide horizontal row.
    // Draw text through GDI TextRenderer, never Graphics.DrawString with a
    // font that WinForms might have replaced during a DPI/layout change.
    // An off-screen bitmap supplies reliable rotation for the two line modes.
    private sealed class DockNameplate : Control
    {
        private DockVisualStyle palette = DockVisualStyle.ForTheme("dark");
        private bool vertical, chatMode;
        internal void SetChatMode(bool enabled)
        {
            if(chatMode==enabled)return;
            chatMode=enabled;Invalidate();
        }
        private string direction = "bottom-to-top";
        private float fontScale = 1f;
        [System.ComponentModel.DesignerSerializationVisibility(System.ComponentModel.DesignerSerializationVisibility.Hidden)]
        internal int PaintFailures { get; private set; }
        private const TextFormatFlags TextFlags =
            TextFormatFlags.NoPadding | TextFormatFlags.HorizontalCenter |
            TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix |
            TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis;

        internal DockNameplate()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
            TabStop = false;
        }

        internal void Configure(DockVisualStyle style, bool rotate,
            string textDirection, float scale = 1f)
        {
            palette = style;
            vertical = rotate;
            direction = textDirection;
            fontScale = Math.Clamp(scale, .5f, 4f);
            BackColor = style.ShellBase;
            ForeColor = style.Text;
            Invalidate();
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            if (Width < 4 || Height < 4) return;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.Clear(Parent?.BackColor ?? palette.ShellBase);
            var rect = new Rectangle(1, 1, Math.Max(1, Width - 2),
                Math.Max(1, Height - 2));
            using (var shape = Outline(rect,
                       Math.Max(2, Math.Min(Width, Height) / 8), palette.Angular))
            {
                using var fill = new SolidBrush(palette.NamePlate);
                g.FillPath(fill, shape);
                using var border = new Pen(palette.Trace,
                    Math.Max(1f, Math.Min(Width, Height) / 35f));
                g.DrawPath(border, shape);
            }
            if(chatMode&&!vertical)
            {
                using var indicator=new Pen(palette.RailPrimary,Math.Max(2f,Height/12f));
                g.DrawLine(indicator,Math.Min(8,Width/4),Height-5,Math.Max(Width-8,Width/2),Height-5);
            }
            if (string.IsNullOrWhiteSpace(Text)) return;

            try
            {
                // A fresh, locally-owned font prevents the disposed-Font
                // crash seen on the user's WinForms DrawString stack.
                using var font = new Font("Segoe UI",
                    Math.Max(6.5f, 9f * fontScale), FontStyle.Regular,
                    GraphicsUnit.Point);
                if (!vertical)
                {
                    TextRenderer.DrawText(g, Text, font,
                        new Rectangle(4, 3, Math.Max(1, Width - 8),
                            Math.Max(1, Height - 6)), palette.Text, TextFlags);
                }
                else if (direction == "stacked")
                {
                    DrawStacked(g, font);
                }
                else
                {
                    int w = Math.Max(1, Height - 8);
                    int h = Math.Max(1, Width - 8);
                    using var buffer = new Bitmap(w, h);
                    using (var offscreen = Graphics.FromImage(buffer))
                    {
                        // Opaque plate fill prevents GDI TextRenderer from
                        // losing alpha on off-screen 32-bit bitmaps.
                        offscreen.Clear(palette.NamePlate);
                        TextRenderer.DrawText(offscreen, Text, font,
                            new Rectangle(0, 0, w, h), palette.Text, TextFlags);
                    }
                    var snapshot = g.Save();
                    try
                    {
                        g.TranslateTransform(Width / 2f, Height / 2f);
                        g.RotateTransform(direction == "top-to-bottom" ? 90f : -90f);
                        g.DrawImageUnscaled(buffer, -w / 2, -h / 2);
                    }
                    finally { g.Restore(snapshot); }
                }
            }
            catch (ArgumentException ex)
            {
                // A transient GDI layout failure must not terminate Satou or
                // display the WinForms unhandled-exception dialog.
                PaintFailures++;
                System.Diagnostics.Debug.WriteLine("Dock name paint: " + ex.Message);
            }
            catch (System.Runtime.InteropServices.ExternalException ex)
            {
                PaintFailures++;
                System.Diagnostics.Debug.WriteLine("Dock name GDI paint: " + ex.Message);
            }
        }

        private void DrawStacked(Graphics g, Font font)
        {
            var glyphs = DockNameText.StackedGlyphs(Text, 9);
            if (glyphs.Length == 0) return;
            // Tight, intentionally overlapping line boxes: no newline's
            // default paragraph spacing, even on high-DPI displays.
            float maxStep = Math.Min(font.GetHeight(g) * .83f,
                (Height - 10f) / Math.Max(1, glyphs.Length));
            float step = Math.Max(1f, maxStep);
            float lineHeight = Math.Max(1f, font.GetHeight(g) + 2f);
            float total = (glyphs.Length - 1) * step + lineHeight;
            float y = Math.Max(2f, (Height - total) / 2f);
            for (int i = 0; i < glyphs.Length; i++)
            {
                var region = new Rectangle(3, (int)Math.Round(y + i * step),
                    Math.Max(1, Width - 6), Math.Max(1, (int)Math.Ceiling(lineHeight)));
                TextRenderer.DrawText(g, glyphs[i], font, region,
                    palette.Text, TextFlags);
            }
        }

        protected override void OnTextChanged(EventArgs e)
        {
            base.OnTextChanged(e);
            Invalidate();
        }
    }

    // Native Button supplies hit-testing, keyboard activation and accessibility.
    private sealed class DockButton : Button
    {
        private readonly string kind;
        private bool expanded = true, hover, pressed, cancelMode;
        internal void SetCancelMode(bool enabled)
        {
            if(cancelMode==enabled)return;
            cancelMode=enabled;
            AccessibleName=enabled?"Batal input Dock":"Ciutkan atau tampilkan dock";
            Invalidate();
        }
        private DockVisualStyle palette = DockVisualStyle.ForTheme("dark");
        private string glow = "medium";

        internal DockButton(string kind)
        {
            this.kind = kind;
            FlatStyle = FlatStyle.Flat;
            FlatAppearance.BorderSize = 0;
            UseVisualStyleBackColor = false;
            Cursor = Cursors.Hand;
            TabStop = true;
            SetStyle(ControlStyles.AllPaintingInWmPaint |
                ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
        }
        internal void Configure(DockVisualStyle style, string level)
        {
            palette = style;
            glow = level;
            BackColor = style.ButtonFill;
            ForeColor = style.Text;
            Invalidate();
        }
        internal void SetExpanded(bool value)
        {
            if (expanded == value) return;
            expanded = value;
            Invalidate();
        }

        protected override void OnMouseEnter(EventArgs e)
        {
            base.OnMouseEnter(e); hover = true; Invalidate();
        }
        protected override void OnMouseLeave(EventArgs e)
        {
            base.OnMouseLeave(e); hover = pressed = false; Invalidate();
        }
        protected override void OnMouseDown(MouseEventArgs e)
        {
            base.OnMouseDown(e); pressed = true; Invalidate();
        }
        protected override void OnMouseUp(MouseEventArgs e)
        {
            base.OnMouseUp(e); pressed = false; Invalidate();
        }
        protected override void OnGotFocus(EventArgs e)
        {
            base.OnGotFocus(e); Invalidate();
        }
        protected override void OnLostFocus(EventArgs e)
        {
            base.OnLostFocus(e); pressed = false; Invalidate();
        }
        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.Clear(Parent?.BackColor ?? palette.ShellBase);
            var rect = new Rectangle(1,1,Math.Max(1,Width-2),Math.Max(1,Height-2));
            using var shape = Outline(rect,Math.Max(2,Math.Min(Width,Height)/7),
                palette.Angular);
            using var fill = new SolidBrush(pressed
                ? ControlPaint.Dark(palette.ButtonFill)
                : hover ? palette.ButtonHover : palette.ButtonFill);
            g.FillPath(fill,shape);
            int alpha = glow switch { "off" => 0, "low" => 75, "high" => 230, _ => 145 };
            if ((hover && alpha > 0) || Focused || palette.Angular)
            {
                int strength = Focused ? 240 : hover ? alpha : 110;
                using var edge = new Pen(Color.FromArgb(Math.Max(1,strength),
                    palette.ButtonBorder),Focused ? 1.6f : 1.0f);
                g.DrawPath(edge,shape);
            }
            float x=Width/2f,y=Height/2f,r=Math.Min(Width,Height)*.22f;
            using var pen = new Pen(palette.Text,Math.Max(1.3f,r/4.1f))
            {
                StartCap = LineCap.Round, EndCap = LineCap.Round,
                LineJoin = LineJoin.Round
            };
            if(kind=="chat")
            {
                g.DrawRectangle(pen,x-r,y-r,r*2,r*1.55f);
                g.DrawLines(pen,new[]{new PointF(x-r*.45f,y+r*.55f),new PointF(x-r*.45f,y+r),new PointF(x+r*.15f,y+r*.55f)});
            }
            else if(kind=="mic")
            {
                g.DrawRectangle(pen,x-r*.38f,y-r,r*.76f,r*1.45f);
                g.DrawArc(pen,x-r*.8f,y-r*.45f,r*1.6f,r*1.5f,0,180);
                g.DrawLine(pen,x,y+r,x,y+r*1.35f);
            }
            else if(kind=="tools")
            {
                for(int row=0;row<2;row++)for(int col=0;col<2;col++)
                    g.DrawRectangle(pen,x-r+col*r*1.15f,y-r+row*r*1.15f,r*.8f,r*.8f);
            }
            else if(kind=="music")
            {
                g.DrawLine(pen,x+r*.35f,y+r*.65f,x+r*.35f,y-r);
                g.DrawLine(pen,x+r*.35f,y-r,x+r,y-r*.55f);
                g.DrawEllipse(pen,x-r*.65f,y+r*.35f,r,r*.65f);
            }
            else if (kind == "menu" && Parent is CompanionDock owner && owner.Modular)
            {
                g.DrawEllipse(pen,x-r*.7f,y-r*.7f,r*1.4f,r*1.4f);
                g.DrawEllipse(pen,x-r*.25f,y-r*.25f,r*.5f,r*.5f);
                for(int i=0;i<8;i++){double a=i*Math.PI/4;g.DrawLine(pen,
                    x+(float)Math.Cos(a)*r*.72f,y+(float)Math.Sin(a)*r*.72f,
                    x+(float)Math.Cos(a)*r*1.12f,y+(float)Math.Sin(a)*r*1.12f);}
            }
            else if (kind == "menu")
                for (int i=-1;i<=1;i++)
                    g.DrawLine(pen,x-r,y+i*r*.65f,x+r,y+i*r*.65f);
            else if (kind == "collapse")
            {
                if(cancelMode)
                {
                    g.DrawLine(pen,x-r,y-r,x+r,y+r);
                    g.DrawLine(pen,x-r,y+r,x+r,y-r);
                }
                else
                {
                    g.DrawLine(pen,x-r,y,x+r,y);
                    if (!expanded) g.DrawLine(pen,x,y-r,x,y+r);
                }
            }
            else if (expanded)
            {
                g.DrawLine(pen,x,y+r,x,y-r);
                g.DrawLines(pen,new[] {
                    new PointF(x-r*.65f,y-r*.2f),new PointF(x,y-r),
                    new PointF(x+r*.65f,y-r*.2f)
                });
                g.DrawLine(pen,x-r,y+r*1.25f,x+r,y+r*1.25f);
            }
            else g.DrawPolygon(pen,new[] {
                new PointF(x,y-r),new PointF(x+r,y),
                new PointF(x,y+r),new PointF(x-r,y)
            });
        }
    }
}
