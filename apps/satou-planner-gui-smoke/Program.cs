using Satou.Desktop;
using System.Text.Json;

int pass = 0;
void Check(bool ok, string name) {
    if (!ok) throw new InvalidOperationException(name);
    pass++;
}
var id = "plan-" + new string('a', 32);
var token = new string('b', 32);
var canonical = new Dictionary<string, string> {
    ["system"] = "A person asked to check local operating system and Python version status. Suggest a relevant local tool only; do not execute.",
    ["agent"] = "A person asked to check Agent Desktop readiness status. Suggest a relevant local tool only; do not inspect any computer.",
    ["notepad"] = "A person asked for the count of Notepad accessibility UI elements, not their text. Suggest a relevant local tool only; do not inspect.",
    ["pc_settings"] = "A person asked to open PC Control settings for a later separately authorized Notepad focus. Suggest settings navigation only, not a focus action.",
};
var pairs = new[] {
    (Command: "/plan system", Intent: "system", Tool: "system_status"),
    (Command: "/plan agent", Intent: "agent", Tool: "agent_desktop_status"),
    (Command: "/plan notepad", Intent: "notepad", Tool: "agent_desktop_notepad_summary"),
    (Command: "/plan pc_settings", Intent: "pc_settings", Tool: "pc_control"),
    (Command: "/plan cek status komputer", Intent: "system", Tool: "system_status"),
    (Command: "/plan Capri, tolong cek status komputer?", Intent: "system", Tool: "system_status"),
    (Command: "/plan cek status agent desktop", Intent: "agent", Tool: "agent_desktop_status"),
    (Command: "/plan hitung elemen ui notepad", Intent: "notepad", Tool: "agent_desktop_notepad_summary"),
    (Command: "/plan buka pengaturan pc control", Intent: "pc_settings", Tool: "pc_control"),
};
foreach (var p in pairs) {
    Check(CapriPlannerGuiContract.TryIntent(p.Command, out var found) &&
          found == p.Intent, "closed alias " + p.Command);
    Check(CapriPlannerGuiContract.IsExpectedTool(p.Intent, p.Tool),
          "exact tool mapping " + p.Command);
}
foreach (var item in canonical) {
    Check(CapriPlannerGuiContract.IsValidReview(
        id, "ready", item.Key, token, item.Value),
        "canonical exact " + item.Key);
    Check(!CapriPlannerGuiContract.IsValidReview(
        id, "ready", item.Key, token, item.Value + " extra"),
        "canonical cannot contain model/private suffix");
}
foreach (var state in new[] {"off", "busy", "invalid"}) {
    Check(CapriPlannerGuiContract.IsValidReview(id, state, "", "", ""),
        "fail closed owner state");
    Check(!CapriPlannerGuiContract.IsValidReview(
        id, state, "system", token, canonical["system"]),
        "fail closed status cannot carry content");
}
foreach (var stage in new[] {"no_proposal", "rejected", "error", "cancelled"}) {
    Check(CapriPlannerGuiContract.IsValidProposal(id, stage, ""),
        "valid no-action outcome");
    Check(!CapriPlannerGuiContract.IsValidProposal(id, stage, "system_status"),
        "reject tool on failed proposal");
}
foreach (var p in pairs.Take(4))
    Check(CapriPlannerGuiContract.IsValidProposal(
        id, "suggested", p.Tool), "valid closed enum proposal");
foreach (var bad in new[] {
    "/plan", "/plan /tools", "/plan delete files", "/plan read_workspace_file",
    "/plan system && cmd", "/plan system\nfile", "/plan C:\\Users\\secret",
    "/plan system ", "/plan  system", "/plan status password=abc",
    "/plan PowerShell", "/plan system lalu hapus",
}) Check(!CapriPlannerGuiContract.TryIntent(bad, out _),
         "invalid slash cannot become planner");
foreach (var bad in new[] {
    "", "plan-" + new string('A',32), "plan-" + new string('a',31),
    "plan-" + new string('a',32) + "\n", "chat-" + new string('a',32),
}) Check(!CapriPlannerGuiContract.ValidId(bad), "request ID anchored");
foreach (var bad in new[] {"focus_notepad", "execute", "powershell",
                          "open_app", "agent_desktop_click", "read_workspace_file"})
    Check(!CapriPlannerGuiContract.IsValidProposal(
        id, "suggested", bad), "no executable command in proposal");
Check(!CapriPlannerGuiContract.IsValidReview(
    id, "ready", "system", new string('A',32), canonical["system"]),
    "token strict hex");
Check(!CapriPlannerGuiContract.IsValidProposal(id,"execute",""),
      "no execute protocol state");
Check(CapriPlannerGuiContract.IsPlanSyntax("/plan unknown"),
      "unknown planner slash consumed locally");
Check(!CapriPlannerGuiContract.IsPlanSyntax("/tools"),
      "legacy tools not intercepted");
using (var json = JsonDocument.Parse(
    """{"os":"Windows","release":"11","python":"3.12.4","architecture":"AMD64"}"""))
{
    Check(CapriPlannerGuiContract.IsValidAutoResult(
        id,"system_status",json.RootElement),
        "C6D fixed system receipt");
}
using (var json = JsonDocument.Parse(
    """{"os":"Windows","release":"11","python":"3.12.4","architecture":"AMD64","file":"secret"}"""))
{
    Check(!CapriPlannerGuiContract.IsValidAutoResult(
        id,"system_status",json.RootElement),
        "C6D no extra private field");
}
using (var json = JsonDocument.Parse(
    """{"ready":true,"reason":"read_only_ok"}"""))
{
    Check(CapriPlannerGuiContract.IsValidAutoResult(
        id,"agent_desktop_status",json.RootElement),
        "C6D fixed agent receipt");
    Check(!CapriPlannerGuiContract.IsValidAutoResult(
        id,"pc_control",json.RootElement),
        "C6D never auto-run PC control");
}
using (var json = JsonDocument.Parse(
    """{"ready":true,"reason":"../private"}"""))
{
    Check(!CapriPlannerGuiContract.IsValidAutoResult(
        id,"agent_desktop_status",json.RootElement),
        "C6D no path in reason");
}
// C6D.1: exercise the real allowlist and all declarative BuildFields keys.
// SettingsForm source is embedded as data, not compiled into the headless smoke.
using (var source = typeof(CapriPlannerGuiContract).Assembly.GetManifestResourceStream("SettingsForm.source"))
{
    Check(source != null, "C6D.1 SettingsForm source available");
    using var reader = new StreamReader(source!);
    var matches = System.Text.RegularExpressions.Regex.Matches(
        reader.ReadToEnd(), @"\(\s*""(SATOU_[A-Z0-9_]+)""\s*,");
    var fieldKeys = matches.Cast<System.Text.RegularExpressions.Match>()
        .Select(m => m.Groups[1].Value).Distinct(StringComparer.Ordinal).ToArray();
    Check(fieldKeys.Length >= 44, "C6D.1 Settings schema extraction is nonvacuous");
    foreach (var key in fieldKeys)
        Check(SafeEnvSettings.Defaults.ContainsKey(key), "C6D.1 missing Settings default: " + key);
}

var featureFlags = new[] {
    "SATOU_CAPRI_GROQ_PLANNER_SHADOW",
    "SATOU_CAPRI_GROQ_REVIEWED_SHADOW",
    "SATOU_CAPRI_GROQ_GUI_PLANNER",
    "SATOU_CAPRI_VOICE_TOOL_SELECTION",
    "SATOU_CAPRI_NATURAL_INTENT_SHADOW",
};
var tempRoot = Path.Combine(Path.GetTempPath(), "satou-c6d1-" + Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(tempRoot);
try
{
    var envPath = Path.Combine(tempRoot, ".env");
    var defaults = SafeEnvSettings.Read(tempRoot);
    foreach (var key in featureFlags)
        Check(defaults.TryGetValue(key, out var value) && value == "false",
              "C6D.1 missing .env defaults OFF: " + key);

    const string sentinel = "GROQ_API_KEY=synthetic-test-not-a-real-key";
    File.WriteAllLines(envPath, new[] { sentinel }.Concat(featureFlags.Select(k => k + "=invalid")));
    var invalid = SafeEnvSettings.Read(tempRoot);
    foreach (var key in featureFlags)
        Check(invalid[key] == "false", "C6D.1 invalid input defaults OFF: " + key);

    var on = featureFlags.ToDictionary(k => k, _ => "true", StringComparer.Ordinal);
    Check(SafeEnvSettings.TrySave(tempRoot, on, out _), "C6D.1 explicit flags can be saved");
    var saved = SafeEnvSettings.Read(tempRoot);
    foreach (var key in featureFlags)
        Check(saved[key] == "true", "C6D.1 flags persist: " + key);
    Check(saved["SATOU_CAPRI_CLOUD_TOOL_TERMS"] == "off" &&
          saved["SATOU_CAPRI_CLOUD_TOOL_SYSTEM_STATUS"] == "false" &&
          saved["SATOU_CAPRI_CLOUD_TOOL_AGENT_STATUS"] == "false",
          "C6D.1 flags alone never grant standing consent");
    Check(File.ReadAllLines(envPath).Contains(sentinel), "C6D.1 unrelated secret line preserved");

    var before = File.ReadAllText(envPath);
    foreach (var key in featureFlags)
        Check(!SafeEnvSettings.TrySave(tempRoot, new Dictionary<string, string> {
            [key] = "invalid"
        }, out _), "C6D.1 invalid write refused: " + key);
    Check(!SafeEnvSettings.TrySave(tempRoot, new Dictionary<string, string> {
        ["SATOU_UNKNOWN_TEST_KEY"] = "true"
    }, out _), "C6D.1 unknown key refused");
    Check(File.ReadAllText(envPath) == before, "C6D.1 refused writes leave .env unchanged");

    var off = featureFlags.ToDictionary(k => k, _ => "false", StringComparer.Ordinal);
    Check(SafeEnvSettings.TrySave(tempRoot, off, out _), "C6D.1 flags can be disabled");
    var disabled = SafeEnvSettings.Read(tempRoot);
    foreach (var key in featureFlags)
        Check(disabled[key] == "false", "C6D.1 OFF persists: " + key);
}
finally
{
    Directory.Delete(tempRoot, recursive: true);
}
// C7A.1: exercise the actual renderer's regex using the embedded source.
// The full RichTextBox integration still requires native Windows acceptance.
using (var rendererSource = typeof(CapriPlannerGuiContract).Assembly
    .GetManifestResourceStream("ChatMarkdownRenderer.source"))
{
    Check(rendererSource != null, "C7A.1 renderer source available");
    using var rendererReader = new StreamReader(rendererSource!);
    const string prefix = "private static readonly Regex Inline = new(@\"";
    const string suffix = "\", RegexOptions.Compiled);";
    var declaration = rendererReader.ReadToEnd().Split('\n')
        .SingleOrDefault(line => line.Contains(prefix, StringComparison.Ordinal));
    Check(declaration != null && declaration.Contains(suffix, StringComparison.Ordinal),
        "C7A.1 real inline regex declaration");
    var start = declaration!.IndexOf(prefix, StringComparison.Ordinal) + prefix.Length;
    var end = declaration.IndexOf(suffix, start, StringComparison.Ordinal);
    var inline = new System.Text.RegularExpressions.Regex(declaration[start..end]);
    Check(!inline.IsMatch("agent_desktop_status"), "C7A.1 plain tool ID intact");
    Check(!inline.IsMatch("agent_desktop_notepad_summary"), "C7A.1 multiple underscores intact");
    var code = "\u0060agent_desktop_status\u0060";
    Check(inline.Match(code).Value == code, "C7A.1 code token intact");
    Check(inline.Match("Ini _miring_.").Value == "_miring_", "C7A.1 italic preserved");
    Check(inline.Match("Ini __tebal__.").Value == "__tebal__", "C7A.1 bold preserved");
}
// C7B local grants have a separate, explicit versioned receipt.
var localRoot = Path.Combine(Path.GetTempPath(), "satou-c7b-" + Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(localRoot);
try
{
    var flags = new[] { "SATOU_CAPRI_LOCAL_TOOL_SYSTEM", "SATOU_CAPRI_LOCAL_TOOL_AGENT",
                        "SATOU_CAPRI_LOCAL_TOOL_NOTEPAD" };
    var defaults = SafeEnvSettings.Read(localRoot);
    Check(defaults["SATOU_CAPRI_LOCAL_TOOL_MODE"] == "off", "C7B default mode off");
    Check(defaults["SATOU_CAPRI_LOCAL_TOOL_TERMS"] == "off", "C7B default terms off");
    foreach (var key in flags) Check(defaults[key] == "false", "C7B grant default off");
    var values = new Dictionary<string, string> {
        ["SATOU_CAPRI_LOCAL_TOOL_MODE"] = "auto",
        ["SATOU_CAPRI_LOCAL_TOOL_TERMS"] = "h36-c7b-v1",
    };
    foreach (var key in flags) values[key] = "true";
    Check(SafeEnvSettings.TrySave(localRoot, values, out _), "C7B explicit settings save");
    var saved = SafeEnvSettings.Read(localRoot);
    foreach (var pair in values) Check(saved[pair.Key] == pair.Value, "C7B roundtrip " + pair.Key);
    Check(saved["SATOU_CAPRI_CLOUD_TOOL_TERMS"] == "off", "C7B does not grant cloud");
    Check(!SafeEnvSettings.TrySave(localRoot, new Dictionary<string, string> {
        ["SATOU_CAPRI_LOCAL_TOOL_MODE"] = "unrestricted",
    }, out _), "C7B invalid mode refused");
    Check(!SafeEnvSettings.TrySave(localRoot, new Dictionary<string, string> {
        ["SATOU_CAPRI_LOCAL_TOOL_TERMS"] = "unknown",
    }, out _), "C7B invalid receipt refused");
    values["SATOU_CAPRI_LOCAL_TOOL_MODE"] = "off";
    values["SATOU_CAPRI_LOCAL_TOOL_TERMS"] = "off";
    foreach (var key in flags) values[key] = "false";
    Check(SafeEnvSettings.TrySave(localRoot, values, out _), "C7B revoke saved");
    saved = SafeEnvSettings.Read(localRoot);
    foreach (var pair in values) Check(saved[pair.Key] == pair.Value, "C7B revoke " + pair.Key);
}
finally { Directory.Delete(localRoot, recursive: true); }
var suiteRoot = Path.Combine(Path.GetTempPath(), "satou-suite-" + Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(suiteRoot);
try
{
    var suiteKeys = new[] { "DISCOVERY", "OBSERVE", "WINDOWS", "INTERACTION",
        "CLIPBOARD", "NOTIFICATIONS", "CAPTURE", "PHYSICAL", "ORCHESTRATION", "VOICE" }
        .Select(k => "SATOU_CAPRI_SUITE_" + k).ToArray();
    var initial = SafeEnvSettings.Read(suiteRoot);
    const string browserKey = "SATOU_CAPRI_SUITE_BROWSER";
    Check(initial[browserKey] == "off", "H41 browser default off");
    Check(!SafeEnvSettings.TrySave(suiteRoot, new Dictionary<string,string> {
        [browserKey] = "h36-suite-v1" }, out _), "H41 rejects legacy consent");
    Check(SafeEnvSettings.TrySave(suiteRoot, new Dictionary<string,string> {
        [browserKey] = "h41-browser-v1" }, out _), "H41 independent consent save");
    Check(SafeEnvSettings.Read(suiteRoot)[browserKey] == "h41-browser-v1", "H41 persisted receipt");
    Check(SafeEnvSettings.TrySave(suiteRoot, new Dictionary<string,string> {
        [browserKey] = "off" }, out _), "H41 revoke receipt");
    Check(SafeEnvSettings.Read(suiteRoot)[browserKey] == "off", "H41 revoked receipt");

    const string adaptiveKey = "SATOU_CAPRI_ADAPTIVE_ROUTE";
    Check(initial[adaptiveKey] == "off", "H40 adaptive default off");
    Check(!SafeEnvSettings.TrySave(suiteRoot, new Dictionary<string,string> {
        [adaptiveKey] = "h36-suite-v1" }, out _), "H40 rejects legacy consent");
    Check(SafeEnvSettings.TrySave(suiteRoot, new Dictionary<string,string> {
        [adaptiveKey] = "h40-adaptive-v1" }, out _), "H40 independent adaptive receipt");
    Check(SafeEnvSettings.Read(suiteRoot)[adaptiveKey] == "h40-adaptive-v1", "H40 receipt persisted");
    Check(SafeEnvSettings.TrySave(suiteRoot, new Dictionary<string,string> {
        [adaptiveKey] = "off" }, out _), "H40 revoke adaptive receipt");
    Check(SafeEnvSettings.Read(suiteRoot)[adaptiveKey] == "off", "H40 revoked receipt");

    const string firefoxReceiptKey = "SATOU_CAPRI_BROWSER_FIREFOX_RECEIPT";
    const string chromeReceiptKey = "SATOU_CAPRI_BROWSER_CHROME_RECEIPT";
    const string edgeReceiptKey = "SATOU_CAPRI_BROWSER_MSEDGE_RECEIPT";
    Check(initial[firefoxReceiptKey] == "off" && initial[chromeReceiptKey] == "off" &&
          initial[edgeReceiptKey] == "off", "H41 explicit browser receipts default off");
    Check(!SafeEnvSettings.TrySave(suiteRoot, new Dictionary<string,string> {
        [firefoxReceiptKey] = "h41-browser-v1" }, out _), "H41 explicit receipt rejects default grant");
    Check(!SafeEnvSettings.TrySave(suiteRoot, new Dictionary<string,string> {
        [firefoxReceiptKey] = "h41-explicit-v1:invalid" }, out _), "H41 malformed digest rejected");
    string syntheticReceipt = "h41-explicit-v1:" + new string('a',64);
    Check(SafeEnvSettings.TrySave(suiteRoot, new Dictionary<string,string> {
        [firefoxReceiptKey] = syntheticReceipt }, out _), "H41 explicit receipt format saved");
    var browserReceipts = SafeEnvSettings.Read(suiteRoot);
    Check(browserReceipts[firefoxReceiptKey] == syntheticReceipt &&
          browserReceipts[chromeReceiptKey] == "off" && browserReceipts[edgeReceiptKey] == "off",
          "H41 explicit consent is browser scoped");
    Check(SafeEnvSettings.TrySave(suiteRoot, new Dictionary<string,string> {
        [firefoxReceiptKey] = "off" }, out _), "H41 explicit receipt revoke");
    Check(SafeEnvSettings.Read(suiteRoot)[firefoxReceiptKey] == "off", "H41 explicit receipt revoked");

    const string appLaunchKey = "SATOU_CAPRI_SUITE_APP_LAUNCH";
    const string contextRouteKey = "SATOU_CAPRI_CONTEXT_ROUTE";
    var appSlots = Enumerable.Range(1,8).Select(i => "SATOU_CAPRI_APP_SLOT_" + i).ToArray();
    Check(initial[appLaunchKey] == "off" && initial[contextRouteKey] == "off" &&
          appSlots.All(k => initial[k] == "off"), "CIAE new scopes and slots default off");
    Check(!SafeEnvSettings.TrySave(suiteRoot,new Dictionary<string,string> {
        [appLaunchKey]="h36-suite-v1" },out _), "CIAE rejects old Windows grant");
    Check(!SafeEnvSettings.TrySave(suiteRoot,new Dictionary<string,string> {
        [appSlots[0]]="ciae-app-v1:firefox:invalid" },out _), "CIAE invalid slot rejected");
    string appReceipt = "ciae-app-v1:firefox:" + new string('a',64);
    Check(SafeEnvSettings.TrySave(suiteRoot,new Dictionary<string,string> {
        [appLaunchKey]="ciae-app-v1",[contextRouteKey]="ciae-context-v1",[appSlots[0]]=appReceipt
    },out _), "CIAE new scopes and slot save");
    var agentSettings = SafeEnvSettings.Read(suiteRoot);
    Check(agentSettings[appLaunchKey]=="ciae-app-v1" && agentSettings[contextRouteKey]=="ciae-context-v1" &&
          agentSettings[appSlots[0]]==appReceipt && appSlots.Skip(1).All(k=>agentSettings[k]=="off"),
          "CIAE scoped slot persisted");
    var revokeAgent = appSlots.ToDictionary(k=>k,_=>"off");
    revokeAgent[appLaunchKey]="off";
    revokeAgent[contextRouteKey]="off";
    Check(SafeEnvSettings.TrySave(suiteRoot,revokeAgent,out _),"CIAE revoke slots and scopes");
    agentSettings=SafeEnvSettings.Read(suiteRoot);
    Check(revokeAgent.Keys.All(k=>agentSettings[k]=="off"),"CIAE all receipts revoked");

    const string registeredWindowKey = "SATOU_CAPRI_SUITE_REGISTERED_WINDOW";
    Check(initial[registeredWindowKey]=="off","CIAE registered window default off");
    Check(!SafeEnvSettings.TrySave(suiteRoot,new Dictionary<string,string> {
        [registeredWindowKey]="h36-suite-v1"},out _),"CIAE registered window rejects legacy grant");
    Check(SafeEnvSettings.TrySave(suiteRoot,new Dictionary<string,string> {
        [registeredWindowKey]="ciae-window-v1"},out _),"CIAE registered window saves version");
    Check(SafeEnvSettings.Read(suiteRoot)[registeredWindowKey]=="ciae-window-v1","CIAE registered window persists");
    Check(SafeEnvSettings.TrySave(suiteRoot,new Dictionary<string,string> {
        [registeredWindowKey]="off"},out _) && SafeEnvSettings.Read(suiteRoot)[registeredWindowKey]=="off",
        "CIAE registered window revokes");

    const string taskPlanKey = "SATOU_CAPRI_SUITE_TASK_PLAN";
    Check(initial[taskPlanKey]=="off","CIAE task plan default off");
    Check(!SafeEnvSettings.TrySave(suiteRoot,new Dictionary<string,string> {
        [taskPlanKey]="h36-suite-v1"},out _),"CIAE task plan rejects legacy grant");
    Check(SafeEnvSettings.TrySave(suiteRoot,new Dictionary<string,string> {
        [taskPlanKey]="ciae-plan-v1"},out _),"CIAE task plan saves");
    Check(SafeEnvSettings.Read(suiteRoot)[taskPlanKey]=="ciae-plan-v1","CIAE task plan persists");
    Check(SafeEnvSettings.TrySave(suiteRoot,new Dictionary<string,string> {
        [taskPlanKey]="off"},out _) && SafeEnvSettings.Read(suiteRoot)[taskPlanKey]=="off",
        "CIAE task plan revokes");

    const string intentReviewKey = "SATOU_CAPRI_INTENT_REVIEW";
    Check(initial[intentReviewKey]=="off","CIAE intent review default off");
    Check(!SafeEnvSettings.TrySave(suiteRoot,new Dictionary<string,string> {
        [intentReviewKey]="auto"},out _),"CIAE review rejects auto");
    Check(SafeEnvSettings.TrySave(suiteRoot,new Dictionary<string,string> {
        [intentReviewKey]="ciae-review-v1"},out _),"CIAE review saves");
    Check(SafeEnvSettings.Read(suiteRoot)[intentReviewKey]=="ciae-review-v1","CIAE review persists");
    Check(SafeEnvSettings.TrySave(suiteRoot,new Dictionary<string,string> {
        [intentReviewKey]="off"},out _) && SafeEnvSettings.Read(suiteRoot)[intentReviewKey]=="off",
        "CIAE review revokes");

    foreach (var key in suiteKeys)
        Check(initial[key] == "off", "Suite default off: " + key);
    var allowed = suiteKeys.ToDictionary(k => k, _ => "h36-suite-v1");
    Check(SafeEnvSettings.TrySave(suiteRoot, allowed, out _), "Suite group consent save");
    var saved = SafeEnvSettings.Read(suiteRoot);
    foreach (var key in suiteKeys)
        Check(saved[key] == "h36-suite-v1", "Suite persistent: " + key);
    Check(saved["SATOU_CAPRI_CLOUD_TOOL_TERMS"] == "off", "Suite does not grant cloud");
    foreach (var key in suiteKeys)
        Check(!SafeEnvSettings.TrySave(suiteRoot, new Dictionary<string,string> {
            [key] = "true"
        }, out _), "Suite unversioned consent refused: " + key);
    var revoked = suiteKeys.ToDictionary(k => k, _ => "off");
    Check(SafeEnvSettings.TrySave(suiteRoot, revoked, out _), "Suite revoke all");
    saved = SafeEnvSettings.Read(suiteRoot);
    foreach (var key in suiteKeys)
        Check(saved[key] == "off", "Suite revoked: " + key);
}
finally { Directory.Delete(suiteRoot, recursive: true); }
Console.WriteLine($"H36 integrated suite GUI/settings/permission smoke: {pass}/{pass} PASS");
