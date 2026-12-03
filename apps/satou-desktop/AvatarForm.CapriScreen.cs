using System;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private string? cuiScreenId;
    private string? cuiScreenReceipt;
    private long cuiScreenExpires;
    private bool cuiScreenFromChat;
    private string? TryCapriScreenChat(string text)
    {
        var intent = CapriScreenCommandPolicy.Parse(text);
        if (intent == null) return null;
        return RunCapriScreenIntent(intent,chatPanel,true);
    }

    private string RunCapriScreenIntent(CapriScreenIntent intent, IWin32Window? owner,bool fromChat)
    {
        if (intent.Action == "help") return CapriScreenCommandPolicy.Help;
        if (closing || managedPack != "capri-desktop" || characterName != "Capri" ||
            (fromChat && chatPanel is not { IsDisposed: false, Visible: true }) || !voiceReady)
            return "Tool layar memerlukan Capri managed dan VoiceEngine siap.";
        if (cuiScreenId != null && Environment.TickCount64 >= cuiScreenExpires &&
            voicePhase == "idle")
        {
            // Only discard an expired UI receipt; never retry its capture.
            cuiScreenId = cuiScreenReceipt = null;
        }
        if (cuiScreenId != null || voicePhase != "idle" || gestureProcess.IsRunning || pcControl.HasSession)
            return "Selesaikan aktivitas suara atau STOP Gesture/PC Control terlebih dahulu.";
        bool opening = intent.Action == "open";
        string scope = intent.Scope switch {
            "window" => "Ambil gambar monitor utama di RAM, lalu gunakan wilayah jendela di bawah kursor yang terlihat. Jendela tertutup/overlay dapat ikut terlihat; preview pencarian lama bisa menampilkan monitor utama.",
            "crop" => "Monitor utama; setelah capture pilih area pada gambar beku.",
            _ => "Monitor utama termasuk aplikasi lain yang terlihat."
        };
        string operation = intent.Action switch {
            "capture" => "Simpan PNG baru di workspace/screenshots; file tetap ada sampai dihapus manual.",
            "read" => "OCR lokal; teks ditampilkan pada jendela lokal sementara, tidak disimpan.",
            _ => "UIA dan kemungkinan OCR lokal; hasil highlight pada gambar beku, bukan klik."
        };
        string target = intent.Action == "find" ? "\nTeks yang dicari: " + intent.Query : "";
        if (!opening && MessageBox.Show(owner, scope + "\n" + operation + target +
            "\n\nSetelah Izinkan, ada jeda 3 detik untuk memilih tampilan. " +
            "Sembunyikan informasi pribadi. Tidak dikirim ke AI/cloud. ESC membatalkan.",
            "Capri · Izin layar lokal (sekali)", MessageBoxButtons.YesNo,
            MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) != DialogResult.Yes)
            return "Oke, tidak jadi membaca layar.";
        if (closing || managedPack != "capri-desktop" || voicePhase != "idle" ||
            gestureProcess.IsRunning || pcControl.HasSession)
            return "Aktivitas berubah; izin layar dibatalkan.";
        string id = "cuiscreen-" + Guid.NewGuid().ToString("N");
        string receipt = opening
            ? "Permintaan membuka hasil screenshot " + id[^8..] + " diterima."
            : "Permintaan layar lokal " + id[^8..] +
              " diterima. Siapkan tampilan selama 3 detik; ESC membatalkan.";
        cuiScreenFromChat=fromChat;
        cuiScreenId = id;
        cuiScreenReceipt = receipt;
        cuiScreenExpires = Environment.TickCount64 + 140_000;
        if (!WriteGuiPacket(JsonSerializer.Serialize(new {
            version = 1, type = "capri.screen.request", request_id = id,
            payload = new { action = intent.Action, scope = intent.Scope,
                query = intent.Query, approved = true }
        }), 1024))
        {
            cuiScreenId = cuiScreenReceipt = null;
            return "Bridge tool layar tidak tersedia; tidak ada capture.";
        }
        return receipt;
    }

    private void CompleteCapriScreen(string id, string state, string file, int count, string source)
    {
        if (id != cuiScreenId || cuiScreenReceipt == null) return;
        string receipt = cuiScreenReceipt;
        cuiScreenId = cuiScreenReceipt = null;
        if (closing || managedPack != "capri-desktop" || characterName != "Capri") return;
        string result = state switch {
            "saved" when Regex.IsMatch(file, @"\Asatou-(?:screen|crop|window)-[a-f0-9]{32}\.png\z")
                => "Screenshot tersimpan lokal di folder screenshots pada workspace yang dikonfigurasi: " + file,
            "open_requested" when Regex.IsMatch(file, @"\Asatou-(?:screen|crop|window)-[a-f0-9]{32}\.png\z")
                => "Aku sudah meminta Windows membuka screenshot terbaru: " + file,
            "folder_requested" => "Aku sudah meminta Windows membuka folder screenshot.",
            "no_screenshot" => "Belum ada screenshot tersimpan yang bisa dibuka di workspace ini.",
            "no_folder" => "Folder screenshot belum tersedia. Ambil screenshot terlebih dahulu.",
            "read" => "OCR selesai. Teks hanya ditampilkan pada jendela lokal sementara.",
            "found" when count >= 1 && count <= 20 && source is ("uia" or "ocr" or "hybrid")
                => "Ditemukan " + count + " kecocokan (" + source + "). Highlight ditampilkan pada gambar beku, bukan target klik.",
            "not_found" => "Belum menemukan teks tersebut pada pemindaian yang disetujui.",
            "disabled" => "Izin layar belum aktif. Buka Settings > PC Control > Screen Tools, simpan dan restart Capri. " + CapriScreenCommandPolicy.Help,
            "busy" => "Aku sedang sibuk; tidak jadi membaca layar.",
            "cancelled" => "Permintaan dibatalkan. Jika PNG sudah selesai disimpan, file tetap ada.",
            "unavailable" => "Tool layar tidak tersedia. Periksa Windows, Pillow, Tesseract, dan izin lokal.",
            _ => "Aku belum bisa memastikan hasil pembacaan layar."
        };
        if(cuiScreenFromChat)chatPanel?.CompleteLocalAvatarPossession(receipt, result);
        ShowSurfaceHint(result);
        // Reuse existing finite audio bank; never speak OCR content or file names.
        if (voiceReady && voicePhase == "idle" && !AceBusy())
            SpeakAceAction(state is ("saved" or "read" or "found" or "open_requested" or "folder_requested") ? "avatar-info" :
                state == "cancelled" ? "cancelled" : "unverified");
    }
}
