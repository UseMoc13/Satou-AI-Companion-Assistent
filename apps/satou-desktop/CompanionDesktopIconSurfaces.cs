using System;
using System.Collections.Generic;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace Satou.Desktop;

// Windows Shell desktop icon *rectangles only*. Never retrieves names,
// selected items, file paths, icon images, or user file contents.
// Unsupported shell hosts fail closed: gravity continues to another ledge.
internal static class CompanionDesktopIconSurfaces
{
    private const uint LvmFirst = 0x1000, LvmGetItemCount = LvmFirst + 4,
        LvmGetItemRect = LvmFirst + 14,
        LvmGetItemPosition = LvmFirst + 16;
    private const uint SmtoAbortIfHung = 0x0002;
    private const uint ProcessVmOperation = 0x0008, ProcessVmRead = 0x0010,
        ProcessVmWrite = 0x0020;
    private const uint MemCommitReserve = 0x3000, MemRelease = 0x8000,
        PageReadWrite = 0x04;
    private const int MaximumIcons = 400;

    [StructLayout(LayoutKind.Sequential)]
    private struct RECT { public int Left, Top, Right, Bottom; }
    [StructLayout(LayoutKind.Sequential)]
    private struct POINT { public int X, Y; }

    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern IntPtr FindWindow(string cls, string? caption);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern IntPtr FindWindowEx(IntPtr parent, IntPtr after,
        string cls, string? caption);
    [DllImport("user32.dll")]
    private static extern uint GetWindowThreadProcessId(IntPtr hwnd,
        out uint processId);
    [DllImport("user32.dll")]
    private static extern bool ClientToScreen(IntPtr hwnd, ref POINT point);
    [DllImport("user32.dll", SetLastError = true)]
    private static extern IntPtr SendMessageTimeout(IntPtr hwnd, uint message,
        UIntPtr wParam, IntPtr lParam, uint flags, uint timeout, out UIntPtr result);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
    [DllImport("kernel32.dll")]
    private static extern bool CloseHandle(IntPtr handle);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr VirtualAllocEx(IntPtr process, IntPtr address,
        UIntPtr size, uint type, uint protection);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool VirtualFreeEx(IntPtr process, IntPtr address,
        UIntPtr size, uint freeType);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool WriteProcessMemory(IntPtr process, IntPtr address,
        byte[] buffer, UIntPtr size, out UIntPtr written);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool ReadProcessMemory(IntPtr process, IntPtr address,
        byte[] buffer, UIntPtr size, out UIntPtr read);

    private static long lastScan = long.MinValue;
    private static Rectangle[] snapshot = Array.Empty<Rectangle>();

    private static IntPtr DesktopList()
    {
        IntPtr program = FindWindow("Progman", null);
        IntPtr view = FindWindowEx(program, IntPtr.Zero, "SHELLDLL_DefView", null);
        IntPtr worker = IntPtr.Zero;
        for (int i = 0; view == IntPtr.Zero && i < 12; i++)
        {
            worker = FindWindowEx(IntPtr.Zero, worker, "WorkerW", null);
            if (worker == IntPtr.Zero) break;
            view = FindWindowEx(worker, IntPtr.Zero, "SHELLDLL_DefView", null);
        }
        return view == IntPtr.Zero ? IntPtr.Zero :
            FindWindowEx(view, IntPtr.Zero, "SysListView32", null);
    }

    private static Rectangle[] Snapshot(long now)
    {
        if (lastScan != long.MinValue && now - lastScan >= 0 &&
            now - lastScan < 450) return snapshot;
        lastScan = now;
        snapshot = Array.Empty<Rectangle>();
        try
        {
            IntPtr list = DesktopList();
            if (list == IntPtr.Zero || !ClientOrigin(list, out POINT origin))
                return snapshot;
            GetWindowThreadProcessId(list, out uint pid);
            if (pid == 0) return snapshot;
            IntPtr process = OpenProcess(ProcessVmOperation | ProcessVmRead |
                ProcessVmWrite, false, pid);
            if (process == IntPtr.Zero) return snapshot;
            try
            {
                if (SendMessageTimeout(list, LvmGetItemCount, UIntPtr.Zero,
                    IntPtr.Zero, SmtoAbortIfHung, 40, out UIntPtr countResult) == IntPtr.Zero)
                    return snapshot;
                int count = (int)Math.Min((ulong)MaximumIcons, countResult.ToUInt64());
                if (count <= 0) return snapshot;
                IntPtr remote = VirtualAllocEx(process, IntPtr.Zero,
                    (UIntPtr)16, MemCommitReserve, PageReadWrite);
                if (remote == IntPtr.Zero) return snapshot;
                try
                {
                    var icons = new List<Rectangle>(count);
                    byte[] request = new byte[16]; // RECT.Left = LVIR_BOUNDS (0)
                    byte[] result = new byte[16];
                    long started = Environment.TickCount64;
                    for (int index = 0; index < count; index++)
                    {
                        // A stalled Explorer must never block avatar redraw
                        // across the full icon collection.
                        if (Environment.TickCount64 - started > 180) break;
                        if (!WriteProcessMemory(process, remote, request,
                            (UIntPtr)16, out var written) || written.ToUInt64() != 16)
                            break;
                        bool gotRect = SendMessageTimeout(list, LvmGetItemRect,
                            (UIntPtr)(uint)index, remote, SmtoAbortIfHung, 30,
                            out UIntPtr ok) != IntPtr.Zero && ok != UIntPtr.Zero;
                        int left, top, right, bottom;
                        if (gotRect)
                        {
                            if (!ReadProcessMemory(process, remote, result,
                                (UIntPtr)16, out var read) || read.ToUInt64() != 16)
                                break;
                            left = BitConverter.ToInt32(result, 0) + origin.X;
                            top = BitConverter.ToInt32(result, 4) + origin.Y;
                            right = BitConverter.ToInt32(result, 8) + origin.X;
                            bottom = BitConverter.ToInt32(result, 12) + origin.Y;
                        }
                        else
                        {
                            // Explorer implementations can refuse LVIR_BOUNDS.
                            // LVM_GETITEMPOSITION returns only the icon's
                            // client-space POINT, never its name or contents.
                            if (SendMessageTimeout(list, LvmGetItemPosition,
                                (UIntPtr)(uint)index, remote, SmtoAbortIfHung, 30,
                                out ok) == IntPtr.Zero || ok == UIntPtr.Zero ||
                                !ReadProcessMemory(process, remote, result,
                                    (UIntPtr)8, out var read) || read.ToUInt64() != 8)
                                continue;
                            left = BitConverter.ToInt32(result, 0) + origin.X;
                            top = BitConverter.ToInt32(result, 4) + origin.Y;
                            right = left + 84; bottom = top + 96;
                        }
                        // Reject nonsensical geometry, empty cells and giant
                        // rectangles that could be a desktop window itself.
                        if (right > left + 16 && bottom > top + 8 &&
                            right - left <= 350 && bottom - top <= 240)
                            icons.Add(Rectangle.FromLTRB(left, top, right, bottom));
                    }
                    snapshot = icons.ToArray();
                }
                finally { VirtualFreeEx(process, remote, UIntPtr.Zero, MemRelease); }
            }
            finally { CloseHandle(process); }
        }
        catch (Exception e) when (e is DllNotFoundException or
            EntryPointNotFoundException or OverflowException or ArgumentException)
        {
            snapshot = Array.Empty<Rectangle>();
        }
        return snapshot;
    }

    private static bool ClientOrigin(IntPtr list, out POINT point)
    {
        point = new POINT();
        return ClientToScreen(list, ref point);
    }

    // Drag-release contact is different from falling: a desktop folder
    // icon may already sit above Capri's standing-form feet. Use pointer
    // and visible-body geometry without requiring a downward Y crossing.
    // This handles folders, shortcuts and files identically in Explorer.
    internal static bool TryDropIcon(Screen screen, Rectangle visibleBody,
        Point pointer, long now, out Rectangle selected)
    {
        selected = Rectangle.Empty;
        int bestDistance = int.MaxValue;
        foreach (var icon in Snapshot(now))
        {
            if (!icon.IntersectsWith(screen.Bounds) ||
                !CapriDropContactPolicy.OnDesktopIcon(icon, visibleBody, pointer) ||
                !CompanionWindowSurfaces.DesktopIconExposed(screen, icon))
                continue;
            int distance = Math.Abs(pointer.X - (icon.Left + icon.Width / 2)) +
                Math.Abs(pointer.Y - icon.Top);
            if (distance >= bestDistance) continue;
            bestDistance = distance;
            selected = icon;
        }
        return !selected.IsEmpty;
    }

    internal static bool TryCrossing(Screen screen, Rectangle horizontalBody,
        int previousFeet, int nextFeet, long now, out Rectangle selected,
        int startingTolerance = 12)
    {
        selected = Rectangle.Empty;
        foreach (var icon in Snapshot(now))
        {
            if (!icon.IntersectsWith(screen.Bounds) ||
                !CapriLandingGeometry.CrossesTop(icon, horizontalBody,
                    previousFeet, nextFeet, startingTolerance)) continue;
            if (selected.IsEmpty || icon.Top < selected.Top)
                selected = icon;
        }
        return !selected.IsEmpty;
    }

    internal static bool StillPresent(Rectangle earlier, long now)
    {
        foreach (var icon in Snapshot(now))
            if (Math.Abs(icon.Left - earlier.Left) <= 8 &&
                Math.Abs(icon.Top - earlier.Top) <= 8 &&
                Math.Abs(icon.Width - earlier.Width) <= 12)
                return true;
        return false;
    }
}
