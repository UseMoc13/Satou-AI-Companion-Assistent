using Satou.Desktop;

int passed = 0;
void Check(bool result, string name)
{
    if (!result) throw new InvalidOperationException(name);
    passed++;
}
var ready = new CapriInteractionContext(Enabled: true, CapriActive: true);
foreach (var kind in Enum.GetValues<CapriInteractionEvent>())
{
    Check(!CapriInteractionPolicy.CanPresent(kind, default), "default off");
    Check(!CapriInteractionPolicy.CanPresent(kind, ready with { CapriActive = false }), "other persona");
    Check(!CapriInteractionPolicy.CanPresent(kind, ready with { Dragging = true }), "drag");
    Check(!CapriInteractionPolicy.CanPresent(kind, ready with { Falling = true }), "fall");
    Check(!CapriInteractionPolicy.CanPresent(kind, ready with { Transitioning = true }), "transition");
    Check(!CapriInteractionPolicy.CanPresent(kind, ready with { GestureActive = true }), "gesture");
    Check(!CapriInteractionPolicy.CanPresent(kind, ready with { Fullscreen = true }), "fullscreen");
    bool task = kind == CapriInteractionEvent.TaskReaction;
    Check(CapriInteractionPolicy.CanPresent(kind, ready) == !task, "idle routing");
    Check(CapriInteractionPolicy.CanPresent(kind, ready with { DesktopTaskActive = true }) == task, "task ownership");
    Check(!CapriInteractionPolicy.CanPresent(kind, ready with { VoiceBusy = true }), "voice priority");
    bool direct = kind == CapriInteractionEvent.HeadPat;
    Check(CapriInteractionPolicy.CanPresent(kind, ready with { UserInputActive = true }) == direct, "input priority");
    Check(CapriInteractionPolicy.CanPresent(kind, ready with { FocusMode = true }) == direct, "focus priority");
    Check(CapriInteractionPolicy.MaxDurationMs(kind) is > 0 and <= 10000, "bounded presentation");
    Check(!CapriInteractionPolicy.CanReplace(kind, kind), "no equal-priority preemption");
}
Check(!CapriInteractionPolicy.CanPresent((CapriInteractionEvent)999, ready), "unknown event denied");
Check(CapriInteractionPolicy.CanReplace(CapriInteractionEvent.TaskReaction, CapriInteractionEvent.VisualPossession), "task over possession");
Check(!CapriInteractionPolicy.CanReplace(CapriInteractionEvent.VisualMischief, CapriInteractionEvent.HeadPat), "mischief cannot interrupt direct interaction");
Console.WriteLine($"AIE-01 presentation policy: {passed}/{passed} PASS");

var life = new CapriInteractionLifecycle();
Check(!life.TryStart(CapriInteractionEvent.HeadPat, 0, default, 3000), "lease disabled");
Check(life.TryStart(CapriInteractionEvent.VisualMischief, 1, ready, 5000), "lease start");
Check(!life.TryStart(CapriInteractionEvent.VisualMischief, 2, ready, 5000), "lease duplicate");
Check(life.TryStart(CapriInteractionEvent.HeadPat, 3, ready, 5000), "lease preempt");
Check(life.Active == CapriInteractionEvent.HeadPat, "headpat active");
Check(!life.TryStart(CapriInteractionEvent.AmbientDialogue, 4, ready, 1000), "lower priority blocked");
Check(!life.Tick(5, ready with { GestureActive = true }), "gesture cancels");
Check(life.Active == null, "cancel clears");
Check(!life.TryStart(CapriInteractionEvent.HeadPat, 6, ready, 5000), "cancel does not refund");
Check(life.TryStart(CapriInteractionEvent.HeadPat, 5003, ready, 5000), "cooldown boundary");
Check(life.Tick(7502, ready), "before deadline");
Check(!life.Tick(7503, ready), "exact deadline");
Check(life.TryStart(CapriInteractionEvent.VisualPossession, 8000, ready, 10000), "possession");
Check(!life.Tick(8001, ready with { VoiceBusy = true }), "voice cancels");
Check(life.TryStart(CapriInteractionEvent.TaskReaction, 8002, ready with { DesktopTaskActive = true }, 4000), "task presentation");
Check(!life.Tick(8003, ready), "task ended");
Check(!life.TryStart(CapriInteractionEvent.HeadPat, 7000, ready, 5000), "backward clock");
Check(!life.TryStart((CapriInteractionEvent)999, 9000, ready, 1000), "unknown");
Check(life.TryStart(CapriInteractionEvent.AmbientDialogue, 10000, ready, 0), "duration clamped cooldown");
life.Cancel();
Check(!life.TryStart(CapriInteractionEvent.AmbientDialogue, 10001, ready, 0), "bounded cooldown persists");
Check(life.TryStart(CapriInteractionEvent.AmbientDialogue, 18000, ready, 0), "minimum cooldown boundary");
life.Cancel();
Check(!life.TryStart(CapriInteractionEvent.HeadPat, long.MaxValue - 1, ready, 1), "overflow boundary");
Console.WriteLine($"AIE-01 policy + lifecycle: {passed}/{passed} PASS");

var probe = new CapriInteractionRuntimeProbe();
Check(!probe.Enabled && !probe.Active, "probe starts off");
Check(!probe.Start(0, ready), "probe denied off");
probe.SetEnabled(true);
Check(!probe.Start(1, ready with { VoiceBusy = true }), "probe busy denied");
Check(probe.Start(2, ready), "probe explicit start");
Check(probe.Active, "probe active");
Check(!probe.Tick(3, ready with { GestureActive = true }), "probe gesture cancels");
Check(!probe.Start(4, ready), "probe cooldown");
Check(probe.Start(10002, ready), "probe cooldown elapsed");
probe.SetEnabled(false);
Check(!probe.Active && !probe.Enabled, "probe disabled cancels");
Check(!probe.Start(20002, ready), "probe remains off");
Console.WriteLine($"AIE-01 policy + lifecycle + probe: {passed}/{passed} PASS");
