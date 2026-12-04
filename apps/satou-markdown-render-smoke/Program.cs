using System;
using System.Drawing;
using System.Linq;
using Satou.Desktop;

var checks = 0;
void Verify(bool ok, string label)
{
    if (!ok) throw new InvalidOperationException("FAIL: " + label);
    checks++;
}
var source = new[] {
    "| Kategori | Detil |",
    "|:---|---:|",
    "| **Nama** | Python |",
    "| **Penulis** | Guido van Rossum |",
    "| **Penggunaan Utama** | <ul><li>Web Development</li><li>Data Science</li></ul> |",
};
var table = ChatMarkdownRenderer.ReadTable(source, 0);
Verify(table != null, "valid two-column table detected");
Verify(table!.Headers.Length == 2 && table.Rows.Length == 3 &&
    table.NextLine == source.Length, "header, rows, and cursor");
var rtf = ChatMarkdownRenderer.BuildTableRtf(
    table, 6800, Color.FromArgb(235, 230, 245));
Verify(rtf.Contains(@"\trowd") &&
    rtf.Contains(@"\cellx") &&
    rtf.Contains(@"\clbrdrt") &&
    rtf.Contains(@"\clcbpat") &&
    rtf.Contains("Guido van Rossum"),
    "native RTF cell rows include text, background and borders");
Verify(!rtf.Contains("<ul>") &&
    !rtf.Contains("<li>") &&
    !rtf.Contains("**Nama**"),
    "untrusted HTML and Markdown markup never embedded raw into RTF cells");
var escaped = new[] {
    "| Kunci | Nilai |", "|---|---|",
    @"| brace | {\rtf1\ansi evil} |",
    "| simbol | Kucing 😺 dan 🐍 |"
};
var safeTable = ChatMarkdownRenderer.ReadTable(escaped, 0);
Verify(safeTable != null, "Unicode/security case parsed");
var safe = ChatMarkdownRenderer.BuildTableRtf(
    safeTable!, 6800, Color.White);
Verify(!safe.Contains(@"{\rtf1\ansi evil}") &&
    safe.Contains(@"\{") && safe.Contains(@"\}") &&
    safe.Contains(@"\u"), "model RTF control text is escaped, emoji encoded");
Verify(ChatMarkdownRenderer.ReadTable(new[] {
    "| Header | Kolom |", "| -- | --- |", "| A | B |"}, 0) == null,
    "invalid separator cannot be misread as table");
var literal = ChatMarkdownRenderer.ReadTable(new[] {
    "| Kunci | Nilai |", "|---|---|",
    @"| bitwise | a \| b |",
    "| inline code | " + "\x60" + "x | y" + "\x60" + " |"
}, 0);
Verify(literal != null && literal.Rows.Length == 2 &&
    literal.Rows[0][1] == @"a \| b" &&
    literal.Rows[1][1].Contains("x | y"), "escaped and inline-code pipes preserved");
Verify(ChatMarkdownRenderer.HasRichMarkup(source[0] + "\n" + source[1]) &&
    ChatMarkdownRenderer.HasRichMarkup("## Python\n**)") &&
    !ChatMarkdownRenderer.HasRichMarkup("Halo, apa kabar?"),
    "render-mode detection is structural and does not affect casual chat");
Console.WriteLine($"PASS: [H39-NE1F13 MARKDOWN RENDER SMOKE] checks={checks}");
