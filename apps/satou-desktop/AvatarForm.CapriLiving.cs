using System;
using System.Text.Json;
using System.Windows.Forms;
namespace Satou.Desktop;
public sealed partial class AvatarForm
{
    private readonly CapriLivingSchedule livingSchedule=new();
    private readonly Random livingRandom=new();
    private string? livingVoiceId;
    private long livingVoiceDeadline=-1,livingNextSample=-1;
    private string livingLastCue="",livingLastExpression="",livingStatus="Menunggu VoiceEngine.";
    private bool livingReadySeen,livingPreview,livingCancelSent;
    private CapriMischiefMode livingMode;
    private bool LivingPlaybackSafe()
    {
        var c=AieLocalContext();
        return !closing && MoodSessionActive && managedPack=="capri-desktop" &&
            pendingCharacterSwitch==null && !c.GestureActive && !c.DesktopTaskActive &&
            !c.Dragging && !c.Falling && !c.Transitioning && !c.FocusMode &&
            pendingMicRequestId==null && !guiMicCaptureActive && !gestureMicListening &&
            pendingGroqRequestId==null && pendingPlannerRequestId==null &&
            pendingStudioRequest==null && cuiScreenId==null &&
            !headPatPulse.Active && !patEscape && !patVoiceOwned &&
            chatPanel?.Visible!=true && capriComposer?.Visible!=true &&
            capriAnswerBox?.Visible!=true && radialMenu?.Visible!=true &&
            CurrentMischiefMode()==livingMode && livingMode!=CapriMischiefMode.None &&
            !CompanionWindowSurfaces.ForegroundIsFullscreen() &&
            (livingPreview?settingsPanel?.Visible==true:
                settingsPanel?.Visible!=true && MischiefQuietDesktop());
    }
    private void CancelLivingVoice(string reason)
    {
        if(livingVoiceId==null || livingCancelSent)return;
        livingCancelSent=true;
        bool sent=WriteGuiPacket(JsonSerializer.Serialize(new {
            version=1,type="living.voice.control",request_id=livingVoiceId,
            payload=new {action="cancel"}
        }),512);
        livingStatus=sent?"Interupsi diminta · "+reason:"Interupsi belum terverifikasi · ESC";
    }
    private void LivingVoiceReady()
    {
        if(livingReadySeen)return;livingReadySeen=true;
        livingSchedule.Ready(Environment.TickCount64,managedPack=="capri-desktop" && MoodSessionActive);
    }
    private bool LivingEligible(long now,bool preview)
    {
        if(closing || managedPack!="capri-desktop" || !MoodSessionActive || !voiceReady ||
            pendingCharacterSwitch!=null || voicePhase!="idle" || livingVoiceId!=null ||
            AceBusy() || AcePriority(now) || aceFaceCache!=null || aceLocalFeedback.HasValue ||
            cuiScreenId!=null || MischiefOwners()!=0 || mischief.Active!=CapriMischiefEvent.None ||
            chatPanel?.Visible==true || capriComposer?.Visible==true || capriAnswerBox?.Visible==true ||
            radialMenu?.Visible==true || CurrentMischiefMode()==CapriMischiefMode.None)
            return false;
        var context=AieLocalContext() with {CapriActive=true};
        return CapriInteractionPolicy.CanPresent(CapriInteractionEvent.VisualMischief,context) &&
            (preview?settingsPanel?.Visible==true:settingsPanel?.Visible!=true && MischiefQuietDesktop());
    }
    private bool StartLivingVoice(string cue,long now,bool preview=false)
    {
        if(!CapriAceActionVoicePolicy.Valid(cue) || !cue.StartsWith("living-",StringComparison.Ordinal))return false;
        string id="acevoice-"+Guid.NewGuid().ToString("N");
        if(!CapriAceActionVoicePolicy.AllowsCue(AceResponseMode(),cue) ||
            !WriteGuiPacket(JsonSerializer.Serialize(new {
                version=1,type="living.voice.control",request_id=id,
                payload=new {action="play",cue,preview}
            }),512)){livingStatus="Audio OFF / bridge sibuk.";return false;}
        livingVoiceId=id;livingVoiceDeadline=now+125000;livingLastCue=cue;
        livingPreview=preview;livingCancelSent=false;livingMode=CurrentMischiefMode();
        livingStatus="Audio diminta · "+CapriAceActionVoicePolicy.Phrase(cue);return true;
    }
    private void ReceiveLivingVoiceOutcome(string id,string outcome)
    {
        if(id!=livingVoiceId)return;
        livingVoiceId=null;livingVoiceDeadline=-1;livingCancelSent=false;
        livingStatus="Audio · "+outcome;
    }
    private void TickLiving(long now)
    {
        if(now<livingNextSample)return;livingNextSample=now+250;
        if(livingVoiceId!=null)
        {
            if(now>=livingVoiceDeadline || !LivingPlaybackSafe())
                CancelLivingVoice(now>=livingVoiceDeadline?"timeout":"aktivitas berubah");
            // Hold the reservation until the receipt; no automatic retry.
            if(now>=livingVoiceDeadline+5000)
            {livingVoiceId=null;livingVoiceDeadline=-1;livingStatus="Audio outcome tidak terverifikasi.";}
        }
        if(!livingReadySeen)return;
        bool active=managedPack=="capri-desktop" && MoodSessionActive && pendingCharacterSwitch==null;
        var p=livingSchedule.Preferences;
        var kind=livingSchedule.Tick(now,active,LivingEligible(now,false),
            CurrentMischiefMode()==CapriMischiefMode.Face && aceEnabled,
            livingRandom.Next(Math.Max(1,(p.MaxMinutes-p.MinMinutes)*60000+1)),livingRandom.Next());
        CapriMood? mood=EffectiveMischiefMood();
        if(kind is CapriLivingEvent.Startup or CapriLivingEvent.Speech)
            StartLivingVoice(CapriLivingSchedule.Cue(kind,mood,livingRandom.Next(),livingLastCue),now);
        else if(kind==CapriLivingEvent.Expression)
        {
            string id=CapriLivingSchedule.Expression(mood,livingRandom.Next(),livingLastExpression);
            if(CapriAceFacePolicy.TryId(id,out var cmd)){livingLastExpression=id;livingStatus=ExecuteAceFace(cmd,"living");}
        }
    }
    private string LivingCommand(string command)
    {
        if(command=="living-get")return livingSchedule.Preferences.Format();
        if(command=="living-status")return livingStatus;
        if(command.StartsWith("living-save:",StringComparison.Ordinal))
        {
            if(!CapriLivingPreferences.TryParse(command["living-save:".Length..],out var p))return "INVALID";
            if(!CapriLivingPreferences.Save(FindProjectRoot(),p))return "SAVE_FAILED";
            livingSchedule.Configure(p);
            CancelLivingVoice("preferensi berubah");return "SAVED";
        }
        if(command=="living-stop")
        {
            livingSchedule.Stop();
            livingStatus="Countdown direset.";
            CancelLivingVoice("STOP");
            if(aceFaceCache!=null && aceLastResult.Contains(" · living · ",StringComparison.Ordinal))
                ClearAceFace("LIVING_STOP");
            return livingStatus;
        }
        if(command is "living-preview-start" or "living-preview-talk")
        {
            long now=Environment.TickCount64;
            if(!LivingEligible(now,true))return "BLOCKED · aktivitas atau audio belum siap";
            var kind=command=="living-preview-start"?CapriLivingEvent.Startup:CapriLivingEvent.Speech;
            return StartLivingVoice(CapriLivingSchedule.Cue(kind,EffectiveMischiefMood(),livingRandom.Next(),livingLastCue),now,preview:true)?livingStatus:"BLOCKED · "+livingStatus;
        }
        return "INVALID";
    }
}
