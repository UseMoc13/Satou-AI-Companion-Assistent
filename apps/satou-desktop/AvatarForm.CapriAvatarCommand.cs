using System;
using System.Collections.Generic;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    // Explicit local session consent, never inherited from Groq or CIAE.
    private bool aceEnabled;
    private long acePriorityUntil=-1;
    private string aceLastResult="Belum ada perintah.";
    private (string Id,string Action,long Expires)? aceVoicePending;
    private readonly Queue<string> aceVoiceHistory=new();
    private readonly HashSet<string> aceVoiceSeen=new(StringComparer.Ordinal);
    private CapriAvatarCommandMode AceMode() =>
        exclusiveFace ? (possessionTarget!=IntPtr.Zero ? CapriAvatarCommandMode.Possessed :
            liveFace is {Visible:true,IsDisposed:false} ? CapriAvatarCommandMode.Face : CapriAvatarCommandMode.Hidden) :
        Visible && !restVisualSuppressed ? CapriAvatarCommandMode.Body : CapriAvatarCommandMode.Hidden;
    private bool AcePriority(long now)=>now<acePriorityUntil;
    private string AceStatus()=>$"Avatar Control={(aceEnabled?"ON":"OFF")} · Mode={AceMode()} · Pose={scenePose}\r\n"+
        $"Voice pending={(aceVoicePending.HasValue?"YES":"NO")} · Manual priority={(AcePriority(Environment.TickCount64)?"ON":"OFF")}\r\n"+
        $"Last: {aceLastResult}";
    private string? TryAvatarChat(string text)
    {
        if(!CapriAvatarCommandPolicy.TryParse(text,out var command,out bool slash))
            return slash ? "Perintah avatar tidak dikenal. Ketik /avatar untuk katalog." : null;
        return ExecuteAvatarCommand(command.Id,"chat");
    }
    private string AceSettingsCommand(string command)
    {
        if(command=="ace-status") return AceStatus();
        if(command=="ace-enable")
        {
            if(!MoodSessionActive || pendingCharacterSwitch!=null) return "CAPRI_INACTIVE";
            aceEnabled=true;return AceStatus();
        }
        if(command=="ace-disable") {aceEnabled=false;aceVoicePending=null;acePriorityUntil=-1;return AceStatus();}
        if(command.StartsWith("ace-preview:",StringComparison.Ordinal))
            return ExecuteAvatarCommand(command["ace-preview:".Length..],"settings");
        return "INVALID";
    }
    private bool AceBusy()
    {
        var c=AieLocalContext();
        return c.VoiceBusy || c.GestureActive || c.DesktopTaskActive || c.Dragging ||
            c.FocusMode || transit.Active || dockExit.Active || pendingCharacterSwitch!=null ||
            headPatPulse.Active || patEscape || patVoiceOwned || aieProbe.Active ||
            CompanionWindowSurfaces.ForegroundIsFullscreen() ||
            (exclusiveFace && (modeReturning || !modeBodyCleared || possessionSelectAt>=0 ||
                possessionReleaseAt>=0 || possessionFxStarted>=0 || possessionTravel!=null ||
                Environment.TickCount64-modeStartedAt<modeOptions.TotalMs)) ||
            (!exclusiveFace && ((sceneTeleportStartedAt>=0 && actualMischiefBodyRoute!=sceneTeleportStartedAt) || walk.Active));
    }
    private string ExecuteAvatarCommand(string id,string source)
    {
        string Finish(string result) {aceLastResult=id+" · "+source+" · "+result;return result;}
        if(!CapriAvatarCommandPolicy.TryId(id,out var command)) return Finish("INVALID");
        var mode=AceMode();
        bool session=MoodSessionActive && pendingCharacterSwitch==null && !closing;
        string block=CapriAvatarCommandPolicy.Block(command,mode,aceEnabled,session,
            id is "help" or "status" or "stop" ? false : AceBusy());
        if(block.Length!=0) return Finish("BLOCKED · "+block);
        if(id=="help") return CapriAvatarCommandPolicy.Help();
        if(id=="status") return AceStatus();
        if(id=="stop")
        {
            aceVoicePending=null;acePriorityUntil=-1;
            mischief.Cancel(Environment.TickCount64,"avatar-command-stop");StopMischiefCue();
            possessionSelectAt=-1;
            if(!exclusiveFace && !dragging && !transit.Active && !dockExit.Active)
            {StopWalk();CancelSceneTeleport();StopScene(false);behavior.ClearReaction();}
            return Finish("STOP_REQUESTED · aksi avatar lokal dihentikan; tugas CIAE tidak diubah.");
        }
        if(id=="body" && mode==CapriAvatarCommandMode.Body) return Finish("ALREADY · Body");
        if(id=="hop" && !CanPlayCapriEmote()) return Finish("BLOCKED · HOP_UNAVAILABLE");
        if((id is "up" or "down") && (stayWalking || !behaviorPreferences.WalkEnabled))
            return Finish("BLOCKED · WALK_LOCK");
        if((id is "teleport" or "perch-taskbar" or "lay-taskbar" or "perch-window" or "lay-window") && stayTeleport)
            return Finish("BLOCKED · TELEPORT_LOCK");
        // An explicit owner command may interrupt automatic Mischief; it
        // never authorizes other desktop tools or overwrites user drag.
        mischief.Cancel(Environment.TickCount64,"avatar-command");
        StopMischiefCue();
        acePriorityUntil=Environment.TickCount64+5000;
        if(id=="body")
        {
            string result=RequestBodyMode();
            return Finish("REQUESTED · "+result);
        }
        if(id=="face")
        {
            string result=ShowLiveFace(CapriFacePreferences.Load(FindProjectRoot()).Payload);
            return Finish(exclusiveFace?"STARTED · "+result:"NOT_STARTED · "+result);
        }
        if(id=="possess")
        {
            string result=BeginPossessionSelection();
            return Finish(possessionSelectAt>=0?"PENDING · "+result:"NOT_STARTED · "+result);
        }
        if(id=="release") return Finish("REQUESTED · "+ReleasePossession());
        if(id is "up" or "down")
        {
            string result=RequestVerticalMove(id=="up"?-1:1);
            return Finish(walk.Active?"STARTED · "+result:"NOT_STARTED · "+result);
        }
        RunEmoteAction(id=="hop"?CompanionBehavior.CapriPlayfulEvent:id,avatarCommand:true);
        if(id=="face-left" || id=="face-right")
            return Finish(lastFacingDirection==(id=="face-right"?1:-1)?"VERIFIED · arah hadap berubah.":"NOT_VERIFIED");
        if(id=="idle") return Finish(scenePose=="idle"?"VERIFIED · pose idle.":"NOT_VERIFIED");
        if(id=="hop") return Finish(behavior.IsCapriPlayfulActive(Environment.TickCount64)?"STARTED · hop.":"NOT_VERIFIED · hop");
        if(id is "teleport" or "perch-taskbar" or "lay-taskbar" or "perch-window" or "lay-window")
            return Finish(sceneTeleportStartedAt>=0?"STARTED · rute avatar, hasil akhir belum diverifikasi.":"NOT_STARTED · rute/permukaan tidak tersedia.");
        return Finish(scenePose==id?"STARTED · pose "+id:"NOT_VERIFIED · pose "+id);
    }
    private void QueueAceVoice(string id,string action)
    {
        if(!MoodSessionActive || !voiceReady || pendingCharacterSwitch!=null ||
            !CapriAvatarCommandPolicy.VoiceId(id) || !CapriAvatarCommandPolicy.TryId(action,out _)
            || !aceVoiceSeen.Add(id)) return;
        aceVoiceHistory.Enqueue(id);
        while(aceVoiceHistory.Count>64) aceVoiceSeen.Remove(aceVoiceHistory.Dequeue());
        if(aceVoicePending.HasValue) {ShowSurfaceHint("Avatar command sebelumnya masih menunggu.");return;}
        aceVoicePending=(id,action,Environment.TickCount64+6000);
    }
    private void TickAceVoice()
    {
        if(!MoodSessionActive) {aceEnabled=false;aceVoicePending=null;acePriorityUntil=-1;return;}
        if(!aceVoicePending.HasValue) return;
        var p=aceVoicePending.Value;
        if(!MoodSessionActive || pendingCharacterSwitch!=null || closing)
        {aceVoicePending=null;return;}
        if(Environment.TickCount64>=p.Expires)
        {aceVoicePending=null;aceLastResult=p.Action+" · voice · EXPIRED";return;}
        if(voicePhase!="idle" || guiMicCaptureActive || pendingMicRequestId!=null) return;
        aceVoicePending=null;
        string result=ExecuteAvatarCommand(p.Action,"voice");
        chatPanel?.ShowLocalAvatarVoiceResult("/avatar "+p.Action,result);
        ShowSurfaceHint(result);
    }
}
