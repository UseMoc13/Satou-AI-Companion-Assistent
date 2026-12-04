using System;
using System.Collections.Generic;
using System.Drawing;

namespace Satou.Desktop;

// A pure geometry function. No WinForms handles or timers: test all six
// combinations before any control is positioned on the desktop.
internal sealed record DockGeometry(
    Size Size, Rectangle Grip, Rectangle Status, Rectangle Name,
    Rectangle Menu, Rectangle Summon, Rectangle Collapse,
    bool Vertical, bool Compact, bool Collapsed, float FontScale,
    Rectangle Chat = default, Rectangle Mic = default, Rectangle Tools = default,
    Rectangle Music = default, Rectangle Input = default)
{
    internal IEnumerable<Rectangle> VisibleControls()
    {
        foreach (var r in new[] { Grip, Status, Name, Menu, Summon, Collapse, Chat, Mic, Tools, Music, Input })
            if (!r.IsEmpty) yield return r;
    }
}

internal static class DockLayout
{
    internal static DockGeometry Calculate(DockPreferences pref, int dpi, Size workingArea, bool modular=false, bool input=false)
    {
        if (!pref.Valid) throw new ArgumentException("invalid dock preferences", nameof(pref));
        bool vertical = pref.Orientation == "vertical";
        bool compact = pref.Compact;
        bool collapsed = pref.Collapsed;
        bool inline = modular && input && !vertical && !collapsed;
        // Horizontal modular docks keep the nameplate available as the mode switch.
        bool showName = !collapsed && ((!compact && pref.ShowName) || (modular && !vertical));
        bool showStatus = !collapsed && pref.ShowStatus;
        bool chip = pref.Theme is "capricorn" or "cyberchip";
        int margin = chip ? 13 : 8;
        int gap = chip ? 5 : 4;
        Rectangle grip = Rectangle.Empty, led = Rectangle.Empty, name = Rectangle.Empty;
        Rectangle menu = Rectangle.Empty, summon = Rectangle.Empty, collapse = Rectangle.Empty;
        Rectangle chat=Rectangle.Empty,mic=Rectangle.Empty,tools=Rectangle.Empty,music=Rectangle.Empty,editor=Rectangle.Empty;
        Size baseSize;

        if (!vertical)
        {
            int h = 38, x = margin;
            Rectangle Next(int width)
            {
                var rect = new Rectangle(x, margin, width, h);
                x += width + gap;
                return rect;
            }
            grip = Next(30);
            if (!collapsed)
            {
                if (showStatus) led = Next(15);
                if (showName) name = Next(modular&&compact?76:122);
                if(modular)chat=Next(38);
                if(!modular)menu=Next(38);
                summon=Next(38);
                if(modular){tools=Next(38);menu=Next(38);}
                // Allocate the ordinary menu first. The inline editor only
                // replaces its span; shell, grip, LED and cancel stay fixed.
                if(inline)
                {
                    editor=Rectangle.FromLTRB(name.Left,name.Top,menu.Right,menu.Bottom);
                    name=chat=summon=tools=menu=Rectangle.Empty;
                }
            }
            collapse = Next(36);
            baseSize = new Size(x - gap + margin, h + margin * 2);
        }
        else
        {
            // Same semantic order as horizontal, but with a rotated nameplate.
            // A narrow fixed column fits both compact and normal controls.
            int column = showName ? 64 : 56, y = margin;
            Rectangle Next(int width, int height)
            {
                var rect = new Rectangle(margin + (column - width)/2, y, width, height);
                y += height + gap;
                return rect;
            }
            grip = Next(30, 26);
            if (!collapsed)
            {
                if (showStatus) led = Next(22, 20);
                if (showName) name = Next(42, 128);
                if(modular)chat=Next(38,38);
                if(!modular)menu=Next(38,38);
                summon=Next(38,38);
                if(modular){tools=Next(38,38);menu=Next(38,38);}
            }
            collapse = Next(36, 36);
            baseSize = new Size(column + margin * 2, y - gap + margin);
        }

        double zoom = (Math.Clamp(dpi,48,768) / 96d) * pref.ScalePercent / 100d;
        int availableW = Math.Max(1, workingArea.Width - 24);
        int availableH = Math.Max(1, workingArea.Height - 24);
        // Keep the whole dock on-screen if user scale and monitor DPI combine.
        double fit = Math.Min(1d, Math.Min(availableW/(baseSize.Width * zoom),
                                           availableH/(baseSize.Height * zoom)));
        double factor = zoom * fit;
        int S(int n) => (int)Math.Round(n*factor, MidpointRounding.AwayFromZero);
        Rectangle Scale(Rectangle r) => r.IsEmpty ? Rectangle.Empty :
            new Rectangle(S(r.X), S(r.Y), Math.Max(1,S(r.Width)), Math.Max(1,S(r.Height)));
        return new DockGeometry(
            new Size(Math.Max(1,S(baseSize.Width)),Math.Max(1,S(baseSize.Height))),
            Scale(grip),Scale(led),Scale(name),Scale(menu),Scale(summon),Scale(collapse),
            vertical,compact,collapsed, (float)(pref.ScalePercent / 100d * fit),
            Scale(chat),Scale(mic),Scale(tools),Scale(music),Scale(editor));
    }
}
