using System;

namespace Satou.Desktop;

// Pure rendering policy, shared by WinForms and portable smoke checks.
// Zero means stop the timer; phase changes still explicitly invalidate.
internal static class AnimationPolicy
{
    public static bool IsValid(string? mode) => mode is "balanced" or "eco" or "static";

    public static int Interval(string mode, string phase, int requestedFps, bool visible)
    {
        if (!visible || mode == "static") return 0;
        int fps = Math.Clamp(requestedFps, 1, 30);
        if (mode == "eco")
            fps = Math.Min(fps, phase == "idle" ? 1 : phase is "recording" or "speaking" ? 6 : 3);
        int interval = 1000 / fps;
        if (mode != "eco" && phase == "idle") interval = Math.Max(interval, 165);
        return interval;
    }
}
