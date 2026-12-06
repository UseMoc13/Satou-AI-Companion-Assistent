using System;
using System.Collections.Generic;
using System.Linq;

namespace Satou.Desktop;

internal sealed record CapriCommandGrantItem(
    string ToolId, string Group, string ApprovalMode)
{
    internal string Key => "SATOU_CAPRI_COMMAND_" +
        ToolId.ToUpperInvariant().Replace('-', '_');

    internal string Display =>
        ToolId + "  ·  " + Group + "  ·  " + ApprovalMode;
}

internal static class CapriCommandGrantCatalog
{
    internal const string Version = "ctr02-command-policy-v1";

    private static readonly string[] ToolIds =
    {
        "agent_desktop_list_apps",
        "agent_desktop_list_windows",
        "agent_desktop_active_window",
        "agent_desktop_list_displays",
        "agent_desktop_snapshot",
        "agent_desktop_find",
        "agent_desktop_get",
        "agent_desktop_read_notepad",
        "agent_desktop_list_surfaces",
        "agent_desktop_launch",
        "agent_desktop_focus_window",
        "agent_desktop_minimize",
        "agent_desktop_maximize",
        "agent_desktop_restore",
        "agent_desktop_move_window",
        "agent_desktop_resize_window",
        "agent_desktop_click",
        "agent_desktop_set_value",
        "agent_desktop_check",
        "agent_desktop_uncheck",
        "agent_desktop_expand",
        "agent_desktop_collapse",
        "agent_desktop_scroll",
        "agent_desktop_scroll_to",
        "agent_desktop_select",
        "agent_desktop_clipboard_get",
        "agent_desktop_clipboard_set",
        "agent_desktop_clipboard_clear",
        "agent_desktop_list_notifications",
        "agent_desktop_screenshot",
        "agent_desktop_ocr",
        "agent_desktop_close_app",
        "agent_desktop_open_system_surface",
        "agent_desktop_version",
        "agent_desktop_permissions",
        "agent_desktop_dismiss_notification",
        "agent_desktop_double_click",
        "agent_desktop_triple_click",
        "agent_desktop_right_click",
        "agent_desktop_hover",
        "agent_desktop_focus_element",
        "agent_desktop_type",
        "agent_desktop_press",
        "agent_desktop_drag",
        "agent_desktop_wait",
        "agent_desktop_sequence",
        "agent_desktop_task_plan",
        "agent_desktop_registered_window",
        "agent_desktop_registered_launch",
        "agent_desktop_browser_navigate",
        "system_status",
        "agent_desktop_status",
        "agent_desktop_notepad_summary",
        "agent_desktop_inventory",
    };

    private static readonly HashSet<string> OneShot = new(StringComparer.Ordinal)
    {
        "agent_desktop_snapshot", "agent_desktop_find", "agent_desktop_get",
        "agent_desktop_read_notepad", "agent_desktop_list_surfaces",
        "agent_desktop_launch", "agent_desktop_click", "agent_desktop_set_value",
        "agent_desktop_check", "agent_desktop_uncheck", "agent_desktop_expand",
        "agent_desktop_collapse", "agent_desktop_scroll", "agent_desktop_scroll_to",
        "agent_desktop_select", "agent_desktop_clipboard_get",
        "agent_desktop_clipboard_set", "agent_desktop_clipboard_clear",
        "agent_desktop_list_notifications", "agent_desktop_dismiss_notification", "agent_desktop_screenshot",
        "agent_desktop_ocr", "agent_desktop_close_app",
        "agent_desktop_open_system_surface", "agent_desktop_double_click",
        "agent_desktop_triple_click", "agent_desktop_right_click",
        "agent_desktop_hover", "agent_desktop_focus_element",
        "agent_desktop_type", "agent_desktop_press", "agent_desktop_drag",
        "agent_desktop_registered_launch", "agent_desktop_browser_navigate",
    };

    private static readonly HashSet<string> Plan = new(StringComparer.Ordinal)
    {
        "agent_desktop_sequence", "agent_desktop_task_plan",
        "agent_desktop_wait",
    };

    private static string GroupFor(string toolId)
    {
        if (toolId is "system_status" or "agent_desktop_status" or
            "agent_desktop_notepad_summary" or "agent_desktop_inventory" or
            "agent_desktop_list_apps" or "agent_desktop_list_windows" or
            "agent_desktop_active_window" or "agent_desktop_list_displays" or
            "agent_desktop_version" or "agent_desktop_permissions")
            return "Discovery";
        if (toolId is "agent_desktop_snapshot" or "agent_desktop_find" or
            "agent_desktop_get" or "agent_desktop_read_notepad" or
            "agent_desktop_list_surfaces")
            return "Observe";
        if (toolId.StartsWith("agent_desktop_clipboard_", StringComparison.Ordinal))
            return "Clipboard";
        if (toolId is "agent_desktop_screenshot" or "agent_desktop_ocr")
            return "Capture";
        if (toolId.Contains("notification", StringComparison.Ordinal))
            return "Notifications";
        if (toolId is "agent_desktop_double_click" or "agent_desktop_triple_click" or
            "agent_desktop_right_click" or "agent_desktop_hover" or
            "agent_desktop_focus_element" or "agent_desktop_type" or
            "agent_desktop_press" or "agent_desktop_drag")
            return "Physical";
        if (toolId is "agent_desktop_sequence" or "agent_desktop_task_plan" or
            "agent_desktop_wait")
            return "Workflow";
        if (toolId == "agent_desktop_registered_window")
            return "Registered Window";
        if (toolId == "agent_desktop_registered_launch")
            return "App Launch";
        if (toolId == "agent_desktop_browser_navigate")
            return "Browser";
        if (toolId is "agent_desktop_click" or "agent_desktop_set_value" or
            "agent_desktop_check" or "agent_desktop_uncheck" or
            "agent_desktop_expand" or "agent_desktop_collapse" or
            "agent_desktop_scroll" or "agent_desktop_scroll_to" or
            "agent_desktop_select")
            return "Interaction";
        return "Windows";
    }

    internal static IReadOnlyList<CapriCommandGrantItem> Items { get; } =
        ToolIds.Select(id => new CapriCommandGrantItem(
            id, GroupFor(id),
            Plan.Contains(id) ? "plan approval" :
            OneShot.Contains(id) ? "one-shot approval" : "standing grant"))
        .ToArray();
}
