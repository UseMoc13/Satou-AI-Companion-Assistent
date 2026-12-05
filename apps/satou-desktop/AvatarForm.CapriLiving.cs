using System;
using System.Text.Json;
using System.Windows.Forms;
namespace Satou.Desktop;
public sealed partial class AvatarForm
{
    private readonly CapriLivingSchedule livingSchedule=new();
    private readonly Random livingRandom=new();
    private string? livingVoiceId;
    private long livingVoiceDeadline=-1,livingNextSample=-1,livingPauseUntil=-1;
    private string livingLastCue="",livingLastExpression="",livingStatus="Menunggu VoiceEngine.";
    private bool livingReadySeen,livingPreview,livingCancelSent;
    private long livingStartupReadyAt=-1;
    private string livingStartupGate="",livingStartupResult="not requested";
    private string? livingInvitationId;
    private long livingBodyReactionAt=-1, livingFaceReactionAt=-1;
    private bool LivingExpressionAvailable() =>
        aceEnabled && (CurrentMischiefMode()==CapriMischiefMode.Face ||
            (CurrentMischiefMode()==CapriMischiefMode.Body && CanPlayCapriEmote()));

    private void ClearLivingExpression()
    {
        if(livingFaceReactionAt>=0 && aceFaceStart==livingFaceReactionAt)
            ClearAceFace("LIVING_INTERRUPTED");
        if(livingBodyReactionAt>=0 && reactionStartedAt==livingBodyReactionAt &&
            behavior.IsCapriPlayfulActive(Environment.TickCount64))
        {
            behavior.ClearReaction();
            Invalidate();
        }
        livingFaceReactionAt=livingBodyReactionAt=-1;
    }
    private void DismissLivingInvitation()
    {
        if(livingInvitationId==null)return;
        string id=livingInvitationId;livingInvitationId=null;
        WriteGuiPacket(JsonSerializer.Serialize(new {
            version=1,type="living.voice.control",request_id=id,payload=new {action="cancel"}
        }),512);
    }
    private void StopLiving(string reason)
    {
        livingSchedule.Stop();
        CancelLivingVoice(reason);
        DismissLivingInvitation();
        ClearLivingExpression();
    }
    private string PresentLivingExpression(long now,bool preview)
    {
        if(!LivingEligible(now,preview) || !LivingExpressionAvailable())
            return "BLOCKED · mode atau aktivitas tidak mendukung ekspresi.";
        if(CurrentMischiefMode()==CapriMischiefMode.Body)
        {
            // Short existing reaction only. Never start movement, sleep,
            // teleport, or desktop actions from an ambient event.
            RunEmoteAction(CompanionBehavior.CapriPlayfulEvent,avatarCommand:true);
            if(!behavior.IsCapriPlayfulActive(Environment.TickCount64))
                return "NOT_STARTED · Body reaction tidak tersedia.";
            livingBodyReactionAt=reactionStartedAt;
            return "STARTED · Body hop (reaksi singkat).";
        }
        string id=CapriLivingSchedule.Expression(EffectiveMischiefMood(),
            livingRandom.Next(),livingLastExpression);
        if(!CapriAceFacePolicy.TryId(id,out var cmd))return "INVALID";
        string result=ExecuteAceFace(cmd,"living");
        if(result.EndsWith(" · STARTED",StringComparison.Ordinal))
        {
            livingLastExpression=id;livingFaceReactionAt=aceFaceStart;
            if(!preview)PlayCapriSfx("face-ambient");
        }
        return result;
    }
    private CapriMischiefMode livingMode;
    private string LivingPlaybackBlock()
    {
        var c=AieLocalContext();
        if(closing || !MoodSessionActive || managedPack!="capri-desktop" || pendingCharacterSwitch!=null)
            return "SESSION";
        if(livingPauseUntil>=0 && Environment.TickCount64<livingPauseUntil)return "USER_PAUSE";
        if(c.GestureActive || c.DesktopTaskActive) return "GESTURE_OR_TASK";
        if(c.Dragging || c.Falling || c.Transitioning || c.FocusMode) return "MOTION_OR_FOCUS";
        if(pendingMicRequestId!=null || guiMicCaptureActive || gestureMicListening) return "MIC";
        if(pendingGroqRequestId!=null || pendingPlannerRequestId!=null ||
            pendingStudioRequest!=null || cuiScreenId!=null) return "CONTROL";
        if(headPatPulse.Active || patEscape || patVoiceOwned) return "HEADPAT";
        if(chatPanel?.Visible==true || capriComposer?.Visible==true ||
            capriAnswerBox?.Visible==true || radialMenu?.Visible==true) return "LOCAL_UI";
        if(CurrentMischiefMode()!=livingMode || livingMode==CapriMischiefMode.None) return "MODE";
        if(CompanionWindowSurfaces.ForegroundIsFullscreen()) return "FULLSCREEN";
        if(livingPreview) return settingsPanel?.Visible==true?"":"PREVIEW_CLOSED";
        if(settingsPanel?.Visible==true) return "SETTINGS_OPEN";
        // Startup is an enabled lifecycle greeting, not an idle-only invitation.
        // Ordinary desktop input must not truncate it; all priority guards above remain.
        return CapriLivingSchedule.InputAllows(
            livingLastCue.StartsWith("living-start-",StringComparison.Ordinal),
            ()=>MischiefQuietDesktop(CapriLivingSchedule.AmbientIdleThresholdMs(mischief.Tuning.IdleSeconds)))?
            "":"INPUT_NOT_QUIET";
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
        livingStartupReadyAt=Environment.TickCount64;
        livingSchedule.Ready(livingStartupReadyAt,managedPack=="capri-desktop" && MoodSessionActive);
        Program.LogDesktopLifecycle("living_startup_"+livingSchedule.StartupState);
    }
    private string LivingBlock(long now,bool preview,bool startup=false)
    {
        if(closing || managedPack!="capri-desktop" || !MoodSessionActive || pendingCharacterSwitch!=null)
            return "CAPRI_INACTIVE";
        if(livingPauseUntil>=0 && now<livingPauseUntil)return "USER_PAUSE";
        if(livingPauseUntil>=0 && now>=livingPauseUntil)
        {livingPauseUntil=-1;livingStatus="Jeda spontan selesai; inisiatif aktif lagi.";}
        if(!voiceReady) return "VOICE_NOT_READY";
        if(voicePhase!="idle" || livingVoiceId!=null) return "VOICE_BUSY";
        if(AceBusy() || AcePriority(now) || aceFaceCache!=null || aceLocalFeedback.HasValue ||
            behavior.IsCapriPlayfulActive(now) || cuiScreenId!=null || MischiefOwners()!=0 ||
            mischief.Active!=CapriMischiefEvent.None) return "INTERACTION_BUSY";
        if(Control.MouseButtons!=MouseButtons.None) return "MOUSE_DOWN";
        if(chatPanel?.Visible==true || capriComposer?.Visible==true || capriAnswerBox?.Visible==true ||
            radialMenu?.Visible==true) return "LOCAL_UI_BUSY";
        if(CurrentMischiefMode()==CapriMischiefMode.None) return "MODE_HIDDEN_OR_POSSESSED";
        if(CompanionWindowSurfaces.ForegroundIsFullscreen()) return "FULLSCREEN";
        var context=AieLocalContext() with {CapriActive=true};
        if(!CapriInteractionPolicy.CanPresent(startup?CapriInteractionEvent.StartupGreeting:
            CapriInteractionEvent.AmbientDialogue,context)) return "ACTIVITY_OR_FOCUS";
        if(preview) return settingsPanel?.Visible==true?"":"SETTINGS_REQUIRED";
        if(settingsPanel?.Visible==true) return "SETTINGS_OPEN";
        return CapriLivingSchedule.InputAllows(startup,
            ()=>MischiefQuietDesktop(CapriLivingSchedule.AmbientIdleThresholdMs(mischief.Tuning.IdleSeconds)))?
            "":"WAIT_INPUT_IDLE";
    }
    private bool LivingEligible(long now,bool preview,bool startup=false)=>LivingBlock(now,preview,startup).Length==0;
    private string LivingSnapshot(long now)
    {
        var p=livingSchedule.Preferences;
        bool conversationAudio=CapriAceActionVoicePolicy.AllowsCue(AceResponseMode(),"living-talk-a");
        bool chatterAudio=CapriAceActionVoicePolicy.AllowsCue(AceResponseMode(),"living-chatter-tease");
        string block=LivingBlock(now,false,livingSchedule.StartupPending);
        string conversationCountdown=livingSchedule.ConversationDueAt<0?"not scheduled":
            Math.Max(0,(livingSchedule.ConversationDueAt-now+999)/1000).ToString()+"s";
        string chatterCountdown=livingSchedule.ChatterDueAt<0?"not scheduled":
            Math.Max(0,(livingSchedule.ChatterDueAt-now+999)/1000).ToString()+"s";
        string pause=livingPauseUntil<0?"OFF":Math.Max(0,(livingPauseUntil-now+999)/1000).ToString()+"s remaining";
        return $"Startup={(p.Startup?"ON":"OFF")} ({livingSchedule.StartupState}) · Random Conversation={(p.Speech?"ON":"OFF")} · Idle Chatter={(p.Expression?"ON":"OFF")}\r\n"+
            $"Audio Conversation={(conversationAudio?"ON":"OFF")} · Audio Chatter={(chatterAudio?"ON":"OFF")} · Gate={(block.Length==0?"READY":block)}\r\n"+
            $"Conversation countdown={conversationCountdown} · Chatter countdown={chatterCountdown} · Pause={pause}\r\n"+
            $"Startup last gate={livingStartupGate} · Result={livingStartupResult}\r\n"+livingStatus;
    }
    private bool StartLivingVoice(string cue,long now,bool preview=false)
    {
        if(!CapriAceActionVoicePolicy.Valid(cue) || !cue.StartsWith("living-",StringComparison.Ordinal))return false;
        string id="acevoice-"+Guid.NewGuid().ToString("N");
        if(!CapriAceActionVoicePolicy.AllowsCue(AceResponseMode(),cue))
        {livingStatus="Audio OFF · Avatar Control response mode.";return false;}
        if(!WriteGuiPacket(JsonSerializer.Serialize(new {
                version=1,type="living.voice.control",request_id=id,
                payload=new {action="play",cue,preview}
            }),512)){livingStatus="Audio request belum terverifikasi · bridge.";return false;}
        DismissLivingInvitation();
        livingVoiceId=id;livingVoiceDeadline=now+125000;livingLastCue=cue;
        livingPreview=preview;livingCancelSent=false;livingMode=CurrentMischiefMode();
        livingStatus="Audio diminta · "+CapriAceActionVoicePolicy.Phrase(cue);return true;
    }
    private void ReceiveLivingVoiceOutcome(string id,string outcome)
    {
        if(id!=livingVoiceId)return;
        if(outcome=="completed" && !livingPreview && !livingCancelSent &&
            livingLastCue.StartsWith("living-talk-",StringComparison.Ordinal))
            livingInvitationId=id;
        if(!livingPreview && livingLastCue.StartsWith("living-start-",StringComparison.Ordinal))
        {
            livingStartupResult=outcome+" · "+Math.Max(0,Environment.TickCount64-livingStartupReadyAt)+"ms after ready";
            Program.LogDesktopLifecycle("living_startup_result_"+outcome);
        }
        livingVoiceId=null;livingVoiceDeadline=-1;livingCancelSent=false;
        livingStatus="Audio · "+outcome;
    }
    private void TickLiving(long now)
    {
        if(now<livingNextSample)return;livingNextSample=now+250;
        if(livingVoiceId!=null)
        {
            string playbackBlock=now>=livingVoiceDeadline?"TIMEOUT":LivingPlaybackBlock();
            if(playbackBlock.Length!=0 && !livingCancelSent)
            {
                Program.LogDesktopLifecycle("living_playback_cancel_"+playbackBlock);
                CancelLivingVoice(playbackBlock);
            }
            // Hold the reservation until the receipt; no automatic retry.
            if(now>=livingVoiceDeadline+5000)
            {
                if(!livingPreview && livingLastCue.StartsWith("living-start-",StringComparison.Ordinal))
                {
                    livingStartupResult="outcome unverified";
                    Program.LogDesktopLifecycle("living_startup_outcome_unverified");
                }
                livingVoiceId=null;livingVoiceDeadline=-1;livingStatus="Audio outcome tidak terverifikasi.";
            }
        }
        if(livingBodyReactionAt>=0 || livingFaceReactionAt>=0)
        {
            var c=AieLocalContext();
            if(c.VoiceBusy || c.GestureActive || c.DesktopTaskActive || c.FocusMode ||
                c.Dragging || c.Falling || c.Transitioning || closing || pendingCharacterSwitch!=null ||
                !MoodSessionActive || !aceEnabled || CompanionWindowSurfaces.ForegroundIsFullscreen())
                ClearLivingExpression();
            else
            {
                if(livingBodyReactionAt>=0 && !behavior.IsCapriPlayfulActive(now))livingBodyReactionAt=-1;
                if(livingFaceReactionAt>=0 && aceFaceStart!=livingFaceReactionAt)livingFaceReactionAt=-1;
            }
        }
        if(!livingReadySeen)return;
        bool active=managedPack=="capri-desktop" && MoodSessionActive && pendingCharacterSwitch==null;
        var p=livingSchedule.Preferences;
        bool startupPending=livingSchedule.StartupPending;
        string gate=LivingBlock(now,false,startupPending);
        if(startupPending)
        {
            string nextGate=gate.Length==0?"READY":gate;
            if(nextGate!=livingStartupGate)
            {
                livingStartupGate=nextGate;
                Program.LogDesktopLifecycle("living_startup_gate_"+nextGate);
            }
        }
        var kind=livingSchedule.Tick(now,active,gate.Length==0,gate=="VOICE_BUSY",
            livingRandom.Next(Math.Max(1,(p.SpeechMaxMinutes-p.SpeechMinMinutes)*60000+1)),
            livingRandom.Next(Math.Max(1,(p.ExpressionMaxSeconds-p.ExpressionMinSeconds)*1000+1)),
            CapriAceActionVoicePolicy.AllowsCue(AceResponseMode(),"living-talk-a"),
            CapriAceActionVoicePolicy.AllowsCue(AceResponseMode(),"living-chatter-tease"),
            LivingExpressionAvailable());
        CapriMood? mood=EffectiveMischiefMood();
        if(startupPending && !livingSchedule.StartupPending && kind!=CapriLivingEvent.Startup)
            Program.LogDesktopLifecycle("living_startup_"+livingSchedule.StartupState);
        if(kind==CapriLivingEvent.Startup)
        {
            bool sent=StartLivingVoice(CapriLivingSchedule.StartupCue(DateTime.Now.Hour,livingRandom.Next()),now);
            livingStartupResult=(sent?"requested":"not sent")+" · "+Math.Max(0,now-livingStartupReadyAt)+"ms after ready";
            Program.LogDesktopLifecycle(sent?"living_startup_requested":"living_startup_not_sent");
        }
        else if(kind==CapriLivingEvent.Speech)
            StartLivingVoice(CapriLivingSchedule.Cue(kind,mood,livingRandom.Next(),livingLastCue),now);
        else if(kind==CapriLivingEvent.Chatter)
        {
            // Keep the existing Face/Body reaction as a visual companion to
            // the new short spoken idle-chatter cue when the active mode allows it.
            bool visualAvailable=LivingExpressionAvailable();
            if(visualAvailable)
                livingStatus=PresentLivingExpression(now,false);
            string cue=CapriLivingSchedule.ChatterCue(mood,livingRandom.Next(),livingLastCue);
            if(CapriAceActionVoicePolicy.AllowsCue(AceResponseMode(),cue))
                StartLivingVoice(cue,now);
            else if(visualAvailable)
                livingStatus += " · audio OFF";
            else
                livingStatus="Audio OFF · visual reaction tidak tersedia.";
        }
        else if(kind==CapriLivingEvent.Expression)
            livingStatus=PresentLivingExpression(now,false);
    }
    private string LivingCommand(string command)
    {
        long now=Environment.TickCount64;
        if(CapriLivingControlPolicy.ValidWire(command))
        {
            if(command=="living-status")return LivingSnapshot(now);
            if(command=="living-resume")
            {
                livingPauseUntil=-1;
                livingStatus="Inisiatif spontan diizinkan lagi; Capri tetap menunggu interval acak berikutnya.";
                return "RESUMED · "+livingStatus;
            }
            var parts=command.Split(':');
            if(parts.Length!=2 || !int.TryParse(parts[1],out int seconds) || seconds is <1 or >86400)
                return "INVALID";
            livingPauseUntil=now+(long)seconds*1000;
            CancelLivingVoice("jeda spontan diminta pengguna");
            DismissLivingInvitation();
            ClearLivingExpression();
            livingStatus=(parts[0]=="living-delay"?"Jadwal bicara ditunda":"Inisiatif spontan dijeda")+
                " selama "+seconds+" detik.";
            return "PAUSED · "+livingStatus;
        }
        if(command=="living-get")return livingSchedule.Preferences.Format();
        if(command=="living-status")return LivingSnapshot(now);
        if(command.StartsWith("living-save:",StringComparison.Ordinal))
        {
            if(!CapriLivingPreferences.TryParse(command["living-save:".Length..],out var p))return "INVALID";
            if(!CapriLivingPreferences.Save(FindProjectRoot(),p))return "SAVE_FAILED";
            livingSchedule.Configure(p);
            CancelLivingVoice("preferensi berubah");
            DismissLivingInvitation();ClearLivingExpression();return "SAVED";
        }
        if(command=="living-stop")
        {
            livingStatus="Countdown direset.";
            StopLiving("STOP");return livingStatus;
        }
        if(command=="living-preview-expression")
            return livingStatus=PresentLivingExpression(Environment.TickCount64,true);
        if(command=="living-preview-chatter")
        {
            if(!LivingEligible(now,true))return "BLOCKED · aktivitas atau audio belum siap";
            string cue=CapriLivingSchedule.ChatterCue(EffectiveMischiefMood(),livingRandom.Next(),livingLastCue);
            return StartLivingVoice(cue,now,preview:true)?livingStatus:"BLOCKED · "+livingStatus;
        }
        if(command is "living-preview-start" or "living-preview-talk")
        {
            if(!LivingEligible(now,true))return "BLOCKED · aktivitas atau audio belum siap";
            var kind=command=="living-preview-start"?CapriLivingEvent.Startup:CapriLivingEvent.Speech;
            string cue=kind==CapriLivingEvent.Startup
                ? CapriLivingSchedule.StartupCue(DateTime.Now.Hour,livingRandom.Next())
                : CapriLivingSchedule.Cue(kind,EffectiveMischiefMood(),livingRandom.Next(),livingLastCue);
            return StartLivingVoice(cue,now,preview:true)?livingStatus:"BLOCKED · "+livingStatus;
        }
        return "INVALID";
    }
}
