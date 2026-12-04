using System;

namespace Satou.Desktop;

// Pure glitch selection: no timers, OS calls, tools or state changes.
// Per-family sliders are eligibility/relative weights. The caller's
// global chance remains the overall gate. Physics/seat poses never change.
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
        // Treat regular and blink glitches as two weighted candidates, not
        // a priority chain. The old blink-first check could starve regular
        // perch_glitch and laydown_glitch when blink chance was high.
        if (scenePose == "perch")
            return ChooseRestGlitch(
                "perch_glitch", "perch_blink_glitch",
                p.CapriPerchGlitchChance, p.CapriPerchBlinkGlitchChance,
                primaryRoll, blinkRoll);
        if (scenePose == "laydown")
            return ChooseRestGlitch(
                "laydown_glitch", "laydown_blink_glitch",
                p.CapriLaydownGlitchChance, p.CapriLaydownBlinkGlitchChance,
                primaryRoll, blinkRoll);
        return "";
    }

    internal static string ChooseRestGlitch(string regular, string blink,
        int regularWeight, int blinkWeight, double gateRoll, double choiceRoll)
    {
        // Master chance is handled by the caller. Each slider controls
        // the weighted frequency; 0 fully excludes that effect.
        int regularChance = Math.Clamp(regularWeight, 0, 100);
        int blinkChance = Math.Clamp(blinkWeight, 0, 100);
        int total = regularChance + blinkChance;
        if (total == 0) return "";
        // Preserve the intuitive chance of not showing any glitch on an
        // eligible tick, then independently choose between eligible effects.
        if (!CompanionScenePolicy.Chance(Math.Max(regularChance, blinkChance),
                gateRoll)) return "";
        return Math.Clamp(choiceRoll, 0, 0.999999) * total < regularChance
            ? regular : blink;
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
