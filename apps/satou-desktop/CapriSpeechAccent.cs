using System;

namespace Satou.Desktop;

// Local phrase accents from actual playback-start notifications, not tokens.
// Only request identifier, cumulative length and bounded cue timing retained.
internal sealed class CapriSpeechAccent
{
    private static readonly (string Phrase,string Cue)[] Markers={
        ("cie","speech-teasing"),("hehe","mood-playful"),("hihi","mood-playful"),
        ("dasar kamu","speech-teasing"),("aku bercanda","mood-playful"),
        ("selamat","mood-happy"),("keren","mood-happy"),("hebat","mood-happy"),
        ("mantap","mood-happy"),("jangan-jangan","mood-curious"),
        ("aku penasaran","mood-curious")
    };
    private string phase="idle",request="",cue="base";
    private int length;
    private long start=-1,end=-1,lastPacket=-1;
    internal void Reset()
    {
        request=""; length=0; cue="base"; start=end=lastPacket=-1;
    }
    internal void SetPhase(string value)
    {
        if(value==phase) return;
        phase=value;
        if(value!="speaking") Reset();
    }
    private static bool Word(char c) => char.IsLetterOrDigit(c) || c=='_';
    internal static (string Cue,int Index) Find(ReadOnlySpan<char> phrase)
    {
        if(phrase.Length==0 || phrase.Length>4000 || phrase.IndexOf((char)96)>=0 ||
            phrase.IndexOf("://",StringComparison.Ordinal)>=0) return ("base",-1);
        int best=int.MaxValue;
        string chosen="base";
        foreach(var marker in Markers)
        {
            int search=0;
            while(search<phrase.Length)
            {
                int rel=phrase[search..].IndexOf(marker.Phrase.AsSpan(),StringComparison.OrdinalIgnoreCase);
                if(rel<0) break;
                int at=search+rel,after=at+marker.Phrase.Length;
                if((at==0 || !Word(phrase[at-1])) && (after==phrase.Length || !Word(phrase[after])))
                { if(at<best) { best=at; chosen=marker.Cue; } break; }
                search=at+1;
            }
        }
        return best==int.MaxValue ? ("base",-1) : (chosen,best);
    }
    internal void Note(string id,string cumulative,long now)
    {
        if(phase is not ("processing" or "speaking") || id.Length==0 || id.Length>256 ||
            cumulative.Length==0 || cumulative.Length>4000 || now<0 || now<lastPacket ||
            now>long.MaxValue-14000) return;
        if(request!=id) { Reset(); request=id; }
        if(cumulative.Length<=length) return;
        var chunk=cumulative.AsSpan(length);
        length=cumulative.Length;
        lastPacket=now;
        cue="base"; start=end=-1;
        var found=Find(chunk);
        if(found.Index<0) return;
        int duration=Math.Clamp(chunk.Length*60+180,500,14000);
        int lead=Math.Clamp(found.Index*60,200,Math.Max(200,duration-300));
        start=now+lead;
        end=now+Math.Min(duration,lead+1100);
        cue=found.Cue;
    }
    internal string Current(long now) => phase=="speaking" && start>=0 && now>=start && now<end ? cue : "base";
    internal static string Select(string existing,bool auto,bool settled,string phase,string accent) =>
        existing=="base" && auto && settled && phase=="speaking" &&
        accent is ("speech-teasing" or "mood-playful" or "mood-happy" or "mood-curious") ? accent : existing;
}
