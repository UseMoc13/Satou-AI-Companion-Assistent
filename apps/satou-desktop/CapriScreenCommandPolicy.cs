using System;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

// Closed owner-typed commands. No model/tool output is accepted as authority.
// Unsupported screen commands are consumed locally, never sent to Groq.
internal sealed record CapriScreenIntent(string Action, string Scope, string Query);
internal static class CapriScreenCommandPolicy
{
    internal const string Help = "Perintah layar lokal: Capri, screenshot layar ini; " +
        "Capri, screenshot area; Capri, screenshot jendela di bawah kursor; " +
        "Capri, baca teks di layar; Capri, cari tulisan Login; " +
        "Capri, cari tulisan Login di jendela ini; Capri, buka screenshot terakhir; " +
        "Capri, buka folder screenshot. " +
        "Atur target selama jeda 3 detik setelah izin. " +
        "Untuk jendela tertentu, arahkan kursor ke jendelanya; tidak membuka atau memfokuskan aplikasi. " +
        "Izin .env: SATOU_SCREEN_CAPTURE_ENABLED, SATOU_SCREEN_OCR_ENABLED, " +
        "SATOU_WINDOW_INSPECTION_ENABLED sesuai aksi.";
    private static readonly Regex Address = new(
        @"\A(?:capri(?:\s*[,!:]\s*|\s+)(?:(?:tolong|coba)\s+)?|/screen(?:\s+|\z))(?<cmd>.*)\z",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    private static readonly Regex Find = new(
        @"\A(?:cari(?:kan)?|temukan|tunjukkan\s+letak|find)\s+(?:(?:tulisan|teks|text|kata|tombol|menu|label)\s+)?(?<query>.+)\z",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    private static readonly Regex Compound = new(
        @"\b(?:lalu|kemudian|setelah itu|klik|click|hapus|delete|kirim|send|upload|ketik|paste|jalankan|execute|salin|copy|buka)\b",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    private static readonly Regex WindowSuffix = new(
        @"\s+(?:di|pada)\s+jendela(?:\s+(?:ini|di bawah kursor))?\z",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    private static readonly Regex ScreenSuffix = new(
        @"\s+(?:di|pada)\s+(?:layar(?:\s+(?:ini|utama))?|screen)\z",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    internal static CapriScreenIntent? Parse(string? text)
    {
        if (string.IsNullOrWhiteSpace(text)) return null;
        var m = Address.Match(text.Trim());
        if (!m.Success) return null;
        string original = m.Groups["cmd"].Value.Trim();
        string c = Regex.Replace(original, @"\s+", " ").TrimEnd('.', '!').Trim();
        string lower = c.ToLowerInvariant();
        bool slash = text.TrimStart().StartsWith("/screen", StringComparison.OrdinalIgnoreCase);
        bool screenLike = slash || Regex.IsMatch(lower,
            @"\A(?:screenshot|ambil\s+(?:gambar|tangkapan)\s+layar|baca\s+(?:teks|tulisan|isi)\s+(?:di\s+)?(?:layar|jendela)|cari(?:kan)?\s+(?:tulisan|teks|text|kata|tombol|menu|label)|temukan\s+(?:tulisan|teks|tombol|menu|label)|tunjukkan\s+letak|bantuan\s+layar|ocr|(?:buka|lihat|tampilkan)\s+(?:folder\s+(?:hasil\s+)?)?screenshots?|open\s+screenshot)\b");
        if (!screenLike) return null;
        CapriScreenIntent Unsupported() => new("help", "", "");
        if (text.Length > 220 || text.IndexOfAny(new[]{'\r','\n','\t'}) >= 0 ||
            original.EndsWith("?", StringComparison.Ordinal))
            return Unsupported();
        // Explicit read-only navigation of existing screenshots; no free paths.
        if (lower is "buka screenshot" or "buka screenshot terakhir" or "buka screenshot tadi" or
            "buka screenshot barusan" or "lihat screenshot terakhir" or "tampilkan screenshot terakhir" or
            "open screenshot")
            return new("open", "latest", "");
        if (lower is "buka folder screenshot" or "buka folder screenshots" or
            "buka folder hasil screenshot" or "lihat folder screenshot" or "open screenshot folder" ||
            (slash && lower == "open folder"))
            return new("open", "folder", "");
        if (Compound.IsMatch(c)) return Unsupported();
        if (lower is "" or "help" or "bantuan layar") return Unsupported();
        if (lower is "screenshot" or "screenshot layar ini" or "screenshot layar utama" or
            "ambil gambar layar" or "ambil tangkapan layar")
            return new("capture", "screen", "");
        if (lower is "screenshot area" or "crop" or "crop screenshot")
            return new("capture", "crop", "");
        if (lower is "screenshot jendela ini" or "screenshot jendela di bawah kursor")
            return new("capture", "window", "");
        if (lower is "read" or "ocr" or "baca teks di layar" or "baca tulisan di layar" or
            "baca isi layar" or "baca teks layar")
            return new("read", "screen", "");
        if (lower is "baca teks di jendela ini" or "baca tulisan di jendela ini")
            return new("read", "window", "");
        var find = Find.Match(c);
        if (find.Success)
        {
            string query = find.Groups["query"].Value.Trim();
            string scope = WindowSuffix.IsMatch(query) ? "window" : "screen";
            query = WindowSuffix.Replace(query, "");
            query = ScreenSuffix.Replace(query, "").Trim().Trim('"', '\'').Trim();
            if (query.Length >= 2 && query.Length <= 80 &&
                !Regex.IsMatch(query, @"[\p{C};!?]") &&
                !Compound.IsMatch(query) &&
                query.ToLowerInvariant() is not ("ini" or "itu" or "tersebut"))
                return new("find", scope, query);
        }
        return Unsupported();
    }
}
