using System;
using System.Collections.Generic;
using System.Linq;
using System.Drawing;

namespace Satou.Desktop;

// Discovery only. Entries are draft text, never a wire action or grant.
internal static class CapriCommandSuggestionPolicy
{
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
        ("PC Control · Pengaturan",new[]{"buka pengaturan PC Control"})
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

    internal static bool TrySelectDraft(string? current,CapriSlashCatalog.Entry? entry,out string draft)
    {
        draft="";
        if(entry==null || entry.Kind!="command" || !Search(current).Contains(entry))return false;
        draft=entry.Id;
        return true;
    }

    internal static IReadOnlyList<CapriSlashCatalog.Entry> Search(string? text)
    {
        if(!TryQuery(text,out string term))return Array.Empty<CapriSlashCatalog.Entry>();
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
            return featured.Concat(groups.Select(g=>new CapriSlashCatalog.Entry("Capri, "+g.Item2[0],
                "Capri, "+g.Item2[0],g.Item1,"command"))).DistinctBy(x=>x.Id).Take(80).ToArray();
        }
        string[] words=term.Split(' ',StringSplitOptions.RemoveEmptyEntries);
        bool Matches(string phrase)=>words.All(word=>phrase.Contains(word,StringComparison.OrdinalIgnoreCase));
        var rows=new List<(CapriSlashCatalog.Entry Entry,int Rank)>();
        foreach(var group in groups)
        {
            int rank=group.Item2.Any(p=>p.StartsWith(term,StringComparison.OrdinalIgnoreCase))?0:
                group.Item2.Any(Matches)?1:Matches(group.Item1)?2:99;
            if(rank==99)continue;
            foreach(string phrase in group.Item2)
            {
                string draft="Capri, "+phrase;
                // Only expose a bounded local list, with same-action alternatives
                // even when the alternate phrase differs from the search.
                rows.Add((new CapriSlashCatalog.Entry(draft,draft,group.Item1,"command"),
                    rank*10+(phrase.StartsWith(term,StringComparison.OrdinalIgnoreCase)?0:1)));
            }
        }
        return rows.OrderBy(x=>x.Rank).Select(x=>x.Entry).DistinctBy(x=>x.Id).Take(80).ToArray();
    }
}
