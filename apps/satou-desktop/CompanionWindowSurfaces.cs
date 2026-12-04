using System;
using System.Collections.Generic;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Text;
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
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool IsZoomed(IntPtr handle);
    [DllImport("user32.dll")]
    private static extern uint GetWindowThreadProcessId(IntPtr handle,
        out uint processId);

    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool IsWindow(IntPtr handle);

    [DllImport("user32.dll")]
    private static extern IntPtr GetForegroundWindow();

    private const uint GwHwndPrev = 3;
    [DllImport("user32.dll")]
    private static extern IntPtr GetWindow(IntPtr handle, uint command);

    [DllImport("user32.dll")]
    private static extern IntPtr GetShellWindow();

    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern int GetClassName(IntPtr hwnd, StringBuilder text, int maxLength);

    private static bool IsDesktopShellSurface(IntPtr hwnd)
    {
        // Exclude the taskbar and shell background itself from 'obstacles';
        // otherwise landing on the taskbar would instantly appear blocked.
        var cls = new StringBuilder(80);
        if (GetClassName(hwnd, cls, cls.Capacity) <= 0) return false;
        return cls.ToString() is "Progman" or "WorkerW" or
            "Shell_TrayWnd" or "Shell_SecondaryTrayWnd" or
            "SHELLDLL_DefView" or "SysListView32";
    }

    [DllImport("dwmapi.dll", EntryPoint = "DwmGetWindowAttribute")]
    private static extern int DwmGetRect(IntPtr hwnd, int attribute, out RECT value, int size);

    [DllImport("dwmapi.dll", EntryPoint = "DwmGetWindowAttribute")]
    private static extern int DwmGetInt(IntPtr hwnd, int attribute, out int value, int size);

    private static bool TryOccluderBounds(IntPtr handle, out Rectangle bounds)
    {
        bounds = Rectangle.Empty;
        if (!IsWindowVisible(handle) || IsIconic(handle) ||
            !GetWindowRect(handle, out var raw)) return false;
        bounds = raw.Bounds;
        try
        {
            // Ignore virtual desktop / suspended cloaked windows.
            if (DwmGetInt(handle, 14, out int cloaked, sizeof(int)) == 0 && cloaked != 0)
                return false;
            // Exclude invisible resize borders, with raw bounds as fallback.
            if (DwmGetRect(handle, 9, out var frame, Marshal.SizeOf<RECT>()) == 0 &&
                frame.Right > frame.Left && frame.Bottom > frame.Top)
                bounds = frame.Bounds;
        }
        catch (Exception e) when (e is DllNotFoundException or EntryPointNotFoundException) { }
        return bounds.Width > 0 && bounds.Height > 0;
    }

    // Walk only windows ABOVE the support in actual desktop z-order, not
    // just the foreground window. Return local clipped rectangles; never
    // inspect contents, names, or change any application's z-order.
    internal static Rectangle[] RestOcclusionRects(IntPtr support, Rectangle actor)
    {
        var clips = new List<Rectangle>();
        if (support == IntPtr.Zero || actor.IsEmpty) return Array.Empty<Rectangle>();
        try
        {
            IntPtr shell = GetShellWindow();
            var visited = new HashSet<IntPtr> { support };
            IntPtr cursor = support;
            for (int i = 0; i < 256; i++)
            {
                cursor = GetWindow(cursor, GwHwndPrev);
                if (cursor == IntPtr.Zero || !visited.Add(cursor)) break;
                if (cursor == shell || IsDesktopShellSurface(cursor)) continue;
                GetWindowThreadProcessId(cursor, out uint pid);
                if (pid == 0 || pid == (uint)Environment.ProcessId ||
                    !TryOccluderBounds(cursor, out var bounds)) continue;
                Rectangle clip = CompanionScenePolicy.LocalOcclusion(actor, bounds);
                if (!clip.IsEmpty) clips.Add(clip);
            }
        }
        catch (Exception e) when (e is DllNotFoundException or EntryPointNotFoundException)
        { return Array.Empty<Rectangle>(); }
        return clips.ToArray();
    }

    // Shell z-order for taskbar/icon seating: only rectangle intersections,
    // never icon labels or window contents.
    internal static Rectangle[] DesktopOcclusionRects(Rectangle actor)
    {
        try { return RestOcclusionRects(GetShellWindow(), actor); }
        catch (Exception ex) when (ex is DllNotFoundException or EntryPointNotFoundException)
        { return Array.Empty<Rectangle>(); }
    }

    // Icons belong to the Explorer desktop, not the foreground window.
    // A fullscreen/maximized application or a regular window physically
    // covering the icon makes it ineligible as a gravity support.
    // Only rectangles are inspected; no titles or file contents.
    internal static bool DesktopIconExposed(Screen screen, Rectangle icon)
    {
        if (icon.IsEmpty || !icon.IntersectsWith(screen.Bounds)) return false;
        try
        {
            IntPtr foreground = GetForegroundWindow();
            if (foreground != IntPtr.Zero && foreground != GetShellWindow() &&
                !IsDesktopShellSurface(foreground))
            {
                GetWindowThreadProcessId(foreground, out uint pid);
                if (pid != (uint)Environment.ProcessId &&
                    TryOccluderBounds(foreground, out Rectangle bounds))
                {
                    var work = screen.WorkingArea;
                    Rectangle onWork = Rectangle.Intersect(bounds, work);
                    bool coversWorkArea = onWork.Width >= work.Width * .94 &&
                        onWork.Height >= work.Height * .94;
                    if (coversWorkArea &&
                        Rectangle.Intersect(bounds, icon).Width > 0)
                        return false;
                }
            }
            // Desktop occlusion rectangles are local to the icon bounds.
            Rectangle local = new Rectangle(Point.Empty, icon.Size);
            return !CapriLandingGeometry.MeaningfullyCovered(local,
                DesktopOcclusionRects(icon), threshold: .24);
        }
        catch (Exception e) when (e is DllNotFoundException or
            EntryPointNotFoundException or System.ComponentModel.Win32Exception)
        { return false; }
    }

    // Read a HWND only, not a caption or app content. Used to avoid treating
    // pre-existing window overlap as a *new* obstruction on the first rest tick.
    // Explicitly selected HWND only; inspect geometry and identity, not text.
    internal static bool TryPossessionTarget(IntPtr handle,out uint pid,out uint thread,out Rectangle bounds)
    {
        pid=thread=0; bounds=Rectangle.Empty;
        try
        {
            if(handle==IntPtr.Zero || !IsWindow(handle) || handle==GetShellWindow() ||
                IsDesktopShellSurface(handle) || IsIconic(handle)) return false;
            thread=GetWindowThreadProcessId(handle,out pid);
            if(thread==0 || pid==0 || pid==(uint)Environment.ProcessId ||
                !TryOccluderBounds(handle,out bounds)) return false;
            return true; // maximize and borderless fullscreen retain attachment
        }
        catch(Exception ex) when(ex is DllNotFoundException or EntryPointNotFoundException)
        { return false; }
    }

    // Explicit local ACE target selection only. Process image basename,
    // identity and geometry; never titles, document contents or screenshots.
    internal static bool TryAceWindow(IntPtr handle,out CapriAceWindow window)
    {
        window=default;
        if(!TryPossessionTarget(handle,out uint pid,out uint thread,out var bounds) || bounds.Width<160 || bounds.Height<120 || GetWindow(handle,4)!=IntPtr.Zero)return false;
        try
        {
            using var process=System.Diagnostics.Process.GetProcessById(checked((int)pid));
            string raw=process.ProcessName.ToLowerInvariant();
            string app=CapriAcePossessionPolicy.Normalize(raw);
            if(app.Length==0)return false;
            window=new CapriAceWindow(handle,pid,thread,app,bounds);
            return true;
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            System.ComponentModel.Win32Exception or NotSupportedException or OverflowException){return false;}
    }
    // Selection may discover an iconic ordinary application, but never
    // make a minimized HWND eligible for attachment or geometry control.
    internal static bool TryAceSelectionWindow(IntPtr handle,out CapriAceWindow window)
    {
        if(TryAceWindow(handle,out window))return true;
        window=default;
        try
        {
            if(handle==IntPtr.Zero || !IsWindow(handle) || !IsIconic(handle) || !IsWindowVisible(handle) ||
                handle==GetShellWindow() || IsDesktopShellSurface(handle) || GetWindow(handle,4)!=IntPtr.Zero ||
                !IsWindowEnabled(handle) || IsHungAppWindow(handle))return false;
            if(DwmGetInt(handle,14,out int cloaked,sizeof(int))!=0 || cloaked!=0)return false;
            uint thread=GetWindowThreadProcessId(handle,out uint pid);
            if(thread==0 || pid==0 || pid==(uint)Environment.ProcessId)return false;
            using var process=System.Diagnostics.Process.GetProcessById(checked((int)pid));
            string app=CapriAcePossessionPolicy.Normalize(process.ProcessName);
            if(app.Length==0)return false;
            // Empty bounds explicitly mean minimized inventory only.
            window=new CapriAceWindow(handle,pid,thread,app,Rectangle.Empty);
            return true;
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            System.ComponentModel.Win32Exception or NotSupportedException or OverflowException or
            DllNotFoundException or EntryPointNotFoundException){return false;}
    }
    internal static bool RequestAceSelectionRestore(CapriAceWindow expected)
    {
        if(!TryAceSelectionWindow(expected.Handle,out var current) ||
            !CapriAcePossessionPolicy.Same(expected,current) || AceWindowState(expected)!="minimized" ||
            !IsWindowEnabled(expected.Handle) || IsHungAppWindow(expected.Handle))return false;
        return ShowWindowAsync(expected.Handle,9);
    }
    [DllImport("user32.dll",SetLastError=true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ShowWindowAsync(IntPtr hwnd,int command);
    [DllImport("user32.dll",SetLastError=true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool PostMessage(IntPtr hwnd,uint message,IntPtr wParam,IntPtr lParam);

    // Separate explicit scoped window-control path. Never use foreground as
    // a substitute for the captured possession identity.
    internal static string AceWindowState(CapriAceWindow expected)
    {
        if(expected.Handle==IntPtr.Zero || expected.Pid==0 || expected.Thread==0)return "invalid";
        try
        {
            if(!IsWindow(expected.Handle))return "closed";
            uint thread=GetWindowThreadProcessId(expected.Handle,out uint pid);
            if(pid!=expected.Pid || thread!=expected.Thread || pid==(uint)Environment.ProcessId ||
                expected.Handle==GetShellWindow() || IsDesktopShellSurface(expected.Handle) ||
                GetWindow(expected.Handle,4)!=IntPtr.Zero)return "changed";
            using var process=System.Diagnostics.Process.GetProcessById(checked((int)pid));
            if(CapriAcePossessionPolicy.Normalize(process.ProcessName)!=expected.App)return "changed";
            if(IsIconic(expected.Handle))return "minimized";
            if(!IsWindowVisible(expected.Handle))return "hidden";
            return IsZoomed(expected.Handle)?"maximized":"normal";
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            System.ComponentModel.Win32Exception or NotSupportedException or OverflowException or
            DllNotFoundException or EntryPointNotFoundException){return "unknown";}
    }
    [DllImport("user32.dll",SetLastError=true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool SetWindowPos(IntPtr hwnd,IntPtr after,int x,int y,int cx,int cy,uint flags);
    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool IsWindowEnabled(IntPtr hwnd);
    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool IsHungAppWindow(IntPtr hwnd);

    // Raw Win32 bounds are used for both request and observation; DWM
    // visible frame coordinates are not interchangeable with resize borders.
    internal static bool TryAceGeometry(CapriAceWindow expected,out Rectangle raw)
    {
        raw=Rectangle.Empty;
        if(!TryAceWindow(expected.Handle,out var current) || !CapriAcePossessionPolicy.Same(expected,current) ||
            AceWindowState(expected)!="normal" || !GetWindowRect(expected.Handle,out var rect))return false;
        raw=rect.Bounds;
        return raw.Width>0 && raw.Height>0;
    }
    internal static bool RequestAceGeometry(CapriAceWindow expected,Rectangle destination)
    {
        if(!TryAceGeometry(expected,out _) || !IsWindowEnabled(expected.Handle) ||
            IsHungAppWindow(expected.Handle) || !Screen.FromHandle(expected.Handle).WorkingArea.Contains(destination))return false;
        // SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS.
        return SetWindowPos(expected.Handle,IntPtr.Zero,destination.X,destination.Y,destination.Width,destination.Height,0x4014);
    }

    internal static CapriAceMonitor[] AceMonitors()
    {
        var rows=new List<CapriAceMonitor>();
        foreach(var screen in Screen.AllScreens)
            rows.Add(new CapriAceMonitor(screen.DeviceName,screen.Bounds,screen.WorkingArea,screen.Primary));
        return CapriAceWindowControlPolicy.OrderMonitors(rows);
    }
    internal static bool RequestAceMonitorMove(CapriAceWindow expected,Rectangle original,Rectangle destination,
        string sourceDevice,CapriAceMonitor monitor,CapriAceMonitor[] layout)
    {
        if(!TryAceGeometry(expected,out var raw) || raw!=original || !IsWindowEnabled(expected.Handle) ||
            IsHungAppWindow(expected.Handle) || Screen.FromHandle(expected.Handle).DeviceName!=sourceDevice ||
            !CapriAceWindowControlPolicy.SameMonitorLayout(layout,AceMonitors()) ||
            !monitor.Work.Contains(destination) || original.Size!=destination.Size)return false;
        // SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS.
        // Unlike same-monitor resize, this request cannot change size.
        return SetWindowPos(expected.Handle,IntPtr.Zero,destination.X,destination.Y,0,0,0x4015);
    }

    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool SetForegroundWindow(IntPtr hwnd);
    internal static bool AceWindowFocused(CapriAceWindow expected)=>
        AceWindowState(expected) is "normal" or "maximized" && ForegroundHandle()==expected.Handle;
    internal static bool RequestAceFocus(CapriAceWindow expected)
    {
        if(!TryAceWindow(expected.Handle,out var current) || !CapriAcePossessionPolicy.Same(expected,current) ||
            AceWindowState(expected) is not ("normal" or "maximized") ||
            !IsWindowEnabled(expected.Handle) || IsHungAppWindow(expected.Handle))return false;
        // Respect Windows foreground restrictions; no AttachThreadInput,
        // synthetic keystrokes, forced topmost, or retry.
        return SetForegroundWindow(expected.Handle);
    }
    internal static bool RequestAceLayout(CapriAceWindow expected,Rectangle original,Rectangle destination,CapriAceMonitor monitor)
    {
        var screen=Screen.FromHandle(expected.Handle);
        var currentMonitor=new CapriAceMonitor(screen.DeviceName,screen.Bounds,screen.WorkingArea,screen.Primary);
        if(currentMonitor!=monitor || !monitor.Work.Contains(destination) ||
            !TryAceGeometry(expected,out var raw) || raw!=original)return false;
        return RequestAceGeometry(expected,destination);
    }
    internal static bool RequestAceWindowAction(CapriAceWindow expected,string action)
    {
        if(!TryAceWindow(expected.Handle,out var current) || !CapriAcePossessionPolicy.Same(expected,current))return false;
        if(AceWindowState(expected) is not ("normal" or "maximized"))return false;
        // WM_CLOSE requests the application's normal close flow. No force
        // termination, save-dialog automation or simulated keystrokes.
        return action switch
        {
            "maximize"=>ShowWindowAsync(expected.Handle,3),
            "minimize"=>ShowWindowAsync(expected.Handle,6),
            "restore"=>ShowWindowAsync(expected.Handle,9),
            "close"=>PostMessage(expected.Handle,0x0010,IntPtr.Zero,IntPtr.Zero),
            _=>false
        };
    }

    // Explicit batch scope is separate from the single possessed HWND.
    // Protect runtime hosts and ordinary system surfaces in addition to the
    // existing shell/owner/PID/thread checks in the selection policy.
    internal static bool AceBulkEligible(CapriAceWindow target,string action)
    {
        if(target.App is "capri-launcher" or "capri" or "satou" or "satou-desktop" or "python" or "pythonw" or "dotnet" or
            "runtimebroker" or "systemsettings" or "textinputhost" or "securityhealthservice" or "widgets" or "conhost" or "openconsole")
            return false;
        if(action=="close" && target.App is ("windowsterminal" or "cmd" or "powershell" or "pwsh"))
            return false;
        return TryAceSelectionWindow(target.Handle,out var current) && CapriAcePossessionPolicy.Same(target,current) &&
            IsWindowEnabled(target.Handle) && !IsHungAppWindow(target.Handle);
    }

    internal static bool RequestAceBulkWindowAction(CapriAceWindow expected,string action)
    {
        if(!AceBulkEligible(expected,action))return false;
        string state=AceWindowState(expected);
        if(state is not ("normal" or "maximized" or "minimized"))return false;
        return action switch
        {
            "maximize"=>ShowWindowAsync(expected.Handle,3),
            "minimize"=>ShowWindowAsync(expected.Handle,6),
            "restore" when state=="minimized"=>ShowWindowAsync(expected.Handle,9),
            "close"=>PostMessage(expected.Handle,0x0010,IntPtr.Zero,IntPtr.Zero),
            _=>false
        };
    }

    internal static CapriAceWindow[] AceWindows(out bool complete,bool includeMinimized=false)
    {
        var list=new List<CapriAceWindow>();
        int visited=0;bool limited=false;
        try
        {
            bool ok=EnumWindows((handle,_)=>{
                if(++visited>4096){limited=true;return false;}
                CapriAceWindow candidate;
                if(!(includeMinimized?TryAceSelectionWindow(handle,out candidate):TryAceWindow(handle,out candidate)))return true;
                if(list.Count>=CapriAcePossessionPolicy.MaxCandidates){limited=true;return false;}
                list.Add(candidate);return true;
            },IntPtr.Zero);
            complete=ok && !limited;
        }
        catch(Exception ex) when(ex is DllNotFoundException or EntryPointNotFoundException or
            System.ComponentModel.Win32Exception){complete=false;}
        return list.ToArray();
    }

    internal static bool AceOwnWindow(IntPtr hwnd)
    {
        if(hwnd==IntPtr.Zero)return false;
        try {GetWindowThreadProcessId(hwnd,out uint pid);return pid==(uint)Environment.ProcessId;}
        catch(Exception ex) when(ex is DllNotFoundException or EntryPointNotFoundException){return false;}
    }

    internal static IntPtr ForegroundHandle()
    {
        try { return GetForegroundWindow(); }
        catch (Exception e) when (e is DllNotFoundException or EntryPointNotFoundException)
        { return IntPtr.Zero; }
    }

    // A transient null foreground during Alt+Tab is not fullscreen.
    // Keep the existing stricter tool gate separate from passive media.
    internal static bool ForegroundCoversPhysicalDisplay()
    {
        var hwnd=ForegroundHandle();
        if(hwnd==IntPtr.Zero||hwnd==GetShellWindow()||IsDesktopShellSurface(hwnd)||IsZoomed(hwnd))return false;
        GetWindowThreadProcessId(hwnd,out uint pid);
        if(pid==(uint)Environment.ProcessId||!TryOccluderBounds(hwnd,out var bounds))return false;
        var screen=Screen.FromHandle(hwnd);
        return CompanionScenePolicy.CoversRestingAvatar(bounds,screen.Bounds,screen.WorkingArea,
            screen.Bounds,maximized:false);
    }

    private static IntPtr lastCaptureForeground;
    private static long nextCaptureProbe;
    private static bool lastCaptureResult;
    internal static bool ForegroundIsScreenCapture()
    {
        var hwnd=ForegroundHandle();
        long now=Environment.TickCount64;
        if(hwnd==lastCaptureForeground&&now<nextCaptureProbe)return lastCaptureResult;
        lastCaptureForeground=hwnd;nextCaptureProbe=now+250;
        lastCaptureResult=false;
        if(hwnd==IntPtr.Zero)return false;
        try
        {
            var cls=new StringBuilder(100);
            GetClassName(hwnd,cls,cls.Capacity);
            if(cls.ToString() is "ScreenClippingHost" or "ScreenClippingWindow" or "SnippingTool")
                return lastCaptureResult=true;
            GetWindowThreadProcessId(hwnd,out uint pid);
            if(pid==0||pid==(uint)Environment.ProcessId)return false;
            using var process=System.Diagnostics.Process.GetProcessById((int)pid);
            return lastCaptureResult=process.ProcessName.Equals("ScreenClippingHost",StringComparison.OrdinalIgnoreCase)||
                process.ProcessName.Equals("SnippingTool",StringComparison.OrdinalIgnoreCase)||
                process.ProcessName.Equals("ScreenSketch",StringComparison.OrdinalIgnoreCase);
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            System.ComponentModel.Win32Exception or UnauthorizedAccessException){return false;}
    }

    internal static bool ForegroundIsFullscreen()
    {
        IntPtr window = GetForegroundWindow();
        if (window == IntPtr.Zero) return true;
        if (window == GetShellWindow()) return false;
        GetWindowThreadProcessId(window, out uint pid);
        if (pid == (uint)Environment.ProcessId) return false;
        if (!TryOccluderBounds(window, out var bounds)) return true;
        var screen = Screen.FromHandle(window);
        return CompanionScenePolicy.CoversRestingAvatar(bounds, screen.Bounds,
            screen.WorkingArea, screen.Bounds, maximized: false);
    }

    // Only geometry and native maximized state, never window content.
    internal static bool AttachedWindowFillsDisplay(IntPtr handle)
    {
        if (handle == IntPtr.Zero || !IsWindow(handle) || IsIconic(handle)) return false;
        if (IsZoomed(handle)) return true;
        if (!TryOccluderBounds(handle, out var bounds)) return false;
        var screen = Screen.FromRectangle(bounds);
        return CapriHeadPatEscapePolicy.WindowFillsDisplay(bounds,
            screen.Bounds, screen.WorkingArea, false);
    }

    internal static bool EscapePerchAllowed(IntPtr handle, Screen screen, int minimum)
    {
        if (handle == IntPtr.Zero) return true; // taskbar, not an HWND seat
        return TryBounds(handle, out var bounds) &&
            !AttachedWindowFillsDisplay(handle) &&
            CapriHeadPatEscapePolicy.EscapePerchHeadroom(bounds, screen.Bounds, minimum);
    }

    internal static bool AttachedWindowExists(IntPtr handle) =>
        handle != IntPtr.Zero && IsWindow(handle);

    // True minimization is a reliable, immediate reason to release a seat.
    // Do not confuse it with temporary missing/partial window rectangles.
    internal static bool AttachedWindowMinimized(IntPtr handle)
    {
        if (handle == IntPtr.Zero) return false;
        try { return IsWindow(handle) && IsIconic(handle); }
        catch (Exception e) when (e is DllNotFoundException or EntryPointNotFoundException)
        { return false; }
    }

    // A recycled HWND must not trigger animated recall as if it were
    // the previously selected window. Keep the original seat helper intact.
    internal static bool PossessionTargetMinimized(IntPtr handle,uint expectedPid,uint expectedThread)
    {
        if(handle==IntPtr.Zero) return false;
        try
        {
            if(!IsWindow(handle)) return false;
            uint thread=GetWindowThreadProcessId(handle,out uint pid);
            return CapriPossessionPolicy.SameTarget(expectedPid,expectedThread,pid,thread) && IsIconic(handle);
        }
        catch(Exception e) when(e is DllNotFoundException or EntryPointNotFoundException)
        { return false; }
    }

    // Only inspect the foreground HWND and rectangle, not its title,
    // content or application identity. Never activate or modify it.
    internal static bool ForegroundCoversRest(IntPtr supportingWindow, Screen screen, Rectangle actor)
    {
        try
        {
            IntPtr foreground = GetForegroundWindow();
            if (foreground == IntPtr.Zero || foreground == supportingWindow ||
                !TryBounds(foreground, out var bounds)) return false;
            GetWindowThreadProcessId(foreground, out uint pid);
            if (pid == (uint)Environment.ProcessId) return false;
            return CompanionScenePolicy.CoversRestingAvatar(bounds, screen.Bounds,
                screen.WorkingArea, actor, IsZoomed(foreground));
        }
        catch (Exception e) when (e is DllNotFoundException or EntryPointNotFoundException)
        { return false; }
    }

    // Stable app-window anchor: preserve the horizontal position in the
    // supporting window's local coordinate system, even as that HWND moves.
    // Edge modes deliberately bypass 100px inset to allow left/right edges.
    internal static bool TryFollowPerchAnchor(IntPtr handle, Screen screen,
        Size actor, int displayHeight, int localCenterX,
        int edgeMode, Point offset, out Point position)
    {
        position = Point.Empty;
        // The window was validated before seating. During an OS move or
        // resize, its bounds can temporarily cross an Eligibility boundary.
        // Do not detach Capri because a valid supporting HWND is in motion.
        if (!TryBounds(handle, out Rectangle bounds)) return false;
        int targetCenter = edgeMode switch {
            1 => bounds.Left + 10,
            2 => bounds.Right - 10,
            _ => bounds.Left + localCenterX
        };
        if (!CapriLandingGeometry.TrySeat(bounds, screen.Bounds, actor,
            displayHeight, targetCenter, out position, edgePadding: 10))
            return false;
        position.Offset(0, offset.Y);
        return true;
    }

    // Recognize Explorer folder *windows* without reading current folder
    // path, names, visible files, or document contents. Desktop folder icons
    // are handled by the shared Explorer item geometry reader.
    internal static bool IsExplorerFolderWindow(IntPtr handle)
    {
        if (handle == IntPtr.Zero) return false;
        try
        {
            // Windows 11 Explorer windows can run under different shell
            // processes and restricted tokens. Their public HWND class
            // suffices for selecting folder-window *seat calibration*;
            // never inspect directories, item text or process contents.
            var className = new StringBuilder(80);
            if (GetClassName(handle, className, className.Capacity) <= 0)
                return false;
            return className.ToString() is
                "CabinetWClass" or "ExploreWClass" or "ExplorerWClass";
        }
        catch (Exception e) when (e is DllNotFoundException or
            EntryPointNotFoundException) { return false; }
    }

    internal static bool TryFollowRelative(IntPtr handle, Screen screen, Size actor,
        int displayHeight, double fraction, int inset, Point offset, out Point position)
    {
        position = Point.Empty;
        if (!TryBounds(handle, out var bounds) ||
            !CompanionScenePolicy.EligibleWindow(bounds, screen.Bounds, IsZoomed(handle))) return false;
        int center = CompanionScenePolicy.FollowLedgeCenter(bounds, screen.Bounds, fraction, inset);
        if (!CapriLandingGeometry.TrySeat(bounds, screen.Bounds, actor,
            displayHeight, center, out position)) return false;
        // Same visible-body pivot is used for physics landing and follow.
        // Fraction already represents calibrated X. Do not apply it twice.
        position.Offset(0, offset.Y);
        return true;
    }

    internal static bool TryBounds(IntPtr handle, out Rectangle bounds)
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
        int displayHeight, out IntPtr handle, out Point point,
        Point? near = null, Point offset = default, Random? random = null,
        int edgeInset = 0)
    {
        handle = IntPtr.Zero;
        point = Point.Empty;
        var choices = new List<(IntPtr Handle, Point Position)>();
        var targetPoints = new List<Point>();
        Point target = near ?? new Point(
            screen.Bounds.Left + screen.Bounds.Width / 2 - actor.Width / 2,
            screen.Bounds.Top + screen.Bounds.Height / 2);
        try
        {
            EnumWindows((candidate, _) =>
            {
                if (choices.Count >= 40) return false;
                if (!TryBounds(candidate, out var bounds)) return true;
                if (!CompanionScenePolicy.EligibleWindow(
                    bounds, screen.Bounds, IsZoomed(candidate))) return true;
                GetWindowThreadProcessId(candidate, out uint pid);
                if (pid == (uint)Environment.ProcessId) return true;
                int left = Math.Max(bounds.Left, screen.Bounds.Left);
                int right = Math.Min(bounds.Right, screen.Bounds.Right);
                int center = random == null ? target.X + actor.Width / 2 - offset.X :
                    CompanionScenePolicy.LedgeCenter(left, right, edgeInset, random.NextDouble());
                if (CompanionScenePolicy.TryPlaceOnTop(bounds,
                        screen.Bounds, actor, displayHeight,
                        out var position, center,
                        anchorOnly: true))
                {
                    position.Offset(offset);
                    if (random != null)
                    {
                        // Preserve calibrated offsets within the allowed anchor range.
                        int start = CompanionScenePolicy.LedgeCenter(left, right, edgeInset, 0);
                        int end = CompanionScenePolicy.LedgeCenter(left, right, edgeInset, 1);
                        position.X = Math.Clamp(position.X + actor.Width / 2, start, end) - actor.Width / 2;
                    }
                    choices.Add((candidate, position));
                    targetPoints.Add(position);
                }
                return true;
            }, IntPtr.Zero);
            if (choices.Count == 0) return false;
            int nearest = random != null ? random.Next(choices.Count) :
                CompanionScenePolicy.NearestSurfaceIndex(target, targetPoints);
            if (nearest < 0) return false;
            handle = choices[nearest].Handle;
            point = choices[nearest].Position;
            return true;
        }
        catch (Exception e) when (e is DllNotFoundException or
            EntryPointNotFoundException or System.ComponentModel.Win32Exception)
        {
            return false;
        }
    }

    // Bounded, geometry-only gravity collision against visible app titlebars.
    // It does not inspect window titles, UI content, files, or the screen.
    internal static bool TryGravityLedge(Screen screen, int bodyCenterX,
        int previousFeet, int proposedFeet, out IntPtr handle, out int ledgeTop)
    {
        handle = IntPtr.Zero;
        ledgeTop = int.MaxValue;
        if (proposedFeet < previousFeet) return false;
        IntPtr nearest = IntPtr.Zero;
        int nearestTop = int.MaxValue;
        int visited = 0;
        try
        {
            EnumWindows((candidate, _) =>
            {
                if (++visited > 160) return false;
                if (!TryBounds(candidate, out var bounds) ||
                    !CompanionScenePolicy.EligibleWindow(bounds, screen.Bounds,
                        IsZoomed(candidate))) return true;
                GetWindowThreadProcessId(candidate, out uint pid);
                if (pid == (uint)Environment.ProcessId) return true;
                if (bodyCenterX < bounds.Left + 12 ||
                    bodyCenterX >= bounds.Right - 12) return true;
                if (bounds.Top + 3 < previousFeet ||
                    bounds.Top - 3 > proposedFeet) return true;
                if (bounds.Top < nearestTop)
                {
                    nearestTop = bounds.Top;
                    nearest = candidate;
                }
                return true;
            }, IntPtr.Zero);
        }
        catch (Exception ex) when (ex is DllNotFoundException or
            EntryPointNotFoundException or System.ComponentModel.Win32Exception)
        {
            return false;
        }
        handle = nearest;
        ledgeTop = nearestTop;
        return nearest != IntPtr.Zero;
    }

    // Sweep all eligible app ledges and validate their actual seated
    // placement BEFORE selecting. The old two-stage lookup picked a window
    // whose placement could fail, causing Capri to pass through all surfaces.
    internal static bool TryGravityPlacement(Screen screen, Size actor,
        int displayHeight, Rectangle horizontalBody,
        int previousFeet, int proposedFeet, Point offset, int inset,
        out IntPtr handle, out int ledgeTop, out Point placement,
        int startingTolerance = 12, int edgeMode = 0,
        Point folderOffset = default)
    {
        handle = IntPtr.Zero;
        ledgeTop = int.MaxValue;
        placement = Point.Empty;
        if (proposedFeet < previousFeet) return false;
        IntPtr best = IntPtr.Zero;
        int bestTop = int.MaxValue;
        Point bestPoint = Point.Empty;
        int visited = 0;
        try
        {
            EnumWindows((candidate, _) =>
            {
                if (++visited > 200) return false;
                if (!TryBounds(candidate, out var bounds) ||
                    !CompanionScenePolicy.EligibleWindow(bounds,
                        screen.Bounds, IsZoomed(candidate))) return true;
                GetWindowThreadProcessId(candidate, out uint pid);
                if (pid == 0 || pid == (uint)Environment.ProcessId) return true;
                if (!CapriLandingGeometry.CrossesTop(bounds,
                    horizontalBody, previousFeet, proposedFeet,
                    startingTolerance)) return true;
                int left = Math.Max(bounds.Left, screen.Bounds.Left);
                int right = Math.Min(bounds.Right, screen.Bounds.Right);
                int minCenter = CompanionScenePolicy.LedgeCenter(
                    left, right, inset, 0.0);
                int maxCenter = CompanionScenePolicy.LedgeCenter(
                    left, right, inset, 1.0);
                bool folderWindow = IsExplorerFolderWindow(candidate);
                Point actualOffset = folderWindow ? folderOffset : offset;
                int center = edgeMode switch {
                    1 => bounds.Left + 10,
                    2 => bounds.Right - 10,
                    _ => Math.Clamp(
                        horizontalBody.Left + horizontalBody.Width / 2 +
                            actualOffset.X, minCenter, maxCenter)
                };
                if (!CapriLandingGeometry.TrySeat(bounds,
                    screen.Bounds, actor, displayHeight, center,
                    out var point, edgePadding: 10)) return true;
                point.Offset(0, actualOffset.Y);
                if (bounds.Top < bestTop)
                {
                    best = candidate;
                    bestTop = bounds.Top;
                    bestPoint = point;
                }
                return true;
            }, IntPtr.Zero);
        }
        catch (Exception e) when (e is DllNotFoundException or
            EntryPointNotFoundException or System.ComponentModel.Win32Exception)
        { return false; }
        handle = best;
        ledgeTop = bestTop;
        placement = bestPoint;
        return best != IntPtr.Zero;
    }

    // Explicit drag-and-drop only. Choose the closest eligible ledge to
    // the drop, not an arbitrary random application.
    internal static bool TryDropWindow(Screen screen, int bodyX, int feetY,
        Point pointer, out IntPtr handle, out int distance)
    {
        IntPtr best = IntPtr.Zero;
        int score = int.MaxValue, visited = 0;
        try
        {
            EnumWindows((candidate, _) =>
            {
                if (++visited > 160) return false;
                if (!TryBounds(candidate, out var raw) ||
                    !CompanionScenePolicy.EligibleWindow(raw, screen.Bounds, IsZoomed(candidate)))
                    return true;
                GetWindowThreadProcessId(candidate, out uint pid);
                if (pid == (uint)Environment.ProcessId) return true;
                var visible = Rectangle.FromLTRB(Math.Max(raw.Left, screen.Bounds.Left),
                    raw.Top, Math.Min(raw.Right, screen.Bounds.Right), raw.Bottom);
                int d = CompanionScenePolicy.DropLedgeDistance(visible, bodyX, feetY, pointer);
                if (d < score) { best = candidate; score = d; }
                return score != 0;
            }, IntPtr.Zero);
        }
        catch (Exception e) when (e is DllNotFoundException or EntryPointNotFoundException)
        { best = IntPtr.Zero; score = int.MaxValue; }
        handle = best; distance = score;
        return best != IntPtr.Zero;
    }

    internal static bool TryDropPlacement(IntPtr handle, Screen screen, Size actor,
        int displayHeight, int bodyX, Point offset, int inset, out Point point)
    {
        point = Point.Empty;
        if (!TryBounds(handle, out var bounds) ||
            !CompanionScenePolicy.EligibleWindow(bounds, screen.Bounds, IsZoomed(handle)))
            return false;
        int left = Math.Max(bounds.Left, screen.Bounds.Left);
        int right = Math.Min(bounds.Right, screen.Bounds.Right);
        int start = CompanionScenePolicy.LedgeCenter(left, right, inset, 0);
        int end = CompanionScenePolicy.LedgeCenter(left, right, inset, 1);
        int center = Math.Clamp(bodyX + offset.X, start, end);
        if (!CompanionScenePolicy.TryPlaceOnTop(bounds, screen.Bounds, actor, displayHeight,
            out point, center, anchorOnly: true)) return false;
        point.Offset(0, offset.Y);
        return true;
    }

    internal static bool TryFollow(IntPtr handle, Screen screen, Size actor,
        int displayHeight, out Point position, Point? previous = null,
        Point offset = default)
    {
        position = Point.Empty;
        try
        {
            if (!TryBounds(handle, out var bounds) ||
                !CompanionScenePolicy.EligibleWindow(
                    bounds, screen.Bounds, IsZoomed(handle))) return false;
            if (!CompanionScenePolicy.TryPlaceOnTop(bounds, screen.Bounds,
                actor, displayHeight, out position,
                previous.HasValue ? previous.Value.X + actor.Width / 2 : null,
                anchorOnly: true)) return false;
            // The previous location already includes the calibrated X offset.
            // Reapplying it on every follow tick can shove a random pose to the edge.
            position.Offset(previous.HasValue ? 0 : offset.X, offset.Y);
            return true;
        }
        catch (Exception e) when (e is DllNotFoundException or
            EntryPointNotFoundException)
        {
            return false;
        }
    }

    internal static bool TryTaskbar(Screen screen, Size actor,
        int displayHeight, out Point position, Point? near = null,
        bool lying = false, Point offset = default, Random? random = null)
    {
        position = Point.Empty;
        Rectangle work = screen.WorkingArea, bounds = screen.Bounds;
        if (work.Bottom >= bounds.Bottom || work.Width <
            Math.Max(CompanionScenePolicy.MinimumPerchWidth, actor.Width) ||
            bounds.Height < actor.Height || bounds.Width < actor.Width)
            return false;
        // Anchor the body to the real taskbar ledge; legs can hang below
        // the physical screen without losing the visible part of the avatar.
        int y = CompanionScenePolicy.TaskbarY(bounds, work.Bottom,
            actor, displayHeight, lying);
        int x = Math.Clamp((near.HasValue ? near.Value.X - offset.X : (int?)null) ??
            (work.Left + work.Width / 2 - actor.Width / 2),
            Math.Max(bounds.Left, work.Left),
            Math.Min(bounds.Right - actor.Width,
                work.Right - actor.Width));
        if (random != null)
            x = random.Next(Math.Max(bounds.Left, work.Left),
                Math.Min(bounds.Right - actor.Width, work.Right - actor.Width) + 1);
        position = new Point(x + offset.X, y + offset.Y);
        return true;
    }
}
