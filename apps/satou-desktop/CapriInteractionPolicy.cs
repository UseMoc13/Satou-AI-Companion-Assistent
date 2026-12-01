using System;

namespace Satou.Desktop;

// AIE-01: pure presentation-only contract. Not a dispatcher or an input grant.
// A future AvatarForm adapter must supply the authoritative live state.
internal enum CapriInteractionEvent
{
    HeadPat, FloatingFace, VisualPossession, VisualMischief,
    StartupGreeting, AmbientDialogue, MusicPerch, TaskReaction
}

internal readonly record struct CapriInteractionContext(
    bool Enabled = false, bool CapriActive = false,
    bool Dragging = false, bool Falling = false, bool Transitioning = false,
    bool VoiceBusy = false, bool GestureActive = false, bool DesktopTaskActive = false,
    bool Fullscreen = false, bool FocusMode = false, bool UserInputActive = false);

internal static class CapriInteractionPolicy
{
    internal static bool CanPresent(CapriInteractionEvent kind, CapriInteractionContext context)
    {
        if (!context.Enabled || !context.CapriActive ||
            context.Dragging || context.Falling || context.Transitioning ||
            context.GestureActive || context.Fullscreen ||
            !Enum.IsDefined(kind)) return false;
        // Task visuals can coexist with their own task, but never authorize it.
        if (kind == CapriInteractionEvent.TaskReaction)
            return context.DesktopTaskActive;
        if (context.VoiceBusy || context.DesktopTaskActive) return false;
        // Direct head pat is explicitly initiated by the user.
        if (kind == CapriInteractionEvent.HeadPat) return true;
        return !context.FocusMode && !context.UserInputActive;
    }

    internal static int Priority(CapriInteractionEvent kind) => kind switch
    {
        CapriInteractionEvent.TaskReaction => 100,
        CapriInteractionEvent.HeadPat => 80,
        CapriInteractionEvent.StartupGreeting => 60,
        CapriInteractionEvent.VisualPossession => 50,
        CapriInteractionEvent.FloatingFace => 40,
        CapriInteractionEvent.MusicPerch => 30,
        CapriInteractionEvent.VisualMischief => 20,
        CapriInteractionEvent.AmbientDialogue => 10,
        _ => 0
    };

    internal static int MaxDurationMs(CapriInteractionEvent kind) => kind switch
    {
        CapriInteractionEvent.VisualPossession => 10000,
        CapriInteractionEvent.FloatingFace => 5000,
        CapriInteractionEvent.HeadPat => 2500,
        CapriInteractionEvent.StartupGreeting => 8000,
        CapriInteractionEvent.AmbientDialogue => 8000,
        CapriInteractionEvent.MusicPerch => 10000,
        CapriInteractionEvent.TaskReaction => 4000,
        CapriInteractionEvent.VisualMischief => 3000,
        _ => 0
    };

    internal static bool CanReplace(CapriInteractionEvent candidate,
        CapriInteractionEvent current) =>
        Priority(current) > 0 && Priority(candidate) > Priority(current);
}
