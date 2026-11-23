using System;
using System.Drawing;

namespace Satou.Desktop;

// A pure theme specification shared by the renderer and portable smoke tests.
// All industrial decoration must consume these colors, never hardcode another
// theme's magenta/cyan into shared paint paths.
internal sealed record DockVisualStyle(
    Color ShellBase, Color ShellShade, Color Border,
    Color RailPrimary, Color RailSecondary, Color Trace,
    Color NamePlate, Color Text,
    Color ButtonFill, Color ButtonHover, Color ButtonBorder,
    Color ContactMetal, bool Angular)
{
    internal static DockVisualStyle ForTheme(string? theme) => theme switch
    {
        "capricorn" => new(
            Color.FromArgb(43,22,36), Color.FromArgb(61,28,47),
            Color.FromArgb(176,181,194), Color.FromArgb(255,88,156),
            Color.FromArgb(201,44,95), Color.FromArgb(255,146,188),
            Color.FromArgb(86,27,52), Color.FromArgb(255,238,244),
            Color.FromArgb(108,30,60), Color.FromArgb(130,36,71),
            Color.FromArgb(231,104,164), Color.FromArgb(152,160,175), true),
        "cyberchip" => new(
            Color.FromArgb(18,34,39), Color.FromArgb(23,47,54),
            Color.FromArgb(153,181,189), Color.FromArgb(92,237,220),
            Color.FromArgb(37,168,174), Color.FromArgb(118,255,236),
            Color.FromArgb(16,56,64), Color.FromArgb(231,255,251),
            Color.FromArgb(21,70,74), Color.FromArgb(28,90,96),
            Color.FromArgb(105,232,221), Color.FromArgb(121,143,147), true),
        "light" => new(
            Color.FromArgb(240,242,246),Color.FromArgb(226,231,240),
            Color.FromArgb(186,194,209),Color.FromArgb(92,117,160),
            Color.FromArgb(77,95,131),Color.FromArgb(116,138,176),
            Color.FromArgb(226,231,240),Color.FromArgb(37,44,57),
            Color.FromArgb(220,225,234),Color.FromArgb(198,206,222),
            Color.FromArgb(92,117,160),Color.FromArgb(186,194,209),false),
        "violet" => new(
            Color.FromArgb(43,34,64),Color.FromArgb(51,40,76),
            Color.FromArgb(110,91,145),Color.FromArgb(190,152,255),
            Color.FromArgb(132,94,199),Color.FromArgb(187,161,243),
            Color.FromArgb(64,50,91),Color.FromArgb(237,222,255),
            Color.FromArgb(64,50,91),Color.FromArgb(79,61,107),
            Color.FromArgb(190,152,255),Color.FromArgb(110,91,145),false),
        "glass" => new(
            Color.FromArgb(50,55,62),Color.FromArgb(61,67,75),
            Color.FromArgb(100,109,123),Color.FromArgb(157,185,202),
            Color.FromArgb(104,136,152),Color.FromArgb(161,193,206),
            Color.FromArgb(70,76,85),Color.FromArgb(242,244,248),
            Color.FromArgb(70,76,85),Color.FromArgb(85,93,104),
            Color.FromArgb(157,185,202),Color.FromArgb(100,109,123),false),
        _ => new(
            Color.FromArgb(24,27,33),Color.FromArgb(31,35,43),
            Color.FromArgb(75,84,103),Color.FromArgb(167,184,219),
            Color.FromArgb(111,136,184),Color.FromArgb(158,178,219),
            Color.FromArgb(42,47,57),Color.FromArgb(231,236,245),
            Color.FromArgb(42,47,57),Color.FromArgb(56,62,73),
            Color.FromArgb(167,184,219),Color.FromArgb(75,84,103),false),
    };
}
