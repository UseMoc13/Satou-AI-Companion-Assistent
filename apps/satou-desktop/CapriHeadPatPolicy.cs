using System;
using System.Drawing;

namespace Satou.Desktop;

// Direct owner click only. Approximate upper silhouette, not a per-pixel
// semantic head mask. Caller must supply a valid sprite alpha bounding box.
internal readonly record struct CapriHeadPatTuning(int DurationMs, int SquashPercent, int IntervalMs, bool HandGif,
    int GifSize = 65, int GifX = 0, int GifY = 0, int GifSpeed = 100,
    bool GifFlip = false, bool Rub = false)
{
    internal static CapriHeadPatTuning Default => new(280, 10, 300, false);
    internal const int MinDuration = 120, MaxDuration = 1200;
    internal bool Valid => DurationMs is >= MinDuration and <= MaxDuration &&
        SquashPercent is 5 or 10 or 15 &&
        IntervalMs is >= 120 and <= 2000 &&
        GifSize is >= 25 and <= 150 && GifX is >= -100 and <= 100 &&
        GifY is >= -100 and <= 100 && GifSpeed is >= 50 and <= 200;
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
    internal static int HandFrame(long age, int duration, int frameCount, int speed = 100)
    {
        if (duration <= 0 || frameCount <= 0 || age < 0 || age >= duration) return -1;
        if (speed is < 50 or > 200) return -1;
        return (int)Math.Min(frameCount - 1L, age * frameCount * speed / (duration * 100L));
    }

    internal static RectangleF HandBounds(Rectangle body, Size canvas, Size image, CapriHeadPatTuning tuning)
    {
        if (!tuning.Valid || body.IsEmpty || canvas.Width <= 0 || canvas.Height <= 0 ||
            image.Width <= 0 || image.Height <= 0) return RectangleF.Empty;
        float w = Math.Min(canvas.Width, Math.Max(12f, body.Width * tuning.GifSize / 100f));
        float h = w * image.Height / image.Width;
        if (h > canvas.Height) { w *= canvas.Height / h; h = canvas.Height; }
        float x = Math.Clamp(body.Left + (body.Width - w) / 2f + body.Width * tuning.GifX / 100f,
            0f, Math.Max(0f, canvas.Width - w));
        float y = Math.Clamp(body.Top - h * .65f + body.Height * tuning.GifY / 100f,
            0f, Math.Max(0f, canvas.Height - h));
        return new RectangleF(x, y, w, h);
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
            ? CapriHeadPatPolicy.HandFrame(now - startedAt, tuning.DurationMs, frameCount, tuning.GifSpeed) : -1;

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

// Local mouse movement only. A deliberate left/right reversal is required;
// passive hover, stationary pointer and ordinary drag do not count.
internal sealed class CapriHeadRub
{
    private long last = -1;
    private int anchor, direction, travel;
    internal void Reset() { last = -1; direction = travel = 0; }
    internal bool Move(long now, Point point, bool allowed)
    {
        if (!allowed || now < 0) { Reset(); return false; }
        if (last < 0 || now < last || now - last > 500)
        {
            Reset(); anchor = point.X; last = now; return false;
        }
        last = now;
        long dx = (long)point.X - anchor;
        if (Math.Abs(dx) < 4) return false;
        if (Math.Abs(dx) > 64) { Reset(); return false; }
        anchor = point.X;
        int sign = Math.Sign(dx);
        if (direction != 0 && direction != sign && travel >= 8)
        {
            direction = sign; travel = (int)Math.Abs(dx); return true;
        }
        travel = direction == sign ? Math.Min(64, travel + (int)Math.Abs(dx)) : (int)Math.Abs(dx);
        direction = sign;
        return false;
    }
}
