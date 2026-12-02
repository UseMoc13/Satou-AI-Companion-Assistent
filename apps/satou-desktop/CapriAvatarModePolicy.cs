using System;
namespace Satou.Desktop;
internal readonly record struct CapriModeFrame(double BodyAlpha,byte FaceAlpha,bool FaceVisible,bool Finished);
internal readonly record struct CapriTransformOptions(string Effect,int PhaseMs,int Intensity,int PerchChance=50,string PossessedCaptionPlacement="screen")
{
    internal static CapriTransformOptions Default => new("fade",300,1);
    internal int TotalMs => PhaseMs*2;
}
internal static class CapriAvatarModePolicy
{
    internal const int FadeMs=300, TotalMs=600;
    internal static CapriModeFrame Sample(long elapsed,bool returning,int phaseMs=FadeMs)
    {
        phaseMs=ValidPhase(phaseMs) ? phaseMs : FadeMs;
        int total=phaseMs*2;
        double t=Math.Clamp(elapsed,0L,(long)total);
        double first=Math.Clamp(t/phaseMs,0,1), second=Math.Clamp((t-phaseMs)/phaseMs,0,1);
        static double Ease(double v)=>v*v*(3-2*v);
        return returning ? new(Ease(second),(byte)Math.Round(255*(1-Ease(first))),t<phaseMs,t>=total)
            : new(1-Ease(first),(byte)Math.Round(255*Ease(second)),t>=phaseMs,t>=total);
    }
    // A refresh is not an entry transition. Reject requests until the
    // existing face has actually reached full alpha and is visible.
    internal static bool CanRefresh(long elapsed,bool returning,byte alpha,bool visible,int phaseMs=FadeMs) =>
        elapsed>=2*(ValidPhase(phaseMs) ? phaseMs : FadeMs) && !returning && alpha==255 && visible;

    private static bool ValidPhase(int value) => value is 300 or 450 or 600;
    internal static bool TryOptions(string[] parts,out CapriTransformOptions options)
    {
        options=CapriTransformOptions.Default;
        if(parts.Length is 17 or 20) return true;
        if(parts.Length is not (23 or 24 or 25) || parts[20] is not ("fade" or "scanline" or "glitch" or "pixel" or "random") ||
            !int.TryParse(parts[21],out int phase) || !ValidPhase(phase) ||
            !int.TryParse(parts[22],out int level) || level is <1 or >3) return false;
        int chance=50;
        if(parts.Length>=24 && (!int.TryParse(parts[23],out chance) || chance is <0 or >100)) return false;
        string placement=parts.Length==25 ? parts[24] : "screen";
        if(placement is not ("screen" or "inherit" or "window")) return false;
        options=new(parts[20],phase,level,chance,placement);
        return true;
    }
    internal static string ResolveEffect(string effect,int pick) => effect=="random" ?
        (Math.Clamp(pick,0,2) switch {0=>"scanline",1=>"glitch",_=>"pixel"}) : effect;
    internal static (int Columns,int Rows) MaskGrid(string effect,int intensity)
    {
        int level=Math.Clamp(intensity,1,3);
        return effect=="pixel" ? (6+2*level,4+2*level) : (1,8+4*level);
    }
    // A stable reveal order: no strobing, new random frame or screen-wide flash.
    internal static bool TileVisible(string effect,int index,int count,byte alpha)
    {
        if(count<=0 || index<0 || index>=count || alpha==0) return false;
        if(alpha==255 || effect=="fade") return true;
        int rank=effect switch {
            "glitch" => (int)((long)index*7%count),
            "pixel" => (int)(((long)index*37+17)%count),
            _ => index
        };
        return rank<(int)((long)alpha*count/255);
    }

    // The native strip occupies only the body half, never the face half.
    internal static string BodyTransitionClip(bool returning,string pose,Func<string,bool> available)
    {
        if(returning)
        {
            string arrival=pose=="perch" ? "perch_arrive" : "arrive";
            return available(arrival) ? arrival : "";
        }
        string surface=pose switch {
            "perch"=>"perch_leave", "laydown"=>"laydown_leave", _=>"leave"
        };
        return available(surface) ? surface : "";
    }
    internal static int BodyTransitionFrame(long elapsed,int phaseMs,bool returning)
    {
        int frames=returning ? 14 : 12;
        double progress=Math.Clamp((elapsed-(returning ? (double)phaseMs : 0))/Math.Max(1,phaseMs),0,1);
        return Math.Min(frames-1,(int)(progress*frames));
    }
    internal static bool ChoosePerch(int chance,int roll,bool eligible) =>
        eligible && chance is >=0 and <=100 && roll is >=0 and <100 && roll<chance;
    internal static bool TravelStyle(string style) => style is
        "electric" or "glitch" or "electric-glitch" or "capri-glitch" or "capri-ribbons";
    internal static bool CanStart(CapriInteractionContext context,bool occluded,double opacity,bool updating) =>
        !context.Falling && !occluded && (updating || opacity>=.99) && CapriFaceExpressionPolicy.CanShowLive(context);
}
