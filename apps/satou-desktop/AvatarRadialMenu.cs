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
    private const int WsExLayered = 0x00080000;
    private static readonly string[] Labels = {
        "POSE", "TOOLS", "PLAN", "CHAT", "CHARACTER", "SETTINGS"
    };
    // Built-in Unicode marks, no external art dependencies.
    private static readonly string[] CategoryGlyphs = {
        "✦", "⚒", "▦", "◉", "★", "⚙"
    };

    private readonly System.Windows.Forms.Timer pointerPoll = new() { Interval = 16 };
    private readonly Action<AvatarRadialCategory, Point> selectCategory;
    private readonly Point pressPoint;
    private readonly Point centerOnScreen;
    private readonly int outerRadius;
    private readonly int innerRadius;
    private readonly int movementThreshold;
    private readonly float scale;
    private readonly RadialMenuPreferences preferences;
    private readonly RadialLayeredSurface surface = new();
    // UI-R4: shapes are baseline hit areas; animated paint does not mutate them.
    private readonly GraphicsPath[]? shatterHitPaths;
    private bool completed;
    private AvatarRadialCategory? hovering;
    private long hoverStartedAt;

    internal AvatarRadialMenu(Point press, Point visualCenter, int avatarDiameter,
        int sourceDpi, RadialMenuPreferences visualPreferences,
        Action<AvatarRadialCategory, Point> onSelection)
    {
        if (!visualPreferences.Valid) throw new ArgumentException("Radial settings invalid");
        preferences = visualPreferences;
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
        int ornamentPadding = preferences.Theme switch {
            "normal" => 8, "persona_shatter" => 100, _ => 23
        };
        int paddedRadius = outerRadius + (int)Math.Round(ornamentPadding * scale);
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
        // This is a per-pixel layered surface. Neither TransparencyKey nor
        // Form.Opacity can express independent ring and center opacity.
        Bounds = new Rectangle(
            centerOnScreen.X - paddedRadius, centerOnScreen.Y - paddedRadius,
            2 * paddedRadius, 2 * paddedRadius);
        if (preferences.Theme == "persona_shatter")
        {
            shatterHitPaths = new GraphicsPath[AvatarRadialPolicy.Sectors.Length];
            var localCenter = new PointF(paddedRadius, paddedRadius);
            for (int i = 0; i < shatterHitPaths.Length; i++)
                shatterHitPaths[i] = PersonaShatterGeometry.CreateSlice(
                    localCenter, innerRadius, outerRadius, scale, i);
        }
        SetStyle(ControlStyles.Opaque | ControlStyles.AllPaintingInWmPaint |
                 ControlStyles.UserPaint, true);

        pointerPoll.Tick += (_, _) => {
            if (IsDisposed || completed) return;
            Point pointer = Control.MousePosition;
            if ((Control.MouseButtons & MouseButtons.Right) == 0)
                Complete(pointer);
            else {
                UpdateHover(pointer);
                // Animate the selected wedge for only 150ms. No continuous
                // redraw while idle, and never change the hit-test geometry.
                if (preferences.Theme != "normal" && hovering.HasValue &&
                    Environment.TickCount64 - hoverStartedAt < 150)
                    if (!RenderNow()) Cancel();
            }
        };
        Shown += (_, _) => pointerPoll.Start();
    }

    protected override bool ShowWithoutActivation => true;

    protected override CreateParams CreateParams
    {
        get
        {
            var parameters = base.CreateParams;
            parameters.ExStyle |= WsExTransparent | WsExNoActivate | WsExToolWindow |
                WsExLayered;
            return parameters;
        }
    }

    private AvatarRadialCategory? Candidate(Point pointer)
    {
        if (!AvatarRadialPolicy.HasMoved(pressPoint, pointer, movementThreshold))
            return null;
        if (preferences.Theme == "persona_shatter" && shatterHitPaths != null)
        {
            // The polygon and the visible menu item are the same silhouette.
            // Blank gaps, decorative shards and avatar core cancel selection.
            var local = new PointF(pointer.X - Bounds.Left, pointer.Y - Bounds.Top);
            int hit = PersonaShatterGeometry.HitTest(local, shatterHitPaths);
            return hit < 0 ? null : AvatarRadialPolicy.Sectors[hit];
        }
        return AvatarRadialPolicy.HitTest(pointer, centerOnScreen, innerRadius, outerRadius);
    }

    private void UpdateHover(Point pointer)
    {
        var next = Candidate(pointer);
        if (hovering == next) return;
        hovering = next;
        hoverStartedAt = Environment.TickCount64;
        if (!RenderNow()) Cancel();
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
            if (shatterHitPaths != null)
                foreach (var shape in shatterHitPaths) shape.Dispose();
            surface.Dispose();
        }
        base.Dispose(disposing);
    }

    // Pre-render on the UI thread before Show(): a failed layered update
    // must never create an uninitialized opaque Windows window.
    internal bool RenderNow() => !completed && surface.Render(this, DrawFrame);

    protected override void OnPaintBackground(PaintEventArgs e) { }
    protected override void OnPaint(PaintEventArgs e) { }

    private void DrawFrame(Graphics g)
    {
        int cx = ClientSize.Width / 2, cy = ClientSize.Height / 2;
        if (preferences.Theme == "persona_shatter")
        {
            DrawShatterFrame(g, cx, cy);
            return;
        }
        if (preferences.Theme is "persona" or "cyberpunk")
        {
            DrawGraphicFrame(g, cx, cy);
            return;
        }
        var outerCircle = new RectangleF(cx - outerRadius, cy - outerRadius,
                                         2 * outerRadius, 2 * outerRadius);
        var innerCircle = new RectangleF(cx - innerRadius, cy - innerRadius,
                                         2 * innerRadius, 2 * innerRadius);
        float stroke = Math.Max(1f, 1.3f * scale);
        using var segmentBorder = new Pen(Color.FromArgb(103, 115, 142), stroke);
        // These are true per-pixel alpha values in a premultiplied DIB;
        // labels/borders are rendered separately at full readability.
        int outerAlpha = (int)Math.Round(preferences.OuterOpacityPercent * 255 / 100.0);
        int innerAlpha = (int)Math.Round(preferences.InnerOpacityPercent * 255 / 100.0);
        using var background = new SolidBrush(Color.FromArgb(outerAlpha, 34, 39, 52));
        using var active = new SolidBrush(Color.FromArgb(outerAlpha, 69, 112, 197));
        using var center = new SolidBrush(Color.FromArgb(innerAlpha, 19, 23, 34));
        using var ink = new SolidBrush(Color.FromArgb(235, 237, 248));
        using var highlight = new SolidBrush(Color.White);
        using var textFont = new Font("Segoe UI", Math.Max(8.5f, 11.5f * scale),
                                      FontStyle.Bold, GraphicsUnit.Pixel);
        using var labelFormat = new StringFormat {
            Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center,
            FormatFlags = StringFormatFlags.NoWrap, Trimming = StringTrimming.EllipsisCharacter
        };
        if (innerAlpha > 0) g.FillEllipse(center, innerCircle);
        for (int index = 0; index < AvatarRadialPolicy.Sectors.Length; index++)
        {
            float start = -120 + 60 * index;
            var selected = hovering == AvatarRadialPolicy.Sectors[index];
            // Closed annular sector: only ring pixels are painted here.
            // The layered ARGB center shows the avatar when its alpha is 0.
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
            g.DrawString(Labels[index], textFont,
                selected ? highlight : ink, rectangle, labelFormat);
        }
        // The center is transparent by default (0% inner opacity).
        // Releasing there still cancels via HitTest, without auto-action.
    }

    private static PointF Polar(int cx, int cy, float radius, float degrees)
    {
        double radians = degrees * Math.PI / 180;
        return new PointF(cx + radius * (float)Math.Cos(radians),
                          cy + radius * (float)Math.Sin(radians));
    }


    // UI-R4: unlike a classic circular pie, every visible category is a
    // discrete jagged polygonal blade. Labels reuse the R3B vector artist
    // language; interaction reads stable precomputed polygon hit areas.
    private void DrawShatterFrame(Graphics g, int cx, int cy)
    {
        var center = new PointF(cx, cy);
        int outerAlpha = (int)Math.Round(
            preferences.OuterOpacityPercent * 255 / 100.0);
        int coreAlpha = (int)Math.Round(
            preferences.InnerOpacityPercent * 255 / 100.0);
        Color red = Color.FromArgb(255, 22, 67);
        g.SmoothingMode = SmoothingMode.AntiAlias;

        // The explosion is deliberately decorative, not an actionable
        // pointer area. Keep the tips inside the layered overlay margins.
        for (int n = 0; n < 26; n++)
        {
            float angle = -153 + n * 14.2f;
            float root = outerRadius + (n % 3 == 0 ? 28f : 18f) * scale;
            float tip = outerRadius + (n % 4 == 0 ? 92f :
                n % 3 == 0 ? 73f : 48f) * scale;
            var triangle = new[] {
                Polar(cx, cy, root, angle - 1.9f),
                Polar(cx, cy, tip, angle + (n % 2 == 0 ? -1.9f : 2.1f)),
                Polar(cx, cy, root, angle + 2.8f)
            };
            using var spike = new SolidBrush(Color.FromArgb(
                Math.Min(outerAlpha, n % 4 == 0 ? 185 : 115), red));
            g.FillPolygon(spike, triangle);
        }

        using var baseFill = new SolidBrush(Color.FromArgb(
            outerAlpha, 12, 10, 18));
        using var hoverFill = new SolidBrush(Color.FromArgb(
            outerAlpha, 238, 233, 240));
        using var stipple = new HatchBrush(HatchStyle.Percent10,
            Color.FromArgb(Math.Min(outerAlpha, 120), red),
            Color.Transparent);
        using var edge = new Pen(Color.FromArgb(235, red),
            Math.Max(1.3f, 2.1f * scale));
        using var hotEdge = new Pen(Color.FromArgb(240, Color.White),
            Math.Max(1.7f, 2.5f * scale));
        using var coreFill = new SolidBrush(Color.FromArgb(
            coreAlpha, 9, 8, 16));

        for (int i = 0; i < AvatarRadialPolicy.Sectors.Length; i++)
        {
            bool over = hovering == AvatarRadialPolicy.Sectors[i];
            float ease = over
                ? (float)Math.Clamp((Environment.TickCount64 -
                    hoverStartedAt) / 145.0, 0, 1)
                : 0f;
            ease = ease * ease * (3f - 2f * ease);
            using var blade = PersonaShatterGeometry.CreateSlice(center,
                innerRadius, outerRadius, scale, i,
                hoverExtension: 10f * scale * ease);
            g.FillPath(over ? hoverFill : baseFill, blade);
            if (!over) g.FillPath(stipple, blade);
            g.DrawPath(over ? hotEdge : edge, blade);

            // Asymmetric white speed marks sharpen each blade visually.
            float mid = -90f + i * 60f;
            PointF a = Polar(cx, cy, outerRadius + 19f * scale, mid - 7f);
            PointF b = Polar(cx, cy,
                outerRadius + (over ? 52f : 42f) * scale, mid - 7f);
            using var speedMark = new Pen(over ? Color.Black : Color.White,
                Math.Max(1.5f, 2.2f * scale));
            g.DrawLine(speedMark, a, b);

            // The normal R3B typography also renders on each blade.
            // Its plate is rotated along the outer tangent and clipped
            // against the real polygon (never into the avatar core).
            float labelRadius = innerRadius +
                (outerRadius - innerRadius) * .84f + 8f * scale;
            PointF anchor = Polar(cx, cy, labelRadius, mid);
            DrawGraphicLabel(g, blade, i, anchor, ease,
                persona: true, accent: red);
        }

        // A faint optional center is allowed, but it is NEVER a hit area.
        if (coreAlpha > 0)
            g.FillEllipse(coreFill, cx - innerRadius, cy - innerRadius,
                innerRadius * 2, innerRadius * 2);
        // No circular border: the shattered silhouette must feel open and
        // asymmetric, while the avatar stays fully visible by default.
    }

    // UI-R3B: original vector typography. Off-axis, thick, outlined labels
    // with layered die-cut plates borrow a *design language*, not game assets.
    // Label rotation/size only affect rendering, never the category hit test.
    private void DrawGraphicLabel(Graphics g, GraphicsPath wedge, int index,
        PointF position, float ease, bool persona, Color accent)
    {
        // Keep long names readable and well inside the 60-degree sectors.
        float rawFont = persona
            ? index switch { 4 => 15.8f, 5 => 17.3f, _ => 21f }
            : index switch { 4 => 14.1f, 5 => 15.5f, _ => 18f };
        float boost = 1f + .11f * ease;
        float fontSize = Math.Max(9.5f, rawFont * scale * boost);
        float plateWidth = (index switch {
            4 => 153f, 5 => 145f, _ => 121f }) * scale * boost;
        float plateHeight = (persona ? 41f : 35f) * scale * boost;
        // Side sectors need near-tangential text: a horizontal 153px
        // CHARACTER plate would intersect the inner hole when painted
        // at radius (inner+40). The tilt is intentionally large at the
        // four sides, and restrained at top/bottom for readability.
        float tilt = persona
            ? (index switch { 0 => -9f, 1 => 48f, 2 => -48f,
                               3 => 8f, 4 => 48f, _ => -48f })
            : (index switch { 0 => 0f, 1 => 52f, 2 => -52f,
                               3 => 0f, 4 => 52f, _ => -52f });
        bool inverted = ease > .65f;

        var saved = g.Save();
        // No part of a tilted label may paint over the avatar's clear center
        // or the neighboring sector's words. No new hit-test surfaces exist.
        g.SetClip(wedge, CombineMode.Intersect);
        g.TranslateTransform(position.X, position.Y);
        g.RotateTransform(tilt);
        g.SmoothingMode = SmoothingMode.AntiAlias;

        float left = -plateWidth / 2, top = -plateHeight / 2;
        float cut = 9f * scale;
        PointF[] labelPlate = {
            new(left + cut, top),
            new(left + plateWidth, top - 2.5f * scale),
            new(left + plateWidth - 4f * scale, top + plateHeight - 3f * scale),
            new(left, top + plateHeight)
        };
        PointF[] redBackplate = {
            new(labelPlate[0].X + 4f * scale, labelPlate[0].Y + 5f * scale),
            new(labelPlate[1].X + 6f * scale, labelPlate[1].Y + 5f * scale),
            new(labelPlate[2].X + 6f * scale, labelPlate[2].Y + 7f * scale),
            new(labelPlate[3].X + 3f * scale, labelPlate[3].Y + 5f * scale)
        };
        using var accentPlate = new SolidBrush(Color.FromArgb(
            persona ? 240 : 205, accent));
        using var plate = new SolidBrush(inverted && persona
            ? Color.FromArgb(250, 252, 249, 245)
            : Color.FromArgb(243, 6, 7, 15));
        using var whiteEdge = new Pen(inverted && persona
            ? Color.FromArgb(245, 9, 10, 18)
            : Color.FromArgb(230, 240, 241, 245),
            Math.Max(1f, 1.25f * scale));
        g.FillPolygon(accentPlate, redBackplate);
        g.FillPolygon(plate, labelPlate);
        g.DrawPolygon(whiteEdge, labelPlate);

        // A short diagonal registration mark gives each label personality
        // while preserving the center of the type for the actual command.
        using var slash = new Pen(inverted && persona
            ? Color.FromArgb(15, 16, 24) : accent,
            Math.Max(2f, 3f * scale));
        g.DrawLine(slash, left + 7 * scale, top + 5 * scale,
            left + 3 * scale, top + plateHeight - 7 * scale);

        // Outline text as vector paths to avoid the weak small caption look.
        // Arial Bold Italic is available on Windows without shipping fonts;
        // Cyberpunk uses a compact Bold variant of the same fallback family.
        using var font = new Font("Arial", fontSize,
            persona ? FontStyle.Bold | FontStyle.Italic : FontStyle.Bold,
            GraphicsUnit.Pixel);
        using var textPath = new GraphicsPath();
        using var typeFormat = (StringFormat)StringFormat.GenericTypographic.Clone();
        typeFormat.FormatFlags |= StringFormatFlags.NoWrap;
        textPath.AddString(Labels[index], font.FontFamily,
            (int)font.Style, font.Size, new PointF(0, 0), typeFormat);
        RectangleF bounds = textPath.GetBounds();
        float maxWidth = plateWidth - 18f * scale;
        float maxHeight = plateHeight - 13f * scale;
        float fit = Math.Min(1f, Math.Min(
            maxWidth / Math.Max(1f, bounds.Width),
            maxHeight / Math.Max(1f, bounds.Height)));
        // Explicit affine map: scale the glyphs around their measured
        // center. This does not depend on prepend/append matrix order.
        using (var centered = new Matrix(fit, 0, 0, fit,
            -(bounds.X + bounds.Width / 2f) * fit,
            -(bounds.Y + bounds.Height / 2f) * fit))
            textPath.Transform(centered);

        using var shadowPath = (GraphicsPath)textPath.Clone();
        using (var offset = new Matrix())
        {
            offset.Translate(1.7f * scale, 2.1f * scale);
            shadowPath.Transform(offset);
        }
        using var shadowBrush = new SolidBrush(inverted && persona
            ? Color.FromArgb(190, accent)
            : Color.FromArgb(215, 1, 1, 7));
        using var typeBrush = new SolidBrush(inverted && persona
            ? Color.FromArgb(9, 10, 17) : Color.White);
        using var typeStroke = new Pen(inverted && persona
            ? Color.FromArgb(230, accent)
            : Color.FromArgb(230, 2, 3, 9),
            Math.Max(1.0f, 1.35f * scale));
        g.FillPath(shadowBrush, shadowPath);
        g.FillPath(typeBrush, textPath);
        g.DrawPath(typeStroke, textPath);

        // Tiny sticker index/glyph is attached to the label, not drifting
        // near the ring outline as in the initial UI-R3 screenshot.
        using var stampFont = new Font(
            persona ? "Arial" : "Segoe UI Symbol",
            Math.Max(8f, 10f * scale), FontStyle.Bold, GraphicsUnit.Pixel);
        using var stampBrush = new SolidBrush(inverted && persona
            ? Color.FromArgb(14, 16, 24) : Color.FromArgb(255, accent));
        using var stampFormat = new StringFormat {
            Alignment = StringAlignment.Far, LineAlignment = StringAlignment.Near,
            FormatFlags = StringFormatFlags.NoWrap
        };
        var stampBounds = new RectangleF(
            left + plateWidth - 33f * scale,
            top + 2f * scale, 25f * scale, 13f * scale);
        string stamp = persona ? (index + 1).ToString("00")
                               : CategoryGlyphs[index];
        g.DrawString(stamp, stampFont, stampBrush, stampBounds, stampFormat);
        g.Restore(saved);
    }

    // Original vector language inspired by angular action-game UI:
    // no game artwork, trademarks, sprite copies or external assets.
    // Draw everything in the same bounded, premultiplied ARGB layered DIB.
    private void DrawGraphicFrame(Graphics g, int cx, int cy)
    {
        bool persona = preferences.Theme == "persona";
        int alpha = (int)Math.Round(preferences.OuterOpacityPercent * 255 / 100.0);
        int innerAlpha = (int)Math.Round(preferences.InnerOpacityPercent * 255 / 100.0);
        Color accent = persona ? Color.FromArgb(255, 18, 66)
                               : Color.FromArgb(0, 225, 242);
        Color secondary = persona ? Color.White
                                  : Color.FromArgb(255, 64, 192);
        using var dark = new SolidBrush(Color.FromArgb(alpha, 16, 15, 23));
        using var hot = new SolidBrush(Color.FromArgb(alpha, accent));
        using var hotOutline = new Pen(Color.FromArgb(225, accent), Math.Max(1.1f, 2f * scale));
        using var whiteBorder = new Pen(Color.FromArgb(235, secondary), Math.Max(1.1f, 1.7f * scale));
        using var darkBorder = new Pen(Color.FromArgb(210, 5, 6, 14), Math.Max(2f, 3f * scale));
        using var texture = new HatchBrush(HatchStyle.Percent10,
            Color.FromArgb(persona ? 100 : 90, accent), Color.Transparent);
        using var centerFill = new SolidBrush(Color.FromArgb(innerAlpha, 14, 13, 22));
        using var centerBorder = new Pen(Color.FromArgb(190, accent), Math.Max(1, 2f * scale));
        // Small original red/neon bursts sit outside the actionable annulus.
        // These are decorative only; pointer classification stays unchanged.
        for (int i = 0; i < 18; i++)
        {
            float angle = -120 + i * 23;
            float tip = outerRadius + (i % 3 == 0 ? 21f : 12f) * scale;
            PointF[] shard = {
                Polar(cx, cy, outerRadius - 3f * scale, angle - 2.2f),
                Polar(cx, cy, tip, angle + (i % 2 == 0 ? -3f : 3f)),
                Polar(cx, cy, outerRadius - 2f * scale, angle + 2.2f)
            };
            using var shardBrush = new SolidBrush(Color.FromArgb(
                Math.Min(alpha, i % 3 == 0 ? 210 : 115), accent));
            g.FillPolygon(shardBrush, shard);
        }

        for (int i = 0; i < AvatarRadialPolicy.Sectors.Length; i++)
        {
            bool over = hovering == AvatarRadialPolicy.Sectors[i];
            float eased = over
                ? (float)Math.Clamp((Environment.TickCount64 - hoverStartedAt) / 145.0, 0, 1)
                : 0f;
            eased = eased * eased * (3f - 2f * eased);
            float bump = (3f + 7f * eased) * scale;
            float start = -120f + 60f * i;
            // Jagged, asymmetric outer silhouette; inner arc remains a
            // perfect circular hole to avoid drawing over the avatar.
            using var wedge = new GraphicsPath();
            var corners = new[] {
                Polar(cx, cy, outerRadius + (over ? bump : 0), start + 0.4f),
                Polar(cx, cy, outerRadius + (over ? bump : 0) + 3 * scale, start + 8f),
                Polar(cx, cy, outerRadius + (over ? bump : 0) - 4 * scale, start + 24f),
                Polar(cx, cy, outerRadius + (over ? bump : 0) + 4 * scale, start + 39f),
                Polar(cx, cy, outerRadius + (over ? bump : 0) - 1 * scale, start + 59.6f)
            };
            wedge.AddLines(corners);
            // GraphicsPath's last arc returns from end to start of the
            // segment along the INNER radius, preserving the open center.
            var innerCircle = new RectangleF(cx - innerRadius, cy - innerRadius,
                2 * innerRadius, 2 * innerRadius);
            wedge.AddArc(innerCircle, start + 60, -60);
            wedge.CloseFigure();
            g.FillPath(over ? hot : dark, wedge);
            if (!over) g.FillPath(texture, wedge);
            g.DrawPath(darkBorder, wedge);
            g.DrawPath(over ? whiteBorder : hotOutline, wedge);

            float mid = -90 + i * 60;
            float labelRadius = innerRadius + (outerRadius - innerRadius) * .53f;
            PointF labelPoint = Polar(cx, cy, labelRadius, mid);
            DrawGraphicLabel(g, wedge, i, labelPoint, eased, persona, accent);
            if (over)
            {
                using var slash = new Pen(Color.White, Math.Max(1.5f, 2.2f * scale));
                PointF a = Polar(cx, cy, outerRadius + bump - 4f * scale, mid - 11f);
                PointF b = Polar(cx, cy, outerRadius + bump + 6f * scale, mid - 11f);
                g.DrawLine(slash, a, b);
            }
        }
        // The original avatar and desktop stay visible by default (0%).
        if (innerAlpha > 0)
            g.FillEllipse(centerFill, cx - innerRadius, cy - innerRadius,
                2 * innerRadius, 2 * innerRadius);
        g.DrawEllipse(centerBorder, cx - innerRadius, cy - innerRadius,
            2 * innerRadius, 2 * innerRadius);
    }
}
