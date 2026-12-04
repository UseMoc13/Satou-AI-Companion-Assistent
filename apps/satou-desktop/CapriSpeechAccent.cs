using System;
using System.Linq;

namespace Satou.Desktop;

// Local phrase accents from actual playback-start notifications, not tokens.
// Only request identifier, cumulative length and bounded cue timing retained.
internal sealed class CapriSpeechAccent
{
    private static readonly (string Phrase, string Cue)[] Markers = {
        ("cie", "speech-teasing"), ("dasar kamu", "speech-teasing"),
        ("ketahuan nih", "speech-teasing"), ("ngaku aja", "speech-teasing"),
        ("hehe", "mood-playful"), ("hihi", "mood-playful"),
        ("aku bercanda", "mood-playful"), ("cuma bercanda", "mood-playful"),
        ("iseng aja", "mood-playful"),
        ("selamat", "mood-happy"), ("keren", "mood-happy"), ("hebat", "mood-happy"),
        ("mantap", "mood-happy"), ("aku ikut senang", "mood-happy"),
        ("kerja bagus", "mood-happy"),
        ("jangan-jangan", "mood-curious"), ("aku penasaran", "mood-curious"),
        ("jadi penasaran", "mood-curious"), ("menarik juga ya", "mood-curious"),
        ("kedengarannya berat", "speech-sympathetic"), ("pasti berat", "speech-sympathetic"),
        ("wajar kalau kamu sedih", "speech-sympathetic"), ("aku turut sedih", "speech-sympathetic"),
        ("aku ikut sedih", "speech-sympathetic"), ("pasti bikin kecewa", "speech-sympathetic"),
        ("aku nggak nyangka", "speech-surprised"), ("aku tidak menyangka", "speech-surprised"),
        ("aku kaget", "speech-surprised"), ("aku terkejut", "speech-surprised"),
        ("di luar dugaanku", "speech-surprised"),
        ("syukurlah", "speech-relieved"), ("akhirnya beres", "speech-relieved"),
        ("akhirnya berhasil", "speech-relieved"), ("aku lega", "speech-relieved"),
        ("aku fokus dulu", "mood-focused"), ("mari kita cek dulu", "mood-focused"),
        ("kita urai satu per satu", "mood-focused"), ("coba kita telusuri", "mood-focused"),
        ("kocak banget", "speech-laughing"), ("aku sampai ketawa", "speech-laughing"),
        ("lucu banget", "speech-laughing"), ("bikin aku ngakak", "speech-laughing"),
        ("jangan dilanjutkan dulu", "speech-cautious"), ("hati-hati ya", "speech-cautious"),
        ("sebaiknya berhenti dulu", "speech-cautious"), ("ini perlu diwaspadai", "speech-cautious"),
        ("aku nggak sabar", "speech-excited"), ("aku tidak sabar", "speech-excited"),
        ("aku antusias banget", "speech-excited"), ("wah, seru banget", "speech-excited")
    };
    private static readonly string[] SpeechCues = Markers.Select(marker => marker.Cue).Distinct().ToArray();
    internal static ReadOnlySpan<string> Cues => SpeechCues;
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

    private static bool IsNegated(ReadOnlySpan<char> phrase, int index)
    {
        if (index == 0 || !char.IsWhiteSpace(phrase[index - 1])) return false;
        var prefix = phrase[..index].TrimEnd();
        int start = prefix.Length;
        while (start > 0 && Word(prefix[start - 1])) start--;
        return prefix[start..].ToString().ToLowerInvariant() is
            "tidak" or "nggak" or "enggak" or "gak" or "ga" or "bukan" or "belum" or "jangan";
    }

    internal static (string Cue,int Index) Find(ReadOnlySpan<char> phrase)
    {
        if(phrase.Length==0 || phrase.Length>4000 || phrase.IndexOf((char)96)>=0 ||
            phrase.IndexOfAny('"', '“', '”')>=0 ||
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
                if((at==0 || !Word(phrase[at-1])) && (after==phrase.Length || !Word(phrase[after])) &&
                    !IsNegated(phrase, at))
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
        Array.IndexOf(SpeechCues, accent) >= 0 ? accent : existing;
}
