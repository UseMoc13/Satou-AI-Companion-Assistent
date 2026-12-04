using System;

namespace Satou.Desktop;

// Maps already-authorized UI states to immutable, local CapriCore artwork.
// This class never examines chat content and never executes arbitrary events.
internal static class CapriVisualPolicy
{
    internal static string? Pick(string phase, string expression,
        bool blink, bool dockedVertical, string actualDockSide)
    {
        if (!CompanionBehavior.ValidPhase(phase) ||
            !CompanionBehavior.ValidExpression(expression)) return null;
        // Speaking remains handled by the existing animated Capri speaking
        // strip; do not freeze mouth motion on a single PNG.
        if (phase == "speaking") return null;
        // Respect per-event expression toggles. The reducer emits neutral
        // for disabled voice reactions, even though phase still progresses.
        if (phase == "recording" && expression == "attentive")
            return "capri-idle-attentive.png";
        if (phase == "processing" && expression == "thinking")
            return "capri-idle-thinking.png";
        if (phase == "confirming" && expression == "confused")
            return "capri-idle-concerned.png";
        if (expression != "neutral")
        {
            string mapped = expression switch {
                "confused" => "skeptical",
                "excited" => "excited",
                "focused" => "focused",
                "attentive" => "attentive",
                "thinking" => "thinking",
                "happy" => "happy",
                "surprised" => "surprised",
                "sad" => "sad",
                "concerned" => "concerned",
                _ => "neutral"
            };
            if (mapped != "neutral") return "capri-idle-" + mapped + ".png";
        }
        if (blink) return "capri-idle-blink_closed.png";
        if (dockedVertical)
        {
            // Capri grips the side of the dock closest to her body:
            // standing on the LEFT of dock -> grip to her RIGHT.
            if (actualDockSide == "left") return "capri-dock-right.png";
            if (actualDockSide == "right") return "capri-dock-left.png";
        }
        // Preserve original animated idle; no pose changes without cause.
        return null;
    }

    internal static bool IsAllowed(string? filename) => filename is
        "capri-neutral.png" or "capri-idle-attentive.png" or "capri-idle-thinking.png" or
        "capri-idle-concerned.png" or "capri-idle-skeptical.png" or
        "capri-idle-happy.png" or "capri-idle-surprised.png" or
        "capri-idle-sad.png" or "capri-idle-excited.png" or
        "capri-idle-focused.png" or "capri-idle-blink_closed.png" or
        "capri-dock-left.png" or "capri-dock-right.png";
}
