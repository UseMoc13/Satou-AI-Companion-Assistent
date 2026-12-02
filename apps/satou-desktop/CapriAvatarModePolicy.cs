using System;
namespace Satou.Desktop;
internal readonly record struct CapriModeFrame(double BodyAlpha,byte FaceAlpha,bool FaceVisible,bool Finished);
internal static class CapriAvatarModePolicy
{
    internal const int FadeMs=300, TotalMs=600;
    internal static CapriModeFrame Sample(long elapsed,bool returning)
    {
        double t=Math.Clamp(elapsed,0L,(long)TotalMs);
        double first=Math.Clamp(t/FadeMs,0,1), second=Math.Clamp((t-FadeMs)/FadeMs,0,1);
        static double Ease(double v)=>v*v*(3-2*v);
        return returning ? new(Ease(second),(byte)Math.Round(255*(1-Ease(first))),t<FadeMs,t>=TotalMs)
            : new(1-Ease(first),(byte)Math.Round(255*Ease(second)),t>=FadeMs,t>=TotalMs);
    }
    // A refresh is not an entry transition. Reject requests until the
    // existing face has actually reached full alpha and is visible.
    internal static bool CanRefresh(long elapsed,bool returning,byte alpha,bool visible) =>
        elapsed>=TotalMs && !returning && alpha==255 && visible;

    internal static bool CanStart(CapriInteractionContext context,bool occluded,double opacity,bool updating) =>
        !context.Falling && !occluded && (updating || opacity>=.99) && CapriFaceExpressionPolicy.CanShowLive(context);
}
