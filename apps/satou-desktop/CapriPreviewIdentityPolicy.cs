namespace Satou.Desktop;

/// <summary>
/// Visual-only preview character mapping. Never grants microphone, AI,
/// camera, tools, or gesture permissions; the managed Python voice runtime
/// remains the sole source of authoritative character identity.
/// </summary>
internal static class CapriPreviewIdentityPolicy
{
    internal const string PreviewArgument = "--preview-capri";
    internal const string PreviewPack = "capri-desktop";
    internal const string VoiceLaunchCommand =
        "python main.py --voice --avatar --character capri";

    internal static string CharacterForPack(string packId) =>
        packId == PreviewPack ? "Capri" : "Satou";

    internal static string PreviewWindowTitle(string packId) =>
        CharacterForPack(packId) + " Desktop Preview — no voice / AI / tools";

    internal static bool IsCapriVisualPack(string packId) =>
        packId == PreviewPack;
}
