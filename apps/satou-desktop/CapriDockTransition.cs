using System;

namespace Satou.Desktop;

// S11-D2B5: presentation-only dismiss/recall state. No OS actions,
// network, audio, AI, or hidden timers. Caller owns the WinForms timer.
internal sealed class CapriDockTransition
{
    internal const int ClassicMs = 800; // leave.png: 12 frames @ 15FPS
    internal const int ModernMs = 360;
    internal const int ClassicEcoMs = 1000;
    internal const int ModernEcoMs = 600;

    internal readonly record struct Frame(
        string? Sprite, int Index, float Opacity, bool Finished);

    private long startedAt = -1;
    private int duration;
    private string family = "modern";

    internal bool Active => startedAt >= 0;
    internal int DurationMs => duration;

    internal bool Start(string? packId, string? preset, string? motionMode,
        string? voicePhase, bool enabled, long now,
        int? requestedDurationMs = null)
    {
        Cancel();
        if (!enabled || packId != "capri-desktop" ||
            !CapriPoseFamily.IsValid(preset) ||
            !AnimationPolicy.IsValid(motionMode) ||
            motionMode == "static" || voicePhase != "idle" || now < 0)
            return false;
        family = preset!;
        int minimum = preset == CapriPoseFamily.Classic
            ? motionMode == "eco" ? ClassicEcoMs : ClassicMs
            : motionMode == "eco" ? ModernEcoMs : ModernMs;
        duration = requestedDurationMs is >= 200 and <= 3000
            ? Math.Max(minimum, requestedDurationMs.Value) : minimum;
        startedAt = now;
        return true;
    }

    internal Frame Sample(long now)
    {
        if (!Active) return new Frame(null, 0, 1f, false);
        long elapsed = Math.Max(0L, now - startedAt);
        if (elapsed >= duration)
            return new Frame(null, 0, 0f, true);
        float progress = Math.Clamp(elapsed / (float)duration, 0f, 1f);
        if (family == CapriPoseFamily.Classic)
        {
            // 12 frames fill the chosen duration, including Eco mode.
            // Original 15FPS in Balanced; slower sequence in Eco.
            int frame = Math.Min(11, (int)(elapsed * 12L / duration));
            return new Frame("leave.png", frame, 1f, false);
        }
        // Modern keeps its original narrow body; do not render a 240px leave
        // sprite. Easing is visually smoother than a hard disappearance.
        float fade = 1f - progress * progress * (3f - 2f * progress);
        return new Frame(null, 0, fade, false);
    }

    internal void Cancel()
    {
        startedAt = -1;
        duration = 0;
        family = CapriPoseFamily.Modern;
    }
}
