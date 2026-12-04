using System;
using System.Windows.Forms;
using System.Drawing;
using System.Linq;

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
    private (CapriAceWindow Target,string Action,long Deadline,string? Receipt,Rectangle? ExpectedBounds,CapriAceMonitor[]? MonitorLayout,string? DestinationDevice,string? MonitorLabel)? aceWindowOperation;
    private CapriAceUndo? aceUndo,aceUndoCandidate;
    private void ClearAceUndo(){aceUndo=null;aceUndoCandidate=null;}
    private static CapriAceMonitor AceMonitorFor(CapriAceWindow target)
    {
        var screen=Screen.FromHandle(target.Handle);
        return new CapriAceMonitor(screen.DeviceName,screen.Bounds,screen.WorkingArea,screen.Primary);
    }
    private CapriAceMonitor[] aceMonitorList=Array.Empty<CapriAceMonitor>();
    private long aceMonitorListAt=-1;
    private void ClearAceMonitorList()
    {aceMonitorList=Array.Empty<CapriAceMonitor>();aceMonitorListAt=-1;}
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
        if(!enabled){CancelAceWindowObservation("PERMISSION_OFF");ClearAceMonitorList();}
        return AceStatus();
    }
    private string ExecuteAceWindow(string wire,string source)
    {
        if(!CapriAceWindowControlPolicy.TryWire(wire,out string action,out string app))return "Perintah jendela itu belum kukenal.";
        if(CapriAceWindowControlPolicy.IsBulkScope(app))return StartAceBulkWindow(action,source,app=="all-except-active");
        if(AceBulkActive)return "Kontrol massal masih berlangsung. Gunakan Capri, stop avatar untuk menghentikannya.";
        string Finish(string status,string reply){aceWindowStatus=status;aceLastResult=wire+" · "+source+" · "+status;return AceConversation(source)?AceResultFeedback(CapriAceActionVoicePolicy.Window(status,action),reply):reply;}
        if(!MoodSessionActive || closing || pendingCharacterSwitch!=null)return Finish("BLOCKED · CAPRI_INACTIVE","Capri belum siap.");
        if(AceMode()!=CapriAvatarCommandMode.Possessed)return Finish("BLOCKED · NO_POSSESSION","Aku belum merasuki jendela. Pilih target possession dulu, ya.");
        if(!CurrentAceWindow(out var target))return Finish("BLOCKED · TARGET_CHANGED","Jendela yang kurasuki sudah berubah atau hilang.");
        if(!CapriAceWindowControlPolicy.Matches(app,target.App))
            return Finish("BLOCKED · TARGET_MISMATCH","Aku sedang merasuki "+target.App+", bukan "+app+". Aku tidak akan mengubah jendela lain.");
        if(action=="window-status")
        {
            if(!aceEnabled)return Finish("BLOCKED · CONTROL_OFF","Avatar Control belum aktif.");
            string state=CompanionWindowSurfaces.AceWindowState(target);
            string geometry=CompanionWindowSurfaces.TryAceGeometry(target,out var bounds)?
                $"\r\nPosisi: {bounds.X}, {bounds.Y}\r\nUkuran: {bounds.Width} × {bounds.Height}":"";
            string undo=aceUndo is { } saved && CapriAceWindowControlPolicy.CanUndo(saved,target,bounds,AceMonitorFor(target),Environment.TickCount64)
                ?"tersedia":"tidak tersedia";
            return Finish("WINDOW_STATUS","Target: "+target.App+"\r\nStatus: "+state+
                "\r\nFokus: "+(CompanionWindowSurfaces.AceWindowFocused(target)?"aktif":"tidak aktif")+geometry+"\r\nUndo layout: "+undo);
        }
        if(action=="monitor-list")
        {
            if(!aceEnabled)return Finish("BLOCKED · CONTROL_OFF","Avatar Control belum aktif.");
            if(aceWindowOperation.HasValue)return Finish("BLOCKED · BUSY","Tunggu pemindahan jendela selesai.");
            var monitors=CompanionWindowSurfaces.AceMonitors();
            ClearAceMonitorList();
            if(monitors.Length==0)return Finish("NOT_STARTED","Daftar monitor tidak tersedia.");
            aceMonitorList=monitors;aceMonitorListAt=Environment.TickCount64;
            string sourceDevice=Screen.FromHandle(target.Handle).DeviceName;
            string detail="Nomor monitor Capri (berlaku 60 detik):\r\n"+
                string.Join("\r\n",monitors.Select((m,i)=>
                    $"{i+1}. {m.Bounds.Width}×{m.Bounds.Height} · posisi {m.Bounds.X},{m.Bounds.Y}"+
                    (m.Primary?" · utama":"")+(m.Device==sourceDevice?" · target saat ini":"")))+
                "\r\nGunakan: Capri, pindahkan jendela ke monitor 2 (sesuaikan nomor).";
            return Finish("MONITOR_LIST",detail);
        }
        if(!aceEnabled || !aceWindowControlEnabled)return Finish("BLOCKED · CONTROL_OFF","Aku tahu jendela yang kamu maksud, tetapi izin Possessed Window Control belum aktif. Aktifkan di Settings > Avatar Control.");
        if(aceWindowOperation.HasValue || !AceWindowGuard())return Finish("BLOCKED · BUSY","Aku masih sibuk atau sedang berpindah. Coba lagi setelah selesai.");
        string initial=CompanionWindowSurfaces.AceWindowState(target);
        if(action=="focus" && CompanionWindowSurfaces.AceWindowFocused(target))
            return Finish("ALREADY · focus","Jendela "+target.App+" sudah aktif.");
        if(CapriAceWindowControlPolicy.Satisfied(action,initial))
            return Finish("ALREADY · "+initial,"Target: "+target.App+" · "+(initial=="maximized"?"maksimal":initial=="minimized"?"minimal":"ukuran normal")+".");
        if(initial is not ("normal" or "maximized"))return Finish("BLOCKED · TARGET_CHANGED","Jendelanya tidak lagi tersedia.");
        Rectangle? expectedBounds=null;
        CapriAceMonitor[]? monitorLayout=null;
        CapriAceMonitor destinationMonitor=default;
        Rectangle originalBounds=Rectangle.Empty;
        string sourceDeviceName="",monitorLabel="";
        CapriAceMonitor? localMonitor=null;
        CapriAceUndo? newUndo=null;
        if(action=="undo-geometry")
        {
            if(initial!="normal" || aceUndo is not { } saved ||
                !CompanionWindowSurfaces.TryAceGeometry(target,out originalBounds) ||
                !CapriAceWindowControlPolicy.CanUndo(saved,target,originalBounds,AceMonitorFor(target),Environment.TickCount64))
            {
                ClearAceUndo();
                return Finish("BLOCKED · UNDO_UNAVAILABLE","Tidak ada layout terakhir yang aman dikembalikan. Target, ukuran, monitor atau waktu undo mungkin berubah.");
            }
            expectedBounds=saved.Before;localMonitor=saved.Monitor;
        }
        else if(CapriAceWindowControlPolicy.IsMonitorMove(action))
        {
            if(initial!="normal")return Finish("BLOCKED · NORMAL_REQUIRED","Kembalikan ukuran jendela ke normal dulu, ya.");
            var layout=CompanionWindowSurfaces.AceMonitors();
            if(action!="monitor-primary" && (!CapriAcePossessionPolicy.ListFresh(Environment.TickCount64,aceMonitorListAt) ||
                !CapriAceWindowControlPolicy.SameMonitorLayout(aceMonitorList,layout)))
            {
                ClearAceMonitorList();
                return Finish("BLOCKED · MONITOR_LIST_REQUIRED","Minta daftar monitor possession yang baru, lalu pilih nomor monitor dari daftar.");
            }
            if(!CapriAceWindowControlPolicy.TryMonitorTarget(action,layout,out destinationMonitor))
                return Finish("BLOCKED · MONITOR_UNAVAILABLE","Monitor tujuan tidak tersedia.");
            sourceDeviceName=Screen.FromHandle(target.Handle).DeviceName;
            int sourceIndex=Array.FindIndex(layout,m=>m.Device==sourceDeviceName);
            if(sourceIndex<0)return Finish("BLOCKED · MONITOR_UNAVAILABLE","Monitor asal tidak tersedia.");
            monitorLabel="monitor "+(Array.IndexOf(layout,destinationMonitor)+1)+(destinationMonitor.Primary?" (utama)":"");
            if(sourceDeviceName==destinationMonitor.Device)
                return Finish("ALREADY · monitor","Jendela sudah berada di "+monitorLabel+".");
            if(!CompanionWindowSurfaces.TryAceGeometry(target,out originalBounds) ||
                !CapriAceWindowControlPolicy.TryMonitorGeometry(originalBounds,layout[sourceIndex].Work,destinationMonitor.Work,out var planned))
                return Finish("BLOCKED · GEOMETRY_UNAVAILABLE","Jendela tidak muat di monitor tujuan tanpa mengubah ukurannya.");
            expectedBounds=planned;monitorLayout=layout;
        }
        else if(CapriAceWindowControlPolicy.IsGeometry(action))
        {
            if(initial!="normal")return Finish("BLOCKED · NORMAL_REQUIRED","Kembalikan ukuran jendela ke normal dulu, ya.");
            if(!CompanionWindowSurfaces.TryAceGeometry(target,out var raw) ||
                !CapriAceWindowControlPolicy.TryGeometry(action,raw,Screen.FromHandle(target.Handle).WorkingArea,out var planned))
                return Finish("BLOCKED · GEOMETRY_UNAVAILABLE","Ukuran atau posisi itu tidak muat di area kerja monitor.");
            if(CapriAceWindowControlPolicy.GeometryMatches(raw,planned))
                return Finish("ALREADY · geometry","Jendelanya sudah pada posisi atau ukuran itu.");
            expectedBounds=planned;originalBounds=raw;localMonitor=AceMonitorFor(target);
            if(localMonitor.Value.Work.Contains(raw))
                newUndo=new CapriAceUndo(target,raw,planned,localMonitor.Value,0);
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
        if(action!="focus")ClearAceUndo();
        if(!(action=="focus"?CompanionWindowSurfaces.RequestAceFocus(target):
                monitorLayout!=null && expectedBounds.HasValue
                ? CompanionWindowSurfaces.RequestAceMonitorMove(target,originalBounds,expectedBounds.Value,sourceDeviceName,destinationMonitor,monitorLayout)
                : localMonitor.HasValue && expectedBounds.HasValue
                ? CompanionWindowSurfaces.RequestAceLayout(target,originalBounds,expectedBounds.Value,localMonitor.Value):
                CompanionWindowSurfaces.RequestAceWindowAction(target,action)))
            return Finish("NOT_STARTED","Windows belum menerima permintaanku untuk "+target.App+".");
        aceUndoCandidate=newUndo;
        string verb=action switch {"maximize"=>"memperbesar","minimize"=>"meminimalkan","restore"=>"mengembalikan ukuran","close"=>"menutup",
            "focus"=>"memfokuskan","undo-geometry"=>"mengembalikan layout",_=>"mengatur posisi atau ukuran"};
        string receipt=monitorLayout!=null?"Aku coba pindahkan jendela "+target.App+" ke "+monitorLabel+".":
            (aceWindowReplyVariant++%2==0?"Oke, aku coba ":"Baik, aku akan ")+verb+" jendela "+target.App+".";
        aceWindowOperation=(target,action,Environment.TickCount64+CapriAceWindowControlPolicy.TimeoutMs,AceConversation(source)?receipt:null,
            expectedBounds,monitorLayout,monitorLayout!=null?destinationMonitor.Device:null,monitorLayout!=null?monitorLabel:null);
        acePriorityUntil=Environment.TickCount64+1000;
        return Finish("PENDING · "+action+" · "+target.App,receipt);
    }
    private void CancelAceWindowObservation(string reason)
    {
        ClearAceUndo();
        if(AceBulkActive)FinishAceBulk("dihentikan ("+reason+")");
        if(!aceWindowOperation.HasValue)return;
        var op=aceWindowOperation.Value;aceWindowOperation=null;
        aceWindowStatus="OBSERVATION_CANCELLED · "+reason;
        if(op.Receipt!=null && !closing && MoodSessionActive)
            chatPanel?.CompleteLocalAvatarPossession(op.Receipt,"Pemantauan dihentikan. Permintaan yang sudah dikirim ke Windows tidak dapat ditarik kembali.");
    }
    private void TickAceWindow()
    {
        TickAceBulk();
        if(aceUndo is { } saved && (Environment.TickCount64>=saved.Expires ||
            !aceEnabled || !aceWindowControlEnabled || !MoodSessionActive || closing ||
            pendingCharacterSwitch!=null || AceMode()!=CapriAvatarCommandMode.Possessed ||
            possessionTarget!=saved.Target.Handle || possessionPid!=saved.Target.Pid ||
            possessionThread!=saved.Target.Thread || acePossessionPending.HasValue || acePossessionAttaching.HasValue))
            aceUndo=null;
        if(!aceWindowOperation.HasValue)return;
        if(!aceEnabled || !aceWindowControlEnabled || !MoodSessionActive || closing || pendingCharacterSwitch!=null)
        {CancelAceWindowObservation("SESSION_OR_PERMISSION");return;}
        var op=aceWindowOperation.Value;
        if(op.MonitorLayout!=null && !CapriAceWindowControlPolicy.SameMonitorLayout(op.MonitorLayout,CompanionWindowSurfaces.AceMonitors()))
        {ClearAceMonitorList();CancelAceWindowObservation("MONITOR_LAYOUT_CHANGED");return;}
        string observed=CompanionWindowSurfaces.AceWindowState(op.Target);
        bool success=op.Action=="focus"?CompanionWindowSurfaces.AceWindowFocused(op.Target):
            op.ExpectedBounds.HasValue
            ? observed=="normal" && CompanionWindowSurfaces.TryAceGeometry(op.Target,out var actual) &&
                CapriAceWindowControlPolicy.GeometryMatches(actual,op.ExpectedBounds.Value) &&
                (op.DestinationDevice==null || Screen.FromHandle(op.Target.Handle).DeviceName==op.DestinationDevice)
            : CapriAceWindowControlPolicy.Satisfied(op.Action,observed);
        if(!success && observed!="changed" && observed!="closed" && Environment.TickCount64<op.Deadline)return;
        aceWindowOperation=null;
        var candidate=aceUndoCandidate;aceUndoCandidate=null;
        if(success && candidate is { } undo && CurrentAceWindow(out var stillCurrent) &&
            CapriAcePossessionPolicy.Same(undo.Target,stillCurrent) &&
            CompanionWindowSurfaces.TryAceGeometry(stillCurrent,out var finalBounds) &&
            CapriAceWindowControlPolicy.GeometryMatches(finalBounds,undo.After) &&
            AceMonitorFor(stillCurrent)==undo.Monitor)
            aceUndo=undo with {After=finalBounds,Expires=Environment.TickCount64+CapriAceWindowControlPolicy.UndoLifetimeMs};
        aceWindowStatus=(success?"VERIFIED":"NOT_VERIFIED")+" · "+op.Action+" · "+observed;
        aceLastResult=aceWindowStatus;
        string reply=success?op.Action switch
        {
            "maximize"=>"Sudah, jendela "+op.Target.App+" sekarang maksimal.",
            "minimize"=>"Sudah, jendela "+op.Target.App+" diminimalkan.",
            "restore"=>"Sudah, ukuran jendela "+op.Target.App+" kembali normal.",
            "close"=>"Jendela "+op.Target.App+" sudah tertutup.",
            "focus"=>"Jendela "+op.Target.App+" sudah aktif.",
            "undo-geometry"=>"Layout sebelumnya sudah dikembalikan.",
            _=>op.MonitorLabel!=null?"Sudah, jendela "+op.Target.App+" berada di "+op.MonitorLabel+".":"Sudah, posisi atau ukuran jendela "+op.Target.App+" sesuai permintaan."
        }:op.Action=="close"?"Jendelanya belum terverifikasi tertutup. Jika ada dialog penyimpanan, selesaikan sendiri, ya.":"Aku belum bisa memastikan perubahan jendela "+op.Target.App+".";
        if(op.Receipt!=null)
        {
            string cue=CapriAceActionVoicePolicy.Window(aceWindowStatus,op.Action);
            reply=AceResultFeedback(cue,success?"Target: "+op.Target.App+(op.MonitorLabel!=null?" · "+op.MonitorLabel:"")+
                (op.Action=="undo-geometry"?" · layout sebelumnya dipulihkan":candidate.HasValue && aceUndo.HasValue?" · undo tersedia 120 detik":"")+".":reply);
            chatPanel?.CompleteLocalAvatarPossession(op.Receipt,reply);
        }
        ShowSurfaceHint(reply);
    }
}
