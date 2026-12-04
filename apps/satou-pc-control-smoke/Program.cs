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

    // C3B.1: local GUI configuration is NOT a takeover or action grant.
    var local = new CapriPcControlManager();
    local.Start(saved, true, true, true, false, 1000);
    local.ObservePointer(100, 100, 1800);
    local.ObservePointer(260, 260, 1820,
                         trustedPcSettingsNavigation: true);
    Check(local.State == CapriPcControlState.ArmedReadOnly &&
          !local.PcInputEnabled,
          "moving within trusted PC Settings does not pause or authorize PC input");
    local.ObservePointer(310, 270, 1850,
                         trustedPcSettingsNavigation: true);
    Check(local.State == CapriPcControlState.ArmedReadOnly,
          "multiple trusted Settings movements remain read-only");
    local.RebaselinePointer(420, 420);
    local.ObservePointer(421, 421, 1860);
    Check(local.State == CapriPcControlState.ArmedReadOnly,
          "modal close rebaseline prevents retroactive pointer pause");
    local.ObservePointer(450, 421, 1870);
    Check(local.State == CapriPcControlState.PausedTakeover &&
          !local.PcInputEnabled,
          "movement after consent or outside Settings still revokes PC session");
    local.ObservePointer(900, 900, 1900,
                         trustedPcSettingsNavigation: true);
    Check(local.State == CapriPcControlState.PausedTakeover,
          "trusted Settings navigation cannot auto-resume PAUSED");
    local.RebaselinePointer(1000, 1000);
    Check(local.State == CapriPcControlState.PausedTakeover,
          "pointer rebaseline cannot change a paused session");
    local.Stop();
    Check(!local.HasSession, "trusted Settings path still obeys STOP");


    // H36-C2: immutable, bounded wire event; never an Agent Desktop action.
    string nonce = new string('a', 64);
    string session = new string('1', 32);
    string? packet = CapriPcSessionWire.Packet(
        nonce, session, "start", 1, 1, true);
    Check(packet != null, "valid PC lifecycle packet is constructed");
    using (var parsed = System.Text.Json.JsonDocument.Parse(packet!))
    {
        var root = parsed.RootElement;
        Check(root.GetProperty("type").GetString() == "pc.session",
              "PC lifecycle message has dedicated packet type");
        var payload = root.GetProperty("payload");
        Check(payload.GetProperty("session_id").GetString() == session,
              "session ID is fixed length and preserved");
        Check(payload.GetProperty("nonce").GetString() == nonce,
              "private launch nonce is passed only over local pipe");
        Check(payload.GetProperty("sequence").GetInt64() == 1 &&
              payload.GetProperty("generation").GetInt64() == 1,
              "version and event sequence are both monotonic");
        Check(payload.GetProperty("confirmed").GetBoolean(),
              "explicit session confirmation is preserved");
        Check(root.GetProperty("request_id").GetString()!.StartsWith("pc-"),
              "bounded PC request namespace");
    }
    Check(CapriPcSessionWire.Packet(nonce, session,
              "resume", 2, 2, false) == null,
          "resume cannot be emitted without new UI approval");
    Check(CapriPcSessionWire.Packet(nonce, session,
              "heartbeat", 2, 3, true) == null,
          "heartbeat never carries approval");
    Check(CapriPcSessionWire.Packet(nonce, session,
              "execute", 2, 3, false) == null,
          "no PC action commands in lifecycle channel");
    Check(CapriPcSessionWire.Packet(nonce, session,
              "start", 1, 0, true) == null,
          "replay-prone sequence is invalid");
    Check(CapriPcSessionWire.Packet("INVALID", session,
              "start", 1, 1, true) == null,
          "untrusted nonce is rejected");
    Check(CapriPcSessionWire.Packet(nonce, session,
              "pause", 2, 2, false) is not null,
          "pointer takeover pause packet available");
    Check(CapriPcSessionWire.Packet(nonce, session,
              "stop", 3, 3, false) is not null,
          "owner STOP revocation packet available");
    // H36-C3B: separate typed action channel; never a lifecycle ACK.
    string? proposal = CapriPcActionWire.Prepare(nonce, session, 3, out string? actionId);
    Check(proposal != null && actionId?.StartsWith("pca-") == true,
          "manual Notepad preview gets a new one-shot action request id");
    using (var doc = System.Text.Json.JsonDocument.Parse(proposal!))
    {
        var body = doc.RootElement;
        Check(body.GetProperty("type").GetString() == "pc.action.prepare",
              "Notepad request cannot be mistaken for PC session");
        var actionBody = body.GetProperty("payload");
        Check(actionBody.GetProperty("action").GetString() == "focus_notepad" &&
              actionBody.GetProperty("arguments").EnumerateObject().Count() == 0,
              "fixed action and zero arguments");
        Check(actionBody.GetProperty("nonce").GetString() == nonce &&
              actionBody.GetProperty("generation").GetInt64() == 3,
              "action proposal binds private child nonce and session generation");
    }
    string approvalToken = new string('f', 32);
    string? decision = CapriPcActionWire.Decision(
        nonce, session, 3, actionId, approvalToken, true);
    Check(decision != null, "one decision can be bound to an exact token");
    using (var doc = System.Text.Json.JsonDocument.Parse(decision!))
    {
        var body = doc.RootElement;
        Check(body.GetProperty("type").GetString() == "pc.action.decision" &&
              body.GetProperty("request_id").GetString() == actionId,
              "decision must refer to original request id");
        Check(body.GetProperty("payload").GetProperty("accepted").GetBoolean(),
              "decision is explicit boolean, not a remembered preference");
    }
    Check(CapriPcActionWire.Decision(nonce, session, 3,
              "pc-" + new string('0', 32), approvalToken, true) == null,
          "lifecycle namespace can never approve action");
    Check(CapriPcActionWire.Decision(nonce, session, 3,
              actionId, "UNSAFE", true) == null,
          "token is exact 32 lowercase hexadecimal chars");
    Check(CapriPcActionWire.Prepare("WRONG", session, 3, out _) == null,
          "no action packet without managed launch nonce");
    Check(CapriPcActionWire.Prepare(nonce, session, 0, out _) == null,
          "zero generation cannot arm a focus preview");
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
