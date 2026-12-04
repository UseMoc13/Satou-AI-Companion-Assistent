using System;
using System.IO;
using Satou.Desktop;

var checks = 0;
void Check(bool condition, string label)
{
    if (!condition) throw new InvalidOperationException("FAIL: " + label);
    checks++;
}
var root = Path.Combine(Path.GetTempPath(),
    "satou-h36-menu-" + Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(root);
try
{
    var defaults = RadialMenuPreferences.Default;
    Check(defaults.Valid && defaults.HoldMenuLayout == "cascade",
          "new right-hold default is rectangular category/submenu");
    Check(!(defaults with { HoldMenuLayout = "invalid" }).Valid,
          "invalid layout rejected");
    Check((defaults with { HoldMenuLayout = "radial" }).Valid,
          "legacy ring mode remains available");
    Check(RadialMenuPreferences.Save(root, defaults with {
        HoldMenuLayout = "radial", Theme = "cyberpunk"
    }), "radial preference saves in local workspace");
    var reloaded = RadialMenuPreferences.Load(root);
    Check(reloaded.HoldMenuLayout == "radial" && reloaded.Theme == "cyberpunk",
          "radial mode and theme survive restart");

    // Simulated old owner JSON has no HoldMenuLayout; preserve the chosen
    // radial theme/color geometry while upgrading menu behavior to cascade.
    string path = RadialMenuPreferences.PathFor(root);
    File.WriteAllText(path,
        "{\"OuterOpacityPercent\":74,\"InnerOpacityPercent\":0," +
        "\"BoxWidthPx\":235,\"BoxHeightPx\":280," +
        "\"MenuLayoutVersion\":2,\"Theme\":\"persona_shatter\"}");
    var old = RadialMenuPreferences.Load(root);
    Check(old.Valid && old.HoldMenuLayout == "cascade" &&
          old.Theme == "persona_shatter" &&
          old.BoxWidthPx == 235 && old.BoxHeightPx == 280,
          "legacy settings migrate without changing saved visual options");

    File.WriteAllText(path,
        "{\"OuterOpacityPercent\":74,\"InnerOpacityPercent\":0," +
        "\"BoxWidthPx\":235,\"BoxHeightPx\":280," +
        "\"MenuLayoutVersion\":2,\"Theme\":\"persona\"," +
        "\"HoldMenuLayout\":\"unsupported\"}");
    Check(RadialMenuPreferences.Load(root).HoldMenuLayout == "cascade",
          "malformed local layout falls back safely");
}
finally
{
    Directory.Delete(root, recursive: true);
}
Console.WriteLine($"H36 hold-menu preference smoke: {checks}/{checks} PASS");
