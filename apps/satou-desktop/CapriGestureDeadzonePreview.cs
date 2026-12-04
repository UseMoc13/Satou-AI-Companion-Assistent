using System;
using System.ComponentModel;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Globalization;
using System.Windows.Forms;

namespace Satou.Desktop;

// G19.1: pure schematic geometry intentionally matches the local Python
// thumb_inside_palm() algorithm. Nothing here reads camera frames, launches
// a gesture session, requests input access, or saves private landmarks.
internal static class CapriGestureDeadzoneGeometry
{
    internal const int MinimumPercent = 10;
    internal const int MaximumPercent = 200;
    internal const int DefaultPercent = 100;
    internal const float DepthMin = 0.18f;
    internal const float DepthMax = 0.87f;
    internal const float HalfWidth = 0.59f;

    internal static bool IsValid(int percent) =>
        percent >= MinimumPercent && percent <= MaximumPercent;

    internal static float WidthInPalmSpans(int percent)
    {
        if (!IsValid(percent))
            throw new ArgumentOutOfRangeException(nameof(percent));
        return 2f * HalfWidth * (percent / 100f);
    }

    internal static float HeightInPalmSpans(int percent)
    {
        if (!IsValid(percent))
            throw new ArgumentOutOfRangeException(nameof(percent));
        return (DepthMax - DepthMin) * percent / 100f;
    }

    internal static (float Min, float Max) DepthRange(int heightPercent)
    {
        if (!IsValid(heightPercent))
            throw new ArgumentOutOfRangeException(nameof(heightPercent));
        float center = (DepthMin + DepthMax) / 2f;
        float half = (DepthMax - DepthMin) / 2f * heightPercent / 100f;
        return (center - half, center + half);
    }

    // wrist = center of base of palm; middle = middle-finger MCP (joint 9).
    // The same rotation-independent coordinates as palm_preview_polygon().
    internal static PointF[] Polygon(PointF wrist, PointF middle,
                                   int percent, int heightPercent = 100)
    {
        if (!IsValid(percent))
            throw new ArgumentOutOfRangeException(nameof(percent));
        float dx = middle.X - wrist.X, dy = middle.Y - wrist.Y;
        float length = MathF.Sqrt(dx * dx + dy * dy);
        if (!float.IsFinite(length) || length < 0.01f)
            throw new ArgumentException("Invalid palm axis");
        float ux = dx / length, uy = dy / length;
        float half = HalfWidth * percent / 100f;
        var (depthMin, depthMax) = DepthRange(heightPercent);
        PointF P(float depth, float side) => new(
            wrist.X + length * (depth * ux - side * uy),
            wrist.Y + length * (depth * uy + side * ux));
        return new[] {
            P(depthMin, -half), P(depthMin, half),
            P(depthMax, half), P(depthMax, -half)
        };
    }
}

// Fully local Night City hand diagram. The camera may remain OFF. This visual
// updates immediately while the saved preference applies to the NEXT session.
internal sealed class CapriGestureDeadzonePreview : Control
{
    private int percent = CapriGestureDeadzoneGeometry.DefaultPercent;
    private int heightPercent = CapriGestureDeadzoneGeometry.DefaultPercent;

    // Set at runtime by the Capri Night City Settings spinner. Never
    // serialize this local visual state into WinForms designer code.
    [DesignerSerializationVisibility(DesignerSerializationVisibility.Hidden)]
    internal int DeadzonePercent
    {
        get => percent;
        set {
            if (!CapriGestureDeadzoneGeometry.IsValid(value))
                throw new ArgumentOutOfRangeException(nameof(value));
            if (percent == value) return;
            percent = value;
            Invalidate();
        }
    }

    [DesignerSerializationVisibility(DesignerSerializationVisibility.Hidden)]
    internal int DeadzoneHeightPercent
    {
        get => heightPercent;
        set {
            if (!CapriGestureDeadzoneGeometry.IsValid(value))
                throw new ArgumentOutOfRangeException(nameof(value));
            if (heightPercent == value) return;
            heightPercent = value;
            Invalidate();
        }
    }

    internal CapriGestureDeadzonePreview()
    {
        DoubleBuffered = true;
        SetStyle(ControlStyles.AllPaintingInWmPaint |
                 ControlStyles.OptimizedDoubleBuffer |
                 ControlStyles.UserPaint, true);
        Size = new Size(610, 236);
        BackColor = Color.FromArgb(20, 11, 30);
        ForeColor = Color.FromArgb(240, 212, 242);
        AccessibleName = "Visualisasi telapak dan deadzone jempol";
        AccessibleDescription =
            "Ilustrasi tangan lokal, bukan kamera. Area sian menunjukkan " +
            "batas jempol terlipat sesuai lebar dan tinggi yang dipilih.";
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.Clear(BackColor);
        if (Width < 50 || Height < 50) return;

        float scale = Math.Min((Width - 20f) / 610f,
                               (Height - 12f) / 236f);
        var state = g.Save();
        g.TranslateTransform((Width - 610f * scale) / 2f,
                             (Height - 236f * scale) / 2f);
        g.ScaleTransform(scale, scale);

        using var border = new Pen(Color.FromArgb(115, 243, 56, 152), 1f);
        g.DrawRectangle(border, 1, 1, 608, 233);
        using var grid = new Pen(Color.FromArgb(33, 130, 55, 145), 1f);
        for (int x = 25; x < 605; x += 25)
            g.DrawLine(grid, x, 4, x, 233);
        for (int y = 25; y < 233; y += 25)
            g.DrawLine(grid, 4, y, 607, y);

        // 21-point MediaPipe hands are not available while camera OFF.
        // A stylized hand is intentionally used instead of pretending to
        // depict live inferred landmarks or capturing frames in Settings.
        using var skin = new SolidBrush(Color.FromArgb(55, 116, 70, 143));
        using var outline = new Pen(Color.FromArgb(230, 192, 127, 213), 3f) {
            StartCap = LineCap.Round, EndCap = LineCap.Round,
            LineJoin = LineJoin.Round
        };
        using var hand = new GraphicsPath();
        hand.AddLines(new[] {
            new PointF(130, 220), new PointF(116, 184),
            new PointF(114, 131), new PointF(113, 91),
            new PointF(118, 68), new PointF(125, 93),
            new PointF(130, 117), new PointF(133, 59),
            new PointF(139, 38), new PointF(147, 60),
            new PointF(151, 115), new PointF(158, 47),
            new PointF(167, 30), new PointF(174, 48),
            new PointF(176, 117), new PointF(187, 71),
            new PointF(194, 63), new PointF(200, 84),
            new PointF(195, 143), new PointF(210, 165),
            new PointF(196, 196), new PointF(193, 220),
            new PointF(130, 220)
        });
        g.FillPath(skin, hand);
        g.DrawPath(outline, hand);
        using var thumbLine = new Pen(Color.FromArgb(230, 192, 127, 213), 9f) {
            StartCap = LineCap.Round, EndCap = LineCap.Round,
            LineJoin = LineJoin.Round
        };
        g.DrawLines(thumbLine, new[] {
            new PointF(116, 172), new PointF(81, 145),
            new PointF(61, 108)
        });
        // The cyan area is calculated from the same depth/width ratios
        // used by Python palm_preview_polygon() and thumb_inside_palm().
        var zone = CapriGestureDeadzoneGeometry.Polygon(
            new PointF(156, 219), new PointF(156, 128),
            percent, heightPercent);
        using var zoneFill = new SolidBrush(Color.FromArgb(85, 22, 218, 225));
        using var zoneEdge = new Pen(Color.FromArgb(52, 244, 238), 2.3f) {
            DashStyle = DashStyle.Dash
        };
        g.FillPolygon(zoneFill, zone);
        g.DrawPolygon(zoneEdge, zone);
        using var tip = new SolidBrush(Color.FromArgb(245, 52, 244, 238));
        g.FillEllipse(tip, 150, 121, 12, 12);

        using var headline = new Font("Segoe UI", 11f, FontStyle.Bold);
        using var small = new Font("Segoe UI", 8.5f);
        using var large = new Font("Segoe UI", 19f, FontStyle.Bold);
        using var cyan = new SolidBrush(Color.FromArgb(52, 244, 238));
        using var pale = new SolidBrush(Color.FromArgb(226, 189, 214));
        using var muted = new SolidBrush(Color.FromArgb(175, 145, 176));
        g.DrawString("PALM / THUMB DEADZONE", headline, pale, 255, 26);
        g.DrawString("W " + percent.ToString(CultureInfo.InvariantCulture) +
                     "%  |  H " + heightPercent.ToString(CultureInfo.InvariantCulture) + "%",
                     large, cyan, 257, 63);
        float widthRatio = CapriGestureDeadzoneGeometry.WidthInPalmSpans(percent);
        float heightRatio = CapriGestureDeadzoneGeometry.HeightInPalmSpans(heightPercent);
        g.DrawString("Lebar zona: " + widthRatio.ToString("0.00",
                     CultureInfo.InvariantCulture) + " × span telapak",
                     small, pale, 258, 114);
        g.DrawString("Tinggi zona: " + heightRatio.ToString("0.00",
                     CultureInfo.InvariantCulture) + " × span telapak",
                     small, pale, 258, 137);
        g.DrawString("Sian: area jempol dianggap terlipat",
                     small, pale, 258, 160);
        g.DrawString("Visual skematis • kamera tetap OFF",
                     small, muted, 258, 183);
        g.DrawString("Simpan untuk sesi gesture berikutnya",
                     small, muted, 258, 204);
        g.Restore(state);
    }
}
