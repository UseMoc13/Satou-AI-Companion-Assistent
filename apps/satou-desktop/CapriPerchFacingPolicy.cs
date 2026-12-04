namespace Satou.Desktop;

// Capri's original seated sprite art faces right. Merely selecting the
// optional 'flipped' file does not rotate it; GDI must also mirror frames.
internal static class CapriPerchFacingPolicy
{
    internal static int Resolve(int mode, int prior) => mode switch {
        1 => -1, 2 => 1, _ => prior is -1 or 1 ? prior : -1
    };
    // Edge seating is spatial: the left ledge must face left and the right
    // ledge must face right, regardless of the last walking direction.
    // Auto edge preserves the user's separate explicit facing preference.
    internal static int ResolveForSeat(int edgeMode, int facingMode, int prior) =>
        edgeMode switch {
            1 => -1,
            2 => 1,
            _ => Resolve(facingMode, prior)
        };

    // Taskbar/dock auto faces *inward* toward the middle of the monitor:
    // left half -> right (+1); right half -> left (-1).
    // The 16px dead zone around the center prevents rapid flips while a
    // dock is dragged/resized through the midpoint. Manual left/right
    // modes still override the automatic rule.
    internal static int ResolveForScreenSeat(int mode,
        System.Drawing.Rectangle monitor, int seatedCenterX, int prior)
    {
        if (mode is 1 or 2) return Resolve(mode, prior);
        if (monitor.Width <= 0) return Resolve(0, prior);
        long mid = (long)monitor.Left + monitor.Width / 2L;
        if (seatedCenterX < mid - 16L) return 1;
        if (seatedCenterX > mid + 16L) return -1;
        return Resolve(0, prior);
    }

    // Auto edge + Auto facing follows the *actual* side of the window,
    // not the last walking direction. Explicit edge positioning wins;
    // otherwise explicit facing wins over spatial Auto.
    internal static int ResolveForWindowSeat(int edgeMode, int facingMode,
        int prior, System.Drawing.Rectangle window, int seatedCenterX)
    {
        if (edgeMode is 1 or 2) return edgeMode == 1 ? -1 : 1;
        if (facingMode is 1 or 2) return Resolve(facingMode, prior);
        if (window.Width <= 0) return Resolve(0, prior);
        return seatedCenterX <= window.Left + window.Width / 2 ? -1 : 1;
    }

    internal static bool FlipPerch(int facing) => facing == -1;

    // The actual *_flipped native sheet must be passed to the renderer.
    // The user's asset pack needs GDI mirroring as well; neither visual
    // selection nor animation-specific blink should undo that choice.
    internal readonly record struct RenderChoice(string Clip, bool Mirror);
    internal static RenderChoice SelectRender(string original, int facing,
        System.Func<string, bool> available) =>
        new(SourceClip(original, facing, available), FlipPerch(facing));
    // Artist-provided _flipped strips are NOT pre-mirrored. Select their
    // alternate art when present, then still mirror at drawing time.
    internal static string SourceClip(string original, int facing,
        System.Func<string, bool> available)
    {
        bool poseArt = original.StartsWith("perch", System.StringComparison.Ordinal) ||
            original.StartsWith("laydown", System.StringComparison.Ordinal);
        if (!poseArt) return original;
        // Direction can change while a cosmetic effect is playing.
        // Resolve the family from its base every frame rather than keeping
        // a stale *_flipped selection after a right-facing turn.
        string baseClip = original.EndsWith("_flipped", System.StringComparison.Ordinal)
            ? original.Substring(0, original.Length - "_flipped".Length)
            : original;
        if (facing == -1)
        {
            string alternate = baseClip + "_flipped";
            return available(alternate) ? alternate :
                available(baseClip) ? baseClip : original;
        }
        return available(baseClip) ? baseClip : original;
    }

    // Modern standing idle's native glitch has its own directional sheet.
    // Preserve the artist's alternate artwork when available; the renderer
    // still applies its established GDI facing mirror.
    internal static string SourceStandingGlitch(string clip, int facing,
        System.Func<string, bool> available)
    {
        if (clip is not ("idle_blink_glitch" or "idle_blink_glitch_flipped"))
            return clip;
        // Modern standing's authored orientation is opposite to perch:
        // FlipStanding(+1) mirrors the normal body and selects its native
        // flipped alternate. Glitch must follow the SAME rule.
        if (AvatarWalkController.FlipStanding(facing) &&
            available("idle_blink_glitch_flipped"))
            return "idle_blink_glitch_flipped";
        return available("idle_blink_glitch")
            ? "idle_blink_glitch" : clip;
    }

    internal static string BlinkAsset(int facing, bool hasFlippedAsset) =>
        FlipPerch(facing) && hasFlippedAsset ?
            "perch_blink_flipped" : "perch_blink";
}
