using System;
using System.Drawing;

namespace Satou.Desktop;

// Fixed-size, visual-only possession. No native window mutations.
internal static class CapriPossessionPolicy
{
    internal const int SelectDelayMs=3000;
    internal const int VisualSettleMs=900, VisualEchoMs=1200, VisualPreviewWaitMs=15000;
    internal static bool VisualProfile(string profile)=>profile is "off" or "soft" or "bouncy";
    // A bounded damped oscillation inside the existing face surface. No
    // native window size, position, input or actual possession changes.
    internal static Rectangle VisualSettle(Size size,long elapsed,string profile)
    {
        var full=new Rectangle(Point.Empty,size);
        if(size.Width<8 || size.Height<8 || elapsed<0 || elapsed>=VisualSettleMs ||
            !VisualProfile(profile) || profile=="off")return full;
        double t=elapsed/(double)VisualSettleMs;
        double wave=Math.Cos(t*Math.PI*(profile=="bouncy"?5:3))*Math.Pow(1-t,2);
        double amplitude=profile=="bouncy"?.15:.075;
        int ix=(int)Math.Round(size.Width*amplitude*Math.Max(0,-wave));
        int iy=(int)Math.Round(size.Height*amplitude*Math.Max(0,wave));
        return Rectangle.FromLTRB(ix,iy,size.Width-ix,size.Height-iy);
    }
    internal static byte VisualEchoAlpha(long elapsed)
    {
        if(elapsed<0 || elapsed>=VisualEchoMs)return 0;
        double t=elapsed/(double)VisualEchoMs;
        return (byte)Math.Round(112*Math.Min(1,t*8)*Math.Pow(1-t,1.4));
    }
    internal static bool VisualEchoSafe(Rectangle echo,Rectangle primary,Rectangle work,bool exposed,bool uiClear)=>
        echo.Width>0 && echo.Height>0 && primary.Width>0 && primary.Height>0 &&
        work.Contains(echo) && !echo.IntersectsWith(primary) && exposed && uiClear;
    internal static bool VisualAllowed(bool enabled,bool attached,bool idle,bool settled,bool exposed,bool staticMotion)=>
        enabled && attached && idle && settled && exposed && !staticMotion;
    internal const int Margin=16;

    // Read-only lifecycle snapshot. This checks ownership, not native
    // visibility, GDI allocation, or proof that pixels reached the screen.
    internal static string LifecycleIssue(bool face,bool timer,bool attached,bool selecting,bool releaseQueued,
        bool transition,bool exitRoute,bool travel,int ambient,int borderCount,bool subtitle)
    {
        if(face!=timer) return "face-timer-mismatch";
        if(!face && (attached || selecting || releaseQueued || transition || travel || ambient!=0 || borderCount!=0 || subtitle))
            return "orphan-without-face";
        if(selecting && attached) return "selection-attached";
        if(releaseQueued && !attached) return "release-without-target";
        if(borderCount<0 || borderCount>4) return "border-limit";
        if(ambient is <0 or >3) return "ambient-invalid";
        if(!attached && (ambient!=0 || borderCount!=0)) return "ambient-without-target";
        if(borderCount!=0 && ambient!=3) return "border-without-effect";
        if(travel && !transition) return "travel-without-transition";
        if(travel && !attached && !exitRoute) return "entry-route-without-target";
        if(subtitle && (transition || releaseQueued)) return "subtitle-during-transition";
        return "";
    }
    internal const int AmbientWaitMinMs=8000, AmbientWaitMaxMs=16000, AmbientHoldMs=1400;
    internal static CapriFaceCaptionOptions ActiveCaption(bool possessed,CapriFaceCaptionOptions floating,
        CapriFaceCaptionOptions? separate) => possessed && separate.HasValue ? separate.Value : floating;
    internal static bool AmbientAllowed(bool attached,bool settled,bool idle,bool exposed,bool staticMotion) =>
        attached && settled && idle && exposed && !staticMotion;
    internal static int ChooseAmbient(bool multi,bool peek,int roll) => ChooseAmbient(multi,peek,false,roll);
    internal static int ChooseAmbient(bool multi,bool peek,bool border,int roll)
    {
        int count=(multi?1:0)+(peek?1:0)+(border?1:0);
        if(count==0) return 0;
        int pick=Math.Clamp(roll,0,int.MaxValue)%count;
        if(multi && pick--==0) return 1;
        if(peek && pick--==0) return 2;
        return border ? 3 : 0;
    }
    internal static int AmbientCount(bool multi,bool peek,bool border) =>
        (multi?1:0)+(peek?1:0)+(border?1:0);
    // Mood biases only existing enabled visual choices. Calm and OFF retain
    // the uniform scheduler. Never alter user interval bounds or effect duration.
    internal static CapriMood AmbientMood(bool enabled,CapriMood dominant) =>
        enabled && Enum.IsDefined(dominant) ? dominant : CapriMood.Calm;
    internal static (int Multi,int Peek,int Border) AmbientMoodWeights(CapriMood mood) => mood switch
    {
        CapriMood.Happy=>(3,2,1),
        CapriMood.Playful=>(3,2,3),
        CapriMood.Curious=>(1,4,1),
        CapriMood.Focused or CapriMood.Sleepy=>(1,3,1),
        _=>(1,1,1)
    };
    internal static int AmbientMoodTickets(bool multi,bool peek,bool border,CapriMood mood)
    {
        var w=AmbientMoodWeights(mood);
        return (multi?w.Multi:0)+(peek?w.Peek:0)+(border?w.Border:0);
    }
    internal static int ChooseMoodAmbient(bool multi,bool peek,bool border,CapriMood mood,int roll)
    {
        var w=AmbientMoodWeights(mood);
        int total=AmbientMoodTickets(multi,peek,border,mood);
        if(total==0) return 0;
        int pick=Math.Max(0,roll)%total;
        if(multi) { if(pick<w.Multi) return 1; pick-=w.Multi; }
        if(peek) { if(pick<w.Peek) return 2; pick-=w.Peek; }
        return border ? 3 : 0;
    }
    internal static bool AmbientDelayBiased(CapriMood mood) =>
        mood is CapriMood.Happy or CapriMood.Playful or CapriMood.Focused or CapriMood.Sleepy;
    internal static int MoodAmbientDelay(CapriBorderTuning tuning,CapriMood mood,int rollA,int rollB)
    {
        int roll=mood switch
        {
            CapriMood.Happy or CapriMood.Playful=>Math.Min(rollA,rollB),
            CapriMood.Focused or CapriMood.Sleepy=>Math.Max(rollA,rollB),
            _=>rollA
        };
        return AmbientDelay(tuning,roll);
    }
    internal const int BorderHoldMs=1000, BorderThickness=8, BorderMaxLength=8192;
    internal static int AmbientDuration(int kind) => AmbientDuration(kind,CapriBorderTuning.Default);
    internal static int AmbientDuration(int kind,CapriBorderTuning tuning) =>
        kind==3 ? tuning.DurationMs : AmbientHoldMs;
    internal static int AmbientDelay(CapriBorderTuning tuning,int roll)
    {
        int min=tuning.MinSeconds*1000,max=tuning.MaxSeconds*1000;
        return min+Math.Clamp(roll,0,max-min);
    }
    internal static Rectangle[] BorderStrips(Rectangle window,Rectangle work)
    {
        if(window.Width<32 || window.Height<32 || work.Width<=0 || work.Height<=0)
            return Array.Empty<Rectangle>();
        int d=BorderThickness;
        var result=new System.Collections.Generic.List<Rectangle>(4);
        foreach(var edge in new[]{new Rectangle(window.Left,window.Top,window.Width,d),
            new Rectangle(window.Left,window.Bottom-d,window.Width,d),
            new Rectangle(window.Left,window.Top+d,d,window.Height-2*d),
            new Rectangle(window.Right-d,window.Top+d,d,window.Height-2*d)})
        {
            var visible=Rectangle.Intersect(edge,work);
            if(visible.Width>0 && visible.Height>0 && Math.Max(visible.Width,visible.Height)<=BorderMaxLength)
                result.Add(visible);
        }
        return result.ToArray();
    }
    internal static byte BorderAlpha(long elapsed) => BorderAlpha(elapsed,CapriBorderTuning.Default);
    internal static byte BorderAlpha(long elapsed,CapriBorderTuning tuning)
    {
        double t=Math.Clamp(elapsed/(double)tuning.DurationMs,0,1);
        return (byte)Math.Round(tuning.PeakAlpha*Math.Sin(Math.PI*t));
    }
    internal static Rectangle[] BorderSegments(Size size,long elapsed,int detail,int durationMs=BorderHoldMs)
    {
        bool horizontal=size.Width>=size.Height;
        int length=horizontal?size.Width:size.Height;
        int depth=horizontal?size.Height:size.Width;
        if(length<1 || depth<1 || length>BorderMaxLength) return Array.Empty<Rectangle>();
        int count=Math.Clamp(detail,1,3)+2;
        int segment=Math.Min(length,Math.Clamp(length/(count*3),12,100));
        double progress=Math.Clamp(elapsed/(double)Math.Max(1,durationMs),0,1);
        var result=new System.Collections.Generic.List<Rectangle>(count);
        for(int i=0;i<count;i++)
        {
            int at=(int)Math.Round((length-segment)*(i+.35*progress)/count);
            int thickness=Math.Min(depth, i%2==0?3:2);
            int cross=(depth-thickness)/2;
            result.Add(horizontal?new Rectangle(at,cross,segment,thickness):
                new Rectangle(cross,at,thickness,segment));
        }
        return result.ToArray();
    }
    internal static int PeekStep(long elapsed,int direction)
    {
        double t=Math.Clamp(elapsed/(double)AmbientHoldMs,0,1);
        double ramp=Math.Min(1,Math.Min(t,1-t)*4);
        return Math.Clamp(direction,-1,1)*(int)Math.Round(4*ramp*ramp*(3-2*ramp));
    }
    internal static Rectangle AmbientMain(Size size,int kind,int peekStep=4)
    {
        if(kind==1) return new(size.Width/6,0,size.Width*2/3,size.Height*2/3);
        if(kind==2) return new(size.Width*Math.Clamp(peekStep,-4,4)/16,0,size.Width,size.Height);
        return new(Point.Empty,size);
    }
    internal static Rectangle AmbientEyes(Size size) =>
        new(size.Width/4,size.Height*3/4,size.Width/2,Math.Max(1,size.Height/5));
    internal static Rectangle AmbientEyeSource(Size size) =>
        Rectangle.FromLTRB(0,size.Height*80/920,size.Width,(size.Height*422+919)/920);
    internal const int ReleaseSettleMs=250;
    internal static bool ReleaseReady(long deadline,long now) => deadline>=0 && now>=deadline;
    // Exit is a local desktop recall, not a live attachment. Ordinary
    // focus changes or source occlusion must not cancel this explicit FX.
    internal static bool ExitRouteSafe(bool foregroundFullscreen,bool foregroundIsTarget) =>
        !foregroundFullscreen || foregroundIsTarget;
    internal static float RecoveryProgress(long elapsed,int phaseMs) =>
        Math.Clamp(elapsed/(float)(2*(phaseMs is 300 or 450 or 600 ? phaseMs : 300)),0f,1f);
    internal static bool RevealFinished(long elapsed,int phaseMs,bool recovery) =>
        recovery ? RecoveryProgress(elapsed,phaseMs)>=1f : EffectFrame(elapsed,phaseMs,false).Finished;
    internal static byte RevealAtProgress(float progress)
    {
        double t=Math.Clamp((progress-.68f)/.32f,0f,1f);
        return (byte)Math.Round(255*t*t*(3-2*t));
    }
    internal static bool AnimateTargetLoss(bool minimized,bool entering,bool alreadyExiting) =>
        minimized && !entering && !alreadyExiting;

    // A local ribbons gather/reform is meaningful even at the same anchor.
    // Other route styles require actual displacement.
    internal static string TravelEligibility(bool staticMotion,string style,bool sourceVisible,
        bool destinationExposed,bool safeForeground,Rectangle from,Rectangle to,bool manualExit)
    {
        if(staticMotion) return "static-motion";
        if(style is not ("electric" or "glitch" or "electric-glitch" or "capri-glitch" or "capri-ribbons"))
            return "style-off";
        if(!sourceVisible && !manualExit) return "source-covered";
        if(!destinationExposed) return "destination-covered";
        if(!safeForeground) return "foreground-unsafe";
        if(from.Width<=0 || from.Height<=0 || to.Width<=0 || to.Height<=0) return "invalid-bounds";
        if(Center(from)==Center(to) && !(manualExit && style=="capri-ribbons")) return "same-anchor";
        return "";
    }
    internal static string TravelCancellation(bool exposed,bool destinationStable,bool sourceStable,
        bool focusStable,bool finished)
    {
        if(finished) return "complete";
        if(!exposed) return "covered";
        if(!destinationStable) return "destination-moved";
        if(!sourceStable) return "source-moved";
        if(!focusStable) return "focus-changed";
        return "";
    }

    // Only the existing face surface is animated. Attachment, clipping and
    // priority guards remain independent of visual progress.
    internal static (byte Alpha,bool Finished) EffectFrame(long elapsed,int phaseMs,bool exiting)
    {
        int duration=phaseMs is 300 or 450 or 600 ? phaseMs : 300;
        double t=Math.Clamp(elapsed/(double)duration,0,1);
        double eased=t*t*(3-2*t);
        return ((byte)Math.Round(255*(exiting ? 1-eased : eased)),elapsed>=duration);
    }
    internal static bool CanTravel(bool sourceVisible,bool destinationExposed,bool safeForeground,
        Rectangle from,Rectangle to) =>
        sourceVisible && destinationExposed && safeForeground && from.Width>0 && from.Height>0 &&
        to.Width>0 && to.Height>0 && Center(from)!=Center(to);
    // The existing ribbons gather until .27 and reform from .78.
    // Start FX before dissolve; reach the moving stage at the handoff.
    internal static float SynchronizedProgress(long elapsed,int phaseMs,bool departing)
    {
        float t=TravelProgress(elapsed,phaseMs);
        return departing ? .30f*t : .30f+.70f*t;
    }
    internal static byte SynchronizedReveal(long elapsed,int phaseMs)
    {
        float progress=SynchronizedProgress(elapsed,phaseMs,false);
        return RevealAtProgress(progress);
    }
    internal static bool ManualTravelSource(Size size,Rectangle[] externalCovers) =>
        VisibleFragments(size,externalCovers).Length>0;
    internal static Point Center(Rectangle r)=>new(r.Left+r.Width/2,r.Top+r.Height/2);
    internal static float TravelProgress(long elapsed,int phaseMs) =>
        Math.Clamp(elapsed/(float)(phaseMs is 300 or 450 or 600 ? phaseMs : 300),0f,1f);
    internal static bool FullyExposed(Size size,Rectangle[]? fragments) =>
        fragments is {Length:1} && fragments[0]==new Rectangle(Point.Empty,size);
    internal static bool SameTarget(uint pid,uint thread,uint currentPid,uint currentThread) =>
        pid!=0 && thread!=0 && pid==currentPid && thread==currentThread;
    internal static bool TryBounds(Rectangle window,Rectangle work,Size face,Rectangle dock,out Rectangle bounds)
    {
        bounds=Rectangle.Empty;
        if(face.Width<=0 || face.Height<=0 || face.Width>480 || face.Height>480 ||
            window.IsEmpty || work.IsEmpty) return false;
        var visible=Rectangle.Intersect(window,work);
        if(visible.Width<face.Width+2*Margin || visible.Height<face.Height+2*Margin) return false;
        var right=new Rectangle(visible.Right-Margin-face.Width,visible.Top+Margin,face.Width,face.Height);
        var left=new Rectangle(visible.Left+Margin,visible.Top+Margin,face.Width,face.Height);
        if(!right.IntersectsWith(dock)) { bounds=right; return true; }
        if(!left.IntersectsWith(dock)) { bounds=left; return true; }
        return false;
    }
    internal static Rectangle CaptionArea(Rectangle window,Rectangle work) =>
        Rectangle.Intersect(window,work);

    internal static CapriFaceCaptionOptions CaptionOptions(string placement,CapriFaceCaptionOptions original) =>
        placement=="screen" ? original with {Position="bottom-center",OffsetX=0,OffsetY=0} : original;

    internal static bool TryCaptionBounds(string placement,Rectangle area,Rectangle anchor,
        Rectangle actualFace,CapriFaceCaptionOptions options,int height,Rectangle avatar,Rectangle dock,out Rectangle target)
    {
        target=Rectangle.Empty;
        options=CaptionOptions(placement,options);
        if(CapriFaceCaptionPolicy.TryBounds(area,anchor,options,height,avatar,dock,out var proposed) &&
            !proposed.IntersectsWith(actualFace))
        { target=proposed; return true; }
        // Screen-bottom captions can sit above the dock instead of vanishing.
        if(placement!="screen" || dock.IsEmpty || !area.IntersectsWith(dock) || dock.Top<=area.Top)
            return false;
        var aboveDock=Rectangle.FromLTRB(area.Left,area.Top,area.Right,Math.Min(area.Bottom,dock.Top));
        if(CapriFaceCaptionPolicy.TryBounds(aboveDock,anchor,options,height,avatar,dock,out proposed) &&
            !proposed.IntersectsWith(actualFace))
        { target=proposed; return true; }
        return false;
    }

    // Text remains readable or is hidden as a whole. External covers are
    // caption-local; own UI covers are screen-space rectangles.
    internal static bool CaptionExposed(Rectangle caption,Rectangle area,
        Rectangle[] externalCovers,Rectangle[] ownCovers)
    {
        if(caption.Width<=0 || caption.Height<=0 || !area.Contains(caption) ||
            externalCovers.Length>256 || ownCovers.Length>32) return false;
        var local=new Rectangle(Point.Empty,caption.Size);
        foreach(var cover in externalCovers)
            if(local.IntersectsWith(cover)) return false;
        foreach(var cover in ownCovers)
            if(caption.IntersectsWith(cover)) return false;
        return true;
    }

    // Occlusion is geometry, not focus. All rectangles are face-local.
    // Cap fragmentation; a pathological stack fails closed.
    internal static Rectangle[] VisibleFragments(Size size,Rectangle[] covers)
    {
        if(size.Width<=0 || size.Height<=0 || covers.Length>256) return Array.Empty<Rectangle>();
        var remaining=new System.Collections.Generic.List<Rectangle>{new(Point.Empty,size)};
        foreach(var cover in covers)
        {
            var next=new System.Collections.Generic.List<Rectangle>();
            foreach(var r in remaining)
            {
                var i=Rectangle.Intersect(r,cover);
                if(i.Width<=0 || i.Height<=0) { next.Add(r); continue; }
                if(r.Top<i.Top) next.Add(Rectangle.FromLTRB(r.Left,r.Top,r.Right,i.Top));
                if(i.Bottom<r.Bottom) next.Add(Rectangle.FromLTRB(r.Left,i.Bottom,r.Right,r.Bottom));
                if(r.Left<i.Left) next.Add(Rectangle.FromLTRB(r.Left,i.Top,i.Left,i.Bottom));
                if(i.Right<r.Right) next.Add(Rectangle.FromLTRB(i.Right,i.Top,r.Right,i.Bottom));
            }
            if(next.Count>128) return Array.Empty<Rectangle>();
            remaining=next;
            if(remaining.Count==0) break;
        }
        return remaining.ToArray();
    }
    internal static bool MayDisplay(bool foreground,bool occluded) => !occluded;
}


// Only visual preferences; deliberately no permission, auto-follow, HWND,
// previous target, runtime timers, or model-generated text in this file.
internal readonly record struct CapriAceVisualPreferences(string Profile,bool Echo,bool Reactions)
{
    internal static CapriAceVisualPreferences Default=>new("off",false,true);
    internal static CapriAceVisualPreferences SafeOff=>new("off",false,false);
    internal bool Valid=>CapriPossessionPolicy.VisualProfile(Profile);
    internal static string PathFor(string root)=>System.IO.Path.Combine(root,"workspace","avatar","capri-ace-visual-v1.txt");
    internal string Format()=>Profile+","+(Echo?"1":"0")+","+(Reactions?"1":"0");
    internal static CapriAceVisualPreferences Parse(string? value)
    {
        var parts=value?.Split(',');
        if(parts==null || parts.Length!=3 || !CapriPossessionPolicy.VisualProfile(parts[0]) ||
            parts[1] is not ("0" or "1") || parts[2] is not ("0" or "1"))return SafeOff;
        return new(parts[0],parts[1]=="1",parts[2]=="1");
    }
    internal static CapriAceVisualPreferences Load(string? root)
    {
        if(string.IsNullOrWhiteSpace(root))return SafeOff;
        try
        {
            var path=PathFor(root);
            if(!CapriHeadPatPreferences.SafePath(path))return SafeOff;
            using var stream=new System.IO.FileStream(path,System.IO.FileMode.Open,System.IO.FileAccess.Read,System.IO.FileShare.Read);
            if(stream.Length is <7 or >10)return SafeOff;
            var bytes=new byte[(int)stream.Length];stream.ReadExactly(bytes);
            return Parse(System.Text.Encoding.ASCII.GetString(bytes));
        }
        catch(System.IO.FileNotFoundException){return Default;}
        catch(System.IO.DirectoryNotFoundException){return Default;}
        catch(Exception ex) when(ex is System.IO.IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException or System.Security.SecurityException)
        {return SafeOff;}
    }
    internal static bool Save(string? root,CapriAceVisualPreferences value)=>
        !string.IsNullOrWhiteSpace(root) && value.Valid && CapriHeadPatPreferences.SaveText(PathFor(root),value.Format());
}
