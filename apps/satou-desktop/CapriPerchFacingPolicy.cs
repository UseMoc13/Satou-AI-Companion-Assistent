namespace Satou.Desktop;

// Capri's original seated sprite art faces right. Merely selecting the
// optional 'flipped' file does not rotate it; GDI must also mirror frames.
internal static class CapriPerchFacingPolicy
{
    internal static int Resolve(int mode, int prior) => mode switch {
        1 => -1, 2 => 1, _ => prior is -1 or 1 ? prior : -1
    };
    internal static bool FlipPerch(int facing) => facing == -1;
    internal static string BlinkAsset(int facing, bool hasFlippedAsset) =>
        FlipPerch(facing) && hasFlippedAsset ?
            "perch_blink_flipped" : "perch_blink";
}
