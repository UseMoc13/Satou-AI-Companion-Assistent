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
    "{\\"os\\":\\"Windows\\",\\"release\\":\\"11\\",\\"python\\":\\"3.12.4\\",\\"architecture\\":\\"AMD64\\"}"))
{
    Check(CapriPlannerGuiContract.IsValidAutoResult(
        id,"system_status",json.RootElement),
        "C6D fixed system receipt");
}
using (var json = JsonDocument.Parse(
    "{\\"os\\":\\"Windows\\",\\"release\\":\\"11\\",\\"python\\":\\"3.12.4\\",\\"architecture\\":\\"AMD64\\",\\"file\\":\\"secret\\"}"))
{
    Check(!CapriPlannerGuiContract.IsValidAutoResult(
        id,"system_status",json.RootElement),
        "C6D no extra private field");
}
using (var json = JsonDocument.Parse(
    "{\\"ready\\":true,\\"reason\\":\\"read_only_ok\\"}"))
{
    Check(CapriPlannerGuiContract.IsValidAutoResult(
        id,"agent_desktop_status",json.RootElement),
        "C6D fixed agent receipt");
    Check(!CapriPlannerGuiContract.IsValidAutoResult(
        id,"pc_control",json.RootElement),
        "C6D never auto-run PC control");
}
using (var json = JsonDocument.Parse(
    "{\\"ready\\":true,\\"reason\\":\\"C:\\\\\\\\Private\\\\"}"))
{
    Check(!CapriPlannerGuiContract.IsValidAutoResult(
        id,"agent_desktop_status",json.RootElement),
        "C6D no path in reason");
}
Console.WriteLine($"H36-C6D planner GUI smoke: {pass}/{pass} PASS");
