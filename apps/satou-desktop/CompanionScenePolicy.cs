using System;
using System.Collections.Generic;
using System.Drawing;

namespace Satou.Desktop;

// Pure screen geometry for optional, user-controlled 2D companion poses.
// Never enumerates windows, activates apps or reads window content.
internal static class CompanionScenePolicy
{
    internal const int MinimumPerchWidth = 200;

    // C6.13: when Capri physically rests across its own dock, dock chrome
    // must remain below the seated sprite even after hover UI disappears.
    // Only the visual overlap matters; no dock preference is changed.
    internal static bool CapriSeatAboveDock(bool isCapri, bool seated,
        bool avatarVisible, Rectangle sprite, Rectangle dock) =>
        isCapri && seated && avatarVisible && !sprite.IsEmpty &&
        !dock.IsEmpty && sprite.IntersectsWith(dock);

    // C4.3 owner contract: when Always On Top is explicitly ON, the
    // avatar stays in front of its own dock in every visible pose,
    // including bubble-only, idle, floating, perched and laydown.
    // This doesn't lift the dock or activate another window.
    internal static bool AvatarAboveOwnDock(bool isCapri, bool alwaysOnTop,
        bool avatarVisible, Rectangle sprite, Rectangle dock) =>
        isCapri && alwaysOnTop && avatarVisible &&
        !sprite.IsEmpty && !dock.IsEmpty && sprite.IntersectsWith(dock);

    // S15 C6.9: interactive Settings/Chat may stay focused while Capri is
    // visually above dock/windows. Do not reassert in front of active radial
    // menus, and preserve Satou's existing Settings/Chat precedence.
    internal static bool AllowAvatarTopmostReassert(
        bool isCapri, bool settingsVisible, bool chatVisible,
        bool radialOrCategoryMenuVisible) =>
        !radialOrCategoryMenuVisible &&
        (isCapri || (!settingsVisible && !chatVisible));

    // All Capri event clips share the same global display-height scale.
    // Retain native cell aspect ratio; do not shrink individual poses.
    internal static float PoseScale(string? clip) => 1f;

    // Upright body clips share the existing standing pivot. Previously
    // generic glitch started 21 source pixels above standing idle.
    internal static int StandingTop(int windowHeight, int displayHeight) =>
        (int)Math.Round(windowHeight - 7f - 363f * displayHeight / 384f);

    // Modern idle and its native glitch share the SAME pixel pivot, even
    // though the old generic glitch used a different-sized 240px sheet.
    internal const int ModernStandingAnchorShift = 11;

    internal static int IdleGlitchAnchorShift(string? clip) =>
        clip is "idle_blink_glitch" or "idle_blink_glitch_flipped"
            ? ModernStandingAnchorShift : 0;

    internal static int EventTop(string clip, int windowHeight,
        int displayHeight, int cellHeight) =>
        clip is "glitch" or "walk" or "wake" or
            "idle_blink_glitch" or "idle_blink_glitch_flipped"
            ? StandingTop(windowHeight, displayHeight)
            : (int)Math.Round(windowHeight - 7f -
                cellHeight * displayHeight / 384f);

    // Drag is positional only. Explicit facing actions and horizontal
    // walking remain responsible for orientation.
    internal static int FacingDuringDrag(int prior) =>
        prior is (-1 or 1) ? prior : -1;

    // Free Capri drag: no top or side screen clamps. Bottom remains
    // bounded so taskbar overhang is usable. Dock recall is recovery.
    internal static Point FreeDrag(Point proposed, Size actor,
        Rectangle screen, int displayHeight) =>
        new Point(proposed.X, Math.Min(proposed.Y,
            Math.Max(screen.Top, screen.Bottom - actor.Height +
                BottomOverflowAllowance(actor, displayHeight))));

    internal static int BottomOverflowAllowance(Size actor, int displayHeight) =>
        Math.Clamp((int)Math.Ceiling(Math.Max(1, displayHeight) * .48),
            0, Math.Max(0, actor.Height - 48));

    // Taskbar uses the visible ledge, not the bottom of the WinForms
    // rectangle. Legs may extend off screen, but at least 48px of the
    // avatar remains available for dragging/recall.
    // Contact with a horizontal ledge is tested at the calibrated body
    // anchor, not the entire transparent rectangle or the mouse pointer.
    // A seated sprite can extend below the title bar and taskbar.
    internal static bool OnSupportedLedge(Point origin, Size actor,
        Rectangle surface, int anchorY, Point offset, int tolerance = 28)
    {
        if (surface.Width <= 0 || surface.Height <= 0) return false;
        long x = (long)origin.X + actor.Width / 2;
        long y = (long)origin.Y + anchorY - offset.Y;
        return x >= (long)surface.Left - tolerance &&
            x <= (long)surface.Right + tolerance &&
            Math.Abs(y - surface.Top) <= tolerance;
    }

    internal static int TaskbarAnchor(Size actor, int displayHeight, bool lying) =>
        lying ? actor.Height - 7 - (int)Math.Round(84.0 * displayHeight / 384.0)
            : SeatYWithinAvatar(actor, displayHeight);

    internal static int TaskbarY(Rectangle screen, int ledgeY,
        Size actor, int displayHeight, bool lying)
    {
        int pivot = TaskbarAnchor(actor, displayHeight, lying);
        int requested = ledgeY - pivot;
        int maxY = Math.Max(screen.Top,
            screen.Bottom - actor.Height + BottomOverflowAllowance(actor, displayHeight));
        return Math.Clamp(requested, screen.Top, maxY);
    }

    internal static Point ClampDrag(Point proposed, Size actor,
        Rectangle screen, int displayHeight, bool allowBottomOverflow)
    {
        int extra = allowBottomOverflow
            ? BottomOverflowAllowance(actor, displayHeight) : 0;
        return new Point(
            Math.Clamp(proposed.X, screen.Left,
                Math.Max(screen.Left, screen.Right - actor.Width)),
            Math.Clamp(proposed.Y, screen.Top,
                Math.Max(screen.Top, screen.Bottom - actor.Height + extra)));
    }

    internal static bool EligibleWindow(Rectangle window, Rectangle screen,
        bool isMaximized)
    {
        // A real titlebar can be at the top of the monitor; the sprite may
        // be partially outside the display. Maximized/fullscreen apps remain excluded.
        if (isMaximized || window.Width < MinimumPerchWidth ||
            window.Height < 110 || screen.Width < 1 || screen.Height < 1)
            return false;
        Rectangle overlap = Rectangle.Intersect(window, screen);
        if (overlap.Width < MinimumPerchWidth ||
            overlap.Height < 90) return false;
        if (window.Top < screen.Top - 16 ||
            window.Top >= screen.Bottom - 100) return false;
        if (overlap.Width >= screen.Width * 0.96 &&
            overlap.Height >= screen.Height * 0.90)
            return false;
        return true;
    }

    // A resting character needs a visible titlebar above its feet but
    // not the unused empty space of an upright 384px canvas. Position
    // by the actual seated reference point, not standing's baseline.
    internal static int SurfaceAnchorOffset(Size actor, int displayHeight) =>
        actor.Height - 7 - (int)Math.Round(140.0 *
            Math.Max(1, displayHeight) / 384.0);


    internal static int FacingAfterHorizontalDrag(int prior, int horizontalDelta,
        int threshold = 4) =>
        horizontalDelta >= threshold ? 1 :
        horizontalDelta <= -threshold ? -1 :
        prior is (-1 or 1) ? prior : -1;

    // Dragging idle immediately enters dangle. For an existing perch
    // or laydown, sliding on the ledge preserves that emote; lifting
    // about 40px upwards detaches it into dangle until release.
    internal static bool UseDangleWhileDragging(string pose, int dx,
        int dy, bool beyondScreen)
    {
        if (Math.Abs((long)dx) + Math.Abs((long)dy) <= 6) return false;
        if (beyondScreen) return true;
        if (pose is "perch" or "laydown" or "sleep")
            return dy <= -40;
        return true;
    }

    // Choose the nearest valid ledge, never the first window by Z order.
    internal static int NearestSurfaceIndex(Point reference,
        IReadOnlyList<Point> candidates)
    {
        int best = -1;
        long distance = long.MaxValue;
        for (int i = 0; i < candidates.Count; i++)
        {
            long dx = (long)candidates[i].X - reference.X;
            long dy = (long)candidates[i].Y - reference.Y;
            long score = dx * dx + dy * dy;
            if (score >= distance) continue;
            best = i;
            distance = score;
        }
        return best;
    }

    internal static bool OutsideSafeArea(Point location, Size actor,
        Rectangle bounds, int tolerance = 12) =>
        actor.Width > 0 && actor.Height > 0 &&
        (location.X < bounds.Left - tolerance ||
         location.Y < bounds.Top - tolerance ||
         location.X + actor.Width > bounds.Right + tolerance ||
         location.Y + actor.Height > bounds.Bottom + tolerance);


    // Retain the public smoke-test surface helper name.
    internal static int SeatYWithinAvatar(Size actor, int displayHeight) =>
        SurfaceAnchorOffset(actor, displayHeight);

    internal static bool TryPlaceOnTop(Rectangle surface, Rectangle screen,
        Size actor, int displayHeight, out Point position,
        int? preferredCenterX = null, bool anchorOnly = false)
    {
        position = Point.Empty;
        if (actor.Width < 1 || actor.Height < 1 ||
            surface.Width < MinimumPerchWidth || surface.Height < 1 ||
            screen.Width < actor.Width || screen.Height < actor.Height)
            return false;
        // Require the surface's horizontal ledge and top edge to actually
        // be on this screen; do not infer where invisible windows are.
        int ledgeLeft = Math.Max(surface.Left, screen.Left);
        int ledgeRight = Math.Min(surface.Right, screen.Right);
        if (ledgeRight - ledgeLeft < (anchorOnly ? MinimumPerchWidth :
            Math.Max(MinimumPerchWidth, actor.Width)))
            return false;
        if (surface.Top < screen.Top - 16 || surface.Top >= screen.Bottom)
            return false;
        int center = Math.Clamp(preferredCenterX ?? (surface.Left + surface.Width / 2),
            anchorOnly ? ledgeLeft : ledgeLeft + actor.Width / 2,
            anchorOnly ? ledgeRight : ledgeRight - actor.Width / 2);
        int x = anchorOnly ? center - actor.Width / 2 :
            Math.Clamp(center - actor.Width / 2,
                screen.Left, screen.Right - actor.Width);
        int y = surface.Top - SeatYWithinAvatar(actor, displayHeight);
        if (y + actor.Height > screen.Bottom || y + actor.Height <= screen.Top)
            return false;
        position = new Point(x, y);
        return true;
    }

    // Inset applies to the pose anchor, not the transparent form. On a
    // narrow ledge reduce the inset symmetrically rather than losing it.
    internal static int LedgeCenter(int left, int right, int inset, double sample)
    {
        int width = Math.Max(0, right - left);
        int pad = Math.Clamp(inset, 0, width * 2 / 5);
        int start = left + pad, end = right - pad;
        double value = double.IsFinite(sample) ? Math.Clamp(sample, 0, 1) : .5;
        return start + (int)Math.Round((end - start) * value);
    }

    // 0=random, 1=inward, 2=outward, 3=left, 4=right, 5=keep.
    internal static int RestFacing(int mode, int center, Rectangle ledge,
        int prior, double sample)
    {
        int random = sample < .5 ? -1 : 1;
        int middle = ledge.Left + ledge.Width / 2;
        int inward = center == middle ? random : center < middle ? 1 : -1;
        return mode switch {
            0 => random, 1 => inward, 2 => -inward, 3 => -1, 4 => 1,
            _ => FacingDuringDrag(prior)
        };
    }

    internal static bool Chance(int percent, double sample) =>
        percent >= 100 || (percent > 0 && sample >= 0 && sample < percent / 100.0);

    // Zero disables an option. Eligible weights are normalized; no
    // positive option means idle, never an unrequested fallback event.
    internal static string Weighted(double sample,
        params (string Event, int Weight)[] options)
    {
        int total = 0;
        foreach (var item in options) total += Math.Clamp(item.Weight, 0, 100);
        if (total == 0) return "idle";
        double draw = (double.IsFinite(sample) ? Math.Clamp(sample, 0, .999999) : 0) * total;
        foreach (var item in options)
        {
            draw -= Math.Clamp(item.Weight, 0, 100);
            if (draw < 0) return item.Event;
        }
        return "idle";
    }

    // Contact is based on the body-center X and either the standing baseline
    // or the mouse release near the ledge. Both points must be horizontally close.
    internal static int DropLedgeDistance(Rectangle ledge, int bodyX, int feetY,
        Point pointer, int tolerance = 56)
    {
        if (ledge.Width < MinimumPerchWidth || ledge.Height <= 0 ||
            bodyX < ledge.Left - tolerance || bodyX > ledge.Right + tolerance)
            return int.MaxValue;
        long distance = Math.Abs((long)feetY - ledge.Top);
        if (pointer.X >= ledge.Left - tolerance && pointer.X <= ledge.Right + tolerance)
            distance = Math.Min(distance, Math.Abs((long)pointer.Y - ledge.Top));
        return distance <= tolerance ? (int)distance : int.MaxValue;
    }

    internal static bool DropReady(long due, long now, Point original, Point current,
        bool held) =>
        held && due >= 0 && now >= due && original == current;

    internal static string DropRestPose(int mode, bool perch, bool laydown, double sample) =>
        mode == 1 ? (perch ? "perch" : "idle") :
        mode == 2 ? (laydown ? "laydown" : "idle") :
        perch && laydown ? (sample < .5 ? "perch" : "laydown") :
        perch ? "perch" : laydown ? "laydown" : "idle";

    // Resting never changes the requested topmost preference. Occlusion
    // is independent visual suppression, not a z-order preference.
    internal static bool EffectiveTopmost(bool requested, bool windowRest) => requested;

    internal static double RelativeLedgeAnchor(Rectangle window, int center) =>
        window.Width <= 0 ? .5 : Math.Clamp((center - (double)window.Left) / window.Width, 0, 1);

    internal static int FollowLedgeCenter(Rectangle window, Rectangle screen,
        double fraction, int inset)
    {
        int left = Math.Max(window.Left, screen.Left);
        int right = Math.Min(window.Right, screen.Right);
        int lo = LedgeCenter(left, right, inset, 0);
        int hi = LedgeCenter(left, right, inset, 1);
        double f = double.IsFinite(fraction) ? Math.Clamp(fraction, 0, 1) : .5;
        int desired = window.Left + (int)Math.Round(window.Width * f);
        return Math.Clamp(desired, lo, hi);
    }

    internal static bool CoversRestingAvatar(Rectangle foreground, Rectangle screen,
        Rectangle workArea, Rectangle actor, bool maximized)
    {
        if (foreground.IsEmpty || screen.IsEmpty || actor.IsEmpty) return false;
        Rectangle visibleActor = Rectangle.Intersect(actor, screen);
        if (visibleActor.Width <= 0 || visibleActor.Height <= 0) return false;
        Rectangle target = maximized && !workArea.IsEmpty ? workArea : screen;
        Rectangle cover = Rectangle.Intersect(foreground, target);
        // Maximized standard windows fill the working area; borderless
        // fullscreen fills physical monitor bounds (allow a few border pixels).
        bool fills = cover.Width >= target.Width - 16 &&
            cover.Height >= target.Height - 16;
        Rectangle overlap = Rectangle.Intersect(foreground, visibleActor);
        return fills && overlap.Width > 0 && overlap.Height > 0;
    }

    // Screen-space intersection translated to the avatar's client region.
    internal static Rectangle LocalOcclusion(Rectangle actor, Rectangle cover)
    {
        Rectangle overlap = Rectangle.Intersect(actor, cover);
        return overlap.Width <= 0 || overlap.Height <= 0 ? Rectangle.Empty :
            new Rectangle(overlap.X - actor.X, overlap.Y - actor.Y, overlap.Width, overlap.Height);
    }

    // Subtract the union of front windows from the visible avatar rectangle.
    // Bounding the fragment count prevents pathological desktop layouts from
    // causing excessive work. Partial clipping remains available on fallback.
    internal static bool FullyCovered(Rectangle area, IReadOnlyList<Rectangle> covers)
    {
        if (area.Width <= 0 || area.Height <= 0) return false;
        var remaining = new List<Rectangle> { area };
        foreach (Rectangle cover in covers)
        {
            var next = new List<Rectangle>();
            foreach (Rectangle r in remaining)
            {
                Rectangle i = Rectangle.Intersect(r, cover);
                if (i.Width <= 0 || i.Height <= 0) { next.Add(r); continue; }
                if (r.Top < i.Top) next.Add(Rectangle.FromLTRB(r.Left, r.Top, r.Right, i.Top));
                if (i.Bottom < r.Bottom) next.Add(Rectangle.FromLTRB(r.Left, i.Bottom, r.Right, r.Bottom));
                if (r.Left < i.Left) next.Add(Rectangle.FromLTRB(r.Left, i.Top, i.Left, i.Bottom));
                if (i.Right < r.Right) next.Add(Rectangle.FromLTRB(i.Right, i.Top, r.Right, i.Bottom));
                if (next.Count > 4096) return false;
            }
            remaining = next;
            if (remaining.Count == 0) return true;
        }
        return false;
    }

    internal static bool TryRandomPosition(Rectangle screen, Size actor,
        int xDraw, int yDraw, out Point position)
    {
        position = Point.Empty;
        if (actor.Width < 1 || actor.Height < 1 ||
            screen.Width < actor.Width || screen.Height < actor.Height)
            return false;
        int slackX = screen.Width - actor.Width;
        int slackY = screen.Height - actor.Height;
        position = new Point(
            screen.Left + (int)Math.Clamp(xDraw, 0, slackX),
            screen.Top + (int)Math.Clamp(yDraw, 0, slackY));
        return true;
    }

    // Deterministic bounded scheduling. No background thread or OS timer.
    internal static long NextAmbientDelayMs(int seconds, double random01)
    {
        int duration = Math.Clamp(seconds, 30, 360);
        double sample = Math.Clamp(random01, 0, 0.999999);
        return (long)Math.Round(duration * (0.75 + sample * 0.5) * 1000);
    }

    // An independent, frequent idle glitch timer, not coupled to large
    // random events. No work is scheduled when random mode is disabled.
    internal static long NextGlitchDelayMs(int seconds, double random01)
    {
        int duration = Math.Clamp(seconds, 5, 180);
        double sample = Math.Clamp(random01, 0, 0.999999);
        return (long)Math.Round(duration * (0.8 + sample * 0.4) * 1000);
    }

    internal static long NextMoveDelayMs(int seconds, double random01)
    {
        int duration = Math.Clamp(seconds, 15, 360);
        double sample = Math.Clamp(random01, 0, 0.999999);
        return (long)Math.Round(duration * (0.8 + sample * 0.4) * 1000);
    }

    internal static long NextMoveDelayRangeMs(int minSeconds,
        int maxSeconds, double random01)
    {
        int min = Math.Clamp(minSeconds, 15, 360);
        int max = Math.Clamp(maxSeconds, min, 360);
        double fraction = Math.Clamp(random01, 0.0, 0.999999);
        return (long)Math.Round((min + (max - min) * fraction) * 1000);
    }

    internal static long PoseDurationMs(string pose, int sleepSeconds,
        int perchSeconds, int laydownSeconds)
    {
        int seconds = pose switch {
            "sleep" => sleepSeconds,
            "perch" => perchSeconds,
            "laydown" => laydownSeconds,
            _ => 0
        };
        return seconds == 0 ? 0 :
            Math.Clamp(seconds, 5, 600) * 1000L;
    }

    // Match the dock recall's duration exactly, never stretch to the
    // original 1.7-second two-clip cycle. Ambient events skip arrive.
    internal static bool ShouldPlayArrive(bool ambient, bool classic,
        bool hasArriveSprite, string style) =>
        !ambient && classic && hasArriveSprite && style != "off";

    internal static int TeleportFrame(long elapsedMs, int durationMs,
        int frameCount, bool firstHalf)
    {
        if (durationMs <= 0 || frameCount <= 0) return 0;
        int phaseDuration = Math.Max(1, durationMs / 2);
        long phaseAge = firstHalf
            ? Math.Clamp(elapsedMs, 0, phaseDuration)
            : Math.Clamp(elapsedMs - phaseDuration, 0, phaseDuration);
        return Math.Clamp((int)(phaseAge * frameCount / phaseDuration),
            0, frameCount - 1);
    }

    internal static long NextTurnDelayMs(int seconds, double random01)
    {
        int bounded = Math.Clamp(seconds, 10, 360);
        double sample = Math.Clamp(random01, 0.0, 0.999999);
        return (long)Math.Round(bounded * (0.8 + sample * 0.4) * 1000);
    }

    // Deterministic random plan. Index 0/1 horizontal left/right;
    // 2/3 vertical up/down. Negative or extreme PRNG samples are safe.
    internal readonly record struct RandomMove(
        int AxisIndex, bool Vertical, int Direction,
        int DistancePx, int SpeedPx);
    internal static RandomMove ChooseMove(int directionDraw,
        int distanceDraw, int speedDraw, int minDistance, int maxDistance,
        int minSpeed, int maxSpeed)
    {
        int loDistance = Math.Clamp(minDistance,
            AvatarWalkController.MinDistance, AvatarWalkController.MaxDistance);
        int hiDistance = Math.Clamp(maxDistance, loDistance,
            AvatarWalkController.MaxDistance);
        int loSpeed = Math.Clamp(minSpeed,
            AvatarWalkController.MinSpeed, AvatarWalkController.MaxSpeed);
        int hiSpeed = Math.Clamp(maxSpeed, loSpeed,
            AvatarWalkController.MaxSpeed);
        int axis = (int)(Math.Abs((long)directionDraw) % 4);
        return new RandomMove(axis, axis >= 2,
            (axis % 2 == 0) ? -1 : 1,
            loDistance + (int)(Math.Abs((long)distanceDraw) %
                ((long)hiDistance - loDistance + 1)),
            loSpeed + (int)(Math.Abs((long)speedDraw) %
                ((long)hiSpeed - loSpeed + 1)));
    }

    // Original Capri Classic 240×384 sprite sheet timings:
    // leave: 12 @15FPS; arrive: 14 @15FPS. Exact phase boundaries are
    // deterministic even if one WinForms tick arrives late.
    internal const int NativeLeaveMs = 800;
    internal const int NativeArriveMs = 934;
    internal const int NativeTeleportMs = NativeLeaveMs + NativeArriveMs;
    internal static string TeleportPhase(long elapsedMs) =>
        elapsedMs < NativeLeaveMs ? "leave" :
        elapsedMs < NativeTeleportMs ? "arrive" : "done";

    internal static string SelectAmbient(double sample,
        bool canPose, bool canTeleport)
    {
        double value = Math.Clamp(sample, 0, 0.999999);
        if (canPose && canTeleport)
            return value < .18 ? "glitch" : value < .32 ? "dance"
                : value < .46 ? "sleep" : value < .62 ? "perch"
                : value < .78 ? "laydown" : "teleport";
        if (canPose)
            return value < .20 ? "glitch" : value < .36 ? "dance"
                : value < .53 ? "sleep" : value < .75 ? "perch"
                : "laydown";
        if (canTeleport) return value < .5 ? "glitch" : "teleport";
        return "glitch";
    }
}
