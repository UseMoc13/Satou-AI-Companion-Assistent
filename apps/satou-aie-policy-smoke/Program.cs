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
