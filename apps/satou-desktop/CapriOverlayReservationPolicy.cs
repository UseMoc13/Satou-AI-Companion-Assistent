using System.Drawing;

namespace Satou.Desktop;

// Only visible interactive overlays reserve bubble space. A hidden hover
// toolbar must never leave a phantom gap above Capri. The quick composer
// supersedes hover actions while focused and therefore has first priority.
internal static class CapriOverlayReservationPolicy
{
    internal static Rectangle Active(Rectangle hoverBounds, bool hoverVisible,
        Rectangle composerBounds, bool composerVisible)
    {
        if (composerVisible && !composerBounds.IsEmpty) return composerBounds;
        if (hoverVisible && !hoverBounds.IsEmpty) return hoverBounds;
        return Rectangle.Empty;
    }
}
