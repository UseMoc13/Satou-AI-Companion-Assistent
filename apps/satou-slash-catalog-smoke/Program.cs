using Satou.Desktop;

int checks = 0;
void Check(bool condition, string reason)
{
    if (!condition) throw new InvalidOperationException(reason);
    checks++;
}

var list = new[] {
    new CapriSlashCatalog.Entry("agent_desktop_status", "agent_desktop_status",
        "Periksa kesiapan Agent Desktop", "tool"),
    new CapriSlashCatalog.Entry("agent_desktop_notepad_summary",
        "agent_desktop_notepad_summary", "Hitung elemen UI Notepad", "tool"),
    new CapriSlashCatalog.Entry("system_status", "system_status", "Versi Python", "tool"),
    new CapriSlashCatalog.Entry("read_workspace_file", "read_workspace_file", "Baca file", "tool"),
    new CapriSlashCatalog.Entry("pc_control", "PC Control · Fokus Notepad",
        "Buka pengaturan dengan persetujuan lokal terpisah", "settings"),
    new CapriSlashCatalog.Entry("unsafe_execute", "execute powershell",
        "Potential fake action", "unsafe"),
};

Check(CapriSlashCatalog.TryQuery("/", out var empty) && empty == "",
      "empty slash is inline discovery");
Check(CapriSlashCatalog.Search("/", list).Count == 5,
      "only offered tool and local Settings choices are searchable");
Check(CapriSlashCatalog.Search("/agent", list).Count == 2,
      "agent prefix finds both read-only desktop tools");
Check(CapriSlashCatalog.Search("/NOTEPAD", list).Count == 2,
      "case insensitive ID, label and descriptions");
Check(CapriSlashCatalog.Search("/pc", list).Single().Kind == "settings",
      "PC focus is settings navigation, not a dispatchable tool");
Check(CapriSlashCatalog.Search("/workspace", list).Single().Id ==
      "read_workspace_file", "allowed workspace lookup");
Check(CapriSlashCatalog.Search("/version", list).Count == 0,
      "no fuzzy guessing for unsafe lookalike");
Check(CapriSlashCatalog.Search("/xxyyzz", list).Count == 0,
      "unknown slash does not fall into general chat");
Check(CapriSlashCatalog.Search("/unsafe", list).Count == 0,
      "untrusted kind omitted even when supplied");
foreach (var rejected in new[] {
    "/tools", "/tools --json", "/agent extra", "/../", "//agent",
    "can you /agent", "/agent\n", "/agent\t", "/agent!", "/agent;",
    "/agent status", "/héllo", "/" + new string('a', 70)
})
    Check(!CapriSlashCatalog.TryQuery(rejected, out _),
          "non-command/malformed/legacy input rejected: " + rejected.Replace("\n", "NL"));
Check(CapriSlashCatalog.Search("/agent", Array.Empty<CapriSlashCatalog.Entry>()).Count == 0,
      "no catalog means no action");
Check(CapriSlashCatalog.Search(null, list).Count == 0,
      "null means discovery inactive");
Check(CapriSlashCatalog.Search("/agent", list).All(x => x.Kind == "tool"),
      "matched items remain typed, not guessed actions");
var eleven = Enumerable.Range(0, 20)
    .Select(i => new CapriSlashCatalog.Entry("tool_" + i, "Tool " + i,
        "Description", "tool"));
Check(CapriSlashCatalog.Search("/", eleven).Count == 10,
      "bounded UI entries");
Console.WriteLine($"H36-C4 slash catalog smoke: {checks}/{checks} PASS");
