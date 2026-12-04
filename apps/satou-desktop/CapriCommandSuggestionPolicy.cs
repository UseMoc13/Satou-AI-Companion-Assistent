using System;
using System.Collections.Generic;
using System.Linq;
using System.Drawing;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

// Discovery only. Entries are draft text, never a wire action or grant.
internal static class CapriCommandSuggestionPolicy
{
    internal sealed record RegisteredShortcut(string Name,string Kind);
    private static readonly HashSet<string> ExcludedNames=new(StringComparer.Ordinal){
        "cmd","powershell","pwsh","wscript","cscript","mshta","rundll32","regsvr32",
        "msiexec","schtasks","taskmgr","regedit","python","pythonw","node","bash","wsl",
        "conhost","wt","terminal","satou","capri","agent-desktop","explorer","control",
        "calc","kalkulator","calculatorapp","mozilla firefox","google chrome","microsoft edge",
        "edge","file explorer","windows explorer","youtube","google","yotube","browser",
        "notepad","calculator","paint","mspaint","action center","start menu","system"
    };
    private static bool ValidShortcut(RegisteredShortcut item)=>
        item is not null && item.Name is not null && item.Kind is "app" or "url" &&
        Regex.IsMatch(item.Name,@"\A[a-z0-9][a-z0-9 _-]{0,79}\z") &&
        item.Name==item.Name.Trim() && !item.Name.Contains("  ",StringComparison.Ordinal) &&
        !ExcludedNames.Contains(item.Name) &&
        !(item.Kind=="url" && item.Name is "firefox" or "chrome" or "msedge") &&
        !Regex.IsMatch(item.Name,@"\b(dan|atau|lalu|kemudian|jika|kalau|setelah|sebelum|jangan|batal|di|lewat|melalui|dengan|itu|ini)\b") &&
        !Regex.IsMatch(item.Name,@"\byang\s+(tadi|sebelumnya|terakhir|barusan|sedang|aktif)\b");
    internal static (string Label,string[] Phrases)[] RegisteredGroups(IEnumerable<RegisteredShortcut>? source)
    {
        if(source==null)return Array.Empty<(string,string[])>();
        var items=source.Take(129).ToArray();
        if(items.Length>128 || items.Any(x=>!ValidShortcut(x)) ||
            items.Select(x=>x.Name).Distinct(StringComparer.Ordinal).Count()!=items.Length)
            return Array.Empty<(string,string[])>();
        return items.OrderBy(x=>x.Name,StringComparer.Ordinal)
            .Select(x=>(x.Kind=="app"?"Terdaftar · Aplikasi":"Terdaftar · Website",
                new[]{"buka "+x.Name,"jalankan "+x.Name,"bukain "+x.Name})).ToArray();
    }
    private static readonly (string Label,string[] Phrases)[] Extra={
        ("Body · Menari",new[]{"joget","menarilah","pose dance"}),
        ("Body · Lompat",new[]{"lompat","loncat","melompat"}),
        ("Body · Sequence",new[]{"lompat tiga kali"}),
        ("Avatar · Body",new[]{"jadi body","ubah ke mode body","jadi avatar penuh"}),
        ("Avatar · Floating Face",new[]{"jadi face","ubah ke mode face","jadi wajah saja"}),
        ("Face · Senyum",new[]{"senyum","tersenyum","buat wajah senang"}),
        ("Possession · Pilih target",new[]{"daftar jendela","jadi possessed"}),
        ("Possession · Pilih nomor",new[]{"rasuki nomor 1"}),
        ("Possession · Kembali",new[]{"kembali ke jendela sebelumnya","pindah ke jendela sebelumnya"}),
        ("Window · Maximize",new[]{"perbesar","maksimalkan","perbesar jendela"}),
        ("Window · Minimize",new[]{"kecilkan","minimalkan","kecilkan jendela"}),
        ("Window · Restore",new[]{"kembalikan ukuran","ukuran normal","restore"}),
        ("Window · Move left",new[]{"geser jendela ke kiri","geser ke kiri"}),
        ("Window · Move right",new[]{"geser jendela ke kanan","geser ke kanan"}),
        ("Window · Move up",new[]{"geser jendela ke atas","geser ke atas"}),
        ("Window · Move down",new[]{"geser jendela ke bawah","geser ke bawah"}),
        ("Window · Snap left",new[]{"snap kiri","snap jendela ke kiri"}),
        ("Window · Snap right",new[]{"snap kanan","snap jendela ke kanan"}),
        ("Window · Center",new[]{"tengahkan jendela","pusatkan jendela"}),
        ("Window · Focus",new[]{"fokuskan jendela","aktifkan jendela yang kamu rasuki"}),
        ("Window · Status",new[]{"status jendela possession","cek status jendela yang kamu rasuki"}),
        ("Window · Layout",new[]{"penuhi area kerja monitor","layout penuh"}),
        ("Window · Layout",new[]{"layout kiri atas","snap kiri atas"}),
        ("Window · Layout",new[]{"layout kanan atas","snap kanan atas"}),
        ("Window · Layout",new[]{"layout kiri bawah","snap kiri bawah"}),
        ("Window · Layout",new[]{"layout kanan bawah","snap kanan bawah"}),
        ("Window · Undo",new[]{"undo layout jendela","kembalikan layout sebelumnya","batalkan perubahan layout terakhir"}),
        ("Window · Monitor",new[]{"daftar monitor possession","lihat monitor possession"}),
        ("Window · Monitor",new[]{"pindahkan jendela ke monitor utama","geser jendela ke monitor utama"}),
        ("Window · Monitor (nomor dari daftar)",new[]{"pindahkan jendela ke monitor 2","pindah jendela ke monitor 2","geser jendela ke monitor 2"}),
        ("Window · Resize",new[]{"ubah ukuran jendela jadi 800x600","resize jendela 800x600"}),
        ("Window · Resize",new[]{"ubah ukuran jendela jadi 1024x768","resize jendela 1024x768"}),
        ("Window · Close (konfirmasi)",new[]{"tutup jendela","tutup"}),
        ("Window · Mass minimize",new[]{"kecilkan semua jendela","minimalkan semua jendela"}),
        ("Window · Mass restore",new[]{"buka semua jendela","buka kembali semua jendela","tampilkan semua jendela","restore semua jendela"}),
        ("Window · Mass maximize",new[]{"perbesar semua jendela","maksimalkan semua jendela"}),
        ("Window · Mass close (konfirmasi)",new[]{"tutup semua jendela","close semua jendela"}),
        ("Window · Mass minimize kecuali aktif",new[]{"kecilkan semua jendela kecuali jendela aktif","minimalkan semua jendela kecuali yang sedang dipakai"}),
        ("Window · Mass close kecuali aktif (konfirmasi)",new[]{"tutup semua jendela kecuali jendela aktif","tutup semua jendela kecuali yang sedang dipakai"}),
        ("Window · Mass maximize kecuali aktif",new[]{"perbesar semua jendela kecuali jendela aktif","maksimalkan semua jendela kecuali yang sedang dipakai"}),
        ("Window · Mass restore kecuali aktif",new[]{"buka semua jendela kecuali jendela aktif","tampilkan semua jendela kecuali yang sedang dipakai"}),
        ("PC Control · Notepad",new[]{"buka notepad"}),
        ("PC Control · Kalkulator",new[]{"buka kalkulator"}),
        ("PC Control · Browser",new[]{"buka firefox"}),
        ("PC Control · Browser",new[]{"buka youtube di firefox"}),
        ("PC Control · Status",new[]{"cek status komputerku"}),
        ("PC Control · Status",new[]{"cek status agent desktop"}),
        ("PC Control · Inventory",new[]{"aplikasi apa saja yang terbuka","aplikasi apa saja yang sedang terbuka?"}),
        ("PC Control · Inventory",new[]{"daftar jendela terbuka"}),
        ("PC Control · Inventory",new[]{"cek jendela aktif","jendela apa yang aktif?"}),
        ("PC Control · Inventory",new[]{"hitung aplikasi dan jendela"}),
        ("PC Control · UI",new[]{"lihat UI notepad","lihat surface Notepad"}),
        ("PC Control · UI",new[]{"baca isi notepad"}),
        ("PC Control · UI",new[]{"hitung elemen UI notepad"}),
        ("PC Control · Monitor",new[]{"daftar monitor","berapa monitor yang terdeteksi?"}),
        ("PC Control · Clipboard",new[]{"baca clipboard"}),
        ("PC Control · Clipboard",new[]{"kosongkan clipboard"}),
        ("PC Control · Pengaturan",new[]{"buka pengaturan PC Control"}),
        ("PC Control · UI",new[]{"cari elemen \"Save\" di Notepad"}),
        ("PC Control · UI",new[]{"baca elemen \"Text Editor\" di Notepad"}),
        ("PC Control · Keyboard",new[]{"tekan ctrl+f di Notepad"}),
        ("PC Control · Kalkulator",new[]{"klik tombol \"One\" di kalkulator"}),
        ("PC Control · Browser",new[]{"buka YouTube di browser"}),
        ("PC Control · Browser",new[]{"buka Google di browser"}),
        ("PC Control · Versi",new[]{"cek versi Agent Desktop"}),
        ("PC Control · Versi",new[]{"cek izin sistem Agent Desktop"}),
        ("PC Control · Sequence",new[]{"buka kalkulator lalu tunggu 2 detik lalu lihat UI kalkulator"})
    };
    internal static bool TryQuery(string? text,out string term)
    {
        term="";
        if(string.IsNullOrWhiteSpace(text)||text.Length>160||text.Any(char.IsControl))return false;
        string value=text.TrimStart().ToLowerInvariant();
        if(value.Trim()=="capri")return true;
        if(!value.StartsWith("capri,",StringComparison.Ordinal)&&!value.StartsWith("capri ",StringComparison.Ordinal))return false;
        term=value[6..].Trim();
        if(term.Contains('?') || term is "jangan" or "tidak" || term.StartsWith("jangan ",StringComparison.Ordinal) || term.StartsWith("tidak ",StringComparison.Ordinal))return false;
        return true;
    }
    // Prefer below the input, then above; never move the owning chat.
    internal static Rectangle PopupBounds(Rectangle anchor,Rectangle work,int width,int height)
    {
        if(anchor.IsEmpty || work.Width<1 || work.Height<1 || width<1 || height<1)return Rectangle.Empty;
        width=Math.Min(width,work.Width);
        int below=Math.Max(0,work.Bottom-anchor.Bottom-4);
        int above=Math.Max(0,anchor.Top-work.Top-4);
        bool useBelow=below>=height || below>=above;
        height=Math.Min(height,useBelow?below:above);
        if(height<24)return Rectangle.Empty;
        int x=Math.Clamp(anchor.Left,work.Left,work.Right-width);
        int y=useBelow?anchor.Bottom+4:anchor.Top-height-4;
        var result=new Rectangle(x,y,width,height);
        return work.Contains(result)?result:Rectangle.Empty;
    }

    private sealed record Group(string Label,string Canonical,HashSet<string> Keywords);
    private static string SemanticKey(string phrase)
    {
        string raw="Capri, "+phrase;
        string? gesture=CapriCapabilityIntentPolicy.GestureAction(raw);
        if(gesture!=null)return "cui:gesture:"+gesture;
        var screen=CapriScreenCommandPolicy.Parse(raw);
        if(screen!=null && screen.Action!="help")
            return "cui:screen:"+screen.Action+":"+screen.Scope+":"+screen.Query.ToLowerInvariant();
        foreach(string value in new[]{raw,CapriAceNaturalPolicy.Normalize(raw)})
        {
            if(CapriAceWindowControlPolicy.TryParse(value,out var window))return "ace:"+window;
            if(CapriAcePossessionPolicy.TryParse(value,out var possess))return "ace:"+possess;
            if(CapriAceFacePolicy.TryParse(value,out var face))return "ace:"+face.Id;
            if(CapriBodySequencePolicy.TryParse(value,out var steps))return "ace:"+CapriBodySequencePolicy.Wire(steps);
            if(CapriAvatarCommandPolicy.TryParse(value,out var body,out _))return "ace:"+body.Id;
        }
        return "text:"+phrase.ToLowerInvariant();
    }
    private static readonly string[] TargetPrefixes={"masuk ke aplikasi","masuk ke jendela","masuk ke window","rasuki aplikasi","rasuki jendela","rasuki window","pindah ke aplikasi","pindah ke jendela","transfer ke","masuk ke","rasuki","pindah ke"};
    private static string TargetPrefix(string term)=>TargetPrefixes.FirstOrDefault(p=>term==p || term.StartsWith(p+" ",StringComparison.Ordinal))??"";
    // Preserve the owner's address delimiter in the draft. Canonical
    // grouping/routing still uses one semantic command, not two aliases.
    internal static CapriSlashCatalog.Entry AddressStyle(string? text,CapriSlashCatalog.Entry row)
    {
        if(!TryQuery(text,out _) || !row.Id.StartsWith("Capri, ",StringComparison.Ordinal))return row;
        string value=text!.TrimStart();
        if(value.Length<=5)return row;
        string prefix=value[..5]+(value[5]==','?(value.Length>6 && value[6]!=' '?",":", "):" ");
        string draft=prefix+row.Id[7..];
        return row with {Id=draft,Label=draft};
    }
    internal static bool WantsPossessionTargets(string? text)=>TryQuery(text,out var term) && TargetPrefix(term).Length>0;
    internal static IReadOnlyList<CapriSlashCatalog.Entry> PossessionTargets(string? text,IEnumerable<string>? openApps)
    {
        if(!TryQuery(text,out var term) || openApps==null)return Array.Empty<CapriSlashCatalog.Entry>();
        string prefix=TargetPrefix(term);
        if(prefix.Length==0)return Array.Empty<CapriSlashCatalog.Entry>();
        string partial=term[prefix.Length..].Trim();
        var names=openApps.Take(CapriAcePossessionPolicy.MaxCandidates+1).ToArray();
        if(names.Length>CapriAcePossessionPolicy.MaxCandidates)return Array.Empty<CapriSlashCatalog.Entry>();
        return names.Where(n=>!string.IsNullOrEmpty(n) && CapriAcePossessionPolicy.Normalize(n)==n)
            .Distinct(StringComparer.Ordinal).Where(n=>n.StartsWith(partial,StringComparison.OrdinalIgnoreCase))
            .OrderBy(n=>n,StringComparer.Ordinal).Select(n=>{
                string draft="Capri, "+prefix+" "+n;
                return new CapriSlashCatalog.Entry(draft,draft,"Possession · Jendela terbuka","command");
            }).Where(row=>CapriAcePossessionPolicy.TryParse(CapriAceNaturalPolicy.Normalize(row.Id),out var wire) &&
                wire.StartsWith("possess-app:",StringComparison.Ordinal)).Select(row=>AddressStyle(text,row)).ToArray();
    }
    internal static string PreviewSuffix(string? text,string? suggestion)
    {
        if(!TryQuery(text,out _) || string.IsNullOrEmpty(text) || string.IsNullOrEmpty(suggestion) ||
            suggestion.Length<=text.Length || !suggestion.StartsWith(text,StringComparison.OrdinalIgnoreCase))return "";
        return suggestion[text.Length..];
    }
    internal static bool TrySelectDraft(string? current,CapriSlashCatalog.Entry? entry,out string draft,
        IEnumerable<RegisteredShortcut>? registered=null,IEnumerable<string>? openApps=null)
    {
        draft="";
        if(entry==null || entry.Kind!="command" || !Search(current,registered,openApps).Contains(entry))return false;
        draft=entry.Id;
        return true;
    }
    // Static, read-only help: never dispatch, enumerate HWNDs, or project
    // private registered shortcuts into help. Same canonical catalog as editor.
    internal static string Guide(string? filter)
    {
        string term=(filter??"").Trim();
        if(term.Length>120 || term.Any(char.IsControl))return "Filter tidak valid.";
        string query=term.StartsWith("capri,",StringComparison.OrdinalIgnoreCase) || term.StartsWith("capri ",StringComparison.OrdinalIgnoreCase) ||
            term.Equals("capri",StringComparison.OrdinalIgnoreCase)?term:"Capri, "+term;
        var rows=Search(query);
        if(rows.Count==0)return "Tidak ada contoh yang cocok.";
        return string.Join("\r\n",rows.Select(x=>x.Id+" — "+x.Description));
    }
    internal static IReadOnlyList<CapriSlashCatalog.Entry> Search(string? text,IEnumerable<RegisteredShortcut>? registered=null,
        IEnumerable<string>? openApps=null)
    {
        if(!TryQuery(text,out string term))return Array.Empty<CapriSlashCatalog.Entry>();
        var groups=new Dictionary<string,Group>(StringComparer.Ordinal);
        void Add(string label,string[] phrases)
        {
            if(phrases.Length==0)return;
            string key=SemanticKey(phrases[0]);
            if(!groups.TryGetValue(key,out var group))
            {
                group=new Group(label,phrases[0],new HashSet<string>(StringComparer.OrdinalIgnoreCase));
                groups.Add(key,group);
            }
            foreach(string phrase in phrases)group.Keywords.Add(phrase);
        }
        Add("Avatar · Body",new[]{"jadi body"});
        Add("Avatar · Floating Face",new[]{"jadi face"});
        Add("Possession · Pilih target",new[]{"daftar jendela"});
        Add("Window · Move",new[]{"geser jendela ke kiri"});
        Add("PC Control · Contoh (izin terpisah)",new[]{"buka notepad"});
        Add("Body · Menari",new[]{"joget"});
        Add("Face · Ekspresi",new[]{"senyum"});
        Add("Avatar · Status",new[]{"status avatar"});
        // Local CUI entries use exactly the same routed phrases as chat.
        Add("Gesture · Start (izin sesi)",new[]{"aktifkan gesture","start gesture","mulai gesture","mulai hand tracking"});
        Add("Gesture · Stop",new[]{"matikan gesture","stop gesture","hentikan gesture"});
        Add("Gesture · Status",new[]{"status gesture","cek status gesture"});
        Add("Screen Tools · Screenshot",new[]{"screenshot layar ini","screenshot","ambil gambar layar"});
        Add("Screen Tools · Area",new[]{"screenshot area","crop screenshot"});
        Add("Screen Tools · Jendela",new[]{"screenshot jendela di bawah kursor","screenshot jendela ini"});
        Add("Screen Tools · OCR",new[]{"baca teks di layar","ocr","baca tulisan di layar"});
        Add("Screen Tools · OCR jendela",new[]{"baca teks di jendela ini","baca tulisan di jendela ini"});
        Add("Screen Tools · Text Finder",new[]{"cari tulisan Login"});
        Add("Screen Tools · Text Finder tombol",new[]{"cari tombol Settings"});
        Add("Screen Tools · Highlight",new[]{"tunjukkan letak tombol Save"});
        Add("Screen Tools · Text Finder jendela",new[]{"cari tulisan Login di jendela ini"});
        Add("Screen Tools · Buka hasil",new[]{"buka screenshot terakhir","buka screenshot tadi","lihat screenshot terakhir"});
        Add("Screen Tools · Folder",new[]{"buka folder screenshot","buka folder hasil screenshot"});
        Add("Screen Tools · Panduan",new[]{"bantuan layar"});
        foreach(var g in RegisteredGroups(registered))Add(g.Label+" (izin & restart mungkin diperlukan)",g.Phrases);
        foreach(var g in Extra)Add(g.Label,g.Phrases);
        foreach(var g in CapriAvatarCommandPolicy.Catalog)Add("Avatar · "+g.Label,g.Aliases);
        foreach(var g in CapriAceFacePolicy.Catalog)Add("Face · "+g.Label,g.Aliases);
        foreach(var alias in CapriAceNaturalPolicy.DiscoveryAliases)
        {
            string key=SemanticKey(alias.Value);
            if(groups.TryGetValue(key,out var existing))existing.Keywords.Add(alias.Key);
            else if(key.StartsWith("ace:",StringComparison.Ordinal) && !key.StartsWith("ace:possess-app:",StringComparison.Ordinal))
                Add("Avatar · "+alias.Value,new[]{alias.Value,alias.Key});
        }
        string[] words=term.Split(' ',StringSplitOptions.RemoveEmptyEntries);
        bool Matches(string phrase)=>words.All(word=>phrase.Contains(word,StringComparison.OrdinalIgnoreCase));
        var rows=new List<(CapriSlashCatalog.Entry Entry,int Rank)>();
        foreach(var g in groups.Values)
        {
            int rank=term.Length==0?0:g.Canonical.Equals(term,StringComparison.OrdinalIgnoreCase)?-2:
                g.Canonical.StartsWith(term,StringComparison.OrdinalIgnoreCase)?-1:
                g.Keywords.Any(p=>p.StartsWith(term,StringComparison.OrdinalIgnoreCase))?0:
                g.Keywords.Any(Matches)?1:Matches(g.Label)?2:99;
            if(rank==99)continue;
            string draft="Capri, "+g.Canonical;
            rows.Add((new CapriSlashCatalog.Entry(draft,draft,g.Label,"command"),rank));
        }
        var targets=PossessionTargets(text,openApps);
        var ordered=rows.OrderBy(x=>x.Rank).Select(x=>x.Entry);
        var retained=term.Length==0?ordered.Take(8)
            .Concat(ordered.Skip(8).Where(x=>x.Description.StartsWith("Terdaftar · ",StringComparison.Ordinal)))
            .Concat(ordered.Skip(8).Where(x=>!x.Description.StartsWith("Terdaftar · ",StringComparison.Ordinal)).Take(72)):
            ordered.Where(x=>x.Description.StartsWith("Terdaftar · ",StringComparison.Ordinal))
            .Concat(ordered.Where(x=>!x.Description.StartsWith("Terdaftar · ",StringComparison.Ordinal)).Take(80))
            .OrderBy(x=>x.Id.Equals("Capri, "+term,StringComparison.OrdinalIgnoreCase)?0:
                x.Id.StartsWith("Capri, "+term,StringComparison.OrdinalIgnoreCase)?1:2);
        return targets.Concat(retained.Select(row=>AddressStyle(text,row))).DistinctBy(x=>x.Id,StringComparer.OrdinalIgnoreCase).ToArray();
    }
}
