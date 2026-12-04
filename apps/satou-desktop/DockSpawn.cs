using System;
using System.Drawing;

namespace Satou.Desktop;

// Pure deterministic placement: the requested side is preferred but never
// takes priority over keeping a full avatar within a monitor's work area.
internal sealed record DockSpawnResult(Point Position, string Side);

internal static class DockSpawn
{
    internal static DockSpawnResult Resolve(Rectangle dock, Size avatar,
        Rectangle workingArea, string side, string orientation, int gap = 6)
    {
        if (avatar.Width <= 0 || avatar.Height <= 0 ||
            workingArea.Width <= 0 || workingArea.Height <= 0)
            throw new ArgumentOutOfRangeException(nameof(avatar));
        if (side is not ("auto" or "top" or "bottom" or "left" or "right"))
            throw new ArgumentException("Unsupported spawn side.", nameof(side));

        string first = side == "auto"
            ? orientation == "vertical" ? "left" : "top"
            : side;
        string[] order = first switch
        {
            "top" => new[] { "top", "bottom", "left", "right" },
            "bottom" => new[] { "bottom", "top", "left", "right" },
            "left" => new[] { "left", "right", "top", "bottom" },
            _ => new[] { "right", "left", "top", "bottom" }
        };
        gap = Math.Clamp(gap, 0, 64);
        Point Candidate(string candidate) => candidate switch
        {
            "top" => new Point(dock.Left + (dock.Width - avatar.Width) / 2,
                dock.Top - avatar.Height - gap),
            "bottom" => new Point(dock.Left + (dock.Width - avatar.Width) / 2,
                dock.Bottom + gap),
            "left" => new Point(dock.Left - avatar.Width - gap,
                dock.Top + (dock.Height - avatar.Height) / 2),
            _ => new Point(dock.Right + gap,
                dock.Top + (dock.Height - avatar.Height) / 2)
        };
        Point Clamp(Point point) => new(
            Math.Clamp(point.X, workingArea.Left,
                Math.Max(workingArea.Left, workingArea.Right - avatar.Width)),
            Math.Clamp(point.Y, workingArea.Top,
                Math.Max(workingArea.Top, workingArea.Bottom - avatar.Height)));

        foreach (var candidate in order)
        {
            var pos = Candidate(candidate);
            if (workingArea.Contains(new Rectangle(pos, avatar)))
                return new DockSpawnResult(pos, candidate);
        }

        // Small work areas cannot accommodate an entire avatar on any side.
        // Pick the clamped position that minimizes overlap with the dock,
        // breaking ties by movement from the requested side.
        long bestScore = long.MaxValue;
        DockSpawnResult? best = null;
        foreach (var candidate in order)
        {
            var expected = Candidate(candidate);
            var clamped = Clamp(expected);
            var avatarRect = new Rectangle(clamped, avatar);
            var intersection = Rectangle.Intersect(avatarRect, dock);
            long overlap = (long)intersection.Width * intersection.Height;
            long displacement = Math.Abs((long)expected.X - clamped.X) +
                Math.Abs((long)expected.Y - clamped.Y);
            long score = overlap * 1000000L + displacement;
            if (score < bestScore)
            {
                bestScore = score;
                best = new DockSpawnResult(clamped, candidate);
            }
        }
        return best!;
    }
}
