using System;

namespace Satou.Desktop;

// Pure glitch selection: no timers, OS calls, tools or state changes.
// Per-effect percentages are independent; the existing global chance
// remains the overall gate. Seated/floating poses are never modified.
internal static class CapriMicroGlitchPolicy
{
    internal static bool Valid(int percentage) =>
        percentage is >= 0 and <= 100;

    internal static string SelectClip(
        string scenePose, bool floating, BehaviorPreferences p,
        double primaryRoll, double blinkRoll)
    {
        if (scenePose == "idle")
            return CompanionScenePolicy.Chance(
                floating ? p.CapriFloatingGlitchChance :
                    p.CapriIdleGlitchChance, primaryRoll)
                ? "idle_blink_glitch" : "";
        if (scenePose == "perch")
        {
            // Blink-specific effect has priority when both independent
            // rolls pass, without changing the pose or seat attachment.
            if (CompanionScenePolicy.Chance(
                    p.CapriPerchBlinkGlitchChance, blinkRoll))
                return "perch_blink_glitch";
            if (CompanionScenePolicy.Chance(
                    p.CapriPerchGlitchChance, primaryRoll))
                return "perch_glitch";
        }
        if (scenePose == "laydown")
        {
            if (CompanionScenePolicy.Chance(
                    p.CapriLaydownBlinkGlitchChance, blinkRoll))
                return "laydown_blink_glitch";
            if (CompanionScenePolicy.Chance(
                    p.CapriLaydownGlitchChance, primaryRoll))
                return "laydown_glitch";
        }
        return "";
    }

    internal static string Fallback(string selected,
        Func<string, bool> hasClip)
    {
        if (selected.Length == 0) return "";
        if (hasClip(selected)) return selected;
        return selected switch
        {
            "perch_blink_glitch" when hasClip("perch_glitch") =>
                "perch_glitch",
            "laydown_blink_glitch" when hasClip("laydown_glitch") =>
                "laydown_glitch",
            // Never substitute old 240px generic glitch for 116px
            // Modern idle art; missing compatible source means no glitch.
            _ => ""
        };
    }
}
