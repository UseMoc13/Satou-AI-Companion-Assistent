using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Windows.Forms;

namespace Satou.Desktop;

internal static class KeyboardShortcuts
{
    internal static Dictionary<string,string> Defaults()=>new(StringComparer.Ordinal){
        ["mic"]="F9",
        ["confirm"]="F8",
        ["edit"]="F7",
        ["cancel-extra"]="",
        ["gesture-stop-extra"]="",
        ["chat"]="Ctrl+Alt+C",
        ["capri-chat"]="Ctrl+Alt+P",
        ["all-chat"]="",
        ["quick-input"]="",
        ["tools"]="",
        ["settings"]="",
        ["recall"]="",
        ["hide"]="",
        ["body-face"]="",
        ["gesture-start"]="",
        ["pc-stop"]="",
        ["dock-toggle"]="Ctrl+Alt+D",
    };
    internal static readonly string[] Voice={"mic","confirm","edit","cancel-extra"};
    internal static string PathFor(string root)=>Path.Combine(root,"workspace","avatar","keyboard-shortcuts.json");
    internal static bool TryChord(string value,out uint mods,out uint key,out string canonical)
    {
        mods=key=0;canonical="";
        if(value==null||value.Length>40)return false;
        if(value.Length==0)return true;
        var parts=value.Split('+');
        if(parts.Length>4||parts.Any(p=>p.Length==0))return false;
        foreach(var p in parts.Take(parts.Length-1))
        {
            uint bit=p switch{"Alt"=>1u,"Ctrl"=>2u,"Shift"=>4u,_=>0u};
            if(bit==0||(mods&bit)!=0)return false;
            mods|=bit;
        }
        var k=parts[^1];
        if(k.Length>=2&&k[0]=='F'&&int.TryParse(k[1..],out int n)&&n>=1&&n<=24&&n!=12&&k=="F"+n)
            key=(uint)(0x70+n-1);
        else if(k.Length==4&&k.StartsWith("Num",StringComparison.Ordinal)&&k[3]>='0'&&k[3]<='9')
            key=(uint)(0x60+k[3]-'0');
        else if((key=k switch{"NumMultiply"=>0x6Au,"NumAdd"=>0x6Bu,"NumSubtract"=>0x6Du,
            "NumDecimal"=>0x6Eu,"NumDivide"=>0x6Fu,_=>0u})!=0){}
        else if(k.Length==1&&((k[0]>='A'&&k[0]<='Z')||(k[0]>='0'&&k[0]<='9'))&&(mods&3)!=0)
            key=k[0];
        else return false;
        // Preserve terminal exit, Escape and physical F12.
        if(mods==2&&key=='C')return false;
        canonical=((mods&2)!=0?"Ctrl+":"")+((mods&1)!=0?"Alt+":"")+((mods&4)!=0?"Shift+":"")+k;
        return true;
    }
    internal static bool TryCaptureChord(Keys data,out string canonical)
    {
        canonical="";
        Keys key=data&Keys.KeyCode;
        int vk=(int)key;
        string suffix=vk>=0x70&&vk<=0x87?"F"+(vk-0x70+1):
            vk>=0x60&&vk<=0x69?"Num"+(vk-0x60):
            vk switch {0x6A=>"NumMultiply",0x6B=>"NumAdd",0x6D=>"NumSubtract",
                0x6E=>"NumDecimal",0x6F=>"NumDivide",
                _=>(vk>=0x41&&vk<=0x5A)||(vk>=0x30&&vk<=0x39)?((char)vk).ToString():""};
        if(suffix.Length==0)return false;
        string candidate=((data&Keys.Control)!=0?"Ctrl+":"")+
            ((data&Keys.Alt)!=0?"Alt+":"")+((data&Keys.Shift)!=0?"Shift+":"")+suffix;
        return TryChord(candidate,out _,out _,out canonical);
    }
    internal static bool Validate(Dictionary<string,string> map,out Dictionary<string,string> normalized,out string error)
    {
        normalized=new(StringComparer.Ordinal);error="";
        var keys=Defaults();
        if(map.Count!=keys.Count||!keys.Keys.All(map.ContainsKey)){error="Daftar action tidak lengkap.";return false;}
        var used=new HashSet<string>(StringComparer.Ordinal);
        foreach(var id in keys.Keys)
        {
            if(!TryChord(map[id],out _,out _,out var chord)){error="Shortcut tidak valid: "+id;return false;}
            if(chord.Length>0&&!used.Add(chord)){error="Shortcut duplikat: "+chord;return false;}
            normalized[id]=chord;
        }
        return true;
    }
    internal static Dictionary<string,string> Load(string? root,out string status)
    {
        status="Default";
        if(string.IsNullOrWhiteSpace(root))return Defaults();
        try
        {
            var path=PathFor(root);
            if(!CapriHeadPatPreferences.SafePath(path))throw new IOException();
            if(!File.Exists(path))return Defaults();
            using var stream=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read);
            if(stream.Length is <1 or >8192)throw new IOException();
            using var doc=JsonDocument.Parse(stream);
            var map=new Dictionary<string,string>(StringComparer.Ordinal);
            foreach(var field in doc.RootElement.EnumerateObject())
                if(field.Value.ValueKind!=JsonValueKind.String||!map.TryAdd(field.Name,field.Value.GetString()!))
                    throw new InvalidDataException();
            if(!map.ContainsKey("dock-toggle")&&map.Count==Defaults().Count-1&&
                Defaults().Keys.Where(k=>k!="dock-toggle").All(map.ContainsKey))
            {
                map["dock-toggle"]="Ctrl+Alt+D";
                if(!Validate(map,out _,out _))map["dock-toggle"]="";
            }
            if(!Validate(map,out var result,out _))throw new InvalidDataException();
            status="Custom";return result;
        }
        catch(Exception){status="Konfigurasi invalid · default aktif";return Defaults();}
    }
    internal static bool Save(string? root,Dictionary<string,string> map,out string error)
    {
        if(!Validate(map,out var normalized,out error))return false;
        if(string.IsNullOrWhiteSpace(root)){error="Project root tidak tersedia.";return false;}
        if(!CapriHeadPatPreferences.SaveText(PathFor(root),JsonSerializer.Serialize(normalized,new JsonSerializerOptions{WriteIndented=true})))
        {error="Gagal menyimpan file.";return false;}
        return true;
    }
}

// Native registration is desktop-only; never inject input or grant tools.
internal sealed class DesktopShortcutWindow:NativeWindow,IDisposable
{
    [DllImport("user32.dll",SetLastError=true)]
    private static extern bool RegisterHotKey(IntPtr hwnd,int id,uint modifiers,uint key);
    [DllImport("user32.dll",SetLastError=true)]
    private static extern bool UnregisterHotKey(IntPtr hwnd,int id);
    private readonly Dictionary<int,string> active=new();
    private readonly Action<string> invoke;
    private readonly Dictionary<string,string> mapping;
    private bool capturePaused;
    internal static event Action<bool>? CaptureChanged;
    internal static void SetCapture(bool active)=>CaptureChanged?.Invoke(active);
    internal DesktopShortcutWindow(Dictionary<string,string> map,Action<string> action)
    {
        invoke=action;mapping=new Dictionary<string,string>(map,StringComparer.Ordinal);
        CreateHandle(new CreateParams{Caption="Satou.KeyboardShortcuts",Parent=new IntPtr(-3)});
        RegisterMapping();
        CaptureChanged+=OnCaptureChanged;
    }
    private void RegisterMapping()
    {
        int id=1;
        foreach(var entry in mapping)
        {
            if(KeyboardShortcuts.Voice.Contains(entry.Key)||entry.Value.Length==0||
                !KeyboardShortcuts.TryChord(entry.Value,out uint mods,out uint key,out _))continue;
            if(RegisterHotKey(Handle,id,mods|0x4000,key))active[id]=entry.Key;
            else Program.LogDesktopLifecycle("shortcut_conflict_"+entry.Key);
            id++;
        }
    }
    private void UnregisterMapping()
    {
        if(Handle==IntPtr.Zero)return;
        foreach(int id in active.Keys)UnregisterHotKey(Handle,id);
        active.Clear();
    }
    private void OnCaptureChanged(bool paused)
    {
        if(capturePaused==paused||Handle==IntPtr.Zero)return;
        capturePaused=paused;
        if(paused)UnregisterMapping();else RegisterMapping();
    }
    protected override void WndProc(ref Message m)
    {
        if(m.Msg==0x0312&&capturePaused)return;
        if(m.Msg==0x0312&&active.TryGetValue(m.WParam.ToInt32(),out var action))
        {try{invoke(action);}catch(Exception){Program.LogDesktopLifecycle("shortcut_failed_"+action);}return;}
        base.WndProc(ref m);
    }
    public void Dispose()
    {
        CaptureChanged-=OnCaptureChanged;
        if(Handle==IntPtr.Zero)return;
        UnregisterMapping();DestroyHandle();
    }
}
