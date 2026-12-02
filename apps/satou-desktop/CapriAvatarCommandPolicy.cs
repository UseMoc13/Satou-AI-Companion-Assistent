using System;
using System.Collections.Generic;

namespace Satou.Desktop;

internal enum CapriAvatarCommandMode { Any, Body, Face, Possessed, Hidden }
internal readonly record struct CapriAvatarCommand(string Id,string Label,CapriAvatarCommandMode Mode,string[] Aliases);
internal static class CapriAvatarCommandPolicy
{
    internal static readonly CapriAvatarCommand[] Catalog={
        new("help","Daftar perintah",CapriAvatarCommandMode.Any,new[]{"bantuan avatar","perintah avatar","avatar commands"}),
        new("status","Status avatar",CapriAvatarCommandMode.Any,new[]{"status avatar","mode apa","avatar status"}),
        new("stop","Hentikan aksi avatar",CapriAvatarCommandMode.Any,new[]{"hentikan aksi avatar","stop avatar","berhenti bergerak"}),
        new("body","Mode Body",CapriAvatarCommandMode.Any,new[]{"jadi body","mode body","jadi avatar penuh","kembali jadi body"}),
        new("face","Mode Floating Face",CapriAvatarCommandMode.Body,new[]{"jadi face","mode face","mode wajah","jadi floating face"}),
        new("possess","Rasuki foreground (pilih dalam 3 detik)",CapriAvatarCommandMode.Face,new[]{"rasuki jendela ini","masuk ke jendela ini","pilih jendela"}),
        new("release","Lepaskan possession",CapriAvatarCommandMode.Possessed,new[]{"keluar dari jendela","lepas possession","lepaskan jendela"}),
        new("idle","Kembali idle",CapriAvatarCommandMode.Body,new[]{"berdiri","kembali normal","idle"}),
        new("dance","Menari",CapriAvatarCommandMode.Body,new[]{"menari","coba menari","dance"}),
        new("sleep","Tidur",CapriAvatarCommandMode.Body,new[]{"tidur","tidur dulu","sleep"}),
        new("wake","Bangun",CapriAvatarCommandMode.Body,new[]{"bangun","wake"}),
        new("glitch","Glitch tubuh",CapriAvatarCommandMode.Body,new[]{"glitch","efek glitch"}),
        new("hop","Lompat jahil",CapriAvatarCommandMode.Body,new[]{"lompat","lompat sekali","hop"}),
        new("face-left","Hadap kiri",CapriAvatarCommandMode.Body,new[]{"hadap kiri","hadap ke kiri"}),
        new("face-right","Hadap kanan",CapriAvatarCommandMode.Body,new[]{"hadap kanan","hadap ke kanan"}),
        new("up","Naik",CapriAvatarCommandMode.Body,new[]{"naik","naik sedikit"}),
        new("down","Turun",CapriAvatarCommandMode.Body,new[]{"turun","turun sedikit"}),
        new("perch-taskbar","Duduk di taskbar",CapriAvatarCommandMode.Body,new[]{"duduk di taskbar"}),
        new("lay-taskbar","Berbaring di taskbar",CapriAvatarCommandMode.Body,new[]{"berbaring di taskbar"}),
        new("perch-window","Duduk di jendela acak",CapriAvatarCommandMode.Body,new[]{"duduk di jendela acak"}),
        new("lay-window","Berbaring di jendela acak",CapriAvatarCommandMode.Body,new[]{"berbaring di jendela acak"}),
        new("teleport","Teleport acak",CapriAvatarCommandMode.Body,new[]{"teleport acak","pindah acak"})
    };
    internal static bool TryId(string id,out CapriAvatarCommand command)
    {
        foreach(var item in Catalog) if(item.Id==id) {command=item;return true;}
        command=default;return false;
    }
    // Exact local commands only. Unprefixed chat, questions, negation and sequences
    // never acquire execution authority from a substring or model response.
    internal static bool TryParse(string? text,out CapriAvatarCommand command,out bool explicitSlash)
    {
        command=default;explicitSlash=false;
        if(string.IsNullOrWhiteSpace(text) || text.Length>160) return false;
        foreach(char c in text) if(char.IsControl(c)) return false;
        string value=text.Trim().ToLowerInvariant();
        explicitSlash=value=="/avatar" || value.StartsWith("/avatar ",StringComparison.Ordinal);
        if(explicitSlash)
        {
            string id=value.Length==7?"help":value[8..].Trim();
            return TryId(id,out command);
        }
        if(!value.StartsWith("capri,",StringComparison.Ordinal) && !value.StartsWith("capri ",StringComparison.Ordinal)) return false;
        value=value[6..].Trim().TrimEnd('.').Trim();
        foreach(var item in Catalog)
            foreach(string alias in item.Aliases)
                if(value==alias) {command=item;return true;}
        return false;
    }
    internal static bool Compatible(CapriAvatarCommand command,CapriAvatarCommandMode mode)=>
        command.Mode==CapriAvatarCommandMode.Any || command.Mode==mode;
    internal static string Block(CapriAvatarCommand command,CapriAvatarCommandMode mode,bool enabled,bool session,bool busy)
    {
        if(!session) return "CAPRI_INACTIVE";
        if(command.Id is "help" or "status") return "";
        if(!enabled) return "CONTROL_OFF";
        if(command.Id=="stop") return "";
        if(busy) return "BUSY";
        if(!Compatible(command,mode)) return "MODE_UNSUPPORTED";
        if(mode==CapriAvatarCommandMode.Hidden) return "AVATAR_HIDDEN";
        return "";
    }
    internal static string Help()=>string.Join("\r\n",Array.ConvertAll(Catalog,x=>"/avatar "+x.Id+" — "+x.Label));
    internal static bool VoiceId(string id)
    {
        if(id.Length!=36 || !id.StartsWith("ace-",StringComparison.Ordinal)) return false;
        foreach(char c in id[4..]) if(!(c>='0' && c<='9' || c>='a' && c<='f')) return false;
        return true;
    }
}


// Standing consent is scoped only to ACE avatar actions, never OS tools.
internal static class CapriAvatarControlPreferences
{
    internal static string PathFor(string root)=>System.IO.Path.Combine(root,"workspace","avatar","capri-avatar-control-v1.txt");
    internal static bool Load(string? root)
    {
        if(string.IsNullOrWhiteSpace(root)) return false;
        try
        {
            string path=PathFor(root);
            if(!CapriHeadPatPreferences.SafePath(path)) return false;
            using var stream=new System.IO.FileStream(path,System.IO.FileMode.Open,System.IO.FileAccess.Read,System.IO.FileShare.Read);
            if(stream.Length!=4) return false;
            Span<byte> bytes=stackalloc byte[4];stream.ReadExactly(bytes);
            return bytes.SequenceEqual("true"u8);
        }
        catch(System.IO.FileNotFoundException) {return true;} // owner requested default ON until explicitly disabled
        catch(System.IO.DirectoryNotFoundException) {return true;}
        catch(Exception ex) when(ex is System.IO.IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        {return false;}
    }
    internal static bool Save(string? root,bool enabled)=>!string.IsNullOrWhiteSpace(root) &&
        CapriHeadPatPreferences.SaveText(PathFor(root),enabled?"true":"false");
}
internal readonly record struct CapriBodyStep(string Id,int Seconds);
internal static class CapriBodySequencePolicy
{
    internal const int MaxSteps=8, MaxSeconds=15, StepTimeoutMs=12000, TotalTimeoutMs=120000;
    internal static bool Timed(string id)=>id is "dance" or "sleep";
    internal static bool IsTarget(string id)=>id is "perch-target" or "lay-target" or "cursor";
    internal static bool Valid(CapriBodyStep step)
    {
        bool known=IsTarget(step.Id) || (CapriAvatarCommandPolicy.TryId(step.Id,out var cmd) && cmd.Mode==CapriAvatarCommandMode.Body && step.Id!="face");
        return known && (step.Seconds==0 || (Timed(step.Id) && step.Seconds>=1 && step.Seconds<=MaxSeconds));
    }
    internal static bool TryWire(string? wire,out CapriBodyStep[] steps)
    {
        steps=Array.Empty<CapriBodyStep>();
        if(string.IsNullOrEmpty(wire) || wire.Length>256 || !wire.StartsWith("plan:",StringComparison.Ordinal)) return false;
        var parts=wire[5..].Split(';');
        if(parts.Length<1 || parts.Length>MaxSteps) return false;
        var list=new List<CapriBodyStep>();
        foreach(string part in parts)
        {
            var fields=part.Split(',');
            if(fields.Length!=2 || fields[1].Length is <1 or >2 || !int.TryParse(fields[1],System.Globalization.NumberStyles.None,System.Globalization.CultureInfo.InvariantCulture,out int seconds)) return false;
            var step=new CapriBodyStep(fields[0],seconds);
            if(!Valid(step)) return false;
            list.Add(step);
        }
        steps=list.ToArray();return true;
    }
    internal static string Wire(CapriBodyStep[] steps)=>"plan:"+string.Join(";",Array.ConvertAll(steps,x=>x.Id+","+x.Seconds.ToString(System.Globalization.CultureInfo.InvariantCulture)));
    internal static bool TryParse(string? text,out CapriBodyStep[] steps)
    {
        steps=Array.Empty<CapriBodyStep>();
        if(string.IsNullOrWhiteSpace(text) || text.Length>160) return false;
        foreach(char c in text) if(char.IsControl(c)) return false;
        string value=text.Trim().ToLowerInvariant().TrimEnd('.').Trim();
        bool slash=value.StartsWith("/avatar sequence ",StringComparison.Ordinal);
        if(slash) value=value[17..].Trim();
        else if(value.StartsWith("capri,",StringComparison.Ordinal)||value.StartsWith("capri ",StringComparison.Ordinal)) value=value[6..].Trim();
        else return false;
        var parts=value.Split(" lalu ",StringSplitOptions.None);
        var list=new List<CapriBodyStep>();
        bool advanced=slash||parts.Length>1;
        foreach(string raw in parts)
        {
            string part=raw.Trim();int seconds=0,repeat=1;
            var duration=System.Text.RegularExpressions.Regex.Match(part,@"^(.+) selama ([0-9]{1,2}) detik$");
            if(duration.Success) {part=duration.Groups[1].Value;seconds=int.Parse(duration.Groups[2].Value,System.Globalization.CultureInfo.InvariantCulture);if(seconds<1||seconds>MaxSeconds)return false;advanced=true;}
            var times=System.Text.RegularExpressions.Regex.Match(part,@"^(.+) (1|2|3|4|5|satu|dua|tiga|empat|lima) kali$");
            if(times.Success)
            {
                if(seconds!=0)return false;
                part=times.Groups[1].Value;repeat=times.Groups[2].Value switch {"satu"=>1,"dua"=>2,"tiga"=>3,"empat"=>4,"lima"=>5,_=>int.Parse(times.Groups[2].Value,System.Globalization.CultureInfo.InvariantCulture)};advanced=true;
            }
            string id=part switch {"duduk di jendela ini" or "perch-target"=>"perch-target","berbaring di jendela ini" or "lay-target"=>"lay-target","dekat mouse" or "sini dekat mouse" or "cursor"=>"cursor",_=>""};
            if(id.Length>0) advanced=true;
            else if(slash && CapriAvatarCommandPolicy.TryId(part,out var direct)) id=direct.Id;
            else if(CapriAvatarCommandPolicy.TryParse("Capri, "+part,out var parsed,out _)) id=parsed.Id;
            var step=new CapriBodyStep(id,seconds);
            if(!Valid(step) || (repeat>1 && id!="hop") || list.Count+repeat>MaxSteps) return false;
            for(int i=0;i<repeat;i++) list.Add(step);
        }
        if(!advanced||list.Count==0)return false;
        steps=list.ToArray();return true;
    }
}
