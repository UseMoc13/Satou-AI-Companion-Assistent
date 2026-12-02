using System;

namespace Satou.Desktop;

internal static class CapriAceActionVoicePolicy
{
    internal static readonly string[] Cues={"attached","already-attached","choose","missing","permission","mismatch","busy","no-target","changed","cancelled","unverified","close-unverified","maximize","minimize","restore","close","already","foreground","transfer-blocked","geometry","action-received","avatar-info","avatar-stop"};
    internal static bool Valid(string cue)=>Array.IndexOf(Cues,cue)>=0;
    internal static string Window(string status,string action)
    {
        if(status.StartsWith("PENDING",StringComparison.Ordinal))return "";
        if(status.StartsWith("VERIFIED",StringComparison.Ordinal))return action is "maximize" or "minimize" or "restore" or "close"?action:CapriAceWindowControlPolicy.IsGeometry(action)?"geometry":"unverified";
        if(status.StartsWith("ALREADY",StringComparison.Ordinal))return "already";
        if(status.Contains("NO_POSSESSION"))return "no-target";
        if(status.Contains("TARGET_MISMATCH"))return "mismatch";
        if(status.Contains("CONTROL_OFF"))return "permission";
        if(status.Contains("TARGET_CHANGED"))return "changed";
        if(status.Contains("BUSY") || status.Contains("CAPRI_INACTIVE"))return "busy";
        if(status.StartsWith("CANCELLED",StringComparison.Ordinal))return "cancelled";
        return action=="close"?"close-unverified":"unverified";
    }
    internal static string Local(string status,string action)
    {
        if(status.StartsWith("BLOCKED",StringComparison.Ordinal))
            return status.Contains("CONTROL_OFF")?"permission":"busy";
        if(status.StartsWith("NOT_",StringComparison.Ordinal) || status.StartsWith("INVALID",StringComparison.Ordinal))return "unverified";
        if(action is "help" or "status")return "avatar-info";
        if(action=="possess" && status.StartsWith("PENDING",StringComparison.Ordinal))return ""; // selection timer owns the next step.
        if(status.StartsWith("STOP_REQUESTED",StringComparison.Ordinal))return "avatar-stop";
        if(status.StartsWith("ALREADY",StringComparison.Ordinal))return "already";
        if(status.StartsWith("STARTED",StringComparison.Ordinal) || status.StartsWith("REQUESTED",StringComparison.Ordinal) ||
            status.StartsWith("VERIFIED",StringComparison.Ordinal) || status.StartsWith("QUEUED",StringComparison.Ordinal) ||
            status.StartsWith("RESET",StringComparison.Ordinal) || status.EndsWith(" · STARTED",StringComparison.Ordinal))return "action-received";
        return "";
    }
    internal static string Possession(string status)
    {
        if(status.StartsWith("ATTACHED",StringComparison.Ordinal))return "attached";
        if(status.StartsWith("ALREADY",StringComparison.Ordinal))return "already-attached";
        if(status is "AMBIGUOUS" or "TARGET_LIST" or "ENUMERATION_INCOMPLETE_CHOICE")return "choose";
        if(status is "NOT_FOUND" or "ENUMERATION_INCOMPLETE")return "missing";
        if(status.Contains("CONTROL_OFF"))return "permission";
        if(status.Contains("TARGET_CHANGED") || status.Contains("TARGET_LOST"))return "changed";
        if(status.Contains("lepaskan possession"))return "transfer-blocked";
        if(status.Contains("kedaluwarsa"))return "choose";
        if(status.StartsWith("CANCELLED",StringComparison.Ordinal))return "cancelled";
        if(status.StartsWith("BLOCKED",StringComparison.Ordinal))return "busy";
        if(status.StartsWith("NOT_STARTED",StringComparison.Ordinal))return "unverified";
        return "";
    }
}
