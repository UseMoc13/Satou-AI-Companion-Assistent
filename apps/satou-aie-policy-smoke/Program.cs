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
Check(life.Tick(5282, ready), "before deadline");
Check(!life.Tick(5283, ready), "exact deadline");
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

var head = new System.Drawing.Rectangle(100, 200, 80, 100);
Check(CapriHeadPatPolicy.InHead(head, new(140, 220)), "head inside");
Check(CapriHeadPatPolicy.InHead(head, new(100, 244)), "head bottom inside");
Check(!CapriHeadPatPolicy.InHead(head, new(140, 245)), "body excluded");
Check(!CapriHeadPatPolicy.InHead(head, new(99, 220)), "outside excluded");
Check(!CapriHeadPatPolicy.InHead(default, new(0, 0)), "empty excluded");
Check(CapriHeadPatPolicy.ShortPress(100, 450, false), "short boundary");
Check(!CapriHeadPatPolicy.ShortPress(100, 451, false), "long hold");
Check(!CapriHeadPatPolicy.ShortPress(100, 200, true), "drag");
Check(!CapriHeadPatPolicy.ShortPress(-1, 200, false), "no press");
Check(!CapriHeadPatPolicy.ShortPress(200, 199, false), "clock");
Check(CapriHeadPatPolicy.ScaleY(0) == 1f, "start baseline");
Check(Math.Abs(CapriHeadPatPolicy.ScaleY(70) - .9f) < .001f, "visible squash peak");
Check(CapriHeadPatPolicy.ScaleY(280) == 1f, "end baseline");
var pat = new CapriHeadPatPulse();
Check(!pat.TryStart(0, default), "pat default off");
Check(!pat.TryStart(1, ready with { FocusMode = true }), "pat static denied");
Check(pat.TryStart(2, ready), "pat explicit");
Check(pat.ScaleY(72, ready) < 1f, "pat renders");
Check(!pat.Tick(73, ready with { VoiceBusy = true }), "pat voice cancellation");
Check(!pat.TryStart(74, ready), "pat cooldown");
Check(pat.TryStart(302, ready), "pat cooldown boundary");
Check(!pat.Tick(582, ready), "pat expires");
var prefRoot = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aie-headpat-" + Guid.NewGuid().ToString("N"));
try
{
    Check(!CapriHeadPatPreferences.Load(prefRoot), "preference default off");
    Check(CapriHeadPatPreferences.Save(prefRoot, true) && CapriHeadPatPreferences.Load(prefRoot), "preference on roundtrip");
    Check(CapriHeadPatPreferences.Save(prefRoot, false) && !CapriHeadPatPreferences.Load(prefRoot), "preference off roundtrip");
}
finally { if (System.IO.Directory.Exists(prefRoot)) System.IO.Directory.Delete(prefRoot, true); }
Console.WriteLine($"AIE-02A policy + lifecycle + head pat: {passed}/{passed} PASS");

Check(CapriHeadPatPolicy.ScaleY(35) < 1f && CapriHeadPatPolicy.ScaleY(35) > .9f, "quick compression");
Check(CapriHeadPatPolicy.ScaleY(175) > .9f && CapriHeadPatPolicy.ScaleY(175) < 1f, "smooth recovery");
var squashed = CapriHeadPatPolicy.SquashedBounds(head, .9f);
Check(squashed.Bottom == head.Bottom && squashed.Top == 210 && squashed.Width == head.Width, "bottom fixed");
Check(CapriHeadPatPolicy.PendingTap(10, 360, false), "pending stationary press");
Check(!CapriHeadPatPolicy.PendingTap(10, 361, false), "long press takes precedence");
Check(!CapriHeadPatPolicy.PendingTap(10, 20, true), "actual drag takes precedence");
Check(CapriHeadPatPolicy.WithinTapSlop(new(10,10), new(13,13)), "release slop boundary");
Check(!CapriHeadPatPolicy.WithinTapSlop(new(10,10), new(14,13)), "release outside slop");
var repeat = new CapriHeadPatPulse();
Check(repeat.TryStart(100, ready), "repeat initial");
float priorScale = repeat.ScaleY(170, ready);
Check(!repeat.TryStart(170, ready) && repeat.Active, "early repeat preserves pulse");
Check(repeat.ScaleY(170, ready) == priorScale, "early repeat preserves phase");
Check(!repeat.TryStart(380, ready) && !repeat.Active, "expiry before cooldown");
Check(repeat.TryStart(400, ready), "repeat allowed 300ms");
Check(!repeat.Tick(410, ready with { Dragging = true }), "actual drag cancels");
Check(repeat.ScaleY(411, ready) == 1f, "cancel restores scale");
Check(repeat.TryStart(700, ready), "repeat after cancellation cooldown");
Check(!repeat.Tick(710, ready with { Falling = true }), "fall cancels");
Check(repeat.ScaleY(710, ready) == 1f, "fall restores baseline");
Console.WriteLine($"AIE-02A2 squash + repeat: {passed}/{passed} PASS");

var tune = CapriHeadPatTuning.Default;
Check(tune.Valid && tune.DurationMs == 280 && tune.SquashPercent == 10 && tune.EffectiveInterval == 300 && !tune.HandGif, "accepted defaults");
var fast = new CapriHeadPatTuning(160, 5, 200, true);
var slow = new CapriHeadPatTuning(560, 15, 200, true);
Check(fast.Valid && slow.Valid, "preset bounds");
Check(slow.EffectiveInterval == 560, "interval at least duration");
Check(!new CapriHeadPatTuning(0, 10, 300, false).Valid, "invalid duration");
Check(!new CapriHeadPatTuning(280, 99, 300, false).Valid, "invalid intensity");
Check(!new CapriHeadPatTuning(280, 10, 1, false).Valid, "invalid interval");
Check(Math.Abs(CapriHeadPatPolicy.ScaleY(40, fast) - .95f) < .001f, "fast peak");
Check(Math.Abs(CapriHeadPatPolicy.ScaleY(140, slow) - .85f) < .001f, "slow peak");
Check(CapriHeadPatPolicy.ScaleY(560, slow) == 1f, "slow recovery");
Check(CapriHeadPatPolicy.HandFrame(0, 280, 7) == 0, "gif first");
Check(CapriHeadPatPolicy.HandFrame(279, 280, 7) == 6, "gif last");
Check(CapriHeadPatPolicy.HandFrame(280, 280, 7) == -1, "gif expired");
Check(CapriHeadPatPolicy.HandFrame(-1, 280, 7) == -1, "gif negative age");
Check(CapriHeadPatPolicy.HandFrame(10, 280, 0) == -1, "gif missing");
var tunedPulse = new CapriHeadPatPulse();
Check(tunedPulse.TryStart(1000, ready, slow), "slow admitted");
Check(tunedPulse.Tick(1400, ready), "slow lease extends beyond default");
Check(tunedPulse.HandFrame(1400, ready, 7) == 5, "slow gif phase");
Check(!tunedPulse.TryStart(1450, ready, fast) && tunedPulse.Active, "repeat keeps original tuning");
Check(!tunedPulse.Tick(1560, ready), "slow expiry");
Check(tunedPulse.TryStart(1560, ready, fast), "fast after slow");
Check(tunedPulse.HandFrame(1600, ready with { VoiceBusy = true }, 7) == -1, "gif busy blocked");
Check(!tunedPulse.Tick(1600, ready with { GestureActive = true }), "tuned pulse cancellation");
Check(!tunedPulse.TryStart(1601, ready, tune), "cooldown after cancel");
Check(tunedPulse.TryStart(1760, ready, tune), "default next");
Check(tunedPulse.HandFrame(1800, ready, 7) == -1, "gif default off");
var customLease = new CapriInteractionLifecycle();
Check(!customLease.TryStart(CapriInteractionEvent.FloatingFace, 0, ready, 300, 160), "custom duration only head pat");
Check(!customLease.TryStart(CapriInteractionEvent.HeadPat, 1, ready, 300, 561), "duration cap");
Check(CapriHeadPatPreferences.ParseTuning(CapriHeadPatPreferences.FormatTuning(slow)) == slow, "tuning roundtrip");
Check(CapriHeadPatPreferences.ParseTuning("280,10,300,2") == tune, "invalid gif flag fallback");
Check(CapriHeadPatPreferences.ParseTuning("560,99,200,1") == tune, "invalid tuning fallback");
var tuneRoot = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aie-tuning-" + Guid.NewGuid().ToString("N"));
try
{
    Check(CapriHeadPatPreferences.LoadTuning(tuneRoot) == tune, "missing tuning defaults");
    Check(CapriHeadPatPreferences.Save(tuneRoot, true), "legacy enabled preserved");
    Check(CapriHeadPatPreferences.SaveTuning(tuneRoot, slow), "tuning persisted");
    Check(CapriHeadPatPreferences.Load(tuneRoot) && CapriHeadPatPreferences.LoadTuning(tuneRoot) == slow, "independent settings");
    Check(!CapriHeadPatPreferences.SaveTuning(tuneRoot, default), "invalid save rejected");
    Check(CapriHeadPatPreferences.LoadTuning(tuneRoot) == slow, "invalid save leaves original");
    System.IO.File.WriteAllText(CapriHeadPatPreferences.TuningPathFor(tuneRoot), "broken");
    Check(CapriHeadPatPreferences.LoadTuning(tuneRoot) == tune && CapriHeadPatPreferences.Load(tuneRoot), "corrupt tuning fallback preserves opt-in");
}
finally { if (System.IO.Directory.Exists(tuneRoot)) System.IO.Directory.Delete(tuneRoot, true); }
Console.WriteLine($"AIE-02B1 tuning + hand timing: {passed}/{passed} PASS");
