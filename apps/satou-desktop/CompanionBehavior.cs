using System;
using System.Collections.Generic;

namespace Satou.Desktop;

// Pure, deterministic visual behavior foundation. No microphone, TTS, LLM,
// network, tool execution or user conversation data is accepted by this class.
internal readonly record struct CompanionVisualState(
    string Phase, string Expression, string Pose, string Gesture,
    string Source, int Priority, bool Blink);

internal sealed class CompanionBehavior
{
    internal const string CapriPlayfulEvent = "capri.playful";
    internal const int CapriPlayfulDurationMs = 900;

    private sealed record Reaction(string Expression, string Gesture,
        int Priority, int DurationMs, int CooldownMs);

    private static readonly IReadOnlyDictionary<string, Reaction> Reactions =
        new Dictionary<string, Reaction>(StringComparer.Ordinal)
        {
            ["avatar.clicked"] = new("surprised", "none", 50, 900, 1500),
            ["avatar.summoned"] = new("happy", "wave", 60, 1400, 1750),
            ["chat.opened"] = new("attentive", "none", 30, 800, 1200),
            // NE1-A: subtle expression when an actually completed chat answer
            // appears. These events are local UI feedback, NOT sentiment
            // analysis of the user or a model-generated animation command.
            ["chat.reply.final"] = new("attentive", "none", 28, 850, 1800),
            ["chat.reply.error"] = new("concerned", "none", 45, 1100, 2000),
            ["model.switched"] = new("happy", "none", 55, 1200, 1600),
            [CapriPlayfulEvent] = new("happy", "none", 65, CapriPlayfulDurationMs, 1500),
        };

    private readonly Dictionary<string, long> lastReaction = new(StringComparer.Ordinal);
    private string voicePhase = "idle";
    private string activeReaction = "";
    private long reactionUntil;
    private int reactionPriority;
    internal string VoicePhase => voicePhase;

    internal bool IsCapriPlayfulActive(long now) =>
        activeReaction == CapriPlayfulEvent && now < reactionUntil;

    internal static float CapriPlayfulLift(long elapsedMs, int avatarHeight)
    {
        if (elapsedMs < 0 || elapsedMs >= CapriPlayfulDurationMs) return 0f;
        // Two small hops at the same screen position, drawn above the standing baseline.
        float progress = elapsedMs / (float)CapriPlayfulDurationMs;
        return MathF.Abs(MathF.Sin(progress * 2f * MathF.PI)) * avatarHeight / 24f;
    }

    internal static bool ValidExpression(string? value) => value is
        "neutral" or "attentive" or "thinking" or "focused" or "happy" or
        "confused" or "concerned" or "surprised" or "sad" or "excited";

    internal static bool ValidPhase(string? value) => value is
        "idle" or "recording" or "processing" or "confirming" or "speaking";

    internal bool UpdateVoicePhase(string? phase, long now)
    {
        if (!ValidPhase(phase) || phase == voicePhase) return false;
        voicePhase = phase!;
        // A new voice transition always supersedes a transient UI reaction.
        activeReaction = "";
        reactionPriority = 0;
        reactionUntil = now;
        return true;
    }

    internal bool TryReact(string? name, long now, BehaviorPreferences preferences)
    {
        if (!preferences.EnableReactions || voicePhase != "idle" ||
            name == null || !Reactions.TryGetValue(name, out var rule) ||
            (name == "avatar.clicked" && !preferences.EnableClickReactions) ||
            (name == "avatar.summoned" && !preferences.OnSummoned) ||
            (name == "chat.opened" && !preferences.OnChatOpened) ||
            (name == "model.switched" && !preferences.OnModelSwitched))
            return false;
        if (lastReaction.TryGetValue(name, out var last) && now >= last &&
            now - last < rule.CooldownMs) return false;
        if (activeReaction.Length > 0 && now < reactionUntil &&
            rule.Priority <= reactionPriority) return false;
        lastReaction[name] = now;
        activeReaction = name;
        reactionUntil = now > long.MaxValue - rule.DurationMs
            ? long.MaxValue : now + rule.DurationMs;
        reactionPriority = rule.Priority;
        return true;
    }

    internal bool Expire(long now)
    {
        if (activeReaction.Length == 0 || now < reactionUntil) return false;
        activeReaction = "";
        reactionPriority = 0;
        return true;
    }

    internal void ClearReaction()
    {
        activeReaction = "";
        reactionPriority = 0;
    }

    internal CompanionVisualState Snapshot(long now,
        BehaviorPreferences preferences, string motionMode)
    {
        bool blink = preferences.EnableBlink && motionMode != "static" &&
            now >= 0 && voicePhase == "idle" &&
            (now + 400L) % 5100L < 260L;
        if (voicePhase != "idle")
        {
            string expression = voicePhase switch
            {
                "recording" when preferences.OnRecording => "attentive",
                "processing" when preferences.OnProcessing => "thinking",
                "confirming" when preferences.OnConfirming => "confused",
                "speaking" when preferences.OnSpeaking => "attentive",
                _ => "neutral"
            };
            return new CompanionVisualState(voicePhase, expression,
                "standing", "none", "voice", 100, false);
        }
        if (preferences.EnableReactions && activeReaction.Length > 0 &&
            now < reactionUntil && Reactions.TryGetValue(activeReaction, out var rule))
        {
            return new CompanionVisualState(voicePhase, rule.Expression,
                "standing", rule.Gesture, activeReaction, rule.Priority, blink);
        }
        return new CompanionVisualState("idle", "neutral", "standing",
            "none", "idle", 0, blink);
    }
}
