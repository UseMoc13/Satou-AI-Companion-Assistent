using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Serialization;
namespace Satou.Desktop;

internal sealed record CapriSfxEvent(bool Enabled,string Sound,int Volume,int Cooldown);
internal sealed record CapriSfxPreferences(int Version,bool Enabled,int Volume,Dictionary<string,bool> Groups,Dictionary<string,CapriSfxEvent> Events)
{
    internal static readonly string[] Sounds={"none","random-blip","capri_appear","capri_vanish","capri_blip_1","capri_blip_2","capri_blip_3","capri_blip_4","ui_hover","capri_hack","capri_bolt","capri_storm"};
    internal static readonly Dictionary<string,string> Catalog=new(StringComparer.Ordinal){
        ["avatar-appear"]="Transformation",
        ["avatar-vanish"]="Transformation",
        ["teleport-appear"]="Transformation",
        ["teleport-vanish"]="Transformation",
        ["mode-appear"]="Transformation",
        ["mode-vanish"]="Transformation",
        ["possession-appear"]="Transformation",
        ["possession-vanish"]="Transformation",
        ["sit"]="Body",
        ["lay"]="Body",
        ["landing"]="Body",
        ["hop"]="Body",
        ["dance"]="Body",
        ["sleep"]="Body",
        ["wake"]="Body",
        ["drag"]="Body",
        ["drop"]="Body",
        ["face-smile"]="Floating Face",
        ["face-angry"]="Floating Face",
        ["face-laugh"]="Floating Face",
        ["face-sad"]="Floating Face",
        ["face-smug"]="Floating Face",
        ["face-surprised"]="Floating Face",
        ["face-confused"]="Floating Face",
        ["face-sleepy"]="Floating Face",
        ["face-excited"]="Floating Face",
        ["face-scared"]="Floating Face",
        ["face-heart"]="Floating Face",
        ["face-tongue"]="Floating Face",
        ["face-pout"]="Floating Face",
        ["face-look-left"]="Floating Face",
        ["face-look-right"]="Floating Face",
        ["face-look-up"]="Floating Face",
        ["face-look-down"]="Floating Face",
        ["face-blink"]="Floating Face",
        ["face-wink"]="Floating Face",
        ["face-expand"]="Floating Face",
        ["face-multi-eye"]="Floating Face",
        ["face-scan"]="Floating Face",
        ["face-fragment"]="Floating Face",
        ["face-dissolve"]="Floating Face",
        ["face-echo"]="Floating Face",
        ["face-morph"]="Floating Face",
        ["face-reset"]="Floating Face",
        ["face-ambient"]="Floating Face",
        ["headpat-start"]="Interaction",
        ["headpat-accept"]="Interaction",
        ["headpat-reject"]="Interaction",
        ["avatar-click"]="Interaction",
        ["menu-open"]="Interaction",
        ["menu-hover"]="Interaction",
        ["chat-open"]="Interaction",
        ["recommendation"]="Interaction",
        ["glitch"]="Mischief",
        ["clone-appear"]="Mischief",
        ["clone-vanish"]="Mischief",
        ["fake-cursor-appear"]="Mischief",
        ["fake-cursor-vanish"]="Mischief",
        ["peek"]="Mischief",
        ["cursor-chase"]="Mischief",
        ["explore"]="Mischief",
        ["before-speech"]="Voice",
        ["startup-speech"]="Voice",
        ["random-speech"]="Voice",
        ["mic-start"]="Voice",
        ["mic-end"]="Voice",
        ["confirmation"]="Voice",
        ["task-prepare"]="Task",
        ["task-execute"]="Task",
        ["task-step"]="Task",
        ["task-complete"]="Task",
        ["task-read"]="Task",
        ["task-screenshot"]="Task",
        ["task-ocr"]="Task",
        ["task-find"]="Task",
        ["gesture-start"]="Task",
    };
    private static readonly JsonSerializerOptions Options=new(){PropertyNamingPolicy=JsonNamingPolicy.CamelCase,WriteIndented=true,UnmappedMemberHandling=JsonUnmappedMemberHandling.Disallow};
    internal static string UserPath(string root)=>Path.Combine(root,"workspace","avatar","capri-sfx.json");
    internal static string DefaultPath(string root)=>Path.Combine(root,"config","capri-sfx.defaults.json");
    internal static string AssetPath(string root,string sound)=>Path.Combine(root,"workspace","audio","capri","sfx",sound+".wav");
    internal static bool Valid(CapriSfxPreferences? p)=>p!=null && p.Version==1 && p.Volume is >=0 and <=100 &&
        p.Groups!=null && p.Groups.Count==Catalog.Values.Distinct().Count() && Catalog.Values.All(p.Groups.ContainsKey) &&
        p.Events!=null && p.Events.Count==Catalog.Count && Catalog.Keys.All(p.Events.ContainsKey) &&
        p.Events.Values.All(e=>e!=null && Sounds.Contains(e.Sound,StringComparer.Ordinal) && e.Volume is >=0 and <=100 && e.Cooldown is >=250 and <=30000);
    private static bool Unique(JsonElement e)
    {
        if(e.ValueKind==JsonValueKind.Object)
        {
            var keys=new HashSet<string>(StringComparer.Ordinal);
            foreach(var v in e.EnumerateObject())if(!keys.Add(v.Name)||!Unique(v.Value))return false;
        }
        if(e.ValueKind==JsonValueKind.Array)foreach(var v in e.EnumerateArray())if(!Unique(v))return false;
        return true;
    }
    internal static CapriSfxPreferences Parse(string raw)
    {
        if(raw.Length>65536)throw new InvalidDataException("size");
        using var doc=JsonDocument.Parse(raw);
        if(!Unique(doc.RootElement))throw new InvalidDataException("duplicate");
        // Require complete keys; omitted bool/int fields must not silently change settings.
        bool Exact(JsonElement el,params string[] keys)=>el.ValueKind==JsonValueKind.Object &&
            el.EnumerateObject().Select(x=>x.Name).ToHashSet(StringComparer.Ordinal).SetEquals(keys);
        var top=doc.RootElement;
        if(!Exact(top,"version","enabled","volume","groups","events") || top.GetProperty("events").ValueKind!=JsonValueKind.Object ||
           !top.GetProperty("events").EnumerateObject().All(e=>Exact(e.Value,"enabled","sound","volume","cooldown")))
            throw new InvalidDataException("schema");
        var p=JsonSerializer.Deserialize<CapriSfxPreferences>(raw,Options);
        return Valid(p)?p!:throw new InvalidDataException("schema");
    }
    internal static CapriSfxPreferences Read(string path)
    {
        if(!CapriHeadPatPreferences.SafePath(path))throw new IOException("unsafe");
        using var stream=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read);
        if(stream.Length is <1 or >65536)throw new InvalidDataException("size");
        using var reader=new StreamReader(stream);return Parse(reader.ReadToEnd());
    }
    private static CapriSfxPreferences ApplyLegacyBodyBlipDefaults(CapriSfxPreferences preferences)
    {
        // Existing user files take precedence over defaults. Migrate only the old
        // shipped sit/lay cue (capri_blip_1) in memory so existing installations
        // receive the new random behavior without rewriting or discarding settings.
        var events=new Dictionary<string,CapriSfxEvent>(preferences.Events,StringComparer.Ordinal);
        foreach(string id in new[]{"sit","lay"})
        {
            if(events.TryGetValue(id,out var current) && current.Sound=="capri_blip_1")
                events[id]=current with { Sound="random-blip" };
        }
        return preferences with { Events=events };
    }
    internal static CapriSfxPreferences Load(string root)
    {
        string path=UserPath(root);
        if(!CapriHeadPatPreferences.SafePath(path))throw new IOException("unsafe");
        var preferences=Read(File.Exists(path)?path:DefaultPath(root));
        return ApplyLegacyBodyBlipDefaults(preferences);
    }
    internal static string Format(CapriSfxPreferences p)=>JsonSerializer.Serialize(p,Options);
    internal static bool Save(string root,CapriSfxPreferences p)=>Valid(p)&&CapriHeadPatPreferences.SaveText(UserPath(root),Format(p));
    internal bool Allows(string id)=>Enabled && Volume>0 && Catalog.TryGetValue(id,out var g) && Groups[g] &&
        Events.TryGetValue(id,out var e) && e.Enabled && e.Volume>0 && e.Sound!="none";
}
