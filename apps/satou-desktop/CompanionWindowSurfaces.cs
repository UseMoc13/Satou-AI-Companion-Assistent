using System;
using System.Collections.Generic;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace Satou.Desktop;

// Bounds only. No screenshot, OCR, app title, accessibility content,
// keyboard/mouse simulation, or background window activation.
internal static class CompanionWindowSurfaces
{
    [StructLayout(LayoutKind.Sequential)]
    private struct RECT
    {
        public int Left, Top, Right, Bottom;
        public Rectangle Bounds => System.Drawing.Rectangle.FromLTRB(Left, Top, Right, Bottom);
    }

    private delegate bool WindowEnum(IntPtr handle, IntPtr state);

    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool EnumWindows(WindowEnum callback, IntPtr state);
    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetWindowRect(IntPtr handle, out RECT bounds);
    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool IsWindowVisible(IntPtr handle);
    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool IsIconic(IntPtr handle);
    [DllImport("user32.dll")]
    private static extern uint GetWindowThreadProcessId(IntPtr handle,
        out uint processId);

    private static bool TryBounds(IntPtr handle, out Rectangle bounds)
    {
        bounds = Rectangle.Empty;
        if (handle == IntPtr.Zero || !IsWindowVisible(handle) ||
            IsIconic(handle) || !GetWindowRect(handle, out var raw))
            return false;
        bounds = raw.Bounds;
        return bounds.Width >= CompanionScenePolicy.MinimumPerchWidth &&
            bounds.Height >= 90 &&
            bounds.Width <= 12000 && bounds.Height <= 9000;
    }

    // Called only after a user chooses Perch Window (or opts in to ambient
    // window actions). Enumerate a bounded set in Z order; never touch the
    // window, bring it to front, or record its title/process name.
    internal static bool TryFindVisibleWindow(Screen screen, Size actor,
        int displayHeight, out IntPtr handle, out Point point)
    {
        handle = IntPtr.Zero;
        point = Point.Empty;
        var choices = new List<(IntPtr Handle, Point Position)>();
        try
        {
            EnumWindows((candidate, _) =>
            {
                if (choices.Count >= 16) return false;
                if (!TryBounds(candidate, out var bounds)) return true;
                GetWindowThreadProcessId(candidate, out uint pid);
                if (pid == (uint)Environment.ProcessId) return true;
                if (CompanionScenePolicy.TryPlaceOnTop(bounds,
                        screen.Bounds, actor, displayHeight, out var target))
                    choices.Add((candidate, target));
                return true;
            }, IntPtr.Zero);
            if (choices.Count == 0) return false;
            handle = choices[0].Handle;
            point = choices[0].Position;
            return true;
        }
        catch (Exception e) when (e is DllNotFoundException or
            EntryPointNotFoundException or System.ComponentModel.Win32Exception)
        {
            return false;
        }
    }

    internal static bool TryFollow(IntPtr handle, Screen screen, Size actor,
        int displayHeight, out Point position)
    {
        position = Point.Empty;
        try
        {
            if (!TryBounds(handle, out var bounds)) return false;
            return CompanionScenePolicy.TryPlaceOnTop(bounds, screen.Bounds,
                actor, displayHeight, out position);
        }
        catch (Exception e) when (e is DllNotFoundException or
            EntryPointNotFoundException)
        {
            return false;
        }
    }

    internal static bool TryTaskbar(Screen screen, Size actor,
        int displayHeight, out Point position)
    {
        var work = screen.WorkingArea;
        int seat = CompanionScenePolicy.SeatYWithinAvatar(actor, displayHeight);
        int y = Math.Min(work.Bottom, screen.Bounds.Bottom - actor.Height + seat);
        return CompanionScenePolicy.TryPlaceOnTop(
            new Rectangle(work.Left, y, work.Width, 1),
            screen.Bounds, actor, displayHeight, out position);
    }
}
