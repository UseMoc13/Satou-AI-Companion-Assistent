using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private sealed class AceBulkRun
    {
        internal readonly string Action, Receipt;
        internal readonly CapriAceWindow[] Targets;
        internal readonly long Deadline;
        internal readonly List<string> Results=new();
        internal int Index, Verified, Already, Failed;
        internal long StepDeadline=-1;
        internal AceBulkRun(string action,CapriAceWindow[] targets,string receipt,long now)
        { Action=action;Targets=targets;Receipt=receipt;Deadline=now+120000; }
    }
    private AceBulkRun? aceBulkRun;
    private bool aceBulkConfirming,aceBulkConfirmCancelled;
    private bool AceBulkActive=>aceBulkRun!=null || aceBulkConfirming;

    private bool AceBulkSessionSafe()
    {
        var c=AieLocalContext();
        return c.CapriActive && aceEnabled && aceWindowControlEnabled && MoodSessionActive && !closing &&
            pendingCharacterSwitch==null && !c.VoiceBusy && !c.GestureActive && !c.DesktopTaskActive &&
            !c.Dragging && !c.Transitioning && !c.FocusMode && !pcControl.HasSession && !guiMicCaptureActive &&
            !headPatPulse.Active && !patEscape && !CompanionWindowSurfaces.ForegroundIsFullscreen();
    }

    private string StartAceBulkWindow(string action,string source)
    {
        if(action is not ("minimize" or "maximize" or "restore" or "close"))return "Perintah massal tidak valid.";
        if(!aceEnabled || !aceWindowControlEnabled)return "Aktifkan Avatar Control dan Possessed Window Control di Settings terlebih dahulu.";
        if(AceBulkActive || !AceBulkSessionSafe() || AceBusy() || aceWindowOperation.HasValue ||
            acePossessionPending.HasValue || acePossessionAttaching.HasValue || aceBodyPlan!=null)
            return "Aku belum bisa menjalankan kontrol massal saat aktivitas lain berlangsung.";

        var inventory=CompanionWindowSurfaces.AceWindows(out bool complete,includeMinimized:true);
        if(!complete)return "Daftar jendela tidak lengkap; aku tidak akan menjalankan kontrol massal.";
        var eligible=inventory.Where(w=>CompanionWindowSurfaces.AceBulkEligible(w,action) &&
            (action!="restore" || CompanionWindowSurfaces.AceWindowState(w)=="minimized")).ToArray();
        if(eligible.Length==0)return "Tidak ada jendela yang memenuhi syarat untuk perintah ini.";
        string verb=action switch {"minimize"=>"Kecilkan","maximize"=>"Perbesar","restore"=>"Tampilkan kembali",_=>"Tutup"};
        string names=string.Join(", ",eligible.GroupBy(w=>w.App).Select(g=>g.Key+" ("+g.Count()+")"));
        string caution=action=="close" ?
            "\r\n\r\nAplikasi boleh menampilkan dialog penyimpanan. Capri tidak memilih simpan/buang dan akan berhenti jika penutupan tidak terverifikasi. Terminal dan host runtime tidak ditutup." : "";
        // The existing consent was scoped to a possessed HWND, not all HWNDs.
        // Explicitly approve this frozen local snapshot, with No as default.
        aceBulkConfirmCancelled=false;
        aceBulkConfirming=true;
        DialogResult answer;
        try
        {
            answer=MessageBox.Show(this,verb+" "+eligible.Length+" jendela berikut?\r\n"+names+
                "\r\n\r\n"+(inventory.Length-eligible.Length)+" jendela lain dari inventaris tidak termasuk."+caution,
                "Capri · Kontrol semua jendela",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2);
        }
        finally {aceBulkConfirming=false;}
        if(answer!=DialogResult.Yes || aceBulkConfirmCancelled)return "Kontrol massal dibatalkan.";
        if(!AceBulkSessionSafe() || AceBusy() || aceWindowOperation.HasValue ||
            acePossessionPending.HasValue || acePossessionAttaching.HasValue || aceBodyPlan!=null)
            return "Kondisi desktop berubah. Kontrol massal dibatalkan.";
        ClearAceUndo();
        mischief.Cancel(Environment.TickCount64,"bulk-window");
        StopMischiefCue();
        string receipt=verb+" "+eligible.Length+" jendela: aku mulai memprosesnya satu per satu tanpa perpindahan avatar.";
        aceBulkRun=new AceBulkRun(action,eligible,receipt,Environment.TickCount64);
        aceWindowStatus="BULK_PENDING · "+action;
        aceLastResult=aceWindowStatus;
        return receipt;
    }

    private void AceBulkAdvance(AceBulkRun run,string status,bool verified=false,bool already=false)
    {
        var target=run.Targets[run.Index];
        run.Results.Add((run.Index+1)+". "+target.App+" · "+status);
        if(verified)run.Verified++;
        else if(already)run.Already++;
        else run.Failed++;
        run.Index++;
        run.StepDeadline=-1;
    }

    private void FinishAceBulk(string reason)
    {
        if(aceBulkConfirming)aceBulkConfirmCancelled=true;
        var run=aceBulkRun;
        aceBulkRun=null;
        if(run==null)return;
        int remaining=run.Targets.Length-run.Index;
        bool success=run.Failed==0 && remaining==0 && reason=="selesai";
        string summary="Kontrol massal "+reason+": "+run.Verified+" terverifikasi, "+run.Already+
            " sudah sesuai, "+run.Failed+" belum berhasil/terverifikasi, "+remaining+" belum diproses.";
        if(run.StepDeadline>=0 && remaining>0)
            summary+=" Permintaan untuk jendela aktif dalam antrean sudah dikirim dan tidak dapat ditarik kembali.";
        string detail=summary+"\r\n"+string.Join("\r\n",run.Results);
        aceWindowStatus=(success?"BULK_VERIFIED":"BULK_PARTIAL")+" · "+run.Action;
        aceLastResult=aceWindowStatus;
        if(!closing && MoodSessionActive)
        {
            // Finite cached voice says exactly the same first line as chat.
            string reply=AceResultFeedback("avatar-info",detail);
            chatPanel?.CompleteLocalAvatarPossession(run.Receipt,reply);
            ShowSurfaceHint(summary);
        }
    }

    private void TickAceBulk()
    {
        var run=aceBulkRun;
        if(run==null)return;
        long now=Environment.TickCount64;
        if(!AceBulkSessionSafe()){FinishAceBulk("dihentikan karena aktivitas atau izin berubah");return;}
        if(now>=run.Deadline){FinishAceBulk("melewati batas waktu");return;}
        if(run.Index>=run.Targets.Length){FinishAceBulk("selesai");return;}
        var target=run.Targets[run.Index];
        string state=CompanionWindowSurfaces.AceWindowState(target);
        bool satisfied=run.Action=="restore" ? state is ("normal" or "maximized") :
            CapriAceWindowControlPolicy.Satisfied(run.Action,state);
        if(run.StepDeadline>=0)
        {
            if(satisfied){AceBulkAdvance(run,"terverifikasi ("+state+")",verified:true);return;}
            if(state is ("closed" or "changed") || now>=run.StepDeadline)
            {
                AceBulkAdvance(run,"tidak terverifikasi ("+state+")");
                if(run.Action=="close")FinishAceBulk("berhenti; periksa dialog penyimpanan");
            }
            return;
        }
        if(satisfied && state!="closed"){AceBulkAdvance(run,"sudah sesuai ("+state+")",already:true);return;}
        if(state=="closed" || !CompanionWindowSurfaces.AceBulkEligible(target,run.Action) ||
            !CompanionWindowSurfaces.RequestAceBulkWindowAction(target,run.Action))
        {
            AceBulkAdvance(run,"dilewati; target berubah atau Windows menolak");
            if(run.Action=="close")FinishAceBulk("berhenti karena target tidak tersedia");
            return;
        }
        run.StepDeadline=now+CapriAceWindowControlPolicy.TimeoutMs;
    }
}
