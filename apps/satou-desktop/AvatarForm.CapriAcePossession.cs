using System;
using System.Linq;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private CapriAceWindow[] aceWindowList=Array.Empty<CapriAceWindow>();
    private long aceWindowListAt=-1,acePossessionDeadline=-1;
    private CapriAceWindow? acePossessionPending,acePossessionAttaching;
    private CapriAceWindow? aceTransferSource,acePreviousWindow;
    private string acePossessionStatus="IDLE";
    private bool aceChoiceOpen;
    private string? acePossessionReceipt;
    private int acePossessionReplyVariant;
    private bool AceConversation(string source)=>source is "chat" or "voice";
    private string FormatAceWindows(CapriAceWindow[] list)=>string.Join("\r\n",list.Select((w,i)=>$"{i+1}. {w.App} · {w.Bounds.Width}×{w.Bounds.Height} · ({w.Bounds.X},{w.Bounds.Y})"));
    private void CompleteAcePossessionReceipt(string result)
    {
        string? prior=acePossessionReceipt;acePossessionReceipt=null;
        if(prior!=null) chatPanel?.CompleteLocalAvatarPossession(prior,result);
        ShowSurfaceHint(result);
    }
    private string AceWindowList(string source)
    {
        aceWindowList=CompanionWindowSurfaces.AceWindows(out bool complete);
        aceWindowListAt=Environment.TickCount64;
        aceChoiceOpen=AceConversation(source) && aceWindowList.Length>0;
        if(AceConversation(source))SpeakAceAction(aceWindowList.Length==0?(complete?"missing":"unverified"):"choose");
        if(aceWindowList.Length==0)return complete?"Aku tidak menemukan jendela yang bisa kurasuki.":"Pencarian jendela belum lengkap. Coba lagi atau pilih foreground.";
        if(AceConversation(source))return "Ini jendela yang bisa kupilih"+(complete?".": " (daftar belum lengkap).")+"\r\n"+FormatAceWindows(aceWindowList)+"\r\nPilih nomornya saja, ya. Daftar berlaku 60 detik.";
        return (complete?"TARGET LIST":"TARGET LIST · terbatas")+" (60 detik)\r\n"+
            string.Join("\r\n",aceWindowList.Select((w,i)=>$"{i+1}. {w.App} · {w.Bounds.Width}×{w.Bounds.Height} · ({w.Bounds.X},{w.Bounds.Y})"))+
            "\r\nPilih: Capri, rasuki nomor 1.";
    }
    private void CancelAcePossession(string reason)
    {
        bool owned=acePossessionPending.HasValue || acePossessionAttaching.HasValue;
        aceChoiceOpen=false;
        if(owned)
            acePossessionStatus="CANCELLED · "+reason;
        if(acePossessionPending.HasValue || acePossessionAttaching.HasValue) acePriorityUntil=-1;
        acePossessionPending=acePossessionAttaching=aceTransferSource=null;acePossessionDeadline=-1;
        if(reason is "SESSION_INACTIVE" or "SESSION_CHANGED" or "SURFACE_STOP" or "CONTROL_OFF")
            acePreviousWindow=null;
        if(owned && acePossessionReceipt!=null && !closing && MoodSessionActive)
        {
            CompleteAcePossessionReceipt(reason=="USER_STOP"?"Oke, kubatalkan pemilihan jendelanya.":reason is "TARGET_LOST" or "TARGET_CHANGED"?"Jendela target sudah berubah atau hilang. Aku batalkan dulu.":"Aku belum bisa menyelesaikan possession tadi, jadi aku hentikan permintaannya.");
            if(reason is not ("SESSION_CHANGED" or "SESSION_INACTIVE" or "SURFACE_STOP"))SpeakAceAction(reason=="USER_STOP"?"cancelled":reason is "TARGET_LOST" or "TARGET_CHANGED"?"changed":"unverified");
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
        string Finish(string result){aceLastResult=wire+" · "+source+" · "+result;if(AceConversation(source))SpeakAceAction(CapriAceActionVoicePolicy.Possession(result));return AceConversation(source)?CapriAceNaturalPolicy.Reply(result,wire):result;}
        if(!CapriAcePossessionPolicy.TryWire(wire))return Finish("INVALID");
        if(!MoodSessionActive || closing || pendingCharacterSwitch!=null)return Finish("BLOCKED · CAPRI_INACTIVE");
        if(!aceEnabled)return Finish("BLOCKED · CONTROL_OFF");
        if(wire=="possess-list")return AceWindowList(source);
        if(wire=="possess-active")
        {
            string result=ExecuteAvatarCommand("possess",source);
            return AceConversation(source)?CapriAceNaturalPolicy.Reply(result,"possess-active"):result;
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
            {if(AceConversation(source))SpeakAceAction("missing");return "Belum ada jendela sebelumnya yang bisa kutuju.";}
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
            var list=CompanionWindowSurfaces.AceWindows(out bool complete);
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
                    if(AceConversation(source))SpeakAceAction(complete?"missing":"unverified");
                    return complete?"Aku belum menemukan jendela "+wire[12..]+". Buka aplikasinya dulu, ya.":"Pencarianku belum lengkap dan belum menemukan target itu. Coba lagi atau pilih jendela secara manual.";
                }
                aceLastResult=complete?"AMBIGUOUS":"ENUMERATION_INCOMPLETE";
                if(AceConversation(source))SpeakAceAction("choose");
                string intro=matches.Length==1?"Aku menemukan satu jendela "+wire[12..]+", tapi pencarian belum lengkap. Pastikan ini targetnya.":
                    "Ada "+matches.Length+" jendela "+wire[12..]+". Yang mana yang ingin kurasuki?";
                if(!complete && matches.Length>1)intro+=" Daftar ini belum lengkap.";
                return intro+"\r\n"+FormatAceWindows(aceWindowList)+"\r\nBalas nomornya saja (berlaku 60 detik).";
            }
            candidate=list[matches[0]];
        }
        if(!CompanionWindowSurfaces.TryAceWindow(candidate.Handle,out var current) || !CapriAcePossessionPolicy.Same(candidate,current))
            return Finish("BLOCKED · TARGET_CHANGED");
        if(from.HasValue && CapriAcePossessionPolicy.Same(from.Value,current))
        {Finish("ALREADY · "+current.App);return "Aku sudah berada di "+current.App+".";}
        ClearAceFace("POSSESSION_SELECTION");mischief.Cancel(Environment.TickCount64,"ace-possession");StopMischiefCue();
        if(mode==CapriAvatarCommandMode.Body)
        {
            ShowLiveFace(CapriFacePreferences.Load(FindProjectRoot()).Payload);
            if(!exclusiveFace)return Finish("NOT_STARTED · transformasi Face gagal.");
        }
        aceTransferSource=from;
        acePossessionPending=current;acePossessionDeadline=Environment.TickCount64+CapriAcePossessionPolicy.SelectionTimeoutMs;
        acePossessionStatus=(transfer?"TRANSFER_PENDING":"PENDING")+" · "+current.App+" · tampilkan target.";
        acePriorityUntil=acePossessionDeadline;
        aceLastResult=acePossessionStatus;
        if(!AceConversation(source))return acePossessionStatus;
        string reply=(transfer?"Oke, aku coba pindah ke ":(acePossessionReplyVariant++%2==0?"Oke, aku coba masuk ke ":"Baik, aku akan merasuki "))+current.App+". Kalau jendelanya tertutup, tampilkan dulu, ya.";
        acePossessionReceipt=reply;
        return reply;
    }
    private void TickAcePossession()
    {
        if(!acePossessionPending.HasValue && !acePossessionAttaching.HasValue)return;
        long now=Environment.TickCount64;
        if(!aceEnabled || !MoodSessionActive || closing || pendingCharacterSwitch!=null || now>=acePossessionDeadline)
        {AbortAcePossession("SESSION_OR_TIMEOUT");return;}
        if(acePossessionAttaching is { } attached)
        {
            if(possessionTarget!=attached.Handle || possessionPid!=attached.Pid || possessionThread!=attached.Thread)
            {CancelAcePossession("TARGET_LOST");return;}
            if(!possessionEntering && possessionFxStarted<0 && possessionTravel==null && liveFace is {Visible:true,IsDisposed:false})
            {
                bool transferred=aceTransferSource.HasValue;
                if(transferred)acePreviousWindow=aceTransferSource;
                aceTransferSource=null;
                acePossessionStatus=(transferred?"TRANSFERRED":"ATTACHED")+" · "+attached.App;aceLastResult=acePossessionStatus;
                acePossessionAttaching=null;acePossessionDeadline=-1;acePriorityUntil=now+1000;
                bool hadReceipt=acePossessionReceipt!=null;
                CompleteAcePossessionReceipt((transferred?"Aku sudah pindah ke ":"Aku sudah berada di ")+attached.App+".");
                if(hadReceipt)SpeakAceAction("attached");
            }
            return;
        }
        var context=AieLocalContext();
        if(context.VoiceBusy || context.GestureActive || context.DesktopTaskActive || context.Dragging || context.FocusMode ||
            headPatPulse.Active || patEscape || modeReturning || !exclusiveFace || liveFace==null ||
            CompanionWindowSurfaces.ForegroundIsFullscreen())
        {CancelAcePossession("ACTIVITY_CHANGED");return;}
        var target=acePossessionPending!.Value;
        if(!CompanionWindowSurfaces.TryAceWindow(target.Handle,out var current) || !CapriAcePossessionPolicy.Same(target,current))
        {CancelAcePossession("TARGET_CHANGED");return;}
        if(!modeBodyCleared || now-modeStartedAt<modeOptions.TotalMs)return;
        bool transferring=aceTransferSource.HasValue;
        if(transferring)
        {
            if(!CurrentAceWindow(out var source) || !CapriAcePossessionPolicy.Same(aceTransferSource!.Value,source))
            {CancelAcePossession("TARGET_CHANGED");return;}
        }
        else if(possessionTarget!=IntPtr.Zero)
        {CancelAcePossession("OTHER_POSSESSION");return;}
        if(possessionSelectAt>=0 || possessionReleaseAt>=0 || possessionFxStarted>=0 || possessionTravel!=null || possessionEntering)
        {CancelAcePossession("OTHER_POSSESSION");return;}
        if(!CanShowLiveFace()) {CancelAcePossession("BUSY");return;}
        if(!transferring && !liveFace.Visible)return;
        if(!PossessionBounds(current.Bounds,out var destination))
        {CancelAcePossession("NO_SAFE_BOUNDS");return;}
        if(CompanionWindowSurfaces.RestOcclusionRects(current.Handle,destination).Length!=0)
        {acePossessionStatus="WAITING · tampilkan "+current.App+" agar target tidak tertutup.";return;}
        acePossessionPending=null;acePossessionAttaching=current;
        acePossessionDeadline=now+CapriAcePossessionPolicy.SelectionTimeoutMs;
        acePriorityUntil=acePossessionDeadline;
        acePossessionStatus=(transferring?"TRANSFERRING":"ATTACHING")+" · "+current.App;
        if(transferring)
        {
            // Keep the original standalone anchor across every transfer.
            // No foreground activation, move/resize or window mutation.
            var original=possessionOriginalBounds;
            ResetPossession();
            AttachPossession(current.Handle,current.Pid,current.Thread,destination,now);
            possessionOriginalBounds=original;
        }
        else AttachPossession(current.Handle,current.Pid,current.Thread,destination,now);
    }
}
