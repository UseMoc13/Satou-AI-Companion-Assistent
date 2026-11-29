using Satou.Desktop;

int pass = 0;
void Check(bool condition, string description)
{
    if (!condition) throw new InvalidOperationException(description);
    pass++;
}
var request = "vtool-" + new string('a', 32);
foreach (var tool in new[] {
    "system_status", "workspace_files", "agent_desktop_status",
    "agent_desktop_notepad_summary", "pc_control"
})
{
    Check(CapriVoiceToolChoice.ValidPacket(request, "selected", tool),
        "selected enum: " + tool);
}
Check(CapriVoiceToolChoice.IsSettingsOnly("pc_control"), "PC is settings navigation");
Check(!CapriVoiceToolChoice.IsLocalReadOnly("pc_control"), "PC not a read-only tool");
Check(!CapriVoiceToolChoice.IsSettingsOnly("agent_desktop_status"), "status not Settings");
foreach (var stage in new[] {"choose", "off", "expired", "unknown", "blocked"})
    Check(CapriVoiceToolChoice.ValidPacket(request, stage, ""), "valid empty stage");
foreach (var bad in new[] {
    "powershell", "read_workspace_file", "focus_notepad", "run_command",
    "chrome", "agent_desktop_click", "pc.action.prepare",
})
    Check(!CapriVoiceToolChoice.ValidPacket(request, "selected", bad),
          "no arbitrary action: " + bad);
foreach (var bad in new[] {"", "vtool-xyz", "vtool-" + new string('A',32),
                           "vtool-" + new string('a',31), "pca-" + new string('a',32)})
    Check(!CapriVoiceToolChoice.ValidPacket(bad, "selected", "system_status"),
          "reject invalid identity");
foreach (var stage in new[] {"choose", "off", "expired", "unknown", "blocked", "execute"})
    Check(!CapriVoiceToolChoice.ValidPacket(request, stage, "pc_control"),
          "no tool with non-select stage");
Check(!CapriVoiceToolChoice.ValidPacket(request, "selected", ""),
      "empty selection fails closed");
Check(!CapriVoiceToolChoice.ValidPacket(request, "execute", ""),
      "execute stage unknown");
Console.WriteLine($"H36-C5 voice tool smoke: {pass}/{pass} PASS");
