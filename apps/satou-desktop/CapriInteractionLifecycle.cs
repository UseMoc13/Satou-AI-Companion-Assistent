using System;

namespace Satou.Desktop;

// UI-thread owned, pure presentation leases; no timers, input or OS actions.
// Callers must check live context on every tick and discard effects on end.
internal sealed class CapriInteractionLifecycle
{
    private readonly long[] cooldownUntil = new long[Enum.GetValues<CapriInteractionEvent>().Length];
    private long lastNow = -1;
    private long deadline;
    internal CapriInteractionEvent? Active { get; private set; }

    private bool AcceptTime(long now)
    {
        if (now < 0 || now < lastNow)
        {
            Cancel();
            return false;
        }
        lastNow = now;
        return true;
    }

    private static long Add(long now, int delta) =>
        now > long.MaxValue - delta ? long.MaxValue : now + delta;

    internal bool Tick(long now, CapriInteractionContext context)
    {
        if (!AcceptTime(now)) return false;
        if (Active is { } current &&
            (now >= deadline || !CapriInteractionPolicy.CanPresent(current, context)))
            Cancel();
        return Active.HasValue;
    }

    internal bool TryStart(CapriInteractionEvent kind, long now,
        CapriInteractionContext context, int cooldownMs, int? headPatDurationMs = null)
    {
        if (!AcceptTime(now)) return false;
        Tick(now, context);
        if (!CapriInteractionPolicy.CanPresent(kind, context)) return false;
        int index = (int)kind;
        int duration = CapriInteractionPolicy.MaxDurationMs(kind);
        if (headPatDurationMs is int custom)
        {
            if (kind != CapriInteractionEvent.HeadPat || custom < CapriHeadPatTuning.MinDuration || custom > CapriHeadPatTuning.MaxDuration) return false;
            duration = custom;
        }
        if (duration <= 0 || now >= long.MaxValue - duration ||
            now < cooldownUntil[index]) return false;
        if (Active is { } current && !CapriInteractionPolicy.CanReplace(kind, current))
            return false;
        Active = kind;
        deadline = Add(now, duration);
        // Cooldown is from admission, bounded; cancel does not refund it.
        cooldownUntil[index] = Add(now, Math.Clamp(cooldownMs, duration, 300_000));
        return true;
    }

    internal void Cancel()
    {
        Active = null;
        deadline = 0;
    }
}
