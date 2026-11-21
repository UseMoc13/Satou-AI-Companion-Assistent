using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Text.Json;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// S10.7 preview: tool-free avatar overlay, NOT a connected AI/voice client.
/// Artwork is an original geometric placeholder, not a copied Capri character.
/// </summary>
public sealed class AvatarForm : Form
{
    private static readonly Color TransparentColor = Color.FromArgb(3, 4, 5);
    private readonly System.Windows.Forms.Timer animation = new() { Interval = 90 };
    private Process? bridge;
    private StreamWriter? writer;
    private bool connected;
    private bool dragging;
    private Point mouseStart;
    private Point windowStart;
    private string mode = "chibi";
    private string anchor = "right";
    private int avatarHeight = 200;
    private int frame;
    private string status = "Preview only";
    private long sequence;
    private bool closing;

    public AvatarForm()
    {
        Text = "Satou Desktop Preview — no AI/tools";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = true;
        TopMost = true;
        KeyPreview = true;
        BackColor = TransparentColor;
        TransparencyKey = TransparentColor;
        SetStyle(ControlStyles.AllPaintingInWmPaint |
                 ControlStyles.UserPaint |
                 ControlStyles.OptimizedDoubleBuffer, true);

        Size = ComputeSize();
        var area = Screen.PrimaryScreen?.WorkingArea
            ?? new Rectangle(0, 0, 1280, 720);
        Location = new Point(area.Right - Width - 24, area.Bottom - Height - 24);

        var menu = new ContextMenuStrip();
        menu.Items.Add("Chibi mode", null, (_, _) => SetMode("chibi"));
        menu.Items.Add("Full-size mode (placeholder)", null, (_, _) => SetMode("full"));
        menu.Items.Add(new ToolStripSeparator());
        menu.Items.Add("Smaller  -", null, (_, _) => SetHeight(avatarHeight - 20));
        menu.Items.Add("Larger  +", null, (_, _) => SetHeight(avatarHeight + 20));
        menu.Items.Add("Reset size", null, (_, _) => SetHeight(mode == "chibi" ? 200 : 450));
        menu.Items.Add("Anchor left", null, (_, _) => SetAnchor("left"));
        menu.Items.Add("Anchor right", null, (_, _) => SetAnchor("right"));
        menu.Items.Add(new ToolStripSeparator());
        menu.Items.Add("Always on top", null, (_, _) => TopMost = !TopMost);
        menu.Items.Add("Exit preview", null, (_, _) => Close());
        ContextMenuStrip = menu;

        animation.Tick += (_, _) => { frame++; Invalidate(); };
        animation.Start();
        Shown += (_, _) => StartPreviewBridge();
        FormClosing += (_, _) => StopPreviewBridge();
    }

    private Size ComputeSize()
    {
        return new Size(Math.Max(130, (int)(avatarHeight * 0.95) + 28),
                        avatarHeight + 35);
    }

    private void SetMode(string chosen)
    {
        if (chosen != "chibi" && chosen != "full") return;
        mode = chosen;
        SetHeight(mode == "chibi" ? 200 : 450);
    }

    private void SetAnchor(string value)
    {
        if (value != "left" && value != "right") return;
        anchor = value;
        var area = Screen.FromControl(this).WorkingArea;
        Left = value == "left" ? area.Left + 24 : area.Right - Width - 24;
        Top = Math.Clamp(Top, area.Top, Math.Max(area.Top, area.Bottom - Height));
        SendPreview();
        Invalidate();
    }

    private void SetHeight(int proposed)
    {
        var minimum = mode == "chibi" ? 80 : 300;
        var maximum = mode == "chibi" ? 600 : 900;
        proposed = Math.Clamp(proposed, minimum, maximum);
        // Do not let the demo avatar exceed its monitor's working area.
        var usable = Screen.FromControl(this).WorkingArea;
        proposed = Math.Min(proposed, Math.Max(minimum, usable.Height - 48));
        if (avatarHeight != proposed)
        {
            var previousBottom = Bottom;
            var previousRight = Right;
            var previousLeft = Left;
            avatarHeight = proposed;
            Size = ComputeSize();
            Location = new Point(anchor == "left" ? previousLeft : previousRight - Width,
                                 previousBottom - Height);
            var area = Screen.FromControl(this).WorkingArea;
            Left = Math.Clamp(Left, area.Left, Math.Max(area.Left, area.Right - Width));
            Top = Math.Clamp(Top, area.Top, Math.Max(area.Top, area.Bottom - Height));
        }
        SendPreview();
        Invalidate();
    }

    private void SendPreview()
    {
        if (!connected) return;
        SendMessage("avatar.preview", new {
            mode,
            height_px = avatarHeight,
            anchor,
        });
    }

    private static string? FindProjectRoot()
    {
        foreach (var start in new[] { Directory.GetCurrentDirectory(), AppContext.BaseDirectory })
        {
            var current = new DirectoryInfo(start);
            for (var index = 0; current != null && index < 12; index++, current = current.Parent)
            {
                if (File.Exists(Path.Combine(current.FullName, "satou", "settings.py")))
                    return current.FullName;
            }
        }
        return null;
    }

    private void StartPreviewBridge()
    {
        var root = FindProjectRoot();
        if (root == null)
        {
            status = "Satou root not found";
            Invalidate();
            return;
        }
        var localPython = Path.Combine(root, ".venv", "Scripts", "python.exe");
        var python = Environment.GetEnvironmentVariable("SATOU_PYTHON_EXECUTABLE");
        if (string.IsNullOrWhiteSpace(python))
            python = File.Exists(localPython) ? localPython : "python";
        try
        {
            var info = new ProcessStartInfo {
                FileName = python,
                WorkingDirectory = root,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardInput = true,
                RedirectStandardOutput = true,
                RedirectStandardError = false,
            };
            info.ArgumentList.Add("-m");
            info.ArgumentList.Add("satou.desktop_bridge.stdio");
            bridge = Process.Start(info);
            if (bridge == null) throw new InvalidOperationException("Unable to launch bridge");
            writer = bridge.StandardInput;
            writer.AutoFlush = true;
            status = "Connecting";
            _ = Task.Run(ReadBridgeLoopAsync);
        }
        catch (Exception ex) when (ex is System.ComponentModel.Win32Exception
                                   or IOException or InvalidOperationException)
        {
            status = "Bridge unavailable (preview still works)";
            Invalidate();
        }
    }

    private async Task ReadBridgeLoopAsync()
    {
        var source = bridge;
        if (source == null) return;
        try
        {
            while (await source.StandardOutput.ReadLineAsync() is { } line)
            {
                using var message = JsonDocument.Parse(line);
                if (message.RootElement.GetProperty("version").GetInt32() != 1) continue;
                var kind = message.RootElement.GetProperty("type").GetString();
                if (IsDisposed || closing || !IsHandleCreated) return;
                BeginInvoke((Action)(() => {
                    if (closing || IsDisposed) return;
                    switch (kind)
                    {
                        case "bridge.ready":
                            connected = true;
                            status = "Local bridge ready";
                            SendPreview();
                            break;
                        case "avatar.snapshot":
                            status = "Avatar preview synced";
                            break;
                        case "bridge.error":
                            status = "Preview request rejected";
                            break;
                        case "bridge.stopped":
                            connected = false;
                            status = "Bridge stopped";
                            break;
                    }
                    Invalidate();
                }));
            }
        }
        catch (Exception ex) when (ex is IOException or JsonException
                                   or InvalidOperationException
                                   or ObjectDisposedException)
        {
            // A failed preview bridge never starts or authorizes any AI action.
        }
        finally
        {
            if (!IsDisposed && !closing && IsHandleCreated)
                BeginInvoke((Action)(() => {
                    connected = false;
                    status = "Bridge disconnected";
                    Invalidate();
                }));
        }
    }

    private void SendMessage(string kind, object payload)
    {
        if (writer == null || bridge == null || bridge.HasExited) return;
        try
        {
            var id = "gui-" + (++sequence).ToString(System.Globalization.CultureInfo.InvariantCulture);
            writer.WriteLine(JsonSerializer.Serialize(new {
                version = 1,
                type = kind,
                request_id = id,
                payload,
            }));
        }
        catch (Exception ex) when (ex is IOException or InvalidOperationException
                                   or ObjectDisposedException)
        {
            connected = false;
            status = "Bridge disconnected";
        }
    }

    private void StopPreviewBridge()
    {
        if (closing) return;
        closing = true;
        animation.Stop();
        if (bridge == null) return;
        try
        {
            if (!bridge.HasExited)
            {
                SendMessage("bridge.shutdown", new { });
                writer?.Close();
                if (!bridge.WaitForExit(350))
                    bridge.Kill(entireProcessTree: true);
            }
        }
        catch (Exception ex) when (ex is InvalidOperationException
                                   or System.ComponentModel.Win32Exception
                                   or IOException)
        {
            // The preview child does not own Satou voice or any desktop tools.
        }
        finally
        {
            bridge.Dispose();
            bridge = null;
        }
    }

    protected override void OnMouseDown(MouseEventArgs e)
    {
        base.OnMouseDown(e);
        if (e.Button != MouseButtons.Left) return;
        dragging = true;
        mouseStart = MousePosition;
        windowStart = Location;
        Capture = true;
    }

    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        if (!dragging) return;
        var now = MousePosition;
        Location = new Point(windowStart.X + now.X - mouseStart.X,
                             windowStart.Y + now.Y - mouseStart.Y);
    }

    protected override void OnMouseUp(MouseEventArgs e)
    {
        base.OnMouseUp(e);
        if (e.Button == MouseButtons.Left) dragging = false;
        Capture = false;
    }

    protected override void OnMouseWheel(MouseEventArgs e)
    {
        base.OnMouseWheel(e);
        SetHeight(avatarHeight + (e.Delta > 0 ? 20 : -20));
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var g = e.Graphics;
        g.Clear(TransparentColor);
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        var size = avatarHeight / 200f;
        var width = 180f * size;
        var left = (Width - width) / 2f;
        var top = Height - avatarHeight - 27f;

        // Temporary original geometric character. Replace with user-approved
        // ChibiSpriteProfile and full-size asset manifests in S11.
        using (var brush = new SolidBrush(Color.FromArgb(70, 65, 100)))
        using (var skin = new SolidBrush(Color.FromArgb(250, 215, 206)))
        using (var coat = new SolidBrush(Color.FromArgb(68, 65, 95)))
        using (var eye = new SolidBrush(Color.FromArgb(72, 129, 145)))
        using (var pen = new Pen(Color.FromArgb(57, 54, 77), 2f))
        {
            var saved = g.Save();
            g.TranslateTransform(left, top);
            g.ScaleTransform(size, size);
            g.FillEllipse(coat, 54, 125, 72, 70);
            g.FillEllipse(brush, 23, 5, 134, 134);
            g.FillEllipse(skin, 33, 23, 114, 111);
            g.FillPie(brush, 20, 0, 141, 80, 182, 177);
            g.FillEllipse(eye, 57, 83, 15, 21);
            g.FillEllipse(eye, 108, 83, 15, 21);
            g.DrawArc(pen, 81, 109, 20, 10, 0, 180);
            if ((frame / 6) % 5 == 0)
            {
                // A tiny idle motion which costs no AI inference.
                g.DrawLine(pen, 58, 93, 70, 93);
            }
            g.Restore(saved);
        }
        using var labelFont = new Font("Segoe UI", 8f, FontStyle.Bold);
        using var labelBrush = new SolidBrush(Color.White);
        using var background = new SolidBrush(Color.FromArgb(70, 65, 100));
        var label = mode == "chibi" ? "Satou · Chibi" : "Satou · Full preview";
        var textWidth = g.MeasureString(label, labelFont).Width;
        var bubbleX = Math.Max(0f, (Width - textWidth - 14f) / 2f);
        g.FillRoundedRectangleCompat(background, bubbleX, Height - 27, textWidth + 14f, 22f);
        g.DrawString(label, labelFont, labelBrush, bubbleX + 7, Height - 24);
        // 'status' is intentionally available in the window title for debugging.
        Text = "Satou preview — " + status;
    }
}

internal static class GeometryDrawing
{
    public static void FillRoundedRectangleCompat(this Graphics graphics, Brush brush,
                                                  float x, float y, float width, float height)
    {
        using var path = new GraphicsPath();
        const float radius = 7;
        path.AddArc(x, y, radius * 2, radius * 2, 180, 90);
        path.AddArc(x + width - radius * 2, y, radius * 2, radius * 2, 270, 90);
        path.AddArc(x + width - radius * 2, y + height - radius * 2, radius * 2, radius * 2, 0, 90);
        path.AddArc(x, y + height - radius * 2, radius * 2, radius * 2, 90, 90);
        path.CloseFigure();
        graphics.FillPath(brush, path);
    }
}
