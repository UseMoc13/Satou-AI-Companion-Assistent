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
