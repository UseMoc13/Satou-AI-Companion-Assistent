using System;
using System.Drawing;

namespace Satou.Desktop;

// Direct owner click only. Approximate upper silhouette, not a per-pixel
// semantic head mask. Caller must supply a valid sprite alpha bounding box.
internal static class CapriHeadPatPolicy
{
    internal const int MaxPressMs = 350;
    internal const int PulseMs = 280;
    internal const int CompressionMs = 70;
    internal const int CooldownMs = 300;

    internal static bool InHead(Rectangle sprite, Point point)
    {
        if (sprite.Width < 8 || sprite.Height < 16 || !sprite.Contains(point)) return false;
        return (long)(point.Y - sprite.Top) * 100 < (long)sprite.Height * 45;
    }

    internal static bool ShortPress(long start, long now, bool moved) =>
        !moved && start >= 0 && now >= start && now - start <= MaxPressMs;

    internal static bool Eligible(CapriInteractionContext context) =>
        !context.FocusMode && CapriInteractionPolicy.CanPresent(CapriInteractionEvent.HeadPat, context);

    // Only a stationary, already hit-tested head press may preserve a
    // running pulse while the legacy mouse capture is still held.
    internal static bool PendingTap(long start, long now, bool moved) =>
        ShortPress(start, now, moved);

    internal static bool WithinTapSlop(Point start, Point end) =>
        Math.Abs((long)start.X - end.X) + Math.Abs((long)start.Y - end.Y) <= 6;

    internal static float ScaleY(long age)
    {
        if (age <= 0 || age >= PulseMs) return 1f;
        float t = age <= CompressionMs ? age / (float)CompressionMs
            : (PulseMs - age) / (float)(PulseMs - CompressionMs);
        float smooth = t * t * (3f - 2f * t);
        return 1f - 0.10f * smooth;
    }

    internal static Rectangle SquashedBounds(Rectangle sprite, float scale)
    {
        if (sprite.IsEmpty || scale >= 1f) return sprite;
        int height = Math.Max(1, (int)Math.Round(sprite.Height * scale));
        return new Rectangle(sprite.X, sprite.Bottom - height, sprite.Width, height);
    }
}

internal sealed class CapriHeadPatPulse
{
    private readonly CapriInteractionLifecycle lifecycle = new();
    private long startedAt = -1;
    internal bool Active => lifecycle.Active.HasValue;

    internal bool TryStart(long now, CapriInteractionContext context)
    {
        if (!CapriHeadPatPolicy.Eligible(context)) return false;
        if (Active) Tick(now, context);
        if (!lifecycle.TryStart(CapriInteractionEvent.HeadPat, now, context,
                CapriHeadPatPolicy.CooldownMs)) return false;
        startedAt = now;
        return true;
    }

    internal bool Tick(long now, CapriInteractionContext context)
    {
        if (!Active || !CapriHeadPatPolicy.Eligible(context) ||
            now < startedAt || now - startedAt >= CapriHeadPatPolicy.PulseMs ||
            !lifecycle.Tick(now, context))
        {
            Cancel();
            return false;
        }
        return true;
    }

    internal float ScaleY(long now, CapriInteractionContext context) =>
        Active && now >= startedAt && CapriHeadPatPolicy.Eligible(context)
            ? CapriHeadPatPolicy.ScaleY(now - startedAt) : 1f;

    internal void Cancel()
    {
        lifecycle.Cancel();
        startedAt = -1;
    }
}
