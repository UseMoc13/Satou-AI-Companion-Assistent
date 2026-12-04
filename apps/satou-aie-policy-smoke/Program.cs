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
Check(!customLease.TryStart(CapriInteractionEvent.HeadPat, 1, ready, 300, 1201), "duration cap");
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

var advanced = new CapriHeadPatTuning(1200, 10, 120, true, 85, -10, 12, 150, true, true);
Check(advanced.Valid && advanced.EffectiveInterval == 1200, "advanced max duration");
Check((advanced with { DurationMs = 120 }).Valid, "minimum duration");
Check(!(advanced with { DurationMs = 119 }).Valid, "below minimum");
Check(!(advanced with { DurationMs = 1201 }).Valid, "above maximum");
Check(!(advanced with { GifSize = 151 }).Valid, "size bound");
Check(!(advanced with { GifX = -101 }).Valid, "x bound");
Check(!(advanced with { GifY = 101 }).Valid, "y bound");
Check(!(advanced with { GifSpeed = 201 }).Valid, "speed bound");
Check(CapriHeadPatPreferences.ParseTuning("280,10,300,0") == tune, "legacy migration");
Check(CapriHeadPatPreferences.ParseTuning(CapriHeadPatPreferences.FormatTuning(advanced)) == advanced, "advanced roundtrip");
Check(CapriHeadPatPreferences.ParseTuning("280,10,300,1,65,0,0,100,2,0") == tune, "invalid flip");
Check(CapriHeadPatPolicy.HandFrame(140,280,8,50) == 2, "gif slow");
Check(CapriHeadPatPolicy.HandFrame(140,280,8,200) == 7, "gif fast clamps");
Check(CapriHeadPatPolicy.HandFrame(280,280,8,50) == -1, "gif never extends pulse");
var bodyRect = new System.Drawing.Rectangle(100,100,100,200);
var canvasSize = new System.Drawing.Size(400,400);
var gifImageSize = new System.Drawing.Size(100,50);
var standardHand = CapriHeadPatPolicy.HandBounds(bodyRect, canvasSize, gifImageSize, tune);
var adjustedHand = CapriHeadPatPolicy.HandBounds(bodyRect, canvasSize, gifImageSize, tune with { GifX = 10, GifY = 10 });
Check(Math.Abs(standardHand.Width - 65) < .001f, "legacy size");
Check(Math.Abs(adjustedHand.X - standardHand.X - 10) < .001f, "x offset");
Check(Math.Abs(adjustedHand.Y - standardHand.Y - 20) < .001f, "y offset");
var clampedHand = CapriHeadPatPolicy.HandBounds(bodyRect, canvasSize, gifImageSize, advanced with { GifX = -100, GifY = -100, GifSize = 150 });
Check(clampedHand.Left >= 0 && clampedHand.Top >= 0 && clampedHand.Right <= 400 && clampedHand.Bottom <= 400, "canvas bounds");
var longPat = new CapriHeadPatPulse();
Check(longPat.TryStart(100, ready, advanced), "long pulse admission");
Check(longPat.Tick(1299, ready), "long pulse active");
Check(!longPat.Tick(1300, ready), "long pulse expiry");
var rubTest = new CapriHeadRub();
Check(!rubTest.Move(100, new(10,10), true), "rub starts");
Check(!rubTest.Move(110, new(20,10), true), "one direction not enough");
Check(rubTest.Move(120, new(14,10), true), "reversal triggers");
Check(!rubTest.Move(130, new(14,10), true), "stationary no trigger");
Check(!rubTest.Move(140, new(30,10), false), "disabled clears");
Check(!rubTest.Move(150, new(20,10), true), "reentry fresh");
Check(!rubTest.Move(160, new(30,10), true), "new stroke");
Check(!rubTest.Move(800, new(20,10), true), "timeout resets");
rubTest.Reset();
Check(!rubTest.Move(810, new(30,10), true), "explicit reset");
Console.WriteLine($"AIE-02B2 advanced tuning + rub: {passed}/{passed} PASS");

var tol = new CapriHeadPatToleranceSettings(true, 3, 5, true);
var patience = new CapriHeadPatTolerance();
Check(CapriHeadPatToleranceSettings.Default.Valid && !CapriHeadPatToleranceSettings.Default.Enabled, "tolerance default off");
Check(!patience.Blocked(0, CapriHeadPatToleranceSettings.Default), "off never blocks");
Check(patience.Admit(0, CapriHeadPatToleranceSettings.Default) == CapriHeadPatReaction.None && patience.Count == 0, "off no count");
Check(patience.Admit(100, tol) == CapriHeadPatReaction.None && patience.Count == 1, "first pat");
Check(patience.Admit(400, tol) == CapriHeadPatReaction.Warning && patience.Count == 2, "warn once");
Check(patience.Admit(700, tol) == CapriHeadPatReaction.Reject && patience.Count == 3, "reject at limit");
Check(patience.Blocked(701, tol), "cooldown blocks");
Check(patience.Admit(900, tol) == CapriHeadPatReaction.None && patience.Count == 3, "blocked attempts do not extend");
Check(patience.Blocked(5699, tol), "before recovery");
Check(!patience.Blocked(5700, tol) && patience.Count == 0, "recovered");
Check(patience.Admit(5800, tol) == CapriHeadPatReaction.None, "fresh count");
Check(patience.Admit(10800, tol) == CapriHeadPatReaction.None && patience.Count == 1, "idle resets");
patience.Reset();
Check(patience.Count == 0 && !patience.Blocked(0, tol), "manual reset");
Check(!(tol with { Limit = 2 }).Valid && !(tol with { Limit = 31 }).Valid, "limit bounds");
Check(!(tol with { RecoverySeconds = 4 }).Valid && !(tol with { RecoverySeconds = 121 }).Valid, "recovery bounds");
Check(CapriHeadPatPreferences.ParseTolerance(CapriHeadPatPreferences.FormatTolerance(tol)) == tol, "tolerance roundtrip");
Check(CapriHeadPatPreferences.ParseTolerance("1,0,5,1") == CapriHeadPatToleranceSettings.Default, "invalid tolerance fallback");
Check(CapriHeadPatPreferences.ParseTolerance("1,3,5,2") == CapriHeadPatToleranceSettings.Default, "invalid teleport flag");
var tolRoot = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aie-tol-" + Guid.NewGuid().ToString("N"));
try
{
    Check(CapriHeadPatPreferences.LoadTolerance(tolRoot) == CapriHeadPatToleranceSettings.Default, "missing tolerance");
    Check(CapriHeadPatPreferences.SaveTolerance(tolRoot, tol), "save tolerance");
    Check(CapriHeadPatPreferences.LoadTolerance(tolRoot) == tol, "load tolerance");
    Check(!CapriHeadPatPreferences.SaveTolerance(tolRoot, tol with { Limit = 0 }), "invalid save rejected");
    Check(CapriHeadPatPreferences.LoadTolerance(tolRoot) == tol, "invalid save preserves");
    Check(CapriHeadPatPreferences.LoadTuning(tolRoot) == CapriHeadPatTuning.Default, "independent tuning");
}
finally { if (System.IO.Directory.Exists(tolRoot)) System.IO.Directory.Delete(tolRoot, true); }
Check(CapriHeadPatTolerance.TryDestination(new(0,0,1000,700), new(200,300), new(50,500), out var escapePoint) &&
    escapePoint.X == 800 && escapePoint.Y == 400, "same screen far side clamped");
Check(CapriHeadPatTolerance.TryDestination(new(-1000,0,1000,700), new(200,300), new(-200,100), out var escapeLeft) &&
    escapeLeft.X == -1000 && escapeLeft.Y == 100, "negative monitor coordinates");
Check(!CapriHeadPatTolerance.TryDestination(new(0,0,250,400), new(240,300), new(0,0), out _), "no room to escape");
Check(!CapriHeadPatTolerance.TryDestination(new(0,0,100,100), new(200,300), new(0,0), out _), "oversize denied");
Console.WriteLine($"AIE-02C tolerance + rejection: {passed}/{passed} PASS");

Check(!CapriHeadPatVoicePolicy.Allowed("off", "reject", 0), "voice off");
Check(CapriHeadPatVoicePolicy.Allowed("reject", "reject", 3), "reject voice");
Check(!CapriHeadPatVoicePolicy.Allowed("reject", "warning", 0), "reject only");
Check(CapriHeadPatVoicePolicy.Allowed("all", "warning", 2), "warning voice");
Check(CapriHeadPatVoicePolicy.Allowed("all", "reject", 0), "all reject");
Check(!CapriHeadPatVoicePolicy.Allowed("all", "warning", 3), "invalid warning index");
Check(!CapriHeadPatVoicePolicy.Allowed("all", "reject", -1), "invalid negative");
Check(!CapriHeadPatVoicePolicy.Allowed("all", "reject", 4), "invalid reject index");
Check(!CapriHeadPatVoicePolicy.Allowed("all", "chat", 0), "no arbitrary cue");
Check(!CapriHeadPatVoicePolicy.Allowed("yes", "reject", 0), "invalid mode");
var voiceRoot = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aie-voice-" + Guid.NewGuid().ToString("N"));
try
{
    Check(CapriHeadPatPreferences.LoadVoiceMode(voiceRoot) == "off", "voice default");
    Check(CapriHeadPatPreferences.SaveVoiceMode(voiceRoot, "reject"), "voice save");
    Check(CapriHeadPatPreferences.LoadVoiceMode(voiceRoot) == "reject", "voice load");
    Check(!CapriHeadPatPreferences.SaveVoiceMode(voiceRoot, "anything"), "invalid voice save");
    Check(CapriHeadPatPreferences.LoadVoiceMode(voiceRoot) == "reject", "invalid save preserves voice mode");
    Check(CapriHeadPatPreferences.SaveVoiceMode(voiceRoot, "off"), "voice disable");
    Check(CapriHeadPatPreferences.LoadVoiceMode(voiceRoot) == "off", "voice off persisted");
    Check(CapriHeadPatPreferences.LoadTolerance(voiceRoot) == CapriHeadPatToleranceSettings.Default, "independent tolerance");
}
finally { if (System.IO.Directory.Exists(voiceRoot)) System.IO.Directory.Delete(voiceRoot, true); }
Console.WriteLine($"AIE-02D voice policy: {passed}/{passed} PASS");

Check(CapriHeadPatEscapePolicy.CanRepeat(true, true, true, true, false), "recovery left escape");
Check(!CapriHeadPatEscapePolicy.CanRepeat(false, true, true, true, false), "right never escapes");
Check(!CapriHeadPatEscapePolicy.CanRepeat(true, false, true, true, false), "normal interval not recovery");
Check(!CapriHeadPatEscapePolicy.CanRepeat(true, true, false, true, false), "teleport off");
Check(!CapriHeadPatEscapePolicy.CanRepeat(true, true, true, false, false), "priority blocks");
Check(!CapriHeadPatEscapePolicy.CanRepeat(true, true, true, true, true), "no overlapping escape");
Check(CapriHeadPatEscapePolicy.VoiceOwned(true, "speaking"), "own speech");
Check(CapriHeadPatEscapePolicy.VoiceOwned(true, "processing"), "own synthesis");
Check(!CapriHeadPatEscapePolicy.VoiceOwned(false, "speaking"), "unowned speech");
Check(!CapriHeadPatEscapePolicy.VoiceOwned(true, "recording"), "mic never own");
Check(!CapriHeadPatEscapePolicy.VoiceOwned(true, "confirming"), "review never own");
Console.WriteLine($"AIE-02D1 repeat escape + voice ownership: {passed}/{passed} PASS");

var escapeRng = new Random(124);
var escapePositions = new System.Collections.Generic.HashSet<System.Drawing.Point>();
for (int i = 0; i < 20; i++)
{
    bool found = CapriHeadPatEscapePolicy.TryRandomDestination(
        new(-1000, 0, 1000, 700), new(200, 300), new(-500, 200),
        escapeRng, out var randomEscape);
    Check(found && randomEscape.X >= -1000 && randomEscape.X <= -200 &&
        randomEscape.Y >= 0 && randomEscape.Y <= 400 &&
        CapriHeadPatEscapePolicy.FarEnough(new(-500,200), randomEscape, new(200,300)),
        "random escape bounded and distant");
    escapePositions.Add(randomEscape);
}
Check(escapePositions.Count > 2, "escape not fixed left/right");
Check(!CapriHeadPatEscapePolicy.TryRandomDestination(new(0,0,200,300), new(200,300),
    new(0,0), escapeRng, out _), "cramped area fails closed");
Check(!CapriHeadPatEscapePolicy.TryRandomDestination(new(0,0,100,100), new(200,300),
    new(0,0), escapeRng, out _), "oversized avatar denied");
Check(CapriHeadPatEscapePolicy.BriefReactionPress(100,120,true,false), "short click retains bubble");
Check(!CapriHeadPatEscapePolicy.BriefReactionPress(100,120,true,true), "real drag yields bubble");
Check(!CapriHeadPatEscapePolicy.BriefReactionPress(100,5000,true,false), "long hold yields bubble");
Check(!CapriHeadPatEscapePolicy.BriefReactionPress(-1,120,true,false), "no stale press");
Console.WriteLine($"AIE-02D2 random escape + bubble press: {passed}/{passed} PASS");

var patMonitor = new System.Drawing.Rectangle(-1920, 0, 1920, 1080);
var patWork = new System.Drawing.Rectangle(-1920, 0, 1920, 1040);
Check(CapriHeadPatEscapePolicy.WindowFillsDisplay(new(-1800,100,900,600),patMonitor,patWork,true), "maximized flag blocks seat");
Check(CapriHeadPatEscapePolicy.WindowFillsDisplay(patMonitor,patMonitor,patWork,false), "fullscreen seat blocked");
Check(CapriHeadPatEscapePolicy.WindowFillsDisplay(patWork,patMonitor,patWork,false), "borderless work-area seat blocked");
Check(!CapriHeadPatEscapePolicy.WindowFillsDisplay(new(-1800,100,900,600),patMonitor,patWork,false), "ordinary window remains eligible");
Check(!CapriHeadPatEscapePolicy.WindowFillsDisplay(new(-1920,150,1920,800),patMonitor,patWork,false), "wide window below top remains eligible");
Check(!CapriHeadPatEscapePolicy.EscapePerchHeadroom(new(-1900,10,900,600),patMonitor,48), "escape needs headroom");
Check(CapriHeadPatEscapePolicy.EscapePerchHeadroom(new(-1900,100,900,600),patMonitor,48), "visible titlebar escape");
Console.WriteLine($"AIE-02D3 window perch guard: {passed}/{passed} PASS");

Check(CapriFaceExpressionPolicy.Eyes.Length == 39, "39 eyes");
Check(CapriFaceExpressionPolicy.Mouths.Length == 13, "13 mouths");
Check(CapriFaceExpressionPolicy.Presets.Length == 16, "16 presets");
Check(CapriFaceExpressionPolicy.Eyes.Distinct().Count() == 39, "unique eyes");
Check(CapriFaceExpressionPolicy.Mouths.Distinct().Count() == 13, "unique mouths");
for (int e = 0; e < 39; e++)
for (int m = 0; m < 13; m++)
    Check(CapriFaceExpressionPolicy.TryPair(e,m,out var eyeName,out var mouthName) &&
        eyeName.StartsWith("eyes_") && mouthName.StartsWith("mouth_"), "valid fixed pair");
for (int i = 0; i < 16; i++)
    Check(CapriFaceExpressionPolicy.TryPreset(i,out int ei,out int mi) &&
        CapriFaceExpressionPolicy.TryPair(ei,mi,out var en,out var mn) &&
        en == CapriFaceExpressionPolicy.Presets[i].Eyes && mn == CapriFaceExpressionPolicy.Presets[i].Mouth, "preset maps");
Check(!CapriFaceExpressionPolicy.TryPair(-1,0,out _,out _), "invalid eye");
Check(!CapriFaceExpressionPolicy.TryPair(0,13,out _,out _), "invalid mouth");
Check(!CapriFaceExpressionPolicy.TryPreset(16,out _,out _), "custom is not preset");
foreach (int h in new[] {341,342})
foreach (int offset in new[] {-120,0,120})
    Check(CapriFaceExpressionPolicy.TryLayout(new(1024,h),new(1024,339),offset,out var er,out var mr) &&
        er.Top == 80 && mr.Top == 422 + offset && mr.Bottom <= CapriFaceExpressionPolicy.CanvasHeight, "fixed bounded face layout");
Check(!CapriFaceExpressionPolicy.TryLayout(new(1024,339),new(1024,339),0,out _,out _), "wrong eye dimensions");
Check(!CapriFaceExpressionPolicy.TryLayout(new(1024,341),new(1024,341),0,out _,out _), "wrong mouth dimensions");
Check(!CapriFaceExpressionPolicy.TryLayout(new(1024,341),new(1024,339),121,out _,out _), "offset bounds");
Console.WriteLine($"AIE-03A face catalog + composition geometry: {passed}/{passed} PASS");

var facePanelRect = CapriFaceExpressionPolicy.EyePanelBounds;
var facePanelColor = CapriFaceExpressionPolicy.EyePanelColor;
Check(facePanelColor.A == 255 && facePanelColor.R == 2 && facePanelColor.G == 250 &&
    facePanelColor.B == 149, "owner exact eye panel color");
Check(facePanelRect == new System.Drawing.Rectangle(0,80,1024,342), "fixed rectangular panel");
Check(new System.Drawing.Rectangle(0,0,1024,920).Contains(facePanelRect), "panel inside face canvas");
foreach (int h in new[] {341,342})
    Check(CapriFaceExpressionPolicy.TryLayout(new(1024,h),new(1024,339),0,
        out var panelEye,out var panelMouth) && facePanelRect.Contains(panelEye) &&
        panelMouth.Top >= facePanelRect.Bottom, "eye covered and default mouth below panel");
Console.WriteLine($"AIE-03A1 green eye panel geometry: {passed}/{passed} PASS");

Check(CapriFaceExpressionPolicy.TryParseLive("5,1,0,0,1,240,0",out int liveEye,out int liveMouth,out int liveOffset,
    out bool liveFlip,out bool livePanel,out int liveWidth,out int liveCorner) &&
    liveEye == 5 && liveMouth == 1 && liveOffset == 0 && !liveFlip && livePanel &&
    liveWidth == 240 && liveCorner == 0, "live payload");
foreach (string badLive in new[] {"5,1,0,0,1,119,0","5,1,0,0,1,481,0","39,1,0,0,1,240,0",
    "5,13,0,0,1,240,0","5,1,121,0,1,240,0","5,1,0,2,1,240,0",
    "5,1,0,0,2,240,0","5,1,0,0,1,240,6","5,1,0,0,1,240","5,1,0,0,1,240,0,0"})
    Check(!CapriFaceExpressionPolicy.TryParseLive(badLive,out _,out _,out _,out _,out _,out _,out _), "bad live payload");
Check(CapriFaceExpressionPolicy.CanShowLive(ready), "explicit live idle");
Check(!CapriFaceExpressionPolicy.CanShowLive(default), "live inactive");
Check(!CapriFaceExpressionPolicy.CanShowLive(ready with {VoiceBusy=true}), "live yields voice");
Check(!CapriFaceExpressionPolicy.CanShowLive(ready with {GestureActive=true}), "live yields gesture");
Check(!CapriFaceExpressionPolicy.CanShowLive(ready with {DesktopTaskActive=true}), "live yields task");
Check(!CapriFaceExpressionPolicy.CanShowLive(ready with {Fullscreen=true}), "live yields fullscreen");
Check(!CapriFaceExpressionPolicy.CanShowLive(ready with {FocusMode=true}), "live yields focus");
Check(!CapriFaceExpressionPolicy.CanShowLive(ready with {Dragging=true}), "live yields drag");
Check(!CapriFaceExpressionPolicy.CanShowLive(ready with {Transitioning=true}), "live yields transition");
var liveWork = new System.Drawing.Rectangle(-1920,0,1920,1040);
for (int lc = 0; lc < 4; lc++)
    Check(CapriFaceExpressionPolicy.TryLiveBounds(liveWork,240,lc,default,default,out var liveRect) &&
        liveWork.Contains(liveRect) && liveRect.Width == 240 && liveRect.Height == 216 &&
        liveRect.X == (lc%2==0 ? -252 : -1908) && liveRect.Y == (lc<2 ? 12 : 812), "live corner");
Check(CapriFaceExpressionPolicy.TryLiveBounds(liveWork,240,0,new(-252,12,240,216),default,out var liveFallback) &&
    liveFallback.X == -1908 && liveFallback.Y == 12, "live avoids avatar");
Check(CapriFaceExpressionPolicy.TryLiveBounds(liveWork,240,0,new(-252,12,240,216),new(-1908,12,240,216),out var liveDockFallback) &&
    liveDockFallback.Y == 812, "live avoids dock");
Check(!CapriFaceExpressionPolicy.TryLiveBounds(liveWork,240,0,liveWork,default,out _), "no free corner");
Check(!CapriFaceExpressionPolicy.TryLiveBounds(new(0,0,130,130),120,0,default,default,out _), "small work area");
Check(CapriFaceExpressionPolicy.LiveDurationMs == 60000, "bounded manual live session");
Console.WriteLine($"AIE-03B live face placement + guard: {passed}/{passed} PASS");

foreach (int pos in new[] {4,5})
    Check(CapriFaceExpressionPolicy.TryLiveBounds(liveWork,240,pos,default,default,out var midFace) &&
        midFace.Y == 412 && midFace.X == (pos == 4 ? -252 : -1908), "middle side");
Check(CapriFaceExpressionPolicy.TryParseLiveAnimation("5,1,0,1,1,240,5,1,0",
    out _,out _,out _,out bool eyeMirror,out _,out _,out int eyePosition,out bool eyeTracking,out bool eyeBlink) &&
    eyeMirror && eyePosition == 5 && eyeTracking && !eyeBlink, "animated payload");
foreach (string malformedFace in new[] {"5,1,0,0,1,240,5,2,1","5,1,0,0,1,240,5,1,2",
    "5,1,0,0,1,240,6,1,1","5,1,0,0,1,240,5,1","5,1,0,0,1,240,5,1,1,0"})
    Check(!CapriFaceExpressionPolicy.TryParseLiveAnimation(malformedFace,out _,out _,out _,out _,out _,out _,out _,out _,out _),
        "invalid animated payload");
var eyeBounds = new System.Drawing.Rectangle(0,0,240,216);
int neutralEye = CapriFaceExpressionPolicy.NeutralEye;
var eyeCenter = new System.Drawing.Point(120,59);
var gazeCases = new (int X,int Y,string Name)[] {
    (300,59,"right"),(300,239,"down_right"),(120,239,"down"),(-60,239,"down_left"),
    (-60,59,"left"),(-60,-121,"up_left"),(120,-121,"up"),(300,-121,"up_right")
};
foreach (var gc in gazeCases)
    Check(CapriFaceExpressionPolicy.Eyes[CapriFaceExpressionPolicy.ResolveEye(neutralEye,eyeBounds,
        new(gc.X,gc.Y),false,true,false)] == "eyes_look_" + gc.Name + ".png", "eight gaze directions");
Check(CapriFaceExpressionPolicy.ResolveEye(neutralEye,eyeBounds,eyeCenter,false,true,false) == neutralEye,"neutral deadzone");
Check(CapriFaceExpressionPolicy.Eyes[CapriFaceExpressionPolicy.ResolveEye(neutralEye,eyeBounds,new(300,59),true,true,false)] ==
    "eyes_look_left.png","mirrored gaze");
Check(CapriFaceExpressionPolicy.ResolveEye(neutralEye,eyeBounds,new(300,59),false,false,false) == neutralEye,"gaze off");
Check(CapriFaceExpressionPolicy.ResolveEye(neutralEye,eyeBounds,new(300,59),false,true,true) ==
    CapriFaceExpressionPolicy.BlinkEye,"blink overrides gaze");
int angryEye = Array.IndexOf(CapriFaceExpressionPolicy.Eyes,"eyes_angry.png");
int offlineEye = Array.IndexOf(CapriFaceExpressionPolicy.Eyes,"eyes_offline.png");
Check(CapriFaceExpressionPolicy.ResolveEye(angryEye,eyeBounds,new(300,59),false,true,false) == angryEye,"expression preserved");
Check(CapriFaceExpressionPolicy.ResolveEye(offlineEye,eyeBounds,new(300,59),false,true,true) == offlineEye,"offline unchanged");
Check(CapriFaceExpressionPolicy.NeededEyes(neutralEye,true,true).Length == 10,"bounded animated cache");
Check(CapriFaceExpressionPolicy.NeededEyes(neutralEye,false,false).Length == 1,"static cache");
Check(CapriFaceExpressionPolicy.NeededEyes(angryEye,true,true).Length == 2,"expression blink cache");
Check(CapriFaceExpressionPolicy.NeededEyes(offlineEye,true,true).Length == 1,"special eye cache");
Check(CapriFaceExpressionPolicy.BlinkDurationMs == 150 &&
    CapriFaceExpressionPolicy.MinBlinkIntervalMs == 2500 &&
    CapriFaceExpressionPolicy.MaxBlinkIntervalMs == 5500,"blink timing");
Console.WriteLine($"AIE-03C side placement + gaze + blink: {passed}/{passed} PASS");

Check(CapriFaceExpressionPolicy.TryParseLiveSpeech("5,1,0,0,1,240,5,1,1,chunk",
    out _,out _,out _,out _,out _,out _,out _,out _,out _,out string digitalMode) &&
    digitalMode == "chunk","speech payload");
foreach (string invalidSpeech in new[] {"5,1,0,0,1,240,5,1,1","5,1,0,0,1,240,5,1,1,other",
    "5,1,0,0,1,240,5,1,1,chunk,0","5,1,0,0,1,240,6,1,1,chunk"})
    Check(!CapriFaceExpressionPolicy.TryParseLiveSpeech(invalidSpeech,
        out _,out _,out _,out _,out _,out _,out _,out _,out _,out _),"invalid speech payload");
int digitalSmile = Array.IndexOf(CapriFaceExpressionPolicy.Mouths,"mouth_smile.png");
string[] digitalShapes = {"closed","half","open","round","wide"};
for (int df = 0; df < digitalShapes.Length; df++)
    Check(CapriFaceExpressionPolicy.Mouths[CapriFaceExpressionPolicy.ResolveMouth(digitalSmile,"chunk","speaking",df)] ==
        "mouth_" + digitalShapes[df] + ".png","playback frame maps to mouth shape");
foreach (string silentPhase in new[] {"idle","recording","confirming","processing"})
    Check(CapriFaceExpressionPolicy.ResolveMouth(digitalSmile,"chunk",silentPhase,4) == digitalSmile,"no speech animation outside playback");
Check(CapriFaceExpressionPolicy.ResolveMouth(digitalSmile,"off","speaking",4) == digitalSmile,"mouth off preserves selection");
Check(CapriFaceExpressionPolicy.Mouths[CapriFaceExpressionPolicy.ResolveMouth(digitalSmile,"chunk","speaking",-1)] ==
    "mouth_closed.png","between chunks closed");
Check(CapriFaceExpressionPolicy.Mouths[CapriFaceExpressionPolicy.ResolveMouth(digitalSmile,"continuous","speaking",4)] ==
    "mouth_wide.png","continuous frame");
Check(CapriFaceExpressionPolicy.NeededMouths(digitalSmile,"chunk").Length == 6,"bounded mouth cache");
Check(CapriFaceExpressionPolicy.NeededMouths(digitalSmile,"off").Length == 1,"static mouth cache");
Check(CapriFaceExpressionPolicy.NeededMouths(Array.IndexOf(CapriFaceExpressionPolicy.Mouths,"mouth_closed.png"),"chunk").Length == 5,"deduplicated cache");
foreach (string allowedPhase in new[] {"idle","recording","confirming","processing","speaking"})
    Check(CapriFaceExpressionPolicy.CanKeepLive(ready with {VoiceBusy=true},allowedPhase,false),"normal voice keeps face");
Check(!CapriFaceExpressionPolicy.CanKeepLive(ready,"unknown",false),"unknown phase denied");
Check(!CapriFaceExpressionPolicy.CanKeepLive(ready,"speaking",true),"other voice work blocks");
Check(!CapriFaceExpressionPolicy.CanKeepLive(ready with {GestureActive=true},"speaking",false),"gesture wins");
Check(!CapriFaceExpressionPolicy.CanKeepLive(ready with {DesktopTaskActive=true},"speaking",false),"desktop wins");
Check(!CapriFaceExpressionPolicy.CanKeepLive(ready with {Fullscreen=true},"speaking",false),"fullscreen wins");
Check(!CapriFaceExpressionPolicy.CanKeepLive(ready with {Transitioning=true},"speaking",false),"transition wins");
Check(!CapriFaceExpressionPolicy.CanKeepLive(ready with {Dragging=true},"speaking",false),"drag wins");
Check(!CapriFaceExpressionPolicy.CanKeepLive(ready with {FocusMode=true},"speaking",false),"focus wins");
Check(!CapriFaceExpressionPolicy.CanKeepLive(default,"speaking",false),"inactive owner denied");
Console.WriteLine($"AIE-03D mouth animation + voice guard: {passed}/{passed} PASS");

Check(!CapriFaceExpressionPolicy.TrackNow("occasional",99,100,200),"gaze waiting");
Check(CapriFaceExpressionPolicy.TrackNow("occasional",100,100,200),"gaze starts");
Check(!CapriFaceExpressionPolicy.TrackNow("occasional",200,100,200),"gaze ends");
Check(CapriFaceExpressionPolicy.TrackNow("continuous",0,100,200),"continuous tracking");
Check(!CapriFaceExpressionPolicy.TrackNow("off",150,100,200),"tracking off");
string presentationPayload="5,1,0,0,1,240,5,1,1,chunk,occasional,round,below,360,16,6,0";
Check(CapriFaceExpressionPolicy.TryParsePresentation(presentationPayload,out _,out var captionGaze,out var captionOpts) &&
    captionGaze=="occasional" && captionOpts.Width==360 && captionOpts.Style=="round","valid caption options");
foreach(string badPresentation in new[] {presentationPayload.Replace("occasional","always"),
    presentationPayload.Replace("round","invalid"),presentationPayload.Replace("below","side"),
    presentationPayload.Replace("360","641"),presentationPayload.Replace(",16,",",29,"),
    presentationPayload.Replace(",6,0",",41,0"),presentationPayload.Replace(",6,0",",6,201"),
    presentationPayload.Replace("occasional","off")})
    Check(!CapriFaceExpressionPolicy.TryParsePresentation(badPresentation,out _,out _,out _),"invalid presentation");
var captionState = new CapriFaceCaptionPolicy();
captionState.Note("a","Halo.");
Check(captionState.Text=="Halo.","first chunk");
captionState.Note("a","Halo. Apa kabar?");
Check(captionState.Text=="Apa kabar?","new chunk only");
captionState.Note("a","Halo.");
Check(captionState.Text=="Apa kabar?","ignore old chunk");
captionState.Note("b","Jawaban baru.");
Check(captionState.Text=="Jawaban baru.","new request");
captionState.Direct("Reaksi.");
Check(captionState.Text=="Reaksi.","direct playback");
captionState.Clear();
Check(captionState.Text=="","clear on stop");
Check(CapriFaceCaptionPolicy.Bounded(new string('a',400)).Length==320,"bounded subtitle");
var captionWork = new System.Drawing.Rectangle(0,0,1920,1080);
Check(CapriFaceCaptionPolicy.TryBounds(captionWork,new(100,200,240,216),captionOpts,82,default,default,out var captionBelow) &&
    captionBelow.Top==422 && captionBelow.Left==40,"below face");
Check(CapriFaceCaptionPolicy.TryBounds(captionWork,new(100,850,240,216),captionOpts,82,default,default,out var captionAbove) &&
    captionAbove.Bottom==844,"fallback above");
Check(CapriFaceCaptionPolicy.TryBounds(captionWork,new(100,200,240,216),captionOpts with {Position="above"},82,default,default,out var captionPreferred) &&
    captionPreferred.Bottom==194,"above preference");
Check(!CapriFaceCaptionPolicy.TryBounds(captionWork,new(100,200,240,216),captionOpts with {Style="off"},82,default,default,out _),"subtitle off");
Check(!CapriFaceCaptionPolicy.TryBounds(captionWork,new(100,200,240,216),captionOpts,82,captionWork,default,out _),"avoid covered area");
Console.WriteLine($"AIE-03D1 occasional gaze + caption policy: {passed}/{passed} PASS");

Check(CapriFacePreferences.TryParse(CapriFacePreferences.Default.Format(),out var faceDefault) &&
    faceDefault==CapriFacePreferences.Default,"face defaults valid");
Check(CapriFaceExpressionPolicy.TryParsePresentation(faceDefault.Payload,out _,out _,out var videoCaption) &&
    videoCaption.Style=="video" && videoCaption.Enabled,"video default enabled");
var faceCustom = new CapriFacePreferences(CapriFaceExpressionPolicy.Presets.Length,
    "0,9,-35,1,0,320,5,0,0,off,off,video,above,520,22,14,-65");
Check(CapriFacePreferences.TryParse(faceCustom.Format(),out var restoredFace) &&
    restoredFace==faceCustom,"all custom preferences roundtrip");
foreach (string badFacePref in new[] {"","-1|"+faceCustom.Payload,"99|"+faceCustom.Payload,
    "0|"+faceCustom.Payload,faceCustom.Format()+"|extra",new string('x',161),
    faceCustom.Format().Replace(",520,",",900,")})
    Check(!CapriFacePreferences.TryParse(badFacePref,out _),"invalid face preference rejected");
string facePrefRoot = System.IO.Path.Combine(System.IO.Path.GetTempPath(),"capri-face-smoke-"+Guid.NewGuid().ToString("N"));
try
{
    Check(CapriFacePreferences.Load(facePrefRoot)==CapriFacePreferences.Default,"missing defaults");
    Check(CapriFacePreferences.Save(facePrefRoot,faceCustom),"save face prefs");
    Check(CapriFacePreferences.Load(facePrefRoot)==faceCustom,"reopen face prefs");
    Check(!CapriFacePreferences.Save(facePrefRoot,new(0,faceCustom.Payload)) &&
        CapriFacePreferences.Load(facePrefRoot)==faceCustom,"invalid save preserves prior");
    Check(CapriFacePreferences.Save(facePrefRoot,CapriFacePreferences.Default) &&
        CapriFacePreferences.Load(facePrefRoot)==CapriFacePreferences.Default,"overwrite valid preference");
    System.IO.File.WriteAllText(CapriFacePreferences.PathFor(facePrefRoot),"broken");
    Check(CapriFacePreferences.Load(facePrefRoot)==CapriFacePreferences.Default,"corrupt defaults");
    System.IO.File.WriteAllText(CapriFacePreferences.PathFor(facePrefRoot),new string('x',200));
    Check(CapriFacePreferences.Load(facePrefRoot)==CapriFacePreferences.Default,"oversized defaults");
}
finally { if(System.IO.Directory.Exists(facePrefRoot)) System.IO.Directory.Delete(facePrefRoot,true); }
Check(CapriFacePreferences.Load(null)==CapriFacePreferences.Default &&
    !CapriFacePreferences.Save(null,faceCustom),"missing root safe");
Check(CapriFaceCaptionPolicy.VideoLines("Halo",10,s=>s.Length).SequenceEqual(new[]{"Halo"}),"short video line");
Check(CapriFaceCaptionPolicy.VideoLines("Halo  apa kabar",8,s=>s.Length).SequenceEqual(new[]{"Halo apa","kabar"}),"word wrapping");
Check(CapriFaceCaptionPolicy.VideoLines("abcdefghij",4,s=>s.Length).SequenceEqual(new[]{"abcd","efgh","ij"}),"long word wrap");
Check(CapriFaceCaptionPolicy.VideoLines("a b c d e f g h i j",3,s=>s.Length).Length==4 &&
    CapriFaceCaptionPolicy.VideoLines("a b c d e f g h i j",3,s=>s.Length)[^1].EndsWith("…"),"four line cap");
Check(CapriFaceCaptionPolicy.VideoLines("  ",10,s=>s.Length).Length==0,"empty video line");
Console.WriteLine($"AIE-03D2 video caption + face preferences: {passed}/{passed} PASS");

var extendedCaptionPayload=CapriFacePreferences.Default.Payload+",0,center,1";
Check(CapriFaceExpressionPolicy.TryParsePresentation(extendedCaptionPayload,out _,out _,out var extendedCaption) &&
    extendedCaption.AutoExpression && extendedCaption.Align=="center","extended settings valid");
Check(CapriFacePreferences.TryParse("0|"+extendedCaptionPayload,out _),"extended persistence");
foreach(string badExtended in new[]{extendedCaptionPayload.Replace(",0,center,1",",4001,center,1"),
    extendedCaptionPayload.Replace(",0,center,1",",0,justify,1"),extendedCaptionPayload.Replace(",0,center,1",",0,center,2")})
    Check(!CapriFaceExpressionPolicy.TryParsePresentation(badExtended,out _,out _,out _),"bad extended setting");
var editorWork = new System.Drawing.Rectangle(-1920,0,1920,1040);
var editorFace = new System.Drawing.Rectangle(-600,300,240,216);
foreach(string anchorName in new[]{"below","above","left","right","bottom-center","top-center","free"})
    Check(CapriFaceCaptionPolicy.TryBounds(editorWork,editorFace,extendedCaption with {Position=anchorName},60,
        default,default,out var editorBounds) && editorWork.Contains(editorBounds) &&
        !editorBounds.IntersectsWith(editorFace),"seven anchors");
Check(CapriFaceCaptionPolicy.TryBounds(editorWork,editorFace,extendedCaption with {Position="bottom-center"},60,
    default,default,out var bottomCaption) && bottomCaption.X==-1140 && bottomCaption.Bottom==1026,"bottom center");
var draggedCaption=new System.Drawing.Rectangle(-1750,750,360,60);
var dragOffset=CapriFaceCaptionPolicy.FreeOffset(editorWork,draggedCaption);
Check(CapriFaceCaptionPolicy.TryBounds(editorWork,editorFace,extendedCaption with {Position="free",
    OffsetX=dragOffset.X,OffsetY=dragOffset.Y},60,default,default,out var freeCaption) &&
    freeCaption==draggedCaption,"drag offset roundtrip");
Check(CapriFaceCaptionPolicy.LineX(360,100,"left")==1,"left alignment");
Check(CapriFaceCaptionPolicy.LineX(360,100,"center")==130,"center alignment");
Check(CapriFaceCaptionPolicy.LineX(360,100,"right")==259,"right alignment");
foreach(var activityCase in new[]{("recording","eyes_target.png","mouth_closed.png"),
    ("confirming","eyes_suspicious.png","mouth_half.png"),("processing","eyes_loading.png","mouth_half.png")})
{
    var activityPair=CapriFaceExpressionPolicy.ActivityFace(5,9,activityCase.Item1,true);
    Check(CapriFaceExpressionPolicy.Eyes[activityPair.Eye]==activityCase.Item2 &&
        CapriFaceExpressionPolicy.Mouths[activityPair.Mouth]==activityCase.Item3,"activity expression");
    Check(CapriFaceExpressionPolicy.ActivityEyes(5,9,true,true,true).Contains(activityPair.Eye) &&
        CapriFaceExpressionPolicy.ActivityMouths(5,9,"off",true).Contains(activityPair.Mouth),"activity layers cached");
}
Check(CapriFaceExpressionPolicy.ActivityFace(5,9,"processing",false)==(5,9),"manual expression");
Check(CapriFaceExpressionPolicy.ActivityFace(5,9,"idle",true)==(5,9),"idle recovery");
Check(CapriFaceExpressionPolicy.ActivityFace(5,9,"speaking",true)==(5,9),"speaking preserves baseline");
Check(CapriFaceExpressionPolicy.ActivityEyes(5,9,true,true,true).Length==13,"bounded activity eyes");
Console.WriteLine($"AIE-03E1 subtitle editor + activity expressions: {passed}/{passed} PASS");

foreach(var faceCueCase in new (bool On,string Phase,long Age,string Hint,bool Own,bool Happy,string Expected)[] {
    (false,"idle",0,"reject",false,true,"base"),
    (true,"recording",0,"reject",true,true,"recording"),
    (true,"confirming",0,"warning",true,true,"confirming"),
    (true,"processing",2999,"",false,false,"processing"),
    (true,"processing",3000,"",false,false,"thinking-long"),
    (true,"processing",5000,"reject",false,true,"thinking-long"),
    (true,"speaking",0,"reject",false,true,"base"),
    (true,"speaking",0,"reject",true,false,"pat-reject"),
    (true,"processing",0,"warning",true,false,"pat-warning"),
    (true,"idle",0,"warning",false,true,"pat-warning"),
    (true,"idle",0,"reject",false,true,"pat-reject"),
    (true,"idle",0,"",false,true,"pat-happy"),
    (true,"idle",0,"",false,false,"base"),
    (true,"unknown",0,"reject",true,true,"base")
})
    Check(CapriFaceExpressionPolicy.PresentationCue(faceCueCase.On,faceCueCase.Phase,
        faceCueCase.Age,faceCueCase.Hint,faceCueCase.Own,faceCueCase.Happy)==faceCueCase.Expected,"face cue priority");
foreach(var presentationCase in new[]{
    ("pat-happy","eyes_happy.png","mouth_smile.png"),
    ("pat-warning","eyes_warning.png","mouth_frown.png"),
    ("pat-reject","eyes_angry.png","mouth_frown.png"),
    ("thinking-long","eyes_squint.png","mouth_half.png")})
{
    var presentationPair=CapriFaceExpressionPolicy.PresentationFace(5,1,presentationCase.Item1);
    Check(CapriFaceExpressionPolicy.Eyes[presentationPair.Eye]==presentationCase.Item2 &&
        CapriFaceExpressionPolicy.Mouths[presentationPair.Mouth]==presentationCase.Item3,"reaction sprites");
    Check(CapriFaceExpressionPolicy.PresentationEyes(5,1,true,true,true).Contains(presentationPair.Eye) &&
        CapriFaceExpressionPolicy.PresentationMouths(5,1,"off",true).Contains(presentationPair.Mouth),"reaction cached with mouth off");
}
Check(CapriFaceExpressionPolicy.PresentationFace(9,9,"base")== (9,9),"base restoration");
Check(CapriFaceExpressionPolicy.PresentationEyes(5,1,true,true,true).Length==17,"bounded eyes");
Check(CapriFaceExpressionPolicy.PresentationMouths(5,0,"chunk",true).Length==8,"bounded mouths");
Check(CapriFaceExpressionPolicy.PresentationEyes(5,1,true,true,false).SequenceEqual(
    CapriFaceExpressionPolicy.ActivityEyes(5,1,true,true,false)),"manual cache unchanged");
Check(CapriFaceExpressionPolicy.PresentationMouths(5,1,"off",false).Length==1,"manual static mouth");
Check(!CapriFaceExpressionPolicy.HappyPatActive(99,1000),"happy not yet started");
Check(CapriFaceExpressionPolicy.HappyPatActive(100,1000),"happy starts");
Check(CapriFaceExpressionPolicy.HappyPatActive(999,1000),"happy holds");
Check(!CapriFaceExpressionPolicy.HappyPatActive(1000,1000),"happy expires");
Check(!CapriFaceExpressionPolicy.HappyPatActive(0,-1),"happy cancelled");
Console.WriteLine($"AIE-03E2 reaction priority + expression recovery: {passed}/{passed} PASS");

var patCaptionLease = new CapriPatCaptionLease();
string captionPatId="pat-"+new string('a',32);
string otherPatId="pat-"+new string('b',32);
patCaptionLease.Request(captionPatId,"Sudah cukup!",100);
Check(patCaptionLease.VisibleText(110,"speaking")=="","no caption before ACK");
Check(!patCaptionLease.Ack(otherPatId,"speaking",120),"mismatched ACK ignored");
Check(patCaptionLease.Ack(captionPatId,"started",130) && patCaptionLease.Owned(130),"start ACK ownership");
Check(patCaptionLease.VisibleText(140,"speaking")=="","started is not playback");
Check(patCaptionLease.Ack(captionPatId,"speaking",150),"speaking ACK");
Check(patCaptionLease.VisibleText(150,"processing")=="","wait for speaking phase");
Check(patCaptionLease.VisibleText(160,"speaking")=="Sudah cukup!","confirmed reaction caption");
Check(patCaptionLease.Ack(captionPatId,"speaking",500),"duplicate ACK");
Check(patCaptionLease.VisibleText(12150,"speaking")=="","duplicate does not extend lease");
patCaptionLease.Request(captionPatId,"Hei!",20000);
Check(patCaptionLease.Ack(captionPatId,"speaking",20001),"speaking ACK can arrive without started");
Check(patCaptionLease.Ack(captionPatId,"done",20002) &&
    patCaptionLease.VisibleText(20003,"speaking")=="","done clears caption immediately");
Check(!patCaptionLease.Ack(captionPatId,"speaking",20004),"late ACK cannot revive");
patCaptionLease.Request(otherPatId,"Nanti lagi!",30000);
Check(patCaptionLease.Ack(otherPatId,"speaking",30001) &&
    patCaptionLease.Ack(otherPatId,"cancelled",30002) && !patCaptionLease.Owned(30003),"cancel clears");
patCaptionLease.Request(captionPatId,"Hei!",40000);
Check(!patCaptionLease.Ack(captionPatId,"speaking",60000),"pending lease expires");
patCaptionLease.Request(captionPatId,"Hei!",70000);
patCaptionLease.Clear();
Check(!patCaptionLease.Ack(captionPatId,"started",70001),"stop clears pending");
var recoveryDrag=ready with {Dragging=true};
Check(!CapriFaceExpressionPolicy.KeepOwnedPat(recoveryDrag,110,100,false,false).Dragging,"brief recovery tap");
Check(CapriFaceExpressionPolicy.KeepOwnedPat(recoveryDrag,110,100,true,false).Dragging,"real drag stays blocked");
Check(CapriFaceExpressionPolicy.KeepOwnedPat(recoveryDrag,451,100,false,false).Dragging,"long hold stays blocked");
Check(CapriFaceExpressionPolicy.KeepOwnedPat(recoveryDrag,110,-1,false,false).Dragging,"unverified tap stays blocked");
var recoveryTransition=ready with {Transitioning=true};
Check(!CapriFaceExpressionPolicy.KeepOwnedPat(recoveryTransition,100,-1,false,true).Transitioning,"owned escape allowed");
Check(CapriFaceExpressionPolicy.KeepOwnedPat(recoveryTransition,100,-1,false,false).Transitioning,"unrelated transition denied");
Check(CapriFaceExpressionPolicy.LiveGuardReason(ready,"speaking",false)=="","normal speech remains");
Check(CapriFaceExpressionPolicy.LiveGuardReason(default,"idle",false)=="inactive","inactive reason");
Check(CapriFaceExpressionPolicy.LiveGuardReason(ready with {GestureActive=true},"idle",false)=="gesture","gesture reason");
Check(CapriFaceExpressionPolicy.LiveGuardReason(ready with {DesktopTaskActive=true},"idle",false)=="desktop-task","desktop reason");
Check(CapriFaceExpressionPolicy.LiveGuardReason(ready with {Fullscreen=true},"idle",false)=="fullscreen","fullscreen reason");
Check(CapriFaceExpressionPolicy.LiveGuardReason(ready with {FocusMode=true},"idle",false)=="focus-mode","focus reason");
Check(CapriFaceExpressionPolicy.LiveGuardReason(recoveryDrag,"idle",false)=="drag","drag reason");
Check(CapriFaceExpressionPolicy.LiveGuardReason(recoveryTransition,"idle",false)=="transition","transition reason");
Check(CapriFaceExpressionPolicy.LiveGuardReason(ready,"speaking",true)=="voice-work","other voice reason");
Check(CapriFaceExpressionPolicy.LiveGuardReason(ready,"unknown",false)=="voice-work","unknown voice reason");
Console.WriteLine($"AIE-03E3 headpat caption + lifecycle guard: {passed}/{passed} PASS");

var bodyCalibrationCases=new[]{("idle",116,384),("perch",196,384),("laydown",372,250)};
for(int bp=0;bp<3;bp++)
{
    var bc=bodyCalibrationCases[bp];
    foreach(bool bm in new[]{false,true})
        foreach(int bf in new[]{0,30,59})
            Check(CapriBodyCalibrationPolicy.TryClip(bp,bm,bf,out var bcName,out var bcSize) &&
                bcName==bc.Item1+(bm?"_flipped":"") && bcSize==new System.Drawing.Size(bc.Item2,bc.Item3),"native calibration clip");
    var bcCell=new System.Drawing.Size(bc.Item2,bc.Item3);
    var bcDraft=CapriBodyCalibrationPolicy.Draft(bcCell);
    Check(CapriBodyCalibrationPolicy.ValidPlacement(bcCell,bcDraft.Eyes,bcDraft.Mouth,100),"draft in frame");
    Check(CapriBodyCalibrationPolicy.Mirror(bcCell,CapriBodyCalibrationPolicy.Mirror(bcCell,bcDraft.Eyes))==bcDraft.Eyes,"mirror roundtrip");
}
Check(!CapriBodyCalibrationPolicy.TryClip(3,false,0,out _,out _),"unsupported pose");
Check(!CapriBodyCalibrationPolicy.TryClip(0,false,-1,out _,out _),"negative frame");
Check(!CapriBodyCalibrationPolicy.TryClip(0,false,60,out _,out _),"frame overflow");
var bodyCalCell=new System.Drawing.Size(116,384);
var bodyCalRect=new System.Drawing.Rectangle(10,20,30,10);
Check(CapriBodyCalibrationPolicy.Mirror(bodyCalCell,bodyCalRect)==new System.Drawing.Rectangle(76,20,30,10),"mirror anchor");
Check(!CapriBodyCalibrationPolicy.ValidLayer(bodyCalCell,new(-1,0,20,20)),"negative anchor");
Check(!CapriBodyCalibrationPolicy.ValidLayer(bodyCalCell,new(110,0,20,20)),"outside right");
Check(!CapriBodyCalibrationPolicy.ValidLayer(bodyCalCell,new(0,380,20,20)),"outside bottom");
Check(!CapriBodyCalibrationPolicy.ValidLayer(bodyCalCell,new(0,0,0,20)),"zero width");
Check(!CapriBodyCalibrationPolicy.ValidLayer(bodyCalCell,new(int.MaxValue,0,20,20)),"overflow safe");
Check(CapriBodyCalibrationPolicy.ValidPlacement(bodyCalCell,bodyCalRect,bodyCalRect,0),"opacity zero");
Check(!CapriBodyCalibrationPolicy.ValidPlacement(bodyCalCell,bodyCalRect,bodyCalRect,101),"opacity overflow");
Check(!CapriBodyCalibrationPolicy.ValidPlacement(bodyCalCell,bodyCalRect,bodyCalRect,-1),"negative opacity");
Console.WriteLine($"AIE-03F body calibration geometry: {passed}/{passed} PASS");

foreach(bool returnToBody in new[]{false,true})
{
    for(int modeTime=0;modeTime<=600;modeTime+=25)
    {
        var modeSample=CapriAvatarModePolicy.Sample(modeTime,returnToBody);
        Check(modeSample.BodyAlpha>=0 && modeSample.BodyAlpha<=1 &&
            !(modeSample.BodyAlpha>0 && modeSample.FaceAlpha>0),"exclusive transition frame");
    }
}
Check(CapriAvatarModePolicy.Sample(0,false)==new CapriModeFrame(1,0,false,false),"entry body start");
Check(CapriAvatarModePolicy.Sample(300,false)==new CapriModeFrame(0,0,true,false),"entry midpoint");
Check(CapriAvatarModePolicy.Sample(600,false)==new CapriModeFrame(0,255,true,true),"entry face complete");
Check(CapriAvatarModePolicy.Sample(0,true)==new CapriModeFrame(0,255,true,false),"return face start");
Check(CapriAvatarModePolicy.Sample(300,true)==new CapriModeFrame(0,0,false,false),"return midpoint");
Check(CapriAvatarModePolicy.Sample(600,true)==new CapriModeFrame(1,0,false,true),"return body complete");
Check(CapriAvatarModePolicy.Sample(-100,false)==CapriAvatarModePolicy.Sample(0,false),"negative elapsed");
Check(CapriAvatarModePolicy.Sample(long.MaxValue,false)==CapriAvatarModePolicy.Sample(600,false),"unbounded face duration");
Check(CapriAvatarModePolicy.CanStart(ready,false,1,false),"idle body can switch");
Check(!CapriAvatarModePolicy.CanStart(ready,true,1,false),"occluded body denied");
Check(!CapriAvatarModePolicy.CanStart(ready,false,.5,false),"body fade conflict");
Check(!CapriAvatarModePolicy.CanStart(ready with {Falling=true},false,1,false),"falling denied");
Check(!CapriAvatarModePolicy.CanStart(ready with {VoiceBusy=true},false,1,false),"voice busy denied");
Check(!CapriAvatarModePolicy.CanStart(ready with {GestureActive=true},false,1,false),"gesture denied");
Check(CapriAvatarModePolicy.CanStart(ready,false,0,true),"active face update");
Console.WriteLine($"AIE-04A1 exclusive avatar mode transition: {passed}/{passed} PASS");

Check(CapriAvatarModePolicy.CanRefresh(600,false,255,true),"settled face refresh");
Check(CapriAvatarModePolicy.CanRefresh(long.MaxValue,false,255,true),"persistent face refresh");
Check(!CapriAvatarModePolicy.CanRefresh(599,false,255,true),"entry not finished");
Check(!CapriAvatarModePolicy.CanRefresh(600,true,255,true),"return rejects refresh");
Check(!CapriAvatarModePolicy.CanRefresh(600,false,254,true),"partial alpha rejects refresh");
Check(!CapriAvatarModePolicy.CanRefresh(600,false,0,true),"transparent face rejects refresh");
Check(!CapriAvatarModePolicy.CanRefresh(600,false,255,false),"hidden face rejects refresh");
Check(!CapriAvatarModePolicy.CanRefresh(-1,false,255,true),"negative elapsed rejects refresh");
Console.WriteLine($"AIE-04A2 settled face refresh: {passed}/{passed} PASS");

var transformPayload=extendedCaptionPayload+",pixel,450,2";
Check(CapriFaceExpressionPolicy.TryParsePresentation(transformPayload,out _,out _,out _),"effect payload valid");
Check(CapriFacePreferences.TryParse("0|"+transformPayload,out _),"effect preferences valid");
Check(CapriAvatarModePolicy.TryOptions(transformPayload.Split(','),out var transformOpts) &&
    transformOpts==new CapriTransformOptions("pixel",450,2),"effect options parsed");
Check(CapriAvatarModePolicy.TryOptions(extendedCaptionPayload.Split(','),out var legacyTransform) &&
    legacyTransform==CapriTransformOptions.Default,"legacy fade default");
foreach(string invalidTransform in new[]{"unknown,450,2","pixel,0,2","pixel,450,0","pixel,450,4","pixel,301,2"})
    Check(!CapriFaceExpressionPolicy.TryParsePresentation(extendedCaptionPayload+","+invalidTransform,out _,out _,out _),"invalid transform rejected");
foreach(int phaseMs in new[]{300,450,600})
    foreach(bool returningMode in new[]{false,true})
    {
        for(int step=0;step<=12;step++)
        {
            var sample=CapriAvatarModePolicy.Sample(phaseMs*step/6,returningMode,phaseMs);
            Check(!(sample.BodyAlpha>0 && sample.FaceAlpha>0),"custom duration exclusive");
        }
        Check(CapriAvatarModePolicy.Sample(phaseMs*2,returningMode,phaseMs).Finished,"custom duration finishes");
    }
Check(!CapriAvatarModePolicy.CanRefresh(600,false,255,true,450),"custom duration refresh guard");
Check(CapriAvatarModePolicy.CanRefresh(900,false,255,true,450),"custom duration settled");
foreach(string effect in new[]{"scanline","glitch","pixel"})
    for(int level=1;level<=3;level++)
    {
        var grid=CapriAvatarModePolicy.MaskGrid(effect,level);
        int count=grid.Columns*grid.Rows;
        Check(count>0 && count<=120,"bounded mask");
        Check(Enumerable.Range(0,count).All(i=>!CapriAvatarModePolicy.TileVisible(effect,i,count,0)),"empty reveal");
        Check(Enumerable.Range(0,count).All(i=>CapriAvatarModePolicy.TileVisible(effect,i,count,255)),"complete reveal");
        Check(Enumerable.Range(0,count).Count(i=>CapriAvatarModePolicy.TileVisible(effect,i,count,128))==128*count/255,"stable rank permutation");
        Check(Enumerable.Range(0,count).All(i=>!CapriAvatarModePolicy.TileVisible(effect,i,count,64) ||
            CapriAvatarModePolicy.TileVisible(effect,i,count,192)),"monotone reveal");
    }
Check(CapriAvatarModePolicy.ResolveEffect("random",0)=="scanline","random scanline");
Check(CapriAvatarModePolicy.ResolveEffect("random",1)=="glitch","random glitch");
Check(CapriAvatarModePolicy.ResolveEffect("random",2)=="pixel","random pixel");
Console.WriteLine($"AIE-04A2B transformation effects: {passed}/{passed} PASS");

foreach(int bodyPhase in new[]{300,450,600})
{
    Check(CapriAvatarModePolicy.BodyTransitionFrame(0,bodyPhase,false)==0,"leave first");
    Check(CapriAvatarModePolicy.BodyTransitionFrame(bodyPhase-1,bodyPhase,false)==11,"leave last");
    Check(CapriAvatarModePolicy.BodyTransitionFrame(bodyPhase,bodyPhase,true)==0,"arrive first");
    Check(CapriAvatarModePolicy.BodyTransitionFrame(2*bodyPhase-1,bodyPhase,true)==13,"arrive last");
}
Check(CapriAvatarModePolicy.BodyTransitionClip(false,"idle",_=>true)=="leave","native leave");
Check(CapriAvatarModePolicy.BodyTransitionClip(false,"perch",_=>true)=="perch_leave","perch leave");
Check(CapriAvatarModePolicy.BodyTransitionClip(false,"laydown",_=>true)=="laydown_leave","laydown leave");
Check(CapriAvatarModePolicy.BodyTransitionClip(true,"idle",_=>true)=="arrive","native arrive");
Check(CapriAvatarModePolicy.BodyTransitionClip(false,"perch",_=>false)=="","missing art fallback");
Check(CapriAvatarModePolicy.BodyTransitionClip(true,"idle",_=>false)=="","missing arrival fallback");
foreach(string travelKind in new[]{"electric","glitch","electric-glitch","capri-glitch","capri-ribbons"})
    Check(CapriAvatarModePolicy.TravelStyle(travelKind),"travel style");
foreach(string travelKind in new[]{"off","fade","unknown"})
    Check(!CapriAvatarModePolicy.TravelStyle(travelKind),"no travel style");
Console.WriteLine($"AIE-04A2C native recall transformation: {passed}/{passed} PASS");

foreach(int chance in new[]{0,25,50,75,100})
{
    Check(Enumerable.Range(0,100).Count(roll=>CapriAvatarModePolicy.ChoosePerch(chance,roll,true))==chance,"exact perch chance");
    Check(!CapriAvatarModePolicy.ChoosePerch(chance,0,false),"unsafe seat rejected");
}
Check(!CapriAvatarModePolicy.ChoosePerch(101,0,true),"chance overflow");
Check(!CapriAvatarModePolicy.ChoosePerch(50,-1,true),"roll invalid");
Check(!CapriAvatarModePolicy.ChoosePerch(50,100,true),"roll upper bound");
Check(CapriAvatarModePolicy.BodyTransitionClip(true,"perch",_=>true)=="perch_arrive","native perch arrival");
Check(CapriAvatarModePolicy.BodyTransitionClip(true,"perch",clip=>clip=="arrive")=="","no standing arrival for perch");
Check(CapriAvatarModePolicy.TryOptions((transformPayload+",75").Split(','),out var perchOpts) && perchOpts.PerchChance==75,"saved perch chance");
Check(CapriFacePreferences.TryParse("0|"+transformPayload+",75",out _),"perch settings persistence");
Check(CapriAvatarModePolicy.TryOptions(transformPayload.Split(','),out var oldPerchOpts) && oldPerchOpts.PerchChance==50,"legacy chance default");
Check(!CapriFaceExpressionPolicy.TryParsePresentation(transformPayload+",101",out _,out _,out _),"chance invalid payload");
Check(!CapriFaceExpressionPolicy.TryParsePresentation(transformPayload+",-1",out _,out _,out _),"negative chance invalid payload");
Console.WriteLine($"AIE-04A2D random body landing: {passed}/{passed} PASS");

var possessionWindow=new System.Drawing.Rectangle(100,100,800,600);
var possessionWork=new System.Drawing.Rectangle(0,0,1920,1040);
var possessionSize=new System.Drawing.Size(240,216);
Check(CapriPossessionPolicy.TryBounds(possessionWindow,possessionWork,possessionSize,System.Drawing.Rectangle.Empty,out var possBounds) &&
    possBounds==new System.Drawing.Rectangle(644,116,240,216),"possession right anchor");
Check(CapriPossessionPolicy.TryBounds(possessionWindow,possessionWork,possessionSize,possBounds,out var possLeft) &&
    possLeft==new System.Drawing.Rectangle(116,116,240,216),"possession dock fallback");
Check(!CapriPossessionPolicy.TryBounds(possessionWindow,possessionWork,possessionSize,possessionWindow,out _),"possession dock conflict");
Check(!CapriPossessionPolicy.TryBounds(new(100,100,250,230),possessionWork,possessionSize,System.Drawing.Rectangle.Empty,out _),"possession small target");
Check(CapriPossessionPolicy.TryBounds(new(1800,100,500,600),new(0,0,2400,1040),possessionSize,System.Drawing.Rectangle.Empty,out var possMoved) &&
    possMoved.X==2044,"possession moved target");
Check(CapriPossessionPolicy.TryBounds(new(-800,100,600,500),new(-1920,0,1920,1040),possessionSize,System.Drawing.Rectangle.Empty,out var possNegative) &&
    possNegative.X==-456,"negative monitor");
Check(!CapriPossessionPolicy.TryBounds(new(1900,100,500,600),possessionWork,possessionSize,System.Drawing.Rectangle.Empty,out _),"offscreen target");
Check(!CapriPossessionPolicy.TryBounds(possessionWindow,possessionWork,new(481,200),System.Drawing.Rectangle.Empty,out _),"bounded face size");
Check(!CapriPossessionPolicy.TryBounds(possessionWindow,possessionWork,new(0,200),System.Drawing.Rectangle.Empty,out _),"invalid face size");
Check(CapriPossessionPolicy.SameTarget(10,20,10,20),"target identity");
Check(!CapriPossessionPolicy.SameTarget(10,20,11,20),"different process");
Check(!CapriPossessionPolicy.SameTarget(10,20,10,21),"different thread");
Check(!CapriPossessionPolicy.SameTarget(0,0,0,0),"unknown identity");
Check(CapriPossessionPolicy.MayDisplay(true,false),"foreground visible");
Check(CapriPossessionPolicy.MayDisplay(false,false),"background visible when uncovered");
Check(!CapriPossessionPolicy.MayDisplay(true,true),"occlusion hidden");
Check(!CapriPossessionPolicy.MayDisplay(false,true),"background occluded hidden");
Console.WriteLine($"AIE-04B1 possession foundation: {passed}/{passed} PASS");

var clipSize=new System.Drawing.Size(240,216);
var wholeFace=new System.Drawing.Rectangle(System.Drawing.Point.Empty,clipSize);
int FragmentArea(System.Drawing.Rectangle[] rs)=>rs.Sum(r=>r.Width*r.Height);
Check(CapriPossessionPolicy.VisibleFragments(clipSize,Array.Empty<System.Drawing.Rectangle>()).SequenceEqual(new[]{wholeFace}),"uncovered face");
Check(CapriPossessionPolicy.VisibleFragments(clipSize,new[]{new System.Drawing.Rectangle(300,10,20,20)}).SequenceEqual(new[]{wholeFace}),"nonoverlapping foreground");
Check(CapriPossessionPolicy.VisibleFragments(clipSize,new[]{wholeFace}).Length==0,"full cover");
Check(FragmentArea(CapriPossessionPolicy.VisibleFragments(clipSize,new[]{new System.Drawing.Rectangle(0,0,120,216)}))==120*216,"half cover");
Check(FragmentArea(CapriPossessionPolicy.VisibleFragments(clipSize,new[]{new System.Drawing.Rectangle(20,20,40,40)}))==240*216-1600,"interior cover");
Check(FragmentArea(CapriPossessionPolicy.VisibleFragments(clipSize,new[]{new System.Drawing.Rectangle(0,0,100,216),new System.Drawing.Rectangle(50,0,100,216)}))==90*216,"overlapping cover union");
Check(CapriPossessionPolicy.VisibleFragments(clipSize,new[]{new System.Drawing.Rectangle(0,0,120,216),new System.Drawing.Rectangle(120,0,120,216)}).Length==0,"combined full cover");
Check(FragmentArea(CapriPossessionPolicy.VisibleFragments(clipSize,new[]{new System.Drawing.Rectangle(-10,-10,20,20)}))==240*216-100,"partial outside cover");
Check(CapriPossessionPolicy.VisibleFragments(new(0,216),Array.Empty<System.Drawing.Rectangle>()).Length==0,"invalid clip size");
Check(CapriPossessionPolicy.VisibleFragments(clipSize,Enumerable.Repeat(wholeFace,257).ToArray()).Length==0,"bounded cover count");
Check(CapriPossessionPolicy.TryBounds(new(0,0,1920,1080),possessionWork,clipSize,System.Drawing.Rectangle.Empty,out var fullscreenAnchor) &&
    possessionWork.Contains(fullscreenAnchor),"fullscreen geometry anchor");
Check(CapriPossessionPolicy.TryBounds(possessionWork,possessionWork,clipSize,System.Drawing.Rectangle.Empty,out var maximizedAnchor) &&
    possessionWork.Contains(maximizedAnchor),"maximized geometry anchor");
Console.WriteLine($"AIE-04B2 persistent possession: {passed}/{passed} PASS");

foreach(int possessionPhaseMs in new[]{300,450,600})
{
    var revealStart=CapriPossessionPolicy.EffectFrame(0,possessionPhaseMs,false);
    var revealEnd=CapriPossessionPolicy.EffectFrame(possessionPhaseMs,possessionPhaseMs,false);
    var exitStart=CapriPossessionPolicy.EffectFrame(0,possessionPhaseMs,true);
    var exitEnd=CapriPossessionPolicy.EffectFrame(possessionPhaseMs,possessionPhaseMs,true);
    Check(revealStart.Alpha==0 && !revealStart.Finished,"possession reveal starts transparent");
    Check(revealEnd.Alpha==255 && revealEnd.Finished,"possession reveal ends opaque");
    Check(exitStart.Alpha==255 && !exitStart.Finished,"possession exit starts opaque");
    Check(exitEnd.Alpha==0 && exitEnd.Finished,"possession exit ends transparent");
    Check(CapriPossessionPolicy.EffectFrame(-1,possessionPhaseMs,false).Alpha==0,"negative time clamped");
    Check(CapriPossessionPolicy.EffectFrame(possessionPhaseMs*3,possessionPhaseMs,false).Alpha==255,"late tick completes");
    Check(Enumerable.Range(0,10).All(k=>CapriPossessionPolicy.EffectFrame(k*possessionPhaseMs/10,possessionPhaseMs,false).Alpha <=
        CapriPossessionPolicy.EffectFrame((k+1)*possessionPhaseMs/10,possessionPhaseMs,false).Alpha),"reveal monotonic");
    Check(Enumerable.Range(0,10).All(k=>CapriPossessionPolicy.EffectFrame(k*possessionPhaseMs/10,possessionPhaseMs,true).Alpha >=
        CapriPossessionPolicy.EffectFrame((k+1)*possessionPhaseMs/10,possessionPhaseMs,true).Alpha),"exit monotonic");
}
Check(CapriPossessionPolicy.EffectFrame(300,0,false)==((byte)255,true),"invalid duration defaults safely");
Check(CapriPossessionPolicy.EffectFrame(150,300,true).Alpha==128,"exit midpoint");
Console.WriteLine($"AIE-04B3 possession materialization: {passed}/{passed} PASS");

var fxFrom=new System.Drawing.Rectangle(100,100,160,90);
var fxTo=new System.Drawing.Rectangle(450,300,160,90);
Check(CapriPossessionPolicy.Center(fxFrom)==new System.Drawing.Point(180,145),"source center");
Check(CapriPossessionPolicy.Center(fxTo)==new System.Drawing.Point(530,345),"destination center");
Check(CapriPossessionPolicy.CanTravel(true,true,true,fxFrom,fxTo),"entry travel");
Check(CapriPossessionPolicy.CanTravel(true,true,true,fxTo,fxFrom),"reverse travel");
Check(!CapriPossessionPolicy.CanTravel(false,true,true,fxFrom,fxTo),"hidden source skip");
Check(!CapriPossessionPolicy.CanTravel(true,false,true,fxFrom,fxTo),"covered destination skip");
Check(!CapriPossessionPolicy.CanTravel(true,true,false,fxFrom,fxTo),"unsafe foreground skip");
Check(!CapriPossessionPolicy.CanTravel(true,true,true,fxFrom,fxFrom),"same anchor skip");
Check(!CapriPossessionPolicy.CanTravel(true,true,true,System.Drawing.Rectangle.Empty,fxTo),"invalid source skip");
Check(!CapriPossessionPolicy.CanTravel(true,true,true,fxFrom,System.Drawing.Rectangle.Empty),"invalid target skip");
Check(CapriPossessionPolicy.FullyExposed(fxTo.Size,new[]{new System.Drawing.Rectangle(System.Drawing.Point.Empty,fxTo.Size)}),"full clip permits path");
Check(!CapriPossessionPolicy.FullyExposed(fxTo.Size,null),"unverified clip rejects path");
Check(!CapriPossessionPolicy.FullyExposed(fxTo.Size,Array.Empty<System.Drawing.Rectangle>()),"hidden clip rejects path");
Check(!CapriPossessionPolicy.FullyExposed(fxTo.Size,new[]{new System.Drawing.Rectangle(0,0,80,90)}),"partial clip rejects path");
foreach(int pathPhaseMs in new[]{300,450,600})
{
    Check(CapriPossessionPolicy.TravelProgress(-10,pathPhaseMs)==0f,"path before start");
    Check(CapriPossessionPolicy.TravelProgress(pathPhaseMs/2,pathPhaseMs)==.5f,"path midpoint");
    Check(CapriPossessionPolicy.TravelProgress(pathPhaseMs,pathPhaseMs)==1f,"path complete");
    Check(CapriPossessionPolicy.TravelProgress(pathPhaseMs*3,pathPhaseMs)==1f,"path clamps late tick");
}
Check(CapriPossessionPolicy.TravelProgress(150,0)==.5f,"path invalid duration fallback");
Console.WriteLine($"AIE-04B3A directed possession teleport: {passed}/{passed} PASS");

foreach(int syncPhase in new[]{300,450,600})
{
    Check(CapriPossessionPolicy.SynchronizedProgress(0,syncPhase,true)==0f,"gather begins with source");
    Check(CapriPossessionPolicy.SynchronizedProgress(syncPhase/2,syncPhase,true)>.1f,"gather during dissolve");
    Check(CapriPossessionPolicy.SynchronizedProgress(syncPhase,syncPhase,true)==
        CapriPossessionPolicy.SynchronizedProgress(0,syncPhase,false),"continuous handoff");
    Check(CapriPossessionPolicy.SynchronizedProgress(syncPhase,syncPhase,false)==1f,"path reaches destination");
    Check(CapriPossessionPolicy.SynchronizedReveal(0,syncPhase)==0,"destination waits");
    Check(CapriPossessionPolicy.SynchronizedReveal(syncPhase/2,syncPhase)==0,"travel before reveal");
    Check(CapriPossessionPolicy.SynchronizedReveal(syncPhase*3/4,syncPhase)>0,"reveal overlaps reform");
    Check(CapriPossessionPolicy.SynchronizedReveal(syncPhase,syncPhase)==255,"full reveal");
}
Check(CapriPossessionPolicy.ManualTravelSource(fxFrom.Size,Array.Empty<System.Drawing.Rectangle>()),"manual source not vetoed by own settings");
Check(CapriPossessionPolicy.ManualTravelSource(fxFrom.Size,new[]{new System.Drawing.Rectangle(0,0,80,90)}),"partially exposed manual source");
Check(!CapriPossessionPolicy.ManualTravelSource(fxFrom.Size,new[]{new System.Drawing.Rectangle(System.Drawing.Point.Empty,fxFrom.Size)}),"externally covered manual source skip");
Console.WriteLine($"AIE-04B3B synchronized possession teleport: {passed}/{passed} PASS");

Check(!CapriPossessionPolicy.ReleaseReady(-1,1000),"no deferred release");
Check(!CapriPossessionPolicy.ReleaseReady(1000,999),"settle waits");
Check(CapriPossessionPolicy.ReleaseReady(1000,1000),"settle deadline");
Check(CapriPossessionPolicy.ReleaseReady(1000,1050),"settle late tick");
Check(CapriPossessionPolicy.TravelEligibility(false,"capri-ribbons",true,true,true,fxFrom,fxTo,true)=="","manual reverse route");
Check(CapriPossessionPolicy.TravelEligibility(false,"capri-ribbons",true,true,true,fxFrom,fxFrom,true)=="","local ribbons exit");
Check(CapriPossessionPolicy.TravelEligibility(false,"capri-ribbons",true,true,true,fxFrom,fxFrom,false)=="same-anchor","entry same anchor unchanged");
Check(CapriPossessionPolicy.TravelEligibility(false,"electric",true,true,true,fxFrom,fxFrom,true)=="same-anchor","electric requires displacement");
Check(CapriPossessionPolicy.TravelEligibility(true,"capri-ribbons",true,true,true,fxFrom,fxTo,true)=="static-motion","static motion skip");
Check(CapriPossessionPolicy.TravelEligibility(false,"off",true,true,true,fxFrom,fxTo,true)=="style-off","off skip");
Check(CapriPossessionPolicy.TravelEligibility(false,"capri-ribbons",false,true,true,fxFrom,fxTo,true)=="","explicit exit independent of source occlusion");
Check(CapriPossessionPolicy.TravelEligibility(false,"capri-ribbons",true,false,true,fxFrom,fxTo,true)=="destination-covered","destination cover skip");
Check(CapriPossessionPolicy.TravelEligibility(false,"capri-ribbons",true,true,false,fxFrom,fxTo,true)=="foreground-unsafe","unsafe foreground skip");
Check(CapriPossessionPolicy.TravelEligibility(false,"capri-ribbons",true,true,true,System.Drawing.Rectangle.Empty,fxTo,true)=="invalid-bounds","invalid geometry skip");
Check(CapriPossessionPolicy.TravelCancellation(true,true,true,true,false)=="","continue route");
Check(CapriPossessionPolicy.TravelCancellation(true,true,true,true,true)=="complete","route complete");
Check(CapriPossessionPolicy.TravelCancellation(false,true,true,true,false)=="covered","covered cancellation");
Check(CapriPossessionPolicy.TravelCancellation(true,false,true,true,false)=="destination-moved","destination cancellation");
Check(CapriPossessionPolicy.TravelCancellation(true,true,false,true,false)=="source-moved","source cancellation");
Check(CapriPossessionPolicy.TravelCancellation(true,true,true,false,false)=="focus-changed","focus cancellation");
Console.WriteLine($"AIE-04B3C exit teleport recovery: {passed}/{passed} PASS");

Check(CapriPossessionPolicy.ExitRouteSafe(false,false),"ordinary foreground safe");
Check(CapriPossessionPolicy.ExitRouteSafe(true,true),"attached fullscreen target safe");
Check(!CapriPossessionPolicy.ExitRouteSafe(true,false),"unrelated fullscreen blocked");
Check(CapriPossessionPolicy.TravelEligibility(false,"capri-ribbons",false,true,true,fxFrom,fxTo,false)=="source-covered","entry occlusion still guarded");
Check(CapriPossessionPolicy.AnimateTargetLoss(true,false,false),"settled minimize recall");
Check(!CapriPossessionPolicy.AnimateTargetLoss(false,false,false),"close immediate");
Check(!CapriPossessionPolicy.AnimateTargetLoss(true,true,false),"entry interruption immediate");
Check(!CapriPossessionPolicy.AnimateTargetLoss(true,false,true),"existing exit not restarted");
foreach(int recoveryPhase in new[]{300,450,600})
{
    Check(CapriPossessionPolicy.RecoveryProgress(0,recoveryPhase)==0f,"detached recall begins at gather");
    Check(CapriPossessionPolicy.RecoveryProgress(recoveryPhase,recoveryPhase)==.5f,"detached recall travel");
    Check(CapriPossessionPolicy.RecoveryProgress(recoveryPhase*2,recoveryPhase)==1f,"detached recall completes");
    Check(!CapriPossessionPolicy.RevealFinished(recoveryPhase,recoveryPhase,true),"detached recall not cut short");
    Check(CapriPossessionPolicy.RevealFinished(recoveryPhase*2,recoveryPhase,true),"detached reveal completes");
    Check(CapriPossessionPolicy.RevealFinished(recoveryPhase,recoveryPhase,false),"entry timing unchanged");
}
Check(CapriPossessionPolicy.RevealAtProgress(0)==0,"no premature detached face");
Check(CapriPossessionPolicy.RevealAtProgress(.5f)==0,"travel before detached face");
Check(CapriPossessionPolicy.RevealAtProgress(.85f)>0,"detached face reforms");
Check(CapriPossessionPolicy.RevealAtProgress(1)==255,"detached face complete");
Console.WriteLine($"AIE-04B3D detached exit route: {passed}/{passed} PASS");

var possessedCaptionWindow=new System.Drawing.Rectangle(100,100,800,600);
var possessedCaptionWork=new System.Drawing.Rectangle(0,0,1920,1040);
var possessedCaptionArea=CapriPossessionPolicy.CaptionArea(possessedCaptionWindow,possessedCaptionWork);
var possessedCaptionFace=new System.Drawing.Rectangle(644,116,240,216);
var possessedCaptionOptions=new CapriFaceCaptionOptions("video","below",360,16,6,0);
Check(possessedCaptionArea==possessedCaptionWindow,"caption area inside target");
Check(CapriPossessionPolicy.CaptionArea(new(-100,20,400,500),possessedCaptionWork)==new System.Drawing.Rectangle(0,20,300,500),"caption clipped to monitor");
Check(CapriFaceCaptionPolicy.TryBounds(possessedCaptionArea,possessedCaptionFace,possessedCaptionOptions,64,
    System.Drawing.Rectangle.Empty,System.Drawing.Rectangle.Empty,out var possessedCaptionRect) &&
    possessedCaptionArea.Contains(possessedCaptionRect) && !possessedCaptionRect.IntersectsWith(possessedCaptionFace),"caption follows face within target");
Check(CapriFaceCaptionPolicy.TryBounds(possessedCaptionArea,possessedCaptionFace,possessedCaptionOptions with {Width=1000},64,
    System.Drawing.Rectangle.Empty,System.Drawing.Rectangle.Empty,out var possessedCaptionWide) &&
    possessedCaptionWide.Width==784,"caption width bounded");
Check(!CapriFaceCaptionPolicy.TryBounds(new(0,0,90,300),new(0,0,10,10),possessedCaptionOptions,64,
    System.Drawing.Rectangle.Empty,System.Drawing.Rectangle.Empty,out _),"caption narrow target hide");
Check(CapriPossessionPolicy.CaptionExposed(possessedCaptionRect,possessedCaptionArea,Array.Empty<System.Drawing.Rectangle>(),Array.Empty<System.Drawing.Rectangle>()),"uncovered caption");
Check(!CapriPossessionPolicy.CaptionExposed(possessedCaptionRect,possessedCaptionArea,new[]{new System.Drawing.Rectangle(1,1,3,3)},Array.Empty<System.Drawing.Rectangle>()),"partial external cover hides whole text");
Check(!CapriPossessionPolicy.CaptionExposed(possessedCaptionRect,possessedCaptionArea,Array.Empty<System.Drawing.Rectangle>(),new[]{possessedCaptionRect}),"own UI cover hides caption");
Check(CapriPossessionPolicy.CaptionExposed(possessedCaptionRect,possessedCaptionArea,new[]{new System.Drawing.Rectangle(-100,-100,10,10)},new[]{new System.Drawing.Rectangle(0,0,10,10)}),"nonoverlapping window leaves caption");
Check(!CapriPossessionPolicy.CaptionExposed(new(0,0,100,50),possessedCaptionArea,Array.Empty<System.Drawing.Rectangle>(),Array.Empty<System.Drawing.Rectangle>()),"caption outside target rejected");
Check(!CapriPossessionPolicy.CaptionExposed(System.Drawing.Rectangle.Empty,possessedCaptionArea,Array.Empty<System.Drawing.Rectangle>(),Array.Empty<System.Drawing.Rectangle>()),"empty caption rejected");
Check(!CapriPossessionPolicy.CaptionExposed(possessedCaptionRect,possessedCaptionArea,Enumerable.Repeat(new System.Drawing.Rectangle(0,0,1,1),257).ToArray(),Array.Empty<System.Drawing.Rectangle>()),"bounded external cover count");
Console.WriteLine($"AIE-04B4A possessed subtitle: {passed}/{passed} PASS");

var placementPayload=transformPayload+",75";
Check(CapriAvatarModePolicy.TryOptions(placementPayload.Split(','),out var legacyPlacement) &&
    legacyPlacement.PossessedCaptionPlacement=="screen","legacy preferences default screen");
foreach(string captionPlacement in new[]{"screen","inherit","window"})
{
    string payload=placementPayload+","+captionPlacement;
    Check(CapriAvatarModePolicy.TryOptions(payload.Split(','),out var parsedPlacement) &&
        parsedPlacement.PossessedCaptionPlacement==captionPlacement,"placement parsed");
    Check(CapriFacePreferences.TryParse("0|"+payload,out _),"placement persistence");
}
Check(!CapriFaceExpressionPolicy.TryParsePresentation(placementPayload+",bad",out _,out _,out _),"invalid placement rejected");
var screenCaptionOptions=possessedCaptionOptions with {OffsetX=100,OffsetY=-30};
var effectiveScreen=CapriPossessionPolicy.CaptionOptions("screen",screenCaptionOptions);
Check(effectiveScreen.Position=="bottom-center" && effectiveScreen.OffsetX==0 && effectiveScreen.OffsetY==0 &&
    effectiveScreen.Style==screenCaptionOptions.Style,"screen bottom ignores position offsets only");
Check(CapriPossessionPolicy.CaptionOptions("inherit",screenCaptionOptions)==screenCaptionOptions,"inherit preserves original settings");
Check(CapriPossessionPolicy.CaptionOptions("window",screenCaptionOptions)==screenCaptionOptions,"window preserves settings");
Check(CapriPossessionPolicy.TryCaptionBounds("screen",possessedCaptionWork,possessedCaptionFace,possessedCaptionFace,
    possessedCaptionOptions,64,System.Drawing.Rectangle.Empty,System.Drawing.Rectangle.Empty,out var screenCaptionRect) &&
    screenCaptionRect.X==780 && screenCaptionRect.Bottom==1026,"screen bottom center");
var captionDock=new System.Drawing.Rectangle(700,990,520,50);
Check(CapriPossessionPolicy.TryCaptionBounds("screen",possessedCaptionWork,possessedCaptionFace,possessedCaptionFace,
    possessedCaptionOptions,64,System.Drawing.Rectangle.Empty,captionDock,out var aboveDockCaption) &&
    aboveDockCaption.Bottom<=captionDock.Top && !aboveDockCaption.IntersectsWith(captionDock),"screen caption above dock");
var priorFaceAnchor=new System.Drawing.Rectangle(100,100,240,216);
Check(CapriPossessionPolicy.TryCaptionBounds("inherit",possessedCaptionWork,priorFaceAnchor,possessedCaptionFace,
    possessedCaptionOptions,64,System.Drawing.Rectangle.Empty,System.Drawing.Rectangle.Empty,out var inheritedCaption) &&
    inheritedCaption.Top==priorFaceAnchor.Bottom+possessedCaptionOptions.Gap,"inherit original face anchor");
Check(CapriPossessionPolicy.TryCaptionBounds("window",possessedCaptionArea,possessedCaptionFace,possessedCaptionFace,
    possessedCaptionOptions,64,System.Drawing.Rectangle.Empty,System.Drawing.Rectangle.Empty,out var windowCaption) &&
    possessedCaptionArea.Contains(windowCaption),"window option retained");
Check(!CapriPossessionPolicy.TryCaptionBounds("inherit",possessedCaptionWork,priorFaceAnchor,inheritedCaption,
    possessedCaptionOptions,64,System.Drawing.Rectangle.Empty,System.Drawing.Rectangle.Empty,out _),"avoid current face overlap");
Check(!CapriPossessionPolicy.TryCaptionBounds("screen",possessedCaptionWork,possessedCaptionFace,possessedCaptionFace,
    possessedCaptionOptions with {Style="off"},64,System.Drawing.Rectangle.Empty,System.Drawing.Rectangle.Empty,out _),"off respected");
Console.WriteLine($"AIE-04B4A1 subtitle placement: {passed}/{passed} PASS");

string splitCaptionPayload=placementPayload+",screen,round,free,520,22,12,30,-40,right,1,1";
Check(CapriAvatarModePolicy.TryOptions(splitCaptionPayload.Split(','),out var splitCaptionMode) &&
    splitCaptionMode.PossessedCaption is {Style:"round",Position:"free",Width:520,Font:22,OffsetX:30,OffsetY:-40,Align:"right"} &&
    splitCaptionMode.MultiEye && splitCaptionMode.Peek,"split profile options");
Check(CapriFacePreferences.TryParse("0|"+splitCaptionPayload,out _),"split preferences persistence");
Check(CapriFaceExpressionPolicy.TryParsePresentation(splitCaptionPayload,out _,out _,out var originalCaption) &&
    originalCaption!=splitCaptionMode.PossessedCaption,"floating profile unchanged");
Check(CapriPossessionPolicy.ActiveCaption(false,originalCaption,splitCaptionMode.PossessedCaption)==originalCaption,"floating profile selected");
Check(CapriPossessionPolicy.ActiveCaption(true,originalCaption,splitCaptionMode.PossessedCaption)==splitCaptionMode.PossessedCaption,"possessed profile selected");
Check(CapriPossessionPolicy.ActiveCaption(true,originalCaption,null)==originalCaption,"legacy profile fallback");
Check(!CapriAvatarModePolicy.TryOptions(splitCaptionPayload.Replace(",520,22,",",999,22,").Split(','),out _),"invalid separate width");
Check(!CapriAvatarModePolicy.TryOptions((splitCaptionPayload[..^1]+"2").Split(','),out _),"invalid ambient toggle");
Check(CapriPossessionPolicy.AmbientAllowed(true,true,true,true,false),"settled idle ambient");
Check(!CapriPossessionPolicy.AmbientAllowed(false,true,true,true,false),"floating no ambient");
Check(!CapriPossessionPolicy.AmbientAllowed(true,false,true,true,false),"transition no ambient");
Check(!CapriPossessionPolicy.AmbientAllowed(true,true,false,true,false),"voice no ambient");
Check(!CapriPossessionPolicy.AmbientAllowed(true,true,true,false,false),"covered no ambient");
Check(!CapriPossessionPolicy.AmbientAllowed(true,true,true,true,true),"static no ambient");
Check(CapriPossessionPolicy.ChooseAmbient(false,false,0)==0,"effects off");
Check(CapriPossessionPolicy.ChooseAmbient(true,false,1)==1,"multi only");
Check(CapriPossessionPolicy.ChooseAmbient(false,true,0)==2,"peek only");
Check(CapriPossessionPolicy.ChooseAmbient(true,true,0)==1 && CapriPossessionPolicy.ChooseAmbient(true,true,1)==2,"both alternate choice");
Check(CapriPossessionPolicy.AmbientMain(new(240,216),0)==new System.Drawing.Rectangle(0,0,240,216),"normal geometry");
Check(CapriPossessionPolicy.AmbientMain(new(240,216),1)==new System.Drawing.Rectangle(40,0,160,144),"multi main geometry");
Check(CapriPossessionPolicy.AmbientEyes(new(240,216))==new System.Drawing.Rectangle(60,162,120,43),"secondary eye geometry");
Check(CapriPossessionPolicy.AmbientMain(new(240,216),2).X==60,"peek clipped in surface");
Check(CapriPossessionPolicy.PeekStep(0,1)==0,"peek begins at rest");
Check(CapriPossessionPolicy.PeekStep(700,1)==4,"peek right midpoint");
Check(CapriPossessionPolicy.PeekStep(700,-1)==-4,"peek left midpoint");
Check(CapriPossessionPolicy.PeekStep(1400,1)==0,"peek returns to rest");
Check(CapriPossessionPolicy.AmbientMain(new(240,216),2,-4).X==-60,"left peek geometry");
Check(!CapriPossessionPolicy.AmbientMain(new(240,216),1).IntersectsWith(CapriPossessionPolicy.AmbientEyes(new(240,216))),"multi-eye row does not overlap main");
Check(new System.Drawing.Rectangle(0,0,240,216).Contains(CapriPossessionPolicy.AmbientEyeSource(new(240,216))),"eye crop inside cached frame");
Console.WriteLine($"AIE-04B4B independent subtitles + ambient interaction: {passed}/{passed} PASS");

Check(CapriAvatarModePolicy.TryOptions(splitCaptionPayload.Split(','),out var oldBorderMode) && !oldBorderMode.BorderGlitch,"legacy border off");
Check(CapriAvatarModePolicy.TryOptions((splitCaptionPayload+",1").Split(','),out var borderMode) && borderMode.BorderGlitch && borderMode.MultiEye && borderMode.Peek,"border preference");
Check(CapriFacePreferences.TryParse("0|"+splitCaptionPayload+",1",out _),"border preference persistence");
Check(!CapriAvatarModePolicy.TryOptions((splitCaptionPayload+",2").Split(','),out _),"invalid border toggle");
Check(CapriPossessionPolicy.AmbientCount(true,true,true)==3,"three ambient choices");
Check(CapriPossessionPolicy.ChooseAmbient(false,false,true,0)==3,"border alone");
Check(CapriPossessionPolicy.ChooseAmbient(true,true,true,0)==1 &&
    CapriPossessionPolicy.ChooseAmbient(true,true,true,1)==2 &&
    CapriPossessionPolicy.ChooseAmbient(true,true,true,2)==3,"all effects mutually exclusive");
Check(CapriPossessionPolicy.AmbientDuration(3)==1000 && CapriPossessionPolicy.AmbientDuration(1)==1400,"border duration independent");
var borderWindow=new System.Drawing.Rectangle(100,100,800,600);
var borderWork=new System.Drawing.Rectangle(0,0,1920,1040);
var borderStrips=CapriPossessionPolicy.BorderStrips(borderWindow,borderWork);
Check(borderStrips.Length==4,"four real edges");
Check(borderStrips.All(r=>borderWindow.Contains(r) && borderWork.Contains(r)),"edge containment");
Check(borderStrips.Sum(r=>r.Width*r.Height)==2*8*(800+600-16),"bounded thin surface allocation");
Check(!borderStrips[0].IntersectsWith(borderStrips[2]),"no corner overlap");
Check(CapriPossessionPolicy.BorderStrips(new(-100,100,800,600),borderWork).Length==3,"offscreen edge omitted");
Check(CapriPossessionPolicy.BorderStrips(new(0,0,16,16),borderWork).Length==0,"tiny window skipped");
Check(CapriPossessionPolicy.BorderStrips(new(0,0,10000,100),new(0,0,10000,100)).Length==2,"oversized horizontal strips skipped");
Check(CapriPossessionPolicy.BorderAlpha(0)==0 && CapriPossessionPolicy.BorderAlpha(1000)==0,"smooth start and end");
Check(CapriPossessionPolicy.BorderAlpha(500)==180,"bounded peak");
Check(CapriPossessionPolicy.BorderAlpha(-100)==0 && CapriPossessionPolicy.BorderAlpha(2000)==0,"clamped envelope");
foreach(int borderDetail in new[]{1,2,3})
{
    foreach(var borderSize in new[]{new System.Drawing.Size(800,8),new System.Drawing.Size(8,584)})
    {
        var segments=CapriPossessionPolicy.BorderSegments(borderSize,500,borderDetail);
        Check(segments.Length==borderDetail+2,"bounded detail");
        Check(segments.All(r=>new System.Drawing.Rectangle(System.Drawing.Point.Empty,borderSize).Contains(r)),"segments confined");
    }
}
Check(CapriPossessionPolicy.BorderSegments(System.Drawing.Size.Empty,0,1).Length==0,"empty segment surface");
Console.WriteLine($"AIE-04B4C window border glitch: {passed}/{passed} PASS");

string tunedBorderPayload=splitCaptionPayload+",1,2000,3,120,4,12,112233,AABBCC";
Check(CapriAvatarModePolicy.TryOptions(tunedBorderPayload.Split(','),out var tunedBorderMode) &&
    tunedBorderMode.EffectiveBorder==new CapriBorderTuning(2000,3,120,4,12,0x112233,0xAABBCC),"custom effect tuning");
Check(CapriFacePreferences.TryParse("0|"+tunedBorderPayload,out _),"custom tuning persistence");
Check(borderMode.EffectiveBorder==CapriBorderTuning.Default,"legacy tuning default");
Check(oldBorderMode.EffectiveBorder==CapriBorderTuning.Default,"older tuning default");
Check(!CapriAvatarModePolicy.TryOptions((splitCaptionPayload+",1,499,3,120,4,12,112233,AABBCC").Split(','),out _),"duration minimum");
Check(!CapriAvatarModePolicy.TryOptions((splitCaptionPayload+",1,2501,3,120,4,12,112233,AABBCC").Split(','),out _),"duration maximum");
Check(!CapriAvatarModePolicy.TryOptions((splitCaptionPayload+",1,2000,4,120,4,12,112233,AABBCC").Split(','),out _),"detail maximum");
Check(!CapriAvatarModePolicy.TryOptions((splitCaptionPayload+",1,2000,3,221,4,12,112233,AABBCC").Split(','),out _),"opacity maximum");
Check(!CapriAvatarModePolicy.TryOptions((splitCaptionPayload+",1,2000,3,29,4,12,112233,AABBCC").Split(','),out _),"opacity minimum");
Check(!CapriAvatarModePolicy.TryOptions((splitCaptionPayload+",1,2000,3,120,13,12,112233,AABBCC").Split(','),out _),"reversed interval");
Check(!CapriAvatarModePolicy.TryOptions((splitCaptionPayload+",1,2000,3,120,3,12,112233,AABBCC").Split(','),out _),"interval minimum");
Check(!CapriAvatarModePolicy.TryOptions((splitCaptionPayload+",1,2000,3,120,4,61,112233,AABBCC").Split(','),out _),"interval maximum");
Check(!CapriAvatarModePolicy.TryOptions((splitCaptionPayload+",1,2000,3,120,4,12,GG2233,AABBCC").Split(','),out _),"invalid hex");
Check(!CapriBorderTuning.TryRgb("11223344",out _),"reject alpha in RGB");
Check(CapriBorderTuning.TryRgb("000000",out int borderBlack) && borderBlack==0,"black valid");
Check(CapriBorderTuning.TryRgb("ffffff",out int borderWhite) && borderWhite==0xFFFFFF,"white valid");
Check(CapriBorderTuning.Default.EffectiveDetail(2)==2 && tunedBorderMode.EffectiveBorder.EffectiveDetail(1)==3,"detail inheritance and override");
Check(CapriPossessionPolicy.AmbientDuration(3,tunedBorderMode.EffectiveBorder)==2000,"custom border duration");
Check(CapriPossessionPolicy.AmbientDuration(2,tunedBorderMode.EffectiveBorder)==1400,"peek duration retained");
Check(CapriPossessionPolicy.AmbientDelay(tunedBorderMode.EffectiveBorder,0)==4000,"minimum delay");
Check(CapriPossessionPolicy.AmbientDelay(tunedBorderMode.EffectiveBorder,8000)==12000,"maximum delay");
Check(CapriPossessionPolicy.AmbientDelay(tunedBorderMode.EffectiveBorder,9000)==12000,"delay clamped");
Check(CapriPossessionPolicy.AmbientDelay(tunedBorderMode.EffectiveBorder with {MinSeconds=12},0)==12000,"fixed interval");
Check(CapriPossessionPolicy.BorderAlpha(1000,tunedBorderMode.EffectiveBorder)==120,"custom peak opacity");
Check(CapriPossessionPolicy.BorderAlpha(0,tunedBorderMode.EffectiveBorder)==0 && CapriPossessionPolicy.BorderAlpha(2000,tunedBorderMode.EffectiveBorder)==0,"custom envelope endpoints");
Check(CapriPossessionPolicy.BorderSegments(new(800,8),1000,3,2000).SequenceEqual(CapriPossessionPolicy.BorderSegments(new(800,8),500,3,1000)),"normalized segment travel");
Console.WriteLine($"AIE-04B4C1 border effect customization: {passed}/{passed} PASS");

Check(CapriPossessionPolicy.LifecycleIssue(false,false,false,false,false,false,false,false,0,0,false)=="","body has no resources");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,false,false,false,false,false,false,0,0,false)=="","floating settled");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,false,true,false,false,false,false,0,0,false)=="","selection pending");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,true,false,false,true,false,true,0,0,false)=="","entry route");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,true,false,false,false,false,false,3,4,false)=="","four border strips");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,true,false,true,false,false,false,0,0,false)=="","queued release");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,true,false,false,true,true,true,0,0,false)=="","attached exit");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,false,false,false,true,true,true,0,0,false)=="","detached recall");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,true,false,false,false,false,false,0,0,true)=="","speaking caption");
Check(CapriPossessionPolicy.LifecycleIssue(true,false,false,false,false,false,false,false,0,0,false)=="face-timer-mismatch","missing timer");
Check(CapriPossessionPolicy.LifecycleIssue(false,false,false,false,false,false,false,false,0,1,false)=="orphan-without-face","orphan border");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,true,true,false,false,false,false,0,0,false)=="selection-attached","overlapping selection");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,false,false,true,false,false,false,0,0,false)=="release-without-target","orphan queued release");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,true,false,false,false,false,false,3,5,false)=="border-limit","border cap");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,true,false,false,false,false,false,4,0,false)=="ambient-invalid","unknown effect");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,false,false,false,false,false,false,2,0,false)=="ambient-without-target","orphan ambient");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,true,false,false,false,false,false,1,2,false)=="border-without-effect","stale strip");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,true,false,false,false,true,true,0,0,false)=="travel-without-transition","stale route");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,false,false,false,true,false,true,0,0,false)=="entry-route-without-target","orphan entry");
Check(CapriPossessionPolicy.LifecycleIssue(true,true,true,false,false,true,true,true,0,0,true)=="subtitle-during-transition","stale caption");
Console.WriteLine($"AIE-04B5 possession lifecycle finalization: {passed}/{passed} PASS");

var moodProbe05A=new CapriMoodEngine();
Check(!moodProbe05A.Enabled && moodProbe05A.Dominant==CapriMood.Calm,"mood default off calm");
Check(!moodProbe05A.Preview(CapriMood.Happy,0),"off denies preview");
moodProbe05A.SetEnabled(true,0);
Check(moodProbe05A.Enabled && moodProbe05A.Weight(CapriMood.Calm)==20,"enabled calm baseline");
Check(moodProbe05A.Preview(CapriMood.Happy,0),"happy preview");
Check(moodProbe05A.Weight(CapriMood.Happy)==40 && moodProbe05A.Dominant==CapriMood.Happy,"happy dominant");
Check(!moodProbe05A.Preview(CapriMood.Playful,2999),"global cooldown");
Check(moodProbe05A.Preview(CapriMood.Playful,3000),"cooldown boundary");
Check(moodProbe05A.Dominant==CapriMood.Playful && moodProbe05A.Weight(CapriMood.Happy)==39,"decay before event");
moodProbe05A.Tick(4000);
Check(moodProbe05A.Weight(CapriMood.Playful)==39,"remainder preserved");
moodProbe05A.Tick(3500);
Check(moodProbe05A.Weight(CapriMood.Playful)==39,"backward clock ignored");
Check(!moodProbe05A.Preview(CapriMood.Calm,6000),"calm not additive");
Check(!moodProbe05A.Preview((CapriMood)999,6000),"invalid mood denied");
moodProbe05A.Reset(10000);
Check(moodProbe05A.Dominant==CapriMood.Calm && moodProbe05A.Weight(CapriMood.Playful)==0,"reset clears");
for(int moodIndex05A=0;moodIndex05A<10;moodIndex05A++)
    Check(moodProbe05A.Preview(CapriMood.Curious,10000+3000*moodIndex05A),"bounded repeated synthetic event");
Check(moodProbe05A.Weight(CapriMood.Curious)==100,"cap weight");
moodProbe05A.Tick(237000);
Check(moodProbe05A.Dominant==CapriMood.Calm && moodProbe05A.Weight(CapriMood.Curious)==0,"long idle neutral not penalty");
Check(moodProbe05A.Preview(CapriMood.Sleepy,237000),"sleepy synthetic event");
moodProbe05A.SetEnabled(false,237001);
Check(!moodProbe05A.Enabled && moodProbe05A.Weight(CapriMood.Sleepy)==0,"off clears");
moodProbe05A.SetEnabled(true,240000);
Check(moodProbe05A.Dominant==CapriMood.Calm,"reenable clean");
Check(moodProbe05A.Preview(CapriMood.Focused,240000),"focused synthetic");
moodProbe05A.SetEnabled(true,240001);
Check(moodProbe05A.Weight(CapriMood.Focused)==40,"idempotent enable");
moodProbe05A.Tick(280000);
Check(moodProbe05A.Dominant==CapriMood.Calm && moodProbe05A.Weight(CapriMood.Focused)==20,"tie calm");
Check(moodProbe05A.Snapshot().Contains("Simulasi lokal: Calm"),"local snapshot");
Console.WriteLine($"AIE-05A mood foundation: {passed}/{passed} PASS");

foreach(var moodCase05B in new[]{
    (CapriMood.Happy,"mood-happy","eyes_happy.png","mouth_smile.png"),
    (CapriMood.Playful,"mood-playful","eyes_smug.png","mouth_grin.png"),
    (CapriMood.Curious,"mood-curious","eyes_surprised.png","mouth_round.png"),
    (CapriMood.Focused,"mood-focused","eyes_squint.png","mouth_half.png"),
    (CapriMood.Sleepy,"mood-sleepy","eyes_sleepy.png","mouth_closed.png")})
{
    string moodCue05B=CapriFaceExpressionPolicy.MoodCue("base",true,true,true,"idle",moodCase05B.Item1);
    Check(moodCue05B==moodCase05B.Item2,"idle mood cue");
    var moodPair05B=CapriFaceExpressionPolicy.PresentationFace(5,1,moodCue05B);
    Check(CapriFaceExpressionPolicy.TryPair(moodPair05B.Eye,moodPair05B.Mouth,out var moodEyes05B,out var moodMouth05B) &&
        moodEyes05B==moodCase05B.Item3 && moodMouth05B==moodCase05B.Item4,"mood assets valid");
    Check(CapriFaceExpressionPolicy.PresentationEyes(5,1,true,true,true,true).Contains(moodPair05B.Eye),"mood eye preloaded");
    Check(CapriFaceExpressionPolicy.PresentationMouths(5,1,"off",true,true).Contains(moodPair05B.Mouth),"mood mouth preloaded");
}
Check(CapriFaceExpressionPolicy.MoodCue("base",true,true,true,"idle",CapriMood.Calm)=="base","calm restores configured face");
Check(CapriFaceExpressionPolicy.MoodCue("base",true,false,true,"idle",CapriMood.Happy)=="base","mood off");
Check(CapriFaceExpressionPolicy.MoodCue("base",false,true,true,"idle",CapriMood.Happy)=="base","auto expression off");
Check(CapriFaceExpressionPolicy.MoodCue("base",true,true,false,"idle",CapriMood.Happy)=="base","unsettled face");
foreach(string moodPhase05B in new[]{"recording","confirming","processing","speaking","unknown"})
    Check(CapriFaceExpressionPolicy.MoodCue("base",true,true,true,moodPhase05B,CapriMood.Happy)=="base","nonidle mood suppressed");
foreach(string moodPriority05B in new[]{"pat-happy","pat-reject","pat-warning","thinking-long","processing","recording","confirming"})
    Check(CapriFaceExpressionPolicy.MoodCue(moodPriority05B,true,true,true,"idle",CapriMood.Playful)==moodPriority05B,"existing cue wins");
Check(CapriFaceExpressionPolicy.MoodCue("base",true,true,true,"idle",(CapriMood)999)=="base","invalid mood fallback");
Check(CapriFaceExpressionPolicy.PresentationEyes(5,1,true,true,false,true).SequenceEqual(
    CapriFaceExpressionPolicy.PresentationEyes(5,1,true,true,false)),"manual eye cache unchanged");
Check(CapriFaceExpressionPolicy.PresentationMouths(5,1,"off",false,true).Length==1,"manual mouth cache unchanged");
Check(CapriFaceExpressionPolicy.PresentationEyes(5,1,true,true,true,true).Length<=22,"bounded mood eye cache");
Check(CapriFaceExpressionPolicy.PresentationMouths(5,1,"chunk",true,true).Length<=13,"bounded mood mouth cache");
Console.WriteLine($"AIE-05B mood expression integration: {passed}/{passed} PASS");

Check(CapriFaceExpressionPolicy.AutomaticBase(8,9,true)==(CapriFaceExpressionPolicy.NeutralEye,1),"automatic calm base");
Check(CapriFaceExpressionPolicy.AutomaticBase(8,9,false)==(8,9),"manual base retained");
Check(CapriSpeechAccent.Find("Cie, rajin banget".AsSpan())==("speech-teasing",0),"teasing marker");
Check(CapriSpeechAccent.Find("Oh, keren!".AsSpan())==("mood-happy",4),"mid phrase marker");
Check(CapriSpeechAccent.Find("hehe".AsSpan()).Cue=="mood-playful","playful marker");
Check(CapriSpeechAccent.Find("aku penasaran".AsSpan()).Cue=="mood-curious","curious marker");
Check(CapriSpeechAccent.Find("kerenisasi".AsSpan()).Cue=="base","whole word only");
Check(CapriSpeechAccent.Find("Penjelasan biasa.".AsSpan()).Cue=="base","neutral text");
Check(CapriSpeechAccent.Find("https://keren.com".AsSpan()).Cue=="base","url conservative");
Check(CapriSpeechAccent.Find("kode `keren`".AsSpan()).Cue=="base","code conservative");
var accent05B1=new CapriSpeechAccent();
accent05B1.Note("a","Cie, rajin banget.",0);
accent05B1.SetPhase("speaking");
Check(accent05B1.Current(300)=="base","idle packet ignored");
accent05B1.SetPhase("processing");
accent05B1.Note("a","Oh. Cie, rajin banget.",1000);
Check(accent05B1.Current(1500)=="base","processing hidden");
accent05B1.SetPhase("speaking");
Check(accent05B1.Current(1000)=="base","calm lead");
Check(accent05B1.Current(1240)=="speech-teasing","timed accent");
Check(accent05B1.Current(3000)=="base","bounded accent");
accent05B1.Note("a","Oh. Cie, rajin banget. Lanjutkan.",3100);
Check(accent05B1.Current(3400)=="base","old cumulative marker not repeated");
accent05B1.Note("a","Oh. Cie, rajin banget. Lanjutkan. Keren!",4000);
Check(accent05B1.Current(4300)=="mood-happy","new suffix accent");
accent05B1.Note("b","Kalimat biasa.",4500);
Check(accent05B1.Current(4800)=="base","new request clears");
accent05B1.Note("b","Kalimat biasa. Hehe!",5000);
accent05B1.SetPhase("idle");
Check(accent05B1.Current(5400)=="base","end speech clears");
Check(CapriSpeechAccent.Select("base",true,true,"idle","mood-happy")=="base","idle always calm");
Check(CapriSpeechAccent.Select("base",true,true,"speaking","speech-teasing")=="speech-teasing","speaking accent");
Check(CapriSpeechAccent.Select("base",false,true,"speaking","speech-teasing")=="base","auto off");
Check(CapriSpeechAccent.Select("base",true,false,"speaking","speech-teasing")=="base","transition guard");
Check(CapriSpeechAccent.Select("pat-warning",true,true,"speaking","speech-teasing")=="pat-warning","reaction priority");
Check(CapriSpeechAccent.Select("base",true,true,"speaking","arbitrary")=="base","unknown rejected");
var teasingPair05B1=CapriFaceExpressionPolicy.PresentationFace(5,1,"speech-teasing");
Check(CapriFaceExpressionPolicy.PresentationEyes(5,1,true,true,true,true).Contains(teasingPair05B1.Eye),"teasing eye cache");
Check(CapriFaceExpressionPolicy.PresentationMouths(5,1,"chunk",true,true).Contains(teasingPair05B1.Mouth),"teasing mouth cache");
Check(CapriFaceExpressionPolicy.ResolveMouth(teasingPair05B1.Mouth,"chunk","speaking",2)==
    CapriFaceExpressionPolicy.ResolveMouth(1,"chunk","speaking",2),"lip sync independent of accent");
foreach (var (phrase, cue, eyes) in new[] {
    ("Pasti berat banget buat kamu.", "speech-sympathetic", "eyes_sad.png"),
    ("Aku nggak nyangka!", "speech-surprised", "eyes_excited.png"),
    ("Syukurlah, sudah selesai.", "speech-relieved", "eyes_blink.png"),
    ("Kita urai satu per satu.", "mood-focused", "eyes_squint.png"),
    ("Lucu banget.", "speech-laughing", "eyes_laugh.png"),
    ("Hati-hati ya, jalannya licin.", "speech-cautious", "eyes_warning.png"),
    ("Aku nggak sabar lihat hasilnya.", "speech-excited", "eyes_sparkle.png")
})
{
    Check(CapriSpeechAccent.Find(phrase) == (cue, 0), $"speech phrase {cue}");
    Check(CapriSpeechAccent.Select("base", true, true, "speaking", cue) == cue,
        $"speech allowed {cue}");
    var face = CapriFaceExpressionPolicy.PresentationFace(5, 1, cue);
    Check(CapriFaceExpressionPolicy.TryPair(face.Eye, face.Mouth, out var sprite, out _) &&
        sprite == eyes, $"speech art {cue}");
    Check(CapriFaceExpressionPolicy.PresentationEyes(5, 1, true, true, true, mood: true, speech: true)
        .Contains(face.Eye), $"speech eye preload {cue}");
    Check(CapriFaceExpressionPolicy.PresentationMouths(5, 1, "off", true, mood: true, speech: true)
        .Contains(face.Mouth), $"speech mouth preload {cue}");
}
Check(CapriSpeechAccent.Cues.Length == 11, "eleven speech expressions");
Check(CapriSpeechAccent.Find("Ini nggak lucu banget.").Cue == "base", "negated speech skipped");
Check(CapriSpeechAccent.Find("Belum hebat, tapi kerja bagus.").Cue == "mood-happy" &&
    CapriSpeechAccent.Find("Belum hebat, tapi kerja bagus.").Index == 18, "skip negated match and find a later cue");
Check(CapriSpeechAccent.Find("Dia bilang “pasti berat”.").Cue == "base", "quoted speech skipped");
Check(!CapriFaceExpressionPolicy.PresentationEyes(5, 1, true, true, true, mood: true)
    .Contains(Array.IndexOf(CapriFaceExpressionPolicy.Eyes, "eyes_sad.png")),
    "new speech art optional in legacy cache");
var expandedAccent = new CapriSpeechAccent();
expandedAccent.SetPhase("speaking");
expandedAccent.Note("r", "Pasti berat.", 1000);
Check(expandedAccent.Current(1220) == "speech-sympathetic", "sympathetic cue plays");
expandedAccent.Note("r", "Pasti berat. Syukurlah.", 2000);
Check(expandedAccent.Current(2220) == "speech-relieved", "next played chunk changes expression");
expandedAccent.SetPhase("idle");
Check(expandedAccent.Current(2350) == "base", "new expressions clear after playback");
Console.WriteLine($"AIE-05B1 contextual speech expression: {passed}/{passed} PASS");

var moodLocal05C=new CapriMoodEngine();
Check(!moodLocal05C.ApplyLocal(CapriMoodEvent.AcceptedPat,0),"real events off");
moodLocal05C.SetEnabled(true,0);
Check(moodLocal05C.ApplyLocal(CapriMoodEvent.AcceptedPat,0),"admitted pat");
Check(moodLocal05C.Dominant==CapriMood.Happy && moodLocal05C.Weight(CapriMood.Happy)==40,"pat happy");
Check(moodLocal05C.LocalEventCount==1 && moodLocal05C.LastLocalEvent==CapriMoodEvent.AcceptedPat,"pat diagnostic");
Check(!moodLocal05C.ApplyLocal(CapriMoodEvent.AcceptedRub,2999),"local cooldown");
Check(!moodLocal05C.Preview(CapriMood.Sleepy,2999),"preview shares cooldown");
Check(moodLocal05C.ApplyLocal(CapriMoodEvent.AcceptedRub,3000),"rub accepted");
Check(moodLocal05C.Dominant==CapriMood.Playful,"rub playful");
Check(moodLocal05C.ApplyLocal(CapriMoodEvent.RecordingStarted,6000),"recording event");
Check(moodLocal05C.Weight(CapriMood.Curious)==30,"curious recording");
Check(moodLocal05C.ApplyLocal(CapriMoodEvent.ProcessingStarted,9000),"processing event");
Check(moodLocal05C.Weight(CapriMood.Focused)==30,"focused processing");
Check(!moodLocal05C.ApplyLocal((CapriMoodEvent)999,12000),"invalid local event");
Check(moodLocal05C.LocalEventCount==4,"count only accepted local events");
Check(CapriMoodEngine.PhaseEvent("idle","recording",false)==CapriMoodEvent.RecordingStarted,"recording edge");
Check(CapriMoodEngine.PhaseEvent("confirming","processing",false)==CapriMoodEvent.ProcessingStarted,"processing edge");
Check(CapriMoodEngine.PhaseEvent("processing","processing",false)==null,"duplicate phase ignored");
Check(CapriMoodEngine.PhaseEvent("processing","speaking",false)==null,"speech not inferred happy");
Check(CapriMoodEngine.PhaseEvent("speaking","idle",false)==null,"idle not penalized");
Check(CapriMoodEngine.PhaseEvent("idle","processing",true)==null,"own pat voice ignored");
Check(CapriMoodEngine.PhaseEvent("idle","invalid",false)==null,"unknown phase ignored");
moodLocal05C.Tick(210000);
Check(moodLocal05C.Dominant==CapriMood.Calm && moodLocal05C.Weight(CapriMood.Sleepy)==0,"idle decay only");
moodLocal05C.Reset(210000);
Check(moodLocal05C.LocalEventCount==0 && moodLocal05C.LastLocalEvent==null,"reset diagnostics");
Check(moodLocal05C.ApplyLocal(CapriMoodEvent.AcceptedPat,210000),"reset cooldown");
moodLocal05C.SetEnabled(false,210001);
Check(moodLocal05C.LocalEventCount==0 && moodLocal05C.Dominant==CapriMood.Calm,"off clears local state");
Console.WriteLine($"AIE-05C local interaction mood: {passed}/{passed} PASS");

var moodSession05C1=new CapriMoodEngine();
bool moodIdentity05C1=CapriMoodEngine.SessionActive(true,true,true,false);
Check(moodIdentity05C1,"active Capri identity");
Check(!CapriMoodEngine.SessionActive(false,true,true,false),"companion disabled");
Check(!CapriMoodEngine.SessionActive(true,false,true,false),"not Capri pack");
Check(!CapriMoodEngine.SessionActive(true,true,false,false),"not Capri character");
Check(!CapriMoodEngine.SessionActive(true,true,true,true),"closing");
moodSession05C1.ReconcileSession(moodIdentity05C1,0);
Check(!moodSession05C1.Enabled,"status query does not enable");
moodSession05C1.SetEnabled(true,0);
Check(moodSession05C1.ApplyLocal(CapriMoodEvent.AcceptedPat,0),"initial local event");
moodSession05C1.ReconcileSession(moodIdentity05C1,2000);
Check(moodSession05C1.Enabled && moodSession05C1.Weight(CapriMood.Happy)==39,"same identity survives view change");
Check(moodSession05C1.LocalEventCount==1,"view change preserves event count");
Check(moodSession05C1.Snapshot().StartsWith("ON ·"),"actual enabled status");
moodSession05C1.ReconcileSession(moodIdentity05C1,3000);
Check(moodSession05C1.ApplyLocal(CapriMoodEvent.AcceptedRub,3000),"local event after reopening");
Check(moodSession05C1.LocalEventCount==2,"events retained across view changes");
moodSession05C1.ReconcileSession(moodIdentity05C1,120000);
Check(moodSession05C1.Enabled && moodSession05C1.Dominant==CapriMood.Calm,"decay does not disable session");
moodSession05C1.Reset(120000);
Check(moodSession05C1.Enabled && moodSession05C1.LocalEventCount==0,"reset preserves enable");
moodSession05C1.ReconcileSession(false,120001);
Check(!moodSession05C1.Enabled && moodSession05C1.Snapshot().StartsWith("OFF"),"inactive identity disables");
Check(moodSession05C1.LocalEventCount==0 && moodSession05C1.LastLocalEvent==null,"inactive identity clears count");
moodSession05C1.ReconcileSession(true,120002);
Check(!moodSession05C1.Enabled,"returning identity does not enable automatically");
moodSession05C1.SetEnabled(true,120003);
moodSession05C1.SetEnabled(false,120004);
moodSession05C1.ReconcileSession(true,120005);
Check(!moodSession05C1.Enabled,"explicit off survives reopen");
Check(!new CapriMoodEngine().Enabled,"new session off");
Console.WriteLine($"AIE-05C1 mood session lifecycle: {passed}/{passed} PASS");

Check(CapriPossessionPolicy.AmbientMood(false,CapriMood.Playful)==CapriMood.Calm,"off neutral policy");
Check(CapriPossessionPolicy.AmbientMood(true,CapriMood.Playful)==CapriMood.Playful,"enabled mood policy");
Check(CapriPossessionPolicy.AmbientMood(true,(CapriMood)999)==CapriMood.Calm,"invalid mood neutral");
Check(CapriPossessionPolicy.AmbientMoodWeights(CapriMood.Calm)==(1,1,1),"calm uniform");
Check(CapriPossessionPolicy.AmbientMoodWeights(CapriMood.Happy)==(3,2,1),"happy multi bias");
Check(CapriPossessionPolicy.AmbientMoodWeights(CapriMood.Playful)==(3,2,3),"playful multi border bias");
Check(CapriPossessionPolicy.AmbientMoodWeights(CapriMood.Curious)==(1,4,1),"curious peek bias");
Check(CapriPossessionPolicy.AmbientMoodWeights(CapriMood.Focused)==(1,3,1),"focused gentle preference");
Check(CapriPossessionPolicy.AmbientMoodWeights(CapriMood.Sleepy)==(1,3,1),"sleepy gentle preference");
var moodAmbientTuning05D=CapriBorderTuning.Default;
Check(CapriPossessionPolicy.MoodAmbientDelay(moodAmbientTuning05D,CapriMood.Calm,6000,1000)==14000,"calm first roll");
Check(CapriPossessionPolicy.MoodAmbientDelay(moodAmbientTuning05D,CapriMood.Happy,6000,1000)==9000,"happy short bias");
Check(CapriPossessionPolicy.MoodAmbientDelay(moodAmbientTuning05D,CapriMood.Playful,1000,6000)==9000,"playful short bias");
Check(CapriPossessionPolicy.MoodAmbientDelay(moodAmbientTuning05D,CapriMood.Focused,1000,6000)==14000,"focused long bias");
Check(CapriPossessionPolicy.MoodAmbientDelay(moodAmbientTuning05D,CapriMood.Sleepy,6000,1000)==14000,"sleepy long bias");
Check(CapriPossessionPolicy.MoodAmbientDelay(moodAmbientTuning05D,CapriMood.Curious,6000,1000)==14000,"curious timing unchanged");
foreach(CapriMood ambientMood05D in Enum.GetValues<CapriMood>())
{
    Check(CapriPossessionPolicy.MoodAmbientDelay(moodAmbientTuning05D,ambientMood05D,-1,-1)==8000 &&
        CapriPossessionPolicy.MoodAmbientDelay(moodAmbientTuning05D,ambientMood05D,9000,9000)==16000,"interval bounded");
    Check(CapriPossessionPolicy.MoodAmbientDelay(moodAmbientTuning05D with {MinSeconds=4,MaxSeconds=4},ambientMood05D,10,90)==4000,"fixed interval unchanged");
    Check(CapriPossessionPolicy.AmbientMoodTickets(false,false,false,ambientMood05D)==0 &&
        CapriPossessionPolicy.ChooseMoodAmbient(false,false,false,ambientMood05D,0)==0,"all effects off");
    Check(CapriPossessionPolicy.ChooseMoodAmbient(false,false,true,ambientMood05D,999)==3,"one enabled effect");
    var w05D=CapriPossessionPolicy.AmbientMoodWeights(ambientMood05D);
    int n05D=CapriPossessionPolicy.AmbientMoodTickets(true,true,true,ambientMood05D);
    var choices05D=Enumerable.Range(0,n05D).Select(r=>CapriPossessionPolicy.ChooseMoodAmbient(true,true,true,ambientMood05D,r)).ToArray();
    Check(choices05D.Count(k=>k==1)==w05D.Multi && choices05D.Count(k=>k==2)==w05D.Peek &&
        choices05D.Count(k=>k==3)==w05D.Border,"exact ticket distribution");
    int masked05D=CapriPossessionPolicy.AmbientMoodTickets(true,false,true,ambientMood05D);
    Check(Enumerable.Range(0,masked05D).All(r=>CapriPossessionPolicy.ChooseMoodAmbient(true,false,true,ambientMood05D,r) is 1 or 3),"disabled peek never chosen");
}
Check(Enumerable.Range(0,3).All(r=>CapriPossessionPolicy.ChooseMoodAmbient(true,true,true,CapriMood.Calm,r)==
    CapriPossessionPolicy.ChooseAmbient(true,true,true,r)),"neutral legacy choice");
Console.WriteLine($"AIE-05D mood ambient behavior: {passed}/{passed} PASS");

var moodTune05E=CapriMoodTuning.Default;
Check(moodTune05E.Valid && !moodTune05E.StartupEnabled && moodTune05E.AmbientEnabled,"legacy defaults");
Check(CapriMoodTuning.TryParse(moodTune05E.Format(),out var moodParsed05E) && moodParsed05E==moodTune05E,"default roundtrip");
var moodCustom05E=new CapriMoodTuning(true,false,150,500,1000,20,0,30,100);
Check(CapriMoodTuning.TryParse(moodCustom05E.Format(),out moodParsed05E) && moodParsed05E==moodCustom05E,"custom roundtrip");
foreach(string invalidMood05E in new[]{"","2,1,100,2000,3000,40,40,30,30","0,2,100,2000,3000,40,40,30,30",
    "0,1,49,2000,3000,40,40,30,30","0,1,201,2000,3000,40,40,30,30",
    "0,1,100,499,3000,40,40,30,30","0,1,100,10001,3000,40,40,30,30",
    "0,1,100,2000,999,40,40,30,30","0,1,100,2000,10001,40,40,30,30",
    "0,1,100,2000,3000,-1,40,30,30","0,1,100,2000,3000,40,101,30,30",
    "0,1,100,2000,3000,40,40,30","0,1,100,2000,3000,40,40,30,30,1"})
    Check(!CapriMoodTuning.TryParse(invalidMood05E,out var badMood05E) && badMood05E==moodTune05E,"invalid preference default");
Check(moodCustom05E.Scale(20)==30 && moodCustom05E.Scale(100)==100 && moodCustom05E.Scale(0)==0,"scaled bounded boost");
var engine05E=new CapriMoodEngine();
engine05E.Initialize(moodCustom05E,true,0);
Check(engine05E.Enabled && !engine05E.AmbientInfluence && engine05E.Dominant==CapriMood.Calm,"opt-in startup fresh state");
Check(!engine05E.ApplyLocal(CapriMoodEvent.AcceptedRub,0),"zero boost ignored");
Check(engine05E.LocalEventCount==0,"zero boost no count");
Check(engine05E.ApplyLocal(CapriMoodEvent.AcceptedPat,0) && engine05E.Weight(CapriMood.Happy)==30,"custom event boost");
Check(!engine05E.ApplyLocal(CapriMoodEvent.RecordingStarted,999),"custom cooldown");
Check(engine05E.ApplyLocal(CapriMoodEvent.RecordingStarted,1000) && engine05E.Weight(CapriMood.Curious)==45,"custom cooldown boundary");
Check(engine05E.Weight(CapriMood.Happy)==28,"custom decay");
Check(engine05E.Configure(moodTune05E,1500),"apply defaults in session");
Check(engine05E.Enabled && engine05E.AmbientInfluence && engine05E.Weight(CapriMood.Happy)==27,"tuning retains state and applies old decay");
Check(engine05E.LocalEventCount==2,"tuning retains count");
engine05E.Tick(3499);
Check(engine05E.Weight(CapriMood.Happy)==27,"new decay not retroactive");
engine05E.Tick(3500);
Check(engine05E.Weight(CapriMood.Happy)==26,"new decay timing");
Check(!engine05E.Configure(moodTune05E with {Sensitivity=201},3500) && engine05E.Tuning==moodTune05E,"invalid tuning no mutation");
engine05E.SetEnabled(false,3500);
Check(!engine05E.AmbientInfluence && engine05E.Tuning==moodTune05E,"off keeps tuning");
var inactiveMood05E=new CapriMoodEngine();
inactiveMood05E.Initialize(moodCustom05E,false,0);
Check(!inactiveMood05E.Enabled && inactiveMood05E.Tuning==moodCustom05E,"startup identity gate");
var defaultMood05E=new CapriMoodEngine();
defaultMood05E.Initialize(moodTune05E,true,0);
Check(!defaultMood05E.Enabled,"default startup off");
string moodPrefRoot05E=System.IO.Path.Combine(System.IO.Path.GetTempPath(),"capri-mood-smoke-"+Guid.NewGuid().ToString("N"));
try
{
    Check(CapriMoodTuning.Load(moodPrefRoot05E)==moodTune05E,"missing file defaults");
    Check(CapriMoodTuning.Save(moodPrefRoot05E,moodCustom05E),"save local preferences");
    Check(CapriMoodTuning.Load(moodPrefRoot05E)==moodCustom05E,"load local preferences");
    Check(System.IO.File.ReadAllText(CapriMoodTuning.PathFor(moodPrefRoot05E))==moodCustom05E.Format(),"only tuning persisted");
    Check(!CapriMoodTuning.Save(moodPrefRoot05E,moodCustom05E with {PatBoost=101}) &&
        CapriMoodTuning.Load(moodPrefRoot05E)==moodCustom05E,"invalid save preserves file");
    System.IO.File.WriteAllText(CapriMoodTuning.PathFor(moodPrefRoot05E),new string('0',97));
    Check(CapriMoodTuning.Load(moodPrefRoot05E)==moodTune05E,"oversize fallback");
    System.IO.File.WriteAllText(CapriMoodTuning.PathFor(moodPrefRoot05E),"bad");
    Check(CapriMoodTuning.Load(moodPrefRoot05E)==moodTune05E,"corrupt fallback");
}
finally { if(System.IO.Directory.Exists(moodPrefRoot05E)) System.IO.Directory.Delete(moodPrefRoot05E,true); }
Console.WriteLine($"AIE-05E mood customization: {passed}/{passed} PASS");

var moodFinal05F=new CapriMoodEngine();
var moodDefault05F=CapriMoodTuning.Default;
var moodCustom05F=moodDefault05F with {StartupEnabled=true,AmbientEnabled=false,DecayIntervalMs=500,EventCooldownMs=1000};
Check(moodFinal05F.LifecycleIssue(false)=="","fresh inactive engine healthy");
Check(moodFinal05F.HealthSnapshot(false).Contains("Mood lifecycle: OK"),"read only inactive diagnostic");
moodFinal05F.Initialize(moodCustom05F,true,0);
Check(moodFinal05F.LifecycleIssue(true)=="","active startup healthy");
Check(moodFinal05F.LifecycleIssue(false)=="inactive-session","detect invalid identity");
Check(moodFinal05F.ApplyLocal(CapriMoodEvent.AcceptedPat,750),"local event after startup");
Check(moodFinal05F.LifecycleIssue(true)=="","accepted local state healthy");
Check(!moodFinal05F.Configure(moodDefault05F,600),"configuration cannot predate admitted event");
Check(moodFinal05F.Tuning==moodCustom05F,"backward time preserves tuning");
Check(moodFinal05F.SaveConfiguration(null,moodDefault05F,800)=="SAVE_FAILED","no persistence path");
Check(moodFinal05F.Tuning==moodCustom05F && moodFinal05F.LocalEventCount==1 &&
    moodFinal05F.Weight(CapriMood.Happy)==40,"failed write preserves live state");
string moodFinalRoot05F=System.IO.Path.Combine(System.IO.Path.GetTempPath(),"capri-mood-final-"+Guid.NewGuid().ToString("N"));
try
{
    Check(moodFinal05F.SaveConfiguration(moodFinalRoot05F,moodDefault05F,600)=="INVALID","reject clock before writing");
    Check(!System.IO.File.Exists(CapriMoodTuning.PathFor(moodFinalRoot05F)),"invalid request does not create file");
    Check(moodFinal05F.SaveConfiguration(moodFinalRoot05F,moodDefault05F,800)=="SAVED","valid configuration saved");
    Check(moodFinal05F.Tuning==CapriMoodTuning.Load(moodFinalRoot05F),"disk runtime agreement");
    Check(moodFinal05F.Enabled && moodFinal05F.LocalEventCount==1 && moodFinal05F.AmbientInfluence,"save retains session");
    Check(moodFinal05F.SaveConfiguration(moodFinalRoot05F,moodCustom05F with {Sensitivity=201},900)=="INVALID","invalid tuning rejected before write");
    Check(CapriMoodTuning.Load(moodFinalRoot05F)==moodDefault05F && moodFinal05F.Tuning==moodDefault05F,"invalid save preserves both");
    Check(moodFinal05F.HealthSnapshot(true).Contains("Ambient bias=ON"),"diagnostic effective ambient");
    moodFinal05F.ReconcileSession(false,1000);
    Check(moodFinal05F.LifecycleIssue(false)=="" && !moodFinal05F.Enabled && moodFinal05F.LocalEventCount==0,"identity loss clears state");
    Check(CapriMoodTuning.Load(moodFinalRoot05F)==moodDefault05F,"identity loss does not write preferences");
    moodFinal05F.ReconcileSession(true,1001);
    Check(!moodFinal05F.Enabled,"return does not reenable");
    moodFinal05F.SetEnabled(true,1002);
    Check(moodFinal05F.Preview(CapriMood.Playful,1002) && moodFinal05F.LifecycleIssue(true)=="","preview healthy");
    moodFinal05F.Reset(1003);
    Check(moodFinal05F.Enabled && moodFinal05F.Dominant==CapriMood.Calm && moodFinal05F.LifecycleIssue(true)=="","reset healthy");
    moodFinal05F.SetEnabled(false,1004);
    Check(moodFinal05F.LifecycleIssue(false)=="" && moodFinal05F.HealthSnapshot(false).Contains("Mood=OFF"),"shutdown cleanup");
}
finally { if(System.IO.Directory.Exists(moodFinalRoot05F)) System.IO.Directory.Delete(moodFinalRoot05F,true); }
Console.WriteLine($"AIE-05F mood lifecycle finalization: {passed}/{passed} PASS");

var mischief06A=new CapriMischiefScheduler();
Check(!mischief06A.Enabled && mischief06A.Active==CapriMischiefEvent.None,"default off");
mischief06A.Tick(0,CapriMischiefMode.Body,true,0,0);
Check(mischief06A.DueAt==-1,"off cannot schedule");
Check(!CapriMischiefScheduler.InputQuiet(false,10000,0),"unknown input blocked");
Check(!CapriMischiefScheduler.InputQuiet(true,4999,0),"recent input blocked");
Check(CapriMischiefScheduler.InputQuiet(true,5000,0),"idle boundary");
Check(CapriMischiefScheduler.InputQuiet(true,3000,uint.MaxValue-3000),"native tick wrap");
Check(CapriMischiefScheduler.Choose(CapriMischiefMode.None,0)==CapriMischiefEvent.None,"unsupported mode");
Check(CapriMischiefScheduler.Choose(CapriMischiefMode.Body,2)==CapriMischiefEvent.Hop,"body hop");
Check(CapriMischiefScheduler.Choose(CapriMischiefMode.Face,1)==CapriMischiefEvent.Peek,"face peek");
Check(CapriMischiefScheduler.Choose(CapriMischiefMode.Face,2)==CapriMischiefEvent.FakeCursor,"face fake cursor");
mischief06A.SetEnabled(true,0);
mischief06A.Tick(0,CapriMischiefMode.Body,true,0,0);
Check(mischief06A.DueAt==15000,"minimum wait");
mischief06A.Tick(14999,CapriMischiefMode.Body,true,0,0);
Check(mischief06A.Active==CapriMischiefEvent.None,"not early");
mischief06A.Tick(15000,CapriMischiefMode.Body,true,0,0);
Check(mischief06A.Active==CapriMischiefEvent.CursorTeleport && mischief06A.Selections==1,"shadow choice");
Check(mischief06A.ActiveUntil==18000,"bounded lease");
mischief06A.Tick(16000,CapriMischiefMode.Body,true,0,3);
Check(mischief06A.Selections==1 && mischief06A.Active==CapriMischiefEvent.CursorTeleport,"no overlap");
mischief06A.Tick(17000,CapriMischiefMode.Body,false,0,0);
Check(mischief06A.Active==CapriMischiefEvent.None && mischief06A.CooldownUntil==47000,"activity cancels lease");
mischief06A.Tick(46999,CapriMischiefMode.Body,true,0,0);
Check(mischief06A.DueAt==-1,"cooldown");
mischief06A.Tick(47000,CapriMischiefMode.Body,true,99999,0);
Check(mischief06A.DueAt==77000,"maximum wait clamped");
mischief06A.Tick(76000,CapriMischiefMode.Body,false,0,0);
Check(mischief06A.DueAt==-1,"blocked discards pending wait");
mischief06A.Tick(77000,CapriMischiefMode.Face,true,0,2);
Check(mischief06A.DueAt==92000,"fresh wait for face");
mischief06A.Tick(92000,CapriMischiefMode.Face,true,0,2);
Check(mischief06A.LastChoice==CapriMischiefEvent.FakeCursor && mischief06A.Selections==2,"face selection");
mischief06A.Tick(91000,CapriMischiefMode.Body,true,0,0);
Check(mischief06A.Active==CapriMischiefEvent.FakeCursor,"backward clock ignored");
mischief06A.Tick(95000,CapriMischiefMode.Face,true,0,0);
Check(mischief06A.Active==CapriMischiefEvent.None && mischief06A.CooldownUntil==125000,"expiry");
mischief06A.Cancel(96000,"recall");
Check(mischief06A.CooldownUntil==126000 && mischief06A.Reason=="recall","manual recall cancel");
mischief06A.Tick(126000,CapriMischiefMode.Face,true,0,1);
mischief06A.Tick(141000,CapriMischiefMode.Face,true,0,1);
mischief06A.Tick(141001,CapriMischiefMode.Body,true,0,0);
Check(mischief06A.Active==CapriMischiefEvent.None && mischief06A.CooldownUntil==171001,"mode change cancels");
Check(mischief06A.Snapshot().Contains("tanpa efek / aksi desktop"),"shadow disclosure");
mischief06A.SetEnabled(false,141002);
Check(!mischief06A.Enabled && mischief06A.Selections==0 && mischief06A.DueAt==-1,"off clears");
mischief06A.SetEnabled(true,141003);
mischief06A.Tick(141003,CapriMischiefMode.None,true,0,0);
Check(mischief06A.DueAt==-1 && mischief06A.Active==CapriMischiefEvent.None,"possession excluded");
Check(!CapriMischiefScheduler.InputQuiet(true,1000,1001),"future input timestamp blocked");
Console.WriteLine($"AIE-06A random interaction foundation: {passed}/{passed} PASS");

var mischiefTune06A2=CapriMischiefTuning.Default;
Check(mischiefTune06A2.Valid && mischiefTune06A2.Mask==63,"default tuning");
Check(CapriMischiefTuning.TryParse(mischiefTune06A2.Format(),out var parsedMischief06A2) && parsedMischief06A2==mischiefTune06A2,"default roundtrip");
var customMischief06A2=new CapriMischiefTuning(5,5,5,10,1);
Check(CapriMischiefTuning.TryParse(customMischief06A2.Format(),out parsedMischief06A2) && parsedMischief06A2==customMischief06A2,"custom roundtrip");
foreach(string invalidMischief06A2 in new[]{"","4,5,5,5,63","5,4,5,5,63","5,121,5,5,63","5,5,4,5,63","5,5,121,5,63",
    "5,5,5,4,63","5,5,5,31,63","5,5,5,5,512","5,5,5,5,-1","5,5,5,5","5,5,5,5,63,1"})
    Check(!CapriMischiefTuning.TryParse(invalidMischief06A2,out var badMischief06A2) && badMischief06A2==mischiefTune06A2,"invalid tuning");
Check(CapriMischiefScheduler.Choose(CapriMischiefMode.Body,11,customMischief06A2)==CapriMischiefEvent.CursorTeleport,"body mask");
Check(CapriMischiefScheduler.Choose(CapriMischiefMode.Face,11,customMischief06A2)==CapriMischiefEvent.CursorTeleport,"face mask");
Check(CapriMischiefScheduler.Choose(CapriMischiefMode.Body,0,customMischief06A2 with {Mask=4})==CapriMischiefEvent.Peek,"AIE-06C Body peek now supported");
Check(CapriMischiefScheduler.Choose(CapriMischiefMode.Face,0,customMischief06A2 with {Mask=0})==CapriMischiefEvent.None,"all off");
Check(!CapriMischiefScheduler.InputQuiet(true,9999,0,10000) && CapriMischiefScheduler.InputQuiet(true,10000,0,10000),"custom idle");
Check(!CapriMischiefScheduler.InputQuiet(true,30000,0,0),"invalid idle blocked");
Check(CapriMischiefScheduler.Preview(customMischief06A2,CapriMischiefMode.Body,CapriMischiefEvent.CursorTeleport)=="PREVIEW_OK","direct preview");
Check(CapriMischiefScheduler.Preview(customMischief06A2,CapriMischiefMode.Face,CapriMischiefEvent.CursorChase)=="UNSUPPORTED","preview incompatible mode");
Check(CapriMischiefScheduler.Preview(customMischief06A2,CapriMischiefMode.Face,CapriMischiefEvent.Peek)=="DISABLED","preview disabled");
var tuneEngine06A2=new CapriMischiefScheduler();
Check(tuneEngine06A2.Configure(customMischief06A2,0) && !tuneEngine06A2.Enabled,"configure off");
tuneEngine06A2.SetEnabled(true,0);
tuneEngine06A2.Tick(0,CapriMischiefMode.Body,true,99999,0);
Check(tuneEngine06A2.DueAt==5000,"fixed wait");
tuneEngine06A2.Tick(5000,CapriMischiefMode.Body,true,0,0);
Check(tuneEngine06A2.Active==CapriMischiefEvent.CursorTeleport && tuneEngine06A2.Selections==1,"configured selection");
Check(CapriMischiefScheduler.Preview(customMischief06A2,CapriMischiefMode.Face,CapriMischiefEvent.CursorTeleport)=="PREVIEW_OK" &&
    tuneEngine06A2.Selections==1 && tuneEngine06A2.Active==CapriMischiefEvent.CursorTeleport,"preview isolation");
Check(tuneEngine06A2.Configure(customMischief06A2 with {Mask=0},5001) && tuneEngine06A2.Active==CapriMischiefEvent.None &&
    tuneEngine06A2.CooldownUntil==10001,"changed tuning cancels");
tuneEngine06A2.Tick(10001,CapriMischiefMode.Body,true,0,0);
Check(tuneEngine06A2.DueAt==-1,"disabled all prevents wait");
Check(tuneEngine06A2.SaveConfiguration(null,customMischief06A2,10002)=="SAVE_FAILED" && tuneEngine06A2.Tuning.Mask==0,"failed save retains");
string mischiefRoot06A2=System.IO.Path.Combine(System.IO.Path.GetTempPath(),"capri-mischief-"+Guid.NewGuid().ToString("N"));
try
{
    Check(CapriMischiefTuning.Load(mischiefRoot06A2)==mischiefTune06A2,"missing defaults");
    Check(tuneEngine06A2.SaveConfiguration(mischiefRoot06A2,customMischief06A2,10002)=="SAVED","save");
    Check(CapriMischiefTuning.Load(mischiefRoot06A2)==tuneEngine06A2.Tuning,"disk runtime agreement");
    Check(System.IO.File.ReadAllText(CapriMischiefTuning.PathFor(mischiefRoot06A2))==customMischief06A2.Format(),"preferences only");
    Check(tuneEngine06A2.SaveConfiguration(mischiefRoot06A2,customMischief06A2 with {Mask=512},10003)=="INVALID","invalid save");
    Check(CapriMischiefTuning.Load(mischiefRoot06A2)==customMischief06A2,"invalid save preserves");
    System.IO.File.WriteAllText(CapriMischiefTuning.PathFor(mischiefRoot06A2),new string('0',49));
    Check(CapriMischiefTuning.Load(mischiefRoot06A2)==mischiefTune06A2,"oversize fallback");
}
finally {if(System.IO.Directory.Exists(mischiefRoot06A2)) System.IO.Directory.Delete(mischiefRoot06A2,true);}
Console.WriteLine($"AIE-06A2 mischief settings and preview: {passed}/{passed} PASS");

Check(CapriMischiefCursorPolicy.Supports(CapriMischiefMode.Body,CapriMischiefEvent.CursorTeleport),"body teleport cue");
Check(CapriMischiefCursorPolicy.Supports(CapriMischiefMode.Face,CapriMischiefEvent.CursorTeleport),"face teleport cue");
Check(CapriMischiefCursorPolicy.Supports(CapriMischiefMode.Body,CapriMischiefEvent.CursorChase),"body chase cue");
Check(!CapriMischiefCursorPolicy.Supports(CapriMischiefMode.Face,CapriMischiefEvent.CursorChase),"face chase unsupported");
Check(!CapriMischiefCursorPolicy.Supports(CapriMischiefMode.Body,CapriMischiefEvent.Hop),"hop stays shadow");
Check(!CapriMischiefCursorPolicy.Supports(CapriMischiefMode.None,CapriMischiefEvent.CursorTeleport),"hidden blocked");
Check(CapriMischiefCursorPolicy.WithinLease(0) && CapriMischiefCursorPolicy.WithinLease(1799),"cue duration");
Check(!CapriMischiefCursorPolicy.WithinLease(-1) && !CapriMischiefCursorPolicy.WithinLease(1800),"cue expiry");
Check(CapriMischiefCursorPolicy.ClampOrigin(-2000,-1920,0,144)==-1920,"negative monitor clamp");
Check(CapriMischiefCursorPolicy.ClampOrigin(1900,0,1920,144)==1776,"right edge clamp");
Check(CapriMischiefCursorPolicy.ClampOrigin(40,10,50,144)==10,"undersized working area");
Check(CapriMischiefCursorPolicy.MayContinue(true,true,true,false,false,false),"manual preview independent");
Check(!CapriMischiefCursorPolicy.MayContinue(true,true,false,false,false,false),"closed settings cancel");
Check(!CapriMischiefCursorPolicy.MayContinue(false,true,true,false,false,false),"preview safety guard");
Check(CapriMischiefCursorPolicy.MayContinue(true,false,false,true,true,true),"automatic admitted");
Check(!CapriMischiefCursorPolicy.MayContinue(true,false,false,true,true,false),"input cancels automatic");
Check(!CapriMischiefCursorPolicy.MayContinue(true,false,false,false,true,true),"OFF cancels automatic");
Check(!CapriMischiefCursorPolicy.MayContinue(true,false,false,true,false,true),"lease lost");
Check(!CapriMischiefCursorPolicy.MayContinue(true,false,true,true,true,true),"settings blocks automatic");
Console.WriteLine($"AIE-06B1 native cursor cue policy: {passed}/{passed} PASS");

Check(CapriMischiefCursorPolicy.PreviewBlock(true,true,false,false,false,false)=="","isolated preview admitted");
Check(CapriMischiefCursorPolicy.PreviewBlock(false,true,false,false,false,false)=="CAPRI_INACTIVE","preview session required");
Check(CapriMischiefCursorPolicy.PreviewBlock(true,false,false,false,false,false)=="SETTINGS_CLOSED","preview settings required");
Check(CapriMischiefCursorPolicy.PreviewBlock(true,true,true,false,false,false)=="VOICE_BUSY","preview voice guard");
Check(CapriMischiefCursorPolicy.PreviewBlock(true,true,false,true,false,false)=="GESTURE_ACTIVE","preview gesture guard");
Check(CapriMischiefCursorPolicy.PreviewBlock(true,true,false,false,true,false)=="DESKTOP_TASK_ACTIVE","preview task guard");
Check(CapriMischiefCursorPolicy.PreviewBlock(true,true,false,false,false,true)=="DRAGGING","preview drag guard");
Console.WriteLine($"AIE-06B1.1 isolated visual preview: {passed}/{passed} PASS");


var work06B2=new System.Drawing.Rectangle(0,0,1000,700);
var body06B2=new System.Drawing.Size(120,220);
var pointer06B2=new System.Drawing.Point(500,350);
var empty06B2=System.Drawing.Rectangle.Empty;
Check(CapriMischiefLandingPolicy.TryLanding(work06B2,body06B2,pointer06B2,empty06B2,empty06B2,out var landing06B2) && landing06B2.X==533,"right pointer gap");
Check(work06B2.Contains(new System.Drawing.Rectangle(landing06B2,body06B2)),"whole avatar on screen");
Check(CapriMischiefLandingPolicy.TryLanding(work06B2,body06B2,new System.Drawing.Point(999,350),empty06B2,empty06B2,out landing06B2) && landing06B2.X==847,"right edge fallback");
Check(CapriMischiefLandingPolicy.TryLanding(work06B2,body06B2,new System.Drawing.Point(0,0),empty06B2,empty06B2,out landing06B2),"corner clamp");
Check(CapriMischiefLandingPolicy.TryLanding(new System.Drawing.Rectangle(-1000,0,1000,700),body06B2,new System.Drawing.Point(-500,350),empty06B2,empty06B2,out landing06B2) && landing06B2.X==-467,"negative monitor");
Check(!CapriMischiefLandingPolicy.TryLanding(work06B2,new System.Drawing.Size(1001,1),pointer06B2,empty06B2,empty06B2,out _),"oversized blocked");
Check(!CapriMischiefLandingPolicy.TryLanding(work06B2,System.Drawing.Size.Empty,pointer06B2,empty06B2,empty06B2,out _),"empty avatar blocked");
Check(!CapriMischiefLandingPolicy.TryLanding(work06B2,body06B2,new System.Drawing.Point(-1,0),empty06B2,empty06B2,out _),"pointer outside work");
Check(!CapriMischiefLandingPolicy.TryLanding(work06B2,body06B2,pointer06B2,work06B2,empty06B2,out _),"dock blocks all");
Check(!CapriMischiefLandingPolicy.TryLanding(work06B2,body06B2,pointer06B2,empty06B2,work06B2,out _),"pointer in settings blocked");
Check(CapriMischiefLandingPolicy.TryLanding(work06B2,body06B2,pointer06B2,new System.Drawing.Rectangle(533,240,120,220),empty06B2,out landing06B2) && landing06B2.X==348,"dock alternative");
Check(CapriMischiefLandingPolicy.PreviewDelayMs==1500,"explicit target delay");
Console.WriteLine($"AIE-06B2A actual avatar landing policy: {passed}/{passed} PASS");


Check(CapriMischiefMotionPolicy.FaceAlpha(-1)==255,"face fade clamps before start");
Check(CapriMischiefMotionPolicy.FaceAlpha(0)==255,"face departure opaque");
Check(CapriMischiefMotionPolicy.FaceAlpha(150)==128,"face fade halfway out");
Check(CapriMischiefMotionPolicy.FaceAlpha(300)==0,"face midpoint invisible");
Check(CapriMischiefMotionPolicy.FaceAlpha(450)==128,"face fade halfway in");
Check(CapriMischiefMotionPolicy.FaceAlpha(600)==255,"face arrival opaque");
Check(CapriMischiefMotionPolicy.FaceAlpha(10000)==255,"face fade clamps after end");
var from06BFull=new System.Drawing.Point(10,20);
var to06BFull=new System.Drawing.Point(110,20);
Check(CapriMischiefMotionPolicy.Step(from06BFull,to06BFull,12)==new System.Drawing.Point(22,20),"bounded horizontal chase");
Check(CapriMischiefMotionPolicy.Step(to06BFull,from06BFull,12)==new System.Drawing.Point(98,20),"bounded reverse chase");
Check(CapriMischiefMotionPolicy.Step(from06BFull,new System.Drawing.Point(10,120),12)==new System.Drawing.Point(10,32),"bounded vertical chase");
Check(CapriMischiefMotionPolicy.Step(from06BFull,new System.Drawing.Point(13,24),12)==new System.Drawing.Point(13,24),"no overshoot");
Check(CapriMischiefMotionPolicy.Step(from06BFull,to06BFull,0)==from06BFull,"zero movement");
Check(CapriMischiefMotionPolicy.Step(from06BFull,from06BFull,12)==from06BFull,"stable target");
var safe06BFull=new System.Drawing.Rectangle(533,240,120,220);
Check(CapriMischiefMotionPolicy.Safe(work06B2,safe06BFull,pointer06B2,empty06B2,empty06B2),"safe cursor clearance");
Check(!CapriMischiefMotionPolicy.Safe(work06B2,new System.Drawing.Rectangle(532,240,120,220),pointer06B2,empty06B2,empty06B2),"unsafe pointer clearance");
Check(!CapriMischiefMotionPolicy.Safe(work06B2,new System.Drawing.Rectangle(950,240,120,220),pointer06B2,empty06B2,empty06B2),"offscreen path");
Check(!CapriMischiefMotionPolicy.Safe(work06B2,safe06BFull,pointer06B2,safe06BFull,empty06B2),"dock obstruction");
Check(!CapriMischiefMotionPolicy.Safe(work06B2,safe06BFull,pointer06B2,empty06B2,safe06BFull),"settings obstruction");
Check(!CapriMischiefMotionPolicy.Safe(work06B2,empty06B2,pointer06B2,empty06B2,empty06B2),"empty surface");
Check(CapriMischiefMotionPolicy.AutoAllowed(true,false,true,true),"auto movement admitted");
Check(!CapriMischiefMotionPolicy.AutoAllowed(false,false,true,true),"auto disabled");
Check(!CapriMischiefMotionPolicy.AutoAllowed(true,true,true,true),"auto settings open");
Check(!CapriMischiefMotionPolicy.AutoAllowed(true,false,false,true),"auto input cancels");
Check(!CapriMischiefMotionPolicy.AutoAllowed(true,false,true,false),"auto lease lost");
Check(CapriMischiefMotionPolicy.FaceMs==600 && CapriMischiefMotionPolicy.ChaseMs==1800,"bounded presentation durations");
Console.WriteLine($"AIE-06B2 full cursor interaction policy: {passed}/{passed} PASS");


Check(CapriMischiefMotionPolicy.ProjectionAlpha(-1)==((byte)255,(byte)0),"projection before start");
Check(CapriMischiefMotionPolicy.ProjectionAlpha(0)==((byte)255,(byte)0),"home initially visible");
Check(CapriMischiefMotionPolicy.ProjectionAlpha(150)==((byte)127,(byte)128),"projection crossfade out");
Check(CapriMischiefMotionPolicy.ProjectionAlpha(300)==((byte)0,(byte)255),"projection fully visible");
Check(CapriMischiefMotionPolicy.ProjectionAlpha(750)==((byte)0,(byte)255),"projection hold");
Check(CapriMischiefMotionPolicy.ProjectionAlpha(1200)==((byte)0,(byte)255),"projection return begins");
Check(CapriMischiefMotionPolicy.ProjectionAlpha(1350)==((byte)127,(byte)128),"projection return crossfade");
Check(CapriMischiefMotionPolicy.ProjectionAlpha(1500)==((byte)255,(byte)0),"home restored");
Check(CapriMischiefMotionPolicy.ProjectionAlpha(99999)==((byte)255,(byte)0),"projection expired");
var fixedHome06B=new System.Drawing.Rectangle(533,240,120,220);
var fixedEcho06B=new System.Drawing.Rectangle(348,240,120,220);
Check(CapriMischiefMotionPolicy.ProjectionAllowed(fixedHome06B,fixedEcho06B),"detached projection");
Check(!CapriMischiefMotionPolicy.ProjectionAllowed(fixedHome06B,fixedHome06B),"no duplicate home");
Check(!CapriMischiefMotionPolicy.ProjectionAllowed(fixedHome06B,new System.Drawing.Rectangle(600,240,120,220)),"partial overlap rejected");
Check(!CapriMischiefMotionPolicy.ProjectionAllowed(fixedHome06B,new System.Drawing.Rectangle(348,240,60,110)),"projection preserves size");
Check(!CapriMischiefMotionPolicy.ProjectionAllowed(System.Drawing.Rectangle.Empty,System.Drawing.Rectangle.Empty),"invalid anchor rejected");
Check(CapriMischiefLandingPolicy.TryLanding(work06B2,body06B2,pointer06B2,empty06B2,empty06B2,out var fixedLanding06B,fixedHome06B) && fixedLanding06B==fixedEcho06B.Location,"alternate destination excludes home");
Check(!CapriMischiefLandingPolicy.TryLanding(work06B2,body06B2,pointer06B2,empty06B2,empty06B2,out _,work06B2),"no projection if all destinations overlap anchor");
Check(CapriMischiefMotionPolicy.ProjectionMs<CapriMischiefScheduler.LeaseMs,"projection within scheduler lease");
Console.WriteLine($"AIE-06B fixed face anchor projection: {passed}/{passed} PASS");


Check(CapriMischiefPeekPolicy.Supports(CapriMischiefMode.Body),"body peek supported");
Check(CapriMischiefPeekPolicy.Supports(CapriMischiefMode.Face),"face peek supported");
Check(!CapriMischiefPeekPolicy.Supports(CapriMischiefMode.None),"hidden/possessed excluded");
Check(CapriMischiefScheduler.Supports(CapriMischiefMode.Body,CapriMischiefEvent.Peek),"body scheduler peek");
Check(CapriMischiefScheduler.Preview(customMischief06A2 with {Mask=4},CapriMischiefMode.Body,CapriMischiefEvent.Peek)=="PREVIEW_OK","body isolated peek");
Check(CapriMischiefScheduler.Preview(customMischief06A2 with {Mask=4},CapriMischiefMode.Face,CapriMischiefEvent.Peek)=="PREVIEW_OK","face isolated peek");
Check(CapriMischiefScheduler.Preview(customMischief06A2,CapriMischiefMode.Body,CapriMischiefEvent.Peek)=="DISABLED","saved toggle respected");
Check(CapriMischiefPeekPolicy.Reveal(-1)==0 && CapriMischiefPeekPolicy.Reveal(0)==0,"initial hidden projection");
Check(CapriMischiefPeekPolicy.Reveal(200)==.5,"half reveal");
Check(CapriMischiefPeekPolicy.Reveal(400)==1 && CapriMischiefPeekPolicy.Reveal(1200)==1,"peek hold");
Check(CapriMischiefPeekPolicy.Reveal(2200)==.5,"retreat");
Check(CapriMischiefPeekPolicy.Reveal(2400)==0 && CapriMischiefPeekPolicy.Reveal(3000)==0,"expired projection");
Check(CapriMischiefPeekPolicy.HomeAlpha(0)==255 && CapriMischiefPeekPolicy.HomeAlpha(1200)==0,"local hide");
Check(CapriMischiefPeekPolicy.HomeAlpha(2400)==255,"local return");
var peekSize06C=new System.Drawing.Size(100,100);
Check(CapriMischiefPeekPolicy.Clip(peekSize06C,CapriPeekEdge.Left,400)==new System.Drawing.Rectangle(0,0,65,100),"left clip");
Check(CapriMischiefPeekPolicy.Clip(peekSize06C,CapriPeekEdge.Right,400)==new System.Drawing.Rectangle(35,0,65,100),"right clip");
Check(CapriMischiefPeekPolicy.Clip(peekSize06C,CapriPeekEdge.Top,400)==new System.Drawing.Rectangle(0,0,100,65),"top clip");
Check(CapriMischiefPeekPolicy.Clip(peekSize06C,CapriPeekEdge.Bottom,400)==new System.Drawing.Rectangle(0,35,100,65),"bottom clip");
Check(CapriMischiefPeekPolicy.Clip(peekSize06C,CapriPeekEdge.Right,2400).Width==0,"clip disappears");
var peekWork06C=new System.Drawing.Rectangle(0,0,1000,800);
var peekHome06C=new System.Drawing.Rectangle(450,350,100,100);
var peekCursor06C=new System.Drawing.Point(800,700);
Check(CapriMischiefPeekPolicy.TryTarget(peekWork06C,peekWork06C,peekSize06C,peekHome06C,empty06B2,empty06B2,peekCursor06C,0,out var peekTarget06C,out var peekEdge06C) &&
    peekTarget06C==new System.Drawing.Rectangle(0,350,100,100) && peekEdge06C==CapriPeekEdge.Left,"screen edge target");
Check(CapriMischiefPeekPolicy.TryTarget(peekWork06C,new System.Drawing.Rectangle(200,100,400,300),peekSize06C,peekHome06C,empty06B2,empty06B2,peekCursor06C,2,out peekTarget06C,out peekEdge06C) &&
    peekTarget06C==new System.Drawing.Rectangle(350,100,100,100),"window edge target");
Check(!CapriMischiefPeekPolicy.TryTarget(peekWork06C,new System.Drawing.Rectangle(0,0,50,50),peekSize06C,peekHome06C,empty06B2,empty06B2,peekCursor06C,0,out _,out _),"small window blocked");
Check(!CapriMischiefPeekPolicy.TryTarget(peekWork06C,peekWork06C,peekSize06C,peekWork06C,empty06B2,empty06B2,peekCursor06C,0,out _,out _),"home overlap blocked");
Check(!CapriMischiefPeekPolicy.TryTarget(peekWork06C,peekWork06C,peekSize06C,peekHome06C,empty06B2,peekWork06C,peekCursor06C,0,out _,out _),"settings obstruction");
Check(CapriMischiefPeekPolicy.TryTarget(peekWork06C,peekWork06C,peekSize06C,peekHome06C,new System.Drawing.Rectangle(0,350,100,100),empty06B2,peekCursor06C,0,out peekTarget06C,out peekEdge06C) &&
    peekEdge06C==CapriPeekEdge.Right,"blocked edge fallback");
Check(CapriMischiefPeekPolicy.DurationMs<CapriMischiefScheduler.LeaseMs,"bounded peek lease");
Console.WriteLine($"AIE-06C peek hide and fixed anchor policy: {passed}/{passed} PASS");


Check(CapriMischiefTuning.Default.Mask==63,"legacy defaults retained");
Check(CapriMischiefTuning.TryParse("5,5,5,5,255",out var tune06D) && tune06D.Mask==255,"expanded mask roundtrip");
Check(CapriMischiefTuning.TryParse("5,5,5,5,64",out var cloneTune06D) && cloneTune06D.Allows(CapriMischiefEvent.Clone),"clone bit");
Check(CapriMischiefTuning.TryParse("5,5,5,5,128",out var glitchTune06D) && glitchTune06D.Allows(CapriMischiefEvent.Glitch),"glitch bit");
Check(!CapriMischiefTuning.TryParse("5,5,5,5,512",out _),"upper mask bound");
Check(!CapriMischiefTuning.Default.Allows(CapriMischiefEvent.Clone) && !CapriMischiefTuning.Default.Allows(CapriMischiefEvent.Glitch),"new clone and glitch opt in");
foreach(var mode06D in new[]{CapriMischiefMode.Body,CapriMischiefMode.Face})
{
    Check(CapriMischiefIllusionPolicy.Supports(mode06D,CapriMischiefEvent.FakeCursor),"fake cursor mode");
    Check(CapriMischiefScheduler.Preview(tune06D with {Mask=8},mode06D,CapriMischiefEvent.FakeCursor)=="PREVIEW_OK","fake cursor dispatch");
    Check(CapriMischiefScheduler.Preview(cloneTune06D,mode06D,CapriMischiefEvent.Clone)=="PREVIEW_OK","clone dispatch");
    Check(CapriMischiefScheduler.Preview(glitchTune06D,mode06D,CapriMischiefEvent.Glitch)=="PREVIEW_OK","glitch dispatch");
}
Check(!CapriMischiefIllusionPolicy.Supports(CapriMischiefMode.None,CapriMischiefEvent.Clone),"hidden mode blocked");
Check(!CapriMischiefIllusionPolicy.IsIllusion(CapriMischiefEvent.CursorTeleport),"teleport retains prior policy");
Check(CapriMischiefIllusionPolicy.Alpha(-1)==0 && CapriMischiefIllusionPolicy.Alpha(0)==0,"initial alpha");
Check(CapriMischiefIllusionPolicy.Alpha(175)==128,"fade in");
Check(CapriMischiefIllusionPolicy.Alpha(350)==255 && CapriMischiefIllusionPolicy.Alpha(1100)==255,"hold alpha");
Check(CapriMischiefIllusionPolicy.Alpha(2025)==128,"fade out");
Check(CapriMischiefIllusionPolicy.Alpha(2200)==0 && CapriMischiefIllusionPolicy.Alpha(5000)==0,"expiry alpha");
Check(CapriMischiefIllusionPolicy.FakeOffset(0)==new System.Drawing.Point(8,20),"fake cursor start");
Check(CapriMischiefIllusionPolicy.FakeOffset(2200)==new System.Drawing.Point(72,20),"fake cursor end");
Check(CapriMischiefIllusionPolicy.FakeOffset(-1)==CapriMischiefIllusionPolicy.FakeOffset(0),"fake cursor clamps");
var cloneTargets06D=CapriMischiefIllusionPolicy.CloneTargets(peekWork06C,peekHome06C,empty06B2,empty06B2,peekCursor06C,0);
Check(cloneTargets06D.Length==2,"two safe clones");
Check(!cloneTargets06D[0].IntersectsWith(cloneTargets06D[1]),"no clone overlap");
Check(Array.TrueForAll(cloneTargets06D,t=>!t.IntersectsWith(peekHome06C) && peekWork06C.Contains(t)),"clone anchors remain separate");
Check(CapriMischiefIllusionPolicy.CloneTargets(peekWork06C,peekHome06C,peekWork06C,empty06B2,peekCursor06C,0).Length==0,"obstructed clone blocked");
Check(CapriMischiefIllusionPolicy.SafeTarget(CapriMischiefEvent.Glitch,peekWork06C,peekHome06C,peekHome06C,peekCursor06C,empty06B2,empty06B2),"local glitch allowed");
Check(!CapriMischiefIllusionPolicy.SafeTarget(CapriMischiefEvent.Clone,peekWork06C,peekHome06C,peekHome06C,peekCursor06C,empty06B2,empty06B2),"clone cannot occupy home");
Check(!CapriMischiefIllusionPolicy.SafeTarget(CapriMischiefEvent.Glitch,peekWork06C,peekHome06C,cloneTargets06D[0],peekCursor06C,empty06B2,empty06B2),"glitch must be local");
Check(!CapriMischiefIllusionPolicy.SafeTarget(CapriMischiefEvent.FakeCursor,peekWork06C,peekHome06C,cloneTargets06D[0],cloneTargets06D[0].Location,empty06B2,empty06B2),"pointer clearance");
Check(Math.Abs(CapriMischiefIllusionPolicy.BandOffset(1,1200))<=5,"bounded band displacement");
Check(CapriMischiefIllusionPolicy.DurationMs<CapriMischiefScheduler.LeaseMs,"bounded visual lease");
Console.WriteLine($"AIE-06D fake cursor clone glitch policy: {passed}/{passed} PASS");


Check(CapriMischiefTuning.TryParse("5,5,5,5,511",out var tune06E) && tune06E.Mask==511,"expanded exploration mask");
Check(CapriMischiefTuning.TryParse("5,5,5,5,256",out var exploreTune06E) && exploreTune06E.Allows(CapriMischiefEvent.Explore),"exploration bit");
Check(!CapriMischiefTuning.Default.Allows(CapriMischiefEvent.Explore),"exploration default off");
Check(!CapriMischiefTuning.TryParse("5,5,5,5,512",out _),"mask upper bound");
Check(CapriMischiefScheduler.Preview(exploreTune06E,CapriMischiefMode.Body,CapriMischiefEvent.Explore)=="PREVIEW_OK","body exploration scheduler");
Check(CapriMischiefScheduler.Preview(exploreTune06E,CapriMischiefMode.Face,CapriMischiefEvent.Explore)=="PREVIEW_OK","face exploration scheduler");
Check(CapriMischiefExplorePolicy.Supports(CapriMischiefMode.Body,CapriMischiefEvent.Hop),"body hop");
Check(CapriMischiefExplorePolicy.Supports(CapriMischiefMode.Body,CapriMischiefEvent.Pose),"body pose");
Check(!CapriMischiefExplorePolicy.Supports(CapriMischiefMode.Face,CapriMischiefEvent.Hop),"face hop excluded");
Check(!CapriMischiefExplorePolicy.Supports(CapriMischiefMode.Face,CapriMischiefEvent.Pose),"face pose excluded");
Check(!CapriMischiefExplorePolicy.Supports(CapriMischiefMode.None,CapriMischiefEvent.Explore),"hidden excluded");
Check(CapriMischiefExplorePolicy.NeedsMovement(CapriMischiefMode.Body,CapriMischiefEvent.Hop),"hop movement permission");
Check(CapriMischiefExplorePolicy.NeedsMovement(CapriMischiefMode.Body,CapriMischiefEvent.Explore),"explore movement permission");
Check(!CapriMischiefExplorePolicy.NeedsMovement(CapriMischiefMode.Body,CapriMischiefEvent.Pose),"pose visual only");
Check(!CapriMischiefExplorePolicy.NeedsMovement(CapriMischiefMode.Face,CapriMischiefEvent.Explore),"face projection visual only");
var hopOrigin06E=peekHome06C.Location;
Check(CapriMischiefExplorePolicy.Hop(hopOrigin06E,-1)==hopOrigin06E,"hop before start");
Check(CapriMischiefExplorePolicy.Hop(hopOrigin06E,0)==hopOrigin06E,"hop start");
Check(CapriMischiefExplorePolicy.Hop(hopOrigin06E,450)==new System.Drawing.Point(hopOrigin06E.X,hopOrigin06E.Y-42),"hop peak");
Check(CapriMischiefExplorePolicy.Hop(hopOrigin06E,900)==hopOrigin06E,"hop returns");
Check(CapriMischiefExplorePolicy.Hop(hopOrigin06E,9999)==hopOrigin06E,"hop expiry");
var exploreEnd06E=new System.Drawing.Point(hopOrigin06E.X+96,hopOrigin06E.Y);
Check(CapriMischiefExplorePolicy.Travel(hopOrigin06E,exploreEnd06E,0)==hopOrigin06E,"travel start");
Check(CapriMischiefExplorePolicy.Travel(hopOrigin06E,exploreEnd06E,900)==new System.Drawing.Point(hopOrigin06E.X+48,hopOrigin06E.Y),"travel midpoint");
Check(CapriMischiefExplorePolicy.Travel(hopOrigin06E,exploreEnd06E,1800)==exploreEnd06E,"travel complete");
Check(CapriMischiefExplorePolicy.Travel(hopOrigin06E,exploreEnd06E,99999)==exploreEnd06E,"travel no overshoot");
var exploreRect06E=new System.Drawing.Rectangle(exploreEnd06E,peekHome06C.Size);
Check(CapriMischiefExplorePolicy.PathSafe(peekWork06C,peekHome06C,exploreRect06E,peekCursor06C,empty06B2,empty06B2),"safe swept path");
Check(!CapriMischiefExplorePolicy.PathSafe(peekWork06C,peekHome06C,exploreRect06E,peekCursor06C,new System.Drawing.Rectangle(540,350,20,100),empty06B2),"path obstruction");
Check(!CapriMischiefExplorePolicy.PathSafe(peekWork06C,peekHome06C,exploreRect06E,new System.Drawing.Point(550,400),empty06B2,empty06B2),"pointer path obstruction");
Check(!CapriMischiefExplorePolicy.PathSafe(peekWork06C,peekHome06C,new System.Drawing.Rectangle(-1,0,100,100),peekCursor06C,empty06B2,empty06B2),"offscreen path");
Check(CapriMischiefExplorePolicy.TryTravel(peekWork06C,peekHome06C,peekCursor06C,empty06B2,empty06B2,0,out var travel06E) && travel06E==exploreEnd06E,"travel target");
Check(CapriMischiefExplorePolicy.TryTravel(peekWork06C,peekHome06C,peekCursor06C,new System.Drawing.Rectangle(550,350,100,100),empty06B2,0,out travel06E) && travel06E.X==hopOrigin06E.X-96,"alternative path");
Check(!CapriMischiefExplorePolicy.TryTravel(peekWork06C,peekHome06C,peekCursor06C,peekWork06C,empty06B2,0,out _),"blocked exploration");
Check(CapriMischiefExplorePolicy.EchoAlpha(0,0,2)==0,"echo start");
Check(CapriMischiefExplorePolicy.EchoAlpha(250,0,2)==210,"first echo");
Check(CapriMischiefExplorePolicy.EchoAlpha(250,1,2)==0,"second echo waits");
Check(CapriMischiefExplorePolicy.EchoAlpha(1200,0,2)==0 && CapriMischiefExplorePolicy.EchoAlpha(1200,1,2)==0,"safe sequential transition");
Check(CapriMischiefExplorePolicy.EchoAlpha(1500,1,2)==210,"second echo visible");
Check(CapriMischiefExplorePolicy.EchoAlpha(2400,1,2)==0,"echo expiry");
Check(CapriMischiefExplorePolicy.EchoAlpha(1000,0,1)==210,"single safe echo fallback");
Check(CapriMischiefExplorePolicy.EchoAlpha(1000,2,2)==0 && CapriMischiefExplorePolicy.EchoAlpha(1000,0,0)==0,"invalid echo index/count");
Check(CapriMischiefExplorePolicy.EchoMs<CapriMischiefScheduler.LeaseMs && CapriMischiefExplorePolicy.MoveMs<CapriMischiefScheduler.LeaseMs && CapriMischiefExplorePolicy.HopMs<CapriMischiefScheduler.LeaseMs && CapriMischiefExplorePolicy.PoseMs<CapriMischiefScheduler.LeaseMs,"bounded exploration leases");
Console.WriteLine($"AIE-06E movement and fixed anchor exploration policy: {passed}/{passed} PASS");


Check(CapriMischiefMoodPolicy.Resolve(true,true,true,CapriMood.Playful)==CapriMood.Playful,"active mood bias");
Check(CapriMischiefMoodPolicy.Resolve(false,true,true,CapriMood.Playful)==null,"inactive session");
Check(CapriMischiefMoodPolicy.Resolve(true,false,true,CapriMood.Playful)==null,"session bias off");
Check(CapriMischiefMoodPolicy.Resolve(true,true,false,CapriMood.Playful)==null,"ambient disabled");
Check(CapriMischiefMoodPolicy.Resolve(true,true,true,(CapriMood)99)==null,"invalid mood fallback");
Check(CapriMischiefMoodPolicy.Weight(null,CapriMischiefEvent.Hop)==1,"uniform weight");
Check(CapriMischiefMoodPolicy.Weight(CapriMood.Calm,CapriMischiefEvent.Clone)==1,"calm uniform");
Check(CapriMischiefMoodPolicy.Weight(CapriMood.Happy,CapriMischiefEvent.Hop)>CapriMischiefMoodPolicy.Weight(CapriMood.Happy,CapriMischiefEvent.Glitch),"happy hop bias");
Check(CapriMischiefMoodPolicy.Weight(CapriMood.Playful,CapriMischiefEvent.Clone)>CapriMischiefMoodPolicy.Weight(CapriMood.Playful,CapriMischiefEvent.Hop),"playful clone bias");
Check(CapriMischiefMoodPolicy.Weight(CapriMood.Curious,CapriMischiefEvent.Explore)>CapriMischiefMoodPolicy.Weight(CapriMood.Curious,CapriMischiefEvent.Glitch),"curious exploration bias");
Check(CapriMischiefMoodPolicy.Weight(CapriMood.Focused,CapriMischiefEvent.Peek)>CapriMischiefMoodPolicy.Weight(CapriMood.Focused,CapriMischiefEvent.FakeCursor),"focused quieter bias");
Check(CapriMischiefMoodPolicy.Weight(CapriMood.Sleepy,CapriMischiefEvent.Peek)>CapriMischiefMoodPolicy.Weight(CapriMood.Sleepy,CapriMischiefEvent.Hop),"sleepy quieter bias");
Check(CapriMischiefMoodPolicy.Weight(CapriMood.Happy,CapriMischiefEvent.None)==0,"invalid event zero weight");
Check(CapriMischiefMoodPolicy.WaitOffset(null,10000,15000)==10000,"uniform wait");
Check(CapriMischiefMoodPolicy.WaitOffset(CapriMood.Playful,10000,15000)==5000,"playful shorter wait");
Check(CapriMischiefMoodPolicy.WaitOffset(CapriMood.Happy,10000,15000)==7500,"happy shorter wait");
Check(CapriMischiefMoodPolicy.WaitOffset(CapriMood.Curious,10000,15000)==7500,"curious shorter wait");
Check(CapriMischiefMoodPolicy.WaitOffset(CapriMood.Focused,10000,15000)==12500,"focused longer wait");
Check(CapriMischiefMoodPolicy.WaitOffset(CapriMood.Sleepy,10000,15000)==13750,"sleepy longer wait");
Check(CapriMischiefMoodPolicy.WaitOffset(CapriMood.Sleepy,10000,0)==0,"fixed interval retained");
Check(CapriMischiefMoodPolicy.WaitOffset(CapriMood.Sleepy,int.MaxValue,15000)==15000,"bounded maximum");
Check(CapriMischiefMoodPolicy.WaitOffset(CapriMood.Playful,-1,15000)==0,"bounded minimum");
var moodTune06F=CapriMischiefTuning.Default with {Mask=1|8|128};
Check(CapriMischiefScheduler.MoodTotal(CapriMischiefMode.Body,moodTune06F,CapriMood.Playful)==12,"weighted total");
Check(CapriMischiefScheduler.MoodTotal(CapriMischiefMode.Face,moodTune06F,null)==3,"uniform total");
Check(CapriMischiefScheduler.MoodTotal(CapriMischiefMode.None,moodTune06F,CapriMood.Playful)==0,"hidden no candidates");
Check(CapriMischiefScheduler.MoodTotal(CapriMischiefMode.Face,moodTune06F with {Mask=16},CapriMood.Happy)==0,"face hop excluded");
Check(CapriMischiefScheduler.ChooseMood(CapriMischiefMode.Body,0,moodTune06F,CapriMood.Playful)==CapriMischiefEvent.CursorTeleport,"weighted first");
Check(CapriMischiefScheduler.ChooseMood(CapriMischiefMode.Body,2,moodTune06F,CapriMood.Playful)==CapriMischiefEvent.FakeCursor,"weighted second");
Check(CapriMischiefScheduler.ChooseMood(CapriMischiefMode.Body,7,moodTune06F,CapriMood.Playful)==CapriMischiefEvent.Glitch,"weighted third");
Check(CapriMischiefScheduler.ChooseMood(CapriMischiefMode.Body,12,moodTune06F,CapriMood.Playful)==CapriMischiefEvent.CursorTeleport,"weighted wrap");
Check(CapriMischiefScheduler.ChooseMood(CapriMischiefMode.Body,1,moodTune06F,null)==CapriMischiefScheduler.Choose(CapriMischiefMode.Body,1,moodTune06F),"uniform backward compatibility");
Check(CapriMischiefScheduler.ChooseMood(CapriMischiefMode.Face,9,moodTune06F with {Mask=0},CapriMood.Playful)==CapriMischiefEvent.None,"mask off remains off");
Check(CapriMischiefScheduler.ChooseMood(CapriMischiefMode.Face,9,moodTune06F with {Mask=16},CapriMood.Happy)==CapriMischiefEvent.None,"mood cannot authorize face hop");
var profile06F=CapriMischiefScheduler.MoodProfile(CapriMischiefMode.Face,moodTune06F,CapriMood.Playful);
Check(profile06F.Contains("FakeCursor: 5/12") && !profile06F.Contains("Hop:"),"profile matches enabled candidates");
var scheduler06F=new CapriMischiefScheduler();
Check(scheduler06F.Configure(moodTune06F,0),"configure mood test");
scheduler06F.SetEnabled(true,0);
scheduler06F.Tick(0,CapriMischiefMode.Body,true,10000,0,CapriMood.Playful);
Check(scheduler06F.DueAt==20000,"shorter pending wait");
scheduler06F.Tick(1000,CapriMischiefMode.Body,true,10000,0,CapriMood.Sleepy);
Check(scheduler06F.DueAt==20000 && scheduler06F.Selections==0,"mood changes do not reschedule pending wait");
scheduler06F.Tick(20000,CapriMischiefMode.Body,true,0,7,CapriMood.Playful);
Check(scheduler06F.Active==CapriMischiefEvent.Glitch && scheduler06F.LastSelectionMood==CapriMood.Playful && scheduler06F.ActiveUntil==23000,"selection mood recorded bounded lease");
scheduler06F.Tick(20001,CapriMischiefMode.Body,true,0,0,CapriMood.Sleepy);
Check(scheduler06F.Active==CapriMischiefEvent.Glitch && scheduler06F.LastSelectionMood==CapriMood.Playful,"active event not replaced");
scheduler06F.Tick(20002,CapriMischiefMode.Body,false,0,0,CapriMood.Playful);
Check(scheduler06F.Active==CapriMischiefEvent.None && scheduler06F.CooldownUntil==50002,"activity guard cancels despite mood");
scheduler06F.Tick(30000,CapriMischiefMode.Body,true,0,0,CapriMood.Playful);
Check(scheduler06F.DueAt==-1 && scheduler06F.Selections==1,"mood cannot shorten cooldown");
scheduler06F.SetEnabled(false,50002);
Check(scheduler06F.LastSelectionMood==null && scheduler06F.Selections==0,"disable resets selection diagnostics");
scheduler06F.Tick(60000,CapriMischiefMode.Body,true,0,0,CapriMood.Playful);
Check(scheduler06F.Active==CapriMischiefEvent.None && scheduler06F.Selections==0,"master off wins");
var existingMood06F=new CapriMoodEngine();
existingMood06F.Initialize(CapriMoodTuning.Default with {StartupEnabled=true},true,0);
Check(existingMood06F.ApplyLocal(CapriMoodEvent.AcceptedRub,0) && existingMood06F.Dominant==CapriMood.Playful,"existing local mood source");
Check(CapriMischiefMoodPolicy.Resolve(true,true,existingMood06F.AmbientInfluence,existingMood06F.Dominant)==CapriMood.Playful,"existing engine integration");
existingMood06F.SetEnabled(false,1);
Check(CapriMischiefMoodPolicy.Resolve(true,true,existingMood06F.AmbientInfluence,existingMood06F.Dominant)==null,"disabled engine uniform");
Console.WriteLine($"AIE-06F dynamic mood mischief selection policy: {passed}/{passed} PASS");


var defaultEffect06G=CapriMischiefEffectProfile.Default;
var defaultProfiles06G=CapriMischiefProfiles.Default;
Check(defaultEffect06G.Valid && defaultEffect06G.Format()=="100,100,100,100,2,0,100","default effect profile");
Check(CapriMischiefEffectProfile.TryParse("200,120,25,150,1,2,0",out var customEffect06G) && customEffect06G.Valid,"custom profile roundtrip");
Check(!CapriMischiefEffectProfile.TryParse("201,100,100,100,2,0,100",out _),"weight bound");
Check(!CapriMischiefEffectProfile.TryParse("100,121,100,100,2,0,100",out _),"duration bound");
Check(!CapriMischiefEffectProfile.TryParse("100,49,100,100,2,0,100",out _),"minimum duration");
Check(!CapriMischiefEffectProfile.TryParse("100,100,24,100,2,0,100",out _),"strength bound");
Check(!CapriMischiefEffectProfile.TryParse("100,100,100,151,2,0,100",out _),"speed bound");
Check(!CapriMischiefEffectProfile.TryParse("100,100,100,100,3,0,100",out _),"clone bound");
Check(!CapriMischiefEffectProfile.TryParse("100,100,100,100,2,3,100",out _),"accent bound");
Check(!CapriMischiefEffectProfile.TryParse("100,100,100,100,2,0,101",out _),"mood bound");
Check(!CapriMischiefEffectProfile.TryParse("100,100,100",out _),"malformed profile");
Check(customEffect06G.DurationMs(2400)==2880 && customEffect06G.DurationMs(2400)<CapriMischiefScheduler.LeaseMs,"lease bound");
Check(customEffect06G.Elapsed(2880)==2400,"scaled elapsed");
Check(customEffect06G.Elapsed(-1)==0,"elapsed clamps");
Check((defaultEffect06G with {Duration=50}).Elapsed(450)==900,"fast timeline");
Check(customEffect06G.Scale(96)==24 && customEffect06G.Scale(42)==10,"movement strength");
Check(customEffect06G.Alpha(255)==64,"visual strength");
Check(customEffect06G.Step==18 && (defaultEffect06G with {ChaseSpeed=50}).Step==6,"chase speed bounds");
var profiles06G=defaultProfiles06G.With(CapriMischiefMode.Face,CapriMischiefEvent.Clone,customEffect06G);
Check(profiles06G.Get(CapriMischiefMode.Face,CapriMischiefEvent.Clone)==customEffect06G,"face custom saved");
Check(profiles06G.Get(CapriMischiefMode.Body,CapriMischiefEvent.Clone)==defaultEffect06G,"body independent");
Check(defaultProfiles06G.Get(CapriMischiefMode.Face,CapriMischiefEvent.Clone)==defaultEffect06G,"immutable original");
Check(profiles06G.With(CapriMischiefMode.Face,CapriMischiefEvent.Hop,customEffect06G)==profiles06G,"unsupported mode rejected");
Check(profiles06G.With(CapriMischiefMode.Body,CapriMischiefEvent.Clone,customEffect06G with {Weight=201})==profiles06G,"invalid profile rejected");
Check(CapriMischiefProfiles.TryParse(profiles06G.Format(),out var round06G) && round06G.Format()==profiles06G.Format(),"profile table roundtrip");
Check(!CapriMischiefProfiles.TryParse("bad",out var fallback06G) && fallback06G.Format()==defaultProfiles06G.Format(),"malformed table fallback");
Check(CapriMischiefProfiles.SelectionWeight(defaultProfiles06G,CapriMischiefMode.Body,CapriMischiefEvent.Clone,CapriMood.Playful)==500,"default preserves proportional mood weights");
Check(CapriMischiefProfiles.SelectionWeight(profiles06G,CapriMischiefMode.Face,CapriMischiefEvent.Clone,CapriMood.Playful)==200,"zero mood influence retains base custom weight");
var zero06G=profiles06G.With(CapriMischiefMode.Face,CapriMischiefEvent.Clone,customEffect06G with {Weight=0});
var cloneOnly06G=CapriMischiefTuning.Default with {Mask=64};
Check(CapriMischiefScheduler.MoodTotal(CapriMischiefMode.Face,cloneOnly06G,CapriMood.Playful,zero06G)==0,"zero weight excludes event");
Check(CapriMischiefScheduler.MoodTotal(CapriMischiefMode.Body,cloneOnly06G,CapriMood.Playful,zero06G)==500,"other mode unaffected");
Check(CapriMischiefScheduler.ChooseMood(CapriMischiefMode.Face,0,cloneOnly06G,CapriMood.Playful,zero06G)==CapriMischiefEvent.None,"no candidate");
Check(CapriMischiefScheduler.MoodTotal(CapriMischiefMode.Face,cloneOnly06G with {Mask=0},CapriMood.Playful,profiles06G)==0,"master mask still required");
var scheduler06G=new CapriMischiefScheduler();
Check(scheduler06G.Configure(cloneOnly06G,0),"configure custom scheduler");
scheduler06G.SetEnabled(true,0);
scheduler06G.Tick(0,CapriMischiefMode.Face,true,0,0,CapriMood.Playful,zero06G);
Check(scheduler06G.DueAt==-1 && scheduler06G.Selections==0,"zero weight blocks scheduling");
scheduler06G.Tick(1,CapriMischiefMode.Face,true,0,0,CapriMood.Playful,profiles06G);
scheduler06G.Tick(15001,CapriMischiefMode.Face,true,0,0,CapriMood.Playful,profiles06G);
Check(scheduler06G.Active==CapriMischiefEvent.Clone && scheduler06G.ActiveUntil==18001,"custom scheduling retains lease");
Check(CapriMischiefIllusionPolicy.CloneTargets(peekWork06C,peekHome06C,empty06B2,empty06B2,peekCursor06C,0,1).Length==1,"single clone limit");
Check(CapriMischiefExplorePolicy.Hop(hopOrigin06E,450,21).Y==hopOrigin06E.Y-21,"custom hop height");
Check(CapriMischiefExplorePolicy.TryTravel(peekWork06C,peekHome06C,peekCursor06C,empty06B2,empty06B2,0,out var customTravel06G,24) && customTravel06G.X==hopOrigin06E.X+24,"custom travel distance");
string root06G=System.IO.Path.Combine(System.IO.Path.GetTempPath(),"capri-profiles-"+Guid.NewGuid().ToString("N"));
try
{
    Check(CapriMischiefProfiles.Load(root06G).Format()==defaultProfiles06G.Format(),"missing profiles default");
    Check(profiles06G.Save(root06G),"profile persistence");
    Check(CapriMischiefProfiles.Load(root06G).Format()==profiles06G.Format(),"saved profiles reload");
    Check(!profiles06G.Save(null),"invalid root rejected");
}
finally { if(System.IO.Directory.Exists(root06G)) System.IO.Directory.Delete(root06G,true); }
Console.WriteLine($"AIE-06G advanced effect profiles policy: {passed}/{passed} PASS");


Check(CapriMischiefLifecyclePolicy.Owners(false,false,false,false)==0,"idle owns nothing");
Check(CapriMischiefLifecyclePolicy.Owners(true,false,false,false)==1,"cue owner");
Check(CapriMischiefLifecyclePolicy.Owners(false,true,false,false)==1,"countdown owner");
Check(CapriMischiefLifecyclePolicy.Owners(false,false,true,false)==1,"motion owner");
Check(CapriMischiefLifecyclePolicy.Owners(false,false,false,true)==1,"native route owner");
Check(CapriMischiefLifecyclePolicy.Owners(true,true,true,true)==4,"owner count");
Check(CapriMischiefLifecyclePolicy.ResourceIssue(false,false,false,false,0,false)=="","idle clean");
Check(CapriMischiefLifecyclePolicy.ResourceIssue(true,false,false,false,0,true)=="","cue clean");
Check(CapriMischiefLifecyclePolicy.ResourceIssue(false,true,false,false,0,true)=="","pending clean");
Check(CapriMischiefLifecyclePolicy.ResourceIssue(false,false,true,false,2,true)=="","bounded surfaces");
Check(CapriMischiefLifecyclePolicy.ResourceIssue(false,false,false,true,0,true)=="","route clean");
Check(CapriMischiefLifecyclePolicy.ResourceIssue(true,true,false,false,0,true)=="multiple-owners","exclusive owners");
Check(CapriMischiefLifecyclePolicy.ResourceIssue(false,false,true,false,3,true)=="surface-limit","surface cap");
Check(CapriMischiefLifecyclePolicy.ResourceIssue(false,false,false,false,1,false)=="orphan-surface","orphan detection");
Check(CapriMischiefLifecyclePolicy.ResourceIssue(false,false,false,false,0,true)=="orphan-watchdog","no idle timer");
Check(CapriMischiefLifecyclePolicy.ResourceIssue(false,true,false,false,0,false)=="missing-watchdog","owner needs watchdog");
Check(CapriMischiefLifecyclePolicy.WatchBlock(1000,0,true,true,true,true,true,false,true)=="","manual countdown admitted");
Check(CapriMischiefLifecyclePolicy.WatchBlock(2499,0,true,true,true,true,true,false,true)=="","countdown deadline");
Check(CapriMischiefLifecyclePolicy.WatchBlock(2500,0,true,true,true,true,true,false,true)=="WATCHDOG_TIMEOUT","countdown timeout");
Check(CapriMischiefLifecyclePolicy.WatchBlock(3499,0,true,true,true,true,true,false,false)=="","manual bounded motion");
Check(CapriMischiefLifecyclePolicy.WatchBlock(3500,0,true,true,true,true,true,false,false)=="WATCHDOG_TIMEOUT","motion timeout");
Check(CapriMischiefLifecyclePolicy.WatchBlock(2999,0,true,false,false,true,true,true,false)=="","automatic lease valid");
Check(CapriMischiefLifecyclePolicy.WatchBlock(3000,0,true,false,false,true,true,false,false)=="LEASE_EXPIRED","automatic lease expiry");
Check(CapriMischiefLifecyclePolicy.WatchBlock(10,0,false,true,true,true,true,false,false)=="SESSION_INACTIVE","session loss");
Check(CapriMischiefLifecyclePolicy.WatchBlock(10,0,true,true,true,false,true,false,false)=="MODE_CHANGED_OR_HIDDEN","mode loss");
Check(CapriMischiefLifecyclePolicy.WatchBlock(10,0,true,true,true,true,false,false,false)=="ACTIVITY_CHANGED","activity priority");
Check(CapriMischiefLifecyclePolicy.WatchBlock(10,0,true,true,false,true,true,false,false)=="SETTINGS_CONTEXT_CHANGED","preview owner closed");
Check(CapriMischiefLifecyclePolicy.WatchBlock(10,0,true,false,true,true,true,true,false)=="SETTINGS_CONTEXT_CHANGED","automatic paused by Settings");
Check(CapriMischiefLifecyclePolicy.WatchBlock(10,-1,true,true,true,true,true,false,false)=="INVALID_CLOCK","invalid start");
Check(CapriMischiefLifecyclePolicy.WatchBlock(9,10,true,true,true,true,true,false,false)=="INVALID_CLOCK","backward clock");
var finalScheduler06H=new CapriMischiefScheduler();
Check(finalScheduler06H.LifecycleIssue()=="","startup lifecycle clean");
Check(finalScheduler06H.Configure(new CapriMischiefTuning(5,5,5,5,511),0),"final scheduler configure");
finalScheduler06H.SetEnabled(true,0);
Check(finalScheduler06H.LifecycleIssue()=="","enabled waiting clean");
finalScheduler06H.Tick(0,CapriMischiefMode.Face,true,0,0,CapriMood.Playful,CapriMischiefProfiles.Default);
Check(finalScheduler06H.DueAt==5000 && finalScheduler06H.LifecycleIssue()=="","pending scheduler clean");
finalScheduler06H.Tick(5000,CapriMischiefMode.Face,true,0,0,CapriMood.Playful,CapriMischiefProfiles.Default);
Check(finalScheduler06H.Active!=CapriMischiefEvent.None && finalScheduler06H.LifecycleIssue()=="","active scheduler clean");
finalScheduler06H.Cancel(5001,"manual-stop");
Check(finalScheduler06H.Active==CapriMischiefEvent.None && finalScheduler06H.CooldownUntil==10001 && finalScheduler06H.LifecycleIssue()=="","cancel releases lease");
finalScheduler06H.SetEnabled(false,5002);
Check(finalScheduler06H.LifecycleIssue()=="" && finalScheduler06H.DueAt==-1 && finalScheduler06H.ActiveUntil==-1 && finalScheduler06H.CooldownUntil==-1,"disable clears all scheduling state");
for(int round06H=0;round06H<32;round06H++)
{
    long start06H=100000+round06H*20000L;
    var current06H=round06H%2==0?CapriMischiefMode.Body:CapriMischiefMode.Face;
    finalScheduler06H.SetEnabled(true,start06H);
    finalScheduler06H.Tick(start06H,current06H,true,0,round06H,CapriMood.Playful,CapriMischiefProfiles.Default);
    finalScheduler06H.Tick(start06H+5000,current06H,true,0,round06H,CapriMood.Playful,CapriMischiefProfiles.Default);
    bool selected06H=finalScheduler06H.Active!=CapriMischiefEvent.None && CapriMischiefScheduler.Supports(current06H,finalScheduler06H.Active) && finalScheduler06H.LifecycleIssue()=="";
    finalScheduler06H.Cancel(start06H+5001,"stress-stop");
    finalScheduler06H.SetEnabled(false,start06H+5002);
    Check(selected06H && finalScheduler06H.LifecycleIssue()=="" && finalScheduler06H.Active==CapriMischiefEvent.None && finalScheduler06H.ActiveUntil==-1 && finalScheduler06H.DueAt==-1,"repeated selection stop cleanup "+round06H);
}
Console.WriteLine($"AIE-06H mischief lifecycle and finalization policy: {passed}/{passed} PASS");


Check(CapriAvatarCommandPolicy.Catalog.Length==22,"ACE catalog count");
Check(CapriAvatarCommandPolicy.TryParse("/avatar",out var aceHelp,out bool aceSlash) && aceSlash && aceHelp.Id=="help","slash catalog");
Check(CapriAvatarCommandPolicy.TryParse("/avatar dance",out var aceDance,out aceSlash) && aceSlash && aceDance.Id=="dance","slash action");
Check(CapriAvatarCommandPolicy.TryParse("Capri, coba menari.",out var aceNatural,out aceSlash) && !aceSlash && aceNatural.Id=="dance","natural explicit command");
Check(CapriAvatarCommandPolicy.TryParse("CAPRI hadap ke kiri",out var aceLeft,out _) && aceLeft.Id=="face-left","case normalized");
Check(!CapriAvatarCommandPolicy.TryParse("menari",out _,out _),"no implicit unprefixed command");
Check(!CapriAvatarCommandPolicy.TryParse("Capri, jangan menari",out _,out _),"negation not action");
Check(!CapriAvatarCommandPolicy.TryParse("Capri, menari?",out _,out _),"question not action");
Check(!CapriAvatarCommandPolicy.TryParse("Capri, menari lalu tidur",out _,out _),"sequence not admitted in foundation");
Check(!CapriAvatarCommandPolicy.TryParse("Capri, tutup semua jendela",out _,out _),"no physical window action");
Check(!CapriAvatarCommandPolicy.TryParse("/avatar close",out _,out aceSlash) && aceSlash,"unknown explicit slash rejected");
Check(!CapriAvatarCommandPolicy.TryParse("/avatar\ndance",out _,out _),"control input rejected");
Check(!CapriAvatarCommandPolicy.TryParse(new string('a',161),out _,out _),"bounded input");
Check(CapriAvatarCommandPolicy.TryId("possess",out var acePossess) && acePossess.Mode==CapriAvatarCommandMode.Face,"possession requires standalone Face");
Check(CapriAvatarCommandPolicy.TryId("release",out var aceRelease) && aceRelease.Mode==CapriAvatarCommandMode.Possessed,"release mode");
Check(CapriAvatarCommandPolicy.Block(aceDance,CapriAvatarCommandMode.Body,true,true,false)=="","manual action allowed");
Check(CapriAvatarCommandPolicy.Block(aceDance,CapriAvatarCommandMode.Body,false,true,false)=="CONTROL_OFF","explicit opt-in required");
Check(CapriAvatarCommandPolicy.Block(aceDance,CapriAvatarCommandMode.Body,true,false,false)=="CAPRI_INACTIVE","inactive session blocked");
Check(CapriAvatarCommandPolicy.Block(aceDance,CapriAvatarCommandMode.Body,true,true,true)=="BUSY","activity guard");
Check(CapriAvatarCommandPolicy.Block(aceDance,CapriAvatarCommandMode.Face,true,true,false)=="MODE_UNSUPPORTED","no face physical pose");
Check(CapriAvatarCommandPolicy.Block(acePossess,CapriAvatarCommandMode.Possessed,true,true,false)=="MODE_UNSUPPORTED","no implicit transfer");
Check(CapriAvatarCommandPolicy.Block(aceRelease,CapriAvatarCommandMode.Possessed,true,true,false)=="","release allowed");
Check(CapriAvatarCommandPolicy.Block(aceHelp,CapriAvatarCommandMode.Hidden,false,true,true)=="","read-only help always available in active Capri");
Check(CapriAvatarCommandPolicy.TryId("stop",out var aceStop) && CapriAvatarCommandPolicy.Block(aceStop,CapriAvatarCommandMode.Body,true,true,true)=="","local stop admitted during busy");
Check(CapriAvatarCommandPolicy.Block(aceStop,CapriAvatarCommandMode.Body,false,true,true)=="CONTROL_OFF","stop command requires opt-in");
Check(CapriAvatarCommandPolicy.TryId("body",out var aceBody) && CapriAvatarCommandPolicy.Block(aceBody,CapriAvatarCommandMode.Hidden,true,true,false)=="AVATAR_HIDDEN","no unexpected summon");
Check(CapriAvatarCommandPolicy.VoiceId("ace-"+new string('a',32)),"reviewed voice id");
Check(!CapriAvatarCommandPolicy.VoiceId("ace-"+new string('a',31)),"short voice id rejected");
Check(!CapriAvatarCommandPolicy.VoiceId("ace-"+new string('G',32)),"invalid voice id rejected");
Check(!CapriAvatarCommandPolicy.VoiceId("chat-"+new string('a',32)),"display packet id rejected");
foreach(var aceEntry in CapriAvatarCommandPolicy.Catalog)
{
    Check(CapriAvatarCommandPolicy.TryParse("/avatar "+aceEntry.Id,out var bySlash,out _) && bySlash.Id==aceEntry.Id &&
        Array.TrueForAll(aceEntry.Aliases,alias=>CapriAvatarCommandPolicy.TryParse("Capri, "+alias,out var byAlias,out _) && byAlias.Id==aceEntry.Id),
        "ACE catalog route parity "+aceEntry.Id);
}
Console.WriteLine($"ACE-01 avatar command foundation policy: {passed}/{passed} PASS");


Check(CapriBodySequencePolicy.TryParse("Capri, lompat tiga kali",out var ace02Repeat) && ace02Repeat.Length==3 && Array.TrueForAll(ace02Repeat,x=>x.Id=="hop" && x.Seconds==0),"ACE02 repeated hop");
Check(CapriBodySequencePolicy.TryParse("Capri, lompat dua kali lalu duduk di taskbar",out var ace02Chain) && ace02Chain.Length==3 && ace02Chain[2].Id=="perch-taskbar","ACE02 ordered sequence");
Check(CapriBodySequencePolicy.TryParse("Capri, menari selama 5 detik lalu berdiri",out var ace02Timed) && ace02Timed.Length==2 && ace02Timed[0]==new CapriBodyStep("dance",5) && ace02Timed[1].Id=="idle","ACE02 timed dance");
Check(CapriBodySequencePolicy.TryParse("Capri, tidur selama 15 detik lalu bangun",out var ace02Sleep) && ace02Sleep[0].Seconds==15 && ace02Sleep[1].Id=="wake","ACE02 timed sleep");
Check(CapriBodySequencePolicy.TryParse("Capri, duduk di jendela ini",out var ace02Perch) && ace02Perch[0].Id=="perch-target","ACE02 foreground perch");
Check(CapriBodySequencePolicy.TryParse("Capri, berbaring di jendela ini",out var ace02Lay) && ace02Lay[0].Id=="lay-target","ACE02 foreground lay");
Check(CapriBodySequencePolicy.TryParse("Capri, sini dekat mouse",out var ace02Cursor) && ace02Cursor[0].Id=="cursor","ACE02 cursor target");
Check(CapriBodySequencePolicy.TryParse("/avatar sequence hop lalu dance selama 3 detik",out var ace02Slash) && ace02Slash.Length==2 && ace02Slash[1].Seconds==3,"ACE02 slash sequence");
Check(CapriBodySequencePolicy.TryWire(CapriBodySequencePolicy.Wire(ace02Chain),out var ace02Round) && CapriBodySequencePolicy.Wire(ace02Round)==CapriBodySequencePolicy.Wire(ace02Chain),"ACE02 wire roundtrip");
Check(!CapriBodySequencePolicy.TryParse("Capri, menari",out _),"ACE02 preserve single route");
Check(!CapriBodySequencePolicy.TryParse("Capri, jangan lompat tiga kali",out _),"ACE02 negation rejected");
Check(!CapriBodySequencePolicy.TryParse("Capri, lompat tiga kali?",out _),"ACE02 question rejected");
Check(!CapriBodySequencePolicy.TryParse("Capri, lompat enam kali",out _),"ACE02 repeat upper bound");
Check(!CapriBodySequencePolicy.TryParse("Capri, menari selama 16 detik",out _),"ACE02 duration upper bound");
Check(!CapriBodySequencePolicy.TryParse("Capri, tidur selama 0 detik",out _),"ACE02 zero duration rejected");
Check(!CapriBodySequencePolicy.TryParse("Capri, lompat selama 5 detik",out _),"ACE02 duration limited to holdable poses");
Check(!CapriBodySequencePolicy.TryParse("Capri, menari tiga kali",out _),"ACE02 repeat limited to hop");
Check(!CapriBodySequencePolicy.TryParse("Capri, lompat lima kali lalu lompat lima kali",out _),"ACE02 total bound");
Check(!CapriBodySequencePolicy.TryParse("Capri, lompat lalu jadi face",out _),"ACE02 no mode switch in Body plan");
Check(!CapriBodySequencePolicy.TryParse("Capri, lompat lalu tutup semua jendela",out _),"ACE02 no window mutation");
Check(!CapriBodySequencePolicy.TryWire("plan:possess,0",out _),"ACE02 no possession action in Body wire");
Check(!CapriBodySequencePolicy.TryWire("plan:hop,10",out _),"ACE02 bad wire duration");
Check(!CapriBodySequencePolicy.TryWire("plan:dance,16",out _),"ACE02 wire duration cap");
Check(!CapriBodySequencePolicy.TryWire("plan:hop,0;",out _),"ACE02 incomplete wire");
Check(!CapriBodySequencePolicy.TryWire("plan:hop,000",out _),"ACE02 bounded wire integer");
Check(!CapriBodySequencePolicy.TryWire("plan:hop,-1",out _),"ACE02 negative wire");
Check(!CapriBodySequencePolicy.TryWire("plan:"+string.Join(";",new[]{"hop,0","hop,0","hop,0","hop,0","hop,0","hop,0","hop,0","hop,0","hop,0"}),out _),"ACE02 wire count cap");
Check(CapriBodySequencePolicy.TryParse("Capri, lompat lima kali lalu lompat tiga kali",out var ace02Max) && ace02Max.Length==8,"ACE02 exact max");
Check(CapriBodySequencePolicy.TotalTimeoutMs==120000 && CapriBodySequencePolicy.StepTimeoutMs==12000,"ACE02 bounded wait");
string ace02Root=System.IO.Path.Combine(System.IO.Path.GetTempPath(),"capri-ace02-"+Guid.NewGuid().ToString("N"));
try
{
    Check(CapriAvatarControlPreferences.Load(ace02Root),"ACE02 default ON requested");
    Check(CapriAvatarControlPreferences.Save(ace02Root,false),"ACE02 save OFF");
    Check(!CapriAvatarControlPreferences.Load(ace02Root),"ACE02 persisted OFF");
    Check(CapriAvatarControlPreferences.Save(ace02Root,true),"ACE02 save ON");
    Check(CapriAvatarControlPreferences.Load(ace02Root),"ACE02 persisted ON");
    System.IO.File.WriteAllText(CapriAvatarControlPreferences.PathFor(ace02Root),"bad");
    Check(!CapriAvatarControlPreferences.Load(ace02Root),"ACE02 malformed fail closed");
    Check(!CapriAvatarControlPreferences.Load(null) && !CapriAvatarControlPreferences.Save(null,true),"ACE02 no root rejected");
}
finally {if(System.IO.Directory.Exists(ace02Root)) System.IO.Directory.Delete(ace02Root,true);}
Console.WriteLine($"ACE-02 advanced Body control policy: {passed}/{passed} PASS");


Check(CapriAceFacePolicy.Catalog.Length==27,"ACE03 face action count");
Check(CapriAceFacePolicy.TryParse("Capri, senyum dong.",out var faceSmile03) && faceSmile03.Id=="face-smile","ACE03 natural expression");
Check(CapriAceFacePolicy.TryParse("/avatar face-scan",out var faceScan03) && faceScan03.Effect=="scan","ACE03 slash");
Check(!CapriAceFacePolicy.TryParse("senyum",out _),"ACE03 prefix required");
Check(!CapriAceFacePolicy.TryParse("Capri, jangan senyum",out _),"ACE03 no negation");
Check(!CapriAceFacePolicy.TryParse("Capri, senyum?",out _),"ACE03 no question");
Check(!CapriAceFacePolicy.TryParse("Capri, senyum lalu tidur",out _),"ACE03 no cross action");
Check(!CapriAceFacePolicy.TryParse("Capri, senyum\n",out _),"ACE03 control input");
Check(!CapriAceFacePolicy.TryParse("/avatar face-invalid",out _),"ACE03 unknown");
Check(CapriAceFacePolicy.Block(true,true,true,true)=="","ACE03 admitted");
Check(CapriAceFacePolicy.Block(false,true,true,true)=="CONTROL_OFF","ACE03 standing consent");
Check(CapriAceFacePolicy.Block(true,false,true,true)=="CAPRI_INACTIVE","ACE03 session");
Check(CapriAceFacePolicy.Block(true,true,false,true)=="MODE_UNSUPPORTED","ACE03 standalone only");
Check(CapriAceFacePolicy.Block(true,true,true,false)=="BUSY","ACE03 activity guard");
Check(CapriAceFacePolicy.TryId("face-look-left",out var faceLeft03),"ACE03 gaze catalog");
int faceNeutral03=CapriFaceExpressionPolicy.NeutralEye;
int faceMouth03=Array.IndexOf(CapriFaceExpressionPolicy.Mouths,"mouth_closed.png");
var facePair03=CapriAceFacePolicy.Pair(faceLeft03,faceNeutral03,faceMouth03,false);
Check(CapriFaceExpressionPolicy.Eyes[facePair03.Eye]=="eyes_look_left.png" && facePair03.Mouth==faceMouth03,"ACE03 gaze preserves base mouth");
Check(CapriFaceExpressionPolicy.Eyes[CapriAceFacePolicy.Pair(faceLeft03,faceNeutral03,faceMouth03,true).Eye]=="eyes_look_right.png","ACE03 mirrored gaze");
Check(CapriAceFacePolicy.TryId("face-reset",out var faceReset03) && faceReset03.Duration==0 && CapriAceFacePolicy.Pair(faceReset03,faceNeutral03,faceMouth03,false)==(faceNeutral03,faceMouth03),"ACE03 reset base");
var faceFrame03=new CapriAceFaceFrame("dissolve",0,2000);
Check(faceFrame03.Active && faceFrame03.Progress==0 && CapriAceFacePolicy.Pulse(faceFrame03)==0,"ACE03 frame start");
Check(!((faceFrame03 with {Elapsed=-1}).Active),"ACE03 negative elapsed");
Check(!(faceFrame03 with {Elapsed=2000}).Active,"ACE03 lease expires");
Check(!default(CapriAceFaceFrame).Active,"ACE03 default inactive");
Check(Math.Abs(CapriAceFacePolicy.Pulse(faceFrame03 with {Elapsed=1000})-1)<.0001,"ACE03 midpoint pulse");
Check(CapriAceFacePolicy.TileVisible(0,faceFrame03),"ACE03 dissolve initial visibility");
Check(!CapriAceFacePolicy.TileVisible(0,faceFrame03 with {Elapsed=1000}),"ACE03 dissolve midpoint");
Check(CapriAceFacePolicy.TileVisible(0,faceFrame03 with {Elapsed=2000}),"ACE03 dissolve restores");
Check(CapriAceFacePolicy.BandShift(1,faceFrame03,480)==0,"ACE03 no initial shift");
Check(Math.Abs(CapriAceFacePolicy.BandShift(2,faceFrame03 with {Elapsed=1000},480))<=12,"ACE03 bounded shift");
Check(CapriAceFacePolicy.BandShift(1,faceFrame03 with {Elapsed=2000},480)==0,"ACE03 expired shift");
foreach(var faceEntry03 in CapriAceFacePolicy.Catalog)
{
    var pair03=CapriAceFacePolicy.Pair(faceEntry03,faceNeutral03,faceMouth03,false);
    Check(CapriFaceExpressionPolicy.TryPair(pair03.Eye,pair03.Mouth,out _,out _) &&
        faceEntry03.Duration>=0 && faceEntry03.Duration<=5000 &&
        CapriAceFacePolicy.TryParse("/avatar "+faceEntry03.Id,out var faceSlash03) && faceSlash03.Id==faceEntry03.Id &&
        Array.TrueForAll(faceEntry03.Aliases,x=>CapriAceFacePolicy.TryParse("Capri, "+x,out var faceAlias03) && faceAlias03.Id==faceEntry03.Id),
        "ACE03 catalog asset and alias "+faceEntry03.Id);
}
Console.WriteLine($"ACE-03 Floating Face expansion policy: {passed}/{passed} PASS");


Check(CapriAcePossessionPolicy.TryParse("Capri, rasuki Firefox.",out var ace04Firefox) && ace04Firefox=="possess-app:firefox","ACE04A named app");
Check(CapriAcePossessionPolicy.TryParse("Capri rasuki Google Chrome",out var ace04Chrome) && ace04Chrome=="possess-app:chrome","ACE04A Chrome alias");
Check(CapriAcePossessionPolicy.TryParse("Capri, rasuki Microsoft Edge",out var ace04Edge) && ace04Edge=="possess-app:msedge","ACE04A Edge alias");
Check(CapriAcePossessionPolicy.TryParse("Capri, rasuki File Explorer",out var ace04Explorer) && ace04Explorer=="possess-app:explorer","ACE04A Explorer alias");
Check(CapriAcePossessionPolicy.TryParse("Capri, rasuki Kalkulator",out var ace04Calc) && ace04Calc=="possess-app:calculatorapp","ACE04A Calculator alias");
Check(CapriAcePossessionPolicy.TryParse("Capri, rasuki notepad.exe",out var ace04Note) && ace04Note=="possess-app:notepad","ACE04A executable basename");
Check(CapriAcePossessionPolicy.TryParse("Capri, daftar jendela",out var ace04List) && ace04List=="possess-list","ACE04A list");
Check(CapriAcePossessionPolicy.TryParse("Capri, rasuki jendela aktif",out var ace04Active) && ace04Active=="possess-active","ACE04A foreground");
Check(CapriAcePossessionPolicy.TryParse("Capri, rasuki nomor 2",out var ace04Number) && ace04Number=="possess-index:2","ACE04A numbered selection");
Check(CapriAcePossessionPolicy.TryParse("/avatar possess-app:firefox",out var ace04Slash) && ace04Slash=="possess-app:firefox","ACE04A slash");
Check(!CapriAcePossessionPolicy.TryParse("rasuki firefox",out _),"ACE04A no implicit command");
Check(!CapriAcePossessionPolicy.TryParse("Capri, jangan rasuki firefox",out _),"ACE04A no negation");
Check(!CapriAcePossessionPolicy.TryParse("Capri, rasuki firefox?",out _),"ACE04A no question");
Check(!CapriAcePossessionPolicy.TryParse("Capri, rasuki semua",out _),"ACE04A no mass possession");
Check(!CapriAcePossessionPolicy.TryParse("Capri, rasuki firefox lalu notepad",out _),"ACE04A no sequence");
Check(!CapriAcePossessionPolicy.TryParse("Capri, rasuki jendela ini",out _),"ACE04A legacy picker remains");
Check(!CapriAcePossessionPolicy.TryParse("Capri, rasuki taskmgr",out _),"ACE04A system exclusions");
Check(!CapriAcePossessionPolicy.TryWire("possess-app:../notepad"),"ACE04A no path");
Check(!CapriAcePossessionPolicy.TryWire("possess-app:firefox.exe"),"ACE04A canonical wire");
Check(!CapriAcePossessionPolicy.TryWire("possess-index:0"),"ACE04A zero index");
Check(!CapriAcePossessionPolicy.TryWire("possess-index:65"),"ACE04A index cap");
Check(CapriAcePossessionPolicy.TryWire("possess-index:64"),"ACE04A max index");
Check(!CapriAcePossessionPolicy.TryWire("possess-index:001"),"ACE04A index size");
Check(CapriAcePossessionPolicy.ListFresh(60000,1),"ACE04A fresh list");
Check(!CapriAcePossessionPolicy.ListFresh(60001,1),"ACE04A expired list");
Check(!CapriAcePossessionPolicy.ListFresh(0,1),"ACE04A backwards clock");
var ace04Win=new CapriAceWindow(new IntPtr(11),12,13,"firefox",new System.Drawing.Rectangle(0,0,800,600));
var ace04Second=ace04Win with {Handle=new IntPtr(22)};
var ace04Third=ace04Win with {App="notepad",Handle=new IntPtr(33)};
Check(CapriAcePossessionPolicy.Matches(new[]{ace04Win,ace04Second,ace04Third},"firefox").Length==2,"ACE04A ambiguous app");
Check(CapriAcePossessionPolicy.Matches(new[]{ace04Win,ace04Second,ace04Third},"notepad")[0]==2,"ACE04A exact app match");
Check(CapriAcePossessionPolicy.Matches(new[]{ace04Win},"fire").Length==0,"ACE04A no substring match");
Check(CapriAcePossessionPolicy.Same(ace04Win,ace04Win with {Bounds=new System.Drawing.Rectangle(10,10,700,500)}),"ACE04A same identity after move");
Check(!CapriAcePossessionPolicy.Same(ace04Win,ace04Second),"ACE04A different handle");
Check(!CapriAcePossessionPolicy.Same(ace04Win,ace04Win with {Pid=99}),"ACE04A PID changed");
Check(!CapriAcePossessionPolicy.Same(ace04Win,ace04Win with {Thread=99}),"ACE04A thread changed");
Check(!CapriAcePossessionPolicy.Same(ace04Win,ace04Win with {App="chrome"}),"ACE04A process changed");
Console.WriteLine($"ACE-04A possession command and target selection policy: {passed}/{passed} PASS");


Check(CapriAceNaturalPolicy.Normalize("Tolong joget dong")=="Capri, menari","ACE04A1 polite pose");
Check(CapriAceNaturalPolicy.Normalize("Capri, istirahat dulu")=="Capri, tidur","ACE04A1 sleep variation");
Check(CapriAceNaturalPolicy.Normalize("Coba loncat tiga kali")=="Capri, lompat tiga kali","ACE04A1 repeat variation");
Check(CapriAceNaturalPolicy.Normalize("Capri, duduk di atas taskbar")=="Capri, duduk di taskbar","ACE04A1 perch variation");
Check(CapriAceNaturalPolicy.Normalize("Capri, tampilkan tubuhmu")=="Capri, jadi body","ACE04A1 body variation");
Check(CapriAceNaturalPolicy.Normalize("Ubah ke mode face")=="Capri, jadi face","ACE04A1 unprefixed mode");
Check(CapriAceNaturalPolicy.Normalize("Capri, jadi wajah saja")=="Capri, jadi face","ACE04A1 face variation");
Check(CapriAceNaturalPolicy.Normalize("Capri, tersenyumlah")=="Capri, senyum","ACE04A1 expression variation");
Check(CapriAceNaturalPolicy.Normalize("Coba buat wajah marah")=="Capri, coba marah","ACE04A1 angry expression");
Check(CapriAceNaturalPolicy.Normalize("Tolong masuk ke aplikasi Firefox")=="Capri, rasuki firefox","ACE04A1 possess variation");
Check(CapriAceNaturalPolicy.Normalize("Capri, possess Notepad")=="Capri, rasuki notepad","ACE04A1 English possess");
Check(CapriAceNaturalPolicy.Normalize("Capri, jadi possessed")=="Capri, daftar jendela","ACE04A1 mode requests target");
Check(CapriAceNaturalPolicy.Normalize("Capri, keluar dari mode possessed")=="Capri, keluar dari jendela","ACE04A1 release variation");
Check(CapriAceNaturalPolicy.Normalize("pilih nomor dua")=="Capri, rasuki nomor 2","ACE04A1 spoken number");
Check(CapriAceNaturalPolicy.Normalize("3")=="3","ACE04A1 bare number not global action");
Check(CapriAceNaturalPolicy.Normalize("menari")=="menari","ACE04A1 unaddressed ordinary conversation");
Check(CapriAceNaturalPolicy.Normalize("Capri, rasuki firefox?")=="Capri, rasuki firefox?","ACE04A1 question unchanged");
Check(CapriAceNaturalPolicy.Normalize("/avatar dance")=="/avatar dance","ACE04A1 slash unchanged");
Check(!CapriAvatarCommandPolicy.TryParse(CapriAceNaturalPolicy.Normalize("Capri, jangan menari"),out _,out _),"ACE04A1 negation rejected");
Check(!CapriAcePossessionPolicy.TryParse(CapriAceNaturalPolicy.Normalize("Tolong rasuki semua"),out _),"ACE04A1 mass rejected");
Check(CapriAceNaturalPolicy.TryChoice("3",out int ace04a1Number) && ace04a1Number==3,"ACE04A1 bare choice");
Check(CapriAceNaturalPolicy.TryChoice("yang nomor 2",out ace04a1Number) && ace04a1Number==2,"ACE04A1 contextual prefix");
Check(CapriAceNaturalPolicy.TryChoice("pilih nomor dua",out ace04a1Number) && ace04a1Number==2,"ACE04A1 number word");
Check(CapriAceNaturalPolicy.TryChoice("99",out ace04a1Number) && ace04a1Number==99,"ACE04A1 range checked by runtime snapshot");
Check(!CapriAceNaturalPolicy.TryChoice("2 tambah 3",out _),"ACE04A1 arithmetic not choice");
Check(!CapriAceNaturalPolicy.TryChoice("3?",out _),"ACE04A1 choice question rejected");
Check(!CapriAceNaturalPolicy.TryChoice("123",out _),"ACE04A1 bounded choice");
Check(CapriAceNaturalPolicy.Reply("PENDING · picker","possess").Contains("tiga detik"),"ACE04A1 natural picker");
Check(CapriAceNaturalPolicy.Reply("BLOCKED · TARGET_CHANGED","possess-index:2").Contains("hilang"),"ACE04A1 natural target guard");
Check(CapriAceNaturalPolicy.Reply("BLOCKED · CONTROL_OFF","dance").Contains("Settings"),"ACE04A1 natural permission guard");
Check(CapriAceNaturalPolicy.Reply("REQUESTED · transition","release").Contains("keluar"),"ACE04A1 natural release");
Check(CapriAceNaturalPolicy.Reply("QUEUED · 0/3","sequence").Contains("satu per satu"),"ACE04A1 natural queued not completed");
Check(CapriAceNaturalPolicy.TryChoice("yang kedua",out ace04a1Number) && ace04a1Number==2,"ACE04A1 contextual ordinal");
Check(CapriAcePossessionPolicy.Resolution(true,1)=="UNIQUE","ACE04A1 complete single target");
Check(CapriAcePossessionPolicy.Resolution(true,2)=="MULTIPLE","ACE04A1 genuine ambiguity");
Check(CapriAcePossessionPolicy.Resolution(false,1)=="INCOMPLETE","ACE04A1 incomplete single is not ambiguity");
Check(CapriAcePossessionPolicy.Resolution(false,0)=="INCOMPLETE","ACE04A1 incomplete zero not missing");
Check(CapriAcePossessionPolicy.Resolution(true,0)=="MISSING","ACE04A1 complete no matches");
Console.WriteLine($"ACE-04A1 natural avatar intent and contextual dialogue policy: {passed}/{passed} PASS");


Check(CapriAceNaturalPolicy.Normalize("tolong masuk ke firefox")=="Capri, rasuki firefox","ACE04A2 concise possession");
Check(CapriAceNaturalPolicy.Normalize("masuk ke firefox")=="Capri, rasuki firefox","ACE04A2 bare possession");
Check(CapriAceWindowControlPolicy.TryParse("perbesar",out var ace04a2Max) && ace04a2Max=="window:maximize:current","ACE04A2 contextual maximize");
Check(CapriAceWindowControlPolicy.TryParse("kecilkan jendelanya",out var ace04a2Min) && ace04a2Min=="window:minimize:current","ACE04A2 contextual minimize");
Check(CapriAceWindowControlPolicy.TryParse("kembalikan ukuran",out var ace04a2Restore) && ace04a2Restore=="window:restore:current","ACE04A2 restore");
Check(CapriAceWindowControlPolicy.TryParse("tutup",out var ace04a2Close) && ace04a2Close=="window:close:current","ACE04A2 contextual close");
Check(CapriAceWindowControlPolicy.TryParse("perbesar notepad",out var ace04a2Note) && ace04a2Note=="window:maximize:notepad","ACE04A2 named target");
Check(CapriAceWindowControlPolicy.TryParse("tutup notpad",out var ace04a2Typo) && ace04a2Typo=="window:close:notepad","ACE04A2 bounded known typo");
Check(CapriAceWindowControlPolicy.TryParse("Capri, tolong kecilkan jendelanya dong.",out var ace04a2Polite) && ace04a2Polite=="window:minimize:current","ACE04A2 polite request");
Check(CapriAceWindowControlPolicy.TryParse("tutup jendela yang kamu rasuki",out var ace04a2Explicit) && ace04a2Explicit=="window:close:current","ACE04A2 explicit possessed reference");
Check(CapriAceWindowControlPolicy.TryParse("/avatar window:restore:current",out var ace04a2Slash) && ace04a2Slash=="window:restore:current","ACE04A2 slash");
Check(!CapriAceWindowControlPolicy.TryParse("jangan tutup",out _),"ACE04A2 negation rejected");
Check(!CapriAceWindowControlPolicy.TryParse("perbesar?",out _),"ACE04A2 question rejected");
Check(!CapriAceWindowControlPolicy.TryParse("perbesar teks di notepad",out _),"ACE04A2 no content zoom");
Check(!CapriAceWindowControlPolicy.TryParse("tutup semua jendela",out _),"CTR explicit prefix required");
foreach(var (phrase,wire) in new (string,string)[]{
    ("Capri, tutup semua jendela","window:close:all"),
    ("Capri, buka semua jendela","window:restore:all"),
    ("Capri, buka kembali semua jendela","window:restore:all"),
    ("Capri, kecilkan semua jendela","window:minimize:all"),
    ("Capri, tolong perbesar semua jendela dong.","window:maximize:all"),
    ("/avatar window:minimize:all","window:minimize:all")})
{
    Check(CapriAceWindowControlPolicy.TryParse(phrase,out var bulkWire) && bulkWire==wire,"CTR bulk "+phrase);
    Check(CapriAceWindowControlPolicy.TryWire(wire,out _,out var bulkApp) && bulkApp=="all","CTR bulk wire "+wire);
}
foreach(var (phrase,wire) in new[]{
    ("Capri, tutup semua jendela kecuali jendela aktif","window:close:all-except-active"),
    ("Capri, kecilkan semua jendela kecuali yang sedang dipakai","window:minimize:all-except-active"),
    ("Capri, perbesar semua jendela kecuali jendela yang sedang saya gunakan","window:maximize:all-except-active"),
    ("Capri, buka semua jendela kecuali jendela yang di fokuskan","window:restore:all-except-active"),
    ("/avatar window:minimize:all-except-active","window:minimize:all-except-active")})
{
    Check(CapriAceWindowControlPolicy.TryParse(phrase,out var excludedWire) && excludedWire==wire,"CTR02E exclusion "+phrase);
    Check(CapriAceWindowControlPolicy.TryWire(wire,out _,out var excludedApp) && excludedApp=="all-except-active","CTR02E wire "+wire);
}
Check(CapriAceNaturalPolicy.KnownAvatar("tutup semua jendela kecuali jendela aktif",false),"CTR02E missing address reminder");
Check(!CapriAceWindowControlPolicy.TryParse("tutup semua jendela kecuali jendela aktif",out _) &&
    !CapriAceWindowControlPolicy.TryParse("Capri, tutup semua jendela kecuali Notepad",out _) &&
    !CapriAceWindowControlPolicy.TryParse("Capri, tutup semua jendela kecuali jendela aktif lalu hapus file",out _),"CTR02E reject unaddressed and ambiguous exclusions");
Check(!CapriAceWindowControlPolicy.TryWire("window:move-left:all-except-active",out _,out _) &&
    !CapriAceWindowControlPolicy.TryWire("window:kill:all-except-active",out _,out _),"CTR02E limit actions");
Check(CapriAceNaturalPolicy.KnownAvatar("tutup semua jendela",false),"CTR missing prefix detection");
Check(!CapriAceWindowControlPolicy.TryParse("Capri, jangan tutup semua jendela",out _) &&
    !CapriAceWindowControlPolicy.TryParse("Capri, tutup semua jendela?",out _) &&
    !CapriAceWindowControlPolicy.TryParse("Capri, tutup semua jendela lalu hapus file",out _),"CTR unsafe/ambiguous text rejected");
Check(!CapriAceWindowControlPolicy.TryWire("window:kill:all",out _,out _) &&
    !CapriAceWindowControlPolicy.TryWire("window:move-left:all",out _,out _) &&
    !CapriAceWindowControlPolicy.TryWire("window:monitor-list:all",out _,out _),"CTR bounded wire grammar");
Check(CapriAcePossessionPolicy.BulkRestoreVisualRecovery("NO_SAFE_BOUNDS","normal",true),"CTR02G verified normal restore without safe anchor");
Check(CapriAcePossessionPolicy.BulkRestoreVisualRecovery("ACTIVATION_TIMEOUT","maximized",true),"CTR02G verified maximized restore with visual timeout");
Check(!CapriAcePossessionPolicy.BulkRestoreVisualRecovery("ACTIVATION_TIMEOUT","normal",false),"CTR02G no recovery after focus loss");
Check(!CapriAcePossessionPolicy.BulkRestoreVisualRecovery("NO_SAFE_BOUNDS","minimized",true),"CTR02G no recovery before actual restore");
foreach(string ctrRecoveryReason in new[]{"ACTIVATION_CONTEXT_CHANGED","TARGET_CHANGED","USER_STOP","ACTIVATION_PERMISSION","SESSION_OR_TIMEOUT","RESTORE_FAILED"})
    Check(!CapriAcePossessionPolicy.BulkRestoreVisualRecovery(ctrRecoveryReason,"normal",true),"CTR02G preserve guard "+ctrRecoveryReason);
Check(!CapriAceWindowControlPolicy.TryParse("tutup semua",out _),"ACE04A2 no all");
Check(!CapriAceWindowControlPolicy.TryParse("tutup notepad lalu firefox",out _),"ACE04A2 no sequence");
Check(!CapriAceWindowControlPolicy.TryWire("window:kill:current",out _,out _),"ACE04A2 no force kill");
Check(!CapriAceWindowControlPolicy.TryWire("window:close:../notepad",out _,out _),"ACE04A2 no path");
Check(!CapriAceWindowControlPolicy.TryWire("window:close:taskmgr",out _,out _),"ACE04A2 protected app");
Check(!CapriAceWindowControlPolicy.TryWire("window:close:notpad",out _,out _),"ACE04A2 canonical typo wire only");
Check(CapriAceWindowControlPolicy.Matches("current","firefox"),"ACE04A2 current target");
Check(CapriAceWindowControlPolicy.Matches("notepad","notepad"),"ACE04A2 same app");
Check(!CapriAceWindowControlPolicy.Matches("notepad","firefox"),"ACE04A2 mismatch blocks");
Check(CapriAceWindowControlPolicy.Satisfied("maximize","maximized"),"ACE04A2 observe maximize");
Check(CapriAceWindowControlPolicy.Satisfied("minimize","minimized"),"ACE04A2 observe minimize");
Check(CapriAceWindowControlPolicy.Satisfied("restore","normal"),"ACE04A2 observe restore");
Check(CapriAceWindowControlPolicy.Satisfied("close","closed"),"ACE04A2 observe close");
Check(!CapriAceWindowControlPolicy.Satisfied("close","changed"),"ACE04A2 reused identity not success");
Check(!CapriAceWindowControlPolicy.Satisfied("close","hidden"),"ACE04A2 hidden not closed");
Check(!CapriAceWindowControlPolicy.Satisfied("maximize","normal"),"ACE04A2 request not success");
string ace04a2Root=System.IO.Path.Combine(System.IO.Path.GetTempPath(),"capri-ace04a2-"+Guid.NewGuid().ToString("N"));
try
{
    Check(!CapriAceWindowControlPolicy.Load(ace04a2Root),"ACE04A2 separate permission default OFF");
    Check(CapriAceWindowControlPolicy.Save(ace04a2Root,true),"ACE04A2 save ON");
    Check(CapriAceWindowControlPolicy.Load(ace04a2Root),"ACE04A2 persisted ON");
    Check(CapriAceWindowControlPolicy.Save(ace04a2Root,false),"ACE04A2 save OFF");
    Check(!CapriAceWindowControlPolicy.Load(ace04a2Root),"ACE04A2 persisted OFF");
    System.IO.File.WriteAllText(CapriAceWindowControlPolicy.PathFor(ace04a2Root),"invalid");
    Check(!CapriAceWindowControlPolicy.Load(ace04a2Root),"ACE04A2 malformed denied");
}
finally {if(System.IO.Directory.Exists(ace04a2Root))System.IO.Directory.Delete(ace04a2Root,true);}
Console.WriteLine($"ACE-04A2 contextual possessed window control policy: {passed}/{passed} PASS");


Check(CapriAceActionVoicePolicy.Cues.Length==85 &&
      CapriAceActionVoicePolicy.Cues.Distinct().Count()==85,"ACE04A3 plus Living and bulk finite bank");
foreach(string ctrCue in new[]{"bulk-complete","bulk-partial"})
{
    Check(CapriAceActionVoicePolicy.AllowsCue("natural",ctrCue) &&
        CapriAceActionVoicePolicy.AllowsCue("minimal",ctrCue) &&
        CapriAceActionVoicePolicy.AllowsCue("always",ctrCue) &&
        !CapriAceActionVoicePolicy.AllowsCue("silent",ctrCue),"CTR bulk voice mode "+ctrCue);
    var ctrFeedback=CapriAceActionVoicePolicy.Result(ctrCue,"Target details");
    Check(ctrFeedback.Cue==ctrCue && ctrFeedback.Text.StartsWith(CapriAceActionVoicePolicy.Phrase(ctrCue)+"\r\n\r\n",StringComparison.Ordinal),
        "CTR bulk text/voice parity "+ctrCue);
}
Check(!CapriAceActionVoicePolicy.Valid("arbitrary text"),"ACE04A3 reject arbitrary speech");
Check(CapriAceActionVoicePolicy.Window("PENDING · maximize","maximize")=="","ACE04A3 no pending success audio");
Check(CapriAceActionVoicePolicy.Window("VERIFIED · maximize","maximize")=="maximize","ACE04A3 verified maximize");
Check(CapriAceActionVoicePolicy.Window("VERIFIED · minimize","minimize")=="minimize","ACE04A3 verified minimize");
Check(CapriAceActionVoicePolicy.Window("VERIFIED · restore","restore")=="restore","ACE04A3 verified restore");
Check(CapriAceActionVoicePolicy.Window("VERIFIED · close","close")=="close","ACE04A3 verified close");
Check(CapriAceActionVoicePolicy.Window("NOT_VERIFIED · close","close")=="close-unverified","ACE04A3 close timeout");
Check(CapriAceActionVoicePolicy.Window("BLOCKED · TARGET_MISMATCH","maximize")=="mismatch","ACE04A3 mismatch");
Check(CapriAceActionVoicePolicy.Window("BLOCKED · CONTROL_OFF","maximize")=="permission","ACE04A3 permission");
Check(CapriAceActionVoicePolicy.Window("CANCELLED","close")=="cancelled","ACE04A3 close cancellation");
Check(CapriAceActionVoicePolicy.Window("ALREADY · maximized","maximize")=="already","ACE04A3 already");
Check(CapriAceActionVoicePolicy.Possession("PENDING · firefox")=="","ACE04A3 no pending attachment audio");
Check(CapriAceActionVoicePolicy.Possession("ATTACHED · firefox")=="attached","ACE04A3 verified attachment");
Check(CapriAceActionVoicePolicy.Possession("AMBIGUOUS")=="choose","ACE04A3 selection");
Check(CapriAceActionVoicePolicy.Possession("NOT_FOUND")=="missing","ACE04A3 missing");
Check(CapriAceActionVoicePolicy.Possession("BLOCKED · TARGET_CHANGED")=="changed","ACE04A3 identity change");
Check(CapriAceActionVoicePolicy.Possession("ALREADY · notepad")=="already-attached","ACE04A3 same target");
Console.WriteLine($"ACE-04A3 cached action voice feedback policy: {passed}/{passed} PASS");

Check(CapriAcePossessionPolicy.TryWire("possess-previous"),"ACE04B previous wire");
Check(CapriAcePossessionPolicy.TryParse("Capri, pindah ke Firefox",out var ace04bWire) && ace04bWire=="possess-app:firefox","ACE04B named transfer");
Check(CapriAcePossessionPolicy.TryParse("Capri, pindah ke aplikasi Notepad",out ace04bWire) && ace04bWire=="possess-app:notepad","ACE04B named app");
Check(CapriAcePossessionPolicy.TryParse("Capri, transfer ke chrome",out ace04bWire) && ace04bWire=="possess-app:chrome","ACE04B explicit transfer");
Check(CapriAcePossessionPolicy.TryParse("Capri, kembali ke jendela sebelumnya",out ace04bWire) && ace04bWire=="possess-previous","ACE04B previous target");
Check(CapriAcePossessionPolicy.TryParse(CapriAceNaturalPolicy.Normalize("kembali ke jendela sebelumnya"),out ace04bWire) && ace04bWire=="possess-previous","ACE04B bare previous");
Check(!CapriAcePossessionPolicy.TryParse("Capri, pindah ke semua",out _),"ACE04B no mass");
Check(!CapriAcePossessionPolicy.TryParse("Capri, pindah ke taskmgr",out _),"ACE04B protected process");
Check(!CapriAcePossessionPolicy.TryParse("Capri, pindah ke ../notepad",out _),"ACE04B no path");
Check(!CapriAcePossessionPolicy.TryParse("Capri, pindah ke body",out _),"ACE04B no body alias theft");
Check(!CapriAcePossessionPolicy.TryParse("Capri, jangan pindah ke firefox",out _),"ACE04B negation");
Check(!CapriAcePossessionPolicy.TryParse("Capri, pindah ke firefox?",out _),"ACE04B question");
Console.WriteLine($"ACE-04B direct possession transfer intent policy: {passed}/{passed} PASS");

Check(CapriAceWindowControlPolicy.TryParse("geser jendela ke kiri",out var ace04cWire) && ace04cWire=="window:move-left:current","ACE04C move");
Check(CapriAceWindowControlPolicy.TryParse("Capri, snap kanan",out ace04cWire) && ace04cWire=="window:snap-right:current","ACE04C snap");
Check(CapriAceWindowControlPolicy.TryParse("Capri, ubah ukuran jendela jadi 800 x 600",out ace04cWire) && ace04cWire=="window:resize-800x600:current","ACE04C resize");
Check(!CapriAceWindowControlPolicy.TryWire("window:resize-9999x600:current",out _,out _),"ACE04C bound resize");
Check(!CapriAceWindowControlPolicy.TryParse("jangan geser jendela ke kiri",out _),"ACE04C negation");
Check(!CapriAceWindowControlPolicy.TryParse("geser jendela ke kiri?",out _),"ACE04C question");
var ace04cWork=new System.Drawing.Rectangle(-1920,0,1920,1040);
var ace04cStart=new System.Drawing.Rectangle(-1000,100,800,600);
Check(CapriAceWindowControlPolicy.TryGeometry("move-left",ace04cStart,ace04cWork,out var ace04cDest) && ace04cDest.X==-1100,"ACE04C move negative monitor");
Check(CapriAceWindowControlPolicy.TryGeometry("snap-right",ace04cStart,ace04cWork,out ace04cDest) && ace04cDest==new System.Drawing.Rectangle(-960,0,960,1040),"ACE04C right half");
Check(CapriAceWindowControlPolicy.TryGeometry("center",ace04cStart,ace04cWork,out ace04cDest) && ace04cDest.X==-1360 && ace04cDest.Y==220,"ACE04C center");
Check(CapriAceWindowControlPolicy.TryGeometry("resize-800x600",ace04cStart,ace04cWork,out ace04cDest) && ace04cDest==ace04cStart,"ACE04C resize");
Check(!CapriAceWindowControlPolicy.TryGeometry("resize-3840x2160",ace04cStart,ace04cWork,out _),"ACE04C oversize denied");
Check(CapriAceWindowControlPolicy.GeometryMatches(ace04cStart,new System.Drawing.Rectangle(-998,100,800,600)),"ACE04C tolerance");
Check(!CapriAceWindowControlPolicy.GeometryMatches(ace04cStart,new System.Drawing.Rectangle(-980,100,800,600)),"ACE04C wrong position");
Check(CapriAceActionVoicePolicy.Window("VERIFIED · snap-right","snap-right")=="geometry","ACE04C verified voice");
Check(CapriAceActionVoicePolicy.Window("PENDING · snap-right","snap-right")=="","ACE04C pending silent");
Console.WriteLine($"ACE-04C1 scoped window geometry policy: {passed}/{passed} PASS");

Check(CapriCommandSuggestionPolicy.TryQuery("Capri,",out var ace041Query) && ace041Query=="","ACE04C1.1 wake prefix");
Check(CapriCommandSuggestionPolicy.Search("Capri, geser").Any(x=>x.Id=="Capri, geser jendela ke kiri"),"ACE04C1.1 movement discovery");
Check(CapriCommandSuggestionPolicy.Search("Capri, menarilah").Any(x=>x.Id=="Capri, joget"),"ACE04C1.1 semantic alias lookup");
Check(CapriCommandSuggestionPolicy.Search("Capri, buka").Any(x=>x.Id=="Capri, buka notepad"),"ACE04C1.1 PC draft");
Check(CapriCommandSuggestionPolicy.Search("geser").Count==0,"ACE04C1.1 no unaddressed discovery");
Check(CapriCommandSuggestionPolicy.Search("Capri, jangan tutup").Count==0,"ACE04C1.1 negation");
Check(CapriCommandSuggestionPolicy.Search("Capri, tutup?").Count==0,"ACE04C1.1 question");
Check(CapriCommandSuggestionPolicy.Search("Capri").Count<=80,"ACE04C1.1 bounded");
Check(CapriCommandSuggestionPolicy.Search("Capri, senyum").All(x=>x.Kind=="command" && x.Id.StartsWith("Capri, ")),"ACE04C1.1 draft only");
Check(CapriAceActionVoicePolicy.Local("QUEUED · 0/3","sequence")=="action-received","ACE04C1.1 no premature success");
Check(CapriAceActionVoicePolicy.Local("BLOCKED · CONTROL_OFF","dance")=="permission","ACE04C1.1 permission voice");
Check(CapriAceActionVoicePolicy.Local("STOP_REQUESTED · stop","stop")=="avatar-stop","ACE04C1.1 stop voice");
Check(CapriAceActionVoicePolicy.Local("PENDING · picker","possess")=="","ACE04C1.1 picker not interrupted");
Check(CapriAceActionVoicePolicy.Local("face-smile · chat · STARTED","face-smile")=="action-received","ACE04C1.1 face feedback");
Console.WriteLine($"ACE-04C1.1 command discovery and local feedback policy: {passed}/{passed} PASS");

var ace041aCatalog=CapriCommandSuggestionPolicy.Search("Capri,");
Check(ace041aCatalog.Count>20,"ACE04C1.1A browsable catalog");
Check(ace041aCatalog.Take(8).Any(x=>x.Description.Contains("PC Control")),"ACE04C1.1A first page PC");
Check(ace041aCatalog.Take(8).Any(x=>x.Description.Contains("Possession")),"ACE04C1.1A first page possession");
Check(ace041aCatalog.Take(8).Any(x=>x.Description.Contains("Face")),"ACE04C1.1A first page Face");
Check(CapriCommandSuggestionPolicy.Search("Capri, jendela kiri").Any(x=>x.Id=="Capri, geser jendela ke kiri"),"ACE04C1.1A token match");
Check(CapriCommandSuggestionPolicy.Search("Capri, g").Count>4,"ACE04C1.1A short prefix");
var ace041aArea=new System.Drawing.Rectangle(-1920,0,1920,1040);
var ace041aAnchor=new System.Drawing.Rectangle(-1400,200,400,46);
var ace041aPopup=CapriCommandSuggestionPolicy.PopupBounds(ace041aAnchor,ace041aArea,420,320);
Check(ace041aPopup.Top==250 && ace041aArea.Contains(ace041aPopup),"ACE04C1.1A below");
ace041aAnchor=new System.Drawing.Rectangle(-1400,990,400,46);
ace041aPopup=CapriCommandSuggestionPolicy.PopupBounds(ace041aAnchor,ace041aArea,420,320);
Check(ace041aPopup.Bottom==986 && ace041aArea.Contains(ace041aPopup),"ACE04C1.1A above");
Check(CapriCommandSuggestionPolicy.PopupBounds(new System.Drawing.Rectangle(-100,200,90,46),ace041aArea,420,320).Right==0,"ACE04C1.1A right edge");
Check(CapriCommandSuggestionPolicy.PopupBounds(ace041aArea,ace041aArea,420,320).IsEmpty,"ACE04C1.1A no space");
Console.WriteLine($"ACE-04C1.1A compact editor and catalog placement policy: {passed}/{passed} PASS");

var ace041bEntry=CapriCommandSuggestionPolicy.Search("Capri,").First(x=>x.Id=="Capri, geser jendela ke kiri");
Check(CapriCommandSuggestionPolicy.TrySelectDraft("Capri,",ace041bEntry,out var ace041bDraft) && ace041bDraft=="Capri, geser jendela ke kiri","ACE04C1.1B exact selected draft");
Check(!CapriCommandSuggestionPolicy.TrySelectDraft("Capri, senyum",ace041bEntry,out _),"ACE04C1.1B stale selection");
Check(!CapriCommandSuggestionPolicy.TrySelectDraft("halo",ace041bEntry,out _),"ACE04C1.1B ordinary chat");
Check(!CapriCommandSuggestionPolicy.TrySelectDraft("Capri,",ace041bEntry with {Kind="tool"},out _),"ACE04C1.1B not tool authority");
Check(!CapriCommandSuggestionPolicy.TrySelectDraft("Capri,",null,out var ace041bEmpty) && ace041bEmpty=="","ACE04C1.1B missing row");
Console.WriteLine($"ACE-04C1.1B recommendation draft selection policy: {passed}/{passed} PASS");

Check(CapriAceNaturalPolicy.Addressed("CAPRI, joget"),"ACE04C1.2A comma prefix");
Check(CapriAceNaturalPolicy.Addressed("Capri joget"),"ACE04C1.2A speech prefix");
Check(!CapriAceNaturalPolicy.Addressed("Capricorn joget"),"ACE04C1.2A no substring");
Check(!CapriAceNaturalPolicy.Addressed("Capri,"),"ACE04C1.2A no empty action");
Check(!CapriAceNaturalPolicy.Addressed("Capri,\njoget"),"ACE04C1.2A no control");
Check(CapriAceNaturalPolicy.ExplicitAvatar("/avatar stop"),"ACE04C1.2A trusted slash retained");
Check(CapriAceNaturalPolicy.KnownAvatar("tolong joget",false),"ACE04C1.2A missing prefix known");
Check(CapriAceNaturalPolicy.KnownAvatar("geser ke kiri",true),"ACE04C1.2A geometry recognized");
Check(!CapriAceNaturalPolicy.KnownAvatar("perbesar firefox",false),"ACE04C1.2A named CIAE outside possession");
Check(CapriAceNaturalPolicy.KnownAvatar("perbesar firefox",true),"ACE04C1.2A named ACE in possession");
Check(!CapriAceNaturalPolicy.KnownAvatar("tolong joget?",false),"ACE04C1.2A question");
Check(!CapriAceNaturalPolicy.KnownAvatar("jangan joget",false),"ACE04C1.2A negation");
Check(!CapriAceNaturalPolicy.KnownAvatar("halo",false),"ACE04C1.2A ordinary chat");
Check(CapriCommandSuggestionPolicy.Search("Capri, tersenyumlah").Any(x=>x.Id=="Capri, senyum"),"ACE04C1.2A shared alias discovery");
Check(CapriCommandSuggestionPolicy.Search("Capri, clipboard").Any(x=>x.Id=="Capri, baca clipboard"),"ACE04C1.2A expanded PC drafts");
Console.WriteLine($"ACE-04C1.2A addressed command boundary policy: {passed}/{passed} PASS");

Check(CapriChatPanelModePolicy.CompactGripWidth(true,true,true)==24,"ACE04C1.2A.1 logical grip");
Check(CapriChatPanelModePolicy.CompactGripWidth(true,false,true)==0,"ACE04C1.2A.1 history grip hidden");
Check(CapriChatPanelModePolicy.CompactGripWidth(false,true,true)==0,"ACE04C1.2A.1 legacy grip hidden");
var aceVoiceA=CapriAceActionVoicePolicy.SelectLocal("STARTED · pose dance","dance",0);
var aceVoiceB=CapriAceActionVoicePolicy.SelectLocal("STARTED · pose dance","dance",1);
var aceVoiceSilent=CapriAceActionVoicePolicy.SelectLocal("STARTED · pose dance","dance",2);
Check(aceVoiceA.Text==CapriAceActionVoicePolicy.Phrase(aceVoiceA.Cue),"ACE04C1.2A.1 shared phrase");
Check(aceVoiceA.Text!=aceVoiceB.Text && aceVoiceB.Cue!="","ACE04C1.2A.1 alternate");
Check(aceVoiceSilent.Cue=="" && aceVoiceSilent.Text.Length>0,"ACE04C1.2A.1 expressive silence");
Check(CapriAceActionVoicePolicy.SelectLocal("BLOCKED · CONTROL_OFF","dance",2).Cue=="avatar-control-off","ACE04C1.2A.1 permission never silent");
Check(CapriAceActionVoicePolicy.SelectLocal("NOT_STARTED","dance",2).Cue=="avatar-failed","ACE04C1.2A.1 failure never silent");
Check(CapriAceActionVoicePolicy.SelectLocal("ALREADY · Body","body",0).Cue=="avatar-mode-already","ACE04C1.2A.1 no window phrase for body");
Check(CapriAceActionVoicePolicy.SelectLocal("QUEUED · plan","plan:dance,3",2).Cue.StartsWith("avatar-sequence-"),"ACE04C1.2A.1 sequence not silent");
Check(CapriAceActionVoicePolicy.Cues.All(x=>CapriAceActionVoicePolicy.Phrase(x).Length>0),"ACE04C1.2A.1 all phrases");
Console.WriteLine($"ACE-04C1.2A.1 compact lifecycle and natural feedback policy: {passed}/{passed} PASS");

var ace042bRegistered=new[]{
    new CapriCommandSuggestionPolicy.RegisteredShortcut("discord","app"),
    new CapriCommandSuggestionPolicy.RegisteredShortcut("portal kampus","url"),
    new CapriCommandSuggestionPolicy.RegisteredShortcut("firefox","app")
};
var ace042bBrowse=CapriCommandSuggestionPolicy.Search("Capri,",ace042bRegistered);
Check(ace042bBrowse.Any(x=>x.Id=="Capri, buka discord" && x.Description.Contains("Aplikasi")),"ACE04C1.2B registered app");
Check(ace042bBrowse.Any(x=>x.Id=="Capri, buka portal kampus" && x.Description.Contains("Website")),"ACE04C1.2B registered URL alias");
Check(ace042bBrowse.Take(8).Any(x=>x.Description.Contains("Possession")),"ACE04C1.2B featured stable");
var ace042bSearch=CapriCommandSuggestionPolicy.Search("Capri, portal",ace042bRegistered);
Check(CapriCommandSuggestionPolicy.Search("Capri, jalankan portal kampus",ace042bRegistered).Any(x=>x.Id=="Capri, buka portal kampus"),"ACE04C1.2B shortcut alias lookup");
var ace042bDraftRow=ace042bSearch.First(x=>x.Id=="Capri, buka portal kampus");
Check(CapriCommandSuggestionPolicy.TrySelectDraft("Capri, portal",ace042bDraftRow,out var ace042bDraft,ace042bRegistered) && ace042bDraft=="Capri, buka portal kampus","ACE04C1.2B draft only");
Check(!CapriCommandSuggestionPolicy.TrySelectDraft("Capri, portal",ace042bDraftRow,out _,Array.Empty<CapriCommandSuggestionPolicy.RegisteredShortcut>()),"ACE04C1.2B removed registration");
Check(CapriCommandSuggestionPolicy.RegisteredGroups(new[]{new CapriCommandSuggestionPolicy.RegisteredShortcut("cmd","app")}).Length==0,"ACE04C1.2B protected name");
Check(CapriCommandSuggestionPolicy.RegisteredGroups(new[]{new CapriCommandSuggestionPolicy.RegisteredShortcut("discord lalu buka","app")}).Length==0,"ACE04C1.2B chained alias");
Check(CapriCommandSuggestionPolicy.RegisteredGroups(new[]{new CapriCommandSuggestionPolicy.RegisteredShortcut("firefox","url")}).Length==0,"ACE04C1.2B browser spoof");
Check(CapriCommandSuggestionPolicy.RegisteredGroups(new[]{ace042bRegistered[0],ace042bRegistered[0]}).Length==0,"ACE04C1.2B duplicate");
var ace042bMany=Enumerable.Range(0,128).Select(i=>new CapriCommandSuggestionPolicy.RegisteredShortcut("fixture"+i,"app")).ToArray();
Check(ace042bMany.All(a=>CapriCommandSuggestionPolicy.Search("Capri,",ace042bMany).Any(x=>x.Id=="Capri, buka "+a.Name)),"ACE04C1.2B full registration capacity");
Check(CapriCommandSuggestionPolicy.RegisteredGroups(ace042bMany.Append(new CapriCommandSuggestionPolicy.RegisteredShortcut("overflow","app"))).Length==0,"ACE04C1.2B overflow");
Check(CapriCommandSuggestionPolicy.Search("Capri, buka fixture127",ace042bMany).First().Id=="Capri, buka fixture127","ACE04C1.2B exact priority");
Check(CapriCommandSuggestionPolicy.Search("Capri, keyboard").Any(x=>x.Id=="Capri, tekan ctrl+f di Notepad"),"ACE04C1.2B tool discovery");
Check(CapriCommandSuggestionPolicy.Search("Capri,",ace042bRegistered).All(x=>x.Kind=="command" && x.Id.StartsWith("Capri, ")),"ACE04C1.2B no dispatch authority");
Console.WriteLine($"ACE-04C1.2B dynamic registered command discovery policy: {passed}/{passed} PASS");

Check(CapriAceResponsePreferences.Modes.Length==4,"ACE04C1.3A four response modes");
Check(CapriAceResponsePreferences.Parse("natural")=="natural" && CapriAceResponsePreferences.Parse("invalid")=="silent","ACE04C1.3A invalid silent");
Check(!CapriAceResponsePreferences.Valid("always speak"),"ACE04C1.3A bounded preference");
var aceRespSilent=CapriAceActionVoicePolicy.SelectLocal("STARTED · dance","dance",0,"silent");
Check(aceRespSilent.Cue=="" && aceRespSilent.Text==CapriAceActionVoicePolicy.Phrase("avatar-dance-a"),"ACE04C1.3A silent keeps text");
Check(CapriAceActionVoicePolicy.SelectLocal("BLOCKED · CONTROL_OFF","dance",0,"silent").Cue=="","ACE04C1.3A silent includes error");
Check(Enumerable.Range(0,3).All(i=>CapriAceActionVoicePolicy.SelectLocal("STARTED · dance","dance",i,"minimal").Cue==""),"ACE04C1.3A minimal expressive silent");
Check(CapriAceActionVoicePolicy.SelectLocal("BLOCKED · CONTROL_OFF","dance",1,"minimal").Cue=="avatar-control-off","ACE04C1.3A minimal permission");
Check(CapriAceActionVoicePolicy.SelectLocal("STARTED · body","body",2,"minimal").Cue!="","ACE04C1.3A minimal transition");
Check(CapriAceActionVoicePolicy.SelectLocal("QUEUED · plan","sequence",2,"minimal").Cue!="","ACE04C1.3A minimal sequence");
Check(CapriAceActionVoicePolicy.SelectLocal("STARTED · dance","dance",2,"natural").Cue=="","ACE04C1.3A natural silence");
var aceRespAlways=CapriAceActionVoicePolicy.SelectLocal("STARTED · dance","dance",2,"always");
Check(aceRespAlways.Cue=="avatar-dance-c" && aceRespAlways.Text==CapriAceActionVoicePolicy.Phrase(aceRespAlways.Cue),"ACE04C1.3A always third variant parity");
Check(Enumerable.Range(0,3).All(i=>CapriAceActionVoicePolicy.SelectLocal("STARTED · dance","dance",i,"always").Cue!=""),"ACE04C1.3A always expressive");
Check(!CapriAceActionVoicePolicy.AllowsCue("silent","maximize") && !CapriAceActionVoicePolicy.AllowsCue("silent","attached"),"ACE04C1.3A silent terminal gate");
Check(CapriAceActionVoicePolicy.AllowsCue("minimal","maximize") && CapriAceActionVoicePolicy.AllowsCue("minimal","missing"),"ACE04C1.3A minimal important cues");
Check(!CapriAceActionVoicePolicy.AllowsCue("minimal","avatar-face-a") && !CapriAceActionVoicePolicy.AllowsCue("always","unknown"),"ACE04C1.3A playback scope");
string aceResponseTemp=System.IO.Path.Combine(System.IO.Path.GetTempPath(),"capri-response-"+Guid.NewGuid().ToString("N"));
try
{
    Check(CapriAceResponsePreferences.Load(aceResponseTemp)=="natural","ACE04C1.3A absent default");
    Check(CapriAceResponsePreferences.Save(aceResponseTemp,"minimal") && CapriAceResponsePreferences.Load(aceResponseTemp)=="minimal","ACE04C1.3A persisted mode");
    Check(!CapriAceResponsePreferences.Save(aceResponseTemp,"bad") && CapriAceResponsePreferences.Load(aceResponseTemp)=="minimal","ACE04C1.3A invalid save preserves");
    System.IO.File.WriteAllText(CapriAceResponsePreferences.PathFor(aceResponseTemp),"invalid");
    Check(CapriAceResponsePreferences.Load(aceResponseTemp)=="silent","ACE04C1.3A corrupt fails silent");
}
finally{if(System.IO.Directory.Exists(aceResponseTemp))System.IO.Directory.Delete(aceResponseTemp,true);}
Console.WriteLine($"ACE-04C1.3A action response mode policy: {passed}/{passed} PASS");

string aceSpeechFixture="acevoice-"+new string('a',32);
string aceSpeechOther="acevoice-"+new string('b',32);
Check(CapriAceActionVoicePolicy.SpeechFirst("dance"),"ACE04C1.3A.1 dance speech first");
Check(CapriAceActionVoicePolicy.SpeechFirst("face-smile"),"ACE04C1.3A.1 face speech first");
Check(CapriAceActionVoicePolicy.SpeechFirst("plan:dance,5"),"ACE04C1.3A.1 timed sequence speech first");
Check(!CapriAceActionVoicePolicy.SpeechFirst("stop") && !CapriAceActionVoicePolicy.SpeechFirst("help"),"ACE04C1.3A.1 immediate stop/info");
Check(!CapriAceActionVoicePolicy.SpeechFirst("window:maximize:current"),"ACE04C1.3A.1 window verified receipt");
Check(CapriAceActionVoicePolicy.AudioId(aceSpeechFixture) && !CapriAceActionVoicePolicy.AudioId("acevoice-invalid"),"ACE04C1.3A.1 id validation");
Check(CapriAceActionVoicePolicy.CanStartAfterSpeech(aceSpeechFixture,aceSpeechFixture,"completed",true,true,100,200),"ACE04C1.3A.1 complete idle");
Check(!CapriAceActionVoicePolicy.CanStartAfterSpeech(aceSpeechFixture,aceSpeechOther,"completed",true,true,100,200),"ACE04C1.3A.1 mismatched receipt");
Check(!CapriAceActionVoicePolicy.CanStartAfterSpeech(aceSpeechFixture,aceSpeechFixture,"completed",false,true,100,200),"ACE04C1.3A.1 busy");
Check(!CapriAceActionVoicePolicy.CanStartAfterSpeech(aceSpeechFixture,aceSpeechFixture,"completed",true,false,100,200),"ACE04C1.3A.1 changed context");
Check(!CapriAceActionVoicePolicy.CanStartAfterSpeech(aceSpeechFixture,aceSpeechFixture,"completed",true,true,200,200),"ACE04C1.3A.1 timeout");
Check(new[]{"cancelled","failed","rejected",""}.All(s=>!CapriAceActionVoicePolicy.CanStartAfterSpeech(aceSpeechFixture,aceSpeechFixture,s,true,true,100,200)),"ACE04C1.3A.1 failure cannot start");
Console.WriteLine($"ACE-04C1.3A.1 speech before action policy: {passed}/{passed} PASS");

var aceResultPair=CapriAceActionVoicePolicy.Result("attached","Target: notepad.");
Check(aceResultPair.Text.StartsWith(CapriAceActionVoicePolicy.Phrase(aceResultPair.Cue)+"\r\n\r\n"),"ACE04C1.3B matching first sentence");
Check(aceResultPair.Text.Contains("notepad") && aceResultPair.Cue=="attached","ACE04C1.3B local target detail");
Check(CapriAceActionVoicePolicy.Result("maximize",CapriAceActionVoicePolicy.Phrase("maximize")).Text==CapriAceActionVoicePolicy.Phrase("maximize"),"ACE04C1.3B no duplicate");
Check(CapriAceActionVoicePolicy.Result("","pending").Text=="pending","ACE04C1.3B pending unchanged");
Check(CapriAceActionVoicePolicy.Result("unknown","detail").Cue=="","ACE04C1.3B unknown cue rejected");
Check(CapriAceActionVoicePolicy.Result("choose","1. notepad").Text.Contains("1. notepad"),"ACE04C1.3B choice detail");
Check(CapriAceActionVoicePolicy.Possession("TRANSFERRED · firefox")=="attached","ACE04C1.3B transfer result");
Check(CapriAceActionVoicePolicy.Possession("BLOCKED · CONTROL_OFF")=="avatar-control-off","ACE04C1.3B permission scope");
Check(CapriAceActionVoicePolicy.Result("unverified","Detail").Text.StartsWith("Aku belum bisa memastikan"),"ACE04C1.3B unverified honest");
Console.WriteLine($"ACE-04C1.3B result feedback parity policy: {passed}/{passed} PASS");

var aceAutocomplete=CapriCommandSuggestionPolicy.Search("Capri, joget");
Check(aceAutocomplete.Count(x=>x.Id=="Capri, joget")==1 && !aceAutocomplete.Any(x=>x.Id is "Capri, menarilah" or "Capri, menari" or "Capri, pose dance"),"ACE04C1.3B.1 one dance");
Check(CapriCommandSuggestionPolicy.Search("Capri, tersenyumlah").Count(x=>x.Id=="Capri, senyum")==1,"ACE04C1.3B.1 hidden synonym searchable");
Check(CapriCommandSuggestionPolicy.Search("Capri, clipboard").Any(x=>x.Id=="Capri, kosongkan clipboard") && CapriCommandSuggestionPolicy.Search("Capri, clipboard").Any(x=>x.Id=="Capri, baca clipboard"),"ACE04C1.3B.1 distinct operations");
Check(CapriCommandSuggestionPolicy.Search("Capri, portal",ace042bRegistered).Count(x=>x.Description.StartsWith("Terdaftar"))==1,"ACE04C1.3B.1 one launch per alias");
var aceOpenApps=new[]{"notepad","firefox","notepad","system","bad name"};
var aceTargetRows=CapriCommandSuggestionPolicy.PossessionTargets("Capri, masuk ke",aceOpenApps);
Check(aceTargetRows.Count==2,"ACE04C1.3B.1 live unique eligible names");
Check(aceTargetRows.Any(x=>x.Id=="Capri, masuk ke notepad"),"ACE04C1.3B.1 named completion");
Check(CapriCommandSuggestionPolicy.Search("Capri, masuk ke f",null,aceOpenApps).First().Id=="Capri, masuk ke firefox","ACE04C1.3B.1 partial target");
Check(CapriCommandSuggestionPolicy.PossessionTargets("Capri, masuk ke",Array.Empty<string>()).Count==0,"ACE04C1.3B.1 no invented app");
Check(CapriCommandSuggestionPolicy.PossessionTargets("Capri, buka",aceOpenApps).Count==0,"ACE04C1.3B.1 only possession");
var aceTargetRow=aceTargetRows.First(x=>x.Id=="Capri, masuk ke notepad");
Check(CapriCommandSuggestionPolicy.TrySelectDraft("Capri, masuk ke",aceTargetRow,out var aceTargetDraft,null,aceOpenApps) && aceTargetDraft==aceTargetRow.Id,"ACE04C1.3B.1 selection");
Check(!CapriCommandSuggestionPolicy.TrySelectDraft("Capri, masuk ke",aceTargetRow,out _,null,new[]{"firefox"}),"ACE04C1.3B.1 stale target");
Check(CapriCommandSuggestionPolicy.PreviewSuffix("Capri, masuk ke not","Capri, masuk ke notepad")=="epad","ACE04C1.3B.1 preview suffix");
Check(CapriCommandSuggestionPolicy.PreviewSuffix("CAPRI, JO","Capri, joget")=="get","ACE04C1.3B.1 case insensitive preview");
Check(CapriCommandSuggestionPolicy.PreviewSuffix("Capri, menarilah","Capri, joget")=="" && CapriCommandSuggestionPolicy.PreviewSuffix("Capri, joget","Capri, joget")=="","ACE04C1.3B.1 no replacement or exact ghost");
Check(CapriCommandSuggestionPolicy.PreviewSuffix("halo","Capri, joget")=="" && CapriCommandSuggestionPolicy.PreviewSuffix("Capri, jangan","Capri, jangan joget")=="","ACE04C1.3B.1 no ordinary or negative ghost");
Console.WriteLine($"ACE-04C1.3B.1 canonical discovery and inline preview policy: {passed}/{passed} PASS");

var aceCommaFree=CapriCommandSuggestionPolicy.Search("Capri jo");
Check(aceCommaFree.Any(x=>x.Id=="Capri joget"),"ACE04C1.3C no comma suggestion");
Check(CapriCommandSuggestionPolicy.Search("capri menarilah").Any(x=>x.Id=="capri joget"),"ACE04C1.3C no comma alias");
Check(CapriCommandSuggestionPolicy.Search("Capri,jo").Any(x=>x.Id=="Capri,joget"),"ACE04C1.3C comma no space");
Check(CapriCommandSuggestionPolicy.PreviewSuffix("Capri jo","Capri joget")=="get","ACE04C1.3C no comma ghost");
Check(CapriCommandSuggestionPolicy.Search("Capri masuk ke not",null,new[]{"notepad"}).First().Id=="Capri masuk ke notepad","ACE04C1.3C no comma possession");
var aceCommaRow=aceCommaFree.First(x=>x.Id=="Capri joget");
Check(CapriCommandSuggestionPolicy.TrySelectDraft("Capri jo",aceCommaRow,out var aceCommaDraft) && aceCommaDraft=="Capri joget","ACE04C1.3C no comma selection");
Check(CapriCommandSuggestionPolicy.Search("Capricorn jo").Count==0,"ACE04C1.3C exact address");
Check(CapriCommandSuggestionPolicy.Search("Capri buka portal",ace042bRegistered).Any(x=>x.Id=="Capri buka portal kampus"),"ACE04C1.3C registered no comma");
Check(CapriAceActionVoicePolicy.MoodStyle(CapriMood.Playful,true)=="cheerful" && CapriAceActionVoicePolicy.MoodStyle(CapriMood.Happy,true)=="cheerful","ACE04C1.3C cheerful");
Check(CapriAceActionVoicePolicy.MoodStyle(CapriMood.Focused,true)=="focused" && CapriAceActionVoicePolicy.MoodStyle(CapriMood.Curious,true)=="focused","ACE04C1.3C focused");
Check(CapriAceActionVoicePolicy.MoodStyle(CapriMood.Sleepy,true)=="sleepy" && CapriAceActionVoicePolicy.MoodStyle(CapriMood.Calm,true)=="neutral","ACE04C1.3C sleepy neutral");
Check(CapriAceActionVoicePolicy.MoodStyle(CapriMood.Playful,false)=="neutral","ACE04C1.3C disabled");
var aceMoodDance=CapriAceActionVoicePolicy.SelectContextual("STARTED","dance",0,"always",CapriMood.Playful,true);
Check(aceMoodDance.Cue=="avatar-dance-cheerful" && aceMoodDance.Text==CapriAceActionVoicePolicy.Phrase(aceMoodDance.Cue),"ACE04C1.3C shared cheerful pair");
Check(CapriAceActionVoicePolicy.SelectContextual("STARTED","hop",0,"always",CapriMood.Sleepy,true).Cue=="avatar-hop-sleepy","ACE04C1.3C action specific");
Check(CapriAceActionVoicePolicy.SelectContextual("STARTED","face-smile",0,"always",CapriMood.Focused,true).Cue=="avatar-face-focused","ACE04C1.3C face context");
Check(CapriAceActionVoicePolicy.SelectContextual("STARTED","dance",0,"always",CapriMood.Playful,false)==CapriAceActionVoicePolicy.SelectLocal("STARTED","dance",0,"always"),"ACE04C1.3C off legacy");
Check(CapriAceActionVoicePolicy.SelectContextual("STARTED","dance",1,"always",CapriMood.Playful,true)==CapriAceActionVoicePolicy.SelectLocal("STARTED","dance",1,"always"),"ACE04C1.3C alternate legacy");
Check(CapriAceActionVoicePolicy.SelectContextual("STARTED","dance",2,"natural",CapriMood.Playful,true).Cue=="","ACE04C1.3C natural silence");
Check(new[]{"silent","minimal"}.All(m=>CapriAceActionVoicePolicy.SelectContextual("STARTED","dance",0,m,CapriMood.Happy,true).Cue==""),"ACE04C1.3C explicit silence");
Check(CapriAceActionVoicePolicy.SelectContextual("BLOCKED · CONTROL_OFF","dance",0,"always",CapriMood.Playful,true).Cue=="avatar-control-off","ACE04C1.3C permission unchanged");
Check(CapriAceActionVoicePolicy.SelectContextual("NOT_STARTED","dance",0,"always",CapriMood.Happy,true).Cue=="avatar-failed","ACE04C1.3C failure unchanged");
Check(CapriAceActionVoicePolicy.SelectContextual("QUEUED","plan:dance,5",0,"always",CapriMood.Playful,true).Cue=="avatar-sequence-a","ACE04C1.3C sequence unchanged");
Check(CapriAceActionVoicePolicy.SelectContextual("STARTED","body",0,"always",CapriMood.Playful,true).Cue=="avatar-body-a","ACE04C1.3C transition unchanged");
Check(!CapriAceActionVoicePolicy.AllowsCue("minimal","avatar-dance-cheerful") && CapriAceActionVoicePolicy.AllowsCue("always","avatar-dance-cheerful"),"ACE04C1.3C dispatch guard");
Console.WriteLine($"ACE-04C1.3C flexible address and contextual feedback policy: {passed}/{passed} PASS");

var aceMonPrimary=new CapriAceMonitor("primary",new System.Drawing.Rectangle(0,0,1920,1080),new System.Drawing.Rectangle(0,0,1920,1040),true);
var aceMonLeft=new CapriAceMonitor("left",new System.Drawing.Rectangle(-1280,0,1280,1024),new System.Drawing.Rectangle(-1280,0,1280,984),false);
var aceMonAbove=new CapriAceMonitor("above",new System.Drawing.Rectangle(0,-900,1600,900),new System.Drawing.Rectangle(0,-900,1600,860),false);
var aceMonLayout=CapriAceWindowControlPolicy.OrderMonitors(new[]{aceMonAbove,aceMonLeft,aceMonPrimary});
Check(aceMonLayout.SequenceEqual(new[]{aceMonPrimary,aceMonLeft,aceMonAbove}),"ACE04C2A deterministic primary then coordinates");
Check(CapriAceWindowControlPolicy.OrderMonitors(new[]{aceMonPrimary,aceMonPrimary}).Length==0,"ACE04C2A duplicate rejected");
Check(CapriAceWindowControlPolicy.OrderMonitors(new[]{aceMonLeft}).Length==0,"ACE04C2A missing primary");
Check(CapriAceWindowControlPolicy.SameMonitorLayout(aceMonLayout,CapriAceWindowControlPolicy.OrderMonitors(new[]{aceMonLeft,aceMonAbove,aceMonPrimary})),"ACE04C2A reordered unchanged");
Check(!CapriAceWindowControlPolicy.SameMonitorLayout(aceMonLayout,new[]{aceMonPrimary}),"ACE04C2A topology change");
Check(CapriAceWindowControlPolicy.TryMonitorTarget("monitor-2",aceMonLayout,out var aceMonTarget) && aceMonTarget==aceMonLeft,"ACE04C2A indexed target");
Check(CapriAceWindowControlPolicy.TryMonitorTarget("monitor-primary",aceMonLayout,out aceMonTarget) && aceMonTarget==aceMonPrimary,"ACE04C2A primary");
Check(!CapriAceWindowControlPolicy.TryMonitorTarget("monitor-4",aceMonLayout,out _),"ACE04C2A unavailable");
Check(CapriAceWindowControlPolicy.TryParse("Capri, daftar monitor possession",out var aceMonWire) && aceMonWire=="window:monitor-list:current","ACE04C2A list");
Check(CapriAceWindowControlPolicy.TryParse("Capri pindahkan jendela ke monitor 2",out aceMonWire) && aceMonWire=="window:monitor-2:current","ACE04C2A numbered");
Check(CapriAceWindowControlPolicy.TryParse("Capri, geser jendela ke monitor utama",out aceMonWire) && aceMonWire=="window:monitor-primary:current","ACE04C2A primary parse");
Check(!CapriAceWindowControlPolicy.TryParse("Capri, pindahkan jendela ke monitor 17",out _),"ACE04C2A range");
Check(!CapriAceWindowControlPolicy.TryWire("window:monitor-02:current",out _,out _) && !CapriAceWindowControlPolicy.TryWire("window:monitor-2:firefox",out _,out _),"ACE04C2A bounded current only");
Check(!CapriAceWindowControlPolicy.TryParse("Capri, jangan pindahkan jendela ke monitor 2",out _) && !CapriAceWindowControlPolicy.TryParse("Capri, pindahkan jendela ke monitor 2?",out _),"ACE04C2A negation and question");
var aceMonOriginal=new System.Drawing.Rectangle(100,50,800,600);
Check(CapriAceWindowControlPolicy.TryMonitorGeometry(aceMonOriginal,aceMonPrimary.Work,aceMonLeft.Work,out var aceMonPlanned) && aceMonPlanned==new System.Drawing.Rectangle(-1180,50,800,600),"ACE04C2A negative coordinates");
Check(CapriAceWindowControlPolicy.TryMonitorGeometry(new System.Drawing.Rectangle(1500,800,800,600),aceMonPrimary.Work,aceMonLeft.Work,out aceMonPlanned) && aceMonPlanned==new System.Drawing.Rectangle(-800,384,800,600),"ACE04C2A clamp preserve size");
Check(CapriAceWindowControlPolicy.TryMonitorGeometry(aceMonOriginal,aceMonPrimary.Work,aceMonAbove.Work,out aceMonPlanned) && aceMonPlanned.Y==-850,"ACE04C2A upper monitor");
Check(!CapriAceWindowControlPolicy.TryMonitorGeometry(new System.Drawing.Rectangle(0,0,1500,1000),aceMonPrimary.Work,aceMonLeft.Work,out _),"ACE04C2A no implicit resize");
Check(CapriAceActionVoicePolicy.Window("VERIFIED · monitor-2","monitor-2")=="geometry","ACE04C2A verified cue");
Check(CapriAceActionVoicePolicy.Window("MONITOR_LIST","monitor-list")=="avatar-info","ACE04C2A list cue");
Check(CapriCommandSuggestionPolicy.Search("Capri pindahkan jendela ke monitor").Any(x=>x.Id=="Capri pindahkan jendela ke monitor utama"),"ACE04C2A discovery");
Console.WriteLine($"ACE-04C2A bounded multi-monitor window policy: {passed}/{passed} PASS");

var aceAdvWork=new System.Drawing.Rectangle(-1280,0,1281,985);
var aceAdvRaw=new System.Drawing.Rectangle(-1100,120,800,600);
Check(CapriAceWindowControlPolicy.TryParse("Capri fokuskan jendela",out var aceAdvWire) && aceAdvWire=="window:focus:current","ACE04C advanced focus");
Check(CapriAceWindowControlPolicy.TryParse("Capri, status jendela possession",out aceAdvWire) && aceAdvWire=="window:window-status:current","ACE04C advanced status");
Check(CapriAceWindowControlPolicy.TryParse("Capri, undo layout jendela",out aceAdvWire) && aceAdvWire=="window:undo-geometry:current","ACE04C advanced undo");
Check(CapriAceWindowControlPolicy.TryParse("Capri, snap kanan bawah",out aceAdvWire) && aceAdvWire=="window:layout-bottom-right:current","ACE04C advanced layout alias");
Check(new[]{"focus","window-status","undo-geometry","layout-fit","layout-top-left"}.All(x=>!CapriAceWindowControlPolicy.TryWire("window:"+x+":notepad",out _,out _)),"ACE04C advanced current only");
Check(!CapriAceWindowControlPolicy.TryParse("Capri, fokuskan jendela?",out _) && !CapriAceWindowControlPolicy.TryParse("Capri, jangan fokuskan jendela",out _),"ACE04C advanced not questions/negation");
Check(!CapriAceWindowControlPolicy.TryWire("window:layout-random:current",out _,out _),"ACE04C advanced finite");
Check(CapriAceWindowControlPolicy.TryGeometry("layout-fit",aceAdvRaw,aceAdvWork,out var aceAdvPlan) && aceAdvPlan==aceAdvWork,"ACE04C advanced fit");
Check(CapriAceWindowControlPolicy.TryGeometry("layout-top-left",aceAdvRaw,aceAdvWork,out aceAdvPlan) && aceAdvPlan==new System.Drawing.Rectangle(-1280,0,640,492),"ACE04C advanced top-left");
Check(CapriAceWindowControlPolicy.TryGeometry("layout-top-right",aceAdvRaw,aceAdvWork,out aceAdvPlan) && aceAdvPlan==new System.Drawing.Rectangle(-640,0,641,492),"ACE04C advanced top-right odd size");
Check(CapriAceWindowControlPolicy.TryGeometry("layout-bottom-left",aceAdvRaw,aceAdvWork,out aceAdvPlan) && aceAdvPlan==new System.Drawing.Rectangle(-1280,492,640,493),"ACE04C advanced bottom-left");
Check(CapriAceWindowControlPolicy.TryGeometry("layout-bottom-right",aceAdvRaw,aceAdvWork,out aceAdvPlan) && aceAdvPlan==new System.Drawing.Rectangle(-640,492,641,493),"ACE04C advanced bottom-right");
Check(!CapriAceWindowControlPolicy.TryGeometry("layout-top-left",aceAdvRaw,new System.Drawing.Rectangle(0,0,600,400),out _),"ACE04C advanced small work area");
var aceAdvMonitor=new CapriAceMonitor("fixture",new System.Drawing.Rectangle(-1280,0,1281,1024),aceAdvWork,true);
var aceAdvTarget=new CapriAceWindow(new IntPtr(100),200,300,"notepad",aceAdvRaw);
var aceAdvAfter=new System.Drawing.Rectangle(-1280,0,640,492);
var aceAdvUndo=new CapriAceUndo(aceAdvTarget,aceAdvRaw,aceAdvAfter,aceAdvMonitor,1000);
Check(CapriAceWindowControlPolicy.CanUndo(aceAdvUndo,aceAdvTarget,aceAdvAfter,aceAdvMonitor,999),"ACE04C advanced verified undo");
Check(!CapriAceWindowControlPolicy.CanUndo(aceAdvUndo,aceAdvTarget,aceAdvAfter,aceAdvMonitor,1000),"ACE04C advanced expiry");
Check(!CapriAceWindowControlPolicy.CanUndo(aceAdvUndo,aceAdvTarget with {Pid=201},aceAdvAfter,aceAdvMonitor,999),"ACE04C advanced identity");
Check(!CapriAceWindowControlPolicy.CanUndo(aceAdvUndo,aceAdvTarget,new System.Drawing.Rectangle(-1279,0,640,492),aceAdvMonitor,999),"ACE04C advanced manual movement");
Check(!CapriAceWindowControlPolicy.CanUndo(aceAdvUndo,aceAdvTarget,aceAdvAfter,aceAdvMonitor with {Device="other"},999),"ACE04C advanced monitor change");
Check(!CapriAceWindowControlPolicy.CanUndo(aceAdvUndo with {Before=new System.Drawing.Rectangle(100,100,800,600)},aceAdvTarget,aceAdvAfter,aceAdvMonitor,999),"ACE04C advanced unsafe original");
Check(CapriAceActionVoicePolicy.Window("VERIFIED","focus")=="window-focus" && CapriAceActionVoicePolicy.Window("NOT_VERIFIED","focus")=="unverified","ACE04C advanced focus verified only");
Check(CapriAceActionVoicePolicy.Window("VERIFIED","undo-geometry")=="geometry" && CapriAceActionVoicePolicy.Window("WINDOW_STATUS","window-status")=="avatar-info","ACE04C advanced feedback");
Check(CapriCommandSuggestionPolicy.Search("Capri fokuskan").Any(x=>x.Id=="Capri fokuskan jendela"),"ACE04C advanced discovery");
Check(CapriCommandSuggestionPolicy.Search("Capri, undo layout").Any(x=>x.Id=="Capri, undo layout jendela"),"ACE04C advanced undo discovery");
Console.WriteLine($"ACE-04C advanced focus, layout and undo policy: {passed}/{passed} PASS");
var livingFrom=new System.Drawing.Rectangle(20,20,160,120);
var livingTo=new System.Drawing.Rectangle(400,30,160,120);
Check(CapriAcePossessionPolicy.TransferRoute(true,true,true,true,livingFrom,livingTo),"Living transfer exposed");
Check(!CapriAcePossessionPolicy.TransferRoute(false,true,true,true,livingFrom,livingTo),"Living transfer hidden source reveal");
Check(!CapriAcePossessionPolicy.TransferRoute(true,false,true,true,livingFrom,livingTo),"Living transfer occluded source");
Check(!CapriAcePossessionPolicy.TransferRoute(true,true,false,true,livingFrom,livingTo),"Living transfer occluded destination");
Check(!CapriAcePossessionPolicy.TransferRoute(true,true,true,false,livingFrom,livingTo),"Living transfer unsafe");
Check(!CapriAcePossessionPolicy.TransferRoute(true,true,true,true,livingFrom,livingFrom),"Living transfer same anchor");
Check(CapriAcePossessionPolicy.WindowReaction(livingFrom,livingTo,false,false)=="move","Living move");
Check(CapriAcePossessionPolicy.WindowReaction(livingFrom,new System.Drawing.Rectangle(20,20,180,120),false,false)=="resize","Living resize");
Check(CapriAcePossessionPolicy.WindowReaction(livingFrom,livingFrom,false,true)=="focus","Living focus gain");
Check(CapriAcePossessionPolicy.WindowReaction(livingFrom,livingFrom,true,false)=="","Living focus loss ignored");
Check(CapriAcePossessionPolicy.WindowReaction(System.Drawing.Rectangle.Empty,livingTo,false,true)=="","Living initial sample");
Check(CapriAcePossessionPolicy.ReactionKind("move",true,true,true)==3,"Living border preferred");
Check(CapriAcePossessionPolicy.ReactionKind("focus",true,true,true)==2,"Living peek preferred");
Check(CapriAcePossessionPolicy.ReactionKind("resize",true,false,false)==1,"Living enabled effect fallback");
Check(CapriAcePossessionPolicy.ReactionKind("move",false,false,false)==0,"Living respect disabled effects");
Check(!CapriAcePossessionPolicy.ReactionReady(449,0,0) && CapriAcePossessionPolicy.ReactionReady(450,0,0),"Living debounce");
Check(!CapriAcePossessionPolicy.ReactionReady(450,0,5000),"Living cooldown");
Check(CapriAcePossessionPolicy.FollowReady(true,true,true,8000,0,0),"Living stable foreground");
Check(!CapriAcePossessionPolicy.FollowReady(false,true,true,8000,0,0),"Living explicit opt-in");
Check(!CapriAcePossessionPolicy.FollowReady(true,false,true,8000,0,0),"Living activity protection");
Check(!CapriAcePossessionPolicy.FollowReady(true,true,false,8000,0,0),"Living changed target");
Check(!CapriAcePossessionPolicy.FollowReady(true,true,true,7999,0,0),"Living dwell");
Check(!CapriAcePossessionPolicy.FollowReady(true,true,true,8000,0,60000),"Living follow cooldown");
Console.WriteLine($"ACE-04D/E/F living possession transfer and reaction policy: {passed}/{passed} PASS");
Check(CapriAcePossessionPolicy.ActivationStep("minimized",false,true,false,false)=="restore","Restore focus minimized");
Check(CapriAcePossessionPolicy.ActivationStep("minimized",false,true,true,false)=="wait","Restore focus wait restore");
Check(CapriAcePossessionPolicy.ActivationStep("normal",false,true,true,false)=="focus","Restore focus restored then focus");
Check(CapriAcePossessionPolicy.ActivationStep("normal",false,true,true,true)=="wait","Restore focus no retry");
Check(CapriAcePossessionPolicy.ActivationStep("normal",true,true,true,true)=="ready","Restore focus verified");
Check(CapriAcePossessionPolicy.ActivationStep("maximized",false,true,false,false)=="focus","Restore focus maximized");
Check(CapriAcePossessionPolicy.ActivationStep("normal",true,false,false,false)=="ready","Restore focus already active no mutation");
Check(CapriAcePossessionPolicy.ActivationStep("minimized",false,false,false,false)=="permission","Restore focus permission");
Check(CapriAcePossessionPolicy.ActivationStep("normal",true,false,true,false)=="permission","Restore focus revoked");
Check(CapriAcePossessionPolicy.ActivationStep("minimized",false,true,true,true)=="invalid","Restore focus reminimized");
Check(new[]{"hidden","closed","changed","unknown"}.All(state=>CapriAcePossessionPolicy.ActivationStep(state,false,true,false,false)=="invalid"),"Restore focus invalid targets");
Check(CapriAcePossessionPolicy.ActivationContextStable(new IntPtr(1),new IntPtr(2),new IntPtr(1)),"Restore focus original foreground");
Check(CapriAcePossessionPolicy.ActivationContextStable(new IntPtr(1),new IntPtr(2),new IntPtr(2)),"Restore focus target foreground");
Check(!CapriAcePossessionPolicy.ActivationContextStable(new IntPtr(1),new IntPtr(2),new IntPtr(3)),"Restore focus user takeover");
Check(CapriAcePossessionPolicy.SelectionLabel(new CapriAceWindow(new IntPtr(1),2,3,"notepad",System.Drawing.Rectangle.Empty))=="minimized","Restore focus inventory label");
Console.WriteLine($"ACE living possession restore and focus policy: {passed}/{passed} PASS");
var visSize=new System.Drawing.Size(240,180);
var visFull=new System.Drawing.Rectangle(System.Drawing.Point.Empty,visSize);
Check(CapriPossessionPolicy.VisualProfile("off") && CapriPossessionPolicy.VisualProfile("soft") && CapriPossessionPolicy.VisualProfile("bouncy"),"ACE visual finite profiles");
Check(!CapriPossessionPolicy.VisualProfile("random"),"ACE visual invalid profile");
Check(CapriPossessionPolicy.VisualSettle(visSize,0,"off")==visFull,"ACE visual off baseline");
Check(CapriPossessionPolicy.VisualSettle(visSize,-1,"bouncy")==visFull,"ACE visual negative elapsed");
Check(CapriPossessionPolicy.VisualSettle(visSize,900,"bouncy")==visFull,"ACE visual terminal baseline");
Check(CapriPossessionPolicy.VisualSettle(visSize,0,"bouncy").Height<CapriPossessionPolicy.VisualSettle(visSize,0,"soft").Height,"ACE visual strength");
Check(CapriPossessionPolicy.VisualSettle(visSize,180,"bouncy").Width<visSize.Width,"ACE visual alternating squash");
Check(System.Linq.Enumerable.Range(0,900).All(t=>visFull.Contains(CapriPossessionPolicy.VisualSettle(visSize,t,"bouncy"))),"ACE visual bounded frames");
Check(System.Linq.Enumerable.Range(0,900).All(t=>CapriPossessionPolicy.VisualSettle(visSize,t,"soft").Width>0 && CapriPossessionPolicy.VisualSettle(visSize,t,"soft").Height>0),"ACE visual positive dimensions");
Check(CapriPossessionPolicy.VisualEchoAlpha(0)==0 && CapriPossessionPolicy.VisualEchoAlpha(150)>0,"ACE visual echo fade in");
Check(CapriPossessionPolicy.VisualEchoAlpha(600)>CapriPossessionPolicy.VisualEchoAlpha(1000),"ACE visual echo fade out");
Check(CapriPossessionPolicy.VisualEchoAlpha(-1)==0 && CapriPossessionPolicy.VisualEchoAlpha(1200)==0,"ACE visual echo lifetime");
Check(System.Linq.Enumerable.Range(0,1201).All(t=>CapriPossessionPolicy.VisualEchoAlpha(t)<=112),"ACE visual echo opacity cap");
var visWork=new System.Drawing.Rectangle(0,0,1200,900);
var visEcho=new System.Drawing.Rectangle(20,20,240,180);
var visPrimary=new System.Drawing.Rectangle(500,20,240,180);
Check(CapriPossessionPolicy.VisualEchoSafe(visEcho,visPrimary,visWork,true,true),"ACE visual two exposed windows");
Check(!CapriPossessionPolicy.VisualEchoSafe(visEcho,visEcho,visWork,true,true),"ACE visual no overlap");
Check(!CapriPossessionPolicy.VisualEchoSafe(visEcho,visPrimary,visWork,false,true),"ACE visual covered");
Check(!CapriPossessionPolicy.VisualEchoSafe(visEcho,visPrimary,visWork,true,false),"ACE visual UI cover");
Check(!CapriPossessionPolicy.VisualEchoSafe(new System.Drawing.Rectangle(-20,20,240,180),visPrimary,visWork,true,true),"ACE visual offscreen");
Check(CapriPossessionPolicy.VisualAllowed(true,true,true,true,true,false),"ACE visual safe idle");
Check(!CapriPossessionPolicy.VisualAllowed(false,true,true,true,true,false),"ACE visual permission");
Check(!CapriPossessionPolicy.VisualAllowed(true,false,true,true,true,false),"ACE visual attached only");
Check(!CapriPossessionPolicy.VisualAllowed(true,true,false,true,true,false),"ACE visual activity guard");
Check(!CapriPossessionPolicy.VisualAllowed(true,true,true,false,true,false),"ACE visual transition guard");
Check(!CapriPossessionPolicy.VisualAllowed(true,true,true,true,false,false),"ACE visual exposure guard");
Check(!CapriPossessionPolicy.VisualAllowed(true,true,true,true,true,true),"ACE visual static motion guard");
Console.WriteLine($"ACE-04G/H advanced visual interaction policy: {passed}/{passed} PASS");

var aceFinalDefault=CapriAceVisualPreferences.Default;
var aceFinalOff=CapriAceVisualPreferences.SafeOff;
Check(aceFinalDefault.Profile=="off" && !aceFinalDefault.Echo && aceFinalDefault.Reactions,"ACE final default compatibility");
Check(!aceFinalOff.Reactions && !aceFinalOff.Echo && aceFinalOff.Profile=="off","ACE final corrupt safe off");
Check(CapriAceVisualPreferences.Parse("bouncy,1,0")==new CapriAceVisualPreferences("bouncy",true,false),"ACE final valid parse");
Check(CapriAceVisualPreferences.Parse("soft,0,1").Format()=="soft,0,1","ACE final roundtrip");
Check(CapriAceVisualPreferences.Parse("off,0,1")==aceFinalDefault,"ACE final default roundtrip");
Check(CapriAceVisualPreferences.Parse("bouncy,1,1,1")==aceFinalOff,"ACE final no fourth field");
Check(CapriAceVisualPreferences.Parse("bouncy,yes,1")==aceFinalOff,"ACE final invalid bool");
Check(CapriAceVisualPreferences.Parse("unknown,1,1")==aceFinalOff,"ACE final invalid profile");
Check(CapriAceVisualPreferences.Parse("soft,1,1\n")==aceFinalOff,"ACE final no trailing text");
Check(CapriAceVisualPreferences.Parse(null)==aceFinalOff && CapriAceVisualPreferences.Load(null)==aceFinalOff,"ACE final missing root");
var aceFinalRoot=System.IO.Path.Combine(System.IO.Path.GetTempPath(),"capri-ace-final-"+Guid.NewGuid().ToString("N"));
try
{
    Check(CapriAceVisualPreferences.Load(aceFinalRoot)==aceFinalDefault,"ACE final absent preference");
    var value=new CapriAceVisualPreferences("bouncy",true,false);
    Check(CapriAceVisualPreferences.Save(aceFinalRoot,value),"ACE final save");
    Check(CapriAceVisualPreferences.Load(aceFinalRoot)==value,"ACE final persisted reload");
    Check(!CapriAceVisualPreferences.Save(aceFinalRoot,new CapriAceVisualPreferences("invalid",true,true)) &&
        CapriAceVisualPreferences.Load(aceFinalRoot)==value,"ACE final invalid save no mutation");
    Check(CapriAceVisualPreferences.Save(aceFinalRoot,aceFinalDefault) && CapriAceVisualPreferences.Load(aceFinalRoot)==aceFinalDefault,"ACE final reset");
    System.IO.File.WriteAllText(CapriAceVisualPreferences.PathFor(aceFinalRoot),"bouncy,1,1,1");
    Check(CapriAceVisualPreferences.Load(aceFinalRoot)==aceFinalOff,"ACE final corrupt file");
}
finally{if(System.IO.Directory.Exists(aceFinalRoot))System.IO.Directory.Delete(aceFinalRoot,true);}
Check(CapriCommandSuggestionPolicy.Guide("menarilah").Contains("Capri, joget") &&
    !CapriCommandSuggestionPolicy.Guide("menarilah").Contains("Capri, menarilah"),"ACE final alias guide");
Check(CapriCommandSuggestionPolicy.Guide("Capri layout").Contains("Capri layout kiri atas"),"ACE final flexible address guide");
Check(CapriCommandSuggestionPolicy.Guide("window").Contains("fokuskan jendela"),"ACE final window guide");
Check(CapriCommandSuggestionPolicy.Guide("possession").Contains("daftar jendela"),"ACE final possession guide");
Check(CapriCommandSuggestionPolicy.Guide("x\ny")=="Filter tidak valid.","ACE final control rejection");
Check(CapriCommandSuggestionPolicy.Guide("zzzzzzzzzz")=="Tidak ada contoh yang cocok.","ACE final no invented result");
Console.WriteLine($"ACE finalization preferences and command guide: {passed}/{passed} PASS");

// CUI discovery uses the existing AIE/ACE policy dependency graph.
Check(CapriCommandSuggestionPolicy.Search("Capri, start gesture").Any(x=>x.Id=="Capri, aktifkan gesture") &&
       CapriCommandSuggestionPolicy.Search("Capri, OCR").Any(x=>x.Id=="Capri, baca teks di layar") &&
       CapriCommandSuggestionPolicy.Search("Capri, buka folder screenshot").Any(x=>x.Id=="Capri, buka folder screenshot"),
    "CUI local commands discoverable as drafts");
Check(CapriCommandSuggestionPolicy.Search("Capri, cari tombol Settings").Any(x=>x.Id=="Capri, cari tombol Settings"),
    "CUI distinct literal target in suggestion");
var cuiDraftRows=CapriCommandSuggestionPolicy.Search("Capri, screenshot");
Check(cuiDraftRows.Any(x=>x.Id=="Capri, screenshot layar ini") &&
      cuiDraftRows.Any(x=>x.Id=="Capri, screenshot area") &&
      cuiDraftRows.Any(x=>x.Id=="Capri, screenshot jendela di bawah kursor"),"CUI screenshot scopes discoverable");
var cuiOpenDraft=CapriCommandSuggestionPolicy.Search("Capri, buka screenshot terakhir").First(x=>x.Id=="Capri, buka screenshot terakhir");
Check(CapriCommandSuggestionPolicy.TrySelectDraft("Capri, buka screenshot terakhir",cuiOpenDraft,out var cuiSelectedDraft) &&
      cuiSelectedDraft==cuiOpenDraft.Id && cuiOpenDraft.Kind=="command","CUI saved screenshot selection remains draft only");
Check(CapriCommandSuggestionPolicy.Search("Capri, stop gesture").Any(x=>x.Id=="Capri, matikan gesture") &&
      CapriCommandSuggestionPolicy.Search("Capri, status gesture").Any(x=>x.Id=="Capri, status gesture"),"CUI gesture lifecycle discovery");
Console.WriteLine($"CUI recommendation policy: {passed}/{passed} PASS");

// Living Companion synthetic policy tests.
var livingTest=new CapriLivingSchedule();
Check(CapriLivingPreferences.Default==new CapriLivingPreferences(true,false,false,10,30),"Living startup only default");
Check(CapriLivingPreferences.TryParse("1,1,1,3,10",out var livingPrefs) && livingPrefs.Format()=="1,1,1,3,10","Living tuning roundtrip");
foreach(var bad in new[]{"1,1,1,2,10","1,1,1,30,3","1,1,2,3,10","1,1,1,3,121","1,1,1,3,10\n"})
    Check(!CapriLivingPreferences.TryParse(bad,out _),"Living invalid tuning");
livingTest.Configure(livingPrefs);livingTest.Ready(1000,true);
Check(livingTest.Tick(2000,true,true,true,0,0)==CapriLivingEvent.None,"Living settle");
Check(livingTest.Tick(3000,true,false,true,0,0)==CapriLivingEvent.None,"Living wait idle");
Check(livingTest.Tick(5000,true,true,true,0,0)==CapriLivingEvent.Startup,"Living greeting once");
livingTest.Ready(6000,true);
Check(livingTest.Tick(6000,true,true,true,0,0)==CapriLivingEvent.None && livingTest.DueAt==186000,"Living repeat ready");
Check(livingTest.Tick(186000,true,true,true,0,0)==CapriLivingEvent.Speech,"Living speech");
livingTest.Tick(187000,true,true,true,0,1);
Check(livingTest.Tick(200000,true,false,true,0,1)==CapriLivingEvent.None && livingTest.DueAt==-1,"Living busy resets");
Check(livingTest.Tick(201000,true,true,true,0,1)==CapriLivingEvent.None && livingTest.DueAt==381000,"Living new countdown");
Check(livingTest.Tick(381000,true,true,true,0,1)==CapriLivingEvent.Expression,"Living expression");
livingTest.Configure(livingPrefs with{Speech=false});
Check(livingTest.Tick(382000,true,true,false,0,1)==CapriLivingEvent.None && livingTest.DueAt==-1,"Living unsupported mode");
var expiredLiving=new CapriLivingSchedule();
expiredLiving.Configure(CapriLivingPreferences.Default);expiredLiving.Ready(0,true);
Check(expiredLiving.Tick(90000,true,true,true,0,0)==CapriLivingEvent.None,"Living expired greeting");
var otherLiving=new CapriLivingSchedule();
otherLiving.Configure(CapriLivingPreferences.Default);otherLiving.Ready(0,false);otherLiving.Ready(1000,true);
Check(otherLiving.Tick(5000,true,true,true,0,0)==CapriLivingEvent.None,"Living no switch greeting");
foreach(var m in Enum.GetValues<CapriMood>())
{
    string cue=CapriLivingSchedule.Cue(CapriLivingEvent.Speech,m,0,"");
    Check(CapriAceActionVoicePolicy.Valid(cue) && CapriAceActionVoicePolicy.Phrase(cue).Length>0,"Living finite mood cue");
    Check(CapriLivingSchedule.Cue(CapriLivingEvent.Speech,m,0,cue)!=cue,"Living no immediate repeat");
    string expr=CapriLivingSchedule.Expression(m,0,"");
    Check(CapriAceFacePolicy.TryId(expr,out _) && CapriLivingSchedule.Expression(m,0,expr)!=expr,"Living finite face cue");
}
var newTalkCues=new[]{"small-win","soundtrack","odd-idea","plot-twist","breather","curiosity"};
var scheduledTalkCues=Enum.GetValues<CapriMood>()
    .SelectMany(mood=>Enumerable.Range(0,20).Select(roll=>
        CapriLivingSchedule.Cue(CapriLivingEvent.Speech,mood,roll,"")))
    .ToHashSet();
foreach(string topic in newTalkCues)
{
    string cue="living-talk-"+topic;
    Check(scheduledTalkCues.Contains(cue) && CapriAceActionVoicePolicy.Valid(cue) &&
        CapriAceActionVoicePolicy.Phrase(cue).Length>0,"Living topic has scheduled speech: "+topic);
}
var livingRoot=Path.Combine(Path.GetTempPath(),"capri-living-test-"+Guid.NewGuid().ToString("N"));
try{
    Check(CapriLivingPreferences.Load(livingRoot)==CapriLivingPreferences.Default,"Living missing preference");
    Check(CapriLivingPreferences.Save(livingRoot,livingPrefs) && CapriLivingPreferences.Load(livingRoot)==livingPrefs,"Living persistence");
    File.WriteAllText(CapriLivingPreferences.PathFor(livingRoot),"invalid");
    Check(CapriLivingPreferences.Load(livingRoot)==CapriLivingPreferences.SafeOff,"Living corrupt safe off");
}finally{if(Directory.Exists(livingRoot))Directory.Delete(livingRoot,true);}
Console.WriteLine($"Living Companion scheduler and bank policy: {passed}/{passed} PASS");

foreach(var (hour,cue) in new[]{(0,"living-start-night"),(5,"living-start-morning"),(10,"living-start-morning"),(11,"living-start-afternoon"),(14,"living-start-afternoon"),(15,"living-start-evening"),(18,"living-start-evening"),(19,"living-start-night"),(23,"living-start-night")})
    Check(CapriLivingSchedule.StartupCue(hour,0)==cue && CapriAceActionVoicePolicy.Valid(cue),"Living time greeting boundary");
Check(CapriLivingSchedule.StartupCue(-1,0)=="living-start-a" &&
      CapriLivingSchedule.StartupCue(24,0)=="living-start-a","Living invalid hour fallback");
Check(CapriLivingSchedule.StartupCue(7,1)=="living-start-b","Living neutral variant");
Console.WriteLine($"Living lifecycle greeting policy: {passed}/{passed} PASS");

Check(CapriLivingSchedule.AmbientIdleThresholdMs(30)==30000 &&
      CapriLivingSchedule.AmbientIdleThresholdMs(1)==5000,"Living ambient idle bounds");
int livingQuietCalls=0;
bool LivingBusyInput(){livingQuietCalls++;return false;}
Check(CapriLivingSchedule.InputAllows(true,LivingBusyInput) && livingQuietCalls==0,
      "Living startup dispatch ignores ordinary input");
Check(CapriLivingSchedule.InputAllows(true,LivingBusyInput) && livingQuietCalls==0,
      "Living startup playback ignores ordinary input");
Check(!CapriLivingSchedule.InputAllows(false,LivingBusyInput) && livingQuietCalls==1,
      "Living ambient dispatch requires quiet");
Check(!CapriLivingSchedule.InputAllows(false,LivingBusyInput) && livingQuietCalls==2,
      "Living ambient playback still cancels on input");
Check(CapriLivingSchedule.InputAllows(false,()=>true),"Living quiet ambient allowed");
var livingRuntimeTest=new CapriLivingSchedule();
livingRuntimeTest.Configure(livingPrefs);
livingRuntimeTest.Ready(1000,true);
Check(livingRuntimeTest.StartupPending && livingRuntimeTest.StartupState=="pending","Living startup pending");
Check(livingRuntimeTest.Tick(5000,true,false,true,0,0)==CapriLivingEvent.None && livingRuntimeTest.StartupPending,"Living blocked startup stays pending");
Check(livingRuntimeTest.Tick(6000,true,true,true,0,0)==CapriLivingEvent.Startup &&
      !livingRuntimeTest.StartupPending && livingRuntimeTest.StartupState=="selected","Living startup selection diagnostic");
Check(livingRuntimeTest.Tick(7000,true,true,false,0,0,speechAvailable:false)==CapriLivingEvent.None &&
      livingRuntimeTest.DueAt==-1,"Living silent speech cannot schedule");
Check(livingRuntimeTest.Tick(8000,true,true,true,0,0,speechAvailable:false)==CapriLivingEvent.None &&
      livingRuntimeTest.DueAt==188000,"Living silent still schedules expression");
Check(livingRuntimeTest.Tick(188000,true,true,true,0,0,speechAvailable:false)==CapriLivingEvent.Expression,"Living silent only expression");
Check(expiredLiving.StartupState=="expired" && !expiredLiving.StartupPending,"Living expiry diagnostic");
var stoppedLiving=new CapriLivingSchedule();stoppedLiving.Configure(livingPrefs);stoppedLiving.Ready(0,true);stoppedLiving.Stop();
Check(stoppedLiving.StartupState=="stopped" && !stoppedLiving.StartupPending,"Living stop diagnostic");
var livingInputStartup=new CapriLivingSchedule();
livingInputStartup.Configure(livingPrefs);livingInputStartup.Ready(1000,true);
Check(livingInputStartup.Tick(2999,true,CapriLivingSchedule.InputAllows(true,()=>false),true,0,0)==CapriLivingEvent.None,
      "Living startup retains ready settle");
Check(livingInputStartup.Tick(3000,true,CapriLivingSchedule.InputAllows(true,()=>false),true,0,0)==CapriLivingEvent.Startup,
      "Living startup dispatch with ordinary desktop input");
Check(livingInputStartup.Tick(3250,true,CapriLivingSchedule.InputAllows(false,()=>false),true,0,0)==CapriLivingEvent.None &&
      livingInputStartup.DueAt==-1,"Living no repeat and ambient countdown stays blocked");
Console.WriteLine($"Living runtime diagnostic policy: {passed}/{passed} PASS");

// Voice Dialogue Bank: same schema, fixed IDs, external reload and complete file.
var dialogueRoot=Path.Combine(Path.GetTempPath(),"capri-dialogue-test-"+Guid.NewGuid().ToString("N"));
try{
    Directory.CreateDirectory(Path.Combine(dialogueRoot,"config"));
    var dialogueDefaults=new System.Collections.Generic.Dictionary<string,string>{
        ["ace.living-start-a"]=CapriAceActionVoicePolicy.DefaultPhrase("living-start-a"),
        ["ace.living-start-b"]=CapriAceActionVoicePolicy.DefaultPhrase("living-start-b")};
    File.WriteAllText(CapriDialogueBank.DefaultPath(dialogueRoot),CapriDialogueBank.Serialize(dialogueDefaults));
    CapriDialogueBank.Root=dialogueRoot;
    Check(CapriAceActionVoicePolicy.Phrase("living-start-a")==dialogueDefaults["ace.living-start-a"],"Dialogue defaults");
    CapriDialogueBank.Save(dialogueRoot,"{\"version\":1,\"phrases\":{\"ace.living-start-a\":\"Halo, aku siap menemani! \"}}".Replace("! ","!"));
    Check(CapriDialogueBank.Read(CapriDialogueBank.UserPath(dialogueRoot)).Count==2,"Dialogue full file");
    Check(CapriAceActionVoicePolicy.Phrase("living-start-a")=="Halo, aku siap menemani!" &&
        CapriAceActionVoicePolicy.Phrase("living-start-b")==dialogueDefaults["ace.living-start-b"],"Dialogue edited only");
    File.WriteAllText(CapriDialogueBank.UserPath(dialogueRoot),"{\"version\":1,\"phrases\":{\"ace.living-start-a\":\"Selamat datang kembali!\"}}");
    Check(CapriAceActionVoicePolicy.Phrase("living-start-a")=="Selamat datang kembali!","Dialogue live reload");
    File.WriteAllText(CapriDialogueBank.UserPath(dialogueRoot),"{\"version\":1,\"phrases\":{\"unknown\":\"Invalid cue text.\"}}");
    Check(CapriAceActionVoicePolicy.Phrase("living-start-a")==dialogueDefaults["ace.living-start-a"],"Dialogue unknown ID fallback");
    Check(!CapriDialogueBank.ValidText("bad") && !CapriDialogueBank.ValidText("Invalid\nline") &&
        CapriDialogueBank.ValidText("Kalimat baru yang valid."),"Dialogue validation");
}finally{CapriDialogueBank.Root=null;if(Directory.Exists(dialogueRoot))Directory.Delete(dialogueRoot,true);}
Console.WriteLine($"Voice Dialogue Bank policy: {passed}/{passed} PASS");
