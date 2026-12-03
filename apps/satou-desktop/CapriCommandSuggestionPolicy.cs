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
        ("Body · Lompat",new[]{"loncat","melompat","lompat tiga kali"}),
        ("Body · Mode",new[]{"ubah ke mode body","jadi avatar penuh"}),
        ("Face · Mode",new[]{"ubah ke mode face","jadi wajah saja"}),
        ("Face · Senyum",new[]{"tersenyum","buat wajah senang"}),
        ("Possession · Notepad",new[]{"rasuki notepad","masuk ke notepad","pindah ke notepad"}),
        ("Possession · Firefox",new[]{"rasuki firefox","masuk ke firefox","pindah ke firefox"}),
        ("Possession · Pilih target",new[]{"daftar jendela","jadi possessed","rasuki nomor 1"}),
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
        ("Window · Resize",new[]{"ubah ukuran jendela jadi 800x600","resize jendela 1024x768"}),
        ("Window · Close (konfirmasi)",new[]{"tutup jendela","tutup"}),
        ("PC Control · Notepad",new[]{"buka notepad"}),
        ("PC Control · Kalkulator",new[]{"buka kalkulator"}),
        ("PC Control · Browser",new[]{"buka firefox","buka youtube di firefox"}),
        ("PC Control · Status",new[]{"cek status komputerku","cek status agent desktop"}),
        ("PC Control · Inventory",new[]{"aplikasi apa saja yang terbuka","daftar jendela terbuka","cek jendela aktif","hitung aplikasi dan jendela"}),
        ("PC Control · UI",new[]{"lihat UI notepad","baca isi notepad","hitung elemen UI notepad"}),
        ("PC Control · Monitor",new[]{"daftar monitor"}),
        ("PC Control · Clipboard",new[]{"baca clipboard","kosongkan clipboard"}),
        ("PC Control · Pengaturan",new[]{"buka pengaturan PC Control"}),
        ("PC Control · Discovery",new[]{"tampilkan daftar jendela","aplikasi apa saja yang sedang terbuka?","jendela apa yang aktif?"}),
        ("PC Control · Display",new[]{"berapa monitor yang terdeteksi?"}),
        ("PC Control · UI",new[]{"lihat surface Notepad","cari elemen \"Save\" di Notepad","baca elemen \"Text Editor\" di Notepad"}),
        ("PC Control · Keyboard",new[]{"tekan ctrl+f di Notepad"}),
        ("PC Control · Kalkulator",new[]{"klik tombol \"One\" di kalkulator"}),
        ("PC Control · Browser",new[]{"buka YouTube di browser","buka Google di browser"}),
        ("PC Control · Versi",new[]{"cek versi Agent Desktop","cek izin sistem Agent Desktop"}),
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
        if(term.Contains('?') || term.StartsWith("jangan ",StringComparison.Ordinal) || term.StartsWith("tidak ",StringComparison.Ordinal))return false;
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

    internal static bool TrySelectDraft(string? current,CapriSlashCatalog.Entry? entry,out string draft,
        IEnumerable<RegisteredShortcut>? registered=null)
    {
        draft="";
        if(entry==null || entry.Kind!="command" || !Search(current,registered).Contains(entry))return false;
        draft=entry.Id;
        return true;
    }

    internal static IReadOnlyList<CapriSlashCatalog.Entry> Search(string? text,IEnumerable<RegisteredShortcut>? registered=null)
    {
        if(!TryQuery(text,out string term))return Array.Empty<CapriSlashCatalog.Entry>();
        var dynamicGroups=RegisteredGroups(registered);
        var groups=Extra.Concat(CapriAvatarCommandPolicy.Catalog.Select(x=>("Avatar · "+x.Label,x.Aliases)))
            .Concat(CapriAceFacePolicy.Catalog.Select(x=>("Face · "+x.Label,x.Aliases)))
            .Concat(CapriAceNaturalPolicy.DiscoveryAliases.GroupBy(x=>x.Value,StringComparer.Ordinal)
                .Select(g=>("Alias · "+g.Key,g.Select(x=>x.Key).Prepend(g.Key).Distinct().ToArray())));
        // Empty prefix is a browsable catalog, one canonical draft per group.
        // After typing, show matching alternatives, not eight near-duplicates.
        if(term.Length==0)
        {
            var featured=new[]{
                new CapriSlashCatalog.Entry("Capri, jadi body","Capri, jadi body","Avatar · Body","command"),
                new CapriSlashCatalog.Entry("Capri, jadi face","Capri, jadi face","Avatar · Floating Face","command"),
                new CapriSlashCatalog.Entry("Capri, daftar jendela","Capri, daftar jendela","Possession · Pilih target","command"),
                new CapriSlashCatalog.Entry("Capri, geser jendela ke kiri","Capri, geser jendela ke kiri","Window · Move","command"),
                new CapriSlashCatalog.Entry("Capri, buka notepad","Capri, buka notepad","PC Control · Contoh (izin terpisah)","command"),
                new CapriSlashCatalog.Entry("Capri, joget","Capri, joget","Body · Menari","command"),
                new CapriSlashCatalog.Entry("Capri, senyum","Capri, senyum","Face · Ekspresi","command"),
                new CapriSlashCatalog.Entry("Capri, status avatar","Capri, status avatar","Avatar · Status","command")
            };
            var staticRows=featured.Concat(groups.Select(g=>new CapriSlashCatalog.Entry("Capri, "+g.Item2[0],
                "Capri, "+g.Item2[0],g.Item1,"command"))).DistinctBy(x=>x.Id).Take(80);
            // Keep the first category samples and include every registered
            // shortcut without truncating it behind the static 80-row cap.
            var registeredRows=dynamicGroups.Select(g=>new CapriSlashCatalog.Entry("Capri, "+g.Phrases[0],
                "Capri, "+g.Phrases[0],g.Label+" (izin & restart mungkin diperlukan)","command"));
            return staticRows.Take(8).Concat(registeredRows).Concat(staticRows.Skip(8)).DistinctBy(x=>x.Id).ToArray();
        }
        string[] words=term.Split(' ',StringSplitOptions.RemoveEmptyEntries);
        bool Matches(string phrase)=>words.All(word=>phrase.Contains(word,StringComparison.OrdinalIgnoreCase));
        var rows=new List<(CapriSlashCatalog.Entry Entry,int Rank)>();
        foreach(var group in groups.Concat(dynamicGroups.Select(g=>(g.Label+" (izin & restart mungkin diperlukan)",g.Phrases))))
        {
            int rank=group.Item2.Any(p=>p.StartsWith(term,StringComparison.OrdinalIgnoreCase))?0:
                group.Item2.Any(Matches)?1:Matches(group.Item1)?2:99;
            if(rank==99)continue;
            foreach(string phrase in group.Item2)
            {
                string draft="Capri, "+phrase;
                // Only expose a bounded local list, with same-action alternatives
                // even when the alternate phrase differs from the search.
                bool exact=string.Equals(phrase,term,StringComparison.OrdinalIgnoreCase);
                bool registeredRow=group.Item1.StartsWith("Terdaftar · ",StringComparison.Ordinal);
                rows.Add((new CapriSlashCatalog.Entry(draft,draft,group.Item1,"command"),
                    exact?-1:rank*10+(phrase.StartsWith(term,StringComparison.OrdinalIgnoreCase)?0:1)+(registeredRow?0:2)));
            }
        }
        var ordered=rows.OrderBy(x=>x.Rank).ThenByDescending(x=>x.Entry.Description.StartsWith("Terdaftar · ",StringComparison.Ordinal))
            .ThenBy(x=>x.Entry.Id,StringComparer.OrdinalIgnoreCase)
            .Select(x=>x.Entry).DistinctBy(x=>x.Id);
        // 128 registrations x 3 phrases, plus at most 80 static results.
        return ordered.Where(x=>x.Description.StartsWith("Terdaftar · ",StringComparison.Ordinal))
            .Concat(ordered.Where(x=>!x.Description.StartsWith("Terdaftar · ",StringComparison.Ordinal)).Take(80))
            .OrderBy(x=>string.Equals(x.Id,"Capri, "+term,StringComparison.OrdinalIgnoreCase)?0:
                x.Id.StartsWith("Capri, "+term,StringComparison.OrdinalIgnoreCase)?1:2)
            .ToArray();
    }
}
