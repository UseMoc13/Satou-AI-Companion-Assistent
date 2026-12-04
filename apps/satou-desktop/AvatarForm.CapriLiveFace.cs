using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private CapriLiveFaceOverlay? liveFace;
    private System.Windows.Forms.Timer? liveFaceTimer;
    private bool exclusiveFace, modeReturning, modeBodyCleared, modePaintBody=true;
    private bool possessionBodyReturnPending;
    private long modeStartedAt;
    private byte modeFaceAlpha;
    private CapriTransformOptions modeOptions=CapriTransformOptions.Default;
    private string modeEffect="fade";
    private IntPtr possessionTarget;
    private uint possessionPid,possessionThread;
    private long possessionSelectAt=-1;
    private Rectangle possessionOriginalBounds;
    private bool possessionRedraw;
    private string possessionNotice="";
    private Rectangle[]? possessionFragments;
    private bool possessionFallback;
    private long possessionFxStarted=-1;
    private bool possessionFxExit;
    private string possessionFxEffect="fade";
    private byte possessionPaintAlpha=255;
    private bool possessionEntering;
    private DockTransitOverlay? possessionTravel;
    private Rectangle possessionTravelDestination;
    private IntPtr possessionTravelForeground;
    private Rectangle possessionTravelSource;
    private long possessionReleaseAt=-1;
    private bool possessionTravelIsExit;
    private bool possessionTravelVisibleFrame;
    private bool possessionRecoveryTravel;
    private Rectangle possessionLastAnchor;
    private Rectangle possessionCaptionArea;
    private long possessionAmbientNext=-1,possessionAmbientUntil=-1;
    private int possessionAmbientKind,possessionPeekStep;
    private int possessionLastAmbientDelay,possessedAmbientChoices,possessionLastAmbientChoice;
    private CapriMood possessionDelayMood=CapriMood.Calm,possessionChoiceMood=CapriMood.Calm;
    private CapriMood CurrentAmbientMood => CapriPossessionPolicy.AmbientMood(
        moodEngine.AmbientInfluence && MoodSessionActive && pendingCharacterSwitch==null,moodEngine.Dominant);
    private bool aceWindowReactions=true;
    // Session-local visual profiles. One real attachment and at most one
    // short-lived, non-activating, click-through afterimage.
    private string aceVisualProfile="off";
    private bool aceEchoEnabled;
    private long aceSettleAt=-1,aceSettlePreviewUntil=-1,aceEchoExpires=-1,aceEchoStarted=-1;
    private CapriAceWindow? aceEchoTarget,aceEchoOwner;
    private CapriLiveFaceOverlay? aceEchoSurface;
    private Rectangle aceEchoBounds;
    private string aceVisualLast="IDLE";
    private long aceVisualPauseUntil=-1;
    private CapriAceVisualPreferences CurrentAceVisualPreferences()=>new(aceVisualProfile,aceEchoEnabled,aceWindowReactions);
    private void ApplyAceVisualPreferences(CapriAceVisualPreferences preferences)
    {
        ClearAceVisual();ResetAceWindowReaction();
        aceVisualProfile=preferences.Profile;aceEchoEnabled=preferences.Echo;aceWindowReactions=preferences.Reactions;
    }
    private bool SaveAceVisualPreferences(CapriAceVisualPreferences preferences)
    {
        if(!CapriAceVisualPreferences.Save(FindProjectRoot(),preferences))return false;
        ApplyAceVisualPreferences(preferences);
        return true;
    }
    private void StopAceVisualActivity(long now)
    {
        ClearAceVisual();ResetAceWindowReaction();ClosePossessionBorder();
        possessionAmbientKind=possessionPeekStep=0;
        possessionAmbientNext=possessionAmbientUntil=-1;
        possessionRedraw=true;aceVisualPauseUntil=now+5000;
        aceVisualLast="STOPPED";
    }
    private void CloseAceVisualEcho()
    {
        var old=aceEchoSurface;aceEchoSurface=null;
        old?.Dispose();
        aceEchoTarget=aceEchoOwner=null;aceEchoExpires=aceEchoStarted=-1;aceEchoBounds=Rectangle.Empty;
    }
    private void ClearAceVisual()
    {
        if(aceSettleAt>=0)possessionRedraw=true;
        aceSettleAt=aceSettlePreviewUntil=-1;
        CloseAceVisualEcho();
    }
    private bool AceVisualSafe(long now)
    {
        return CapriPossessionPolicy.VisualAllowed(aceEnabled && now>=aceVisualPauseUntil && MoodSessionActive && !closing &&
                pendingCharacterSwitch==null,AceMode()==CapriAvatarCommandMode.Possessed,
            !AceBusy() && !AcePriority(now) && !aceWindowOperation.HasValue &&
                !aceVoicePending.HasValue && !aceLocalFeedback.HasValue && aceFaceCache==null &&
                actualMotionKind==CapriMischiefEvent.None && mischief.Active==CapriMischiefEvent.None,
            !possessionEntering && !possessionFxExit && possessionFxStarted<0 && possessionTravel==null &&
                possessionAmbientKind==0,
            liveFace is {Visible:true,IsDisposed:false} &&
                CapriPossessionPolicy.FullyExposed(liveFace.Size,possessionFragments) &&
                !System.Linq.Enumerable.Any(PossessionTravelUiCovers(),r=>r.IntersectsWith(liveFace.Bounds)),
            motionMode=="static");
    }
    private string AceVisualStatus()=>
        $"Elastic profile: {aceVisualProfile} · Echo: {(aceEchoEnabled?"ON":"OFF")} (tersimpan)\r\n"+
        $"Settle: {(aceSettleAt>=0?"ACTIVE":aceSettlePreviewUntil>=0?"QUEUED":"IDLE")} · "+
        $"Echo surface: {(aceEchoSurface!=null?1:0)}/1 · {aceVisualLast}";
    private string AceVisualSettings(string command)
    {
        if(command=="ace-visual-status")return AceVisualStatus();
        if(!MoodSessionActive || closing || pendingCharacterSwitch!=null)return "CAPRI_INACTIVE";
        if(command.StartsWith("ace-visual-profile:",StringComparison.Ordinal))
        {
            string profile=command["ace-visual-profile:".Length..];
            if(!CapriPossessionPolicy.VisualProfile(profile))return "INVALID";
            if(!SaveAceVisualPreferences(CurrentAceVisualPreferences() with {Profile=profile}))return "SAVE_FAILED · pengaturan tidak berubah.";
        }
        else if(command is "ace-visual-echo-on" or "ace-visual-echo-off")
        {
            if(!SaveAceVisualPreferences(CurrentAceVisualPreferences() with {Echo=command=="ace-visual-echo-on"}))return "SAVE_FAILED · pengaturan tidak berubah.";
        }
        else if(command=="ace-visual-defaults")
        {
            if(!SaveAceVisualPreferences(CapriAceVisualPreferences.Default))return "SAVE_FAILED · pengaturan tidak berubah.";
        }
        else if(command=="ace-visual-stop")StopAceVisualActivity(Environment.TickCount64);
        else if(command=="ace-visual-preview-settle")
        {
            if(!aceEnabled || AceMode()!=CapriAvatarCommandMode.Possessed || aceVisualProfile=="off")return "Aktifkan Avatar Control, Possessed dan profil Soft/Bouncy.";
            ClearAceVisual();aceSettlePreviewUntil=Environment.TickCount64+CapriPossessionPolicy.VisualPreviewWaitMs;
            aceVisualLast="PREVIEW QUEUED · tutup Settings, tampilkan target, dan tunggu idle.";
        }
        else if(command=="ace-visual-preview-echo")
        {
            if(!aceEchoEnabled || !aceEnabled || !acePreviousWindow.HasValue || !CurrentAceWindow(out var owner))
                return "Aktifkan Echo dan lakukan transfer antara dua jendela terlebih dahulu.";
            ClearAceVisual();QueueAceVisualEcho(acePreviousWindow.Value,owner,Environment.TickCount64);
            aceVisualLast="PREVIEW QUEUED · tutup Settings, tampilkan kedua jendela.";
        }
        else return "INVALID";
        return AceVisualStatus();
    }
    private void QueueAceVisualEcho(CapriAceWindow source,CapriAceWindow owner,long now)
    {
        CloseAceVisualEcho();
        if(!aceEchoEnabled || motionMode=="static" || source.Handle==owner.Handle)return;
        aceEchoTarget=source;aceEchoOwner=owner;aceEchoExpires=now+CapriPossessionPolicy.VisualPreviewWaitMs;
        aceVisualLast="ECHO QUEUED";
    }
    private Rectangle? TickAceVisual(long now,Bitmap eyes,Bitmap lips)
    {
        if(!aceEnabled || !MoodSessionActive || closing || pendingCharacterSwitch!=null ||
            motionMode=="static" || possessionTarget==IntPtr.Zero)
        {ClearAceVisual();return null;}
        bool safe=AceVisualSafe(now);
        if(aceSettlePreviewUntil>=0)
        {
            if(now>=aceSettlePreviewUntil){aceSettlePreviewUntil=-1;aceVisualLast="PREVIEW EXPIRED";}
            else if(safe && settingsPanel is not {Visible:true})
            {aceSettlePreviewUntil=-1;aceSettleAt=now;aceVisualLast="SETTLE PREVIEW";}
        }
        Rectangle? settle=null;
        if(aceSettleAt>=0)
        {
            possessionRedraw=true; // includes final baseline frame
            if(!safe || now-aceSettleAt>=CapriPossessionPolicy.VisualSettleMs)
            {aceSettleAt=-1;aceVisualLast="SETTLE END";}
            else settle=CapriPossessionPolicy.VisualSettle(liveFace!.Size,now-aceSettleAt,aceVisualProfile);
        }
        if(aceEchoTarget is not { } target || aceEchoOwner is not { } owner)return settle;
        if(!aceEchoEnabled || now>=aceEchoExpires || !CurrentAceWindow(out var current) ||
            !CapriAcePossessionPolicy.Same(owner,current))
        {CloseAceVisualEcho();aceVisualLast="ECHO EXPIRED/CHANGED";return settle;}
        if(!safe || settingsPanel is {Visible:true} || settle.HasValue)
        {
            if(aceEchoStarted>=0){CloseAceVisualEcho();aceVisualLast="ECHO INTERRUPTED";}
            return settle;
        }
        if(!CompanionWindowSurfaces.TryAceWindow(target.Handle,out var actual) ||
            !CapriAcePossessionPolicy.Same(target,actual) || !PossessionBounds(actual.Bounds,out var bounds) ||
            !CapriPossessionPolicy.VisualEchoSafe(bounds,liveFace!.Bounds,Screen.FromRectangle(bounds).WorkingArea,
                CompanionWindowSurfaces.RestOcclusionRects(actual.Handle,bounds).Length==0,
                !System.Linq.Enumerable.Any(PossessionTravelUiCovers(),r=>r.IntersectsWith(bounds))))
        {
            if(aceEchoStarted>=0){CloseAceVisualEcho();aceVisualLast="ECHO OCCLUDED";}
            return settle;
        }
        if(aceEchoStarted>=0 && bounds!=aceEchoBounds)
        {CloseAceVisualEcho();aceVisualLast="ECHO TARGET MOVED";return settle;}
        try
        {
            if(aceEchoStarted<0)
            {
                aceEchoStarted=now;aceEchoBounds=bounds;
                aceEchoSurface=new CapriLiveFaceOverlay(bounds,true);
                aceVisualLast="ECHO ACTIVE";
                Program.LogDesktopLifecycle("ace-visual-echo-start");
            }
            long elapsed=now-aceEchoStarted;
            if(elapsed>=CapriPossessionPolicy.VisualEchoMs)
            {CloseAceVisualEcho();aceVisualLast="ECHO COMPLETE";return settle;}
            byte alpha=CapriPossessionPolicy.VisualEchoAlpha(elapsed);
            if(alpha>0)
            {
                if(!aceEchoSurface!.Present(eyes,lips,alpha,"fade"))
                {CloseAceVisualEcho();aceVisualLast="ECHO RENDER FAILED";return settle;}
                if(!aceEchoSurface.Visible)aceEchoSurface.Show(this);
            }
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            System.ComponentModel.Win32Exception or System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        {CloseAceVisualEcho();aceVisualLast="ECHO UNAVAILABLE";}
        return settle;
    }
    private Rectangle aceReactionBounds;
    private bool aceReactionFocused;
    private string aceReactionPending="";
    private long aceReactionChangedAt=-1,aceReactionNext=-1;
    private void ResetAceWindowReaction()
    {aceReactionBounds=Rectangle.Empty;aceReactionFocused=false;aceReactionPending="";aceReactionChangedAt=-1;aceReactionNext=-1;}
    private int TickAceWindowReaction(long now,bool allowed)
    {
        if(!aceWindowReactions || now<aceVisualPauseUntil || !aceEnabled || !MoodSessionActive || !allowed ||
            AceBusy() || aceWindowOperation.HasValue || acePossessionPending.HasValue || acePossessionAttaching.HasValue ||
            aceSpeechAction!=null || aceVoicePending.HasValue || aceLocalFeedback.HasValue)
        {aceReactionBounds=Rectangle.Empty;aceReactionPending="";aceReactionChangedAt=-1;return 0;}
        bool focused=CompanionWindowSurfaces.ForegroundHandle()==possessionTarget;
        string change=CapriAcePossessionPolicy.WindowReaction(aceReactionBounds,possessionBorderWindow,aceReactionFocused,focused);
        aceReactionBounds=possessionBorderWindow;aceReactionFocused=focused;
        if(change.Length!=0){aceReactionPending=change;aceReactionChangedAt=now;return 0;}
        if(aceReactionPending.Length==0 || possessionAmbientKind!=0 ||
            !CapriAcePossessionPolicy.ReactionReady(now,aceReactionChangedAt,aceReactionNext))return 0;
        if(aceVisualProfile!="off" && aceReactionPending is ("move" or "resize") && AceVisualSafe(now))
        {
            aceSettleAt=now;aceVisualLast="ELASTIC REACTION";
            aceReactionPending="";aceReactionChangedAt=-1;
            aceReactionNext=now+CapriAcePossessionPolicy.ReactionCooldownMs;
            possessionAmbientNext=-1;
            return 0; // elastic motion takes priority over the existing ambient reaction
        }
        int kind=CapriAcePossessionPolicy.ReactionKind(aceReactionPending,modeOptions.MultiEye,modeOptions.Peek,modeOptions.BorderGlitch);
        aceReactionPending="";aceReactionChangedAt=-1;
        if(kind!=0){aceReactionNext=now+CapriAcePossessionPolicy.ReactionCooldownMs;Program.LogDesktopLifecycle("ace-living-window-reaction-"+kind);}
        return kind;
    }
    private Rectangle possessionBorderWindow;
    private Rectangle[]? possessionBorderEdges;
    private readonly System.Collections.Generic.Dictionary<Rectangle,CapriPossessionBorderOverlay> possessionBorderSurfaces=new();

    private void ClosePossessionBorder()
    {
        foreach(var surface in possessionBorderSurfaces.Values) surface.Dispose();
        possessionBorderSurfaces.Clear();
        possessionBorderEdges=null;
    }

    private bool TickPossessionBorder(long elapsed)
    {
        if(possessionTarget==IntPtr.Zero || liveFace==null ||
            (CompanionWindowSurfaces.ForegroundIsFullscreen() &&
             CompanionWindowSurfaces.ForegroundHandle()!=possessionTarget)) return false;
        var edges=CapriPossessionPolicy.BorderStrips(possessionBorderWindow,possessionCaptionArea);
        if(edges.Length==0) return false;
        if(possessionBorderEdges!=null && !System.Linq.Enumerable.SequenceEqual(possessionBorderEdges,edges))
            return false; // cancel rather than churn native DIBs during resize/drag
        possessionBorderEdges=edges;
        var own=PossessionTravelUiCovers();
        try
        {
            foreach(var edge in edges)
            {
                var covers=new System.Collections.Generic.List<Rectangle>(
                    CompanionWindowSurfaces.RestOcclusionRects(possessionTarget,edge));
                foreach(var rect in own)
                {
                    var clip=Rectangle.Intersect(rect,edge);
                    if(clip.Width>0 && clip.Height>0)
                    { clip.Offset(-edge.Left,-edge.Top); covers.Add(clip); }
                }
                var faceClip=Rectangle.Intersect(liveFace.Bounds,edge);
                if(faceClip.Width>0 && faceClip.Height>0)
                { faceClip.Offset(-edge.Left,-edge.Top); covers.Add(faceClip); }
                var fragments=CapriPossessionPolicy.VisibleFragments(edge.Size,covers.ToArray());
                if(fragments.Length==0)
                {
                    if(possessionBorderSurfaces.TryGetValue(edge,out var hidden)) hidden.Hide();
                    continue;
                }
                if(!possessionBorderSurfaces.TryGetValue(edge,out var surface))
                {
                    surface=new CapriPossessionBorderOverlay(edge);
                    possessionBorderSurfaces.Add(edge,surface);
                }
                if(!surface.Present(elapsed,modeOptions.EffectiveBorder.EffectiveDetail(modeOptions.Intensity),fragments,modeOptions.EffectiveBorder)) return false;
                if(!surface.Visible) surface.Show(this);
            }
            return true;
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            System.ComponentModel.Win32Exception or System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        { return false; }
    }
    private CapriFaceCaptionOptions measuredCaptionOptions;
    private CapriFaceCaptionOptions ActiveLiveCaption => CapriPossessionPolicy.ActiveCaption(possessionTarget!=IntPtr.Zero,liveCaptionOptions,modeOptions.PossessedCaption);

    private void TickPossessionAmbient(long now)
    {
        bool allowed=CapriPossessionPolicy.AmbientAllowed(possessionTarget!=IntPtr.Zero,
            !possessionEntering && possessionFxStarted<0 && possessionReleaseAt<0,
            voicePhase=="idle",liveFace!=null && CapriPossessionPolicy.FullyExposed(liveFace.Size,possessionFragments),motionMode=="static");
        allowed=allowed && now>=aceVisualPauseUntil;
        var tuning=modeOptions.EffectiveBorder;
        int next=possessionAmbientKind;
        int reaction=TickAceWindowReaction(now,allowed);
        int count=CapriPossessionPolicy.AmbientCount(modeOptions.MultiEye,modeOptions.Peek,modeOptions.BorderGlitch);
        if(!allowed || count==0 || aceSettleAt>=0 || aceEchoSurface!=null)
        { next=0; possessionAmbientNext=possessionAmbientUntil=-1; }
        else if(next!=0 && now>=possessionAmbientUntil)
        { next=0; possessionAmbientNext=-1; }
        else if(next==0)
        {
            if(reaction!=0)
            {
                next=reaction;possessionAmbientNext=-1;
                possessionAmbientUntil=now+CapriPossessionPolicy.AmbientDuration(next,tuning);
                possessionLastAmbientChoice=next;
                if(possessedAmbientChoices<int.MaxValue)possessedAmbientChoices++;
            }
            else if(possessionAmbientNext<0)
            {
                possessionDelayMood=CurrentAmbientMood;
                int span=(tuning.MaxSeconds-tuning.MinSeconds)*1000+1;
                int first=sceneRandom.Next(span);
                int second=CapriPossessionPolicy.AmbientDelayBiased(possessionDelayMood) ? sceneRandom.Next(span) : first;
                possessionLastAmbientDelay=CapriPossessionPolicy.MoodAmbientDelay(tuning,possessionDelayMood,first,second);
                possessionAmbientNext=now+possessionLastAmbientDelay;
            }
            else if(now>=possessionAmbientNext)
            {
                possessionChoiceMood=CurrentAmbientMood;
                int tickets=CapriPossessionPolicy.AmbientMoodTickets(modeOptions.MultiEye,modeOptions.Peek,modeOptions.BorderGlitch,possessionChoiceMood);
                next=CapriPossessionPolicy.ChooseMoodAmbient(modeOptions.MultiEye,modeOptions.Peek,modeOptions.BorderGlitch,
                    possessionChoiceMood,sceneRandom.Next(tickets));
                possessionLastAmbientChoice=next;
                if(possessedAmbientChoices<int.MaxValue) possessedAmbientChoices++;
                possessionAmbientUntil=now+CapriPossessionPolicy.AmbientDuration(next,tuning);
            }
        }
        if(next==3)
        {
            if(!TickPossessionBorder(now-(possessionAmbientUntil-tuning.DurationMs)))
            { next=0; possessionAmbientNext=possessionAmbientUntil=-1; ClosePossessionBorder(); }
        }
        else if(possessionBorderEdges!=null) ClosePossessionBorder();
        int direction=liveFace!=null && CapriPossessionPolicy.Center(liveFace.Bounds).X<
            CapriPossessionPolicy.Center(possessionCaptionArea).X ? -1 : 1;
        int step=next==2 ? CapriPossessionPolicy.PeekStep(now-(possessionAmbientUntil-CapriPossessionPolicy.AmbientHoldMs),direction) : 0;
        if(next!=possessionAmbientKind || step!=possessionPeekStep)
        { possessionAmbientKind=next; possessionPeekStep=step; possessionRedraw=true; }
    }

    private void PossessionTravelLog(string code,bool exiting)
    {
        Program.LogDesktopLifecycle("aie-possession-"+(exiting ? "exit-" : "entry-")+code);
    }

    private void ClosePossessionTravel(string reason="reset")
    {
        var old=possessionTravel;
        possessionTravel=null;
        possessionRecoveryTravel=false;
        if(old!=null)
        {
            PossessionTravelLog("travel-"+reason,possessionTravelIsExit);
            old.Dispose();
        }
        possessionTravelDestination=possessionTravelSource=Rectangle.Empty;
        possessionTravelForeground=IntPtr.Zero;
        possessionTravelVisibleFrame=possessionTravelIsExit=false;
    }

    private void BeginPossessionTravel(Rectangle from,Rectangle to,bool sourceVisible,bool exposed,bool safe,bool manualExit=false)
    {
        ClosePossessionTravel();
        string style=DockTransitPolicy.RandomTeleportStyle(behaviorPreferences,packId);
        string skip=CapriPossessionPolicy.TravelEligibility(motionMode=="static",style,
            sourceVisible,exposed,safe,from,to,manualExit);
        if(skip.Length!=0) { PossessionTravelLog("skip-"+skip,manualExit); return; }
        possessionTravelIsExit=manualExit;
        possessionTravelVisibleFrame=false;
        var start=CapriPossessionPolicy.Center(from);
        var end=CapriPossessionPolicy.Center(to);
        try
        {
            var screen=SystemInformation.VirtualScreen;
            if(DockTransitPolicy.BoundsFor(start,end,screen,DockTransitPolicy.OverlayPadding(style)).IsEmpty)
            { PossessionTravelLog("skip-corridor",manualExit); return; }
            possessionTravel=new DockTransitOverlay(start,end,screen,packId,style,behaviorPreferences,true);
            possessionTravelDestination=to;
            possessionTravelForeground=CompanionWindowSurfaces.ForegroundHandle();
            possessionTravelSource=from;
            if(possessionTravel.SetProgress(0,PossessionTravelUiCovers()))
            {
                possessionTravel.Show();
                PossessionTravelLog("travel-start-"+style,manualExit);
                if(start==end) PossessionTravelLog("local-gather-reform",manualExit);
            }
            else ClosePossessionTravel("preflight-failed");
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            System.ComponentModel.Win32Exception or System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        { PossessionTravelLog("renderer-exception",manualExit); ClosePossessionTravel("renderer-failed"); }
    }

    private Rectangle[] PossessionTravelUiCovers()
    {
        var covers=new System.Collections.Generic.List<Rectangle>();
        foreach(Form? form in new Form?[]{settingsPanel,chatPanel,capriComposer,capriAnswerBox,capriHoverBar,dock})
            if(form is {Visible:true,IsDisposed:false}) covers.Add(form.Bounds);
        return covers.ToArray();
    }

    private void TickPossessionTravel(long now,Rectangle destination,bool exposed,Rectangle? source=null)
    {
        if(possessionTravel==null) return;
        float progress=possessionFxStarted<0 ? 1f : possessionRecoveryTravel
            ? CapriPossessionPolicy.RecoveryProgress(now-possessionFxStarted,modeOptions.PhaseMs)
            : CapriPossessionPolicy.SynchronizedProgress(now-possessionFxStarted,modeOptions.PhaseMs,possessionFxExit);
        bool safe=possessionTravelIsExit
            ? CapriPossessionPolicy.ExitRouteSafe(CompanionWindowSurfaces.ForegroundIsFullscreen(),
                possessionTarget!=IntPtr.Zero && CompanionWindowSurfaces.ForegroundHandle()==possessionTarget)
            : exposed;
        string cancel=CapriPossessionPolicy.TravelCancellation(safe,
            destination==possessionTravelDestination,!source.HasValue || source.Value==possessionTravelSource,
            possessionTravelIsExit || CompanionWindowSurfaces.ForegroundHandle()==possessionTravelForeground,progress>=1f);
        if(cancel.Length!=0) { ClosePossessionTravel(cancel); return; }
        if(!possessionTravel.SetProgress(progress,PossessionTravelUiCovers()))
        { ClosePossessionTravel("frame-failed"); return; }
        if(!possessionTravelVisibleFrame && progress>0f)
        {
            possessionTravelVisibleFrame=true;
            PossessionTravelLog(possessionFxExit ? "gather-frame-submitted" : "arrival-frame-submitted",
                possessionTravelIsExit);
        }
    }

    private void StartPossessionEffect(long now,bool exiting,string? chosen=null)
    {
        ClearAceVisual();
        ClosePossessionBorder();
        possessionAmbientKind=possessionPeekStep=0;
        possessionAmbientNext=possessionAmbientUntil=-1;
        possessionFxStarted=now;
        possessionFxExit=exiting;
        sfxPossessionRevealUntil=exiting?-1:now+Math.Min(10000,modeOptions.TotalMs+500);
        if(exiting)PlayCapriSfx("possession-vanish");
        possessionFxEffect=chosen ?? CapriAvatarModePolicy.ResolveEffect(modeOptions.Effect,
            modeOptions.Effect=="random" ? sceneRandom.Next(3) : 0);
        possessionRedraw=true;
        CloseLiveSubtitle();
    }

    private void ResetPossession(bool preserveTravel=false)
    {
        ClearAceVisual();
        ResetAceWindowReaction();
        possessionTarget=IntPtr.Zero;
        possessionPid=possessionThread=0;
        possessionSelectAt=-1;
        possessionReleaseAt=-1;
        possessionOriginalBounds=Rectangle.Empty;
        possessionLastAnchor=Rectangle.Empty;
        possessionCaptionArea=Rectangle.Empty;
        possessionBorderWindow=Rectangle.Empty;
        ClosePossessionBorder();
        possessionAmbientNext=possessionAmbientUntil=-1;
        possessionAmbientKind=possessionPeekStep=0;
        possessionLastAmbientDelay=possessedAmbientChoices=possessionLastAmbientChoice=0;
        possessionDelayMood=possessionChoiceMood=CapriMood.Calm;
        possessionRedraw=false;
        possessionNotice="";
        possessionFragments=null;
        possessionFallback=false;
        possessionFxStarted=-1;
        possessionFxExit=false;
        possessionFxEffect="fade";
        possessionPaintAlpha=255;
        possessionEntering=false;
        sfxPossessionRevealUntil=-1;
        if(!preserveTravel) ClosePossessionTravel();
    }

    private string BeginPossessionSelection()
    {
        StopMischiefCue();
        if(possessionTarget!=IntPtr.Zero) return "Lepaskan target sebelumnya terlebih dahulu.";
        if(possessionFxStarted>=0) return "Tunggu efek transisi wajah selesai.";
        if(!exclusiveFace || liveFace is not {Visible:true,IsDisposed:false} ||
            !CapriAvatarModePolicy.CanRefresh(Environment.TickCount64-modeStartedAt,modeReturning,
                modeFaceAlpha,true,modeOptions.PhaseMs) || !CanShowLiveFace())
            return "Aktifkan Floating Face dan tunggu sampai idle.";
        possessionSelectAt=Environment.TickCount64+CapriPossessionPolicy.SelectDelayMs;
        possessionNotice="";
        return "Pilih jendela aplikasi biasa dalam 3 detik. Hanya jendela foreground yang diikat.";
    }

    private string ReleasePossession()
    {
        if(possessionReleaseAt>=0) return LiveFaceStatus();
        // Only a settled attached face gets a deferred animated exit.
        // Explicit cancellation and target-loss recovery remain immediate.
        if(possessionTarget!=IntPtr.Zero && liveFace is {IsDisposed:false} &&
            !possessionEntering && !possessionFxExit && possessionFxStarted<0 &&
            settingsPanel is {Visible:true,IsDisposed:false})
        {
            possessionReleaseAt=Environment.TickCount64+CapriPossessionPolicy.ReleaseSettleMs;
            settingsPanel.Hide();
            ClosePossessionBorder();
            possessionAmbientNext=possessionAmbientUntil=-1;
            possessionAmbientKind=possessionPeekStep=0;
            possessionRedraw=true;
            CloseLiveSubtitle();
            PossessionTravelLog("settings-hidden-release-queued",true);
            return LiveFaceStatus();
        }
        return StartPossessionRelease();
    }

    private string StartPossessionRelease()
    {
        PossessionTravelLog("release-request",true);
        if(possessionTarget==IntPtr.Zero || liveFace is not {IsDisposed:false})
            return ReleasePossessionToFace("manual");
        if(possessionEntering) return ReleasePossessionToFace("entry-cancelled");
        if(possessionFxExit) return LiveFaceStatus();
        // Do not jump from a partially revealed frame back to full alpha.
        if(possessionFxStarted>=0) return ReleasePossessionToFace("manual");
        if(!CompanionWindowSurfaces.TryPossessionTarget(possessionTarget,out uint pid,out uint thread,out var window) ||
            !CapriPossessionPolicy.SameTarget(possessionPid,possessionThread,pid,thread) ||
            !PossessionBounds(window,out var departure))
            return ReleasePossessionToFace(CompanionWindowSurfaces.PossessionTargetMinimized(possessionTarget,possessionPid,possessionThread)
                ? "target-minimized" : "target-lost");
        if(!TryPossessionReturnBounds(out var destination))
            return ReleasePossessionToFace("manual");
        bool exposed=CapriPossessionPolicy.ManualTravelSource(departure.Size,
            CompanionWindowSurfaces.RestOcclusionRects(possessionTarget,departure));
        long now=Environment.TickCount64;
        ClosePossessionTravel();
        StartPossessionEffect(now,true);
        // Settings may hide the face itself; it must not veto an explicit
        // release route. Clip the route against our own UI instead.
        BeginPossessionTravel(departure,destination,exposed,true,
            CapriPossessionPolicy.ExitRouteSafe(CompanionWindowSurfaces.ForegroundIsFullscreen(),
                CompanionWindowSurfaces.ForegroundHandle()==possessionTarget),manualExit:true);
        return LiveFaceStatus();
    }

    private string ReleasePossessionToFace(string reason)
    {
        possessionSelectAt=-1;
        possessionReleaseAt=-1;
        PossessionTravelLog("release-"+reason,true);
        if(possessionTarget==IntPtr.Zero)
        { possessionNotice="Pemilihan dibatalkan."; return LiveFaceStatus(); }
        if(liveFace==null || liveFace.IsDisposed)
        { StopLiveFace("possession-surface-lost"); return LiveFaceStatus(); }
        if(!TryPossessionReturnBounds(out var original))
        { StopLiveFace("possession-release-no-space"); return LiveFaceStatus(); }
        string? exitEffect=possessionFxExit ? possessionFxEffect : null;
        bool animateMinimize=reason=="target-minimized" &&
            CapriPossessionPolicy.AnimateTargetLoss(true,possessionEntering,possessionFxExit && possessionTravel!=null);
        var recoverySource=possessionEntering ? Rectangle.Empty : possessionLastAnchor;
        bool keepTravel=(reason=="manual" || reason=="target-minimized") && possessionFxExit && !possessionEntering &&
            possessionTravel!=null && original==possessionTravelDestination;
        if(reason=="manual" || reason=="target-minimized")
            PossessionTravelLog(keepTravel ? "handoff-route-kept" : "handoff-no-route",true);
        ResetPossession(keepTravel);
        if(keepTravel) possessionTravelVisibleFrame=false;
        possessionFallback=true;
        possessionNotice=reason=="manual" ? "" : "Target dilepas; kembali ke Floating Face.";
        liveFace.Hide();
        liveFace.Location=original.Location;
        liveFace.TopMost=TopMost;
        possessionRedraw=true;
        if(reason=="manual" || animateMinimize || keepTravel)
        {
            long now=Environment.TickCount64;
            StartPossessionEffect(now,false,exitEffect);
            if((animateMinimize || reason=="manual") && !keepTravel && !recoverySource.IsEmpty)
            {
                // A real minimize removes the HWND before its departure can
                // render. Recall the energy from the last validated anchor,
                // without bringing back a face on the vanished window.
                BeginPossessionTravel(recoverySource,original,true,true,
                    !CompanionWindowSurfaces.ForegroundIsFullscreen(),manualExit:true);
                possessionRecoveryTravel=possessionTravel!=null;
                if(possessionRecoveryTravel) PossessionTravelLog("detached-recall",true);
            }
            TickPossessionTravel(now,original,true);
        }
        CloseLiveSubtitle();
        Program.LogDesktopLifecycle("aie-possession-release");
        return LiveFaceStatus();
    }

    private bool TryPossessionReturnBounds(out Rectangle original)
    {
        original=possessionOriginalBounds;
        if(liveFace==null) return false;
        var work=Screen.FromRectangle(original).WorkingArea;
        var dockBounds=dock is {Visible:true} ? dock.Bounds : Rectangle.Empty;
        if(work.Contains(original) && !original.IntersectsWith(dockBounds)) return true;
        return CapriFaceExpressionPolicy.TryLiveBounds(work,liveFace.Width,0,
            Rectangle.Empty,dockBounds,out original) && original.Size==liveFace.Size;
    }

    private bool PossessionBounds(Rectangle target,out Rectangle bounds) =>
        CapriPossessionPolicy.TryBounds(target,Screen.FromRectangle(target).WorkingArea,
            liveFace!.Size,dock is {Visible:true} ? dock.Bounds : Rectangle.Empty,out bounds);

    private void AttachPossession(IntPtr candidate,uint pid,uint thread,Rectangle destination,long now)
    {
        ClearAceFace("POSSESSION_START");
        StopMischiefCue();
        possessionOriginalBounds=liveFace!.Bounds;
        possessionLastAnchor=destination;
        possessionTarget=candidate;
        possessionFallback=false;
        possessionPid=pid; possessionThread=thread;
        possessionNotice="";
        possessionEntering=true;
        StartPossessionEffect(now,true);
        BeginPossessionTravel(liveFace.Bounds,destination,liveFace.Visible,true,
            CompanionWindowSurfaces.ForegroundHandle()==candidate);
        CloseLiveSubtitle();
        Program.LogDesktopLifecycle("aie-possession-attach");
    }

    private void AttachTransferredPossession(CapriAceWindow target,Rectangle destination,Rectangle original,
        Rectangle source,bool route,long now)
    {
        // Transfer has a dedicated reveal path: do not try to render the
        // new target's face at an old, potentially covered source anchor.
        if(route && liveFace!.Visible)PlayCapriSfx("possession-vanish");
        liveFace!.Hide();
        liveFace.Location=destination.Location;liveFace.TopMost=true;
        possessionOriginalBounds=original;possessionLastAnchor=destination;
        possessionTarget=target.Handle;possessionPid=target.Pid;possessionThread=target.Thread;
        possessionFallback=false;possessionEntering=false;possessionNotice="";
        StartPossessionEffect(now,false);
        if(route)
        {
            BeginPossessionTravel(source,destination,true,true,true);
            possessionRecoveryTravel=possessionTravel!=null;
        }
        // If source/route is hidden or unsafe, reveal at destination only.
        // The existing clipping and guard still apply on every frame.
        possessionRedraw=true;
        Program.LogDesktopLifecycle(possessionRecoveryTravel?"ace-transfer-teleport-route":"ace-transfer-destination-reveal");
    }

    private bool TickPossession(long now)
    {
        if(liveFace==null) return false;
        if(AceBulkDetached && HoldAceBulkDeparture())return false;
        if(CapriPossessionPolicy.ReleaseReady(possessionReleaseAt,now))
        {
            possessionReleaseAt=-1;
            StartPossessionRelease();
            if(liveFace==null || liveFace.IsDisposed) return false;
            // Release may use a fresh phase clock; sample on the next tick.
            return false;
        }
        if(possessionSelectAt>=0 && now>=possessionSelectAt)
        {
            possessionSelectAt=-1;
            IntPtr candidate=CompanionWindowSurfaces.ForegroundHandle();
            if(modeReturning || !CanShowLiveFace(allowFullscreen:true) ||
                !CompanionWindowSurfaces.TryPossessionTarget(candidate,out uint pid,out uint thread,out var targetBounds) ||
                !PossessionBounds(targetBounds,out var destination) ||
                CompanionWindowSurfaces.RestOcclusionRects(candidate,destination).Length!=0)
                possessionNotice="Target ditolak: pilih jendela normal yang cukup besar dan tidak tertutup.";
            else
            {
                AttachPossession(candidate,pid,thread,destination,now);
            }
        }
        if(possessionFxStarted>=0 && !possessionFxExit &&
            CapriPossessionPolicy.RevealFinished(now-possessionFxStarted,modeOptions.PhaseMs,possessionRecoveryTravel))
        {
            // Time keeps advancing even while the surface is covered.
            // On exposure restore the full face without replaying the reveal.
            possessionFxStarted=-1;
            possessionRedraw=true;
        }
        if(possessionTarget==IntPtr.Zero)
        {
            // When a minimized/closed target exposes a different fullscreen
            // app, keep the floating mode alive but do not overlay that app.
            if(possessionFallback && CompanionWindowSurfaces.ForegroundIsFullscreen())
            {
                ClosePossessionTravel("fullscreen-fallback");
                if(liveFace.Visible) liveFace.Hide();
                CloseLiveSubtitle();
                possessionRedraw=true;
                return false;
            }
            possessionFallback=false;
            TickPossessionTravel(now,liveFace.Bounds,true);
            return true;
        }
        if(!CompanionWindowSurfaces.TryPossessionTarget(possessionTarget,out uint currentPid,out uint currentThread,out var window) ||
            !CapriPossessionPolicy.SameTarget(possessionPid,possessionThread,currentPid,currentThread) ||
            !PossessionBounds(window,out var bounds))
        {
            if(HoldAceBulkDeparture())return false;
            bool minimized=CompanionWindowSurfaces.PossessionTargetMinimized(possessionTarget,possessionPid,possessionThread);
            ReleasePossessionToFace(minimized ? "target-minimized" : "target-lost");
            return false;
        }
        possessionLastAnchor=bounds;
        possessionBorderWindow=window;
        possessionCaptionArea=CapriPossessionPolicy.CaptionArea(window,Screen.FromRectangle(window).WorkingArea);
        if(possessionEntering)
        {
            var sourceWork=Screen.FromRectangle(liveFace.Bounds).WorkingArea;
            bool sourceSafe=sourceWork.Contains(liveFace.Bounds) &&
                !(dock is {Visible:true} && liveFace.Bounds.IntersectsWith(dock.Bounds));
            if(!sourceSafe) { liveFace.Hide(); ClosePossessionTravel(); }
            TickPossessionTravel(now,bounds,
                CompanionWindowSurfaces.RestOcclusionRects(possessionTarget,bounds).Length==0,liveFace.Bounds);
            if(sourceSafe && !CapriPossessionPolicy.EffectFrame(now-possessionFxStarted,modeOptions.PhaseMs,true).Finished)
                return true; // gather and dissolve overlap at source
            liveFace.Hide();
            liveFace.Location=bounds.Location;
            liveFace.TopMost=true;
            possessionEntering=false;
            StartPossessionEffect(now,false,possessionFxEffect);
            // Keep the already-running path across the hidden relocation.
        }
        var covers=new System.Collections.Generic.List<Rectangle>(
            CompanionWindowSurfaces.RestOcclusionRects(possessionTarget,bounds));
        foreach(Form? form in new Form?[]{settingsPanel,chatPanel,capriComposer,capriAnswerBox,capriHoverBar})
        {
            if(form is not {Visible:true,IsDisposed:false}) continue;
            var intersection=Rectangle.Intersect(bounds,form.Bounds);
            if(intersection.Width<=0 || intersection.Height<=0) continue;
            intersection.Offset(-bounds.Left,-bounds.Top);
            covers.Add(intersection);
        }
        var fragments=CapriPossessionPolicy.VisibleFragments(bounds.Size,covers.ToArray());
        if(possessionFragments==null || !System.Linq.Enumerable.SequenceEqual(possessionFragments,fragments))
        {
            possessionFragments=fragments;
            possessionRedraw=true;
        }
        if(possessionFxExit)
        {
            if(TryPossessionReturnBounds(out var returnBounds))
                TickPossessionTravel(now,returnBounds,true,bounds);
            else ClosePossessionTravel("return-bounds-invalid");
        }
        else TickPossessionTravel(now,bounds,CapriPossessionPolicy.FullyExposed(bounds.Size,fragments));
        if(possessionFxExit && possessionFxStarted>=0 &&
            CapriPossessionPolicy.EffectFrame(now-possessionFxStarted,modeOptions.PhaseMs,true).Finished)
        {
            if(fragments.Length==0 || liveFace.Bounds!=bounds) liveFace.Hide();
            ReleasePossessionToFace("manual");
            return false;
        }
        if(fragments.Length==0)
        {
            TickPossessionAmbient(now); // reset idle FX even while fully hidden
            if(liveFace.Visible) liveFace.Hide();
            CloseLiveSubtitle();
            possessionRedraw=true;
            return false;
        }
        if(liveFace.Location!=bounds.Location)
        {
            liveFace.Location=bounds.Location;
            possessionRedraw=true;
        }
        return true;
    }
    private long sfxModeRevealUntil=-1,sfxPossessionRevealUntil=-1;
    private DockTransitOverlay? modeTravel;
    private string modeBodyClip="";
    private string modeBodyPose="idle";
    private int modeBodyFacing;
    private bool modeReturnPerch;
    private Point modeReturnPoint;
    private Rectangle modeReturnDockBounds;
    private int modeReturnLocalX;

    private bool TryModeDockSeat(out Point at,out int center)
    {
        at=Point.Empty; center=0;
        return CapriPhysicsActive && dock is {Visible:true,IsDisposed:false} &&
            desktopAnimations?.HasClip("perch")==true &&
            desktopAnimations.HasClip("perch_arrive") &&
            desktopAnimations.HasClip("perch_leave") &&
            CapriRecallLandingPolicy.TryDockSeat(dock.Bounds,Screen.FromControl(dock).Bounds,
                Size,PoseHeight("perch"),out at,out center);
    }

    private void PlanModeBodyReturn()
    {
        modeReturnPerch=false;
        modeReturnPoint=HomeLocation();
        if(!TryModeDockSeat(out var at,out int center) ||
            !CapriAvatarModePolicy.ChoosePerch(modeOptions.PerchChance,sceneRandom.Next(100),true)) return;
        modeReturnPerch=true;
        modeReturnPoint=at;
        modeReturnLocalX=center;
        modeReturnDockBounds=dock!.Bounds;
    }

    private bool ModePerchStillValid() =>
        modeReturnPerch && dock is {Visible:true,IsDisposed:false} &&
        dock.Bounds==modeReturnDockBounds &&
        TryModeDockSeat(out var at,out _) && at==modeReturnPoint;

    private void FinishModePerch()
    {
        // Install only after exclusiveFace is cleared, while the face is
        // already disposed and before normal body painting resumes.
        SetScenePose("perch",seated:true,onDock:true);
        if(sceneSeated && sceneOnDock && scenePose=="perch")
        {
            dockSeatLocalX=modeReturnLocalX;
            dockSeatPreviousBounds=dock!.Bounds;
            dockSeatLastMovedAt=-1;
            MarkPhysicsSeat(Environment.TickCount64);
            nextSurfaceCheck=Environment.TickCount64+180;
        }
        else
        {
            Location=HomeLocation();
            if(CapriPhysicsActive) capriGravity.LockFloating();
        }
    }

    private void CloseModeTravel()
    {
        var old=modeTravel;
        modeTravel=null;
        if(old!=null) old.Dispose();
    }

    private void BeginModeTravel(bool returning,Rectangle faceBounds)
    {
        CloseModeTravel();
        modeBodyClip="";
        modeBodyPose=returning ? (modeReturnPerch ? "perch" : "idle") : sceneSeated ? scenePose : "idle";
        modeBodyFacing=lastFacingDirection;
        if(motionMode=="static" || desktopAnimations==null || packId!="capri-desktop") return;
        string style=DockTransitPolicy.RandomTeleportStyle(behaviorPreferences,packId);
        if(returning && modeReturnPerch && dock!=null)
            modeBodyFacing=CapriPerchFacingPolicy.ResolveForScreenSeat(
                behaviorPreferences.CapriPerchDockFacingMode,Screen.FromControl(dock).Bounds,
                modeReturnPoint.X+Width/2,lastFacingDirection);
        if(style=="off")
        {
            if(returning && modeReturnPerch) modeBodyClip="perch";
            return;
        }
        modeBodyClip=CapriAvatarModePolicy.BodyTransitionClip(returning,modeBodyPose,desktopAnimations.HasClip);
        var faceAnchor=new Point(faceBounds.Left+faceBounds.Width/2,faceBounds.Top+faceBounds.Height/2);
        var home=returning ? modeReturnPoint : Location;
        var bodyAnchor=new Point(home.X+Width/2,home.Y+Height-Math.Max(24,(modeBodyPose=="perch" ? PoseHeight("perch") : avatarHeight)/2));
        if(!CapriAvatarModePolicy.TravelStyle(style)) return;
        Point from=returning ? faceAnchor : bodyAnchor;
        Point to=returning ? bodyAnchor : faceAnchor;
        try
        {
            var screen=SystemInformation.VirtualScreen;
            if(DockTransitPolicy.BoundsFor(from,to,screen,DockTransitPolicy.OverlayPadding(style)).IsEmpty) return;
            modeTravel=new DockTransitOverlay(from,to,screen,packId,style,behaviorPreferences,TopMost);
            if(modeTravel.SetProgress(0)) modeTravel.Show(); else CloseModeTravel();
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            System.ComponentModel.Win32Exception or System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        { CloseModeTravel(); }
    }

    private bool DrawModeBody(Graphics g,long now)
    {
        if(!exclusiveFace || !modePaintBody || desktopAnimations==null || modeBodyClip.Length==0) return false;
        string clip=modeBodyClip;
        bool seated=modeBodyPose is "perch" or "laydown";
        if(seated) clip=CapriSurfaceTeleportPolicy.RenderClip(clip,modeBodyFacing,desktopAnimations.HasClip);
        try
        {
            return desktopAnimations.Draw(g,clip,0L,
                seated ? ClipDisplayHeight(clip,modeBodyPose) : avatarHeight,Width,Height,
                flipHorizontal: seated ? CapriPerchFacingPolicy.FlipPerch(modeBodyFacing) :
                    AvatarWalkController.FlipStanding(modeBodyFacing),
                holdFrame: modeBodyClip=="perch" ? 0 : CapriAvatarModePolicy.BodyTransitionFrame(now-modeStartedAt,modeOptions.PhaseMs,modeReturning));
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        { return false; }
    }

    private void PrepareBodyReturn(bool planned=false)
    {
        if(!modeBodyCleared) return;
        Location=planned && ModePerchStillValid() ? modeReturnPoint : HomeLocation();
        if(CapriPhysicsActive) capriGravity.LockFloating();
        modeBodyCleared=false;
    }

    private string RequestBodyMode()
    {
        StopMischiefCue();
        if(!exclusiveFace) { StopLiveFace(); return LiveFaceStatus(); }
        if(modeReturning) return LiveFaceStatus();
        possessionSelectAt=-1;
        if(possessionBodyReturnPending) return "TRANSITION · keluar dari Possessed menuju Body Mode.";
        if(possessionTarget!=IntPtr.Zero || possessionFallback || possessionFxStarted>=0 || possessionTravel!=null)
        {
            // Preserve the verified possession exit/recovery choreography. The
            // face timer starts the ordinary body return only after it settles.
            possessionBodyReturnPending=true;
            if(possessionTarget!=IntPtr.Zero) ReleasePossession();
            return liveFace==null ? LiveFaceStatus() : "TRANSITION · keluar dari Possessed menuju Body Mode.";
        }
        if(Environment.TickCount64-modeStartedAt<modeOptions.TotalMs)
        { StopLiveFace("switch-cancelled"); return LiveFaceStatus(); }
        modeReturning=true;
        sfxModeRevealUntil=-1;
        PlayCapriSfx("mode-vanish");
        PlanModeBodyReturn();
        modeEffect=CapriAvatarModePolicy.ResolveEffect(modeOptions.Effect,modeOptions.Effect=="random" ? sceneRandom.Next(3) : 0);
        modeStartedAt=Environment.TickCount64;
        if(liveFace!=null) BeginModeTravel(true,liveFace.Bounds);
        CloseLiveSubtitle();
        return LiveFaceStatus();
    }
    private CapriLiveEyeFrames? liveEyeFrames;
    private CapriLiveSubtitleOverlay? liveSubtitle;
    private readonly CapriSpeechAccent speechAccent=new();
    private CapriFaceCaptionOptions liveCaptionOptions;
    private readonly CapriFaceCaptionPolicy liveCaption = new();
    private string shownCaption = "";
    private string measuredCaption = "";
    private int measuredCaptionWidth, measuredCaptionHeight;
    private long liveHappyPatUntil = -1;
    private long livePatPressAt = -1, livePatEscapeUntil = -1;
    private readonly CapriPatCaptionLease livePatCaption = new();
    private string lastLiveFaceStop = "";
    private bool liveCaptionBlocked;

    private void NoteLivePatCaptionRequest(string id,string text,long now)
    {
        if(liveFace != null && liveCaptionOptions.Enabled) livePatCaption.Request(id,text,now);
    }

    private void NoteLivePatCaptionAck(string id,string state,long now)
    {
        if(liveFace == null || !livePatCaption.Ack(id,state,now)) return;
        if(state is "done" or "cancelled")
        {
            liveCaption.Clear();
            CloseLiveSubtitle();
        }
    }

    private void NoteLiveHappyPat(long now)
    {
        if (liveFace != null && liveCaptionOptions.AutoExpression)
            liveHappyPatUntil = now + CapriFaceExpressionPolicy.PatHappyHoldMs;
    }

    private void CloseLiveSubtitle()
    {
        liveSubtitle?.Dispose(); liveSubtitle = null; shownCaption = "";
    }

    private void NoteLiveCaption(string id, string text, bool direct = false)
    {
        if (liveFace == null || (!liveCaptionOptions.Enabled && modeOptions.PossessedCaption?.Enabled!=true) ||
            voicePhase is not ("processing" or "speaking")) return;
        if (direct && livePatCaption.Owned(Environment.TickCount64)) return;
        if (direct) liveCaption.Direct(text); else liveCaption.Note(id,text);
    }

    private void ClearLiveCaption()
    {
        speechAccent.Reset();
        liveCaption.Clear();
        livePatCaption.Clear();
        liveCaptionBlocked=false;
        measuredCaption = ""; measuredCaptionWidth = measuredCaptionHeight = 0;
        CloseLiveSubtitle();
    }

    private void TickLiveSubtitle()
    {
        string captionText=livePatCaption.VisibleText(Environment.TickCount64,voicePhase);
        if (captionText.Length==0) captionText=liveCaption.Text;
        bool possessed=possessionTarget!=IntPtr.Zero;
        var activeCaption=ActiveLiveCaption;
        if (liveFace == null || !liveFace.Visible || possessionReleaseAt>=0 ||
            possessionFxStarted>=0 || (exclusiveFace && (modeReturning || modeFaceAlpha<255)) ||
            (possessed && (possessionEntering || possessionFragments is not {Length:>0})) ||
            voicePhase != "speaking" || !activeCaption.Enabled ||
            string.IsNullOrWhiteSpace(captionText))
        { liveCaptionBlocked=false; CloseLiveSubtitle(); return; }
        // Re-evaluate available space even if caption text is unchanged.
        string placement=possessed ? modeOptions.PossessedCaptionPlacement : "inherit";
        bool screenCaption=possessed && placement!="window";
        var anchor=possessed && placement=="inherit" ? possessionOriginalBounds : liveFace.Bounds;
        var work=possessed && placement=="window" ? possessionCaptionArea : Screen.FromRectangle(anchor).WorkingArea;
        // Screen-level subtitles deliberately float above ordinary windows,
        // but not unrelated fullscreen applications or Capri controls.
        if(screenCaption && CompanionWindowSurfaces.ForegroundIsFullscreen() &&
            CompanionWindowSurfaces.ForegroundHandle()!=possessionTarget)
        { CloseLiveSubtitle(); return; }
        bool captionTopMost=possessed || TopMost;
        int availableWidth = Math.Min(activeCaption.Width,work.Width-16);
        if (availableWidth < 80) { CloseLiveSubtitle(); return; }
        if (measuredCaption != captionText || measuredCaptionWidth != availableWidth || measuredCaptionOptions!=activeCaption)
        {
            try
            {
                measuredCaptionHeight = CapriLiveSubtitleOverlay.MeasureHeight(captionText,activeCaption,availableWidth);
                measuredCaption = captionText; measuredCaptionWidth = availableWidth; measuredCaptionOptions=activeCaption;
            }
            catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
                System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
            { CloseLiveSubtitle(); return; }
        }
        int height = measuredCaptionHeight;
        if (!CapriPossessionPolicy.TryCaptionBounds(placement,work,anchor,liveFace.Bounds,activeCaption,height,
            exclusiveFace ? Rectangle.Empty : Bounds,dock is { Visible: true } ? dock.Bounds : Rectangle.Empty,out var target))
        {
            if(!liveCaptionBlocked) Program.LogDesktopLifecycle("aie-face-subtitle-no-space");
            liveCaptionBlocked=true; CloseLiveSubtitle(); return;
        }
        if(possessed && !CapriPossessionPolicy.CaptionExposed(target,work,
            screenCaption ? Array.Empty<Rectangle>() : CompanionWindowSurfaces.RestOcclusionRects(possessionTarget,target),
            PossessionTravelUiCovers()))
        { CloseLiveSubtitle(); return; }
        liveCaptionBlocked=false;
        if (liveSubtitle != null && liveSubtitle.Bounds == target &&
            shownCaption == captionText && liveSubtitle.TopMost == captionTopMost) return;
        CapriLiveSubtitleOverlay? candidate = null;
        try
        {
            // Reuse the existing layered surface when the window moves and
            // caption dimensions stay the same. Repaint at the new location.
            if (liveSubtitle != null && liveSubtitle.Size == target.Size &&
                liveSubtitle.TopMost == captionTopMost &&
                (possessed || liveSubtitle.Bounds==target))
            {
                if(liveSubtitle.Bounds!=target)
                {
                    liveSubtitle.Hide();
                    liveSubtitle.Location=target.Location;
                }
                if (!liveSubtitle.Present(captionText,activeCaption)) CloseLiveSubtitle();
                else
                {
                    if(!liveSubtitle.Visible) liveSubtitle.Show(this);
                    shownCaption = captionText;
                }
                return;
            }
            candidate = new CapriLiveSubtitleOverlay(target,captionTopMost);
            if (!candidate.Present(captionText,activeCaption)) { CloseLiveSubtitle(); return; }
            candidate.Show(this);
            CloseLiveSubtitle();
            liveSubtitle = candidate; candidate = null;
            shownCaption = captionText;
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            System.ComponentModel.Win32Exception or System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        { CloseLiveSubtitle(); }
        finally { candidate?.Dispose(); }
    }

    private CapriInteractionContext LiveFaceContext(bool running,bool allowFullscreen=false)
    {
        bool keepPossession=running && (possessionTarget!=IntPtr.Zero || possessionSelectAt>=0 || possessionFallback);
        var context=AieLocalContext() with {Fullscreen=!allowFullscreen && !keepPossession &&
            CompanionWindowSurfaces.ForegroundIsFullscreen()};
        if (!running) return context;
        long now=Environment.TickCount64;
        // Keep only the verified bounded head/recovery press and the
        // owned Head Pat scene teleport. Never exempt walk/dock transit.
        bool ownEscape=patEscape && sceneTeleportStartedAt>=0 &&
            !transit.Active && !dockExit.Active && !walk.Active;
        return CapriFaceExpressionPolicy.KeepOwnedPat(context,now,
            Math.Max(headPatPressAt,livePatPressAt),dragMoved,ownEscape);
    }

    private bool CanShowLiveFace(bool allowFullscreen=false) =>
        WindowState != FormWindowState.Minimized &&
        CapriAvatarModePolicy.CanStart(LiveFaceContext(false,allowFullscreen),restVisualSuppressed,Opacity,exclusiveFace);

    private string RunningLiveFaceGuard() =>
        WindowState == FormWindowState.Minimized ? "minimized" :
        CapriFaceExpressionPolicy.LiveGuardReason(LiveFaceContext(true),voicePhase,
            pendingStudioRequest != null || pendingGroqRequestId != null ||
            pendingPlannerRequestId != null || gestureMicListening);

    private void StopLiveFace(string reason = "manual", bool preserveBodyHidden = false)
    {
        possessionBodyReturnPending=false;
        sfxModeRevealUntil=-1;
        CancelAcePossession("SURFACE_STOP");
        ClearAceFace("surface-stop");
        StopMischiefCue();
        if(liveFace != null || liveFaceTimer != null)
        {
            lastLiveFaceStop=reason;
            Program.LogDesktopLifecycle("aie-face-stop-"+reason);
        }
        bool restoreBody=exclusiveFace && !preserveBodyHidden;
        bool finishPerch=restoreBody && reason=="body-return" && Visible && !closing &&
            ModePerchStillValid();
        if(restoreBody && Visible && !closing && reason!="avatar-closing" && reason!="avatar-hidden")
        {
            PrepareBodyReturn(finishPerch);
            if(modeReturnPerch && !finishPerch)
            {
                Opacity=0;
                Location=HomeLocation();
                if(CapriPhysicsActive) capriGravity.LockFloating();
            }
        }
        if(!preserveBodyHidden)
        {
            exclusiveFace=modeReturning=modeBodyCleared=false;
            modePaintBody=true;
            modeFaceAlpha=0;
        }
        ResetPossession();
        CloseModeTravel();
        modeBodyClip="";
        ClearLiveCaption();
        liveCaptionOptions = default;
        liveHappyPatUntil = livePatPressAt = livePatEscapeUntil = -1;
        var timer = liveFaceTimer; liveFaceTimer = null;
        if (timer != null) { timer.Stop(); timer.Dispose(); }
        var overlay = liveFace; liveFace = null;
        if (overlay != null) overlay.Dispose();
        liveEyeFrames?.Dispose();
        liveEyeFrames = null;
        if(restoreBody && !IsDisposed)
        {
            if(finishPerch)
            {
                Location=modeReturnPoint;
                lastFacingDirection=modeBodyFacing;
                FinishModePerch();
            }
            modeReturnPerch=false;
            Opacity=1;
            if(Visible && !closing && reason!="avatar-closing")
            { RefreshDock(); UpdateAnimationCadence(); Invalidate(); }
        }
    }

    private string PossessionDiagnostics()
    {
        bool face=liveFace is {IsDisposed:false};
        bool timer=liveFaceTimer!=null;
        bool attached=possessionTarget!=IntPtr.Zero;
        bool selecting=possessionSelectAt>=0;
        bool queued=possessionReleaseAt>=0;
        bool transition=possessionFxStarted>=0;
        bool travel=possessionTravel!=null;
        bool subtitle=liveSubtitle is {IsDisposed:false};
        int borders=possessionBorderSurfaces.Count;
        string issue=CapriPossessionPolicy.LifecycleIssue(face,timer,attached,selecting,queued,
            transition,possessionTravelIsExit,travel,possessionAmbientKind,borders,subtitle);
        string health=issue.Length==0 ? "OK" : issue;
        Program.LogDesktopLifecycle("aie-possession-health-"+health);
        return $"Lifecycle: {health}\r\nFace={(face?1:0)} · Timer={(timer?1:0)} · Target={(attached?1:0)}\r\n"+
            $"Selection={(selecting?1:0)} · Release={(queued?1:0)} · Transition={(transition?1:0)}\r\n"+
            $"Travel={(travel?1:0)} · Subtitle={(subtitle?1:0)} · Border={borders}/4 · Ambient={possessionAmbientKind}\r\n"+
            $"Mood ambient: {CurrentAmbientMood} · Jeda terakhir: {possessionLastAmbientDelay}ms ({possessionDelayMood})\r\n"+
            $"Pilihan terakhir: {possessionLastAmbientChoice} ({possessionChoiceMood}) · Jumlah pilihan: {possessedAmbientChoices}\r\n"+AceVisualStatus();
    }

    private string LiveFaceStatus()
    {
        if (liveFace == null || liveFace.IsDisposed) return "BODY MODE" +
            (lastLiveFaceStop.Length==0 ? "" : " · alasan terakhir: "+lastLiveFaceStop);
        if(modeReturning) return "TRANSITION · kembali ke Body Mode.";
        if(Environment.TickCount64-modeStartedAt<modeOptions.TotalMs)
            return "TRANSITION · menuju Floating Face.";
        if(possessionReleaseAt>=0) return "TRANSITION · menyiapkan teleport keluar. Buka Settings kembali setelah animasi.";
        if(possessionSelectAt>=0) return "POSSESSED MODE · pilih jendela dalam 3 detik.";
        if(possessionEntering) return "TRANSITION · wajah meninggalkan posisi asal.";
        if(possessionFxStarted>=0) return possessionFxExit
            ? "TRANSITION · keluar dari Possessed Mode."
            : possessionTarget!=IntPtr.Zero ? "TRANSITION · wajah terbentuk pada target."
            : "TRANSITION · kembali ke Floating Face.";
        if(possessionTarget!=IntPtr.Zero) return liveFace.Visible
            ? "POSSESSED MODE · target terikat · click-through."
            : "POSSESSED MODE · target terikat, wajah tertutup.";
        return "FLOATING FACE · aktif sampai dikembalikan · click-through."+
            (possessionNotice.Length==0 ? "" : " · "+possessionNotice);
    }

    private string ShowLiveFace(string payload)
    {
        if (!CapriFaceExpressionPolicy.TryParsePresentation(payload,out var speechPayload,out var gazeMode,out var captionOptions) ||
            !CapriFaceExpressionPolicy.TryParseLiveSpeech(speechPayload, out int eye, out int mouth,
            out int offset, out bool flip, out bool panel, out int width, out int corner,
            out bool gaze, out bool blink, out string mouthMode))
            return "Pengaturan wajah tidak valid.";
        if(!CapriAvatarModePolicy.TryOptions(payload.Split(','),out var transformOptions))
            return "Pengaturan efek transformasi tidak valid.";
        if(possessionTarget!=IntPtr.Zero || possessionSelectAt>=0 || possessionFxStarted>=0)
            return "Lepaskan atau selesaikan transisi Possessed Mode sebelum memperbarui wajah.";
        bool refreshing=exclusiveFace;
        if (refreshing && !CapriAvatarModePolicy.CanRefresh(
            Environment.TickCount64-modeStartedAt,modeReturning,modeFaceAlpha,
            liveFace is { Visible: true, IsDisposed: false },modeOptions.PhaseMs))
            return "Transisi mode belum selesai. Coba perbarui setelah transisi.";
        if (!CanShowLiveFace()) return "Capri sibuk atau mode fullscreen/fokus. Coba saat idle.";
        var work = refreshing && liveFace != null ? Screen.FromRectangle(liveFace.Bounds).WorkingArea : Screen.FromControl(this).WorkingArea;
        var dockBounds = dock is { Visible: true } ? dock.Bounds : Rectangle.Empty;
        if (!CapriFaceExpressionPolicy.TryLiveBounds(work, width, corner,
            Rectangle.Empty, dockBounds, out var bounds)) return "Tidak ada ruang aman; kecilkan ukuran.";
        // Auto Expression uses an animated neutral base. Manual selection
        // remains intact in preferences and is restored when Auto is OFF.
        (eye,mouth)=CapriFaceExpressionPolicy.AutomaticBase(eye,mouth,captionOptions.AutoExpression);
        CapriLiveEyeFrames? frames = CapriLiveEyeFrames.TryCreate(FindProjectRoot(),
            eye, mouth, offset, flip, panel, gaze, blink, mouthMode, bounds.Size, captionOptions.AutoExpression);
        if (frames == null) return "Aset wajah/animasi tidak tersedia atau tidak valid.";
        {
            var frame = frames.Get(eye);
            var mouthFrame = frames.GetMouth(mouth);
            if (frame == null || mouthFrame == null)
            { frames.Dispose(); return "Frame awal tidak tersedia."; }
            CapriLiveFaceOverlay? next = null;
            bool replacementStarted=false;
            try
            {
                next = new CapriLiveFaceOverlay(bounds, TopMost);
                // Initialize alpha surface before showing. Skip rather than
                // flash a blank/opaque surface if native rendering fails.
                if (!next.Present(frame, mouthFrame,refreshing ? (byte)255 : (byte)0))
                    return "Renderer desktop tidak tersedia.";
                // Preflight succeeded: replace only the face. Do not restore
                // the owner body, home location, or scene during refresh.
                replacementStarted=true;
                StopLiveFace("updated",preserveBodyHidden:refreshing);
                lastLiveFaceStop="";
                liveFace = next;
                next = null;
                liveEyeFrames = frames;
                frames = null;
                liveCaptionOptions = captionOptions;
                aceFaceOffset=offset; aceFaceFlip=flip; aceFacePanel=panel; aceFaceBaseEye=eye; aceFaceBaseMouth=mouth;
                long started = Environment.TickCount64;
                exclusiveFace=true;
                modeReturning=false;
                modeBodyCleared=refreshing;
                modePaintBody=!refreshing;
                modeFaceAlpha=refreshing ? (byte)255 : (byte)0;
                modeOptions=transformOptions;
                modeEffect=CapriAvatarModePolicy.ResolveEffect(modeOptions.Effect,modeOptions.Effect=="random" ? sceneRandom.Next(3) : 0);
                modeStartedAt=refreshing ? started-modeOptions.TotalMs : started;
                if(refreshing) liveFace.Show(this);
                CancelHeadPat();
                ClearPatReaction();
                rightHold.Stop();
                rightPending=rightHeld=false;
                behavior.ClearReaction();
                reactionStartedAt=introStartedAt=-1;
                capriHoverBar?.Hide();
                capriComposer?.Hide();
                capriAnswerBox?.Hide();
                capriReviewBubbleActive=false;
                radialMenu?.Cancel();
                categoryMenu?.Close();
                cascadeMenu?.Close();
                emoteMenu?.Close();
                surfaceHint.Hide(this);
                RefreshDock();
                if(!refreshing)
                {
                    PlayCapriSfx("mode-vanish");
                    sfxModeRevealUntil=started+Math.Min(10000,modeOptions.TotalMs+500);
                    BeginModeTravel(false,bounds); Invalidate();
                }
                Program.LogDesktopLifecycle(refreshing ? "aie-mode-floating-refresh" : "aie-mode-floating-start");
                bool tracking = gaze && CapriFaceExpressionPolicy.CanTrack(eye);
                bool blinking = blink && CapriFaceExpressionPolicy.CanBlink(eye);
                long nextBlink = started + sceneRandom.Next(CapriFaceExpressionPolicy.MinBlinkIntervalMs,
                    CapriFaceExpressionPolicy.MaxBlinkIntervalMs + 1);
                long blinkUntil = -1, nextGuard = started;
                long gazeStart = started + sceneRandom.Next(CapriFaceExpressionPolicy.GazeWaitMinMs,
                    CapriFaceExpressionPolicy.GazeWaitMaxMs + 1);
                long gazeEnd = gazeStart + sceneRandom.Next(CapriFaceExpressionPolicy.GazeHoldMinMs,
                    CapriFaceExpressionPolicy.GazeHoldMaxMs + 1);
                int currentEye = eye, currentMouth = mouth;
                string observedPhase = voicePhase;
                long phaseSince = started;
                liveFaceTimer = new System.Windows.Forms.Timer {
                    Interval = 50
                };
                liveFaceTimer.Tick += (_, _) => {
                    try
                    {
                    long now = Environment.TickCount64;
                    TickMood(now); // body animation tick skips TickAieProbe in exclusive face mode
                    TickAceFace(now);
                    TickMischief(now);
                    if (liveFace == null || liveFace.IsDisposed)
                    { StopLiveFace("surface-lost"); return; }
                    if (now >= nextGuard)
                    {
                        nextGuard = now + 250;
                        string guard=RunningLiveFaceGuard();
                        if (guard.Length!=0) { StopLiveFace(guard); return; }
                        var currentWork=Screen.FromRectangle(liveFace.Bounds).WorkingArea;
                        var currentDock=dock is {Visible:true} ? dock.Bounds : Rectangle.Empty;
                        if (possessionTarget==IntPtr.Zero)
                        {
                            if (!currentWork.Contains(liveFace.Bounds)) { StopLiveFace("screen-changed"); return; }
                            if (liveFace.Bounds.IntersectsWith(currentDock)) { StopLiveFace("dock-overlap"); return; }
                        }
                        bool desiredTopMost=(possessionTarget!=IntPtr.Zero && !possessionEntering) || TopMost;
                        if(liveFace.TopMost!=desiredTopMost) liveFace.TopMost=desiredTopMost;
                    }
                    if(!TickPossession(now)) {ClearAceVisual();return;}
                    if(possessionBodyReturnPending && possessionTarget==IntPtr.Zero &&
                        !possessionFallback && possessionReleaseAt<0 && possessionFxStarted<0 &&
                        possessionTravel==null && liveFace.Visible)
                    {
                        possessionBodyReturnPending=false;
                        RequestBodyMode();
                        return; // sample the new mode phase clock on the next tick
                    }
                    if(modeReturning && modeReturnPerch && !ModePerchStillValid())
                    { StopLiveFace("perch-target-changed"); return; }
                    var transitionFrame=CapriAvatarModePolicy.Sample(now-modeStartedAt,modeReturning,modeOptions.PhaseMs);
                    if(modeTravel!=null)
                    {
                        float progress=Math.Clamp((now-modeStartedAt)/(float)modeOptions.TotalMs,0f,1f);
                        if(transitionFrame.Finished || !modeTravel.SetProgress(progress)) CloseModeTravel();
                    }
                    if (!modeReturning && !modeBodyCleared && transitionFrame.FaceVisible)
                    {
                        Opacity=0;
                        modePaintBody=false;
                        modeBodyClip="";
                        modeBodyCleared=true;
                        StopScene(false);
                        Opacity=0;
                        Invalidate();
                    }
                    if(modeReturning && !transitionFrame.FaceVisible && liveFace.Visible)
                    {
                        liveFace.Hide();
                        PrepareBodyReturn(true);
                    }
                    if(modeReturning && transitionFrame.Finished)
                    { StopLiveFace("body-return"); PlayCapriSfx("mode-appear"); return; }
                    bool paintBody=transitionFrame.BodyAlpha>0;
                    if(modePaintBody!=paintBody)
                    {
                        modePaintBody=paintBody;
                        Invalidate();
                        if(paintBody) Update(); // paint while still transparent
                    }
                    if(modePaintBody && modeBodyClip.Length>0) Invalidate();
                    if(Math.Abs(Opacity-transitionFrame.BodyAlpha)>.001) Opacity=transitionFrame.BodyAlpha;
                    if(!transitionFrame.FaceVisible) return;
                    bool deferredShow=!liveFace.Visible && possessionRedraw;
                    if(!liveFace.Visible && !deferredShow) liveFace.Show(this);
                    bool alphaChanged=modeFaceAlpha!=transitionFrame.FaceAlpha;
                    modeFaceAlpha=transitionFrame.FaceAlpha;
                    byte renderAlpha=modeFaceAlpha;
                    string renderEffect=modeEffect;
                    if(possessionFxStarted>=0)
                    {
                        var fx=CapriPossessionPolicy.EffectFrame(now-possessionFxStarted,
                            modeOptions.PhaseMs,possessionFxExit);
                        renderAlpha=!possessionFxExit && possessionTravel!=null
                            ? possessionRecoveryTravel
                                ? CapriPossessionPolicy.RevealAtProgress(CapriPossessionPolicy.RecoveryProgress(now-possessionFxStarted,modeOptions.PhaseMs))
                                : CapriPossessionPolicy.SynchronizedReveal(now-possessionFxStarted,modeOptions.PhaseMs)
                            : fx.Alpha;
                        renderEffect=possessionFxEffect;
                        if(!possessionFxExit && CapriPossessionPolicy.RevealFinished(
                            now-possessionFxStarted,modeOptions.PhaseMs,possessionRecoveryTravel)) possessionFxStarted=-1;
                    }
                    // Projection is rendered with the same cached expression layers below.
                    TickPossessionAmbient(now);
                    TickLiveSubtitle();
                    if (tracking && gazeMode == "occasional" && now >= gazeEnd)
                    {
                        gazeStart = now + sceneRandom.Next(CapriFaceExpressionPolicy.GazeWaitMinMs,
                            CapriFaceExpressionPolicy.GazeWaitMaxMs + 1);
                        gazeEnd = gazeStart + sceneRandom.Next(CapriFaceExpressionPolicy.GazeHoldMinMs,
                            CapriFaceExpressionPolicy.GazeHoldMaxMs + 1);
                    }
                    bool trackingNow = tracking && CapriFaceExpressionPolicy.TrackNow(gazeMode,now,gazeStart,gazeEnd);
                    if (blinking && now >= nextBlink)
                    {
                        blinkUntil = now + CapriFaceExpressionPolicy.BlinkDurationMs;
                        nextBlink = blinkUntil + sceneRandom.Next(CapriFaceExpressionPolicy.MinBlinkIntervalMs,
                            CapriFaceExpressionPolicy.MaxBlinkIntervalMs + 1);
                    }
                    if (observedPhase != voicePhase)
                    {
                        observedPhase = voicePhase;
                        phaseSince = now;
                    }
                    if (voicePhase != "idle") liveHappyPatUntil = -1;
                    string hint = patHintUntil > now ? lastPatKind ?? "" : "";
                    string cue = CapriFaceExpressionPolicy.PresentationCue(captionOptions.AutoExpression,
                        voicePhase,now-phaseSince,hint,PatOwnVoice,
                        CapriFaceExpressionPolicy.HappyPatActive(now,liveHappyPatUntil));
                    bool moodSettled=transitionFrame.Finished && !modeReturning &&
                        possessionSelectAt<0 && possessionReleaseAt<0 && possessionFxStarted<0 &&
                        !possessionEntering && !patEscape;
                    string speechCue=CapriSpeechAccent.Select(cue,captionOptions.AutoExpression,
                        moodSettled,voicePhase,speechAccent.Current(now));
                    if (speechCue != cue)
                    {
                        var speechFace = CapriFaceExpressionPolicy.PresentationFace(eye, mouth, speechCue);
                        if (liveEyeFrames?.Get(speechFace.Eye) != null &&
                            (mouthMode != "off" || liveEyeFrames.GetMouth(speechFace.Mouth) != null))
                            cue = speechCue;
                    }
                    var active = CapriFaceExpressionPolicy.PresentationFace(eye,mouth,cue);
                    bool activityOverride = cue != "base";
                    int desired = CapriFaceExpressionPolicy.ResolveEye(active.Eye, liveFace.Bounds,
                        trackingNow && !activityOverride ? System.Windows.Forms.Cursor.Position : Point.Empty,
                        flip, trackingNow && !activityOverride, !activityOverride && blinking && now < blinkUntil);
                    // Reuse the established playback-start chunk estimator.
                    // No independent audio pipeline or microphone observation.
                    int desiredMouth = CapriFaceExpressionPolicy.ResolveMouth(active.Mouth,
                        mouthMode, voicePhase, lipSync.MouthFrame(mouthMode, now));
                    var image = liveEyeFrames?.Get(desired);
                    var lips = liveEyeFrames?.GetMouth(desiredMouth);
                    if(image==null || lips==null) { StopLiveFace("frame-render"); return; }
                    var baseImage=image; var baseLips=lips;
                    bool aceVisual=aceFaceCache!=null;
                    var aceFrame=AceFaceFrame(now);
                    if(aceVisual)
                    {
                        image=aceFaceCache!.Get(aceFaceEye) ?? image;
                        lips=aceFaceCache.GetMouth(aceFaceMouth) ?? lips;
                    }
                    renderAlpha=ActualMischiefFaceAlpha(now,renderAlpha,image,lips);
                    var settleBounds=TickAceVisual(now,baseImage,baseLips);
                    alphaChanged |= possessionPaintAlpha!=renderAlpha;
                    if (desired == currentEye && desiredMouth == currentMouth && !alphaChanged && !possessionRedraw && !aceVisual && !aceFaceDirty) return;
                    if (!liveFace.Present(image, lips,renderAlpha,renderEffect,modeOptions.Intensity,possessionFragments,possessionAmbientKind,possessionPeekStep,aceFrame,aceFaceWink?.Get(CapriFaceExpressionPolicy.BlinkEye),baseImage,baseLips,settleBounds))
                    { StopLiveFace("frame-render"); return; }
                    if(aceVisual && !aceFacePresented) {aceFacePresented=true;aceLastResult=aceFaceId+" · PRESENTED";}
                    aceFaceDirty=false;
                    possessionPaintAlpha=renderAlpha;
                    possessionRedraw=false;
                    if(deferredShow) liveFace.Show(this);
                    if(renderAlpha>0 && liveFace.Visible)
                    {
                        if(sfxPossessionRevealUntil>=0)
                        {
                            if(now<=sfxPossessionRevealUntil)PlayCapriSfx("possession-appear");
                            sfxPossessionRevealUntil=-1;
                        }
                        if(sfxModeRevealUntil>=0)
                        {
                            if(now<=sfxModeRevealUntil)PlayCapriSfx("mode-appear");
                            sfxModeRevealUntil=-1;
                        }
                    }
                    currentEye = desired;
                    currentMouth = desiredMouth;
                    }
                    catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
                        System.ComponentModel.Win32Exception or System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
                    { StopLiveFace("render-exception"); }
                };
                liveFaceTimer.Start();
                return LiveFaceStatus();
            }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException or
                System.ComponentModel.Win32Exception or System.Runtime.InteropServices.ExternalException or
                OutOfMemoryException)
            {
                if(!refreshing || replacementStarted) StopLiveFace("start-render");
                return refreshing && !replacementStarted
                    ? "Pembaruan wajah gagal; tampilan sebelumnya tetap aktif."
                    : "Wajah digital tidak dapat ditampilkan.";
            }
            finally { next?.Dispose(); frames?.Dispose(); }
        }
    }
}
