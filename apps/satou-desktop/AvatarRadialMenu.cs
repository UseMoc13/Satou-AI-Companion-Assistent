using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// UI-R1: presentation-only categories, not permission grants or tool IDs.
internal enum AvatarRadialCategory
{
    Pose, Tools, Productivity, ChatVoice, Character, Settings
}

internal static class AvatarRadialPolicy
{
    // Clockwise from the 12 o'clock position.
    internal static readonly AvatarRadialCategory[] Sectors = {
        AvatarRadialCategory.Pose,
        AvatarRadialCategory.Tools,
        AvatarRadialCategory.Productivity,
        AvatarRadialCategory.ChatVoice,
        AvatarRadialCategory.Character,
        AvatarRadialCategory.Settings
    };

    internal static AvatarRadialCategory? HitTest(
        Point pointer, Point center, int innerRadius, int outerRadius)
    {
        double dx = pointer.X - (double)center.X;
        double dy = pointer.Y - (double)center.Y;
        double distance = Math.Sqrt(dx * dx + dy * dy);
        if (distance < innerRadius || distance > outerRadius) return null;
        // On the Windows screen Y increases downward. Top is slot zero.
        double degrees = (Math.Atan2(dy, dx) * 180.0 / Math.PI + 450.0) % 360.0;
        int index = (int)Math.Floor(((degrees + 30.0) % 360.0) / 60.0);
        return Sectors[index];
    }

    internal static Point ClampCenter(Point desired, Rectangle area, int margin)
    {
        int minX = area.Left + margin, maxX = area.Right - margin;
        int minY = area.Top + margin, maxY = area.Bottom - margin;
        return new Point(
            maxX >= minX ? Math.Clamp(desired.X, minX, maxX) : area.Left + area.Width / 2,
            maxY >= minY ? Math.Clamp(desired.Y, minY, maxY) : area.Top + area.Height / 2);
    }

    internal static bool HasMoved(Point initial, Point current, int threshold)
    {
        long dx = (long)current.X - initial.X;
        long dy = (long)current.Y - initial.Y;
        return dx * dx + dy * dy >= (long)threshold * threshold;
    }
}

/// <summary>
/// Click-through radial HUD. The avatar keeps the mouse gesture and this
/// window only reads the physical pointer. Mouse release, including outside
/// the avatar window, is observed by a short-lived UI-thread timer.
/// </summary>
internal sealed class AvatarRadialMenu : Form
{
    private const int WsExTransparent = 0x00000020;
    private const int WsExNoActivate = 0x08000000;
    private const int WsExToolWindow = 0x00000080;

    private static readonly Color Key = Color.FromArgb(2, 3, 7);
    private static readonly string[] Labels = {
        "POSE", "TOOLS", "PLAN", "CHAT", "CHARACTER", "SETTINGS"
    };

    private readonly System.Windows.Forms.Timer pointerPoll = new() { Interval = 16 };
    private readonly Action<AvatarRadialCategory, Point> selectCategory;
    private readonly Point pressPoint;
    private readonly Point centerOnScreen;
    private readonly int outerRadius;
    private readonly int innerRadius;
    private readonly int movementThreshold;
    private readonly float scale;
    private bool completed;
    private AvatarRadialCategory? hovering;

    internal AvatarRadialMenu(Point press, Point visualCenter, int avatarDiameter,
        int sourceDpi, Action<AvatarRadialCategory, Point> onSelection)
    {
        selectCategory = onSelection;
        pressPoint = press;
        var work = Screen.FromPoint(visualCenter).WorkingArea;
        // Enclose the character in the transparent hole. Dock invocation
        // uses a smaller neutral hole because no avatar is under its cursor.
        float dpiScale = Math.Clamp(sourceDpi / 96f, .75f, 2.1f);
        float fit = (Math.Min(work.Width, work.Height) - 24) / 390f;
        scale = Math.Clamp(Math.Min(dpiScale, fit), .50f, 2.1f);
        int holeFromAvatar = avatarDiameter > 0
            ? (int)Math.Round(avatarDiameter * .47f)
            : (int)Math.Round(55 * scale);
        int minHole = Math.Max(22, (int)Math.Round(50 * scale));
        int maxHole = Math.Max(minHole, (int)Math.Round(145 * scale));
        innerRadius = Math.Clamp(holeFromAvatar, minHole, maxHole);
        outerRadius = innerRadius + (int)Math.Round(75 * scale);
        movementThreshold = (int)Math.Round(24 * scale);
        int paddedRadius = outerRadius + (int)Math.Round(8 * scale);
        var fitted = AvatarRadialPolicy.ClampCenter(visualCenter, work, paddedRadius);
        // Keep the avatar inside its own hole near taskbars/edges. At an
        // extreme corner, some outer ring may be clipped rather than
        // covering the avatar with an off-center opaque circle.
        int maxShift = avatarDiameter > 0 ? (int)(innerRadius * .65f) : paddedRadius;
        centerOnScreen = new Point(
            Math.Clamp(fitted.X, visualCenter.X - maxShift, visualCenter.X + maxShift),
            Math.Clamp(fitted.Y, visualCenter.Y - maxShift, visualCenter.Y + maxShift));
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        AutoScaleMode = AutoScaleMode.None;
        TopMost = true;
        BackColor = Key;
        TransparencyKey = Key;
        Bounds = new Rectangle(
            centerOnScreen.X - paddedRadius, centerOnScreen.Y - paddedRadius,
            2 * paddedRadius, 2 * paddedRadius);
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint |
                 ControlStyles.OptimizedDoubleBuffer, true);

        pointerPoll.Tick += (_, _) => {
            if (IsDisposed || completed) return;
            Point pointer = Control.MousePosition;
            if ((Control.MouseButtons & MouseButtons.Right) == 0)
                Complete(pointer);
            else UpdateHover(pointer);
        };
        Shown += (_, _) => pointerPoll.Start();
    }

    protected override bool ShowWithoutActivation => true;

    protected override CreateParams CreateParams
    {
        get
        {
            var parameters = base.CreateParams;
            parameters.ExStyle |= WsExTransparent | WsExNoActivate | WsExToolWindow;
            return parameters;
        }
    }

    private AvatarRadialCategory? Candidate(Point pointer)
    {
        if (!AvatarRadialPolicy.HasMoved(pressPoint, pointer, movementThreshold))
            return null;
        return AvatarRadialPolicy.HitTest(pointer, centerOnScreen, innerRadius, outerRadius);
    }

    private void UpdateHover(Point pointer)
    {
        var next = Candidate(pointer);
        if (hovering == next) return;
        hovering = next;
        Invalidate();
    }

    internal void Complete(Point pointer)
    {
        if (completed) return;
        completed = true;
        pointerPoll.Stop();
        var category = Candidate(pointer);
        Hide();
        Close();
        if (category.HasValue)
            selectCategory(category.Value, pointer);
    }

    internal void Cancel()
    {
        if (completed) return;
        completed = true;
        pointerPoll.Stop();
        Hide();
        Close();
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            pointerPoll.Stop();
            pointerPoll.Dispose();
        }
        base.Dispose(disposing);
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        int cx = ClientSize.Width / 2, cy = ClientSize.Height / 2;
        var outerCircle = new RectangleF(cx - outerRadius, cy - outerRadius,
                                         2 * outerRadius, 2 * outerRadius);
        var innerCircle = new RectangleF(cx - innerRadius, cy - innerRadius,
                                         2 * innerRadius, 2 * innerRadius);
        float stroke = Math.Max(1f, 1.3f * scale);
        using var segmentBorder = new Pen(Color.FromArgb(103, 115, 142), stroke);
        using var background = new SolidBrush(Color.FromArgb(34, 39, 52));
        using var active = new SolidBrush(Color.FromArgb(69, 112, 197));
        using var textFont = new Font("Segoe UI", Math.Max(8.5f, 11.5f * scale),
                                      FontStyle.Bold, GraphicsUnit.Pixel);
        for (int index = 0; index < AvatarRadialPolicy.Sectors.Length; index++)
        {
            float start = -120 + 60 * index;
            var selected = hovering == AvatarRadialPolicy.Sectors[index];
            // Closed annular sector: paint the ring itself, never paint the
            // center with an opaque disc. TransparencyKey exposes avatar art.
            using var path = new GraphicsPath();
            path.AddArc(outerCircle, start, 60);
            path.AddArc(innerCircle, start + 60, -60);
            path.CloseFigure();
            g.FillPath(selected ? active : background, path);
            g.DrawPath(segmentBorder, path);

            double theta = (-90 + 60 * index) * Math.PI / 180.0;
            float distance = (innerRadius + outerRadius) / 2f;
            int px = cx + (int)Math.Round(Math.Cos(theta) * distance);
            int py = cy + (int)Math.Round(Math.Sin(theta) * distance);
            int labelWidth = (int)Math.Round(104 * scale);
            int labelHeight = (int)Math.Round(27 * scale);
            var rectangle = new Rectangle(px - labelWidth / 2, py - labelHeight / 2,
                                          labelWidth, labelHeight);
            TextRenderer.DrawText(g, Labels[index], textFont, rectangle,
                selected ? Color.White : Color.FromArgb(230, 237, 248),
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter |
                TextFormatFlags.SingleLine | TextFormatFlags.NoPrefix);
        }
        // Center remains the transparent form key. Releasing here still
        // cancels via HitTest without hiding the character under "BATAL".
    }
}
