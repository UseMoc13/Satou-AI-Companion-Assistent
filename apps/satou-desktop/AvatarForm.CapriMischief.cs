using System;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private readonly CapriMischiefScheduler mischief=new();
    private readonly Random mischiefRandom=new();
    private long nextMischiefSample=-1;

    [StructLayout(LayoutKind.Sequential)]
    private struct MischiefLastInput { internal uint Size, Tick; }
    [DllImport("user32.dll",EntryPoint="GetLastInputInfo")]
    [return:MarshalAs(UnmanagedType.Bool)]
    private static extern bool MischiefGetLastInput(ref MischiefLastInput info);

    // Read only elapsed time since the last input, not keys, pointer coordinates,
    // app content or interaction history. Native failure blocks the shadow lease.
    private bool MischiefQuietDesktop()
    {
        try
        {
            var info=new MischiefLastInput {Size=(uint)Marshal.SizeOf<MischiefLastInput>()};
            return CapriMischiefScheduler.InputQuiet(MischiefGetLastInput(ref info),
                unchecked((uint)Environment.TickCount),info.Tick,mischief.Tuning.IdleSeconds*1000) &&
                !CompanionWindowSurfaces.ForegroundIsFullscreen();
        }
        catch(Exception ex) when(ex is DllNotFoundException or EntryPointNotFoundException
            or System.ComponentModel.Win32Exception or ArgumentException or InvalidOperationException)
        { return false; }
    }

    private string MischiefCommand(string command)
    {
        long now=Environment.TickCount64;
        if(!MoodSessionActive) mischief.SetEnabled(false,now);
        if(command=="mischief-tuning") return mischief.Tuning.Format();
        if(command.StartsWith("mischief-tuning-save:",StringComparison.Ordinal))
        {
            if(!MoodSessionActive || pendingCharacterSwitch!=null) return "BUSY";
            if(!CapriMischiefTuning.TryParse(command["mischief-tuning-save:".Length..],out var tuning)) return "INVALID";
            return mischief.SaveConfiguration(FindProjectRoot(),tuning,now);
        }
        if(command.StartsWith("mischief-preview:",StringComparison.Ordinal))
        {
            if(!MoodSessionActive || pendingCharacterSwitch!=null) return "BUSY";
            string[] fields=command["mischief-preview:".Length..].Split(':');
            if(fields.Length!=2 || !Enum.TryParse<CapriMischiefMode>(fields[0],out var mode) ||
                !Enum.TryParse<CapriMischiefEvent>(fields[1],out var kind)) return "INVALID";
            return CapriMischiefScheduler.Preview(mischief.Tuning,mode,kind);
        }
        switch(command)
        {
            case "mischief-enable":
                if(MoodSessionActive && pendingCharacterSwitch==null)
                    mischief.SetEnabled(true,now);
                break;
            case "mischief-disable": mischief.SetEnabled(false,now); break;
            case "mischief-cancel": mischief.Cancel(now); break;
            case "mischief-status": break;
            default: return "Perintah mischief tidak dikenal.";
        }
        return mischief.Snapshot();
    }
    private void TickMischief(long now)
    {
        if(!mischief.Enabled) return;
        if(!MoodSessionActive) { mischief.SetEnabled(false,now); return; }
        if(now<nextMischiefSample) return;
        nextMischiefSample=now+250;
        var current=exclusiveFace ?
            (liveFace is {Visible:true,IsDisposed:false} && possessionTarget==IntPtr.Zero &&
             !possessionFallback ? CapriMischiefMode.Face : CapriMischiefMode.None) :
            (Visible && !restVisualSuppressed ? CapriMischiefMode.Body : CapriMischiefMode.None);
        bool faceBusy=exclusiveFace && (modeReturning || !modeBodyCleared ||
            now-modeStartedAt<modeOptions.TotalMs || possessionSelectAt>=0 ||
            possessionReleaseAt>=0 || possessionFxStarted>=0 || modeTravel!=null ||
            possessionTravel!=null);
        var local=AieLocalContext();
        local=local with {
            CapriActive=MoodSessionActive && pendingCharacterSwitch==null &&
                current!=CapriMischiefMode.None,
            Transitioning=local.Transitioning || faceBusy
        };
        bool eligible=CapriInteractionPolicy.CanPresent(CapriInteractionEvent.VisualMischief,local) &&
            settingsPanel?.Visible!=true && chatPanel?.Visible!=true &&
            capriComposer?.Visible!=true && capriAnswerBox?.Visible!=true &&
            radialMenu?.Visible!=true && Control.MouseButtons==MouseButtons.None &&
            !headPatPulse.Active && !patEscape && !patVoiceOwned &&
            !aieProbe.Active && !behavior.IsCapriPlayfulActive(now) &&
            scenePose=="idle" && microGlitchStartedAt<0 &&
            MischiefQuietDesktop();
        // Existing scene/possession schedulers remain the sole visual owners.
        // This local adapter is not authoritative CIAE admission for real actions.
        mischief.Tick(now,current,eligible,
            mischiefRandom.Next((mischief.Tuning.MaxSeconds-mischief.Tuning.MinSeconds)*1000+1),
            mischiefRandom.Next(12));
    }
}
