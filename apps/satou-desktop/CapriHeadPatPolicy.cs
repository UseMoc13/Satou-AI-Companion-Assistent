using System;
using System.Drawing;

namespace Satou.Desktop;

// Direct owner click only. Approximate upper silhouette, not a per-pixel
// semantic head mask. Caller must supply a valid sprite alpha bounding box.
internal static class CapriHeadPatPolicy
{
    internal const int MaxPressMs = 350;
    internal const int PulseMs = 650;
    internal const int CooldownMs = 2500;

    internal static bool InHead(Rectangle sprite, Point point)
    {
        if (sprite.Width < 8 || sprite.Height < 16 || !sprite.Contains(point)) return false;
        return (long)(point.Y - sprite.Top) * 100 < (long)sprite.Height * 45;
    }

    internal static bool ShortPress(long start, long now, bool moved) =>
        !moved && start >= 0 && now >= start && now - start <= MaxPressMs;

    internal static bool Eligible(CapriInteractionContext context) =>
        !context.FocusMode && CapriInteractionPolicy.CanPresent(CapriInteractionEvent.HeadPat, context);

    internal static float Offset(long age, int height)
    {
        if (age <= 0 || age >= PulseMs || height <= 0) return 0;
        return -(float)Math.Sin(Math.PI * age / PulseMs) * Math.Clamp(height * 0.025f, 2f, 6f);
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

    internal float Offset(long now, int height, CapriInteractionContext context) =>
        Active && CapriHeadPatPolicy.Eligible(context)
            ? CapriHeadPatPolicy.Offset(now - startedAt, height) : 0;

    internal void Cancel()
    {
        lifecycle.Cancel();
        startedAt = -1;
    }
}
