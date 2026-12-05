using System;
using System.Collections.Generic;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    // Standing local avatar consent, never inherited from Groq or CIAE.
    private bool aceEnabled;
    private long acePriorityUntil=-1;
    private string aceLastResult="Belum ada perintah.";
    private (string Id,string Action,long Expires)? aceVoicePending;
    private CapriAceWindow? aceVoiceWindowTarget;
    private readonly Queue<string> aceVoiceHistory=new();
    private readonly HashSet<string> aceVoiceSeen=new(StringComparer.Ordinal);
    private CapriAvatarCommandMode AceMode() =>
        exclusiveFace ? (possessionTarget!=IntPtr.Zero ? CapriAvatarCommandMode.Possessed :
            liveFace is {Visible:true,IsDisposed:false} ? CapriAvatarCommandMode.Face : CapriAvatarCommandMode.Hidden) :
        Visible && !restVisualSuppressed ? CapriAvatarCommandMode.Body : CapriAvatarCommandMode.Hidden;
    private bool AcePriority(long now)=>AceBulkActive || possessionBodyReturnPending || aceModeActionPending.HasValue || aceSpeechAction!=null || aceBodyPlan!=null || acePossessionPending.HasValue || acePossessionAttaching.HasValue || now<acePriorityUntil;
    private string AceStatus()=>$"Avatar Control={(aceEnabled?"ON":"OFF")} · Mode={AceMode()} · Pose={scenePose}\r\n"+
        $"Voice pending={(aceVoicePending.HasValue?"YES":"NO")} · Mode transition pending={(aceModeActionPending.HasValue?"YES":"NO")} · Manual priority={(AcePriority(Environment.TickCount64)?"ON":"OFF")}\r\n"+
        $"Sequence: {acePlanStatus}\r\nPossession: {acePossessionStatus}\r\n"+
        $"Possessed Window Control={(aceWindowControlEnabled?"ON":"OFF")} · {aceWindowStatus}\r\n"+
        $"Action Response: {AceResponseMode()} · Auto Follow: {(aceAutoFollow?"ON (sesi)":"OFF")}\r\n"+
        AceVisualStatus()+"\r\n"+
        $"Last: {aceLastResult}";
    private (string Cue,long Expires)? aceLocalFeedback;
    private int aceFeedbackVariant;
    private (CapriMood Mood,bool Enabled) AceFeedbackContext()
    {
        bool enabled=MoodSessionActive && moodEngine.Enabled && pendingCharacterSwitch==null && !closing;
        if(enabled)moodEngine.Tick(Environment.TickCount64);
        return (enabled?moodEngine.Dominant:CapriMood.Calm,enabled);
    }
    private sealed record SpeechAction(string Id,string Action,string Source,string Receipt,CapriAvatarCommandMode Mode,long Deadline,string Outcome="");
    private SpeechAction? aceSpeechAction;
    private (string Action,string Source,CapriAvatarCommandMode Target,long Deadline)? aceModeActionPending;
    private void CancelAceSpeechAction(string reason)
    {
        var pending=aceSpeechAction;aceSpeechAction=null;
        if(pending==null)return;
        aceLastResult="CANCELLED · speech-first · "+reason;
        if(!closing && MoodSessionActive)
        {
            string message="Aksi belum dijalankan: "+reason+".";
            chatPanel?.CompleteLocalAvatarPossession(pending.Receipt,message);
            ShowSurfaceHint(message);
        }
    }
    private string RunAceLocalAction(string action,string source)
    {
        string? faceTransition=TryQueueFaceModeAction(action,source);
        if(faceTransition!=null)return faceTransition;
        string? transition=TryQueueBodyModeAction(action,source);
        if(transition!=null)return transition;
        return CapriBodySequencePolicy.TryWire(action,out var steps)?StartAcePlan(steps,source):ExecuteAvatarCommand(action,source);
    }
    private string SpeechActionBlock(string action)
    {
        if(aceBodyPlan!=null || acePossessionPending.HasValue || acePossessionAttaching.HasValue || aceWindowOperation.HasValue)
            return "AVATAR_ACTION_ACTIVE";
        if(CapriBodySequencePolicy.TryWire(action,out _))
            return AceMode()==CapriAvatarCommandMode.Face ? BodyModeTransitionBlock(action) :
                AcePlanSafe() && !AceBusy()?"":"MODE_OR_ACTIVITY";
        if(AceMode()==CapriAvatarCommandMode.Face && RequiresBodyMode(action))
            return BodyModeTransitionBlock(action);
        if(CapriAceFacePolicy.TryId(action,out _))
            return AceMode()==CapriAvatarCommandMode.Face
                ? CapriAceFacePolicy.Block(aceEnabled,MoodSessionActive && pendingCharacterSwitch==null && !closing,
                    true,AceFaceSafe())
                : FaceModeTransitionBlock(action);
        if(!CapriAvatarCommandPolicy.TryId(action,out var command))return "INVALID";
        string block=CapriAvatarCommandPolicy.Block(command,AceMode(),aceEnabled,
            MoodSessionActive && pendingCharacterSwitch==null && !closing,AceBusy());
        if(block.Length!=0)return block;
        if(action=="hop" && !CanPlayCapriEmote())return "HOP_UNAVAILABLE";
        if(action is "up" or "down" && (stayWalking || !behaviorPreferences.WalkEnabled))return "WALK_LOCK";
        if(action is "teleport" or "perch-taskbar" or "lay-taskbar" or "perch-window" or "lay-window" && stayTeleport)return "TELEPORT_LOCK";
        return "";
    }
    private bool RequiresBodyMode(string action)=>
        CapriBodySequencePolicy.TryWire(action,out _) ||
        (CapriAvatarCommandPolicy.TryId(action,out var command) && command.Mode==CapriAvatarCommandMode.Body);

    // Only ACE avatar actions may request this transition. PC/window permissions remain independent.
    private string BodyModeTransitionBlock(string action)
    {
        if(AceMode()!=CapriAvatarCommandMode.Face)return "MODE_NOT_FACE";
        if(!MoodSessionActive || pendingCharacterSwitch!=null || closing)return "CAPRI_INACTIVE";
        if(!aceEnabled)return "CONTROL_OFF";
        if(aceModeActionPending.HasValue)return "MODE_TRANSITION_PENDING";
        if(CapriBodySequencePolicy.TryWire(action,out var steps))
        {
            foreach(var step in steps)
            {
                if(step.Id=="hop" && !CanPlayCapriEmote())return "HOP_UNAVAILABLE";
                if(step.Id is "up" or "down" && (stayWalking || !behaviorPreferences.WalkEnabled))return "WALK_LOCK";
                if(step.Id is "teleport" or "perch-taskbar" or "lay-taskbar" or "perch-window" or "lay-window" && stayTeleport)return "TELEPORT_LOCK";
            }
        }
        else
        {
            if(action=="hop" && !CanPlayCapriEmote())return "HOP_UNAVAILABLE";
            if(action is "up" or "down" && (stayWalking || !behaviorPreferences.WalkEnabled))return "WALK_LOCK";
            if(action is "teleport" or "perch-taskbar" or "lay-taskbar" or "perch-window" or "lay-window" && stayTeleport)return "TELEPORT_LOCK";
        }
        if(aceBodyPlan!=null || acePossessionPending.HasValue || acePossessionAttaching.HasValue || aceWindowOperation.HasValue)
            return "AVATAR_ACTION_ACTIVE";
        if(AceBusy())return "MODE_OR_ACTIVITY";
        if(CapriBodySequencePolicy.TryWire(action,out _))return "";
        if(!CapriAvatarCommandPolicy.TryId(action,out var command))return "INVALID";
        return CapriAvatarCommandPolicy.Block(command,CapriAvatarCommandMode.Body,aceEnabled,true,false);
    }

    // Face commands may request the reverse transition, but only from a settled
    // ordinary Body mode. Possessed mode keeps its explicit release workflow.
    private string FaceModeTransitionBlock(string action)
    {
        if(AceMode()!=CapriAvatarCommandMode.Body)return "MODE_NOT_BODY";
        if(!MoodSessionActive || pendingCharacterSwitch!=null || closing)return "CAPRI_INACTIVE";
        if(!aceEnabled)return "CONTROL_OFF";
        if(aceModeActionPending.HasValue)return "MODE_TRANSITION_PENDING";
        if(aceBodyPlan!=null || acePossessionPending.HasValue || acePossessionAttaching.HasValue || aceWindowOperation.HasValue)
            return "AVATAR_ACTION_ACTIVE";
        if(voicePhase!="idle" || guiMicCaptureActive || pendingMicRequestId!=null)return "VOICE_BUSY";
        if(AceBusy())return "MODE_OR_ACTIVITY";
        if(!CanShowLiveFace())return "FACE_UNAVAILABLE";
        return "";
    }

    private string? TryQueueFaceModeAction(string action,string source)
    {
        if(!CapriAceFacePolicy.TryId(action,out _))return null;
        if(AceMode()==CapriAvatarCommandMode.Face)return null;
        if(AceMode()!=CapriAvatarCommandMode.Body)return "BLOCKED · MODE_NOT_BODY";
        string block=FaceModeTransitionBlock(action);
        if(block.Length!=0)return "BLOCKED · "+block;
        long now=Environment.TickCount64;
        aceModeActionPending=(action,source,CapriAvatarCommandMode.Face,
            now+Math.Clamp(modeOptions.TotalMs+10000,15000,60000));
        ClearAceFace("NEW_COMMAND");
        mischief.Cancel(now,"avatar-mode-transition");
        StopMischiefCue();
        string status=ShowLiveFace(CapriFacePreferences.Load(FindProjectRoot()).Payload);
        if(!exclusiveFace || liveFace is not {IsDisposed:false})
        {
            aceModeActionPending=null;
            return "NOT_STARTED · transisi ke Floating Face gagal: "+status;
        }
        return "QUEUED · MODE_TRANSITION · Capri beralih ke Floating Face; ekspresi dimulai setelah wajah siap.";
    }

    private string? TryQueueBodyModeAction(string action,string source)
    {
        if(AceMode()!=CapriAvatarCommandMode.Face || !RequiresBodyMode(action))return null;
        string block=BodyModeTransitionBlock(action);
        if(block.Length!=0)return "BLOCKED · "+block;
        long now=Environment.TickCount64;
        aceModeActionPending=(action,source,CapriAvatarCommandMode.Body,now+Math.Clamp(modeOptions.TotalMs+10000,15000,60000));
        ClearAceFace("NEW_COMMAND");
        mischief.Cancel(now,"avatar-mode-transition");
        StopMischiefCue();
        RequestBodyMode();
        if(!exclusiveFace || !modeReturning)
        {
            aceModeActionPending=null;
            return "NOT_STARTED · transisi ke Body tidak dapat dimulai.";
        }
        return "QUEUED · MODE_TRANSITION · Capri beralih ke Body; aksi dimulai setelah transisi selesai.";
    }

    private void TickAceModeAction()
    {
        if(aceModeActionPending is not { } pending)return;
        long now=Environment.TickCount64;
        string? cancel=null;
        if(now>=pending.Deadline)cancel="TRANSITION_TIMEOUT";
        else if(!MoodSessionActive || closing || pendingCharacterSwitch!=null || !aceEnabled)cancel="CONTEXT_CHANGED";
        else if(pending.Target==CapriAvatarCommandMode.Body)
        {
            if(AceMode()==CapriAvatarCommandMode.Face)
            {
                if(!modeReturning)cancel="TRANSITION_ABORTED";
                else return;
            }
            else if(AceMode()!=CapriAvatarCommandMode.Body || exclusiveFace)cancel="MODE_CHANGED";
            else if(AceBusy())cancel="ACTIVITY_CHANGED";
        }
        else
        {
            if(!exclusiveFace || liveFace is not {IsDisposed:false} || modeReturning)cancel="TRANSITION_ABORTED";
            else if(!modeBodyCleared || !liveFace.Visible || now-modeStartedAt<modeOptions.TotalMs)return;
            else if(AceMode()!=CapriAvatarCommandMode.Face)cancel="MODE_CHANGED";
            else if(AceBusy())cancel="ACTIVITY_CHANGED";
        }
        if(cancel!=null)
        {
            aceModeActionPending=null;
            aceLastResult=pending.Action+" · "+pending.Source+" · CANCELLED · "+cancel;
            if(!closing && MoodSessionActive)ShowSurfaceHint(aceLastResult);
            return;
        }
        aceModeActionPending=null;
        string result=RunAceLocalAction(pending.Action,pending.Source);
        aceLastResult=pending.Action+" · "+pending.Source+" · "+result;
        chatPanel?.ShowLocalAvatarVoiceResult("/avatar "+pending.Action,result);
        ShowSurfaceHint(result);
    }

    private string BeginAceLocalAction(string action,string source)
    {
        if(action=="stop")CancelAceSpeechAction("dihentikan pengguna");
        if(!CapriAceActionVoicePolicy.SpeechFirst(action))
            return AceLocalFeedback(RunAceLocalAction(action,source),action);
        if(aceSpeechAction!=null)return "Aku masih menunggu respons suara untuk aksi sebelumnya.";
        string block=SpeechActionBlock(action);
        if(block.Length!=0)return AceLocalFeedback("BLOCKED · "+block,action);
        if(action=="body" && AceMode()==CapriAvatarCommandMode.Body)
            return AceLocalFeedback(RunAceLocalAction(action,source),action);
        int variant=aceFeedbackVariant++;
        string mode=AceResponseMode();
        string proposed=action.StartsWith("plan:",StringComparison.Ordinal)?"QUEUED · speech-first":"STARTED · speech-first";
        var context=AceFeedbackContext();
        var feedback=CapriAceActionVoicePolicy.SelectContextual(proposed,action,variant,mode,context.Mood,context.Enabled);
        if(feedback.Cue.Length==0)
        {
            string actual=RunAceLocalAction(action,source);
            var result=CapriAceActionVoicePolicy.SelectContextual(actual,action,variant,mode,context.Mood,context.Enabled);
            aceLocalFeedback=result.Cue.Length==0?null:(result.Cue,Environment.TickCount64+125000);
            return result.Text;
        }
        string id="acevoice-"+Guid.NewGuid().ToString("N");
        aceLocalFeedback=null;
        aceSpeechAction=new SpeechAction(id,action,source,feedback.Text,AceMode(),Environment.TickCount64+60000);
        if(!SpeakAceAction(feedback.Cue,id))
        {
            aceSpeechAction=null;
            return "Audio belum tersedia. Aksi belum dijalankan; coba lagi atau pilih Silent.";
        }
        return feedback.Text;
    }
    private void ReceiveAceSpeechOutcome(string id,string outcome)
    {
        if(aceSpeechAction is not { } p || p.Id!=id || !CapriAceActionVoicePolicy.AudioOutcome(outcome))return;
        if(outcome!="completed"){CancelAceSpeechAction("audio "+outcome);return;}
        aceSpeechAction=p with {Outcome=outcome};
    }
    private void TickAceSpeechAction()
    {
        if(aceSpeechAction is not { } p)return;
        long now=Environment.TickCount64;
        if(now>=p.Deadline || !MoodSessionActive || closing || pendingCharacterSwitch!=null || !aceEnabled ||
            AceMode()!=p.Mode || voicePhase is "recording" or "confirming" || guiMicCaptureActive ||
            dragging || pcControl.HasSession || gestureProcess.IsRunning)
        {CancelAceSpeechAction("konteks berubah atau waktu tunggu habis");return;}
        if(p.Outcome!="completed" || voicePhase!="idle")return;
        string block=SpeechActionBlock(p.Action);
        if(block.Length!=0){CancelAceSpeechAction(block);return;}
        if(!CapriAceActionVoicePolicy.CanStartAfterSpeech(p.Id,p.Id,p.Outcome,true,true,now,p.Deadline))return;
        aceSpeechAction=null;
        string actual=RunAceLocalAction(p.Action,p.Source);
        if(CapriAceActionVoicePolicy.Local(actual,p.Action)!="action-received")
        {
            string reply=CapriAceActionVoicePolicy.SelectLocal(actual,p.Action,0,"silent").Text;
            chatPanel?.CompleteLocalAvatarPossession(p.Receipt,reply);
            ShowSurfaceHint(reply);
        }
        // No second acknowledgement: the voice has already finished.
    }
    private int aceResponsePreviewVariant;
    private string AceResponseMode()=>CapriAceResponsePreferences.Load(FindProjectRoot());
    private string AceLocalFeedback(string result,string action)
    {
        var context=AceFeedbackContext();
        var feedback=CapriAceActionVoicePolicy.SelectContextual(result,action,aceFeedbackVariant++,AceResponseMode(),context.Mood,context.Enabled);
        aceLocalFeedback=feedback.Cue.Length==0?null:(feedback.Cue,Environment.TickCount64+125000);
        return feedback.Text;
    }
    private void TickAceLocalFeedback()
    {
        if(!aceLocalFeedback.HasValue)return;
        var pending=aceLocalFeedback.Value;
        if(!MoodSessionActive || closing || pendingCharacterSwitch!=null || Environment.TickCount64>=pending.Expires)
        {aceLocalFeedback=null;return;}
        if(!voiceReady || voicePhase!="idle" || AceBusy() || aceFaceCache!=null || aceBodyPlan!=null ||
            aceVoicePending.HasValue || acePossessionPending.HasValue || acePossessionAttaching.HasValue ||
            aceWindowOperation.HasValue)return;
        if(!CapriAceActionVoicePolicy.AllowsCue(AceResponseMode(),pending.Cue)){aceLocalFeedback=null;return;}
        if(SpeakAceAction(pending.Cue))aceLocalFeedback=null;
    }
    private string? TryAvatarChat(string text)
    {
        if(CapriLivingControlPolicy.TryParse(text,out var livingControl))
            return LivingCommand(livingControl);
        ClearAceVisual();
        CancelAceSpeechAction("perintah baru");
        aceLocalFeedback=null; // do not speak a stale acknowledgement after a new owner turn
        ClearAceBulkVoice();
        // CUI: exact owner-typed addressed gesture commands stay local.
        // Never expose camera start/stop authority to model/tool output.
        string? screen = TryCapriScreenChat(text);
        if (screen != null) return screen;
        string? gesture = CapriCapabilityIntentPolicy.GestureAction(text);
        if (gesture != null)
        {
            aceChoiceOpen=false;
            if (closing || packId != "capri-desktop" || characterName != "Capri" ||
                chatPanel is not { IsDisposed: false, Visible: true })
                return "Gesture hanya tersedia saat chat Capri aktif.";
            return gesture switch
            {
                "start" => RequestCapriGestureStart(),
                "stop" => gestureProcess.Stop(),
                "status" => gestureProcess.Status,
                _ => null
            };
        }
        string choiceText=CapriAceNaturalPolicy.Addressed(text)?text.Trim()[6..].Trim():text;
        if(aceChoiceOpen && (choiceText.Trim().ToLowerInvariant().TrimEnd('.','!') is "batal" or "batalkan" or "cancel"))
        {aceChoiceOpen=false;aceWindowList=Array.Empty<CapriAceWindow>();aceWindowListAt=-1;return AceResultFeedback("cancelled","Pemilihan jendela dibatalkan.");}
        if(aceChoiceOpen && CapriAceNaturalPolicy.TryChoice(choiceText,out int number))
        {
            if(!aceEnabled || !MoodSessionActive){aceChoiceOpen=false;return "Pemilihan jendela sudah dibatalkan.";}
            if(!CapriAcePossessionPolicy.ListFresh(Environment.TickCount64,aceWindowListAt))
            {aceChoiceOpen=false;return AceResultFeedback("unverified","Daftar jendelanya sudah kedaluwarsa. Minta daftar baru, ya.");}
            if(number<1 || number>aceWindowList.Length)
                {return AceResultFeedback("choose","Pilih nomor 1 sampai "+aceWindowList.Length+" dari daftar tadi, ya.");}
            return ExecuteAcePossession("possess-index:"+number,"chat");
        }
        // A new topic dismisses the contextual prompt; bare numbers outside
        // that prompt are ordinary conversation, not executable commands.
        aceChoiceOpen=false;
        bool addressed=CapriAceNaturalPolicy.Addressed(text);
        bool slashCommand=CapriAceNaturalPolicy.ExplicitAvatar(text);
        bool possessed=AceMode()==CapriAvatarCommandMode.Possessed;
        if(!addressed && !slashCommand)
        {
            if(CapriAceNaturalPolicy.KnownAvatar(text,possessed))return CapriAceNaturalPolicy.PrefixReminder;
            return null; // preserve ordinary chat and CIAE routing
        }
        if(!slashCommand && text.TrimEnd().EndsWith("?",StringComparison.Ordinal))return null;
        if(CapriAceWindowControlPolicy.TryParse(text,out var windowWire) &&
            CapriAceWindowControlPolicy.TryWire(windowWire,out var windowAction,out var windowApp) &&
            (possessed || text.TrimStart().StartsWith("/avatar window:",StringComparison.OrdinalIgnoreCase) ||
             windowApp=="current" || CapriAceWindowControlPolicy.IsBulkScope(windowApp) || CapriAceWindowControlPolicy.IsGeometry(windowAction)))
            return ExecuteAceWindow(windowWire,"chat");
        // Outside possession, retain CIAE's ordinary named-window routing.
        // A known misspelling of Notepad must not turn into force-kill advice.
        if(AceMode()!=CapriAvatarCommandMode.Possessed &&
            CapriAceWindowControlPolicy.TryParse(text,out var typoWire) &&
            CapriAceWindowControlPolicy.TryWire(typoWire,out _,out var typoApp) && typoApp=="notepad" &&
            System.Text.RegularExpressions.Regex.IsMatch(text,@"\b(notpad|noteped)\b",System.Text.RegularExpressions.RegexOptions.IgnoreCase))
        {return AceResultFeedback("no-target","Maksudmu Notepad? Tampilkan jendelanya dulu, atau gunakan nama Notepad untuk perintah kontrol PC biasa.");}
        string natural=CapriAceNaturalPolicy.Normalize(text);
        string? Parse(string input)
        {
            if(CapriAcePossessionPolicy.TryParse(input,out var target)) return ExecuteAcePossession(target,"chat");
            if(CapriAceFacePolicy.TryParse(input,out var face)) return BeginAceLocalAction(face.Id,"chat");
            if(CapriBodySequencePolicy.TryParse(input,out var steps)) return BeginAceLocalAction(CapriBodySequencePolicy.Wire(steps),"chat");
            if(!CapriAvatarCommandPolicy.TryParse(input,out var command,out bool slash))
                return slash ? "Perintah avatar itu belum kukenal. Ketik /avatar untuk melihat katalog." : null;
            return BeginAceLocalAction(command.Id,"chat");
        }
        return Parse(text) ?? (natural!=text?Parse(natural):null);
    }
    private string AceSettingsCommand(string command)
    {
        if(command=="ace-status") return AceStatus();
        if(command=="ace-bulk-mode-status" || command.StartsWith("ace-bulk-mode:",StringComparison.Ordinal))return AceBulkSettings(command);
        if(command=="ace-response-status")return AceResponseMode();
        if(command=="ace-response-context")
        {
            var context=AceFeedbackContext();
            return context.Enabled?"Mood: "+context.Mood+" · Gaya: "+CapriAceActionVoicePolicy.MoodStyle(context.Mood,true):
                "Mood OFF · Gaya netral";
        }
        if(command.StartsWith("ace-response-mode:",StringComparison.Ordinal))
        {
            string mode=command["ace-response-mode:".Length..];
            if(!CapriAceResponsePreferences.Valid(mode))return "INVALID";
            if(!MoodSessionActive || closing || pendingCharacterSwitch!=null)return "CAPRI_INACTIVE";
            if(!CapriAceResponsePreferences.Save(FindProjectRoot(),mode))return "SAVE_FAILED";
            StopLiving("mode respons berubah");
            CancelAceSpeechAction("mode respons berubah");
            aceLocalFeedback=null; // a mode change cancels undispatched old acknowledgements
            ClearAceBulkVoice();
            aceResponsePreviewVariant=0;
            return mode;
        }
        if(command is "ace-response-preview:expression" or "ace-response-preview:result")
        {
            if(!MoodSessionActive || closing || pendingCharacterSwitch!=null)return "CAPRI_INACTIVE";
            string mode=AceResponseMode();
            var context=AceFeedbackContext();
            var feedback=command.EndsWith(":expression",StringComparison.Ordinal)
                ?CapriAceActionVoicePolicy.SelectContextual("STARTED · preview","dance",aceResponsePreviewVariant++,mode,context.Mood,context.Enabled)
                :CapriAceActionVoicePolicy.SelectLocal("BLOCKED · CONTROL_OFF","dance",0,mode);
            if(feedback.Cue.Length==0)return "Teks: "+feedback.Text+"\r\nAudio: diam (sesuai mode). Tidak ada aksi.";
            if(AceBusy() || aceSpeechAction!=null || aceLocalFeedback.HasValue || aceVoicePending.HasValue || aceBodyPlan!=null ||
                aceWindowOperation.HasValue || acePossessionPending.HasValue || acePossessionAttaching.HasValue)
                return "Teks: "+feedback.Text+"\r\nAudio: Capri sibuk; coba preview lagi. Tidak ada aksi.";
            bool sent=SpeakAceAction(feedback.Cue);
            return "Teks: "+feedback.Text+"\r\nAudio: "+(sent?"permintaan playback dikirim":"belum tersedia")+". Tidak ada aksi.";
        }
        if(command.StartsWith("ace-visual-",StringComparison.Ordinal))return AceVisualSettings(command);
        if(command.StartsWith("ace-living-",StringComparison.Ordinal))return AceLivingSettings(command);
        if(command=="ace-window-enable")return AceWindowPermission(true);
        if(command=="ace-window-disable")return AceWindowPermission(false);
        if(command=="ace-enable")
        {
            if(!MoodSessionActive || pendingCharacterSwitch!=null) return "CAPRI_INACTIVE";
            if(!CapriAvatarControlPreferences.Save(FindProjectRoot(),true)) return "SAVE_FAILED · izin tidak berubah.";
            aceEnabled=true;return AceStatus();
        }
        if(command=="ace-disable")
        {
            if(!CapriAvatarControlPreferences.Save(FindProjectRoot(),false)) return "SAVE_FAILED · izin tidak berubah.";
            aceModeActionPending=null;
            StopAceVisualActivity(Environment.TickCount64);
            aceChoiceOpen=false;aceVoiceWindowTarget=null;
            CancelAceSpeechAction("izin dicabut");
            ClearAceMonitorList();CancelAceWindowObservation("CONTROL_OFF");AbortAcePossession("CONTROL_OFF");possessionSelectAt=-1;aceWindowList=Array.Empty<CapriAceWindow>();aceWindowListAt=-1;
            ClearAceFace("CONTROL_OFF");CancelAcePlan("CONTROL_OFF",true);aceEnabled=false;aceVoicePending=null;aceLocalFeedback=null;acePriorityUntil=-1;return AceStatus();
        }
        if(command=="ace-possession-list") return ExecuteAcePossession("possess-list","settings");
        if(command.StartsWith("ace-possession:",StringComparison.Ordinal)) return ExecuteAcePossession(command["ace-possession:".Length..],"settings");
        if(command.StartsWith("ace-sequence:",StringComparison.Ordinal))
            return CapriBodySequencePolicy.TryParse(command["ace-sequence:".Length..],out var plan) ?
                StartAcePlan(plan,"settings"):"INVALID · sequence.";
        if(command.StartsWith("ace-preview:",StringComparison.Ordinal))
            return ExecuteAvatarCommand(command["ace-preview:".Length..],"settings");
        return "INVALID";
    }
    private bool AceBusy()
    {
        var c=AieLocalContext();
        return AceBulkActive || possessionBodyReturnPending || c.VoiceBusy || c.GestureActive || c.DesktopTaskActive || c.Dragging ||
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
        if(CapriLivingControlPolicy.ValidWire(id))return Finish(LivingCommand(id));
        if(CapriAceWindowControlPolicy.TryWire(id,out _,out _))return ExecuteAceWindow(id,source);
        if(CapriAcePossessionPolicy.TryWire(id)) return ExecuteAcePossession(id,source);
        if((acePossessionPending.HasValue || acePossessionAttaching.HasValue) && id is not ("stop" or "help" or "status")) return Finish("BLOCKED · POSSESSION_PENDING");
        if(CapriAceFacePolicy.TryId(id,out var face))
        {
            string? faceTransition=TryQueueFaceModeAction(id,source);
            return Finish(faceTransition??ExecuteAceFace(face,source));
        }
        if(!CapriAvatarCommandPolicy.TryId(id,out var command)) return Finish("INVALID");
        if(aceBodyPlan!=null && source!="sequence" && id is not ("stop" or "status" or "help")) return Finish("BLOCKED · SEQUENCE_ACTIVE");
        if(aceModeActionPending.HasValue && id is not ("stop" or "status" or "help")) return Finish("BLOCKED · MODE_TRANSITION_PENDING");
        var mode=AceMode();
        bool session=MoodSessionActive && pendingCharacterSwitch==null && !closing;
        string? transition=TryQueueBodyModeAction(id,source);
        if(transition!=null)return Finish(transition);
        string block=CapriAvatarCommandPolicy.Block(command,mode,aceEnabled,session,
            id is "help" or "status" or "stop" ? false : AceBusy());
        if(block.Length!=0) return Finish("BLOCKED · "+block);
        if(id=="help") return CapriAvatarCommandPolicy.Help()+"\r\n\r\nFLOATING FACE\r\n"+CapriAceFacePolicy.Help()+"\r\n\r\nPOSSESSION & WINDOW\r\n"+CapriCommandSuggestionPolicy.Guide("possession")+"\r\n"+CapriCommandSuggestionPolicy.Guide("window")+"\r\n\r\nContoh natural: Settings > Avatar Control > Command Guide. Perintah window memerlukan target dan izin sesuai tindakan.";
        if(id=="status") return AceStatus();
        if(id=="stop")
        {
            capriSfx.Stop();
            LivingCommand("living-stop");
            StopAceVisualActivity(Environment.TickCount64);
            aceLocalFeedback=null;aceChoiceOpen=false;aceWindowList=Array.Empty<CapriAceWindow>();aceWindowListAt=-1;aceVoiceWindowTarget=null;
            CancelAceSpeechAction("dihentikan pengguna");
            aceModeActionPending=null;
            ClearAceMonitorList();CancelAceWindowObservation("USER_STOP");AbortAcePossession("USER_STOP");ClearAceFace("USER_STOP");CancelAcePlan("USER_STOP",true);aceVoicePending=null;acePriorityUntil=-1;
            mischief.Cancel(Environment.TickCount64,"avatar-command-stop");StopMischiefCue();
            possessionBodyReturnPending=false;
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
        ClearAceFace("NEW_COMMAND");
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
        long priorReaction=reactionStartedAt;
        RunEmoteAction(id=="hop"?CompanionBehavior.CapriPlayfulEvent:id,avatarCommand:true);
        if(id=="hop" && reactionStartedAt!=priorReaction && behavior.IsCapriPlayfulActive(Environment.TickCount64))
            PlayCapriSfx("hop");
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
            !CapriAvatarCommandPolicy.VoiceId(id) || !(CapriAvatarCommandPolicy.TryId(action,out _) || CapriAceFacePolicy.TryId(action,out _) || CapriAcePossessionPolicy.TryWire(action) || CapriAceWindowControlPolicy.TryWire(action,out _,out _) || CapriBodySequencePolicy.TryWire(action,out _) || CapriLivingControlPolicy.ValidWire(action))
            || !aceVoiceSeen.Add(id)) return;
        aceVoiceHistory.Enqueue(id);
        while(aceVoiceHistory.Count>64) aceVoiceSeen.Remove(aceVoiceHistory.Dequeue());
        ClearAceVisual();
        ClearAceBulkVoice();
        CancelAceSpeechAction("perintah suara baru");
        if(aceVoicePending.HasValue) {ShowSurfaceHint("Avatar command sebelumnya masih menunggu.");return;}
        aceVoiceWindowTarget=null;
        if(CapriAceWindowControlPolicy.TryWire(action,out _,out var app) && !CapriAceWindowControlPolicy.IsBulkScope(app) && CurrentAceWindow(out var current))aceVoiceWindowTarget=current;
        aceVoicePending=(id,action,Environment.TickCount64+6000);
    }
    private void TickAceVoice()
    {
        TickAceSpeechAction();
        TickAceModeAction();
        if(!MoodSessionActive) {aceModeActionPending=null;ClearAceVisual();aceChoiceOpen=false;aceVoiceWindowTarget=null;ClearAceMonitorList();CancelAceWindowObservation("SESSION_INACTIVE");CancelAcePossession("SESSION_INACTIVE");aceWindowList=Array.Empty<CapriAceWindow>();aceWindowListAt=-1;ClearAceFace("SESSION_INACTIVE");CancelAcePlan("SESSION_INACTIVE",false);aceVoicePending=null;aceLocalFeedback=null;acePriorityUntil=-1;return;}
        if(!aceVoicePending.HasValue) {TickAceLocalFeedback();return;}
        var p=aceVoicePending.Value;
        if(!MoodSessionActive || pendingCharacterSwitch!=null || closing)
        {aceVoicePending=null;return;}
        if(Environment.TickCount64>=p.Expires)
        {aceVoicePending=null;aceLastResult=p.Action+" · voice · EXPIRED";return;}
        if(voicePhase!="idle" || guiMicCaptureActive || pendingMicRequestId!=null) return;
        aceVoicePending=null;
        var expectedWindow=aceVoiceWindowTarget;aceVoiceWindowTarget=null;
        string result;
        if(CapriAceWindowControlPolicy.TryWire(p.Action,out _,out var app) && !CapriAceWindowControlPolicy.IsBulkScope(app) &&
            (!expectedWindow.HasValue || !CurrentAceWindow(out var current) || !CapriAcePossessionPolicy.Same(expectedWindow.Value,current)))
            result="Jendela yang kurasuki sudah berubah atau belum tersedia. Ucapkan perintahnya lagi setelah target siap.";
        else if(!CapriAcePossessionPolicy.TryWire(p.Action) && !CapriAceWindowControlPolicy.TryWire(p.Action,out _,out _))
            result=BeginAceLocalAction(p.Action,"voice");
        else result=ExecuteAvatarCommand(p.Action,"voice");
        chatPanel?.ShowLocalAvatarVoiceResult("/avatar "+p.Action,result);
        ShowSurfaceHint(result);
    }

    // A single local owner, with observed transitions rather than blind sleeps.
    private CapriBodyStep[]? aceBodyPlan;
    private int acePlanIndex;
    private long acePlanDeadline,aceStepDeadline,aceHoldUntil,aceRouteToken=-1,aceRouteCompleted=-1,acePoseToken=-1;
    private string acePlanStatus="IDLE",aceStepState="";
    private System.Drawing.Point aceStepOrigin;
    private bool aceWalkCompleted;
    private IntPtr aceTarget;
    private uint aceTargetPid,aceTargetThread;
    private System.Drawing.Rectangle aceTargetBounds;
    private bool AcePlanSafe()
    {
        var c=AieLocalContext();
        return aceEnabled && MoodSessionActive && !closing && pendingCharacterSwitch==null &&
            AceMode()==CapriAvatarCommandMode.Body && !c.VoiceBusy && !c.GestureActive &&
            !c.DesktopTaskActive && !c.Dragging && !c.FocusMode && !transit.Active && !dockExit.Active &&
            !headPatPulse.Active && !patEscape && !patVoiceOwned && !aieProbe.Active &&
            !CompanionWindowSurfaces.ForegroundIsFullscreen();
    }
    private string StartAcePlan(CapriBodyStep[] steps,string source)
    {
        string? transition=TryQueueBodyModeAction(CapriBodySequencePolicy.Wire(steps),source);
        if(transition!=null)return transition;
        if(aceBodyPlan!=null || acePossessionPending.HasValue || acePossessionAttaching.HasValue) return "BLOCKED · AVATAR_ACTION_ACTIVE";
        if(!AcePlanSafe() || AceBusy()) return "BLOCKED · MODE_OR_ACTIVITY";
        if(steps.Length<1 || steps.Length>CapriBodySequencePolicy.MaxSteps ||
            !Array.TrueForAll(steps,CapriBodySequencePolicy.Valid)) return "INVALID";
        mischief.Cancel(Environment.TickCount64,"avatar-sequence");StopMischiefCue();
        aceBodyPlan=(CapriBodyStep[])steps.Clone();acePlanIndex=0;
        aceStepState="";acePlanDeadline=Environment.TickCount64+CapriBodySequencePolicy.TotalTimeoutMs;
        acePlanStatus="QUEUED · 0/"+steps.Length+" · "+source;
        return acePlanStatus;
    }
    private void CancelAcePlan(string reason,bool cleanup)
    {
        if(aceBodyPlan==null) return;
        int total=aceBodyPlan.Length;
        // Only release the route or pose that belongs to this sequence.
        if(cleanup && !exclusiveFace && !dragging && !closing && MoodSessionActive)
        {
            if(aceStepState=="route" && aceRouteToken>=0 && sceneTeleportStartedAt==aceRouteToken) CancelSceneTeleport();
            if(aceStepState=="walk" && walk.Active) StopWalk();
            if(aceStepState=="hop") behavior.ClearReaction();
            if((aceStepState=="hold" || aceStepState=="transient") && scenePoseStartedAt==acePoseToken) StopScene(false);
        }
        aceBodyPlan=null;aceStepState="";aceTarget=IntPtr.Zero;
        aceRouteToken=aceRouteCompleted=acePoseToken=-1;
        acePlanStatus="CANCELLED · "+acePlanIndex+"/"+total+" · "+reason;
        aceLastResult=acePlanStatus;acePriorityUntil=Environment.TickCount64+1000;
    }
    private void AceStepDone()
    {
        if(aceBodyPlan==null)return;
        int total=aceBodyPlan.Length;
        acePlanIndex++;aceStepState="";aceTarget=IntPtr.Zero;
        aceRouteToken=aceRouteCompleted=acePoseToken=-1;
        if(acePlanIndex>=total)
        {
            aceBodyPlan=null;acePriorityUntil=Environment.TickCount64+1000;
            acePlanStatus="COMPLETED · "+total+"/"+total;
            aceLastResult=acePlanStatus;ShowSurfaceHint(acePlanStatus);
        }
        else acePlanStatus="RUNNING · "+acePlanIndex+"/"+total;
    }
    private bool AceTargetStillValid()
    {
        if(aceTarget!=IntPtr.Zero)
            return CompanionWindowSurfaces.TryPossessionTarget(aceTarget,out uint pid,out uint thread,out var bounds) &&
                   pid==aceTargetPid && thread==aceTargetThread && bounds==aceTargetBounds;
        if(aceBodyPlan!=null && aceStepState=="route" && aceBodyPlan[acePlanIndex].Id=="cursor" &&
            sceneTeleportStartedAt==aceRouteToken)
        {
            var destination=new System.Drawing.Rectangle(sceneTeleportDestination,Size);
            var work=System.Windows.Forms.Screen.FromRectangle(destination).WorkingArea;
            return CapriMischiefMotionPolicy.Safe(work,destination,System.Windows.Forms.Control.MousePosition,
                ActualDockBounds(),ActualSettingsBounds());
        }
        return true;
    }
    private void TickAcePlan()
    {
        if(aceBodyPlan==null)return;
        long now=Environment.TickCount64;
        if(!AcePlanSafe()) {CancelAcePlan("ACTIVITY_CHANGED",true);return;}
        if(now>=acePlanDeadline) {CancelAcePlan("TOTAL_TIMEOUT",true);return;}
        var step=aceBodyPlan[acePlanIndex];
        if(aceStepState.Length>0)
        {
            if(now>=aceStepDeadline) {CancelAcePlan("STEP_TIMEOUT",true);return;}
            if(aceStepState=="cursor-select")
            {
                if(now<aceHoldUntil)return;
                var pointer=System.Windows.Forms.Control.MousePosition;
                var work=System.Windows.Forms.Screen.FromPoint(pointer).WorkingArea;
                if(stayTeleport || !CapriMischiefLandingPolicy.TryLanding(work,Size,pointer,ActualDockBounds(),ActualSettingsBounds(),out var at))
                {CancelAcePlan("NO_SAFE_CURSOR_LANDING",false);return;}
                BeginRandomSceneTeleport(ambient:false,fixedDestination:at,fixedPose:"floating");
                if(sceneTeleportStartedAt<0){CancelAcePlan("ROUTE_NOT_STARTED",false);return;}
                aceRouteToken=sceneTeleportStartedAt;aceStepState="route";return;
            }
            if(aceStepState=="select")
            {
                if(now<aceHoldUntil)return;
                var target=CompanionWindowSurfaces.ForegroundHandle();
                if(stayTeleport || !CompanionWindowSurfaces.TryPossessionTarget(target,out aceTargetPid,out aceTargetThread,out aceTargetBounds))
                {CancelAcePlan("TARGET_UNAVAILABLE",true);return;}
                string pose=step.Id=="perch-target"?"perch":"laydown";
                var screen=System.Windows.Forms.Screen.FromHandle(target);
                if(!CompanionWindowSurfaces.TryDropPlacement(target,screen,Size,PoseHeight(pose),
                    aceTargetBounds.Left+aceTargetBounds.Width/2,PoseOffset(pose,false),behaviorPreferences.WindowInset(pose),out var at))
                {CancelAcePlan("NO_SAFE_LEDGE",true);return;}
                aceTarget=target;
                BeginRandomSceneTeleport(ambient:false,fixedDestination:at,fixedPose:pose,fixedWindow:target);
                if(sceneTeleportStartedAt<0){CancelAcePlan("ROUTE_NOT_STARTED",true);return;}
                aceRouteToken=sceneTeleportStartedAt;aceStepState="route";aceStepDeadline=now+CapriBodySequencePolicy.StepTimeoutMs;return;
            }
            if(aceStepState=="route")
            {
                if(!AceTargetStillValid()){CancelAcePlan("TARGET_CHANGED",true);return;}
                if(sceneTeleportStartedAt==aceRouteToken)return;
                if(aceRouteCompleted!=aceRouteToken){CancelAcePlan("ROUTE_INTERRUPTED",true);return;}
                string expected=step.Id.StartsWith("perch-",StringComparison.Ordinal)?"perch":step.Id.StartsWith("lay-",StringComparison.Ordinal)?"laydown":"";
                if(expected.Length>0 && (scenePose!=expected || !sceneSeated ||
                    (aceTarget!=IntPtr.Zero && sceneWindow!=aceTarget)))
                {CancelAcePlan("LANDING_NOT_VERIFIED",true);return;}
                AceStepDone();return;
            }
            if(aceStepState=="hop")
            {
                if(behavior.IsCapriPlayfulActive(now))return;
                if(now<aceHoldUntil){CancelAcePlan("HOP_INTERRUPTED",true);return;}
                aceStepState="hop-cooldown";aceHoldUntil+=650;return;
            }
            if(aceStepState=="hop-cooldown")
            {
                if(now<aceHoldUntil)return;
                AceStepDone();return;
            }
            if(aceStepState=="walk")
            {
                if(walk.Active)return;
                if(!aceWalkCompleted || Location==aceStepOrigin){CancelAcePlan("MOVE_NOT_VERIFIED",true);return;}
                AceStepDone();return;
            }
            if(aceStepState=="transient")
            {
                if(now<aceHoldUntil && scenePoseStartedAt!=acePoseToken){CancelAcePlan("POSE_INTERRUPTED",true);return;}
                if(scenePoseStartedAt==acePoseToken && scenePose==step.Id)return;
                AceStepDone();return;
            }
            if(aceStepState=="hold")
            {
                if(scenePoseStartedAt!=acePoseToken || scenePose!=step.Id){CancelAcePlan("POSE_INTERRUPTED",true);return;}
                if(now<aceHoldUntil)return;
                StopScene(false);AceStepDone();return;
            }
        }
        if(AceBusy()){CancelAcePlan("BUSY",true);return;}
        aceStepDeadline=now+CapriBodySequencePolicy.StepTimeoutMs;
        aceStepOrigin=Location;acePlanStatus="RUNNING · "+(acePlanIndex+1)+"/"+aceBodyPlan.Length+" · "+step.Id;
        if(step.Id is "perch-target" or "lay-target")
        {
            if(stayTeleport){CancelAcePlan("TELEPORT_LOCK",false);return;}
            aceStepState="select";aceHoldUntil=now+3000;
            ShowSurfaceHint("Pilih jendela non-maximize dalam 3 detik.");return;
        }
        if(step.Id=="cursor")
        {
            aceStepState="cursor-select";aceHoldUntil=now+1500;
            ShowSurfaceHint("Arahkan mouse ke area aman dalam 1,5 detik.");return;
        }
        string result=ExecuteAvatarCommand(step.Id,"sequence");
        if(!(result.StartsWith("STARTED",StringComparison.Ordinal)||result.StartsWith("VERIFIED",StringComparison.Ordinal)))
        {CancelAcePlan(result,true);return;}
        if(step.Id=="hop"){aceStepState="hop";aceHoldUntil=reactionStartedAt+CompanionBehavior.CapriPlayfulDurationMs;return;}
        if(step.Id is "up" or "down"){aceWalkCompleted=false;aceStepState="walk";return;}
        if(sceneTeleportStartedAt>=0){aceRouteToken=sceneTeleportStartedAt;aceStepState="route";return;}
        if(step.Id is "wake" or "glitch")
        {
            acePoseToken=scenePoseStartedAt;aceHoldUntil=scenePoseStartedAt+(step.Id=="wake"?867:667);
            aceStepState="transient";return;
        }
        if(CapriBodySequencePolicy.Timed(step.Id))
        {
            int seconds=step.Seconds>0?step.Seconds:3;
            acePoseToken=scenePoseStartedAt;scenePoseUntil=-1;aceHoldUntil=now+seconds*1000L;
            aceStepDeadline=aceHoldUntil+2000;aceStepState="hold";return;
        }
        AceStepDone();
    }
}
