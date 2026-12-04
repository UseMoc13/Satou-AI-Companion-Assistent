using System;
using System.Text.Json;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    // H36-C6C: the ChatPanel sends only a FIXED intent ID, never its text
    // or any private UI observation. Python remains the sole Groq owner.
    private bool SendReviewedPlannerRequest(string intent)
    {
        if (closing || managedPack != "capri-desktop" ||
            packId != "capri-desktop" || characterName != "Capri" ||
            !assistantEnabled || !voiceReady || voicePhase != "idle" ||
            pendingPlannerRequestId != null ||
            pendingCharacterSwitch != null || pendingStudioRequest != null ||
            pendingGroqRequestId != null || gestureProcess.IsRunning ||
            CapriPlannerGuiContract.ExpectedTool(intent).Length == 0)
            return false;
        string id = "plan-" + Guid.NewGuid().ToString("N");
        var packet = JsonSerializer.Serialize(new {
            version = 1, type = "planner.review", request_id = id,
            payload = new { character = "capri", intent }
        });
        if (!WriteGuiPacket(packet, 512)) return false;
        pendingPlannerRequestId = id;
        pendingPlannerIntent = intent;
        pendingPlannerRequestedAt = Environment.TickCount64;
        return true;
    }

    private void EndReviewedPlannerRequest()
    {
        pendingPlannerRequestId = null;
        pendingPlannerIntent = null;
        pendingPlannerRequestedAt = 0;
        chatPanel?.CompletePlannerRequest();
    }

    private void ApplyPlannerReview(string id, string state, string intent,
                                    string token, string canonical)
    {
        if (closing || IsDisposed || id != pendingPlannerRequestId ||
            packId != "capri-desktop" || characterName != "Capri")
            return;
        if (state != "ready")
        {
            EndReviewedPlannerRequest();
            ShowSurfaceHint(state switch {
                "off" => "Aktifkan ketiga pengaturan Groq Shadow/GUI Planner di Settings.",
                "busy" => "Capri sedang sibuk. Planner tidak dijalankan.",
                _ => "Permintaan planner tidak valid. Tidak ada request Groq."
            });
            return;
        }
        if (intent != pendingPlannerIntent || voicePhase != "idle" ||
            !CapriPlannerGuiContract.IsValidReview(id, state, intent,
                                                    token, canonical))
        {
            EndReviewedPlannerRequest();
            ShowSurfaceHint("Review planner tidak cocok dengan permintaan. Dibatalkan.");
            return;
        }
        // The literal canonical sentence is trusted PYTHON source data and
        // is rechecked against our static display contract. User YES grants
        // only one request to Groq; it NEVER approves tool execution.
        var decision = MessageBox.Show(this,
            "Capri akan mengirim kalimat PUBLIK berikut ke Groq:\n\n" +
            canonical +
            "\n\nTeks chat, file dan UI tidak dikirim. " +
            "ZDR tidak berarti pemrosesan lokal.\n\n" +
            "YES = izin SATU permintaan jaringan. NO = batal.\n" +
            "Tool masih memerlukan konfirmasi Jalankan/Batal sendiri.",
            "H36-C6C · Izin Kirim Groq (bukan izin tool)",
            MessageBoxButtons.YesNo, MessageBoxIcon.Question,
            MessageBoxDefaultButton.Button2);
        bool accepted = decision == DialogResult.Yes &&
            !closing && pendingPlannerRequestId == id &&
            pendingPlannerIntent == intent && voicePhase == "idle" &&
            pendingCharacterSwitch == null && pendingStudioRequest == null &&
            pendingGroqRequestId == null && !gestureProcess.IsRunning;
        var reply = JsonSerializer.Serialize(new {
            version = 1, type = "planner.decision", request_id = id,
            payload = new { token, accepted }
        });
        bool sent = WriteGuiPacket(reply, 512);
        if (!accepted || !sent)
        {
            EndReviewedPlannerRequest();
            ShowSurfaceHint(accepted && !sent
                ? "Gagal mengirim izin. Tidak ada aksi dilakukan."
                : "Izin pengiriman Groq dibatalkan.");
            return;
        }
        pendingPlannerRequestedAt = Environment.TickCount64;
        ShowSurfaceHint("Groq memeriksa proposal. Belum ada tool dijalankan.");
    }

    private void ApplyPlannerAutoResult(string id, string toolId,
                                         JsonElement result)
    {
        if (closing || IsDisposed || id != pendingPlannerRequestId ||
            pendingPlannerIntent is null ||
            !CapriPlannerGuiContract.IsExpectedTool(
                pendingPlannerIntent, toolId) ||
            !CapriPlannerGuiContract.IsValidAutoResult(id, toolId, result))
            return;
        EndReviewedPlannerRequest();
        if (packId != "capri-desktop" || characterName != "Capri" ||
            !assistantEnabled || chatPanel is null || chatPanel.IsDisposed)
            return;
        var pretty = JsonSerializer.Serialize(result,
            new JsonSerializerOptions { WriteIndented = true });
        chatPanel.ShowChatNear(this, owner: dock);
        chatPanel.ShowPreapprovedToolResult(id, toolId, pretty);
        ShowSurfaceHint("Tool baca-saja berizin selesai secara lokal. " +
                        "Hasil tidak dikirim ke Groq.");
    }

    private void ApplyPlannerProposal(string id, string stage, string toolId)
    {
        if (closing || IsDisposed || id != pendingPlannerRequestId)
            return;
        string intent = pendingPlannerIntent ?? "";
        EndReviewedPlannerRequest();
        if (stage != "suggested")
        {
            ShowSurfaceHint(stage switch {
                "no_proposal" => "Groq tidak mengusulkan tool. Tidak ada aksi.",
                "rejected" => "Usulan Groq ditolak pemeriksaan keamanan lokal.",
                "error" => "Groq gagal. Tidak ada tool dijalankan.",
                _ => "Usulan dibatalkan. Tidak ada aksi."
            });
            return;
        }
        if (!CapriPlannerGuiContract.IsExpectedTool(intent, toolId) ||
            voicePhase != "idle" || pendingCharacterSwitch != null ||
            pendingStudioRequest != null || !assistantEnabled ||
            gestureProcess.IsRunning || chatPanel is null || chatPanel.IsDisposed)
        {
            ShowSurfaceHint("Proposal tidak sesuai atau sesi berubah. Ditolak.");
            return;
        }
        chatPanel.ShowChatNear(this, owner: dock);
        var next = MessageBox.Show(chatPanel,
            "Groq hanya MENGUSULKAN: " + toolId +
            "\n\nBelum ada tool dijalankan. " +
            "YES membuka pratinjau izin tool lokal. " +
            "NO mengabaikan proposal.\n\n" +
            (toolId == "pc_control"
                ? "PC Control hanya membuka Settings; fokus Notepad " +
                  "tetap memerlukan sesi dan izin terpisah."
                : "Setelah YES, pilih Jalankan/Batal pada " +
                  "pratinjau tool yang berbeda."),
            "H36-C6C · Tinjau Proposal (bukan izin eksekusi)",
            MessageBoxButtons.YesNo, MessageBoxIcon.Information,
            MessageBoxDefaultButton.Button2);
        if (next != DialogResult.Yes || closing ||
            packId != "capri-desktop" || characterName != "Capri" ||
            pendingCharacterSwitch != null || pendingStudioRequest != null ||
            pendingGroqRequestId != null || voicePhase != "idle" ||
            gestureProcess.IsRunning)
            return;
        bool offered = chatPanel.TrySelectConfirmedVoiceTool(toolId);
        ShowSurfaceHint(offered
            ? "Usulan diteruskan ke pratinjau izin lokal. " +
              "Periksa lalu pilih Jalankan/Batal."
            : "Chat sedang sibuk atau tool tidak tersedia. Tidak ada aksi.");
    }
}
