using System;
using System.Collections.Generic;
using System.Linq;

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
        ("PC Control · Status",new[]{"cek status komputerku","cek status agent desktop"})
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
    internal static IReadOnlyList<CapriSlashCatalog.Entry> Search(string? text)
    {
        if(!TryQuery(text,out string term))return Array.Empty<CapriSlashCatalog.Entry>();
        var groups=Extra.Concat(CapriAvatarCommandPolicy.Catalog.Select(x=>("Avatar · "+x.Label,x.Aliases)))
            .Concat(CapriAceFacePolicy.Catalog.Select(x=>("Face · "+x.Label,x.Aliases)));
        var rows=new List<(CapriSlashCatalog.Entry Entry,int Rank)>();
        foreach(var group in groups)
        {
            int rank=term.Length==0?2:group.Item2.Any(p=>p.StartsWith(term,StringComparison.OrdinalIgnoreCase))?0:
                group.Item2.Any(p=>p.Contains(term,StringComparison.OrdinalIgnoreCase))?1:99;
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
        return rows.OrderBy(x=>x.Rank).Select(x=>x.Entry).DistinctBy(x=>x.Id).Take(8).ToArray();
    }
}
