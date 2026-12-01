using System;
using System.Drawing;

namespace Satou.Desktop;

// Direct owner click only. Approximate upper silhouette, not a per-pixel
// semantic head mask. Caller must supply a valid sprite alpha bounding box.
internal readonly record struct CapriHeadPatTuning(int DurationMs, int SquashPercent, int IntervalMs, bool HandGif)
{
    internal static CapriHeadPatTuning Default => new(280, 10, 300, false);
    internal bool Valid => DurationMs is 160 or 220 or 280 or 400 or 560 &&
        SquashPercent is 5 or 10 or 15 &&
        IntervalMs is 200 or 300 or 500 or 800;
    internal int EffectiveInterval => Math.Max(DurationMs, IntervalMs);
}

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

    internal static float ScaleY(long age) => ScaleY(age, CapriHeadPatTuning.Default);

    internal static float ScaleY(long age, CapriHeadPatTuning tuning)
    {
        if (!tuning.Valid || age <= 0 || age >= tuning.DurationMs) return 1f;
        int compress = tuning.DurationMs / 4;
        float t = age <= compress ? age / (float)compress
            : (tuning.DurationMs - age) / (float)(tuning.DurationMs - compress);
        float smooth = t * t * (3f - 2f * t);
        return 1f - tuning.SquashPercent / 100f * smooth;
    }

    // The hand animation is time-scaled to one pulse, not a separate timer.
    internal static int HandFrame(long age, int duration, int frameCount)
    {
        if (duration <= 0 || frameCount <= 0 || age < 0 || age >= duration) return -1;
        return (int)(age * frameCount / duration);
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
    private CapriHeadPatTuning tuning = CapriHeadPatTuning.Default;
    internal bool Active => lifecycle.Active.HasValue;

    internal bool TryStart(long now, CapriInteractionContext context) =>
        TryStart(now, context, CapriHeadPatTuning.Default);

    internal bool TryStart(long now, CapriInteractionContext context, CapriHeadPatTuning next)
    {
        if (!next.Valid || !CapriHeadPatPolicy.Eligible(context)) return false;
        if (Active) Tick(now, context);
        if (!lifecycle.TryStart(CapriInteractionEvent.HeadPat, now, context,
                next.EffectiveInterval, next.DurationMs)) return false;
        tuning = next;
        startedAt = now;
        return true;
    }

    internal int HandFrame(long now, CapriInteractionContext context, int frameCount) =>
        Active && tuning.HandGif && now >= startedAt && CapriHeadPatPolicy.Eligible(context)
            ? CapriHeadPatPolicy.HandFrame(now - startedAt, tuning.DurationMs, frameCount) : -1;

    internal bool Tick(long now, CapriInteractionContext context)
    {
        if (!Active || !CapriHeadPatPolicy.Eligible(context) ||
            now < startedAt || now - startedAt >= tuning.DurationMs ||
            !lifecycle.Tick(now, context))
        {
            Cancel();
            return false;
        }
        return true;
    }

    internal float ScaleY(long now, CapriInteractionContext context) =>
        Active && now >= startedAt && CapriHeadPatPolicy.Eligible(context)
            ? CapriHeadPatPolicy.ScaleY(now - startedAt, tuning) : 1f;

    internal void Cancel()
    {
        lifecycle.Cancel();
        startedAt = -1;
    }
}
