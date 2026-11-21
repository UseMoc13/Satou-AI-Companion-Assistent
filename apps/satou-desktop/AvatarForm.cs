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
    private string voicePhase = "idle";
    private bool dragging;
    private bool resizing;
    private int resizeStartHeight;
    private Point mouseStart;
    private Point windowStart;
    private string mode = "chibi";
    private string anchor = "right";
    private int avatarHeight = 200;
    private int chibiHeight = 200;
    private int fullHeight = 450;
    private int frame;
    private string status = "Preview only";
    private string spriteStatus = "Geometric fallback";
    private SpriteAssets? spriteAssets;
    private long phaseStartedAt = Environment.TickCount64;
    private long sequence;
    private bool closing;
    private ChatPanel? chatPanel;
    private SettingsForm? settingsPanel;
    private ContextMenuStrip? avatarMenu;
    private readonly object chatOutputLock = new();
    private Stream? chatOutput;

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

        var root = FindProjectRoot();
        var restored = AvatarPreferences.TryLoad(root, out var preference);
        if (restored)
        {
            mode = preference.Mode;
            anchor = preference.Anchor;
            chibiHeight = preference.ChibiHeightPx;
            fullHeight = preference.FullHeightPx;
            TopMost = preference.AlwaysOnTop;
        }
        var primaryArea = Screen.PrimaryScreen?.WorkingArea
            ?? new Rectangle(0, 0, 1280, 720);
        avatarHeight = Math.Min(
            mode == "chibi" ? chibiHeight : fullHeight,
            Math.Max(mode == "chibi" ? 80 : 300, primaryArea.Height - 48));
        ReloadSpriteAssets();
        Size = ComputeSize();
        var suggested = restored
            ? new Point(preference.X, preference.Y)
            : new Point(primaryArea.Right - Width - 24,
                        primaryArea.Bottom - Height - 24);
        Location = AvatarPreferences.ClampToScreens(suggested, Size,
            Screen.AllScreens.Select(screen => screen.WorkingArea).ToArray());

        var menu = new ContextMenuStrip();
        menu.Items.Add("Chibi mode", null, (_, _) => SetMode("chibi"));
        menu.Items.Add("Full-size mode", null, (_, _) => SetMode("full"));
        menu.Items.Add(new ToolStripSeparator());
        menu.Items.Add("Smaller  −", null, (_, _) => SetHeight(avatarHeight - 20));
        menu.Items.Add("Larger  +", null, (_, _) => SetHeight(avatarHeight + 20));
        menu.Items.Add("Reset size", null, (_, _) => SetHeight(mode == "chibi" ? 200 : 450));
        menu.Items.Add("Reload local sprites", null, (_, _) => {
            ReloadSpriteAssets();
            SetHeight(avatarHeight);
        });
        menu.Items.Add("Anchor left", null, (_, _) => SetAnchor("left"));
        menu.Items.Add("Anchor right", null, (_, _) => SetAnchor("right"));
        menu.Items.Add(new ToolStripSeparator());
        menu.Items.Add("Always on top", null, (_, _) => TopMost = !TopMost);
        menu.Items.Add("Reset position to primary screen", null, (_, _) => {
            var main = Screen.PrimaryScreen?.WorkingArea
                ?? new Rectangle(0, 0, 1280, 720);
            Location = new Point(main.Right - Width - 24,
                                 main.Bottom - Height - 24);
        });
        menu.Items.Add("Exit avatar", null, (_, _) => Close());
        avatarMenu = menu;
        // Right click opens chat directly. The legacy avatar actions
        // remain available under the ⋯ button inside the chat panel.
        chatPanel = new ChatPanel(
            OpenSettingsPanel,
            () => avatarMenu?.Show(Cursor.Position),
            delta => SetHeight(avatarHeight + delta),
            SendTypedChat
        );

        animation.Tick += (_, _) => { frame++; Invalidate(); };
        UpdateAnimationCadence();
        animation.Start();
        VisibleChanged += (_, _) => UpdateAnimationCadence();
        Resize += (_, _) => UpdateAnimationCadence();
        Shown += (_, _) => {
            if (Environment.GetEnvironmentVariable("SATOU_VISUAL_EVENTS_STDIN") == "1")
                StartVoicePhaseFeed();
            else
                StartPreviewBridge();
        };
        FormClosing += (_, _) => {
            SaveVisualPreferences();
            StopPreviewBridge();
        };
        FormClosed += (_, _) => {
            try { chatOutput?.Dispose(); } catch (IOException) { }
            chatPanel?.Dispose();
            settingsPanel?.Dispose();
            avatarMenu?.Dispose();
            spriteAssets?.Dispose();
            spriteAssets = null;
        };
    }

    private void OpenChatPanel()
    {
        if (chatPanel == null || chatPanel.IsDisposed)
            return;
        chatPanel.ShowNear(this);
    }

    private void OpenSettingsPanel()
    {
        if (settingsPanel == null || settingsPanel.IsDisposed)
            settingsPanel = new SettingsForm(
                FindProjectRoot(),
                SetMode,
                delta => SetHeight(avatarHeight + delta),
                () => { ReloadSpriteAssets(); SetHeight(avatarHeight); },
                () => mode
            );
        if (!settingsPanel.Visible) settingsPanel.Show(this);
        settingsPanel.BringToFront();
        settingsPanel.Focus();
    }

    private bool SendTypedChat(string requestId, string question)
    {
        if (Environment.GetEnvironmentVariable("SATOU_VISUAL_EVENTS_STDIN") != "1"
            || closing)
            return false;
        try
        {
            var packet = JsonSerializer.Serialize(new {
                version = 1, type = "chat.submit", request_id = requestId,
                payload = new { text = question },
            });
            if (System.Text.Encoding.UTF8.GetByteCount(packet) > 2048)
                return false;
            var stream = chatOutput;
            if (stream == null || !stream.CanWrite) return false;
            var bytes = System.Text.Encoding.UTF8.GetBytes(packet + "\n");
            lock (chatOutputLock)
            {
                stream.Write(bytes, 0, bytes.Length);
                stream.Flush();
            }
            return true;
        }
        catch (Exception ex) when (ex is IOException or InvalidOperationException
                                   or ObjectDisposedException)
        {
            return false;
        }
    }

    private void ReloadSpriteAssets()
    {
        var root = FindProjectRoot();
        SpriteAssets? loaded = null;
        var report = "Missing Satou project root";
        if (root != null)
            SpriteAssets.TryLoad(root, mode, out loaded, out report);
        var previous = spriteAssets;
        spriteAssets = loaded;
        spriteStatus = report;
        previous?.Dispose();
        UpdateAnimationCadence();
        Invalidate();
    }

    private void UpdateAnimationCadence()
    {
        // In idle and while hidden/minimized, avoid constant high-FPS redraws.
        // All graphics remain local; no background AI model is loaded.
        if (WindowState == FormWindowState.Minimized || (!Visible && IsHandleCreated))
        {
            animation.Stop();
            return;
        }
        var fps = spriteAssets?.FramesPerSecond(voicePhase)
                  ?? (voicePhase == "speaking" || voicePhase == "recording"
                      ? 12 : voicePhase == "idle" ? 4 : 6);
        var interval = Math.Clamp(1000 / Math.Max(fps, 1), 33, 500);
        if (voicePhase == "idle") interval = Math.Max(interval, 165);
        if (animation.Interval != interval) animation.Interval = interval;
        if (IsHandleCreated && !animation.Enabled) animation.Start();
    }

    private void SaveVisualPreferences()
    {
        var root = FindProjectRoot();
        var state = new AvatarPreferences(
            1, mode, chibiHeight, fullHeight, anchor,
            Left, Top, TopMost);
        // Only visual UI state. Never write voice/chat/tool permissions.
        AvatarPreferences.TrySave(root, state);
    }

    private Size ComputeSize()
    {
        var width = spriteAssets?.WindowWidth(avatarHeight)
                    ?? Math.Max(130, (int)(avatarHeight * 0.95) + 28);
        return new Size(width, avatarHeight + 35);
    }

    private void SetMode(string chosen)
    {
        if (chosen != "chibi" && chosen != "full") return;
        if (mode == chosen) return;
        mode = chosen;
        ReloadSpriteAssets();
        SetHeight(mode == "chibi" ? chibiHeight : fullHeight);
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
        // Also refresh bounds when a mode/sprite profile changes at the same height.
        var previousBottom = Bottom;
        var previousRight = Right;
        var previousLeft = Left;
        avatarHeight = proposed;
        if (mode == "chibi") chibiHeight = proposed;
        else fullHeight = proposed;
        Size = ComputeSize();
        Location = new Point(anchor == "left" ? previousLeft : previousRight - Width,
                             previousBottom - Height);
        var area = Screen.FromControl(this).WorkingArea;
        Left = Math.Clamp(Left, area.Left, Math.Max(area.Left, area.Right - Width));
        Top = Math.Clamp(Top, area.Top, Math.Max(area.Top, area.Bottom - Height));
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

    private void StartVoicePhaseFeed()
    {
        // One-way status-only stdin, supplied by explicit --voice --avatar.
        // This GUI cannot send AI, tool, mic, or permission commands upstream.
        status = "Connected to voice state feed";
        try {
            // WinExe can lack Console.Out even when redirected by Python.
            // The inherited standard output handle is opened explicitly.
            chatOutput = Console.OpenStandardOutput();
        }
        catch (IOException) {
            chatOutput = null;
        }
        Invalidate();
        _ = Task.Run(ReadVoicePhaseLoopAsync);
    }

    private async Task ReadVoicePhaseLoopAsync()
    {
        try
        {
            while (await Console.In.ReadLineAsync() is { } line)
            {
                if (line.Length > 12_000) continue;
                using var packet = JsonDocument.Parse(line);
                var root = packet.RootElement;
                if (root.ValueKind != JsonValueKind.Object ||
                    !root.TryGetProperty("version", out var version) ||
                    version.ValueKind != JsonValueKind.Number ||
                    !version.TryGetInt32(out var versionNumber) ||
                    versionNumber != 1 ||
                    !root.TryGetProperty("type", out var type) ||
                    !root.TryGetProperty("payload", out var payload) ||
                    payload.ValueKind != JsonValueKind.Object)
                    continue;
                var packetType = type.GetString();
                if (packetType == "chat.result" || packetType == "chat.error")
                {
                    if (!root.TryGetProperty("request_id", out var id) ||
                        id.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("text", out var textPart) ||
                        textPart.ValueKind != JsonValueKind.String)
                        continue;
                    var requestId = root.GetProperty("request_id").GetString();
                    var response = textPart.GetString() ?? "";
                    if (requestId == null || response.Length > 5000) continue;
                    if (!IsDisposed && !closing && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (!closing && !IsDisposed)
                                chatPanel?.ShowAnswer(requestId, response,
                                    packetType == "chat.error");
                        }));
                    continue;
                }
                if (packetType != "voice.phase" ||
                    !payload.TryGetProperty("phase", out var phase) ||
                    phase.ValueKind != JsonValueKind.String)
                    continue;
                var value = phase.GetString();
                if (value is not ("idle" or "recording" or "processing"
                                  or "confirming" or "speaking"))
                    continue;
                if (IsDisposed || closing || !IsHandleCreated) return;
                BeginInvoke((Action)(() => {
                    if (closing || IsDisposed) return;
                    if (voicePhase != value) phaseStartedAt = Environment.TickCount64;
                    voicePhase = value;
                    status = "Voice: " + value;
                    UpdateAnimationCadence();
                    Invalidate();
                }));
            }
        }
        catch (Exception ex) when (ex is IOException or JsonException
                                   or InvalidOperationException
                                   or ObjectDisposedException)
        {
            // A failed display listener cannot modify or interrupt voice.
        }
        finally
        {
            if (!closing && !IsDisposed && IsHandleCreated)
                BeginInvoke((Action)(() => {
                    if (!closing && !IsDisposed) Close();
                }));
        }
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
        mouseStart = MousePosition;
        windowStart = Location;
        resizing = e.X >= Width - 25 && e.Y >= Height - 25;
        dragging = !resizing;
        resizeStartHeight = avatarHeight;
        Capture = true;
    }

    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        var now = MousePosition;
        if (resizing)
        {
            SetHeight(resizeStartHeight + now.Y - mouseStart.Y);
            return;
        }
        if (dragging)
            Location = new Point(windowStart.X + now.X - mouseStart.X,
                                 windowStart.Y + now.Y - mouseStart.Y);
    }

    protected override void OnMouseUp(MouseEventArgs e)
    {
        base.OnMouseUp(e);
        if (e.Button == MouseButtons.Right)
        {
            OpenChatPanel();
            return;
        }
        if (e.Button == MouseButtons.Left) {
            dragging = false;
            resizing = false;
        }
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

        // S11-B: optional local PNG sprite sheets. No file found/invalid =
        // original geometric fallback. The UI never interprets image as a tool.
        if (spriteAssets != null)
        {
            try
            {
                var elapsed = Math.Max(0L, Environment.TickCount64 - phaseStartedAt);
                spriteAssets.Draw(g, voicePhase, avatarHeight, Width, Height, elapsed);
            }
            catch (Exception exc) when (exc is ArgumentException
                                        or System.Runtime.InteropServices.ExternalException
                                        or InvalidOperationException)
            {
                // Malformed/corrupted local artwork must never kill the avatar.
                spriteAssets.Dispose();
                spriteAssets = null;
                spriteStatus = "Sprite render failed (fallback)";
            }
        }
        if (spriteAssets == null)
        {
        // Temporary original geometric character, always available offline.
        var eyeColor = voicePhase switch
        {
            "recording" => Color.FromArgb(39, 177, 117),
            "processing" => Color.FromArgb(205, 151, 47),
            "confirming" => Color.FromArgb(196, 111, 167),
            "speaking" => Color.FromArgb(65, 175, 216),
            _ => Color.FromArgb(72, 129, 145),
        };
        using (var brush = new SolidBrush(Color.FromArgb(70, 65, 100)))
        using (var skin = new SolidBrush(Color.FromArgb(250, 215, 206)))
        using (var coat = new SolidBrush(Color.FromArgb(68, 65, 95)))
        using (var eye = new SolidBrush(eyeColor))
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
            if (voicePhase == "speaking")
            {
                using var mouth = new SolidBrush(Color.FromArgb(114, 57, 79));
                g.FillEllipse(mouth, 85, 111, 12, 12 + ((frame / 2) % 3) * 3);
            }
            else if (voicePhase == "processing")
                g.DrawArc(pen, 81, 112, 20, 9, 180, 180);
            else
                g.DrawArc(pen, 81, 109, 20, 10, 0, 180);
            if ((frame / 6) % 5 == 0)
            {
                // A tiny idle motion which costs no AI inference.
                g.DrawLine(pen, 58, 93, 70, 93);
            }
            g.Restore(saved);
        }
        }
        using var labelFont = new Font("Segoe UI", 8f, FontStyle.Bold);
        using var labelBrush = new SolidBrush(Color.White);
        using var background = new SolidBrush(Color.FromArgb(70, 65, 100));
        var label = voicePhase switch
        {
            "recording" => "Satou · REC",
            "processing" => "Satou · Thinking",
            "confirming" => "Satou · F8?",
            "speaking" => "Satou · Speaking",
            _ => mode == "chibi" ? "Satou · Chibi" : "Satou · Full preview",
        };
        var textWidth = g.MeasureString(label, labelFont).Width;
        var bubbleX = Math.Max(0f, (Width - textWidth - 14f) / 2f);
        g.FillRoundedRectangleCompat(background, bubbleX, Height - 27, textWidth + 14f, 22f);
        g.DrawString(label, labelFont, labelBrush, bubbleX + 7, Height - 24);
        // Bottom-right solid hit target (not transparency-key pixels)
        // makes the drag handle usable even with fully transparent sprites.
        using var gripFill = new SolidBrush(Color.FromArgb(51, 59, 76));
        using var gripPen = new Pen(Color.FromArgb(165, 185, 214), 1.7f);
        g.FillEllipse(gripFill, Width - 27, Height - 27, 25, 25);
        for (var n = 0; n < 3; n++)
            g.DrawLine(gripPen, Width - 20 + n * 5, Height - 6,
                      Width - 6, Height - 20 + n * 5);
        // 'status' is intentionally available in the window title for debugging.
        Text = "Satou — " + status + " | " + spriteStatus;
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
