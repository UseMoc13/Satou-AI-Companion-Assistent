using System;
using System.Drawing;

namespace Satou.Desktop;

// Local digital face composition, independent of body sprites and model state.
// Fixed canvas prevents expression changes from moving the anchor.
internal static class CapriFaceExpressionPolicy
{
    internal static readonly string[] Eyes = { "eyes_angry.png", "eyes_blink.png", "eyes_bored_1.png", "eyes_bored_2.png", "eyes_cross.png", "eyes_default.png", "eyes_dizzy.png", "eyes_excited.png", "eyes_flirty.png", "eyes_happy.png", "eyes_heart.png", "eyes_laugh.png", "eyes_loading.png", "eyes_look_down.png", "eyes_look_down_left.png", "eyes_look_down_right.png", "eyes_look_left.png", "eyes_look_right.png", "eyes_look_up.png", "eyes_look_up_left.png", "eyes_look_up_right.png", "eyes_offline.png", "eyes_roll.png", "eyes_sad.png", "eyes_scared.png", "eyes_sleepy.png", "eyes_smug.png", "eyes_sparkle.png", "eyes_spiral.png", "eyes_squint.png", "eyes_static.png", "eyes_surprised.png", "eyes_suspicious.png", "eyes_suspicious_2.png", "eyes_suspicious_3.png", "eyes_target.png", "eyes_warning.png", "eyes_x_1.png", "eyes_x_2.png" };
    internal static readonly string[] Mouths = { "mouth_bite.png", "mouth_closed.png", "mouth_frown.png", "mouth_grin.png", "mouth_half.png", "mouth_laugh.png", "mouth_open.png", "mouth_pout.png", "mouth_round.png", "mouth_smile.png", "mouth_smirk.png", "mouth_tongue.png", "mouth_wide.png" };
    internal static readonly (string Label, string Eyes, string Mouth)[] Presets = {
        ("Neutral", "eyes_default.png", "mouth_closed.png"),
        ("Happy", "eyes_happy.png", "mouth_smile.png"),
        ("Mischievous", "eyes_smug.png", "mouth_grin.png"),
        ("Annoyed", "eyes_angry.png", "mouth_frown.png"),
        ("Thinking", "eyes_loading.png", "mouth_half.png"),
        ("Surprised", "eyes_surprised.png", "mouth_round.png"),
        ("Sleepy", "eyes_sleepy.png", "mouth_closed.png"),
        ("Warning", "eyes_warning.png", "mouth_frown.png"),
        ("Suspicious", "eyes_suspicious.png", "mouth_smirk.png"),
        ("Laughing", "eyes_laugh.png", "mouth_laugh.png"),
        ("Excited", "eyes_excited.png", "mouth_wide.png"),
        ("Dizzy", "eyes_dizzy.png", "mouth_open.png"),
        ("Offline", "eyes_offline.png", "mouth_closed.png"),
        ("Teasing", "eyes_flirty.png", "mouth_tongue.png"),
        ("Sad", "eyes_sad.png", "mouth_frown.png"),
        ("Scared", "eyes_scared.png", "mouth_round.png")
    };
    internal const int CanvasWidth = 1024;
    internal const int CanvasHeight = 920;
    internal const int MinMouthOffset = -120;
    internal const int MaxMouthOffset = 120;

    // Owner-selected exact green. Keep the rectangle independent of the
    // individual eye sprite height so switching expressions never flickers.
    internal static Color EyePanelColor => Color.FromArgb(255, 2, 250, 149);
    internal static Rectangle EyePanelBounds => new(0, 80, CanvasWidth, 342);

    internal static bool TryPair(int eyeIndex, int mouthIndex, out string eyes, out string mouth)
    {
        eyes = mouth = "";
        if (eyeIndex < 0 || eyeIndex >= Eyes.Length ||
            mouthIndex < 0 || mouthIndex >= Mouths.Length) return false;
        eyes = Eyes[eyeIndex]; mouth = Mouths[mouthIndex];
        return true;
    }

    internal static bool TryPreset(int index, out int eyeIndex, out int mouthIndex)
    {
        eyeIndex = mouthIndex = -1;
        if (index < 0 || index >= Presets.Length) return false;
        eyeIndex = Array.IndexOf(Eyes, Presets[index].Eyes);
        mouthIndex = Array.IndexOf(Mouths, Presets[index].Mouth);
        return eyeIndex >= 0 && mouthIndex >= 0;
    }

    internal static bool TryLayout(Size eyes, Size mouth, int mouthOffset,
        out Rectangle eyeRect, out Rectangle mouthRect)
    {
        eyeRect = mouthRect = Rectangle.Empty;
        if (eyes.Width != CanvasWidth || eyes.Height is not (341 or 342) ||
            mouth.Width != CanvasWidth || mouth.Height != 339 ||
            mouthOffset < MinMouthOffset || mouthOffset > MaxMouthOffset) return false;
        eyeRect = new Rectangle(0, 80, eyes.Width, eyes.Height);
        mouthRect = new Rectangle(0, 422 + mouthOffset, mouth.Width, mouth.Height);
        return true;
    }

    internal const int LiveDurationMs = 60_000;
    internal const int MinLiveWidth = 120;
    internal const int MaxLiveWidth = 480;

    internal static bool CanShowLive(CapriInteractionContext context) =>
        context.Enabled && context.CapriActive && !context.VoiceBusy &&
        !context.GestureActive && !context.DesktopTaskActive &&
        !context.Fullscreen && !context.FocusMode &&
        !context.Dragging && !context.Transitioning;

    internal static bool TryParseLive(string payload, out int eye, out int mouth,
        out int offset, out bool flip, out bool panel, out int width, out int corner)
    {
        eye = mouth = offset = width = corner = 0;
        flip = panel = false;
        if (payload.Length > 64) return false;
        var parts = payload.Split(',');
        if (parts.Length != 7 ||
            !int.TryParse(parts[0], out eye) || !int.TryParse(parts[1], out mouth) ||
            !int.TryParse(parts[2], out offset) || parts[3] is not ("0" or "1") ||
            parts[4] is not ("0" or "1") || !int.TryParse(parts[5], out width) ||
            !int.TryParse(parts[6], out corner)) return false;
        flip = parts[3] == "1"; panel = parts[4] == "1";
        return TryPair(eye, mouth, out _, out _) &&
            offset >= MinMouthOffset && offset <= MaxMouthOffset &&
            width >= MinLiveWidth && width <= MaxLiveWidth && corner is >= 0 and <= 5;
    }

    // Positions: top right/left, bottom right/left, middle right/left.
    // Keep the canvas clear of the owner's avatar and dock, and fail closed
    // when no corner fits. No movement of another window or cursor.
    internal static bool TryLiveBounds(Rectangle work, int width, int corner,
        Rectangle avatar, Rectangle dock, out Rectangle bounds)
    {
        bounds = Rectangle.Empty;
        if (width < MinLiveWidth || width > MaxLiveWidth || corner is < 0 or > 5) return false;
        int height = (int)Math.Round(width * (double)CanvasHeight / CanvasWidth);
        const int margin = 12;
        if (work.Width < width + margin * 2 || work.Height < height + margin * 2) return false;
        for (int i = 0; i < 6; i++)
        {
            int c = (corner + i) % 6;
            int y = c < 2 ? work.Top + margin : c < 4 ? work.Bottom - height - margin :
                work.Top + (work.Height - height) / 2;
            var candidate = new Rectangle(c % 2 == 0 ? work.Right - width - margin : work.Left + margin,
                y, width, height);
            if ((!avatar.IsEmpty && candidate.IntersectsWith(avatar)) ||
                (!dock.IsEmpty && candidate.IntersectsWith(dock))) continue;
            bounds = candidate;
            return true;
        }
        return false;
    }

    internal const int BlinkDurationMs = 150;
    internal const int MinBlinkIntervalMs = 2500;
    internal const int MaxBlinkIntervalMs = 5500;
    internal static int NeutralEye => Array.IndexOf(Eyes, "eyes_default.png");
    internal static int BlinkEye => Array.IndexOf(Eyes, "eyes_blink.png");
    // Direction indices clockwise from screen-right. Flip is handled before
    // selection, so the final mirrored image still looks at the cursor.
    private static readonly int[] GazeDirections = Array.ConvertAll(new[] {
        "eyes_look_right.png", "eyes_look_down_right.png", "eyes_look_down.png",
        "eyes_look_down_left.png", "eyes_look_left.png", "eyes_look_up_left.png",
        "eyes_look_up.png", "eyes_look_up_right.png"
    }, name => Array.IndexOf(Eyes, name));

    internal static bool CanTrack(int eye) => eye == NeutralEye || Array.IndexOf(GazeDirections, eye) >= 0;
    internal static bool CanBlink(int eye) => eye >= 0 && eye < Eyes.Length &&
        Eyes[eye] is not ("eyes_blink.png" or "eyes_offline.png" or "eyes_static.png" or
        "eyes_loading.png" or "eyes_x_1.png" or "eyes_x_2.png" or "eyes_sleepy.png");

    internal static int[] NeededEyes(int eye, bool gaze, bool blink)
    {
        var result = new System.Collections.Generic.HashSet<int> { eye };
        if (gaze && CanTrack(eye))
        {
            result.Add(NeutralEye);
            foreach (int direction in GazeDirections) result.Add(direction);
        }
        if (blink && CanBlink(eye)) result.Add(BlinkEye);
        var indices = new int[result.Count];
        result.CopyTo(indices);
        return indices;
    }

    internal static int ResolveEye(int eye, Rectangle bounds, Point pointer,
        bool flip, bool gaze, bool blinking)
    {
        if (blinking && CanBlink(eye)) return BlinkEye;
        if (!gaze || !CanTrack(eye) || bounds.Width <= 0 || bounds.Height <= 0) return eye;
        double x = (double)pointer.X - (bounds.Left + bounds.Width / 2.0);
        double y = (double)pointer.Y - (bounds.Top + bounds.Height * 251.0 / CanvasHeight);
        double deadzone = Math.Max(24, bounds.Width / 6.0);
        if (x*x + y*y <= deadzone*deadzone) return NeutralEye;
        if (flip) x = -x;
        int sector = ((int)Math.Floor(Math.Atan2(y,x) / (Math.PI / 4) + .5) + 8) % 8;
        return GazeDirections[sector];
    }

    internal static bool TryParseLiveAnimation(string payload, out int eye, out int mouth,
        out int offset, out bool flip, out bool panel, out int width, out int position,
        out bool gaze, out bool blink)
    {
        eye = mouth = offset = width = position = 0;
        flip = panel = gaze = blink = false;
        if (payload.Length > 64) return false;
        var parts = payload.Split(',');
        if (parts.Length != 9 || parts[7] is not ("0" or "1") || parts[8] is not ("0" or "1")) return false;
        gaze = parts[7] == "1"; blink = parts[8] == "1";
        return TryParseLive(string.Join(",", parts, 0, 7), out eye, out mouth,
            out offset, out flip, out panel, out width, out position);
    }

    // Diagnostic starts idle, but ordinary voice phases may remain visible.
    // Higher-priority desktop/gesture, transition and fullscreen guards still win.
    internal static bool CanKeepLive(CapriInteractionContext context, string phase, bool otherVoiceWork) =>
        !otherVoiceWork && phase is ("idle" or "recording" or "confirming" or "processing" or "speaking") &&
        CanShowLive(context with { VoiceBusy = false });

    private static readonly int[] SpeechMouths = Array.ConvertAll(new[] {
        "mouth_closed.png", "mouth_half.png", "mouth_open.png", "mouth_round.png", "mouth_wide.png"
    }, name => Array.IndexOf(Mouths, name));

    internal static bool ValidMouthMode(string mode) => mode is "off" or "chunk" or "continuous";

    internal static int[] NeededMouths(int mouth, string mode)
    {
        var result = new System.Collections.Generic.HashSet<int> { mouth };
        if (mode is "chunk" or "continuous")
            foreach (int index in SpeechMouths) result.Add(index);
        var indices = new int[result.Count];
        result.CopyTo(indices);
        return indices;
    }

    internal static int ResolveMouth(int mouth, string mode, string phase, int lipFrame)
    {
        if (mode is not ("chunk" or "continuous") || phase != "speaking") return mouth;
        return SpeechMouths[lipFrame >= 0 && lipFrame < SpeechMouths.Length ? lipFrame : 0];
    }

    internal static bool TryParseLiveSpeech(string payload, out int eye, out int mouth,
        out int offset, out bool flip, out bool panel, out int width, out int position,
        out bool gaze, out bool blink, out string mode)
    {
        eye = mouth = offset = width = position = 0;
        flip = panel = gaze = blink = false;
        mode = "off";
        if (payload.Length > 64) return false;
        var parts = payload.Split(',');
        if (parts.Length != 10 || !ValidMouthMode(parts[9])) return false;
        mode = parts[9];
        return TryParseLiveAnimation(string.Join(",", parts, 0, 9), out eye, out mouth,
            out offset, out flip, out panel, out width, out position, out gaze, out blink);
    }

    internal const int GazeWaitMinMs = 4000, GazeWaitMaxMs = 9000;
    internal const int GazeHoldMinMs = 1000, GazeHoldMaxMs = 2500;
    internal static bool TrackNow(string mode, long now, long start, long end) =>
        mode == "continuous" || (mode == "occasional" && now >= start && now < end);

    internal static bool TryParsePresentation(string payload, out string speechPayload,
        out string gazeMode, out CapriFaceCaptionOptions captions)
    {
        speechPayload = ""; gazeMode = "off"; captions = default;
        if (payload.Length > 320) return false;
        var parts = payload.Split(',');
        if (!CapriAvatarModePolicy.TryOptions(parts,out _) || parts[10] is not ("off" or "occasional" or "continuous") ||
            parts[11] is not ("off" or "text" or "square" or "round" or "video") ||
            parts[12] is not ("below" or "above" or "left" or "right" or "bottom-center" or "top-center" or "free") ||
            !int.TryParse(parts[13], out int w) || w is < 220 or > 640 ||
            !int.TryParse(parts[14], out int font) || font is < 12 or > 28 ||
            !int.TryParse(parts[15], out int gap) || gap is < 0 or > 40 ||
            !int.TryParse(parts[16], out int x)) return false;
        int y = 0; string align = "center"; bool auto = false;
        if (parts.Length == 17)
        {
            if (x is < -200 or > 200 || parts[12] is not ("below" or "above")) return false;
        }
        else
        {
            if (x is < -4000 or > 4000 || !int.TryParse(parts[17],out y) ||
                y is < -4000 or > 4000 || parts[18] is not ("left" or "center" or "right") ||
                parts[19] is not ("0" or "1")) return false;
            align = parts[18]; auto = parts[19]=="1";
        }
        gazeMode = parts[10];
        if (parts[7] != (gazeMode == "off" ? "0" : "1")) return false;
        speechPayload = string.Join(",", parts, 0, 10);
        captions = new(parts[11], parts[12], w, font, gap, x,y,align,auto);
        return TryParseLiveSpeech(speechPayload, out _, out _, out _, out _, out _, out _, out _, out _, out _, out _);
    }

    // Activity cues only: never infer an emotion from private text.
    internal static (int Eye,int Mouth) ActivityFace(int eye,int mouth,string phase,bool enabled)
    {
        if (!enabled) return (eye,mouth);
        return phase switch {
            "recording" => (Array.IndexOf(Eyes,"eyes_target.png"),Array.IndexOf(Mouths,"mouth_closed.png")),
            "confirming" => (Array.IndexOf(Eyes,"eyes_suspicious.png"),Array.IndexOf(Mouths,"mouth_half.png")),
            "processing" => (Array.IndexOf(Eyes,"eyes_loading.png"),Array.IndexOf(Mouths,"mouth_half.png")),
            _ => (eye,mouth)
        };
    }

    internal static int[] ActivityEyes(int eye,int mouth,bool gaze,bool blink,bool auto)
    {
        var set = new System.Collections.Generic.HashSet<int>(NeededEyes(eye,gaze,blink));
        if(auto) foreach(string phase in new[]{"recording","confirming","processing"})
            set.Add(ActivityFace(eye,mouth,phase,true).Eye);
        var result=new int[set.Count]; set.CopyTo(result); return result;
    }
    internal static int[] ActivityMouths(int eye,int mouth,string mode,bool auto)
    {
        var set = new System.Collections.Generic.HashSet<int>(NeededMouths(mouth,mode));
        if(auto) foreach(string phase in new[]{"recording","confirming","processing"})
            set.Add(ActivityFace(eye,mouth,phase,true).Mouth);
        var result=new int[set.Count]; set.CopyTo(result); return result;
    }

    internal const int PatHappyHoldMs = 900;
    internal const int LongThinkingMs = 3000;

    // Select an observed activity or admitted local interaction. This is a
    // presentation policy, not an emotion classifier or tool authorization.
    internal static string PresentationCue(bool enabled,string phase,long phaseAge,
        string patHint,bool patOwnVoice,bool happy)
    {
        if (!enabled) return "base";
        if (phase is "recording" or "confirming") return phase;
        bool reaction = patHint is "warning" or "reject";
        if (reaction && (phase == "idle" || patOwnVoice && phase is ("processing" or "speaking")))
            return patHint == "warning" ? "pat-warning" : "pat-reject";
        if (phase == "processing") return phaseAge >= LongThinkingMs ? "thinking-long" : "processing";
        if (phase == "idle" && happy) return "pat-happy";
        return "base";
    }

    // Mood is an idle-only fallback, never an activity or authorization cue.
    internal static string MoodCue(string existing,bool auto,bool enabled,bool settled,string phase,CapriMood mood)
    {
        if(existing!="base" || !auto || !enabled || !settled || phase!="idle") return existing;
        return mood switch {
            CapriMood.Happy=>"mood-happy", CapriMood.Playful=>"mood-playful",
            CapriMood.Curious=>"mood-curious", CapriMood.Focused=>"mood-focused",
            CapriMood.Sleepy=>"mood-sleepy", _=>existing
        };
    }
    internal static (int Eye,int Mouth) PresentationFace(int eye,int mouth,string cue) =>
        cue switch {
            "pat-happy" or "mood-happy" => (Array.IndexOf(Eyes,"eyes_happy.png"),Array.IndexOf(Mouths,"mouth_smile.png")),
            "speech-teasing" => (Array.IndexOf(Eyes,"eyes_flirty.png"),Array.IndexOf(Mouths,"mouth_smirk.png")),
            "speech-sympathetic" => (Array.IndexOf(Eyes,"eyes_sad.png"),Array.IndexOf(Mouths,"mouth_frown.png")),
            "speech-surprised" => (Array.IndexOf(Eyes,"eyes_excited.png"),Array.IndexOf(Mouths,"mouth_round.png")),
            "speech-relieved" => (Array.IndexOf(Eyes,"eyes_blink.png"),Array.IndexOf(Mouths,"mouth_smile.png")),
            "speech-laughing" => (Array.IndexOf(Eyes,"eyes_laugh.png"),Array.IndexOf(Mouths,"mouth_laugh.png")),
            "speech-cautious" => (Array.IndexOf(Eyes,"eyes_warning.png"),Array.IndexOf(Mouths,"mouth_frown.png")),
            "speech-excited" => (Array.IndexOf(Eyes,"eyes_sparkle.png"),Array.IndexOf(Mouths,"mouth_wide.png")),
            "mood-playful" => (Array.IndexOf(Eyes,"eyes_smug.png"),Array.IndexOf(Mouths,"mouth_grin.png")),
            "mood-curious" => (Array.IndexOf(Eyes,"eyes_surprised.png"),Array.IndexOf(Mouths,"mouth_round.png")),
            "mood-focused" => (Array.IndexOf(Eyes,"eyes_squint.png"),Array.IndexOf(Mouths,"mouth_half.png")),
            "mood-sleepy" => (Array.IndexOf(Eyes,"eyes_sleepy.png"),Array.IndexOf(Mouths,"mouth_closed.png")),
            "pat-warning" => (Array.IndexOf(Eyes,"eyes_warning.png"),Array.IndexOf(Mouths,"mouth_frown.png")),
            "pat-reject" => (Array.IndexOf(Eyes,"eyes_angry.png"),Array.IndexOf(Mouths,"mouth_frown.png")),
            "thinking-long" => (Array.IndexOf(Eyes,"eyes_squint.png"),Array.IndexOf(Mouths,"mouth_half.png")),
            _ => ActivityFace(eye,mouth,cue,true)
        };

    private static readonly string[] ExtraCues = {"pat-happy","pat-warning","pat-reject","thinking-long"};

    private static readonly string[] MoodCues={"mood-happy","mood-playful","mood-curious","mood-focused","mood-sleepy","speech-teasing"};

    internal static (int Eye,int Mouth) AutomaticBase(int eye,int mouth,bool auto) =>
        auto ? (NeutralEye,Array.IndexOf(Mouths,"mouth_closed.png")) : (eye,mouth);

    internal static int[] PresentationEyes(int eye,int mouth,bool gaze,bool blink,bool auto,bool mood=false,bool speech=false)
    {
        var set=new System.Collections.Generic.HashSet<int>(ActivityEyes(eye,mouth,gaze,blink,auto));
        if(auto) foreach(string cue in ExtraCues) set.Add(PresentationFace(eye,mouth,cue).Eye);
        if(auto && mood) foreach(string cue in MoodCues) set.Add(PresentationFace(eye,mouth,cue).Eye);
        if(auto && speech) foreach(string cue in CapriSpeechAccent.Cues) set.Add(PresentationFace(eye,mouth,cue).Eye);
        var result=new int[set.Count]; set.CopyTo(result); return result;
    }
    internal static int[] PresentationMouths(int eye,int mouth,string mode,bool auto,bool mood=false,bool speech=false)
    {
        var set=new System.Collections.Generic.HashSet<int>(ActivityMouths(eye,mouth,mode,auto));
        if(auto) foreach(string cue in ExtraCues) set.Add(PresentationFace(eye,mouth,cue).Mouth);
        if(auto && mood) foreach(string cue in MoodCues) set.Add(PresentationFace(eye,mouth,cue).Mouth);
        if(auto && speech) foreach(string cue in CapriSpeechAccent.Cues) set.Add(PresentationFace(eye,mouth,cue).Mouth);
        var result=new int[set.Count]; set.CopyTo(result); return result;
    }

    internal static bool HappyPatActive(long now,long until) =>
        until >= 0 && now >= until-PatHappyHoldMs && now < until;

    internal static CapriInteractionContext KeepOwnedPat(CapriInteractionContext context,
        long now,long verifiedPress,bool moved,bool ownEscape)
    {
        if (context.Dragging && CapriHeadPatPolicy.PendingTap(verifiedPress,now,moved))
            context=context with {Dragging=false};
        if (ownEscape) context=context with {Transitioning=false};
        return context;
    }

    internal static string LiveGuardReason(CapriInteractionContext context,string phase,bool otherVoiceWork)
    {
        if (!context.Enabled || !context.CapriActive) return "inactive";
        if (context.GestureActive) return "gesture";
        if (context.DesktopTaskActive) return "desktop-task";
        if (context.Fullscreen) return "fullscreen";
        if (context.FocusMode) return "focus-mode";
        if (context.Dragging) return "drag";
        if (context.Transitioning) return "transition";
        if (otherVoiceWork || phase is not ("idle" or "recording" or "confirming" or "processing" or "speaking"))
            return "voice-work";
        return "";
    }
}
