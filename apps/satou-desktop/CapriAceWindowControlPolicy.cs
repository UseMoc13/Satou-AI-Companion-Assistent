using System;
using System.IO;
using System.Drawing;
using System.Globalization;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

// Commands are constrained to the currently attached window; no fuzzy search
// over other processes, arbitrary handles, or executable paths.
internal readonly record struct CapriAceMonitor(string Device,Rectangle Bounds,Rectangle Work,bool Primary);

internal readonly record struct CapriAceUndo(CapriAceWindow Target,Rectangle Before,Rectangle After,CapriAceMonitor Monitor,long Expires);

internal static class CapriAceWindowControlPolicy
{
    internal const int TimeoutMs=8000, MaxMonitors=16, UndoLifetimeMs=120000;
    internal static bool CanUndo(CapriAceUndo undo,CapriAceWindow current,Rectangle actual,CapriAceMonitor monitor,long now)=>
        now<undo.Expires && CapriAcePossessionPolicy.Same(undo.Target,current) && actual==undo.After &&
        undo.Monitor==monitor && undo.Before.Width>0 && undo.Before.Height>0 && monitor.Work.Contains(undo.Before);
    internal static bool IsLayout(string action)=>action is "layout-fit" or "layout-top-left" or "layout-top-right" or "layout-bottom-left" or "layout-bottom-right";
    internal static bool IsScopedAdvanced(string action)=>action is "focus" or "window-status" or "undo-geometry" || IsLayout(action);
    internal static bool IsMonitorMove(string action)=>action=="monitor-primary" ||
        (action.StartsWith("monitor-",StringComparison.Ordinal) &&
        int.TryParse(action.AsSpan(8),NumberStyles.None,CultureInfo.InvariantCulture,out int n) &&
        n>=1 && n<=MaxMonitors && action=="monitor-"+n.ToString(CultureInfo.InvariantCulture));
    internal static CapriAceMonitor[] OrderMonitors(IEnumerable<CapriAceMonitor> source)
    {
        var rows=source.Take(MaxMonitors+1).ToArray();
        if(rows.Length==0 || rows.Length>MaxMonitors || rows.Count(x=>x.Primary)!=1 ||
            rows.Any(x=>string.IsNullOrWhiteSpace(x.Device) || x.Bounds.Width<=0 || x.Bounds.Height<=0 ||
                x.Work.Width<=0 || x.Work.Height<=0 || !x.Bounds.Contains(x.Work)) ||
            rows.Select(x=>x.Device).Distinct(StringComparer.Ordinal).Count()!=rows.Length)
            return Array.Empty<CapriAceMonitor>();
        return rows.OrderByDescending(x=>x.Primary).ThenBy(x=>x.Bounds.X).ThenBy(x=>x.Bounds.Y)
            .ThenBy(x=>x.Device,StringComparer.Ordinal).ToArray();
    }
    internal static bool SameMonitorLayout(CapriAceMonitor[] a,CapriAceMonitor[] b)=>
        a.Length>0 && a.SequenceEqual(b);
    internal static bool TryMonitorTarget(string action,CapriAceMonitor[] monitors,out CapriAceMonitor target)
    {
        target=default;
        if(monitors.Length==0 || !IsMonitorMove(action))return false;
        int index=action=="monitor-primary"?Array.FindIndex(monitors,x=>x.Primary):
            int.Parse(action.AsSpan(8),CultureInfo.InvariantCulture)-1;
        if(index<0 || index>=monitors.Length)return false;
        target=monitors[index];return true;
    }
    // Preserve the exact current window size; translate the offset from
    // the source working area, clamping only the position at destination.
    internal static bool TryMonitorGeometry(Rectangle current,Rectangle source,Rectangle destination,out Rectangle target)
    {
        target=Rectangle.Empty;
        if(current.Width<=0 || current.Height<=0 || source.Width<=0 || source.Height<=0 ||
            current.Width>destination.Width || current.Height>destination.Height)return false;
        long x=(long)destination.Left+current.Left-source.Left;
        long y=(long)destination.Top+current.Top-source.Top;
        x=Math.Clamp(x,(long)destination.Left,(long)destination.Right-current.Width);
        y=Math.Clamp(y,(long)destination.Top,(long)destination.Bottom-current.Height);
        target=new Rectangle((int)x,(int)y,current.Width,current.Height);
        return destination.Contains(target);
    }
    internal static string App(string name)=>CapriAcePossessionPolicy.Normalize(name.Trim().ToLowerInvariant() switch
        {"notpad" or "noteped"=>"notepad","fire fox"=>"firefox",_=>name});
    internal static bool IsBulkScope(string app)=>app is "all" or "all-except-active";
    internal static bool TryWire(string? wire,out string action,out string app)
    {
        action=app="";
        if(string.IsNullOrEmpty(wire)||wire.Length>80||!wire.StartsWith("window:",StringComparison.Ordinal))return false;
        var parts=wire.Split(':');
        if(parts.Length==3 && IsBulkScope(parts[2]))
        {
            if(parts[1] is not ("maximize" or "minimize" or "restore" or "close"))return false;
            action=parts[1];app=parts[2];return true;
        }
        if(parts.Length!=3 || (parts[1] is not ("maximize" or "minimize" or "restore" or "close" or "monitor-list") &&
            !IsGeometry(parts[1]) && !IsMonitorMove(parts[1]) && !IsScopedAdvanced(parts[1])))return false;
        if((parts[1]=="monitor-list" || IsMonitorMove(parts[1]) || IsScopedAdvanced(parts[1])) && parts[2]!="current")return false;
        if(parts[2]!="current" && (parts[2].Length==0 || App(parts[2])!=parts[2]))return false;
        action=parts[1];app=parts[2];return true;
    }
    internal static bool TryParse(string? text,out string wire)
    {
        wire="";
        if(string.IsNullOrWhiteSpace(text)||text.Length>160)return false;
        foreach(char c in text)if(char.IsControl(c))return false;
        string value=text.Trim().ToLowerInvariant();
        if(value.StartsWith("/avatar window:",StringComparison.Ordinal))
        {wire=value[8..];return TryWire(wire,out _,out _);}
        if(value.EndsWith("?"))return false;
        bool addressed=value.StartsWith("capri,")||value.StartsWith("capri ");
        if(addressed)value=value[6..].Trim();
        foreach(string prefix in new[]{"bisa tolong ","tolong ","mohon ","coba "})
            if(value.StartsWith(prefix,StringComparison.Ordinal)){value=value[prefix.Length..].Trim();break;}
        value=Regex.Replace(value.TrimEnd('.','!').Trim(),@" +"," ");
        foreach(string suffix in new[]{" dong"," ya"," please"})
            if(value.EndsWith(suffix,StringComparison.Ordinal)){value=value[..^suffix.Length].Trim();break;}
        var bulk=Regex.Match(value,@"^(tutup|close|buka|buka kembali|tampilkan|kembalikan|restore|kecilkan|perkecil|minimize|minimalkan|perbesar|besarkan|maximize|maksimalkan) semua (?:jendela|window)(?: (kecuali (?:jendela |window )?(?:(?:yang )?(?:sedang )?(?:aku |saya )?(?:aktif|dipakai|digunakan|difokuskan|fokus|sedang dipakai|sedang difokuskan|ini))))?$");
        if(bulk.Success)
        {
            if(!addressed)return false;
            string bulkAction=bulk.Groups[1].Value switch
            {"tutup" or "close"=>"close","buka" or "buka kembali" or "tampilkan" or "kembalikan" or "restore"=>"restore",
             "kecilkan" or "perkecil" or "minimize" or "minimalkan"=>"minimize",_=>"maximize"};
            wire="window:"+bulkAction+":"+(bulk.Groups[2].Success?"all-except-active":"all");return true;
        }
        if(value is "daftar monitor possession" or "lihat monitor possession")
        {wire="window:monitor-list:current";return true;}
        var monitor=Regex.Match(value,@"^(?:pindah(?:kan)?|geser) (?:jendela|jendelanya) ke monitor (utama|[1-9][0-9]?)$");
        if(monitor.Success)
        {
            wire="window:monitor-"+(monitor.Groups[1].Value=="utama"?"primary":monitor.Groups[1].Value)+":current";
            return TryWire(wire,out _,out _);
        }
        string advanced=value switch
        {
            "fokuskan jendela" or "fokuskan jendela yang kamu rasuki" or "aktifkan jendela yang kamu rasuki"=>"focus",
            "status jendela possession" or "cek status jendela yang kamu rasuki"=>"window-status",
            "undo layout jendela" or "batalkan perubahan layout terakhir" or "kembalikan layout sebelumnya"=>"undo-geometry",
            _=>""
        };
        if(advanced.Length>0){wire="window:"+advanced+":current";return true;}
        string geometry=value switch
        {
            "penuhi area kerja monitor" or "layout penuh"=>"layout-fit",
            "layout kiri atas" or "snap kiri atas"=>"layout-top-left",
            "layout kanan atas" or "snap kanan atas"=>"layout-top-right",
            "layout kiri bawah" or "snap kiri bawah"=>"layout-bottom-left",
            "layout kanan bawah" or "snap kanan bawah"=>"layout-bottom-right",
            "geser jendela ke kiri" or "geser ke kiri" => "move-left",
            "geser jendela ke kanan" or "geser ke kanan" => "move-right",
            "geser jendela ke atas" or "geser ke atas" => "move-up",
            "geser jendela ke bawah" or "geser ke bawah" => "move-down",
            "snap kiri" or "snap jendela ke kiri" => "snap-left",
            "snap kanan" or "snap jendela ke kanan" => "snap-right",
            "tengahkan jendela" or "pusatkan jendela" => "center",
            _ => ""
        };
        if(geometry.Length==0)
        {
            var size=Regex.Match(value,@"^(?:ubah ukuran jendela|resize jendela) (?:jadi |ke )?([0-9]{3,4}) *x *([0-9]{3,4})$");
            if(size.Success)geometry="resize-"+size.Groups[1].Value+"x"+size.Groups[2].Value;
        }
        if(geometry.Length>0)
        {
            wire="window:"+geometry+":current";
            return TryWire(wire,out _,out _);
        }
        var match=Regex.Match(value,@"^(kembalikan ukuran|ukuran normal|perbesar|besarkan|maximize|maksimalkan|kecilkan|perkecil|minimize|minimalkan|restore|tutup|close)(?: (.+))?$");
        if(!match.Success)return false;
        string action=match.Groups[1].Value switch
        {"perbesar" or "besarkan" or "maximize" or "maksimalkan"=>"maximize",
         "kecilkan" or "perkecil" or "minimize" or "minimalkan"=>"minimize",
         "kembalikan ukuran" or "ukuran normal" or "restore"=>"restore",_=>"close"};
        string target=match.Groups[2].Value.Trim();
        string app=target is "" or "jendela" or "jendelanya" or "jendela ini" or "window" or "window ini" or "aplikasinya" or "aplikasi ini" or "yang ini" or "yang kamu rasuki" or "jendela yang kamu rasuki" ? "current":"";
        if(app.Length==0)
        {
            foreach(string prefix in new[]{"jendela ","aplikasi ","window "})
                if(target.StartsWith(prefix,StringComparison.Ordinal)){target=target[prefix.Length..];break;}
            app=App(target);
        }
        if(app.Length==0)return false;
        wire="window:"+action+":"+app;return TryWire(wire,out _,out _);
    }
    internal static bool IsGeometry(string action)=>action is "move-left" or "move-right" or "move-up" or "move-down" or "snap-left" or "snap-right" or "center" || IsLayout(action) || TrySize(action,out _,out _);
    private static bool TrySize(string action,out int width,out int height)
    {
        width=height=0;
        var m=Regex.Match(action,@"^resize-([1-9][0-9]{2,3})x([1-9][0-9]{2,3})$");
        return m.Success && int.TryParse(m.Groups[1].Value,NumberStyles.None,CultureInfo.InvariantCulture,out width) &&
            int.TryParse(m.Groups[2].Value,NumberStyles.None,CultureInfo.InvariantCulture,out height) &&
            width>=320 && width<=3840 && height>=240 && height<=2160;
    }
    internal static bool TryGeometry(string action,Rectangle current,Rectangle work,out Rectangle target)
    {
        target=Rectangle.Empty;
        if(!IsGeometry(action) || current.Width<=0 || current.Height<=0 || work.Width<320 || work.Height<240)return false;
        int x=current.X,y=current.Y,w=current.Width,h=current.Height;
        switch(action)
        {
            case "move-left": x-=100;break;
            case "move-right": x+=100;break;
            case "move-up": y-=100;break;
            case "move-down": y+=100;break;
            case "snap-left": w=work.Width/2;h=work.Height;x=work.Left;y=work.Top;break;
            case "snap-right": w=work.Width-work.Width/2;h=work.Height;x=work.Left+work.Width/2;y=work.Top;break;
            case "center": x=work.Left+(work.Width-w)/2;y=work.Top+(work.Height-h)/2;break;
            case "layout-fit": x=work.Left;y=work.Top;w=work.Width;h=work.Height;break;
            case "layout-top-left": x=work.Left;y=work.Top;w=work.Width/2;h=work.Height/2;break;
            case "layout-top-right": x=work.Left+work.Width/2;y=work.Top;w=work.Width-work.Width/2;h=work.Height/2;break;
            case "layout-bottom-left": x=work.Left;y=work.Top+work.Height/2;w=work.Width/2;h=work.Height-work.Height/2;break;
            case "layout-bottom-right": x=work.Left+work.Width/2;y=work.Top+work.Height/2;w=work.Width-work.Width/2;h=work.Height-work.Height/2;break;
            default: if(!TrySize(action,out w,out h))return false;break;
        }
        if(w<320 || h<240 || w>work.Width || h>work.Height)return false;
        x=Math.Clamp(x,work.Left,work.Right-w);y=Math.Clamp(y,work.Top,work.Bottom-h);
        target=new Rectangle(x,y,w,h);
        return work.Contains(target);
    }
    internal static bool GeometryMatches(Rectangle actual,Rectangle expected)=>
        !actual.IsEmpty && !expected.IsEmpty && Math.Abs((long)actual.X-expected.X)<=4 &&
        Math.Abs((long)actual.Y-expected.Y)<=4 && Math.Abs((long)actual.Width-expected.Width)<=4 &&
        Math.Abs((long)actual.Height-expected.Height)<=4;
    internal static bool Matches(string app,string current)=>app=="current"||app==current;
    internal static bool Satisfied(string action,string state)=>action switch
    {"maximize"=>state=="maximized","minimize"=>state=="minimized","restore"=>state=="normal","close"=>state=="closed",_=>false};
    internal static string PathFor(string root)=>Path.Combine(root,"workspace","avatar","capri-possessed-window-control-v1.txt");
    internal static bool Load(string? root)
    {
        if(string.IsNullOrWhiteSpace(root))return false;
        try
        {
            string path=PathFor(root);
            return CapriHeadPatPreferences.SafePath(path) && File.Exists(path) &&
                new FileInfo(path).Length==4 && File.ReadAllText(path)=="true";
        }
        catch(Exception ex) when(ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException){return false;}
    }
    internal static bool Save(string? root,bool enabled)=>!string.IsNullOrWhiteSpace(root) &&
        CapriHeadPatPreferences.SaveText(PathFor(root),enabled?"true":"false");
}
