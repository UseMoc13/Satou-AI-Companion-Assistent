using System;
using System.Windows.Forms;
using System.Drawing;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private bool aceWindowControlEnabled;
    private bool SpeakAceAction(string cue,string? requestId=null)
    {
        if(!CapriAceActionVoicePolicy.AllowsCue(AceResponseMode(),cue) || !MoodSessionActive || closing ||
            pendingCharacterSwitch!=null || !voiceReady || voicePhase!="idle")return false;
        return WriteGuiPacket(System.Text.Json.JsonSerializer.Serialize(new {
            version=1,type="avatar.action.voice",request_id=requestId??("acevoice-"+Guid.NewGuid().ToString("N")),
            payload=new {cue}
        }),512);
    }
    private (CapriAceWindow Target,string Action,long Deadline,string? Receipt,Rectangle? ExpectedBounds)? aceWindowOperation;
    private string aceWindowStatus="IDLE";
    private int aceWindowReplyVariant;
    private bool AceWindowGuard()
    {
        return aceEnabled && aceWindowControlEnabled && MoodSessionActive && !closing &&
            pendingCharacterSwitch==null && AceMode()==CapriAvatarCommandMode.Possessed &&
            !AceBusy() && !acePossessionPending.HasValue && !acePossessionAttaching.HasValue &&
            aceBodyPlan==null && !possessionEntering && possessionTarget!=IntPtr.Zero;
    }
    private bool CurrentAceWindow(out CapriAceWindow target)
    {
        target=default;
        return possessionTarget!=IntPtr.Zero && CompanionWindowSurfaces.TryAceWindow(possessionTarget,out target) &&
            target.Pid==possessionPid && target.Thread==possessionThread;
    }
    private string AceWindowPermission(bool enabled)
    {
        if(!MoodSessionActive || closing || pendingCharacterSwitch!=null)return "CAPRI_INACTIVE";
        if(!CapriAceWindowControlPolicy.Save(FindProjectRoot(),enabled))return "SAVE_FAILED";
        aceWindowControlEnabled=enabled;
        if(!enabled) CancelAceWindowObservation("PERMISSION_OFF");
        return AceStatus();
    }
    private string ExecuteAceWindow(string wire,string source)
    {
        if(!CapriAceWindowControlPolicy.TryWire(wire,out string action,out string app))return "Perintah jendela itu belum kukenal.";
        string Finish(string status,string reply){aceWindowStatus=status;aceLastResult=wire+" · "+source+" · "+status;if(AceConversation(source))SpeakAceAction(CapriAceActionVoicePolicy.Window(status,action));return reply;}
        if(!MoodSessionActive || closing || pendingCharacterSwitch!=null)return Finish("BLOCKED · CAPRI_INACTIVE","Capri belum siap.");
        if(AceMode()!=CapriAvatarCommandMode.Possessed)return Finish("BLOCKED · NO_POSSESSION","Aku belum merasuki jendela. Pilih target possession dulu, ya.");
        if(!CurrentAceWindow(out var target))return Finish("BLOCKED · TARGET_CHANGED","Jendela yang kurasuki sudah berubah atau hilang.");
        if(!CapriAceWindowControlPolicy.Matches(app,target.App))
            return Finish("BLOCKED · TARGET_MISMATCH","Aku sedang merasuki "+target.App+", bukan "+app+". Aku tidak akan mengubah jendela lain.");
        if(!aceEnabled || !aceWindowControlEnabled)return Finish("BLOCKED · CONTROL_OFF","Aku tahu jendela yang kamu maksud, tetapi izin Possessed Window Control belum aktif. Aktifkan di Settings > Avatar Control.");
        if(aceWindowOperation.HasValue || !AceWindowGuard())return Finish("BLOCKED · BUSY","Aku masih sibuk atau sedang berpindah. Coba lagi setelah selesai.");
        string initial=CompanionWindowSurfaces.AceWindowState(target);
        if(CapriAceWindowControlPolicy.Satisfied(action,initial))
            return Finish("ALREADY · "+initial,"Jendela "+target.App+" sudah dalam keadaan yang kamu minta.");
        if(initial is not ("normal" or "maximized"))return Finish("BLOCKED · TARGET_CHANGED","Jendelanya tidak lagi tersedia.");
        Rectangle? expectedBounds=null;
        if(CapriAceWindowControlPolicy.IsGeometry(action))
        {
            if(initial!="normal")return Finish("BLOCKED · NORMAL_REQUIRED","Kembalikan ukuran jendela ke normal dulu, ya.");
            if(!CompanionWindowSurfaces.TryAceGeometry(target,out var raw) ||
                !CapriAceWindowControlPolicy.TryGeometry(action,raw,Screen.FromHandle(target.Handle).WorkingArea,out var planned))
                return Finish("BLOCKED · GEOMETRY_UNAVAILABLE","Ukuran atau posisi itu tidak muat di area kerja monitor.");
            if(CapriAceWindowControlPolicy.GeometryMatches(raw,planned))
                return Finish("ALREADY · geometry","Jendelanya sudah pada posisi atau ukuran itu.");
            expectedBounds=planned;
        }
        if(action=="close")
        {
            // A close is potentially destructive; explicit confirmation of the
            // captured target. Never choose save/discard for the user.
            var answer=MessageBox.Show("Tutup jendela "+target.App+" yang sedang dirasuki? Jika ada perubahan belum disimpan, aplikasi akan menampilkan konfirmasi sendiri.",
                "Capri · Konfirmasi tutup jendela",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2);
            if(answer!=DialogResult.Yes)return Finish("CANCELLED","Oke, jendelanya tidak kututup.");
        }
        // Re-check after modal confirmation, never replace target with foreground.
        if(!AceWindowGuard() || !CurrentAceWindow(out var current) || !CapriAcePossessionPolicy.Same(target,current))
            return Finish("BLOCKED · TARGET_CHANGED","Targetnya berubah sebelum aksi dijalankan. Aku batalkan.");
        if(!(expectedBounds.HasValue ? CompanionWindowSurfaces.RequestAceGeometry(target,expectedBounds.Value) :
                CompanionWindowSurfaces.RequestAceWindowAction(target,action)))
            return Finish("NOT_STARTED","Windows belum menerima permintaanku untuk "+target.App+".");
        string verb=action switch {"maximize"=>"memperbesar","minimize"=>"meminimalkan","restore"=>"mengembalikan ukuran","close"=>"menutup",_=>"mengatur posisi atau ukuran"};
        string receipt=(aceWindowReplyVariant++%2==0?"Oke, aku coba ":"Baik, aku akan ")+verb+" jendela "+target.App+".";
        aceWindowOperation=(target,action,Environment.TickCount64+CapriAceWindowControlPolicy.TimeoutMs,AceConversation(source)?receipt:null,expectedBounds);
        acePriorityUntil=Environment.TickCount64+1000;
        return Finish("PENDING · "+action+" · "+target.App,receipt);
    }
    private void CancelAceWindowObservation(string reason)
    {
        if(!aceWindowOperation.HasValue)return;
        var op=aceWindowOperation.Value;aceWindowOperation=null;
        aceWindowStatus="OBSERVATION_CANCELLED · "+reason;
        if(op.Receipt!=null && !closing && MoodSessionActive)
            chatPanel?.CompleteLocalAvatarPossession(op.Receipt,"Pemantauan dihentikan. Permintaan yang sudah dikirim ke Windows tidak dapat ditarik kembali.");
    }
    private void TickAceWindow()
    {
        if(!aceWindowOperation.HasValue)return;
        if(!aceEnabled || !aceWindowControlEnabled || !MoodSessionActive || closing || pendingCharacterSwitch!=null)
        {CancelAceWindowObservation("SESSION_OR_PERMISSION");return;}
        var op=aceWindowOperation.Value;
        string observed=CompanionWindowSurfaces.AceWindowState(op.Target);
        bool success=op.ExpectedBounds.HasValue
            ? observed=="normal" && CompanionWindowSurfaces.TryAceGeometry(op.Target,out var actual) &&
                CapriAceWindowControlPolicy.GeometryMatches(actual,op.ExpectedBounds.Value)
            : CapriAceWindowControlPolicy.Satisfied(op.Action,observed);
        if(!success && observed!="changed" && observed!="closed" && Environment.TickCount64<op.Deadline)return;
        aceWindowOperation=null;
        aceWindowStatus=(success?"VERIFIED":"NOT_VERIFIED")+" · "+op.Action+" · "+observed;
        aceLastResult=aceWindowStatus;
        string reply=success?op.Action switch
        {
            "maximize"=>"Sudah, jendela "+op.Target.App+" sekarang maksimal.",
            "minimize"=>"Sudah, jendela "+op.Target.App+" diminimalkan.",
            "restore"=>"Sudah, ukuran jendela "+op.Target.App+" kembali normal.",
            "close"=>"Jendela "+op.Target.App+" sudah tertutup.",
            _=>"Sudah, posisi atau ukuran jendela "+op.Target.App+" sesuai permintaan."
        }:op.Action=="close"?"Jendelanya belum terverifikasi tertutup. Jika ada dialog penyimpanan, selesaikan sendiri, ya.":"Aku belum bisa memastikan perubahan jendela "+op.Target.App+".";
        if(op.Receipt!=null)
        {
            string cue=CapriAceActionVoicePolicy.Window(aceWindowStatus,op.Action);
            if(success && CapriAceActionVoicePolicy.Valid(cue))reply=CapriAceActionVoicePolicy.Phrase(cue);
            chatPanel?.CompleteLocalAvatarPossession(op.Receipt,reply);
            SpeakAceAction(cue);
        }
        ShowSurfaceHint(reply);
    }
}
