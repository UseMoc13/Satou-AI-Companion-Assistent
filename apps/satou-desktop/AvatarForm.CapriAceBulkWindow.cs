using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private sealed class AceBulkRun
    {
        internal readonly string Action, Receipt;
        internal readonly bool Sequential;
        internal readonly CapriAceWindow? ProtectedWindow;
        // Keep the exact previous identity and anchor after an expected minimize/close.
        internal CapriAceWindow? DetachedSource;
        internal Rectangle DetachedAnchor, OriginalAnchor;
        internal bool SelectionStarted, FaceStarted;
        internal IntPtr PriorFocus;
        internal long SelectionDeadline=-1;
        internal readonly CapriAceWindow[] Targets;
        internal readonly long Deadline;
        internal readonly List<string> Results=new();
        internal int Index, Verified, Already, Failed;
        internal long StepDeadline=-1;
        internal AceBulkRun(string action,CapriAceWindow[] targets,string receipt,long now,bool sequential,CapriAceWindow? protectedWindow)
        { Action=action;Targets=targets;Receipt=receipt;Sequential=sequential;ProtectedWindow=protectedWindow;Deadline=now+(sequential?Math.Min(900000L,30000L*targets.Length+30000):120000); }
    }
    private AceBulkRun? aceBulkRun;
    private CapriAceWindow? aceBulkLastExternal;
    private long aceBulkForegroundProbeAt;
    private void ObserveAceBulkForeground(bool force=false)
    {
        if(!MoodSessionActive){aceBulkLastExternal=null;return;}
        long now=Environment.TickCount64;
        if(!force && now<aceBulkForegroundProbeAt)return;
        aceBulkForegroundProbeAt=now+150;
        var hwnd=CompanionWindowSurfaces.ForegroundHandle();
        if(CompanionWindowSurfaces.TryAceWindow(hwnd,out var window))aceBulkLastExternal=window;
        else if(!CompanionWindowSurfaces.AceOwnWindow(hwnd))aceBulkLastExternal=null;
    }
    private CapriAceWindow? CaptureAceBulkProtectedWindow()
    {
        ObserveAceBulkForeground(force:true);
        if(aceBulkLastExternal is not { } saved || !CompanionWindowSurfaces.TryAceWindow(saved.Handle,out var current) ||
            !CapriAcePossessionPolicy.Same(saved,current))return null;
        return current;
    }
    private bool AceBulkDetached=>aceBulkRun is {Sequential:true,DetachedSource:not null};
    // Only an observed, expected loss from our own already-issued operation
    // can suppress the normal loss-to-Face recovery. Keep the face hidden.
    private bool HoldAceBulkDeparture()
    {
        var run=aceBulkRun;
        if(run==null || !run.Sequential || liveFace is not {IsDisposed:false})return false;
        if(run.DetachedSource is { } held)
            return possessionTarget==held.Handle && possessionPid==held.Pid && possessionThread==held.Thread;
        if(run.StepDeadline<0 || run.Index>=run.Targets.Length || run.Action is not ("minimize" or "close"))return false;
        var target=run.Targets[run.Index];
        if(possessionTarget!=target.Handle || possessionPid!=target.Pid || possessionThread!=target.Thread ||
            !CapriAceWindowControlPolicy.Satisfied(run.Action,CompanionWindowSurfaces.AceWindowState(target)) ||
            possessionLastAnchor.IsEmpty || possessionOriginalBounds.IsEmpty)return false;
        run.DetachedSource=target;run.DetachedAnchor=possessionLastAnchor;run.OriginalAnchor=possessionOriginalBounds;
        liveFace.Hide();CloseLiveSubtitle();ClosePossessionBorder();ClosePossessionTravel();
        possessionAmbientNext=possessionAmbientUntil=-1;possessionAmbientKind=possessionPeekStep=0;
        Program.LogDesktopLifecycle("ctr-bulk-detached-handoff-held");
        return true;
    }
    private bool aceBulkConfirming,aceBulkConfirmCancelled;
    private (string Cue,string Id,long Deadline,int Attempts)? aceBulkVoice;
    private long aceBulkVoiceRetryAt=-1;
    private void ClearAceBulkVoice(){aceBulkVoice=null;aceBulkVoiceRetryAt=-1;}
    private void ReceiveAceBulkVoiceOutcome(string id,string outcome)
    {
        if(aceBulkVoice is not { } pending || pending.Id!=id)return;
        Program.LogDesktopLifecycle("ctr-bulk-voice-"+outcome);
        // A rejected request did not start playback; retry once when idle.
        // Never replay an unknown, cancelled or failed playback.
        if(outcome=="rejected" && pending.Attempts<2 && Environment.TickCount64<pending.Deadline)
        {
            aceBulkVoice=(pending.Cue,"",pending.Deadline,pending.Attempts);
            aceBulkVoiceRetryAt=Environment.TickCount64+500;
        }
        else ClearAceBulkVoice();
    }
    private void TickAceBulkVoice()
    {
        if(aceBulkVoice is not { } pending)return;
        long now=Environment.TickCount64;
        if(now>=pending.Deadline || !MoodSessionActive || closing || pendingCharacterSwitch!=null ||
            !CapriAceActionVoicePolicy.AllowsCue(AceResponseMode(),pending.Cue)) {ClearAceBulkVoice();return;}
        if(pending.Id.Length!=0 || now<aceBulkVoiceRetryAt || AceBusy() || !voiceReady || voicePhase!="idle" ||
            aceSpeechAction!=null || aceVoicePending.HasValue || aceLocalFeedback.HasValue)return;
        string id="acevoice-"+Guid.NewGuid().ToString("N");
        if(SpeakAceAction(pending.Cue,id))
        {
            aceBulkVoice=(pending.Cue,id,pending.Deadline,pending.Attempts+1);
            Program.LogDesktopLifecycle("ctr-bulk-voice-requested");
        }
        else aceBulkVoiceRetryAt=now+500;
    }
    private bool AceBulkActive=>aceBulkRun!=null || aceBulkConfirming;
    private string? AceBulkModePath()
    {
        var root=FindProjectRoot();
        return string.IsNullOrWhiteSpace(root)?null:System.IO.Path.Combine(root,"workspace","avatar","capri-bulk-mode-v1.txt");
    }
    private string AceBulkMode()
    {
        try {string? path=AceBulkModePath();return path!=null && CapriHeadPatPreferences.SafePath(path) && System.IO.File.Exists(path) &&
            new System.IO.FileInfo(path).Length==10 && System.IO.File.ReadAllText(path)=="sequential" ? "sequential":"direct";}
        catch(Exception ex) when(ex is System.IO.IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException or System.Security.SecurityException){return "direct";}
    }
    private string AceBulkSettings(string command)
    {
        if(command=="ace-bulk-mode-status")return AceBulkMode();
        string mode=command["ace-bulk-mode:".Length..];
        if(mode is not ("direct" or "sequential") || AceBulkActive || !MoodSessionActive || closing)return "INVALID_OR_BUSY";
        string? path=AceBulkModePath();
        return path!=null && CapriHeadPatPreferences.SaveText(path,mode)?mode:"SAVE_FAILED";
    }

    private bool AceBulkSessionSafe()
    {
        var c=AieLocalContext();
        return c.CapriActive && aceEnabled && aceWindowControlEnabled && MoodSessionActive && !closing &&
            pendingCharacterSwitch==null && !c.VoiceBusy && !c.GestureActive && !c.DesktopTaskActive &&
            !c.Dragging && !c.Transitioning && !c.FocusMode && !pcControl.HasSession && !guiMicCaptureActive &&
            !headPatPulse.Active && !patEscape && !CompanionWindowSurfaces.ForegroundIsFullscreen();
    }

    private string StartAceBulkWindow(string action,string source,bool exceptActive=false)
    {
        if(action is not ("minimize" or "maximize" or "restore" or "close"))return "Perintah massal tidak valid.";
        if(!aceEnabled || !aceWindowControlEnabled)return "Aktifkan Avatar Control dan Possessed Window Control di Settings terlebih dahulu.";
        if(AceBulkActive || !AceBulkSessionSafe() || AceBusy() || aceWindowOperation.HasValue ||
            acePossessionPending.HasValue || acePossessionAttaching.HasValue || aceBodyPlan!=null)
            return "Aku belum bisa menjalankan kontrol massal saat aktivitas lain berlangsung.";

        bool sequential=AceBulkMode()=="sequential";
        CapriAceWindow? protectedWindow=exceptActive?CaptureAceBulkProtectedWindow():null;
        if(exceptActive && !protectedWindow.HasValue)
            return "Aku belum bisa memastikan jendela aktif yang harus dilindungi. Fokuskan aplikasi biasa lalu ulangi perintah.";
        var inventory=CompanionWindowSurfaces.AceWindows(out bool complete,includeMinimized:true);
        if(!complete)return "Daftar jendela tidak lengkap; aku tidak akan menjalankan kontrol massal.";
        var eligible=inventory.Where(w=>(!protectedWindow.HasValue || w.Handle!=protectedWindow.Value.Handle) &&
            CompanionWindowSurfaces.AceBulkEligible(w,action) &&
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
                (protectedWindow.HasValue?"\r\nDikecualikan: "+protectedWindow.Value.App+" · HWND 0x"+protectedWindow.Value.Handle.ToInt64().ToString("X")+" (tetap sepanjang batch).":"")+
                "\r\nMode: "+(sequential?"Sequential Possession (restore/fokus jika perlu, lalu rasuki target)":"Direct")+
                "\r\n\r\n"+(inventory.Length-eligible.Length)+" jendela lain dari inventaris tidak termasuk."+caution,
                "Capri · Kontrol semua jendela",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2);
        }
        finally {aceBulkConfirming=false;}
        if(answer!=DialogResult.Yes || aceBulkConfirmCancelled)return "Kontrol massal dibatalkan.";
        if(protectedWindow is { } protectedTarget && (!CompanionWindowSurfaces.TryAceWindow(protectedTarget.Handle,out var protectedNow) ||
            !CapriAcePossessionPolicy.Same(protectedTarget,protectedNow)))return "Jendela yang dilindungi berubah. Kontrol massal dibatalkan.";
        // The exclusion is immutable; do not recapture after the confirmation or a focus change.
        if(!AceBulkSessionSafe() || AceBusy() || aceWindowOperation.HasValue ||
            acePossessionPending.HasValue || acePossessionAttaching.HasValue || aceBodyPlan!=null)
            return "Kondisi desktop berubah. Kontrol massal dibatalkan.";
        ClearAceBulkVoice();
        ClearAceUndo();
        mischief.Cancel(Environment.TickCount64,"bulk-window");
        StopMischiefCue();
        string receipt=verb+" "+eligible.Length+" jendela: "+(sequential?"aku akan merasuki target satu per satu.":"aku mulai memprosesnya tanpa perpindahan avatar.");
        if(protectedWindow.HasValue)receipt+=" Jendela aktif "+protectedWindow.Value.App+" dikecualikan.";
        aceBulkRun=new AceBulkRun(action,eligible,receipt,Environment.TickCount64,sequential,protectedWindow){FaceStarted=exclusiveFace};
        aceWindowStatus="BULK_PENDING · "+action;
        aceLastResult=aceWindowStatus;
        return receipt;
    }

    private void AceBulkAdvance(AceBulkRun run,string status,bool verified=false,bool already=false)
    {
        var target=run.Targets[run.Index];
        run.Results.Add((run.Index+1)+". "+target.App+" · "+status);
        if(run.Sequential && verified && run.Action is ("restore" or "maximize"))run.PriorFocus=target.Handle;
        else if(run.SelectionStarted || run.StepDeadline>=0)run.PriorFocus=IntPtr.Zero;
        if(verified)run.Verified++;
        else if(already)run.Already++;
        else run.Failed++;
        run.Index++;
        run.StepDeadline=-1;
        run.SelectionStarted=false;run.SelectionDeadline=-1;
    }

    private void FinishAceBulk(string reason)
    {
        if(aceBulkConfirming)aceBulkConfirmCancelled=true;
        var run=aceBulkRun;
        aceBulkRun=null;
        if(run==null)return;
        if(run.Sequential)
        {
            if(acePossessionPending.HasValue || acePossessionAttaching.HasValue)AbortAcePossession("BULK_FINISHED");
            if(exclusiveFace && !closing && MoodSessionActive && possessionTarget!=IntPtr.Zero)
            {
                // Detached loss never returns to Face mid-batch. At the end,
                // recover exactly once from the last validated source anchor.
                if(run.DetachedSource.HasValue)ReleasePossessionToFace("manual");
                else if(reason=="selesai")ReleasePossession();
            }
        }
        int remaining=run.Targets.Length-run.Index;
        bool success=run.Failed==0 && remaining==0 && reason=="selesai";
        string summary="Kontrol massal "+reason+": "+run.Verified+" terverifikasi, "+run.Already+
            " sudah sesuai, "+run.Failed+" belum berhasil/terverifikasi, "+remaining+" belum diproses.";
        if(run.Sequential && run.SelectionStarted && run.StepDeadline<0 && remaining>0)
            summary+=" Target aktif mungkin sudah dipulihkan/difokuskan saat menyiapkan possession; tidak ada rollback otomatis.";
        if(run.ProtectedWindow is { } protectedTarget)summary+=" Jendela aktif "+protectedTarget.App+" dikecualikan.";
        if(run.StepDeadline>=0 && remaining>0)
            summary+=" Permintaan untuk jendela aktif dalam antrean sudah dikirim dan tidak dapat ditarik kembali.";
        string detail=summary+"\r\n"+string.Join("\r\n",run.Results);
        aceWindowStatus=(success?"BULK_VERIFIED":"BULK_PARTIAL")+" · "+run.Action;
        aceLastResult=aceWindowStatus;
        if(!closing && MoodSessionActive)
        {
            // Queue the matching cached result instead of dropping it during a transition.
            string cue=success?"bulk-complete":"bulk-partial";
            var feedback=CapriAceActionVoicePolicy.Result(cue,detail);
            string reply=feedback.Text;
            if(CapriAceActionVoicePolicy.AllowsCue(AceResponseMode(),cue))
                aceBulkVoice=(cue,"",Environment.TickCount64+125000,0);
            chatPanel?.CompleteLocalAvatarPossession(run.Receipt,reply);
            ShowSurfaceHint(summary);
        }
    }

    // Reuse the existing exact-target possession activation and transfer state machine.
    // No name re-resolution and no OS mutation until attachment is observed.
    private bool PrepareAceBulkPossession(AceBulkRun run,CapriAceWindow target,long now)
    {
        if(run.SelectionStarted)
        {
            if(now>=run.SelectionDeadline){FinishAceBulk("berhenti; possession timeout");return false;}
            if(acePossessionPending.HasValue || acePossessionAttaching.HasValue)return false;
            if(CurrentAceWindow(out var attached) && CapriAcePossessionPolicy.Same(target,attached) &&
                CompanionWindowSurfaces.AceWindowFocused(attached) && !possessionEntering && possessionFxStarted<0 &&
                possessionTravel==null && liveFace is {Visible:true,IsDisposed:false})return true;
            FinishAceBulk("berhenti; possession tidak terverifikasi");return false;
        }
        if(exclusiveFace && (modeReturning || !modeBodyCleared || possessionEntering || possessionFxStarted>=0 ||
            possessionReleaseAt>=0 || possessionTravel!=null || possessionFallback || now-modeStartedAt<modeOptions.TotalMs))return false;
        if(!CompanionWindowSurfaces.AceBulkEligible(target,run.Action) ||
            !CompanionWindowSurfaces.TryAceSelectionWindow(target.Handle,out var current) || !CapriAcePossessionPolicy.Same(target,current))
        {FinishAceBulk("berhenti; target berubah");return false;}
        CapriAceWindow? from=null;
        if(run.DetachedSource is { } detached)from=detached;
        else if(possessionTarget!=IntPtr.Zero)
        {
            if(!CurrentAceWindow(out var existing)){FinishAceBulk("berhenti; sumber possession berubah");return false;}
            if(CapriAcePossessionPolicy.Same(existing,current) && CompanionWindowSurfaces.AceWindowFocused(existing))return true;
            from=existing;
        }
        if(!exclusiveFace)
        {
            if(run.FaceStarted){FinishAceBulk("berhenti; mode Face terputus");return false;}
            ShowLiveFace(CapriFacePreferences.Load(FindProjectRoot()).Payload);
            if(!exclusiveFace){FinishAceBulk("berhenti; transformasi Face gagal");return false;}
            run.FaceStarted=true;
        }
        ResetAceActivation();aceTransferSource=from;acePossessionPending=current;
        acePossessionDeadline=now+CapriAcePossessionPolicy.SelectionTimeoutMs;
        acePossessionStatus="BULK_PENDING · "+current.App;acePriorityUntil=acePossessionDeadline;
        run.SelectionStarted=true;run.SelectionDeadline=now+30000;
        return false;
    }

    private void TickAceBulk()
    {
        var run=aceBulkRun;
        if(run==null){if(!aceBulkConfirming)ObserveAceBulkForeground();TickAceBulkVoice();return;}
        long now=Environment.TickCount64;
        if(!AceBulkSessionSafe()){FinishAceBulk("dihentikan karena aktivitas atau izin berubah");return;}
        if(now>=run.Deadline){FinishAceBulk("melewati batas waktu");return;}
        if(run.Sequential && run.FaceStarted && !exclusiveFace){FinishAceBulk("berhenti; mode Face terputus");return;}
        if(run.Index>=run.Targets.Length){FinishAceBulk("selesai");return;}
        var target=run.Targets[run.Index];
        if(run.ProtectedWindow is { } protectedTarget && target.Handle==protectedTarget.Handle)
        {FinishAceBulk("berhenti; target dilindungi");return;}
        if(run.Sequential && !run.SelectionStarted && run.StepDeadline<0 && run.PriorFocus!=IntPtr.Zero &&
            CompanionWindowSurfaces.ForegroundHandle()!=run.PriorFocus)
        {FinishAceBulk("berhenti; fokus berpindah");return;}
        string state=CompanionWindowSurfaces.AceWindowState(target);
        bool satisfied=run.Action=="restore" ? state is ("normal" or "maximized") :
            CapriAceWindowControlPolicy.Satisfied(run.Action,state);
        if(run.StepDeadline>=0)
        {
            if(satisfied)
            {
                if(run.Sequential && run.Action is ("minimize" or "close"))HoldAceBulkDeparture();
                AceBulkAdvance(run,"terverifikasi ("+state+")",verified:true);return;
            }
            if(state is ("closed" or "changed") || now>=run.StepDeadline)
            {
                AceBulkAdvance(run,"tidak terverifikasi ("+state+")");
                if(run.Action=="close")FinishAceBulk("berhenti; periksa dialog penyimpanan");
            }
            return;
        }
        if(satisfied && state!="closed" && !run.SelectionStarted){AceBulkAdvance(run,"sudah sesuai ("+state+")",already:true);return;}
        if(run.Sequential)
        {
            if(!PrepareAceBulkPossession(run,target,now))return;
            if(aceBulkRun!=run)return;
            state=CompanionWindowSurfaces.AceWindowState(target);
            if(run.Action=="restore" && state is ("normal" or "maximized"))
            {AceBulkAdvance(run,"terverifikasi ("+state+")",verified:true);return;}
        }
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
