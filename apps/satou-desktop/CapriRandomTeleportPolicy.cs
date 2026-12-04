using System;
using System.Drawing;

namespace Satou.Desktop;

// Pure, testable routing for ambient scene teleports. No screen reading,
// tools or window activation; the caller supplies already-discovered bounds.
internal static class CapriRandomTeleportPolicy
{
    internal static int MonitorIndex(int count, int currentIndex,
        bool allMonitors, int sample)
    {
        if (count <= 0) return -1;
        if (!allMonitors) return Math.Clamp(currentIndex, 0, count - 1);
        return (int)((uint)sample % (uint)count);
    }

    internal static string Landing(BehaviorPreferences p,
        bool hasPerch, bool hasLaydown, double sample,
        bool hasSleep = true, bool hasDance = true, bool hasGlitch = true) =>
        CompanionScenePolicy.Weighted(sample,
            ("idle", p.SceneLandingIdle),
            ("floating", p.SceneLandingFloating),
            ("perch", hasPerch && (p.SceneWindowPerch &&
                p.SceneTeleportToWindows ||
                p.SceneTeleportToTaskbar) ? p.SceneLandingPerch : 0),
            ("laydown", hasLaydown && (p.SceneWindowPerch &&
                p.SceneTeleportToWindows ||
                p.SceneTeleportToTaskbar) ? p.SceneLandingLaydown : 0),
            ("sleep", hasSleep ? p.SceneLandingSleep : 0),
            ("dance", hasDance ? p.SceneLandingDance : 0),
            ("glitch", hasGlitch ? p.SceneLandingGlitch : 0));

    internal static bool CanRest(bool windows, bool taskbar) =>
        windows || taskbar;

    // The upper-left portion of a random monitor is not a special "home";
    // use caller-provided random coordinates constrained to its working area.
    internal static bool TryFloatPosition(Rectangle work, Size avatar,
        int xSample, int ySample, out Point destination) =>
        CompanionScenePolicy.TryRandomPosition(work, avatar,
            xSample, ySample, out destination);
}
