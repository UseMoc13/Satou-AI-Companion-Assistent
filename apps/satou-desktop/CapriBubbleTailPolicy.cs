using System.Drawing;

namespace Satou.Desktop;

internal enum CapriBubbleTail { Down, Up, Left, Right }

// The tail follows the location of the actual visible sprite, not a fixed
// sprite-sheet direction. A side bubble needs a horizontal pointer so that
// it does not look like a disconnected box or point at the taskbar.
internal static class CapriBubbleTailPolicy
{
    internal static CapriBubbleTail Direction(Rectangle bubble, Rectangle visibleSprite)
    {
        if (bubble.Right <= visibleSprite.Left) return CapriBubbleTail.Right;
        if (bubble.Left >= visibleSprite.Right) return CapriBubbleTail.Left;
        if (bubble.Top >= visibleSprite.Bottom) return CapriBubbleTail.Up;
        return CapriBubbleTail.Down;
    }

    internal static int HorizontalTip(Rectangle bubble, Rectangle sprite) =>
        System.Math.Clamp(sprite.Left + sprite.Width / 2 - bubble.Left,
            22, System.Math.Max(22, bubble.Width - 22));

    internal static int VerticalTip(Rectangle bubble, Rectangle sprite) =>
        System.Math.Clamp(sprite.Top + sprite.Height / 2 - bubble.Top,
            22, System.Math.Max(22, bubble.Height - 22));
}
