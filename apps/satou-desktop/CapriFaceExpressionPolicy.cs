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
            width >= MinLiveWidth && width <= MaxLiveWidth && corner is >= 0 and <= 3;
    }

    // Corners: top right, top left, bottom right, bottom left.
    // Keep the canvas clear of the owner's avatar and dock, and fail closed
    // when no corner fits. No movement of another window or cursor.
    internal static bool TryLiveBounds(Rectangle work, int width, int corner,
        Rectangle avatar, Rectangle dock, out Rectangle bounds)
    {
        bounds = Rectangle.Empty;
        if (width < MinLiveWidth || width > MaxLiveWidth || corner is < 0 or > 3) return false;
        int height = (int)Math.Round(width * (double)CanvasHeight / CanvasWidth);
        const int margin = 12;
        if (work.Width < width + margin * 2 || work.Height < height + margin * 2) return false;
        for (int i = 0; i < 4; i++)
        {
            int c = (corner + i) % 4;
            var candidate = new Rectangle(c % 2 == 0 ? work.Right - width - margin : work.Left + margin,
                c < 2 ? work.Top + margin : work.Bottom - height - margin, width, height);
            if ((!avatar.IsEmpty && candidate.IntersectsWith(avatar)) ||
                (!dock.IsEmpty && candidate.IntersectsWith(dock))) continue;
            bounds = candidate;
            return true;
        }
        return false;
    }
}
