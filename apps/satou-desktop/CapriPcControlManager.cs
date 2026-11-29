using System;

namespace Satou.Desktop;

internal enum CapriPcControlState
{
    Off,
    ArmedReadOnly,
    PausedTakeover,
}

/// <summary>
/// H36-B1: owner-managed *read-only session indicator* and physical pointer
/// takeover gate. This is NOT an Agent Desktop executor or a security grant.
/// No persisted preference or Open Palm event authorizes PC input.
/// Gesture G14 keeps its own pre-arm/open-palm rearm after physical takeover.
/// </summary>
internal sealed class CapriPcControlManager
{
    private CapriPcControlState state = CapriPcControlState.Off;
    private long generation;
    private long ignorePointerBeforeMs;
    private bool pointerBaselineValid;
    private int lastX, lastY;

    internal CapriPcControlState State => state;
    internal bool HasSession => state != CapriPcControlState.Off;
    internal bool ObservationAllowed => state == CapriPcControlState.ArmedReadOnly;
    internal bool PcInputEnabled => false; // H36-C required, never by preference.
    internal long Generation => generation;

    internal string Status => state switch {
        CapriPcControlState.Off => "PC OFF · Tidak ada sesi",
        CapriPcControlState.ArmedReadOnly =>
            "PC READ-ONLY · Monitoring mouse fisik, tidak ada klik/ketik otomatis",
        CapriPcControlState.PausedTakeover =>
            "PC PAUSED · Mouse mengambil alih; lanjutkan dengan konfirmasi baru",
        _ => "PC OFF"
    };

    internal string Start(CapriPcControlPreferences prefs,
        bool approvedByUser, bool capriActive, bool agentDesktopOptIn,
        bool gestureRunning, long nowMs)
    {
        if (!prefs.Valid || !prefs.Enabled || !approvedByUser ||
            !capriActive || !agentDesktopOptIn)
            return "PC OFF · Aktifkan fitur dan setujui sesi melalui Settings Capri.";
        if (gestureRunning || HasSession)
            return "PC ditolak · Gesture atau sesi PC lain masih aktif.";
        state = CapriPcControlState.ArmedReadOnly;
        generation++;
        ResetPointer(nowMs);
        return Status;
    }

    /// <summary>
    /// Conservative takeover: cursor displacement can also come from another
    /// application, in which case pausing is safer than claiming physical
    /// device attribution. This gate never automatically resumes PC control.
    /// </summary>
    internal void ObservePointer(int x, int y, long nowMs,
        bool trustedPcSettingsNavigation = false)
    {
        if (state != CapriPcControlState.ArmedReadOnly) return;
        if (!pointerBaselineValid)
        {
            lastX = x; lastY = y;
            pointerBaselineValid = true;
            return;
        }
        long dx = (long)x - lastX, dy = (long)y - lastY;
        lastX = x; lastY = y;
        // Physical navigation inside the *focused, local PC Control Settings*
        // can be used to select an action. It is not a tool grant. Outside
        // this restricted UI, ordinary takeover still PAUSES immediately.
        if (!trustedPcSettingsNavigation &&
            nowMs >= ignorePointerBeforeMs && dx * dx + dy * dy >= 36)
        {
            state = CapriPcControlState.PausedTakeover;
            generation++;
        }
    }

    internal void RebaselinePointer(int x, int y)
    {
        // Called after native consent popup closes. The consent mouse
        // movement has been observed; all subsequent motion is checked.
        if (state != CapriPcControlState.ArmedReadOnly) return;
        lastX = x;
        lastY = y;
        pointerBaselineValid = true;
        ignorePointerBeforeMs = 0;
    }

    internal string Resume(bool approvedByUser, bool gestureRunning,
        bool buttonsReleased, long nowMs)
    {
        if (state != CapriPcControlState.PausedTakeover)
            return "PC belum berada dalam mode PAUSED.";
        if (!approvedByUser || gestureRunning || !buttonsReleased)
            return "PC tetap PAUSED · Izin baru dan mouse dilepas diperlukan.";
        state = CapriPcControlState.ArmedReadOnly;
        generation++;
        ResetPointer(nowMs);
        return Status;
    }

    internal void Stop()
    {
        state = CapriPcControlState.Off;
        generation++;  // any external future lease must be invalidated
        pointerBaselineValid = false;
        ignorePointerBeforeMs = 0;
    }

    private void ResetPointer(long nowMs)
    {
        pointerBaselineValid = false;
        ignorePointerBeforeMs = nowMs + 700; // allow the confirming click to settle
    }
}
