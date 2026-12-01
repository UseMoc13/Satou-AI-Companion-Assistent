using System;
namespace Satou.Desktop;

// Diagnostic only: never renders, dispatches or grants input authority.
internal sealed class CapriInteractionRuntimeProbe
{
    private readonly CapriInteractionLifecycle lifecycle = new();
    internal bool Enabled { get; private set; }
    internal bool Active => lifecycle.Active.HasValue;
    internal void SetEnabled(bool enabled)
    {
        Enabled = enabled;
        if (!enabled) lifecycle.Cancel();
    }
    private CapriInteractionContext Effective(CapriInteractionContext context)
        => context with { Enabled = Enabled && context.Enabled };
    internal bool Start(long now, CapriInteractionContext context)
        => lifecycle.TryStart(CapriInteractionEvent.VisualPossession, now, Effective(context), 10000);
    internal bool Tick(long now, CapriInteractionContext context)
        => lifecycle.Tick(now, Effective(context));
    internal void Cancel() => lifecycle.Cancel();
}
