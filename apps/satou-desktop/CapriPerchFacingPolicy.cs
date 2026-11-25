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

    // Taskbar and dock own independent overrides. Zero keeps the
    // existing general perch preference, preserving previous saved configs.
    internal static int ResolveForSurface(int generalMode, int surfaceMode,
        int prior) => Resolve(surfaceMode is 1 or 2 ? surfaceMode : generalMode, prior);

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
        if (!FlipPerch(facing) ||
            original.EndsWith("_flipped", System.StringComparison.Ordinal) ||
            !(original.StartsWith("perch", System.StringComparison.Ordinal) ||
              original.StartsWith("laydown", System.StringComparison.Ordinal)))
            return original;
        string alternate = original + "_flipped";
        return available(alternate) ? alternate : original;
    }

    internal static string BlinkAsset(int facing, bool hasFlippedAsset) =>
        FlipPerch(facing) && hasFlippedAsset ?
            "perch_blink_flipped" : "perch_blink";
}
