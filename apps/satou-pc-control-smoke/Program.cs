using Satou.Desktop;

int passed = 0;
void Check(bool condition, string label)
{
    if (!condition) throw new InvalidOperationException("H36-B1 failed: " + label);
    passed++;
}
var dir = Path.Combine(Path.GetTempPath(),
    "satou-h36b1-" + Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(dir);
try
{
    var defaults = CapriPcControlPreferences.Default;
    Check(!defaults.Enabled, "default off");
    Check(defaults.ApprovalMode == "ask_first", "ask first by default");
    Check(defaults.PauseOnPointerMotion, "pointer takeover always on");
    Check(defaults.ResumeMode == "confirm", "resume always with confirmation");
    Check(defaults.Valid, "safe defaults valid");
    Check(!(defaults with { ApprovalMode = "automatic" }).Valid, "no automatic mode");
    Check(!(defaults with { PauseOnPointerMotion = false }).Valid,
          "cannot disable physical takeover");
    Check(!(defaults with { ResumeMode = "open_palm" }).Valid,
          "open palm cannot arm PC");
    Check(!CapriPcControlPreferences.Save(dir, defaults with {
        ApprovalMode = "automatic" }), "invalid preferences cannot persist");
    Check(CapriPcControlPreferences.Save(dir, defaults with {
        Enabled = true, ApprovalMode = "manual"
    }), "owner local preference persisted");
    var saved = CapriPcControlPreferences.Load(dir);
    Check(saved.Enabled && saved.ApprovalMode == "manual",
          "local preference loaded");
    Check(CapriPcControlPreferences.Load(null) == defaults,
          "missing project root stays off");

    var manager = new CapriPcControlManager();
    Check(manager.State == CapriPcControlState.Off && !manager.HasSession,
          "never auto start with remembered Enabled=true");
    Check(!manager.ObservationAllowed && !manager.PcInputEnabled,
          "no initial observation and no PC action permission");
    var invalid = manager.Start(saved, approvedByUser: false,
        capriActive: true, agentDesktopOptIn: true,
        gestureRunning: false, nowMs: 1000);
    Check(manager.State == CapriPcControlState.Off,
          "no consent never arms PC");
    manager.Start(defaults, true, true, true, false, 1000);
    Check(!manager.HasSession, "opt in preference is required");
    manager.Start(saved, true, true, false, false, 1000);
    Check(!manager.HasSession, "Agent Desktop opt in is required");
    manager.Start(saved, true, true, true, true, 1000);
    Check(!manager.HasSession, "cannot run while gesture active");
    manager.Start(saved, true, false, true, false, 1000);
    Check(!manager.HasSession, "cannot run for Satou or inactive Capri");

    var active = manager.Start(saved, true, true, true, false, 1000);
    Check(manager.State == CapriPcControlState.ArmedReadOnly &&
          manager.ObservationAllowed && !manager.PcInputEnabled,
          "approved live UI permits read-only state, never inputs");
    var startGen = manager.Generation;
    manager.Start(saved, true, true, true, false, 1002);
    Check(manager.Generation == startGen, "duplicate start denied");

    manager.ObservePointer(100, 100, 1050);
    manager.ObservePointer(200, 200, 1200);
    Check(manager.State == CapriPcControlState.ArmedReadOnly,
          "button settling grace does not immediately pause");
    manager.ObservePointer(200, 200, 1720);
    manager.ObservePointer(204, 204, 1730);
    Check(manager.State == CapriPcControlState.ArmedReadOnly,
          "small movements below 6px radius do not pause");
    manager.ObservePointer(220, 204, 1800);
    Check(manager.State == CapriPcControlState.PausedTakeover &&
          !manager.ObservationAllowed && !manager.PcInputEnabled,
          "larger cursor displacement pauses and revokes observation");
    Check(manager.Generation > startGen, "takeover invalidates old session generation");
    manager.ObservePointer(500, 500, 2000);
    Check(manager.State == CapriPcControlState.PausedTakeover,
          "mouse movement cannot auto rearm PC");
    manager.Resume(false, false, true, 2100);
    Check(manager.State == CapriPcControlState.PausedTakeover,
          "resume requires consent");
    manager.Resume(true, true, true, 2100);
    Check(manager.State == CapriPcControlState.PausedTakeover,
          "gesture engine blocks PC resume");
    manager.Resume(true, false, false, 2100);
    Check(manager.State == CapriPcControlState.PausedTakeover,
          "held physical mouse button blocks PC resume");
    manager.Resume(true, false, true, 2100);
    Check(manager.State == CapriPcControlState.ArmedReadOnly &&
          !manager.PcInputEnabled, "fresh consent only returns to read-only state");
    manager.Stop();
    Check(manager.State == CapriPcControlState.Off &&
          !manager.HasSession && !manager.ObservationAllowed &&
          !manager.PcInputEnabled, "stop releases all PC state");
    var stoppedGen = manager.Generation;
    manager.Stop();
    Check(manager.Generation > stoppedGen, "repeated STOP is safe");
    manager.ObservePointer(300, 300, 3000);
    Check(manager.State == CapriPcControlState.Off, "cursor cannot arm after STOP");

    string file = CapriPcControlPreferences.PathFor(dir);
    File.WriteAllText(file,
        "{\"Enabled\":true,\"ApprovalMode\":\"automatic\",\"PauseOnPointerMotion\":false}");
    Check(CapriPcControlPreferences.Load(dir) == defaults,
          "malformed/local unsafe config reverts OFF");
}
finally
{
    Directory.Delete(dir, recursive: true);
}
Console.WriteLine($"H36-B1 PC Control manager smoke: {passed}/{passed} PASS");
