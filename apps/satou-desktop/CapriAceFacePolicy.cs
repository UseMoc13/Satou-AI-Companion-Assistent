using System;
using System.Drawing;

namespace Satou.Desktop;

internal readonly record struct CapriAceFaceCommand(string Id,string Label,string Eye,string Mouth,string Effect,int Duration,string[] Aliases);
internal readonly record struct CapriAceFaceFrame(string Effect,long Elapsed,int Duration)
{
    internal bool Active=>Duration>0 && Elapsed>=0 && Elapsed<Duration;
    internal double Progress=>Math.Clamp(Elapsed/(double)Math.Max(1,Duration),0,1);
}
internal static class CapriAceFacePolicy
{
    internal static readonly CapriAceFaceCommand[] Catalog={
        new("face-smile","Senyum","eyes_happy.png","mouth_smile.png","none",3000,new[]{"senyum","senyum dong"}),
        new("face-angry","Marah","eyes_angry.png","mouth_frown.png","none",3000,new[]{"coba marah","wajah marah"}),
        new("face-laugh","Tertawa","eyes_laugh.png","mouth_laugh.png","none",3000,new[]{"tertawa","coba tertawa"}),
        new("face-sad","Sedih","eyes_sad.png","mouth_frown.png","none",3000,new[]{"wajah sedih","coba sedih"}),
        new("face-smug","Jahil","eyes_smug.png","mouth_grin.png","none",3000,new[]{"wajah jahil"}),
        new("face-surprised","Terkejut","eyes_surprised.png","mouth_round.png","none",3000,new[]{"wajah terkejut"}),
        new("face-confused","Bingung","eyes_suspicious.png","mouth_half.png","question",3000,new[]{"wajah bingung"}),
        new("face-sleepy","Wajah mengantuk","eyes_sleepy.png","mouth_closed.png","sleep",5000,new[]{"wajah mengantuk","tutup mata"}),
        new("face-excited","Bersemangat","eyes_excited.png","mouth_wide.png","none",3000,new[]{"wajah semangat"}),
        new("face-scared","Takut","eyes_scared.png","mouth_round.png","none",3000,new[]{"wajah takut"}),
        new("face-heart","Mata hati","eyes_heart.png","mouth_smile.png","heart",3000,new[]{"mata hati"}),
        new("face-tongue","Julurkan lidah","eyes_flirty.png","mouth_tongue.png","none",3000,new[]{"julurkan lidah"}),
        new("face-pout","Cemberut","eyes_squint.png","mouth_pout.png","none",3000,new[]{"cemberut"}),
        new("face-look-left","Lihat kiri","eyes_look_left.png","","none",3000,new[]{"lihat ke kiri"}),
        new("face-look-right","Lihat kanan","eyes_look_right.png","","none",3000,new[]{"lihat ke kanan"}),
        new("face-look-up","Lihat atas","eyes_look_up.png","","none",3000,new[]{"lihat ke atas"}),
        new("face-look-down","Lihat bawah","eyes_look_down.png","","none",3000,new[]{"lihat ke bawah"}),
        new("face-blink","Kedip","eyes_blink.png","","none",250,new[]{"kedipkan mata","kedip"}),
        new("face-wink","Wink","eyes_default.png","","wink",600,new[]{"kedipkan satu mata","wink"}),
        new("face-expand","Eye Expansion","eyes_default.png","","expand",2000,new[]{"besarkan mata","buat matamu lebih besar"}),
        new("face-multi-eye","Multi Eye","eyes_default.png","mouth_grin.png","multi-eye",2500,new[]{"munculkan banyak mata","multi eye"}),
        new("face-scan","Scanning Face","eyes_target.png","mouth_closed.png","scan",2500,new[]{"scan wajah","pindai wajah"}),
        new("face-fragment","Digital Fragment","","","fragment",2000,new[]{"pecahkan wajah","digital fragment"}),
        new("face-dissolve","Pixel Dissolve","","","dissolve",2000,new[]{"menghilang sebentar","pixel dissolve"}),
        new("face-echo","Holographic Echo","","","echo",2500,new[]{"echo wajah","bayangan wajah"}),
        new("face-morph","Expression Morph","eyes_happy.png","mouth_smile.png","morph",2000,new[]{"ubah ekspresi","expression morph"}),
        new("face-reset","Kembali normal","","","none",0,new[]{"wajah normal","reset wajah"})
    };
    internal static bool TryId(string id,out CapriAceFaceCommand command)
    {
        foreach(var item in Catalog) if(item.Id==id){command=item;return true;}
        command=default;return false;
    }
    internal static bool TryParse(string? text,out CapriAceFaceCommand command)
    {
        command=default;
        if(string.IsNullOrWhiteSpace(text)||text.Length>160)return false;
        foreach(char c in text) if(char.IsControl(c))return false;
        string value=text.Trim().ToLowerInvariant();
        if(value.StartsWith("/avatar ",StringComparison.Ordinal))return TryId(value[8..].Trim(),out command);
        if(!value.StartsWith("capri,",StringComparison.Ordinal)&&!value.StartsWith("capri ",StringComparison.Ordinal))return false;
        value=value[6..].Trim().TrimEnd('.').Trim();
        foreach(var item in Catalog) foreach(var alias in item.Aliases)
            if(value==alias){command=item;return true;}
        return false;
    }
    internal static string Block(bool enabled,bool session,bool standalone,bool safe)
    {
        if(!session)return "CAPRI_INACTIVE";
        if(!enabled)return "CONTROL_OFF";
        if(!standalone)return "MODE_UNSUPPORTED";
        return safe?"":"BUSY";
    }
    internal static (int Eye,int Mouth) Pair(CapriAceFaceCommand command,int baseEye,int baseMouth,bool flip)
    {
        string eye=command.Eye;
        if(flip) eye=eye switch {"eyes_look_left.png"=>"eyes_look_right.png","eyes_look_right.png"=>"eyes_look_left.png",_=>eye};
        return (eye.Length==0?baseEye:Array.IndexOf(CapriFaceExpressionPolicy.Eyes,eye),
            command.Mouth.Length==0?baseMouth:Array.IndexOf(CapriFaceExpressionPolicy.Mouths,command.Mouth));
    }
    internal static double Pulse(CapriAceFaceFrame frame)=>frame.Active?Math.Sin(Math.PI*frame.Progress):0;
    internal static bool TileVisible(int index,CapriAceFaceFrame frame)
    {
        if(!frame.Active)return true;
        int threshold=(int)Math.Round(Pulse(frame)*64);
        return (index*37+17)%64>=threshold;
    }
    internal static int BandShift(int index,CapriAceFaceFrame frame,int width)
        =>frame.Active?(int)Math.Round(Math.Sin(index*2.1+frame.Elapsed*.025)*Math.Min(12,width/14.0)*Pulse(frame)):0;
    internal static string Help()=>string.Join("\r\n",Array.ConvertAll(Catalog,x=>"/avatar "+x.Id+" — "+x.Label));
}
