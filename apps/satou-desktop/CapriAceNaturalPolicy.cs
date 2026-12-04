using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

// Conservative phrase normalization. All resulting actions still pass the
// existing typed allowlists and mode/permission checks.
internal static class CapriAceNaturalPolicy
{
    private static readonly Dictionary<string,string> Aliases=new(StringComparer.Ordinal)
    {
        ["ubah ke body"]="jadi body",
        ["ubah ke mode body"]="jadi body",
        ["pindah ke mode body"]="jadi body",
        ["ganti mode ke body"]="jadi body",
        ["berubah jadi body"]="jadi body",
        ["ganti ke mode body"]="jadi body",
        ["kembali ke body"]="jadi body",
        ["jadi tubuh penuh"]="jadi body",
        ["jadi avatar penuh lagi"]="jadi body",
        ["kembali ke avatar penuh"]="jadi body",
        ["pakai mode body"]="jadi body",
        ["tampilkan tubuhmu"]="jadi body",
        ["keluarkan tubuhmu"]="jadi body",
        ["ubah ke face"]="jadi face",
        ["ubah ke mode face"]="jadi face",
        ["pindah ke mode face"]="jadi face",
        ["ganti mode ke face"]="jadi face",
        ["ubah ke floating face"]="jadi face",
        ["ganti ke mode face"]="jadi face",
        ["ganti ke floating face"]="jadi face",
        ["jadi wajah saja"]="jadi face",
        ["jadi face only"]="jadi face",
        ["ubah jadi wajah"]="jadi face",
        ["tampilkan wajah saja"]="jadi face",
        ["mode face only"]="jadi face",
        ["pakai floating face"]="jadi face",
        ["jadi wajah melayang"]="jadi face",
        ["joget"]="menari",
        ["jogetlah"]="menari",
        ["menarilah"]="menari",
        ["lakukan pose dance"]="menari",
        ["pose dance"]="menari",
        ["dance dulu"]="menari",
        ["tidurlah"]="tidur",
        ["istirahat dulu"]="tidur",
        ["pose tidur"]="tidur",
        ["lakukan pose tidur"]="tidur",
        ["bangunlah"]="bangun",
        ["bangun dari tidur"]="bangun",
        ["sudah bangun"]="bangun",
        ["berhenti tidur"]="bangun",
        ["berdirilah"]="berdiri",
        ["pose idle"]="berdiri",
        ["berdiri lagi"]="berdiri",
        ["kembali ke idle"]="berdiri",
        ["melompat"]="lompat",
        ["lompatlah"]="lompat",
        ["loncat"]="lompat",
        ["loncatlah"]="lompat",
        ["menghadap ke kiri"]="hadap ke kiri",
        ["hadap kiri dong"]="hadap ke kiri",
        ["putar ke kiri"]="hadap ke kiri",
        ["menghadap ke kanan"]="hadap ke kanan",
        ["hadap kanan dong"]="hadap ke kanan",
        ["putar ke kanan"]="hadap ke kanan",
        ["duduk di atas taskbar"]="duduk di taskbar",
        ["duduk pada taskbar"]="duduk di taskbar",
        ["duduklah di taskbar"]="duduk di taskbar",
        ["rebahan di taskbar"]="berbaring di taskbar",
        ["tiduran di taskbar"]="berbaring di taskbar",
        ["berbaring di atas taskbar"]="berbaring di taskbar",
        ["duduk di atas jendela ini"]="duduk di jendela ini",
        ["duduk di atas window ini"]="duduk di jendela ini",
        ["duduk di jendela aktif"]="duduk di jendela ini",
        ["rebahan di jendela ini"]="berbaring di jendela ini",
        ["berbaring di atas jendela ini"]="berbaring di jendela ini",
        ["tiduran di jendela ini"]="berbaring di jendela ini",
        ["kemari dekat mouse"]="sini dekat mouse",
        ["datang ke dekat kursor"]="sini dekat mouse",
        ["ke dekat kursor"]="sini dekat mouse",
        ["teleport dekat mouse"]="sini dekat mouse",
        ["keluar dari aplikasi"]="keluar dari jendela",
        ["keluar dari mode possessed"]="keluar dari jendela",
        ["lepas mode possessed"]="keluar dari jendela",
        ["akhiri possession"]="keluar dari jendela",
        ["kembali ke floating face dari jendela"]="keluar dari jendela",
        ["berhenti merasuki jendela"]="keluar dari jendela",
        ["masuk ke jendela aktif"]="rasuki jendela aktif",
        ["rasuki window aktif"]="rasuki jendela aktif",
        ["possess jendela aktif"]="rasuki jendela aktif",
        ["masuk ke mode possessed"]="daftar jendela",
        ["jadi possessed"]="daftar jendela",
        ["mode possessed"]="daftar jendela",
        ["ubah ke mode possessed"]="daftar jendela",
        ["ganti ke mode possessed"]="daftar jendela",
        ["pindah ke mode possessed"]="daftar jendela",
        ["tampilkan daftar jendela"]="daftar jendela",
        ["lihat daftar target possession"]="daftar jendela",
        ["daftar aplikasi untuk dirasuki"]="daftar jendela",
        ["tampilkan pilihan jendela"]="daftar jendela",
        ["batalkan aksi avatar"]="hentikan aksi avatar",
        ["batalkan pemilihan target"]="hentikan aksi avatar",
        ["stop aksi avatar"]="hentikan aksi avatar",
        ["hentikan pose"]="hentikan aksi avatar",
        ["batalkan sequence"]="hentikan aksi avatar",
        ["tersenyum"]="senyum",
        ["tersenyumlah"]="senyum",
        ["buat wajah senang"]="senyum",
        ["ekspresi senang"]="senyum",
        ["marah"]="coba marah",
        ["sedih"]="wajah sedih",
        ["ekspresi marah"]="coba marah",
        ["buat wajah marah"]="coba marah",
        ["tertawalah"]="tertawa",
        ["ekspresi tertawa"]="tertawa",
        ["ekspresi sedih"]="wajah sedih",
        ["buat wajah sedih"]="wajah sedih",
        ["ekspresi bingung"]="wajah bingung",
        ["buat wajah bingung"]="wajah bingung",
        ["kembalikan ekspresi wajah"]="wajah normal",
        ["ekspresi normal"]="wajah normal",
        ["kedip sebelah mata"]="kedipkan satu mata",
        ["kedip satu mata"]="kedipkan satu mata",
        ["buat banyak mata"]="munculkan banyak mata",
        ["tampilkan banyak mata"]="munculkan banyak mata",
        ["lirik kiri"]="lihat ke kiri",
        ["lirik ke kiri"]="lihat ke kiri",
        ["lirik kanan"]="lihat ke kanan",
        ["lirik ke kanan"]="lihat ke kanan"
    };
    internal const string PrefixReminder="Awali perintah tindakan dengan Capri, lalu tulis perintahnya. Belum ada aksi yang dijalankan.";
    internal static bool Addressed(string? text)
    {
        if(string.IsNullOrWhiteSpace(text)||text.Length>500)return false;
        foreach(char c in text)if(char.IsControl(c))return false;
        string value=text.Trim();
        return (value.StartsWith("capri,",StringComparison.OrdinalIgnoreCase)||value.StartsWith("capri ",StringComparison.OrdinalIgnoreCase)) && value[6..].Trim().Length>0;
    }
    internal static bool ExplicitAvatar(string text)=>text.Trim().Equals("/avatar",StringComparison.OrdinalIgnoreCase)||
        text.TrimStart().StartsWith("/avatar ",StringComparison.OrdinalIgnoreCase);
    internal static IEnumerable<KeyValuePair<string,string>> DiscoveryAliases=>Aliases;
    // Pure classifier; no dispatch, permissions or foreground lookup.
    // The addressed candidate is used only to detect a missing prefix.
    internal static bool KnownAvatar(string text,bool possessed)
    {
        if(string.IsNullOrWhiteSpace(text)||text.Length>160)return false;
        foreach(char c in text)if(char.IsControl(c))return false;
        if(text.TrimEnd().EndsWith("?",StringComparison.Ordinal))return false;
        string candidate=Addressed(text)||ExplicitAvatar(text)?text:"Capri, "+text.Trim();
        string natural=Normalize(candidate);
        bool Known(string value)
        {
            if(CapriAceWindowControlPolicy.TryParse(value,out var wire) &&
                CapriAceWindowControlPolicy.TryWire(wire,out var action,out var app) &&
                (possessed||app=="current"||CapriAceWindowControlPolicy.IsBulkScope(app)||CapriAceWindowControlPolicy.IsGeometry(action)))return true;
            return CapriAcePossessionPolicy.TryParse(value,out _) || CapriAceFacePolicy.TryParse(value,out _) ||
                CapriBodySequencePolicy.TryParse(value,out _) || CapriAvatarCommandPolicy.TryParse(value,out _,out _);
        }
        return Known(candidate)||(natural!=candidate && Known(natural));
    }
    internal static string Normalize(string text)
    {
        if(string.IsNullOrWhiteSpace(text)||text.Length>160)return text;
        foreach(char c in text)if(char.IsControl(c))return text;
        string value=text.Trim().ToLowerInvariant();
        if(value.StartsWith("/",StringComparison.Ordinal))return text;
        bool addressed=value.StartsWith("capri,",StringComparison.Ordinal)||value.StartsWith("capri ",StringComparison.Ordinal);
        if(addressed)value=value[6..].Trim();
        bool polite=false;
        foreach(string prefix in new[]{"bisa tolong ","tolong ","mohon ","coba "})
            if(value.StartsWith(prefix,StringComparison.Ordinal)){value=value[prefix.Length..].Trim();polite=true;break;}
        // Bare possession verbs and an explicit polite request are admitted;
        // ordinary unaddressed conversation remains untouched.
        if(!addressed&&!polite&&!Regex.IsMatch(value,@"^(rasuki|possess|masuk ke|pindah ke mode|ubah ke mode|ganti ke mode|ganti mode ke|pilih nomor) ") &&
            value!="kembali ke jendela sebelumnya" && value!="pindah ke jendela sebelumnya")return text;
        if(value.EndsWith("?",StringComparison.Ordinal)&&!polite)return text;
        value=value.TrimEnd('.','!','?').Trim();
        value=Regex.Replace(value,@" +"," ");
        foreach(string suffix in new[]{" dong"," ya"," please"})
            if(value.EndsWith(suffix,StringComparison.Ordinal)){value=value[..^suffix.Length].Trim();break;}
        if(Aliases.TryGetValue(value,out string? alias))value=alias;
        else
        {
            foreach(string prefix in new[]{"rasuki aplikasi ","rasuki jendela ","possess aplikasi ","possess jendela ","possess ","masuk ke aplikasi ","masuk ke jendela ","masuk ke window ","rasuk ke ","rasuki window ","masuk ke "})
            {
                if(!value.StartsWith(prefix,StringComparison.Ordinal))continue;
                string target=value[prefix.Length..].Trim();
                if(CapriAcePossessionPolicy.Normalize(target).Length>0)value="rasuki "+target;
                break;
            }
            if(value.StartsWith("pilih nomor ",StringComparison.Ordinal) && TryChoice(value,out int number))value="rasuki nomor "+number;
            else if(value.StartsWith("rasuki nomor ",StringComparison.Ordinal) && TryChoice(value[7..],out int chosen))value="rasuki nomor "+chosen;
            if(value.StartsWith("loncat ",StringComparison.Ordinal))value="lompat "+value[7..];
            if(value.StartsWith("melompat ",StringComparison.Ordinal))value="lompat "+value[9..];
            if(value.StartsWith("joget ",StringComparison.Ordinal))value="menari "+value[6..];
        }
        return "Capri, "+value;
    }
    internal static bool TryChoice(string text,out int number)
    {
        number=0;
        if(string.IsNullOrWhiteSpace(text)||text.Length>40)return false;
        foreach(char c in text)if(char.IsControl(c))return false;
        string value=text.Trim().ToLowerInvariant().TrimEnd('.','!').Trim();
        foreach(string prefix in new[]{"yang nomor ","pilih nomor ","nomor ","pilih ","yang "})
            if(value.StartsWith(prefix,StringComparison.Ordinal)){value=value[prefix.Length..].Trim();break;}
        value=value switch {"satu" or "pertama"=>"1","dua" or "kedua"=>"2","tiga" or "ketiga"=>"3","empat" or "keempat"=>"4","lima" or "kelima"=>"5",_=>value};
        return Regex.IsMatch(value,@"^[0-9]{1,2}$") && int.TryParse(value,out number);
    }
    internal static string Reply(string result,string action)
    {
        if(result.StartsWith("BLOCKED",StringComparison.Ordinal))
        {
            if(result.Contains("lepaskan possession"))return "Aku masih merasuki jendela ini. Minta aku keluar dulu sebelum memilih jendela lain.";
            if(result.Contains("kedaluwarsa"))return "Daftar jendelanya sudah kedaluwarsa atau nomornya tidak valid. Minta daftar baru, ya.";
            if(result.Contains("TARGET_CHANGED"))return "Jendelanya sudah berubah atau hilang. Pilih target lagi, ya.";
            if(result.Contains("CONTROL_OFF"))return "Kontrol avatarku sedang dimatikan. Aktifkan dulu di Settings.";
            if(result.Contains("MODE_UNSUPPORTED"))return "Aksi itu tidak tersedia di modeku sekarang. Ubah mode avatar dulu, ya.";
            if(result.Contains("LOCK"))return "Gerakanku sedang dikunci. Lepaskan kuncinya dulu.";
            return "Aku belum bisa melakukan itu sekarang. Coba lagi setelah aktivitas atau transisiku selesai.";
        }
        if(result.StartsWith("NOT_STARTED",StringComparison.Ordinal)||result.StartsWith("NOT_VERIFIED",StringComparison.Ordinal))return "Aku belum berhasil menjalankan aksi itu.";
        if(result.StartsWith("PENDING",StringComparison.Ordinal) && (action is "possess" or "possess-active"))return "Oke, pilih jendela yang ingin kurasuki dalam tiga detik.";
        if(result.StartsWith("QUEUED",StringComparison.Ordinal))return "Oke, aku lakukan urutannya satu per satu.";
        if(result.StartsWith("STOP_REQUESTED",StringComparison.Ordinal))return "Oke, aku hentikan aksi avatarku.";
        if(result.StartsWith("ALREADY",StringComparison.Ordinal))return "Aku sudah berada di mode itu.";
        if(result.StartsWith("STARTED",StringComparison.Ordinal)||result.StartsWith("REQUESTED",StringComparison.Ordinal)||result.StartsWith("VERIFIED",StringComparison.Ordinal)||result.EndsWith(" · STARTED",StringComparison.Ordinal))
        {
            if(action=="release")return "Baik, aku keluar dari jendela ini.";
            if(action=="body")return "Oke, aku kembali ke bentuk tubuhku.";
            if(action=="face")return "Oke, aku berubah jadi wajah saja.";
            if(CapriAvatarCommandPolicy.TryId(action,out var item))return "Baik, aku coba "+item.Label.ToLowerInvariant()+".";
            if(CapriAceFacePolicy.TryId(action,out var face))return "Oke, aku coba ekspresi "+face.Label.ToLowerInvariant()+".";
        }
        return result;
    }
}
