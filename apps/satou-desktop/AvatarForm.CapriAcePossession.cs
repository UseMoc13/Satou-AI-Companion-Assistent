using System;
using System.Linq;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private CapriAceWindow[] aceWindowList=Array.Empty<CapriAceWindow>();
    private long aceWindowListAt=-1,acePossessionDeadline=-1;
    private CapriAceWindow? acePossessionPending,acePossessionAttaching;
    private CapriAceWindow? aceTransferSource,acePreviousWindow;
    // Explicit session opt-in, never persisted or enabled by model output.
    private bool aceAutoFollow;
    private CapriAceWindow? aceFollowCandidate;
    private long aceFollowSince=-1,aceFollowNext=-1,aceFollowPoll=-1;
    private bool aceFollowOwned;
    private bool aceRestoreRequested,aceFocusRequested;
    private long aceActivationDeadline=-1;
    private IntPtr aceActivationOrigin;
    private void ResetAceActivation()
    {aceRestoreRequested=aceFocusRequested=false;aceActivationDeadline=-1;aceActivationOrigin=IntPtr.Zero;}
    private string AceActivationStep(CapriAceWindow target,long now)
    {
        string state=CompanionWindowSurfaces.AceWindowState(target);
        var foreground=CompanionWindowSurfaces.ForegroundHandle();
        if(aceActivationDeadline>=0)
        {
            if(now>=aceActivationDeadline)return "ACTIVATION_TIMEOUT";
            if(!CapriAcePossessionPolicy.ActivationContextStable(aceActivationOrigin,target.Handle,foreground))
                return "ACTIVATION_CONTEXT_CHANGED";
        }
        string step=CapriAcePossessionPolicy.ActivationStep(state,foreground==target.Handle,
            aceWindowControlEnabled,aceRestoreRequested,aceFocusRequested);
        if(step=="permission")return "ACTIVATION_PERMISSION";
        if(step=="invalid")return "TARGET_CHANGED";
        if(step=="ready")return "READY";
        if(step=="wait")return "WAIT";
        if(aceActivationDeadline<0)
        {aceActivationDeadline=now+CapriAcePossessionPolicy.ActivationTimeoutMs;aceActivationOrigin=foreground;}
        if(step=="restore")
        {
            aceRestoreRequested=true;
            acePossessionStatus="RESTORING · "+target.App;
            return CompanionWindowSurfaces.RequestAceSelectionRestore(target)?"WAIT":"RESTORE_FAILED";
        }
        aceFocusRequested=true;
        acePossessionStatus="FOCUSING · "+target.App;
        // Windows may deny foreground activation. Observe instead of
        // retrying or using input-injection or topmost workarounds.
        CompanionWindowSurfaces.RequestAceFocus(target);
        return "WAIT";
    }
    private void ResetAceFollowCandidate(){aceFollowCandidate=null;aceFollowSince=-1;}
    private string AceLivingSettings(string command)
    {
        if(command=="ace-living-status")return $"Reaksi: {(aceWindowReactions?"ON":"OFF")} (tersimpan) · Ikuti foreground: {(aceAutoFollow?"ON":"OFF")} (sesi)\r\n"+acePossessionStatus;
        if(!MoodSessionActive || closing || pendingCharacterSwitch!=null)return "CAPRI_INACTIVE";
        if(command is "ace-living-reactions-on" or "ace-living-reactions-off")
        {
            if(!SaveAceVisualPreferences(CurrentAceVisualPreferences() with {Reactions=command=="ace-living-reactions-on"}))
                return "SAVE_FAILED · pengaturan tidak berubah.";
        }
        else if(command=="ace-living-follow-on")
        {
            if(!aceEnabled)return "Avatar Control belum aktif.";
            aceAutoFollow=true;ResetAceFollowCandidate();aceFollowNext=Environment.TickCount64;
        }
        else if(command=="ace-living-follow-off")
        {
            aceAutoFollow=false;ResetAceFollowCandidate();
            if(aceFollowOwned && acePossessionPending.HasValue)CancelAcePossession("AUTO_DISABLED");
            else if(aceFollowOwned && acePossessionAttaching.HasValue)AbortAcePossession("AUTO_DISABLED");
        }
        else return "INVALID";
        return AceLivingSettings("ace-living-status");
    }
    private void TickAceAutoFollow(long now)
    {
        if(!aceAutoFollow)return;
        if(now<aceFollowPoll)return;
        aceFollowPoll=now+250;
        bool safe=aceEnabled && MoodSessionActive && !closing && pendingCharacterSwitch==null &&
            AceMode()==CapriAvatarCommandMode.Possessed && !AceBusy() && CanShowLiveFace() &&
            aceSpeechAction==null && !aceVoicePending.HasValue && !aceLocalFeedback.HasValue &&
            !aceWindowOperation.HasValue && !aceChoiceOpen && aceBodyPlan==null &&
            settingsPanel is not {Visible:true} && chatPanel is not {Visible:true} &&
            capriComposer is not {Visible:true} && capriAnswerBox is not {Visible:true} &&
            motionMode!="static" && now>=acePriorityUntil;
        if(!safe || now<aceFollowNext || !CurrentAceWindow(out var source))
        {ResetAceFollowCandidate();return;}
        var hwnd=CompanionWindowSurfaces.ForegroundHandle();
        if(hwnd==source.Handle || !CompanionWindowSurfaces.TryAceWindow(hwnd,out var candidate) ||
            !PossessionBounds(candidate.Bounds,out var destination) ||
            CompanionWindowSurfaces.RestOcclusionRects(hwnd,destination).Length!=0)
        {ResetAceFollowCandidate();return;}
        if(aceFollowCandidate is not { } previous || !CapriAcePossessionPolicy.Same(previous,candidate) ||
            previous.Bounds!=candidate.Bounds)
        {aceFollowCandidate=candidate;aceFollowSince=now;return;}
        if(!CapriAcePossessionPolicy.FollowReady(aceAutoFollow,safe,true,now,aceFollowSince,aceFollowNext))return;
        ResetAceFollowCandidate();aceFollowNext=now+CapriAcePossessionPolicy.FollowCooldownMs;
        ClearAceFace("AUTO_POSSESSION");mischief.Cancel(now,"ace-auto-follow");StopMischiefCue();
        aceFollowOwned=true;aceTransferSource=source;acePossessionPending=candidate;
        acePossessionDeadline=now+CapriAcePossessionPolicy.SelectionTimeoutMs;acePriorityUntil=acePossessionDeadline;
        acePossessionStatus="AUTO_TRANSFER_PENDING · "+candidate.App;
        Program.LogDesktopLifecycle("ace-living-auto-transfer-pending");
    }
    private string acePossessionStatus="IDLE";
    private bool aceChoiceOpen;
    private string? acePossessionReceipt;
    private int acePossessionReplyVariant;
    private bool AceConversation(string source)=>source is "chat" or "voice";
    private string AceResultFeedback(string cue,string detail)
    {
        var feedback=CapriAceActionVoicePolicy.Result(cue,detail);
        SpeakAceAction(feedback.Cue);
        return feedback.Text;
    }
    private string FormatAceWindows(CapriAceWindow[] list)=>string.Join("\r\n",list.Select((w,i)=>$"{i+1}. {w.App} · {CapriAcePossessionPolicy.SelectionLabel(w)}"));
    private void CompleteAcePossessionReceipt(string result)
    {
        string? prior=acePossessionReceipt;acePossessionReceipt=null;
        if(prior!=null) chatPanel?.CompleteLocalAvatarPossession(prior,result);
        ShowSurfaceHint(result);
    }
    private string AceWindowList(string source)
    {
        aceWindowList=CompanionWindowSurfaces.AceWindows(out bool complete,includeMinimized:true);
        aceWindowListAt=Environment.TickCount64;
        aceChoiceOpen=AceConversation(source) && aceWindowList.Length>0;
        if(aceWindowList.Length==0)
        {
            string detail=complete?"Aku tidak menemukan jendela yang bisa kurasuki.":"Pencarian jendela belum lengkap. Coba lagi atau pilih foreground.";
            return AceConversation(source)?AceResultFeedback(complete?"missing":"unverified",detail):detail;
        }
        if(AceConversation(source))return AceResultFeedback("choose","Ini jendela yang bisa kupilih"+(complete?".": " (daftar belum lengkap).")+"\r\n"+FormatAceWindows(aceWindowList)+"\r\nPilih nomornya saja, ya. Daftar berlaku 60 detik.");
        return (complete?"TARGET LIST":"TARGET LIST · terbatas")+" (60 detik)\r\n"+
            FormatAceWindows(aceWindowList)+
            "\r\nPilih: Capri, rasuki nomor 1.";
    }
    private void CancelAcePossession(string reason)
    {
        bool owned=acePossessionPending.HasValue || acePossessionAttaching.HasValue;
        aceChoiceOpen=false;
        if(owned)
        {
            acePossessionStatus="CANCELLED · "+reason;
            if(aceBulkRun is {Sequential:true,SelectionStarted:true} run)
            {
                run.SelectionFailure=reason;
                Program.LogDesktopLifecycle("ctr-bulk-possession-failure-"+reason);
            }
        }
        if(acePossessionPending.HasValue || acePossessionAttaching.HasValue) acePriorityUntil=-1;
        acePossessionPending=acePossessionAttaching=aceTransferSource=null;acePossessionDeadline=-1;
        aceFollowOwned=false;ResetAceFollowCandidate();ResetAceActivation();
        if(reason is "SESSION_INACTIVE" or "SESSION_CHANGED" or "SURFACE_STOP" or "CONTROL_OFF" or "USER_STOP")
        {
            aceAutoFollow=false;
            if(reason!="USER_STOP")acePreviousWindow=null;
        }
        if(owned && acePossessionReceipt!=null && !closing && MoodSessionActive)
        {
            string detail=reason switch {
                "USER_STOP"=>"Pemilihan jendela dibatalkan.",
                "TARGET_LOST" or "TARGET_CHANGED"=>"Target berubah; pemilihan dibatalkan.",
                "ACTIVATION_PERMISSION"=>"Izin Possessed Window Control diperlukan untuk restore atau fokus. Aktifkan di Settings > Avatar Control.",
                "ACTIVATION_TIMEOUT"=>"Windows belum memfokuskan target atau target masih tertutup. Tampilkan target secara manual, lalu coba lagi.",
                "ACTIVATION_CONTEXT_CHANGED"=>"Fokus berpindah ke aplikasi lain; permintaan possession dibatalkan.",
                "RESTORE_FAILED"=>"Windows belum menerima permintaan restore. Tampilkan jendelanya secara manual, lalu coba lagi.",
                _=>"Aku belum bisa menyelesaikan possession tadi, jadi aku hentikan permintaannya."};
            string cue=reason=="USER_STOP"?"cancelled":reason is "TARGET_LOST" or "TARGET_CHANGED"?"changed":"unverified";
            if(reason is not ("SESSION_CHANGED" or "SESSION_INACTIVE" or "SURFACE_STOP"))
                detail=AceResultFeedback(cue,detail);
            CompleteAcePossessionReceipt(detail);
        }
        else acePossessionReceipt=null;
    }
    private void AbortAcePossession(string reason)
    {
        var owned=acePossessionAttaching;
        bool transferring=aceTransferSource.HasValue;
        CancelAcePossession(reason);
        if(owned.HasValue && possessionTarget==owned.Value.Handle &&
            possessionPid==owned.Value.Pid && possessionThread==owned.Value.Thread &&
            (possessionEntering || transferring) && liveFace is {IsDisposed:false})
            ReleasePossessionToFace("entry-cancelled");
    }
    private string ExecuteAcePossession(string wire,string source)
    {
        string Finish(string result){aceLastResult=wire+" · "+source+" · "+result;return AceConversation(source)?AceResultFeedback(CapriAceActionVoicePolicy.Possession(result),CapriAceNaturalPolicy.Reply(result,wire)):result;}
        if(!CapriAcePossessionPolicy.TryWire(wire))return Finish("INVALID");
        if(!MoodSessionActive || closing || pendingCharacterSwitch!=null)return Finish("BLOCKED · CAPRI_INACTIVE");
        if(!aceEnabled)return Finish("BLOCKED · CONTROL_OFF");
        if(wire=="possess-list")return AceWindowList(source);
        if(wire=="possess-active")
        {
            string result=ExecuteAvatarCommand("possess",source);
            if(!AceConversation(source))return result;
            return AceResultFeedback(result.StartsWith("PENDING",StringComparison.Ordinal)?"foreground":CapriAceActionVoicePolicy.Possession(result),CapriAceNaturalPolicy.Reply(result,"possess-active"));
        }
        if(acePossessionPending.HasValue || acePossessionAttaching.HasValue)return Finish("BLOCKED · SELECTION_ACTIVE");
        var mode=AceMode();
        bool transfer=mode==CapriAvatarCommandMode.Possessed;
        CapriAceWindow? from=null;
        if(transfer)
        {
            if(!CurrentAceWindow(out var existing))return Finish("BLOCKED · TARGET_CHANGED");
            from=existing;
        }
        if(mode is not (CapriAvatarCommandMode.Body or CapriAvatarCommandMode.Face or CapriAvatarCommandMode.Possessed) ||
            AceBusy() || aceBodyPlan!=null || aceWindowOperation.HasValue)
            return Finish("BLOCKED · MODE_OR_ACTIVITY");
        CapriAceWindow candidate;
        if(wire=="possess-previous")
        {
            if(!transfer || !acePreviousWindow.HasValue)
            {return AceConversation(source)?AceResultFeedback("unverified","Belum ada jendela sebelumnya yang bisa kutuju."):"Belum ada jendela sebelumnya yang bisa kutuju.";}
            candidate=acePreviousWindow.Value;
        }
        else if(wire.StartsWith("possess-index:",StringComparison.Ordinal))
        {
            int index=int.Parse(wire[14..])-1;
            if(!CapriAcePossessionPolicy.ListFresh(Environment.TickCount64,aceWindowListAt) || index>=aceWindowList.Length)
                return Finish("BLOCKED · daftar kedaluwarsa/tidak valid. Minta daftar jendela lagi.");
            candidate=aceWindowList[index];aceChoiceOpen=false;
        }
        else
        {
            var list=CompanionWindowSurfaces.AceWindows(out bool complete,includeMinimized:true);
            var matches=CapriAcePossessionPolicy.Matches(list,wire[12..]);
            aceChoiceOpen=false;aceWindowList=Array.Empty<CapriAceWindow>();aceWindowListAt=-1;
            string resolution=CapriAcePossessionPolicy.Resolution(complete,matches.Length);
            if(resolution!="UNIQUE")
            {
                // Only the requested app appears in a named selection.
                // Never guess from a partial enumeration, even for one match.
                aceWindowList=matches.Select(i=>list[i]).ToArray();aceWindowListAt=Environment.TickCount64;
                aceChoiceOpen=AceConversation(source) && aceWindowList.Length>0;
                if(matches.Length==0)
                {
                    aceLastResult=complete?"NOT_FOUND":"ENUMERATION_INCOMPLETE";
                    string detail=complete?"Aku belum menemukan jendela "+wire[12..]+". Buka aplikasinya dulu, ya.":"Pencarianku belum lengkap dan belum menemukan target itu. Coba lagi atau pilih jendela secara manual.";
                    return AceConversation(source)?AceResultFeedback(complete?"missing":"unverified",detail):detail;
                }
                aceLastResult=complete?"AMBIGUOUS":"ENUMERATION_INCOMPLETE";
                string intro=matches.Length==1?"Aku menemukan satu jendela "+wire[12..]+", tapi pencarian belum lengkap. Pastikan ini targetnya.":
                    "Ada "+matches.Length+" jendela "+wire[12..]+". Yang mana yang ingin kurasuki?";
                if(!complete && matches.Length>1)intro+=" Daftar ini belum lengkap.";
                string detailList=intro+"\r\n"+FormatAceWindows(aceWindowList)+"\r\nBalas nomornya saja (berlaku 60 detik).";
                return AceConversation(source)?AceResultFeedback("choose",detailList):detailList;
            }
            candidate=list[matches[0]];
        }
        if(!CompanionWindowSurfaces.TryAceSelectionWindow(candidate.Handle,out var current) || !CapriAcePossessionPolicy.Same(candidate,current))
            return Finish("BLOCKED · TARGET_CHANGED");
        bool focused=CompanionWindowSurfaces.AceWindowFocused(current);
        if(!focused && !aceWindowControlEnabled)
        {
            aceLastResult="BLOCKED · ACTIVATION_PERMISSION";
            string detail="Aktifkan Possessed Window Control di Settings > Avatar Control untuk restore dan fokus target, atau fokuskan jendelanya secara manual.";
            return AceConversation(source)?AceResultFeedback("unverified",detail):detail;
        }
        if(focused && from.HasValue && CapriAcePossessionPolicy.Same(from.Value,current))
        {
            aceLastResult=wire+" · "+source+" · ALREADY · "+current.App;
            string detail="Target: "+current.App+".";
            return AceConversation(source)?AceResultFeedback("already-attached",detail):"ALREADY · "+current.App;
        }
        ClearAceFace("POSSESSION_SELECTION");mischief.Cancel(Environment.TickCount64,"ace-possession");StopMischiefCue();
        if(mode==CapriAvatarCommandMode.Body)
        {
            ShowLiveFace(CapriFacePreferences.Load(FindProjectRoot()).Payload);
            if(!exclusiveFace)return Finish("NOT_STARTED · transformasi Face gagal.");
        }
        ResetAceActivation();
        aceTransferSource=from;
        acePossessionPending=current;acePossessionDeadline=Environment.TickCount64+CapriAcePossessionPolicy.SelectionTimeoutMs;
        acePossessionStatus=(transfer?"TRANSFER_PENDING":"PENDING")+" · "+current.App+" · siapkan fokus target.";
        acePriorityUntil=acePossessionDeadline;
        aceLastResult=acePossessionStatus;
        if(!AceConversation(source))return acePossessionStatus;
        string reply=(transfer?"Oke, aku coba pindah ke ":(acePossessionReplyVariant++%2==0?"Oke, aku coba masuk ke ":"Baik, aku akan merasuki "))+current.App+". Aku siapkan jendelanya dulu.";
        acePossessionReceipt=reply;
        return reply;
    }
    private void TickAcePossession()
    {
        long now=Environment.TickCount64;
        if(!acePossessionPending.HasValue && !acePossessionAttaching.HasValue)
        {TickAceAutoFollow(now);return;}
        if(!aceEnabled || !MoodSessionActive || closing || pendingCharacterSwitch!=null || now>=acePossessionDeadline)
        {AbortAcePossession("SESSION_OR_TIMEOUT");return;}
        if(acePossessionAttaching is { } attached)
        {
            if(aceFollowOwned)
            {
                var activity=AieLocalContext();
                if(!aceAutoFollow || activity.VoiceBusy || activity.GestureActive || activity.DesktopTaskActive ||
                    activity.Dragging || activity.FocusMode || CompanionWindowSurfaces.ForegroundIsFullscreen() ||
                    CompanionWindowSurfaces.ForegroundHandle()!=attached.Handle)
                {AbortAcePossession("AUTO_CONTEXT_CHANGED");return;}
            }
            if(possessionTarget!=attached.Handle || possessionPid!=attached.Pid || possessionThread!=attached.Thread)
            {CancelAcePossession("TARGET_LOST");return;}
            if(!possessionEntering && possessionFxStarted<0 && possessionTravel==null && liveFace is {Visible:true,IsDisposed:false})
            {
                bool transferred=aceTransferSource.HasValue;
                if(transferred)acePreviousWindow=aceTransferSource;
                var echoSource=aceTransferSource;
                aceTransferSource=null;
                acePossessionStatus=(transferred?"TRANSFERRED":"ATTACHED")+" · "+attached.App;aceLastResult=acePossessionStatus;
                acePossessionAttaching=null;acePossessionDeadline=-1;acePriorityUntil=now+1000;ResetAceActivation();
                bool automatic=aceFollowOwned;aceFollowOwned=false;
                if(automatic)
                {
                    aceFollowNext=now+CapriAcePossessionPolicy.FollowCooldownMs;
                    Program.LogDesktopLifecycle("ace-living-auto-transfer-complete");
                }
                bool hadReceipt=acePossessionReceipt!=null;
                string detail=(transferred?"Target perpindahan: ":"Target possession: ")+attached.App+
                    (CompanionWindowSurfaces.AceWindowFocused(attached)?". Fokus aktif.":". Fokus sudah berubah.");
                if(automatic){acePossessionReceipt=null;ShowSurfaceHint("Capri mengikuti jendela "+attached.App+".");}
                else if(!AceBulkActive)
                {
                    CompleteAcePossessionReceipt(hadReceipt?AceResultFeedback("attached",detail):detail);
                    if(echoSource.HasValue)QueueAceVisualEcho(echoSource.Value,attached,now);
                }
                else
                {
                    // The batch owns feedback and animation. Intermediate hints/echoes
                    // may overlap the next restored target and are not separate replies.
                    acePossessionReceipt=null;
                    Program.LogDesktopLifecycle("ctr-bulk-possession-settled");
                }
            }
            return;
        }
        var context=AieLocalContext();
        if(context.VoiceBusy || context.GestureActive || context.DesktopTaskActive || context.Dragging || context.FocusMode ||
            headPatPulse.Active || patEscape || modeReturning || !exclusiveFace || liveFace==null ||
            CompanionWindowSurfaces.ForegroundIsFullscreen())
        {CancelAcePossession("ACTIVITY_CHANGED");return;}
        var target=acePossessionPending!.Value;
        if(aceFollowOwned && (!aceAutoFollow || CompanionWindowSurfaces.ForegroundHandle()!=target.Handle ||
            settingsPanel is {Visible:true} || chatPanel is {Visible:true} || capriComposer is {Visible:true} ||
            capriAnswerBox is {Visible:true}))
        {CancelAcePossession("AUTO_CONTEXT_CHANGED");return;}
        if(!CompanionWindowSurfaces.TryAceSelectionWindow(target.Handle,out var current) || !CapriAcePossessionPolicy.Same(target,current))
        {CancelAcePossession("TARGET_CHANGED");return;}
        if(aceFollowOwned && current.Bounds!=target.Bounds)
        {CancelAcePossession("AUTO_TARGET_MOVED");return;}
        if(!modeBodyCleared || now-modeStartedAt<modeOptions.TotalMs)return;
        bool transferring=aceTransferSource.HasValue;
        bool detached=transferring && aceBulkRun?.DetachedSource is { } held && CapriAcePossessionPolicy.Same(aceTransferSource!.Value,held) &&
            possessionTarget==held.Handle && possessionPid==held.Pid && possessionThread==held.Thread;
        if(transferring)
        {
            if(!detached && (!CurrentAceWindow(out var source) || !CapriAcePossessionPolicy.Same(aceTransferSource!.Value,source)))
            {CancelAcePossession("TARGET_CHANGED");return;}
        }
        else if(possessionTarget!=IntPtr.Zero)
        {CancelAcePossession("OTHER_POSSESSION");return;}
        if(possessionSelectAt>=0 || possessionReleaseAt>=0 || possessionFxStarted>=0 || possessionTravel!=null || possessionEntering)
        {CancelAcePossession("OTHER_POSSESSION");return;}
        if(!CanShowLiveFace()) {CancelAcePossession("BUSY");return;}
        if(!transferring && !liveFace.Visible)return;
        if(!aceFollowOwned)
        {
            string activation=AceActivationStep(current,now);
            if(activation=="WAIT")return;
            if(activation!="READY"){CancelAcePossession(activation);return;}
            if(!CompanionWindowSurfaces.TryAceWindow(current.Handle,out var exposed) ||
                !CapriAcePossessionPolicy.Same(current,exposed))
            {CancelAcePossession("TARGET_CHANGED");return;}
            current=exposed;
            if(transferring && CapriAcePossessionPolicy.Same(aceTransferSource!.Value,current))
            {
                acePossessionPending=aceTransferSource=null;acePossessionDeadline=-1;acePriorityUntil=now+1000;
                ResetAceActivation();aceLastResult=acePossessionStatus="ALREADY · focused · "+current.App;
                string detail="Target: "+current.App+". Possession tetap aktif.";
                if(!AceBulkActive)CompleteAcePossessionReceipt(acePossessionReceipt!=null?AceResultFeedback("window-focus",detail):detail);
                else acePossessionReceipt=null;
                return;
            }
        }
        if(!PossessionBounds(current.Bounds,out var destination))
        {CancelAcePossession("NO_SAFE_BOUNDS");return;}
        if(CompanionWindowSurfaces.RestOcclusionRects(current.Handle,destination).Length!=0)
        {
            acePossessionStatus="WAITING · target "+current.App+" masih tertutup.";
            if(!aceFollowOwned && aceActivationDeadline<0)
            {aceActivationDeadline=now+CapriAcePossessionPolicy.ActivationTimeoutMs;aceActivationOrigin=CompanionWindowSurfaces.ForegroundHandle();}
            return;
        }
        acePossessionPending=null;acePossessionAttaching=current;
        acePossessionDeadline=now+CapriAcePossessionPolicy.SelectionTimeoutMs;
        acePriorityUntil=acePossessionDeadline;
        acePossessionStatus=(transferring?"TRANSFERRING":"ATTACHING")+" · "+current.App;
        if(transferring)
        {
            // Keep the original standalone anchor across every transfer.
            // Manual preparation has already verified focus; the visual
            // transfer itself never mutates windows or changes focus.
            var original=detached?aceBulkRun!.OriginalAnchor:possessionOriginalBounds;
            var sourceAnchor=detached?aceBulkRun!.DetachedAnchor:possessionLastAnchor;
            bool visible=liveFace.Visible && liveFace.Bounds==sourceAnchor;
            bool sourceExposed=!detached && sourceAnchor.Width>0 && sourceAnchor.Height>0 &&
                CompanionWindowSurfaces.RestOcclusionRects(possessionTarget,sourceAnchor).Length==0 &&
                !PossessionTravelUiCovers().Any(r=>r.IntersectsWith(sourceAnchor));
            bool destinationExposed=!PossessionTravelUiCovers().Any(r=>r.IntersectsWith(destination));
            bool route=CapriAcePossessionPolicy.TransferRoute(visible,sourceExposed,destinationExposed,
                !CompanionWindowSurfaces.ForegroundIsFullscreen(),sourceAnchor,destination);
            if(detached)
            {
                // The prior HWND is gone/iconic. Animate energy from the saved
                // anchor only; never reveal its old face over another window.
                route=!sourceAnchor.IsEmpty && System.Windows.Forms.Screen.FromRectangle(sourceAnchor).WorkingArea.Contains(sourceAnchor) &&
                    !PossessionTravelUiCovers().Any(r=>r.IntersectsWith(sourceAnchor)) && destinationExposed &&
                    !CompanionWindowSurfaces.ForegroundIsFullscreen();
                aceBulkRun!.DetachedSource=null;
                Program.LogDesktopLifecycle(route?"ctr-bulk-detached-direct-travel":"ctr-bulk-detached-destination-reveal");
            }
            ResetPossession();
            AttachTransferredPossession(current,destination,original,sourceAnchor,route,now);
        }
        else AttachPossession(current.Handle,current.Pid,current.Thread,destination,now);
    }
}
