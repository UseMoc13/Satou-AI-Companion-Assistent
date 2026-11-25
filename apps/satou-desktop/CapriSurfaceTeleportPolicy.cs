using System;

namespace Satou.Desktop;

// Pure asset routing: source pose owns leave; destination pose owns
// arrival. Perch uses artist's arrival strip; laydown has only leave,
// so its optional glitch is a short reform accent, not a fake arrive.
internal static class CapriSurfaceTeleportPolicy
{
    internal const float LeaveEnd = .27f;
    internal const float ArriveStart = .78f;

    internal static string Leave(string pose, Func<string, bool> available) =>
        pose switch {
            "perch" => available("perch_leave") ? "perch_leave" :
                available("perch_glitch") ? "perch_glitch" : "",
            "laydown" => available("laydown_leave") ? "laydown_leave" :
                available("laydown_glitch") ? "laydown_glitch" : "",
            _ => ""
        };

    internal static string Arrive(string pose, Func<string, bool> available) =>
        pose switch {
            "perch" => available("perch_arrive") ? "perch_arrive" :
                available("perch_glitch") ? "perch_glitch" : "",
            "laydown" => available("laydown_glitch") ?
                "laydown_glitch" : "",
            _ => ""
        };

    internal static string RenderClip(string clip, int facing,
        Func<string, bool> available) =>
        CapriPerchFacingPolicy.SourceClip(clip, facing, available);

    internal static int Frame(string clip, float progress)
    {
        if (!CapriDesktopAnimations.Clips.TryGetValue(clip, out var info))
            return 0;
        bool depart = clip.EndsWith("_leave", StringComparison.Ordinal) ||
            clip.EndsWith("_leave_flipped", StringComparison.Ordinal) ||
            clip == "perch_glitch" || clip == "perch_glitch_flipped";
        // For phase sampling the caller passes local progress 0..1,
        // independent of the physical sprite's native 15 FPS.
        return Math.Clamp((int)(Math.Clamp(progress, 0f, 1f) *
            info.Frames), 0, info.Frames - 1);
    }

    internal static float Phase(float progress, bool arriving) =>
        arriving
            ? Math.Clamp((progress - ArriveStart) / (1f - ArriveStart),
                0f, 1f)
            : Math.Clamp(progress / LeaveEnd, 0f, 1f);
}
