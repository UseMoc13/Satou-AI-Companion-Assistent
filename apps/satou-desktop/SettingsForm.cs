using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Drawing.Drawing2D;
using System.Windows.Forms;
using System.Text.Json;

namespace Satou.Desktop;

/// <summary>
/// Local visual/runtime settings. Credentials are masked and saved only
/// in the owner's ignored .env; a separate consented Settings action asks the
/// authoritative Python voice loop to change Capri chat route. Tool/screen
/// permissions cannot be granted from this UI.
/// </summary>
internal sealed partial class SettingsForm : Form
{
    private readonly SettingsVisualTheme theme;
    private Color Background => theme.Background;
    private Color Surface => theme.Surface;
    private Color Sidebar => theme.Sidebar;
    private Color Border => theme.Border;
    private Color Foreground => theme.Foreground;
    private Color Muted => theme.Muted;
    private Color Accent => theme.Accent;
    internal string SettingsPackId { get; }


    [DllImport("dwmapi.dll")]
    private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int value, int size);
    [DllImport("uxtheme.dll", CharSet = CharSet.Unicode)]
    private static extern int SetWindowTheme(IntPtr hwnd, string subAppName, string? subIdList);

    private void DarkNative(Control control)
    {
        // Both themes are dark, but use independent neutral / magenta palettes.
        void Apply() { try { SetWindowTheme(control.Handle, "DarkMode_Explorer", null); } catch (DllNotFoundException) { } catch (EntryPointNotFoundException) { } }
        control.HandleCreated += (_, _) => Apply();
        if (control.IsHandleCreated) Apply();
    }

    protected override void OnHandleCreated(EventArgs e)
    {
        base.OnHandleCreated(e);
        try { int dark = 1; DwmSetWindowAttribute(Handle, 20, ref dark, sizeof(int)); }
        catch (DllNotFoundException) { } catch (EntryPointNotFoundException) { }
    }

    private readonly string? projectRoot;
    private readonly Action<string> changeMode;
    private readonly Action<int> setHeight;
    private readonly Func<int> currentHeight;
    private readonly Func<string> currentMode;
    private readonly Action reloadSprites;
    private readonly Action<string> changeAnchor;
    private readonly Func<string> currentAnchor;
    private readonly Action<bool> changeAlwaysOnTop;
    private readonly Func<bool> isAlwaysOnTop;
    private readonly Action resetPosition;
    private readonly Action exitAvatar;
    private readonly Func<ChatPreferences> getChatPreferences;
    private readonly Action<ChatPreferences> setChatPreferences;
    private readonly Func<string> getMotionMode;
    private readonly Action<string> setMotionMode;
    private readonly Func<string> getPack;
    private readonly Func<string, bool> selectPack;
    private readonly Func<string, string>? requestCharacterSwitch;
    private Action<string>? refreshCharacterEditor;
    private readonly Func<Dictionary<string, object>, string?>? requestStudio;
    private Action<string, JsonElement>? receiveStudio;
    private readonly Func<Dictionary<string, object>, string?>? requestPersonality;
    private Action<string, JsonElement>? receivePersonality;
    private readonly Func<Dictionary<string, object>, string?>? requestMemory;
    private Action<string, JsonElement>? receiveMemory;
    private readonly Func<Dictionary<string, object>, string?>? requestLibrary;
    private Action<string, JsonElement>? receiveLibrary;
    private readonly Func<Dictionary<string, object>, string?>? requestCorrection;
    private Action<string, JsonElement>? receiveCorrection;
    private readonly Func<Dictionary<string, object>, string?>? requestCapriMemory;
    private Action<string, JsonElement>? receiveCapriMemory;
    private readonly Func<Dictionary<string, object>, string?>? requestSuggestions;
    private Action<string, JsonElement>? receiveSuggestions;
    private readonly Func<Dictionary<string, object>, string?>? requestPerception;
    private Action<string, JsonElement>? receivePerception;
    private Action? selectMemoryLibrary;
    internal void ShowMemoryLibrary() => selectMemoryLibrary?.Invoke();

    public void ApplyLibraryResult(string id, JsonElement payload) => receiveLibrary?.Invoke(id, payload);
    public void ApplyCorrectionResult(string id, JsonElement payload) => receiveCorrection?.Invoke(id, payload);
    public void ApplyCapriMemoryResult(string id, JsonElement payload) => receiveCapriMemory?.Invoke(id, payload);
    public void ApplySuggestionsResult(string id, JsonElement payload) => receiveSuggestions?.Invoke(id, payload);
    public void ApplyPerceptionResult(string id, JsonElement payload) => receivePerception?.Invoke(id, payload);
    public void ApplyMemoryResult(string id, JsonElement payload) => receiveMemory?.Invoke(id, payload);
    public void ApplyPersonalityResult(string id, JsonElement payload) => receivePersonality?.Invoke(id, payload);
    private Action<string, JsonElement>? receiveAudioBank;
    private Action<string>? prepareDialogueBankCue;
    private Action? selectDialogueBankPage;
    public void ApplyStudioResult(string id, JsonElement payload)
    {
        receiveStudio?.Invoke(id, payload);
        receiveAudioBank?.Invoke(id, payload);
    }
    public void UpdateCharacterStatus(string message) => refreshCharacterEditor?.Invoke(message);
    private readonly Func<DockPreferences> getDock;
    private readonly Action<DockPreferences> setDock;
    private readonly Action resetDock;
    private readonly Func<RadialMenuPreferences> getRadial;
    private readonly Action<RadialMenuPreferences> setRadial;
    private readonly Func<BehaviorPreferences> getBehavior;
    private readonly Action<BehaviorPreferences> setBehavior;
    private readonly Func<int, string> requestWalk;
    private readonly Func<int, string> requestVerticalMove;
    private readonly Action stopWalk;
    private readonly Action<string> previewEmote;
    private readonly Func<CapriGesturePreferences>? readGesture;
    private readonly Func<CapriGesturePreferences, bool>? saveGesture;
    private readonly Func<CapriGesturePreferences, string, string>? startGesture;
    private readonly Func<string>? stopGesture;
    private readonly Func<string>? gestureStatus;
    private readonly Func<string>? gestureInputDiagnostic;
    private readonly Func<string>? diagnoseGestureStartup;
    private readonly Func<string>? diagnoseG15Parity;
    // H36-B1 local owner-managed PC read-only state. No tool action grants.
    private readonly Func<string>? readPcStatus;
    private readonly Func<bool, string>? startPcSession;
    private readonly Func<bool, string>? resumePcSession;
    private readonly Func<string>? stopPcSession;
    private readonly Func<string>? requestPcFocus;
    private readonly Func<string>? readPcActionStatus;
    private Panel? pcControlPage;

    internal bool IsTrustedPcControlNavigation(Point screenCursor) =>
        !IsDisposed && Visible && ContainsFocus &&
        pcControlPage is { IsDisposed: false, Visible: true } &&
        Bounds.Contains(screenCursor);
    // G16 presentation-only links: reuse the existing Capri ChatPanel and
    // managed Python VoiceEngine; never open a second audio/camera source.
    private readonly Action? openUnifiedChat;
    private readonly Action? openUnifiedHistory;
    private readonly Action? toggleUnifiedMic;
    private readonly Func<bool>? canUseUnifiedMic;
    private readonly Func<string>? readUnifiedVoiceStatus;
    private readonly Dictionary<string, Control> envEditors = new(StringComparer.Ordinal);
    private readonly Func<string, bool>? requestCloudRoute;
    private readonly Func<bool>? readCloudActive;
    private Label? cloudRouteStatus;
    private ComboBox? cloudRoutePicker;
    private readonly Dictionary<string, string> initialValues;
    // G20: local slash action navigates to Gesture Control; never starts camera.
    private Action? selectGestureControlPage;
    private Action? selectPcControlPage;
    internal void ShowPcControlPage() => selectPcControlPage?.Invoke();

    // Shared selector model: Capri and the non-Capri visual profiles
    // have DIFFERENT persisted preferences. Keep every Capri editor
    // synchronized across Appearance, Capri and Capri Pose.
    private static readonly string[] CapriTransitStyles = {
        "off", "fade", "electric", "glitch", "electric-glitch",
        "capri-glitch", "capri-ribbons"
    };
    private static readonly string[] CapriTransitLabels = {
        "Off · instan", "Minimal fade",
        "Electric link · listrik ke dock",
        "Glitch teleport · pixel distortion",
        "Electric + Glitch · hybrid",
        "Capri Glitch · pecahan neon sepanjang jalur",
        "Capri Ribbons · terurai, melesat, terbentuk kembali"
    };
    private readonly List<ComboBox> capriTransitEditors = new();
    private bool syncingCapriTransitEditors;

    private void SyncCapriTransitEditors()
    {
        if (syncingCapriTransitEditors) return;
        syncingCapriTransitEditors = true;
        try
        {
            int selected = Array.IndexOf(CapriTransitStyles,
                getBehavior().TransitCapriStyle);
            if (selected < 0) selected = 0;
            foreach (var editor in capriTransitEditors)
            {
                if (!editor.IsDisposed && editor.SelectedIndex != selected)
                    editor.SelectedIndex = selected;
            }
        }
        finally { syncingCapriTransitEditors = false; }
    }

    private void AddCapriTransitEditor(FlowLayoutPanel panel)
    {
        var editor = MakeChoice(CapriTransitLabels, Array.IndexOf(
            CapriTransitStyles, getBehavior().TransitCapriStyle));
        capriTransitEditors.Add(editor);
        editor.SelectedIndexChanged += (_, _) =>
        {
            if (syncingCapriTransitEditors || editor.SelectedIndex < 0) return;
            string selected = CapriTransitStyles[editor.SelectedIndex];
            if (getBehavior().TransitCapriStyle != selected)
                setBehavior(DockTransitPolicy.WithStyle(getBehavior(),
                    "capri-desktop", selected));
            SyncCapriTransitEditors();
        };
        panel.Controls.Add(SettingRow("Efek teleport Capri Desktop",
            "Khusus Capri: berlaku saat summon/recall/teleport berikutnya, bukan saat idle.",
            editor, 96));
    }

    private void AddCapriRibbonControls(FlowLayoutPanel panel)
    {
        panel.Controls.Add(TextLine("CAPRI RIBBONS · ADVANCED SETTINGS", 32, true));
        panel.Controls.Add(TextLine(
            "Khusus efek Capri Ribbons. Preset mengisi semua angka; ubah satu nilai untuk mode Custom. Terapkan melalui Uji efek (teleport acak).", 88));

        var presetKeys = new[] { "soft", "balanced", "wild", "custom" };
        var preset = MakeChoice(new[] {
            "Soft · halus dan ringan", "Balanced · default",
            "Wild · tebal dan melompat", "Custom · pengaturan sendiri"
        }, Math.Max(0, Array.IndexOf(presetKeys, getBehavior().TransitRibbonPreset)));
        var editors = new List<(NumericUpDown Control, Func<BehaviorPreferences, int> Read)>();
        bool syncing = false;
        void RefreshEditors()
        {
            syncing = true;
            try
            {
                foreach (var (control, read) in editors)
                {
                    int value = read(getBehavior());
                    if ((int)control.Value != value) control.Value = value;
                }
                int index = Array.IndexOf(presetKeys, getBehavior().TransitRibbonPreset);
                if (index >= 0 && preset.SelectedIndex != index)
                    preset.SelectedIndex = index;
            }
            finally { syncing = false; }
        }
        preset.SelectedIndexChanged += (_, _) =>
        {
            if (syncing || preset.SelectedIndex < 0) return;
            string key = presetKeys[preset.SelectedIndex];
            if (key != "custom")
                setBehavior(getBehavior().WithRibbonPreset(key));
            else
                setBehavior(getBehavior() with { TransitRibbonPreset = "custom" });
            RefreshEditors();
        };
        panel.Controls.Add(SettingRow("Preset ribbon",
            "Soft, Balanced atau Wild memperbarui seluruh parameter secara bersamaan.",
            preset, 90));

        void AddNumber(string label, string detail, int min, int max, int increment,
            Func<BehaviorPreferences, int> read,
            Func<BehaviorPreferences, int, BehaviorPreferences> change)
        {
            var input = new NumericUpDown {
                Minimum = min, Maximum = max, Increment = increment,
                Value = read(getBehavior()), Width = 118, Height = 30,
                BackColor = Surface, ForeColor = Foreground,
                TextAlign = HorizontalAlignment.Center
            };
            DarkNative(input);
            input.ValueChanged += (_, _) =>
            {
                if (syncing) return;
                setBehavior(change(getBehavior(), (int)input.Value)
                    with { TransitRibbonPreset = "custom" });
                RefreshEditors();
            };
            editors.Add((input, read));
            panel.Controls.Add(SettingRow(label, detail, input, 84));
        }

        AddNumber("Thickness", "2–16 · tebal utama pita.",
            2, 16, 1, p => p.TransitRibbonThickness,
            (p, v) => p with { TransitRibbonThickness = v });
        AddNumber("Thickness Variance", "0–100 · variasi tebal antar pita dan sepanjang jalur.",
            0, 100, 5, p => p.TransitRibbonThicknessVariance,
            (p, v) => p with { TransitRibbonThicknessVariance = v });
        AddNumber("Curve Amount", "0–100 · lengkungan utama dan perbedaan arah pita.",
            0, 100, 5, p => p.TransitRibbonCurve,
            (p, v) => p with { TransitRibbonCurve = v });
        AddNumber("Jump Amount", "0–100 · gerakan menyentak/melompat ke samping.",
            0, 100, 5, p => p.TransitRibbonJump,
            (p, v) => p with { TransitRibbonJump = v });
        AddNumber("Jitter Amount", "0–100 · gerakan mikro yang dinamis.",
            0, 100, 5, p => p.TransitRibbonJitter,
            (p, v) => p with { TransitRibbonJitter = v });
        AddNumber("Twist Amount", "0–100 · kuatnya pilinan dan rotasi pita.",
            0, 100, 5, p => p.TransitRibbonTwist,
            (p, v) => p with { TransitRibbonTwist = v });
        AddNumber("Ribbon Count", "4–12 · banyaknya pita energi.",
            4, 12, 1, p => p.TransitRibbonCount,
            (p, v) => p with { TransitRibbonCount = v });
        AddNumber("Fleck Density", "0–100 · serpihan putih di sekitar pita.",
            0, 100, 5, p => p.TransitRibbonFleckDensity,
            (p, v) => p with { TransitRibbonFleckDensity = v });
    }

    private void AddCapriRecallLandingControl(FlowLayoutPanel panel)
    {
        panel.Controls.Add(TextLine("CAPRI · RECALL LANDING", 30, true));
        var modes = new[] {
            CapriRecallLandingPolicy.Normal,
            CapriRecallLandingPolicy.Floating,
            CapriRecallLandingPolicy.Dock,
            CapriRecallLandingPolicy.Hybrid
        };
        var labels = new[] {
            "Normal · jatuh dan mencari permukaan",
            "Floating · mengambang di atas dock",
            "Dock Perch · langsung duduk di atas dock",
            "Hybrid · acak mengambang / duduk (50:50)"
        };
        var editor = MakeChoice(labels, Math.Max(0,
            Array.IndexOf(modes, getBehavior().CapriRecallLandingMode)));
        editor.SelectedIndexChanged += (_, _) => {
            if (editor.SelectedIndex < 0) return;
            setBehavior(getBehavior() with {
                CapriRecallLandingMode = modes[editor.SelectedIndex]
            });
        };
        panel.Controls.Add(SettingRow("Posisi setelah recall / summon",
            "Khusus Capri Modern. Floating tetap mengambang sampai aksi berikutnya. "
            + "Dock Perch mengikuti dock saat digeser; jika tidak ada perch/dock valid, "
            + "fallback mengambang. Hybrid memilih acak pada tiap panggilan. Berlaku ketika avatar dipanggil berikutnya.",
            editor, 125));
    }

    private void AddCapriTransitPreview(FlowLayoutPanel panel)
    {
        var preview = MakeButton("Uji efek (teleport acak)",
            (_, _) => previewEmote("teleport"));
        panel.Controls.Add(SettingRow("Preview efek Capri",
            "Menguji efek terpilih dengan memindahkan Capri secara acak. "
            + "Hanya saat avatar idle, mode bukan Static, dan Jangan Teleport OFF.",
            preview, 100));
    }

    private TrackBar? avatarSizeSlider;
    private ComboBox? avatarModeSelector;
    private Label? sizeValue;
    private bool updatingSize;
    private Action? refreshChatEditor;

    public SettingsForm(string? root, Action<string> onMode,
                        Action<int> onSetHeight, Func<int> getHeight,
                        Func<string> getMode, Action onReload,
                        Action<string> onAnchor, Func<string> getAnchor,
                        Action<bool> onAlwaysOnTop, Func<bool> getAlwaysOnTop,
                        Action onResetPosition, Action onExitAvatar,
                        Func<ChatPreferences> getChat, Action<ChatPreferences> setChat,
                        Func<string> getMotion, Action<string> setMotion,
                        Func<string> currentPack, Func<string, bool> onPack,
                        Func<DockPreferences> readDock, Action<DockPreferences> writeDock, Action onResetDock,
                        Func<BehaviorPreferences> readBehavior, Action<BehaviorPreferences> writeBehavior,
                        Func<int, string> onWalk, Func<int, string> onVertical, Action onStopWalk,
                        Action<string> onPreviewEmote,
                        Func<RadialMenuPreferences> readRadial,
                        Action<RadialMenuPreferences> writeRadial,
                        Func<string, string>? onCharacterSwitch = null,
                        Func<Dictionary<string, object>, string?>? onStudio = null,
                        Func<Dictionary<string, object>, string?>? onPersonality = null,
                        Func<Dictionary<string, object>, string?>? onMemory = null,
                        Func<Dictionary<string, object>, string?>? onLibrary = null,
                        Func<Dictionary<string, object>, string?>? onSuggestions = null,
                        Func<Dictionary<string, object>, string?>? onPerception = null,
                        Func<CapriGesturePreferences>? onReadGesture = null,
                        Func<CapriGesturePreferences, bool>? onSaveGesture = null,
                        Func<CapriGesturePreferences, string, string>? onStartGesture = null,
                        Func<string>? onStopGesture = null,
                        Func<string>? onGestureStatus = null,
                        Action? onUnifiedChat = null,
                        Action? onUnifiedHistory = null,
                        Action? onUnifiedMic = null,
                        Func<bool>? onUnifiedMicAllowed = null,
                        Func<string>? onUnifiedVoiceStatus = null,
                        Func<string>? onDiagnoseGestureStartup = null,
                        Func<string>? onDiagnoseG15Parity = null,
                        Func<string>? onGestureInputDiagnostic = null,
                        Func<string, bool>? onCloudRoute = null,
                        Func<bool>? onCloudActive = null,
                        Func<Dictionary<string, object>, string?>? onCorrection = null,
        Func<Dictionary<string, object>, string?>? onCapriMemory = null,
        Func<string>? onPcStatus = null,
        Func<bool, string>? onPcStart = null,
        Func<bool, string>? onPcResume = null,
        Func<string>? onPcStop = null,
        Func<string>? onPcFocus = null,
        Func<string>? onPcActionStatus = null,
        Func<string, string>? onAieProbe = null)
    {
        projectRoot = root;
        aieProbeCommand = onAieProbe;
        requestCloudRoute = onCloudRoute;
        readCloudActive = onCloudActive;
        changeMode = onMode;
        setHeight = onSetHeight;
        currentHeight = getHeight;
        currentMode = getMode;
        reloadSprites = onReload;
        changeAnchor = onAnchor;
        currentAnchor = getAnchor;
        changeAlwaysOnTop = onAlwaysOnTop;
        isAlwaysOnTop = getAlwaysOnTop;
        resetPosition = onResetPosition;
        exitAvatar = onExitAvatar;
        getChatPreferences = getChat;
        setChatPreferences = setChat;
        getMotionMode = getMotion;
        setMotionMode = setMotion;
        getPack = currentPack;
        SettingsPackId = currentPack();
        theme = SettingsVisualTheme.ForPack(SettingsPackId);
        selectPack = onPack;
        requestCharacterSwitch = onCharacterSwitch;
        requestStudio = onStudio;
        requestPersonality = onPersonality;
        requestMemory = onMemory;
        requestLibrary = onLibrary;
        requestCorrection = onCorrection;
        requestCapriMemory = onCapriMemory;
        requestSuggestions = onSuggestions;
        requestPerception = onPerception;
        readGesture = onReadGesture;
        saveGesture = onSaveGesture;
        startGesture = onStartGesture;
        stopGesture = onStopGesture;
        gestureStatus = onGestureStatus;
        gestureInputDiagnostic = onGestureInputDiagnostic;
        diagnoseGestureStartup = onDiagnoseGestureStartup;
        diagnoseG15Parity = onDiagnoseG15Parity;
        readPcStatus = onPcStatus;
        startPcSession = onPcStart;
        resumePcSession = onPcResume;
        stopPcSession = onPcStop;
        requestPcFocus = onPcFocus;
        readPcActionStatus = onPcActionStatus;
        openUnifiedChat = onUnifiedChat;
        openUnifiedHistory = onUnifiedHistory;
        toggleUnifiedMic = onUnifiedMic;
        canUseUnifiedMic = onUnifiedMicAllowed;
        readUnifiedVoiceStatus = onUnifiedVoiceStatus;
        getDock = readDock;
        setDock = writeDock;
        resetDock = onResetDock;
        getRadial = readRadial;
        setRadial = writeRadial;
        getBehavior = readBehavior;
        setBehavior = writeBehavior;
        requestWalk = onWalk;
        requestVerticalMove = onVertical;
        stopWalk = onStopWalk;
        previewEmote = onPreviewEmote;
        initialValues = SafeEnvSettings.Read(root);

        Text = theme.Title + " · Settings";
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(720, 520);
        Size = new Size(960, 690);
        BackColor = Background;
        ForeColor = Foreground;
        Font = new Font("Segoe UI", 8.5f);

        var shell = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 1,
            BackColor = Background, Margin = Padding.Empty,
        };
        int navWidth = theme.IsCapri ? 178 : 158;
        shell.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, navWidth + 30));
        shell.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        shell.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        var navigation = new FlowLayoutPanel {
            Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown,
            WrapContents = false, AutoScroll = true, Padding = new Padding(12, 18, 12, 12), BackColor = Sidebar,
        };
        navigation.Controls.Add(new Label {
            Text = theme.IsCapri ? "Pengaturan Capri" : theme.Title, Width = navWidth, Height = 31, ForeColor = Accent,
            Font = new Font("Segoe UI", 13f, FontStyle.Bold), Margin = Padding.Empty,
        });
        TextBox? navigationSearch = null;
        if (theme.IsCapri)
        {
            navigationSearch = new TextBox {
                Width = navWidth, PlaceholderText = "Cari semua setting...",
                AccessibleName = "Cari semua pengaturan Capri", MaxLength = 100,
                BackColor = Surface, ForeColor = Foreground,
                Margin = new Padding(0, 4, 0, 10)
            };
            DarkNative(navigationSearch);
            navigation.Controls.Add(navigationSearch);
        }
        else navigation.Controls.Add(new Label {
            Text = theme.Subtitle, Width = navWidth, Height = 35, ForeColor = Muted,
            Font = new Font("Segoe UI", 7f), Margin = new Padding(0, 0, 0, 12),
        });
        var content = new Panel {
            Dock = DockStyle.Fill, BackColor = Background,
            Margin = Padding.Empty
        };
        var pageHost = new Panel { Dock = DockStyle.Fill, BackColor = Background };
        var sectionHeader = new Panel {
            Dock = DockStyle.Top, Height = 74, BackColor = Surface,
            Padding = new Padding(22, 12, 16, 8)
        };
        var sectionTitle = new Label {
            Text = "", Dock = DockStyle.Top, Height = 30,
            ForeColor = Foreground,
            Font = new Font("Segoe UI", 14f, FontStyle.Bold)
        };
        var sectionDescription = new Label {
            Text = theme.IsCapri ? "" :
                "DESKTOP SETTINGS // PERSONALIZATION",
            Dock = DockStyle.Bottom, Height = 19, ForeColor = Muted,
            Font = new Font("Segoe UI", 7.4f)
        };
        sectionHeader.Controls.Add(sectionDescription);
        sectionHeader.Controls.Add(sectionTitle);
        sectionHeader.Paint += (_, e) => {
            using var pen = new Pen(theme.IsCapri ? Accent : Border,
                theme.IsCapri ? 2f : 1f);
            e.Graphics.DrawLine(pen, 0, sectionHeader.Height - 1,
                sectionHeader.Width, sectionHeader.Height - 1);
        };
        content.Controls.Add(pageHost);
        content.Controls.Add(sectionHeader);
        var pages = new List<(Panel Page, Button Button)>();
        Action<string>? expandNavigationGroup = null;
        // Capri extension pages use the established Avatar Interaction
        // navigation group/order, but keep independent names and labels.
        const string mischiefPage="Mischief & Random Interaction";
        const string acePage="Avatar Control";
        const string livingPage="Living Companion";
        const string bankPage="Audio Bank";
        const string dialoguePage="Voice Dialogue Bank";
        string RegistryKey(string name)=>name is bankPage or dialoguePage ? "Voice" : name is mischiefPage or acePage or livingPage ? "Avatar Interaction" : name;
        string PageLabel(string name)=>name switch
        {
            mischiefPage=>"Mischief / Random",
            acePage=>"Avatar Control",
            livingPage=>"Living Companion",
            bankPage=>"Audio Bank",
            dialoguePage=>"Voice Dialogue Bank",
            _=>SettingsPageRegistry.Label(name)
        };
        void SelectPage(int index)
        {
            // G21.1.2: the custom ToolStrip popup is a separate native
            // window, unaffected by hiding its parent Settings page.
            // Explicitly cancel it BEFORE switching pages so it cannot
            // remain over Teleport FX, Voice or any other page.
            mappingPopupSession.CloseAll();
            for (int i = 0; i < pages.Count; i++)
            {
                var item = pages[i];
                item.Page.Visible = i == index;
                item.Button.BackColor = i == index ? theme.Selection : Sidebar;
                item.Button.ForeColor = i == index ? Accent : Muted;
            }
            pages[index].Page.BringToFront();
            expandNavigationGroup?.Invoke(SettingsPageRegistry.Group(
                RegistryKey(pages[index].Page.Name), theme.IsCapri));
            sectionTitle.Text = PageLabel(pages[index].Page.Name);
            if (theme.IsCapri)
                sectionDescription.Text = SettingsPageRegistry.Group(
                    RegistryKey(pages[index].Page.Name), theme.IsCapri);
            if (pages[index].Page.Name == "Chat") refreshChatEditor?.Invoke();
            SyncCapriTransitEditors();
        }
        void AddPage(Panel page)
        {
            if (((page.Name is mischiefPage or acePage or bankPage) && !theme.IsCapri) || !SettingsPageRegistry.Visible(RegistryKey(page.Name), theme.IsCapri))
            {
                page.Dispose();
                return;
            }
            int index = pages.Count;
            if (page.Name == "Capri Gesture" && theme.IsCapri)
                selectGestureControlPage = () => SelectPage(index);
            if (page.Name == "Capri PC Control" && theme.IsCapri)
                selectPcControlPage = () => SelectPage(index);
            var button = new Button {
                Text = PageLabel(page.Name),
                Width = navWidth, Height = 32, FlatStyle = FlatStyle.Flat,
                Font = new Font("Segoe UI", 8.4f),
                TextAlign = ContentAlignment.MiddleLeft,
                Padding = new Padding(10, 0, 0, 0),
                Margin = new Padding(0, 0, 0, 3), ForeColor = Muted,
                BackColor = Sidebar, Cursor = Cursors.Hand,
                UseVisualStyleBackColor = false,
            };
            button.FlatAppearance.BorderSize = theme.IsCapri ? 1 : 0;
            button.FlatAppearance.BorderColor = Border;
            button.FlatAppearance.MouseOverBackColor = theme.Selection;
            button.Click += (_, _) => SelectPage(index);
            page.Dock = DockStyle.Fill;
            page.Visible = false;
            pageHost.Controls.Add(page);
            pages.Add((page, button));
        }
        var navigationHost = new Panel {
            Dock = DockStyle.Fill, BackColor = Sidebar, Margin = Padding.Empty
        };
        navigationHost.Controls.Add(navigation);
        SettingsThemeScrollBar.Attach(navigation, navigationHost, theme);
        if (theme.IsCapri)
        {
            var sidebar = new Panel { Dock = DockStyle.Fill, BackColor = Sidebar, Margin = Padding.Empty };
            var footer = new Panel { Dock = DockStyle.Bottom, Height = 56, Padding = new Padding(12, 8, 12, 8) };
            var exitButton = MakeButton("Keluar dari Capri", (_, _) => exitAvatar());
            exitButton.Dock = DockStyle.Fill;
            footer.Controls.Add(exitButton);
            sidebar.Controls.Add(navigationHost);
            sidebar.Controls.Add(footer);
            shell.Controls.Add(sidebar, 0, 0);
        }
        else shell.Controls.Add(navigationHost, 0, 0);
        shell.Controls.Add(content, 1, 0);
        AddPage(BuildAppearance());
        if (requestPersonality != null) AddPage(BuildPersonality());
        if (requestMemory != null) AddPage(BuildMemory());
        if (requestSuggestions != null) AddPage(BuildMemorySuggestions());
        if (SettingsPackId == "capri-desktop" && requestCapriMemory != null)
            AddPage(BuildCapriMemoryConsent());
        if (requestSuggestions != null) AddPage(BuildTopicAwareness());
        if (requestPerception != null) AddPage(BuildPerceptionReview());
        if (requestLibrary != null)
        {
            int libraryIndex = pages.Count;
            AddPage(BuildMemoryLibrary());
            selectMemoryLibrary = () => SelectPage(libraryIndex);
        }
        if (SettingsPackId == "capri-desktop")
        {
            AddPage(BuildCapri());
            if (readGesture != null && saveGesture != null &&
                startGesture != null && stopGesture != null)
                AddPage(BuildCapriGesture());
            if (readGesture != null && saveGesture != null)
                AddPage(BuildCapriGestureMapping());
            if (readPcStatus != null && startPcSession != null &&
                resumePcSession != null && stopPcSession != null)
                AddPage(BuildCapriPcControl());
            AddPage(BuildPoseCalibration());
            AddPage(BuildBehavior());
            AddPage(BuildCapriInteraction());
            AddPage(BuildCapriMischief());
            AddPage(BuildCapriLiving());
            AddPage(BuildCapriSfx());
            AddPage(BuildCapriAvatarCommand());
            AddPage(BuildRandomEvents());
        }
        AddPage(BuildTeleportFx());
        AddPage(BuildDock());
        AddPage(BuildChat());
        AddPage(BuildFields("AI Models",
            "Model lokal · override",
            "Pilih Local (Qwen) atau Cloud (Groq) untuk percakapan Capri, masukkan API key tersensor, dan ubah override model lokal di bagian bawah.",
            new[] {
                ("SATOU_CAPRI_NATURAL_INTENT_SHADOW", "Capri · Natural Tool Intent Preview (C7A)", "OFF (default). ON: Chat mengenali beberapa permintaan tool natural secara lokal, menampilkan kandidat saja. Tidak menjalankan tool, membaca desktop, atau mengirim intent ke Groq. Berlaku setelah restart.", new[] {"false", "true"}),
                ("SATOU_CAPRI_GROQ_PLANNER_SHADOW", "Capri · Groq Tool Planner SHADOW", "OFF (default): Groq tidak menerima tugas planner. ON: hanya mengizinkan perintah terminal manual /capri-plan live-synthetic NAMA dengan konfirmasi KIRIM SINTETIS. Seluruh prompt tetap contoh publik tertanam; tidak membaca GUI/chat, tidak menjalankan tool, tidak memberi izin PC. ZDR bukan izin upload data. Restart.", new[] {"false", "true"}),
                ("SATOU_CAPRI_GROQ_REVIEWED_SHADOW", "Capri · Reviewed Intent SHADOW", "OFF (default). ON bersama Planner SHADOW: perintah terminal /capri-review preview atau shadow KALIMAT mengenali hanya kalimat yang didukung, menampilkan teks kanonik publik, lalu meminta KIRIM INTENT AMAN sebelum kirim SATU permintaan Groq. Teks mentah, UI dan file tidak dikirim; tidak menjalankan tool. Berlaku setelah restart.", new[] {"false", "true"}),
                ("SATOU_CAPRI_GROQ_GUI_PLANNER", "Capri · GUI Planner Proposal (C6C)", "OFF (default). ON bersama dua pengaturan Shadow: ketik /plan system, /plan agent, /plan notepad, atau /plan pc_settings di Capri Chat. Python mengirim kalimat kanonik untuk dilihat; YES hanya izin upload ke Groq. Setelah usulan kembali, pilih Tinjau Tool, lalu izin Jalankan/Batal tetap terpisah. Tidak membaca chat/layar, tidak eksekusi otomatis, tidak tersedia lewat F9. Restart.", new[] {"false", "true"}),
                ("SATOU_MODEL_CHAT", "Model chat bersama", "Dipakai saat preset tidak memilih model sendiri.", Array.Empty<string>()),
                ("SATOU_MODEL_CHAT_SATOU", "Model chat Satou", "Kosongkan untuk memakai model chat bersama.", Array.Empty<string>()),
                ("SATOU_MODEL_CHAT_CAPRI", "Model lokal Capri (legacy)", "Override untuk mode legacy lokal. Local Qwen pada pemilih di atas memakai gateway Qwen3.5 4B.", Array.Empty<string>()),
                ("SATOU_CAPRI_TECHNICAL_STYLE", "Capri · Local Technical Personality", "ADAPTIVE: permintaan teknis eksplisit dijawab lebih fokus, mengurangi humor/pengantar, tanpa mengubah jawaban atau audio setelah dibuat. OFF: gaya Qwen lama. Khusus Capri lokal, berlaku setelah restart.", new[] {"off", "adaptive"}),
                ("SATOU_CAPRI_TECHNICAL_DEPTH", "Capri · Local Technical Depth", "AUTO: seperti NE1F5 (192/320 token). FOCUSED: lebih ringkas (160/240). EXTENDED: lebih rinci (256/480); hanya untuk permintaan teknis jelas dan hanya Qwen lokal. Jawaban suara diatur terpisah pada Voice. Restart.", new[] {"auto", "focused", "extended"}),
                ("SATOU_MODEL_FAST", "Fast model", "Model ringan untuk tugas sederhana.", Array.Empty<string>()),
                ("SATOU_MODEL_VISION", "Vision model", "Model visual jika fitur vision diizinkan.", Array.Empty<string>()),
                ("SATOU_MODEL_EMBED", "Embedding model", "Model embedding lokal.", Array.Empty<string>()),
                ("SATOU_LANGUAGE", "Bahasa utama", "Bahasa untuk respons default.", new[] {"id", "en"}),
            }));
        if (requestStudio != null) AddPage(BuildVoiceStudio());
        if (theme.IsCapri && requestStudio != null) AddPage(BuildAudioBank());
        if (theme.IsCapri)
        {
            int dialogueIndex = pages.Count;
            AddPage(BuildCapriDialogueBank());
            selectDialogueBankPage = () => SelectPage(dialogueIndex);
        }
        AddPage(BuildFields("Voice",
            "Speech & TTS",
            "Pengaturan STT dan TTS lokal. F7/F8/F9 tetap berlaku.",
            new[] {
                ("SATOU_SUPERTONIC_IDLE_SECONDS", "Timer idle Supertonic (detik)",
                    "Khusus Capri. Coba 30 untuk uji. Rentang 30–3600 detik, atau 0 untuk tetap siap. Klik Simpan lalu mulai ulang Capri.",
                    Array.Empty<string>()),
                ("SATOU_WHISPER_IDLE_SECONDS", "Timer idle Whisper (detik)",
                    "Khusus Capri. 30–3600 detik, atau 0 agar model tetap siap. Transkripsi pertama setelah idle memuat ulang model. Simpan lalu mulai ulang Capri.",
                    Array.Empty<string>()),
                ("SATOU_STT_MODEL", "Whisper model", "tiny / base / small / medium", new[] {"tiny", "base", "small", "medium"}),
                ("SATOU_STT_LANGUAGE_MODE", "Language mode", "fixed / auto", new[] {"fixed", "auto"}),
                ("SATOU_STT_BEAM", "STT beam size", "1–10, lebih besar bisa lebih lambat.", Array.Empty<string>()),
                ("SATOU_MIC_AUTO_STOP_EXPERIMENTAL", "Experimental · Mic auto-stop", "OFF (disarankan): klik Mic untuk mulai, klik lagi untuk kirim. ON: deteksi hening otomatis masih eksperimental dan dapat memotong ucapan atau keliru karena noise. Restart diperlukan.", new[] {"false", "true"}),
                ("SATOU_TTS_BACKEND", "TTS backend", "Pilih backend suara aktif.", new[] {"auto", "supertonic", "piper", "windows"}),
                ("SATOU_SUPERTONIC_VOICE", "Supertonic voice", "Pilih voice style F1–F5 yang tersedia di aset lokal.", new[] {"F1", "F2", "F3", "F4", "F5"}),
                ("SATOU_SUPERTONIC_LANGUAGE", "Supertonic language", "auto / id / en / na.", new[] {"auto", "id", "en", "na"}),
                ("SATOU_SUPERTONIC_SPEED", "Supertonic speed", "Kecepatan worker Supertonic 0.7–1.5, default 1.05.", Array.Empty<string>()),
                ("SATOU_CAPRI_LOCAL_TTS_SMOOTH", "Capri · Smooth Local Long Reply", "OFF (disarankan): hasil uji ONNX 29 Nov menunjukkan mode ini justru memperlambat audio. ON hanya untuk A/B eksperimental; menggabungkan segmen pendek, bukan mempercepat inferensi. Hanya Capri + Supertonic; restart.", new[] {"false", "true"}),
                ("SATOU_CAPRI_EMOTIONAL_VOICE_MODE", "Capri · Emotional Voice Delivery", "OFF: kecepatan normal; SUBTLE: variasi tempo halus; EXPRESSIVE: variasi sedikit lebih terasa. Hanya Capri + Supertonic, tanpa aset ekspresi. Berlaku setelah restart.", new[] {"off", "subtle", "expressive"}),
                ("SATOU_CAPRI_CHAT_SPEECH_MODE", "Capri · Typed Chat Speech", "FULL: baca semua teks. SMART_SUMMARY: cuplikan otomatis untuk jawaban panjang. CHAT_ONLY: hanya chat. GUIDED: Capri menanyakan kesimpulan, cuplikan atau lengkap; balas pilihan di Chat atau melalui F9, lalu bisa lanjut penuh. Jawaban lengkap sudah ada di chat; tanpa inferensi kedua. Restart.", new[] {"full", "smart_summary", "chat_only", "guided"}),
                ("SATOU_CAPRI_EXPLANATION_BUTTONS", "Capri · Tombol Opsi Penjelasan", "TRUE: tampilkan tombol Kesimpulan/Lengkap/Cuplikan dan Ya/Tidak pada mode Guided. FALSE: sembunyikan tombol saja; chat dan F9 tetap dapat memilih. Restart.", new[] {"true", "false"}),
                ("SATOU_CAPRI_SUGGESTION_BUTTONS", "Capri · Tombol Saran/Pilihan", "TRUE: tampilkan opsi saran bernomor yang jelas di balasan biasa; klik meneruskan pilihan lewat chat biasa. FALSE (default): tanpa popup saran. Terpisah dari tombol penjelasan; restart.", new[] {"false", "true"}),
                ("SATOU_SUPERTONIC_VOLUME_GAIN", "Supertonic volume gain", "Penguatan volume 0.1–2.0 (dibatasi backend).", Array.Empty<string>()),
                ("SATOU_SUPERTONIC_STEPS", "Supertonic steps", "1–32, bergantung kualitas dan beban CPU.", Array.Empty<string>()),
                ("SATOU_PIPER_SPEED", "Piper fallback speed", "Khusus backend Piper lama jika masih digunakan; tidak memengaruhi Supertonic.", Array.Empty<string>()),
                ("SATOU_SUPERTONIC_LIVE_STREAM", "Live Supertonic streaming", "Memainkan audio secara bertahap.", new[] {"false", "true"}),
                ("SATOU_CAPRI_VOICE_TOOL_SELECTION", "Capri tool · Voice Selection", "OFF (default): tidak memproses frasa pemicu. ON: ucapkan 'Capri tool' melalui F9, konfirmasi F8, lalu F9 lagi untuk memilih status komputer, status agent desktop, ringkasan Notepad, daftar file workspace, atau fokus Notepad (Settings saja). Pilihan kedua juga perlu F8, lalu izin GUI terpisah. Tidak mengaktifkan Groq atau eksekusi otomatis; restart.", new[] {"false", "true"}),
                ("SATOU_VOICE_CONCISE", "Concise voice", "Jawaban suara lebih singkat.", new[] {"false", "true"}),
                ("SATOU_VOICE_MAX_TOKENS", "Voice max tokens", "Batas panjang jawaban suara.", Array.Empty<string>()),
            }));
        if (SettingsPackId == "capri-desktop")
            AddPage(BuildFields("Capri Web",
                "Web Search · Capri Chat (H39-NE1F14-B)",
                "Pencarian web tersedia untuk pertanyaan publik Python dan PostgreSQL melalui Chat teks. Gunakan Tavily atau SerpApi dengan API key yang sudah diatur. Restart diperlukan.",
                new[] {
                    ("SATOU_CAPRI_WEB_SEARCH_MODE", "Capri · Search Mode", "ASK_FIRST: minta izin lewat teks atau F9 dengan konfirmasi transkrip. AUTOMATIC: pencarian otomatis untuk pertanyaan publik yang memenuhi syarat. MANUAL: permintaan eksplisit dengan konfirmasi. OFF: pencarian Capri mati.", new[] {"ask_first", "automatic", "manual", "off"}),
                    ("SATOU_CAPRI_WEB_CHOICE_BUTTONS", "Capri · Tombol Konfirmasi Web", "Preferensi untuk dukungan tombol mendatang. Balas Ya, cari atau Tidak dulu di Chat, atau lewat F9 dengan konfirmasi transkrip.", new[] {"true", "false"}),
                }));
        AddPage(BuildModes());
        AddPage(BuildFields("Runtime",
            "Local Runtime & Performance",
            "Pengaturan performa AI; semua perubahan memerlukan restart.",
            new[] {
                ("SATOU_NUM_CTX", "Context window", "1024–32768 token; RAM lebih besar bila dinaikkan.", Array.Empty<string>()),
                ("SATOU_MAX_TOKENS", "Chat max tokens", "Panjang maksimal respons teks.", Array.Empty<string>()),
                ("SATOU_VOICE_CONCISE_MAX_TOKENS", "Concise max tokens", "Batas jawaban saat concise aktif.", Array.Empty<string>()),
                ("SATOU_LLM_STREAMING", "LLM streaming", "Streaming jawaban model.", new[] {"false", "true"}),
                ("SATOU_OLLAMA_KEEP_ALIVE", "Ollama keep-alive", "Contoh 5m, 30m, 1h, atau 0.", Array.Empty<string>()),
                ("SATOU_VOICE_WARMUP", "Voice warmup", "Preload STT/LLM saat start.", new[] {"false", "true"}),
                ("SATOU_TTS_CHUNKED", "TTS chunked", "Audio dalam potongan pendek.", new[] {"false", "true"}),
                ("SATOU_TTS_CHUNK_CHARS", "TTS chunk characters", "40–1000 karakter per chunk.", Array.Empty<string>()),
                ("SATOU_PROFILE", "Performance logs", "Tampilkan pengukuran performa di terminal.", new[] {"false", "true"}),
            }));
        AddPage(BuildKeyboardShortcuts());
        AddPage(BuildControls());
        // Visual order is persona-specific; underlying page indices remain
        // stable for callbacks such as ShowMemoryLibrary.
        string groupRendered = "";
        var groupButtons = new Dictionary<string, Button>(StringComparer.Ordinal);
        var groupItems = new Dictionary<string, List<Button>>(StringComparer.Ordinal);
        var emptySearch = new Label {
            Text = "Tidak ada pengaturan yang cocok.", AutoSize = false, Width = navWidth, Height = 42,
            ForeColor = Muted, Visible = false
        };
        // Index captions and control metadata, never editor values or secrets.
        var settingIndex=new List<(int Page,Control Target,string Title,string Search)>();
        void IndexSettings(Control node,int index,string pageLabel,string group)
        {
            string title="",detail="";
            if(node.AccessibleName is {Length:>0} named && node is TableLayoutPanel)
            {title=named;detail=node.AccessibleDescription??"";}
            else if(node is Button or CheckBox or RadioButton)
                title=node.Text;
            else if(node is Label label && label.Font.Bold && label.Text.Length<=100)
                title=label.Text;
            if(!string.IsNullOrWhiteSpace(title) && title.Length<=160 && !title.Any(char.IsControl))
                settingIndex.Add((index,node,title+" · "+pageLabel,group+" "+pageLabel+" "+title+" "+detail));
            if(node is TableLayoutPanel && node.AccessibleName is {Length:>0})return;
            foreach(Control child in node.Controls)IndexSettings(child,index,pageLabel,group);
        }
        var searchResults=new ListBox {Width=navWidth,Height=300,HorizontalScrollbar=true,
            BackColor=Surface,ForeColor=Foreground,Visible=false,IntegralHeight=false,
            AccessibleName="Hasil pencarian pengaturan global"};
        DarkNative(searchResults);
        var searchOpen=MakeButton("Buka pengaturan terpilih",(_,_)=>{});
        searchOpen.Width=navWidth;searchOpen.Visible=false;
        var searchMatches=new List<(int Page,Control Target,string Title,string Search)>();
        void OpenSearchResult()
        {
            int selected=searchResults.SelectedIndex;
            if(selected<0 || selected>=searchMatches.Count)return;
            var match=searchMatches[selected];
            if(navigationSearch!=null)navigationSearch.Text="";
            SelectPage(match.Page);
            // Select containing tabs if necessary and scroll actual controls;
            // never click a button or change an editor value.
            var chain=new List<Control>();
            for(Control? node=match.Target;node!=null && node!=pages[match.Page].Page;node=node.Parent)chain.Add(node);
            chain.Reverse();
            foreach(var node in chain)
                if(node is TabPage tab && tab.Parent is TabControl tabs)tabs.SelectedTab=tab;
            BeginInvoke((Action)(()=>{
                if(IsDisposed || match.Target.IsDisposed)return;
                for(Control? node=match.Target.Parent;node!=null && node!=pages[match.Page].Page.Parent;node=node.Parent)
                    if(node is ScrollableControl scroll && scroll.AutoScroll)scroll.ScrollControlIntoView(match.Target);
            }));
        }
        searchOpen.Click+=(_,_)=>OpenSearchResult();
        searchResults.DoubleClick+=(_,_)=>OpenSearchResult();
        searchResults.KeyDown+=(_,e)=>{if(e.KeyCode==Keys.Enter){e.SuppressKeyPress=true;OpenSearchResult();}};
        string expandedGroup = "";
        void Expand(string key)
        {
            expandedGroup = key;
            string query = navigationSearch?.Text.Trim() ?? "";
            bool searching = query.Length > 0;
            navigation.SuspendLayout();
            try
            {
                foreach (var (group, header) in groupButtons)
                {
                    bool active = group == key;
                    header.Visible = !searching;
                    header.Text = (active ? "▾  " : "▸  ") + group;
                    header.ForeColor = active ? Accent : Muted;
                    foreach (var item in groupItems[group])
                    {
                        item.Visible = !searching && active;
                    }
                }
                searchResults.BeginUpdate();
                try
                {
                    searchResults.Items.Clear();searchMatches.Clear();
                    if(searching)
                    {
                        var tokens=query.Split(' ',StringSplitOptions.RemoveEmptyEntries|StringSplitOptions.TrimEntries);
                        searchMatches.AddRange(settingIndex.Where(x=>tokens.All(t=>x.Search.Contains(t,StringComparison.CurrentCultureIgnoreCase)))
                            .OrderByDescending(x=>x.Title.Contains(query,StringComparison.CurrentCultureIgnoreCase)));
                        foreach(var match in searchMatches)searchResults.Items.Add(match.Title);
                        if(searchResults.Items.Count>0)searchResults.SelectedIndex=0;
                    }
                }
                finally {searchResults.EndUpdate();}
                searchResults.Visible=searching && searchMatches.Count>0;
                searchOpen.Visible=searchResults.Visible;
                emptySearch.Visible=searching && searchMatches.Count==0;
            }
            finally { navigation.ResumeLayout(); }
        }
        expandNavigationGroup = Expand;
        foreach (var item in pages.Select((entry, index) => (entry, index))
            .OrderBy(item => SettingsPageRegistry.Order(RegistryKey(item.entry.Page.Name),
                theme.IsCapri)).ThenBy(item => item.index))
        {
            string group = SettingsPageRegistry.Group(RegistryKey(item.entry.Page.Name),
                theme.IsCapri);
            if (group != groupRendered)
            {
                groupRendered = group;
                var heading = new Button {
                    Text = "▸  " + group, Width = navWidth, Height = 30,
                    BackColor = Sidebar, ForeColor = Muted,
                    Font = new Font("Segoe UI", 7.3f, FontStyle.Bold),
                    TextAlign = ContentAlignment.MiddleLeft,
                    FlatStyle = FlatStyle.Flat,
                    Cursor = Cursors.Hand,
                    Margin = new Padding(0, 7, 0, 2)
                };
                heading.FlatAppearance.BorderSize = 0;
                heading.Click += (_, _) => Expand(group);
                groupButtons.Add(group, heading);
                groupItems.Add(group, new List<Button>());
                navigation.Controls.Add(heading);
            }
            groupItems[group].Add(item.entry.Button);
            navigation.Controls.Add(item.entry.Button);
        }
        if (navigationSearch != null)
        {
            for(int index=0;index<pages.Count;index++)
            {
                var page=pages[index].Page;
                string label=PageLabel(page.Name),group=SettingsPageRegistry.Group(RegistryKey(page.Name),theme.IsCapri);
                settingIndex.Add((index,page,label,group+" "+label));
                IndexSettings(page,index,label,group);
            }
            navigation.Controls.Add(searchResults);
            navigation.Controls.Add(searchOpen);
            navigation.Controls.Add(emptySearch);
            navigationSearch.TextChanged += (_, _) => Expand(expandedGroup);
            navigationSearch.KeyDown+=(_,e)=>{if(e.KeyCode==Keys.Enter && searchResults.SelectedIndex>=0){e.SuppressKeyPress=true;OpenSearchResult();}};
        }
        else {emptySearch.Dispose();searchResults.Dispose();searchOpen.Dispose();}
        Controls.Add(shell);
        SelectPage(0);
        Activated += (_, _) => refreshChatEditor?.Invoke();
        InitializeDropdownFocusGuard();
        VisibleChanged += (_, _) => {
            if (!Visible) mappingPopupSession.CloseAll();
        };
        FormClosing += (_, _) => mappingPopupSession.CloseAll();
    }

    internal void ShowGestureControlPage()
    {
        if (IsDisposed || !theme.IsCapri) return;
        selectGestureControlPage?.Invoke();
    }

    private Panel BuildTopicAwareness()
    {
        var page = NewPage("Topic Awareness");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Topic Awareness & Perception", 42, true));
        panel.Controls.Add(TextLine(
            "Pelacakan topik lokal ini hanya menghitung kategori yang kamu bicarakan. "
            + "Tidak menyimpan kalimat, tidak menyimpulkan kesukaan. "
            + "Perception Ledger opsional hanya membentuk dugaan SEMENTARA "
            + "dari pernyataan langsung, belum mengubah respons/ekspresi AI. "
            + "Tersimpan bersama untuk Satou dan Capri.",
            116));

        var enabled = new CheckBox {
            Width = 550, Height = 42, Text = "Aktifkan Topic Engagement Tracking",
            Checked = initialValues["SATOU_TOPIC_TRACKING_ENABLED"] == "true",
            BackColor = Background, ForeColor = Foreground,
        };
        panel.Controls.Add(enabled);
        panel.Controls.Add(TextLine(
            "Hanya percakapan pengguna dengan model lokal yang selesai diproses. "
            + "Kalimat yang memuat informasi pribadi/sensitif atau 'jangan diingat' tidak dihitung. "
            + "Tidak ada pemanggilan API/LLM tambahan.",
            86));
        panel.Controls.Add(TextLine("Kategori yang boleh dihitung", 36, true));

        var names = new[] { "projects", "studies", "work", "coding", "games" };
        var labels = new[] {
            "Proyek", "Perkuliahan", "Pekerjaan", "Pemrograman",
            "Game & hiburan"
        };
        var active = new HashSet<string>(
            initialValues["SATOU_TOPIC_CATEGORIES"].Split(','),
            StringComparer.Ordinal);
        var choices = new Dictionary<string, CheckBox>(StringComparer.Ordinal);
        for (int i = 0; i < names.Length; i++)
        {
            var choice = new CheckBox {
                Width = 540, Height = 32, Text = labels[i],
                Checked = active.Contains(names[i]),
                BackColor = Background, ForeColor = Foreground,
            };
            choices[names[i]] = choice;
            panel.Controls.Add(choice);
        }
        var durationValues = new[] { "1", "3", "7" };
        var selected = Array.IndexOf(
            durationValues, initialValues["SATOU_TOPIC_RETENTION_DAYS"]);
        var duration = MakeChoice(
            new[] { "1 hari", "3 hari", "7 hari (default)" },
            Math.Max(selected, 0));
        panel.Controls.Add(SettingRow("Masa simpan agregat",
            "Data lama dibersihkan saat pelacakan aktif dan menerima data baru "
            + "atau saat statistik dibaca. Tidak menghapus Memory Library.",
            duration, 94));

        panel.Controls.Add(TextLine("Perception Memory", 40, true));
        panel.Controls.Add(TextLine(
            "Opsional. Menafsirkan pernyataan eksplisit seperti 'aku sedang sibuk' "
            + "atau 'aku sedang mengerjakan proyek' menjadi dugaan sementara. "
            + "Tidak menyimpan teks, tidak menghubungkan proyek dengan kampus tanpa pernyataan jelas, "
            + "dan TIDAK meneruskan dugaan ini ke Qwen, avatar, atau Memory Library. "
            + "Berlaku bersama Satou dan Capri.",
            116));
        var perceive = new CheckBox {
            Width = 550, Height = 42, Text = "Aktifkan Perception Ledger (beta)",
            Checked = initialValues["SATOU_PERCEPTION_ENABLED"] == "true",
            BackColor = Background, ForeColor = Foreground,
        };
        panel.Controls.Add(perceive);
        var perceptionDurations = new[] { "1", "3", "7" };
        var perceptionSelected = Array.IndexOf(
            perceptionDurations, initialValues["SATOU_PERCEPTION_RETENTION_DAYS"]);
        var perceptionDuration = MakeChoice(
            new[] { "1 hari", "3 hari (default)", "7 hari" },
            Math.Max(perceptionSelected, 1));
        panel.Controls.Add(SettingRow("Masa berlaku dugaan",
            "Dugaan hilang otomatis setelah masa berlaku, dapat ditolak/dihapus. "
            + "Menonaktifkan tracking menghentikan pembentukan dugaan baru.",
            perceptionDuration, 96));

        panel.Controls.Add(TextLine("Natural Conversation Initiative", 44, true));
        panel.Controls.Add(TextLine(
            "OFF secara default. Dengan izinmu, Satou dapat menawarkan Qwen "
            + "kesempatan menanggapi topik yang berulang pada beberapa hari. "
            + "Qwen bebas tidak bertanya; ini bukan template, bukan perintah "
            + "untuk bertanya, dan tidak menyimpulkan kamu suka suatu topik. "
            + "Jika Perception aktif, dugaan sementara hanya digunakan sebagai "
            + "petunjuk tidak mengikat. Tidak ada model atau cloud tambahan.",
            118));
        var initiativeModes = new[] { "off", "gentle", "balanced" };
        var initiativeLabels = new[] {
            "OFF (default)",
            "Gentle · maks. 1 kesempatan/hari, jeda 8 giliran",
            "Balanced · maks. 2 kesempatan/hari, jeda 5 giliran"
        };
        var initiativeIndex = Array.IndexOf(
            initiativeModes, initialValues["SATOU_INITIATIVE_MODE"]);
        var initiativeMode = MakeChoice(
            initiativeLabels, Math.Max(initiativeIndex, 0));
        panel.Controls.Add(SettingRow("Tingkat inisiatif",
            "Hanya percakapan biasa dengan model lokal. Minimal 3 pembahasan "
            + "pada 2 hari berbeda, sesuai kategori yang dipilih. "
            + "Keduanya hanya batas kesempatan, bukan target pertanyaan.",
            initiativeMode, 106));

        void RefreshControls()
        {
            foreach (var choice in choices.Values) choice.Enabled = enabled.Checked;
            duration.Enabled = enabled.Checked;
            perceive.Enabled = enabled.Checked;
            perceptionDuration.Enabled = enabled.Checked && perceive.Checked;
            initiativeMode.Enabled = enabled.Checked;
        }
        enabled.CheckedChanged += (_, _) => RefreshControls();
        perceive.CheckedChanged += (_, _) => RefreshControls();
        RefreshControls();

        panel.Controls.Add(MakeButton("Simpan Topic Awareness · restart Satou", (_, _) =>
        {
            var selectedCategories = names.Where(x => choices[x].Checked).ToArray();
            if (selectedCategories.Length == 0)
            {
                MessageBox.Show(this, "Pilih minimal satu kategori.",
                    "Kategori diperlukan", MessageBoxButtons.OK,
                    MessageBoxIcon.Information);
                return;
            }
            if (MessageBox.Show(this,
                "Simpan pengaturan Topic Awareness? Perception Ledger hanya "
                + "membuat dugaan sementara. Bila inisiatif diaktifkan, Qwen "
                + "mendapat petunjuk opsional untuk menanggapi topik berulang; "
                + "tidak ada pertanyaan wajib. Perubahan setelah restart Satou.",
                "Konfirmasi Topic Awareness",
                MessageBoxButtons.YesNo, MessageBoxIcon.Question)
                != DialogResult.Yes)
                return;
            var values = new Dictionary<string, string>(StringComparer.Ordinal) {
                ["SATOU_TOPIC_TRACKING_ENABLED"] = enabled.Checked ? "true" : "false",
                ["SATOU_TOPIC_CATEGORIES"] = string.Join(",", selectedCategories),
                ["SATOU_TOPIC_RETENTION_DAYS"] = durationValues[duration.SelectedIndex],
                ["SATOU_PERCEPTION_ENABLED"] =
                    enabled.Checked && perceive.Checked ? "true" : "false",
                ["SATOU_PERCEPTION_RETENTION_DAYS"] =
                    perceptionDurations[perceptionDuration.SelectedIndex],
                ["SATOU_INITIATIVE_MODE"] = enabled.Checked
                    ? initiativeModes[initiativeMode.SelectedIndex] : "off",
            };
            bool saved = SafeEnvSettings.TrySave(projectRoot, values, out var message);
            if (saved)
            {
                foreach (var entry in values) initialValues[entry.Key] = entry.Value;
            }
            MessageBox.Show(this, message,
                saved ? "Topic Awareness tersimpan" : "Gagal menyimpan",
                MessageBoxButtons.OK,
                saved ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
        }));
        panel.Controls.Add(TextLine(
            "Baca statistik melalui terminal: /topic-stats. "
            + "Hapus semua hitungan, bahkan setelah fitur dimatikan: /topic-clear. "
            + "Menonaktifkan tracking menghentikan data baru tetapi tidak langsung "
            + "menghapus data lama; gunakan /topic-clear jika ingin menghapusnya.",
            105));
        panel.Controls.Add(TextLine(
            "Lihat dugaan: /perception-stats. Koreksi: /perception-dismiss ID. "
            + "Hapus seluruh dugaan: /perception-clear. "
            + "Inisiatif (opsional): /initiative-status dan /initiative-reset. "
            + "Qwen bisa memilih tidak bertanya; tidak ada perubahan ekspresi. "
            + "Matikan tracking dan restart untuk menghentikan pencatatan baru.",
            100));
        return page;
    }

    private Panel BuildPerceptionReview()
    {
        var page = NewPage("Perception Review");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Perception Review", 44, true));
        panel.Controls.Add(TextLine(
            "Persepsi adalah dugaan sementara dari pernyataan langsungmu, "
            + "BUKAN fakta permanen. Belum dikirim ke Qwen dan tidak memengaruhi avatar. "
            + "Kamu dapat memeriksa asal sinyal, tanggal, masa berlaku, dan menolak dugaan terpilih. "
            + "Persepsi digunakan bersama Satou dan Capri.",
            114));
        var status = TextLine(
            "Klik Muat untuk melihat persepsi dari runtime aktif. "
            + "Fitur boleh dinonaktifkan sambil tetap meninjau data lama.",
            74);
        panel.Controls.Add(status);
        var entries = new ListBox {
            Width = 540, Height = 160, BackColor = Surface,
            ForeColor = Foreground, BorderStyle = BorderStyle.FixedSingle,
            IntegralHeight = false, Font = new Font("Segoe UI", 9.5f)
        };
        DarkNative(entries);
        panel.Controls.Add(entries);
        var details = new TextBox {
            Width = 540, Height = 190, Multiline = true, ReadOnly = true,
            ScrollBars = ScrollBars.Vertical, BackColor = Surface,
            ForeColor = Foreground, BorderStyle = BorderStyle.FixedSingle,
            TabStop = false
        };
        DarkNative(details);
        panel.Controls.Add(TextLine("Asal sinyal dan ketidakpastian", 35, true));
        panel.Controls.Add(details);
        var records = new List<JsonElement>();
        bool busy = false, loaded = false;
        string? pending = null, requestedCharacter = null, loadedCharacter = null;
        Button? refresh = null, dismiss = null;
        string ActiveCharacter() => getPack() == "capri-desktop" ? "capri" : "satou";
        void RefreshButtons()
        {
            bool valid = loaded && loadedCharacter == ActiveCharacter()
                && entries.SelectedIndex >= 0 && entries.SelectedIndex < records.Count;
            entries.Enabled = loaded && !busy && loadedCharacter == ActiveCharacter();
            if (refresh != null) refresh.Enabled = !busy;
            if (dismiss != null) dismiss.Enabled = !busy && valid;
        }
        void ClearList()
        {
            entries.Items.Clear();
            records.Clear();
            details.Clear();
            loaded = false;
            loadedCharacter = null;
            RefreshButtons();
        }
        entries.SelectedIndexChanged += (_, _) =>
        {
            int i = entries.SelectedIndex;
            if (i < 0 || i >= records.Count || loadedCharacter != ActiveCharacter())
                details.Clear();
            else
            {
                var item = records[i];
                details.Text =
                    "Status: dugaan sementara, bukan fakta terkonfirmasi" +
                    "\r\nKategori: " + item.GetProperty("category").GetString() +
                    "\r\nKesan: " + item.GetProperty("perception").GetString() +
                    "\r\nKeyakinan (heuristik): " + item.GetProperty("confidence").GetString() +
                    "\r\nJenis bukti: pernyataan pengguna langsung" +
                    "\r\nKode bukti: " + item.GetProperty("evidence_code").GetString() +
                    "\r\nPengamatan: " + item.GetProperty("mentions").GetInt32() +
                    " / " + item.GetProperty("active_days").GetInt32() + " hari" +
                    "\r\nTerakhir: " + item.GetProperty("last_day").GetString() +
                    "\r\nKedaluwarsa: " + item.GetProperty("expires_on").GetString();
            }
            RefreshButtons();
        };
        void Submit(string action)
        {
            if (busy || (action != "list" &&
                         (!loaded || loadedCharacter != ActiveCharacter())))
            {
                if (!busy) status.Text = "Karakter berubah. Muat ulang daftar terlebih dahulu.";
                return;
            }
            var data = new Dictionary<string, object> {
                ["character"] = ActiveCharacter(),
                ["action"] = action
            };
            if (action == "dismiss")
            {
                int index = entries.SelectedIndex;
                if (index < 0 || index >= records.Count) return;
                var item = records[index];
                string key = item.GetProperty("id").GetString() ?? "";
                string description = item.GetProperty("perception").GetString() ?? "";
                if (MessageBox.Show(this,
                    "Tolak dugaan berikut?\n\n" + description +
                    "\n\nPenolakan ini hanya memengaruhi Perception Ledger, bukan Memory Library. "
                    + "Dugaan baru dapat muncul lagi setelah masa penolakan berakhir.",
                    "Tolak persepsi sementara", MessageBoxButtons.YesNo,
                    MessageBoxIcon.Question) != DialogResult.Yes)
                    return;
                data["perception_id"] = key;
                data["expected_last_day"] = item.GetProperty("last_day").GetString() ?? "";
                data["expected_mentions"] = item.GetProperty("mentions").GetInt32();
            }
            string? id = requestPerception?.Invoke(data);
            if (id == null)
            {
                status.Text = "Runtime belum idle atau tidak tersedia. Selesaikan respons dahulu.";
                return;
            }
            pending = id;
            requestedCharacter = ActiveCharacter();
            busy = true;
            status.Text = "Menunggu hasil review dari Satou...";
            RefreshButtons();
        }
        receivePerception = (id, payload) =>
        {
            if (id != pending) return;
            pending = null;
            busy = false;
            try
            {
                string? character = payload.GetProperty("character").GetString();
                if (character != requestedCharacter ||
                    character != ActiveCharacter())
                    throw new FormatException("Character changed");
                string message = payload.GetProperty("message").GetString() ?? "";
                if (!payload.GetProperty("ok").GetBoolean())
                {
                    ClearList();
                    status.Text = message;
                    return;
                }
                var profile = payload.GetProperty("profile");
                var items = profile.GetProperty("items");
                if (items.ValueKind != JsonValueKind.Array ||
                    items.GetArrayLength() > 5)
                    throw new FormatException("Invalid perception list");
                var read = new List<JsonElement>();
                var unique = new HashSet<string>(StringComparer.Ordinal);
                foreach (var item in items.EnumerateArray())
                {
                    string key = item.GetProperty("id").GetString() ?? "";
                    string label = item.GetProperty("perception").GetString() ?? "";
                    string evidence = item.GetProperty("evidence_code").GetString() ?? "";
                    string? confidence = item.GetProperty("confidence").GetString();
                    string? statusValue = item.GetProperty("status").GetString();
                    int mentions = item.GetProperty("mentions").GetInt32();
                    int days = item.GetProperty("active_days").GetInt32();
                    if (key is not ("busy_recently" or "project_in_progress"
                                  or "academic_project" or "coursework_in_progress"
                                  or "busy_with_project")
                        || !unique.Add(key) || statusValue != "tentative"
                        || confidence is not ("rendah" or "sedang")
                        || item.GetProperty("confirmed_fact").GetBoolean()
                        || label.Length is < 3 or > 100 || evidence.Length is < 3 or > 96
                        || mentions is < 1 or > 12 || days is < 1 or > 7
                        || !DateOnly.TryParseExact(
                            item.GetProperty("last_day").GetString(), "yyyy-MM-dd",
                            System.Globalization.CultureInfo.InvariantCulture,
                            System.Globalization.DateTimeStyles.None, out _))
                        throw new FormatException("Invalid perception item");
                    read.Add(item.Clone());
                }
                records.Clear();
                records.AddRange(read);
                entries.Items.Clear();
                details.Clear();
                foreach (var item in records)
                    entries.Items.Add(item.GetProperty("category").GetString()
                        + " · " + item.GetProperty("perception").GetString());
                loadedCharacter = character;
                loaded = true;
                status.Text = message + " Dugaan aktif: " + records.Count +
                              "/5. " + (profile.GetProperty("enabled").GetBoolean()
                                ? "Pencatatan aktif." : "Pencatatan nonaktif.");
            }
            catch (Exception ex) when (ex is KeyNotFoundException
                or InvalidOperationException or FormatException
                or OverflowException or ArgumentException)
            {
                ClearList();
                status.Text = "Respons review tidak valid. Muat ulang daftar.";
            }
            RefreshButtons();
        };
        refresh = MakeButton("Muat / Refresh Persepsi", (_, _) => Submit("list"));
        dismiss = MakeButton("Tolak Dugaan Terpilih", (_, _) => Submit("dismiss"));
        panel.Controls.Add(refresh);
        panel.Controls.Add(dismiss);
        panel.Controls.Add(TextLine(
            "Untuk menghapus seluruh dugaan gunakan /perception-clear di terminal "
            + "dengan konfirmasi khusus. Tidak ada tombol 'jadikan fakta', "
            + "tidak ada penyimpanan ke Memory Library dari halaman ini.",
            93));
        RefreshButtons();
        return page;
    }

    private Panel BuildMemorySuggestions()
    {
        var page = NewPage("Memory Review");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Memory Suggestions · Review", 42, true));
        panel.Controls.Add(TextLine(
            "Satou dapat mengusulkan fakta dari kalimatmu sendiri setelah balasan lokal selesai. "
            + "Item yang tercantum pada daftar review BELUM menjadi memori sebelum kamu menyetujuinya. "
            + "Mode Auto terpisah dapat menyimpan catatan aktivitas game setelah klarifikasi. "
            + "Antrian review dipakai bersama Satou dan Capri.",
            112));
        panel.Controls.Add(TextLine(
            "Pilih mode penyimpanan. Konfirmasi manual tetap tersedia; mode otomatis "
            + "memerlukan izin eksplisit dan tidak menyimpan informasi sensitif atau yang dilarang pengguna. "
            + "Character Memory (riwayat percakapan) memiliki pengaturan terpisah.",
            82));

        var autoEnabled = initialValues["SATOU_MEMORY_AUTO_SAVE_ENABLED"] == "true";
        var chatEnabled = initialValues["SATOU_MEMORY_CONVERSATIONAL_ENABLED"] == "true";
        var suggestEnabled = initialValues["SATOU_MEMORY_SUGGEST_ENABLED"] == "true";
        var modeIndex = suggestEnabled
            ? (chatEnabled ? (autoEnabled ? 3 : 2) : 1) : 0;
        var memoryMode = MakeChoice(new[] {
            "Off · tanpa usulan otomatis",
            "Review Only · tinjau sebelum menyimpan",
            "Conversational · klarifikasi + persetujuan tiap fakta",
            "Conversational Auto · simpan setelah jawaban jelas",
        }, modeIndex);
        panel.Controls.Add(SettingRow(
            "Mode memori percakapan",
            "Pengaturan ini memerlukan restart Python. Semua mode mematikan auto-capture lama; "
            + "tidak mengubah Character Memory atau izin cloud.",
            memoryMode, 100));
        panel.Controls.Add(MakeButton("Simpan mode memori · restart Satou", (_, _) =>
        {
            if (memoryMode.SelectedIndex == 3 &&
                MessageBox.Show(this,
                    "Aktifkan penyimpanan otomatis SETELAH klarifikasi pengguna? "
                    + "Catatan non-sensitif akan disimpan ke SQLite lokal tanpa konfirmasi per fakta. "
                    + "Perintah 'jangan simpan/ingat' tetap didahulukan. "
                    + "Tidak ada pengiriman memori ke Gemini. "
                    + "Restart Satou diperlukan. Lanjutkan?",
                    "Izin Conversational Auto-Memory",
                    MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes)
                return;
            if (memoryMode.SelectedIndex != 3 &&
                MessageBox.Show(this,
                    "Simpan mode memori ini? Sistem auto-capture lama akan dinonaktifkan "
                    + "agar tidak menulis fakta tanpa kebijakan mode baru. "
                    + "Restart Satou diperlukan.",
                    "Konfirmasi mode memori",
                    MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes)
                return;
            var index = memoryMode.SelectedIndex;
            var values = new Dictionary<string, string>(StringComparer.Ordinal) {
                ["SATOU_MEMORY_SUGGEST_ENABLED"] = index > 0 ? "true" : "false",
                ["SATOU_MEMORY_CONVERSATIONAL_ENABLED"] = index > 1 ? "true" : "false",
                ["SATOU_MEMORY_AUTO_SAVE_ENABLED"] = index == 3 ? "true" : "false",
                ["SATOU_COMPANION_AUTO_CAPTURE"] = "false",
            };
            bool saved = SafeEnvSettings.TrySave(projectRoot, values, out var message);
            if (saved)
            {
                foreach (var entry in values) initialValues[entry.Key] = entry.Value;
            }
            MessageBox.Show(this, message,
                saved ? "Mode Memory tersimpan" : "Gagal menyimpan",
                MessageBoxButtons.OK,
                saved ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
        }));
        panel.Controls.Add(TextLine(
            "Mode Auto hanya menyimpan detail game yang jelas dan berasal dari jawabanmu "
            + "setelah Satou bertanya. Ucapan 'tidak perlu diingat' membatalkan penyimpanan "
            + "untuk giliran tersebut. Review tetap tersedia untuk kandidat lain.",
            94));

        var status = TextLine("Muat antrean untuk meninjau usulan memori.", 65);
        panel.Controls.Add(status);
        var entries = new ListBox {
            Width = 540, Height = 174, BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle, IntegralHeight = false,
            Font = new Font("Segoe UI", 9.5f),
        };
        DarkNative(entries);
        panel.Controls.Add(TextLine("Usulan menunggu persetujuan (maks. 24)", 36, true));
        panel.Controls.Add(entries);
        var details = new TextBox {
            Width = 540, Height = 126, Multiline = true, ReadOnly = true,
            ScrollBars = ScrollBars.Vertical, BackColor = Surface,
            ForeColor = Foreground, BorderStyle = BorderStyle.FixedSingle,
            TabStop = false,
        };
        DarkNative(details);
        panel.Controls.Add(TextLine("Tinjau isi yang akan disimpan", 34, true));
        panel.Controls.Add(details);

        var records = new List<JsonElement>();
        string? pending = null, requestCharacter = null, loadedCharacter = null;
        bool busy = false, loaded = false;
        Button? refresh = null, approve = null, dismiss = null;
        string ActiveCharacter() => getPack() == "capri-desktop" ? "capri" : "satou";
        void RefreshButtons()
        {
            bool selected = loaded && loadedCharacter == ActiveCharacter() &&
                            entries.SelectedIndex >= 0 && entries.SelectedIndex < records.Count;
            entries.Enabled = loaded && !busy;
            if (refresh != null) refresh.Enabled = !busy;
            if (approve != null) approve.Enabled = !busy && selected;
            if (dismiss != null) dismiss.Enabled = !busy && selected;
        }
        void ClearList()
        {
            records.Clear();
            entries.Items.Clear();
            details.Clear();
            loaded = false;
            loadedCharacter = null;
            RefreshButtons();
        }
        entries.SelectedIndexChanged += (_, _) =>
        {
            int i = entries.SelectedIndex;
            if (i < 0 || i >= records.Count || loadedCharacter != ActiveCharacter())
            {
                details.Clear();
            }
            else
            {
                var entry = records[i];
                details.Text =
                    "Sumber: " + entry.GetProperty("source_character").GetString() +
                    " | Kategori: " + entry.GetProperty("category").GetString() +
                    "\r\nJudul: " + entry.GetProperty("title").GetString() +
                    "\r\nIsi usulan: " + entry.GetProperty("content").GetString();
            }
            RefreshButtons();
        };

        void Submit(string action)
        {
            if (busy || (action != "list" && (!loaded || loadedCharacter != ActiveCharacter())))
            {
                if (!busy) status.Text = "Karakter berubah. Muat ulang daftar sebelum meninjau.";
                return;
            }
            var data = new Dictionary<string, object> {
                ["character"] = ActiveCharacter(), ["action"] = action,
            };
            if (action is "approve" or "dismiss")
            {
                int index = entries.SelectedIndex;
                if (index < 0 || index >= records.Count) return;
                var entry = records[index];
                int ident = entry.GetProperty("id").GetInt32();
                string content = entry.GetProperty("content").GetString() ?? "";
                var label = action == "approve" ? "Simpan ke Shared Memory Library" : "Tolak usulan";
                string message = label + "?\n\n" + content +
                    "\n\nTindakan ini tidak bisa dibatalkan dari halaman review.";
                if (MessageBox.Show(message, "Konfirmasi Memory Suggestions",
                    MessageBoxButtons.YesNo, action == "approve"
                        ? MessageBoxIcon.Question : MessageBoxIcon.Warning) != DialogResult.Yes)
                    return;
                data["suggestion_id"] = ident;
                data["expected_content"] = content; // Concurrency-safe snapshot.
            }
            var id = requestSuggestions?.Invoke(data);
            if (id == null)
            {
                status.Text = "Runtime belum idle atau belum siap. Selesaikan respons / tekan ESC.";
                return;
            }
            pending = id;
            requestCharacter = ActiveCharacter();
            busy = true;
            status.Text = "Menunggu respons review dari Satou...";
            RefreshButtons();
        }

        receiveSuggestions = (id, payload) =>
        {
            if (id != pending) return;
            pending = null;
            busy = false;
            try
            {
                string? returnedCharacter = payload.GetProperty("character").GetString();
                if (returnedCharacter != requestCharacter || returnedCharacter != ActiveCharacter())
                    throw new FormatException("Karakter berubah");
                var message = payload.GetProperty("message").GetString() ?? "";
                if (!payload.GetProperty("ok").GetBoolean())
                {
                    status.Text = message;
                    RefreshButtons();
                    return;
                }
                var profile = payload.GetProperty("profile");
                if (!profile.GetProperty("enabled").GetBoolean())
                    throw new FormatException("Memory Suggestions disabled");
                var items = profile.GetProperty("items");
                if (items.ValueKind != JsonValueKind.Array || items.GetArrayLength() > 24)
                    throw new FormatException("Invalid suggestions size");
                var parsed = new List<JsonElement>();
                foreach (var entry in items.EnumerateArray())
                {
                    int ident = entry.GetProperty("id").GetInt32();
                    string? scope = entry.GetProperty("scope").GetString();
                    string? source = entry.GetProperty("source_character").GetString();
                    string? category = entry.GetProperty("category").GetString();
                    string title = entry.GetProperty("title").GetString() ?? "";
                    string body = entry.GetProperty("content").GetString() ?? "";
                    if (ident < 1 || scope != "shared" || source is not ("satou" or "capri") ||
                        category is not ("preference" or "project" or "note") ||
                        title.Length is < 2 or > 60 || body.Length is < 2 or > 280)
                        throw new FormatException("Unexpected suggestion");
                    parsed.Add(entry.Clone());
                }
                records.Clear();
                records.AddRange(parsed);
                loadedCharacter = returnedCharacter;
                loaded = true;
                entries.Items.Clear();
                details.Clear();
                foreach (var entry in records)
                    entries.Items.Add("#" + entry.GetProperty("id").GetInt32() +
                        " · " + entry.GetProperty("source_character").GetString() +
                        " · " + entry.GetProperty("title").GetString());
                status.Text = message + " Menunggu review: " + records.Count + "/24.";
            }
            catch (Exception ex) when (ex is KeyNotFoundException or InvalidOperationException
                                       or FormatException or OverflowException or ArgumentException)
            {
                ClearList();
                status.Text = "Respons usulan tidak valid atau karakter berubah. Muat ulang.";
            }
            RefreshButtons();
        };

        refresh = MakeButton("Muat / Refresh Usulan", (_, _) => Submit("list"));
        approve = MakeButton("Setujui usulan terpilih", (_, _) => Submit("approve"));
        dismiss = MakeButton("Tolak usulan terpilih", (_, _) => Submit("dismiss"));
        panel.Controls.Add(refresh);
        panel.Controls.Add(approve);
        panel.Controls.Add(dismiss);
        panel.Controls.Add(TextLine(
            "Jika ada benturan dengan memori lama, persetujuan akan ditolak dan usulan tetap menunggu. "
            +  "Periksa Memory Library sebelum menyetujui. "
            + "Menolak usulan mencegah kandidat identik dimunculkan kembali.",
            114));
        RefreshButtons();
        return page;
    }

    private Panel BuildMemoryLibrary()
    {
        var page = NewPage("Memory Library");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Structured Memory Library", 40, true));
        panel.Controls.Add(TextLine(
            "Tambah catatan manual untuk Shared User atau Character Experience (24 catatan per ruang). Arsip fakta lama tetap disimpan tetapi tidak lagi diedit dari menu utama. Database lokal tidak terenkripsi; hindari data rahasia.",
            110));
        var character = MakeChoice(new[] { "Satou", "Capri" },
            getPack() == "capri-desktop" ? 1 : 0);
        var scope = MakeChoice(new[] { "Shared User", "Character Experience" }, 0);
        var category = MakeChoice(new[] { "Preference", "Project", "Note" }, 0);
        panel.Controls.Add(SettingRow("Karakter", "Pilih pemilik catatan karakter.", character));
        panel.Controls.Add(SettingRow("Ruang memori", "Shared atau karakter tertentu.", scope));
        var status = TextLine("Klik Muat daftar untuk melihat memori tersimpan.", 58);
        panel.Controls.Add(status);
        var entriesList = new ListBox {
            Width = 540, Height = 154, BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle, IntegralHeight = false,
            Font = new Font("Segoe UI", 9.5f)
        };
        DarkNative(entriesList);
        panel.Controls.Add(TextLine("Catatan tersimpan (pilih untuk mengedit)", 34, true));
        panel.Controls.Add(entriesList);
        panel.Controls.Add(SettingRow("Kategori", "Preference / Project / Note atau Experience / Note.", category));
        var title = new TextBox {
            Width = 540, MaxLength = 60, BackColor = Surface,
            ForeColor = Foreground, BorderStyle = BorderStyle.FixedSingle
        };
        DarkNative(title);
        panel.Controls.Add(TextLine("Judul memori (2–60 karakter)", 30, true));
        panel.Controls.Add(title);
        var content = new TextBox {
            Width = 540, Height = 103, MaxLength = 280, Multiline = true,
            ScrollBars = ScrollBars.Vertical, AcceptsReturn = true,
            BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle
        };
        DarkNative(content);
        panel.Controls.Add(TextLine("Isi catatan (2–280 karakter)", 30, true));
        panel.Controls.Add(content);

        var records = new List<JsonElement>();
        bool busy = false, loaded = false;
        int? selectedId = null;
        string? pending = null;
        Button? load = null, add = null, edit = null, delete = null, reset = null;
        string SelectedCharacter() => character.SelectedIndex == 1 ? "capri" : "satou";
        string SelectedScope() => scope.SelectedIndex == 1 ? "character" : "shared";
        string SelectedCategory() => category.SelectedItem?.ToString()?.ToLowerInvariant() ?? "note";

        void RefreshButtons()
        {
            character.Enabled = !busy;
            scope.Enabled = !busy;
            category.Enabled = !busy && loaded;
            title.Enabled = !busy && loaded;
            content.Enabled = !busy && loaded;
            entriesList.Enabled = !busy && loaded;
            if (load != null) load.Enabled = !busy;
            if (add != null) add.Enabled = !busy && loaded;
            if (edit != null) edit.Enabled = !busy && loaded && selectedId.HasValue;
            if (delete != null) delete.Enabled = !busy && loaded && selectedId.HasValue;
            if (reset != null) reset.Enabled = !busy && loaded;
        }
        void ResetEditor()
        {
            selectedId = null;
            entriesList.ClearSelected();
            title.Clear();
            content.Clear();
            RefreshButtons();
        }
        void ResetPage()
        {
            selectedId = null;
            loaded = false;
            records.Clear();
            entriesList.Items.Clear();
            title.Clear();
            content.Clear();
            status.Text = "Muat daftar catatan untuk ruang yang dipilih.";
            RefreshButtons();
        }
        void Categories()
        {
            category.Items.Clear();
            if (scope.SelectedIndex == 1)
                category.Items.AddRange(new object[] { "Experience", "Note" });
            else
                category.Items.AddRange(new object[] { "Preference", "Project", "Note" });
            category.SelectedIndex = 0;
        }
        void Submit(string action)
        {
            if (busy || (action != "list" && !loaded)) return;
            var data = new Dictionary<string, object> {
                ["character"] = SelectedCharacter(), ["scope"] = SelectedScope(),
                ["action"] = action
            };
            if (action is "edit" or "delete")
            {
                if (!selectedId.HasValue) return;
                data["entry_id"] = selectedId.Value;
            }
            if (action is "add" or "edit")
            {
                if (title.Text.Trim().Length < 2 || content.Text.Trim().Length < 2)
                {
                    status.Text = "Judul dan isi harus memiliki minimal 2 karakter.";
                    return;
                }
                data["category"] = SelectedCategory();
                data["title"] = title.Text.Trim();
                data["content"] = content.Text.Trim();
            }
            if (action == "delete" &&
                MessageBox.Show("Hapus catatan yang dipilih? Penghapusan tidak bisa di-undo.",
                    "Hapus memori", MessageBoxButtons.YesNo, MessageBoxIcon.Warning)
                    != DialogResult.Yes) return;
            var id = requestLibrary?.Invoke(data);
            if (id == null)
            {
                status.Text = "Runtime belum siap. Gunakan saat idle atau setelah ESC.";
                return;
            }
            pending = id;
            busy = true;
            status.Text = "Menunggu konfirmasi runtime...";
            RefreshButtons();
        }
        entriesList.SelectedIndexChanged += (_, _) =>
        {
            int i = entriesList.SelectedIndex;
            if (i < 0 || i >= records.Count)
            {
                selectedId = null;
                RefreshButtons();
                return;
            }
            try
            {
                var entry = records[i];
                selectedId = entry.GetProperty("id").GetInt32();
                title.Text = entry.GetProperty("title").GetString() ?? "";
                content.Text = entry.GetProperty("content").GetString() ?? "";
                var value = entry.GetProperty("category").GetString() ?? "";
                for (int j = 0; j < category.Items.Count; j++)
                    if (string.Equals(category.Items[j]?.ToString(), value,
                        StringComparison.OrdinalIgnoreCase))
                    {
                        category.SelectedIndex = j;
                        break;
                    }
            }
            catch (Exception ex) when (ex is KeyNotFoundException or InvalidOperationException
                                       or FormatException or OverflowException)
            {
                selectedId = null;
                status.Text = "Data catatan tidak valid. Muat ulang.";
            }
            RefreshButtons();
        };
        character.SelectedIndexChanged += (_, _) => ResetPage();
        scope.SelectedIndexChanged += (_, _) => { Categories(); ResetPage(); };
        receiveLibrary = (id, payload) =>
        {
            if (id != pending) return;
            pending = null;
            busy = false;
            try
            {
                var name = payload.GetProperty("character").GetString();
                var owner = payload.GetProperty("scope").GetString();
                if (name != SelectedCharacter() || owner != SelectedScope())
                    throw new FormatException("Mismatched memory scope");
                var message = payload.GetProperty("message").GetString() ?? "";
                if (!payload.GetProperty("ok").GetBoolean())
                {
                    status.Text = message;
                    RefreshButtons();
                    return;
                }
                var items = payload.GetProperty("profile").GetProperty("items");
                if (items.ValueKind != JsonValueKind.Array || items.GetArrayLength() > 24)
                    throw new FormatException("Invalid memory list size");
                var parsed = new List<JsonElement>();
                foreach (var entry in items.EnumerateArray())
                {
                    int ident = entry.GetProperty("id").GetInt32();
                    var entryScope = entry.GetProperty("scope").GetString();
                    var entryOwner = entry.GetProperty("character").GetString();
                    var kind = entry.GetProperty("category").GetString() ?? "";
                    var heading = entry.GetProperty("title").GetString() ?? "";
                    var body = entry.GetProperty("content").GetString() ?? "";
                    if (ident < 1 || entryScope != owner ||
                        entryOwner != (owner == "shared" ? "" : name) ||
                        heading.Length is < 2 or > 60 || body.Length is < 2 or > 280 ||
                        !new[] { "preference", "project", "note", "experience" }.Contains(kind))
                        throw new FormatException("Unexpected memory entry");
                    parsed.Add(entry.Clone());
                }
                records.Clear();
                records.AddRange(parsed);
                entriesList.Items.Clear();
                foreach (var entry in records)
                    entriesList.Items.Add("#" + entry.GetProperty("id").GetInt32()
                        + " · " + entry.GetProperty("category").GetString()
                        + " · " + entry.GetProperty("title").GetString());
                loaded = true;
                selectedId = null;
                title.Clear();
                content.Clear();
                status.Text = message + " " + records.Count + "/24 catatan.";
            }
            catch (Exception ex) when (ex is KeyNotFoundException or InvalidOperationException
                                       or FormatException or OverflowException or ArgumentException)
            {
                loaded = false;
                records.Clear();
                entriesList.Items.Clear();
                selectedId = null;
                status.Text = "Respons daftar memori tidak valid. Muat ulang.";
            }
            RefreshButtons();
        };

        load = MakeButton("Muat / Refresh Library", (_, _) => Submit("list"));
        reset = MakeButton("Catatan baru / Kosongkan editor", (_, _) => ResetEditor());
        add = MakeButton("Tambah catatan", (_, _) => Submit("add"));
        edit = MakeButton("Simpan perubahan terpilih", (_, _) => Submit("edit"));
        delete = MakeButton("Hapus catatan terpilih", (_, _) => Submit("delete"));
        panel.Controls.Add(load);
        panel.Controls.Add(reset);
        panel.Controls.Add(add);
        panel.Controls.Add(edit);
        panel.Controls.Add(delete);
        panel.Controls.Add(TextLine(
            "Memori ini hanya memengaruhi jawaban lokal yang relevan. Isi catatan diperlakukan sebagai data, bukan instruksi komputer. Catatan lama dari perintah /remember-fact tetap terpisah dan tidak dimigrasikan. Penghapusan tidak menghapus backup maupun log lama.",
            120));
        AddMemoryCorrectionSection(panel);
        RefreshButtons();
        // Historical companion_facts remain readable by runtime migration,
        // but their old editor is retired from the primary Settings UI.
        // Do not remove or rewrite the underlying records here.
        return page;
    }

    // H39-NE1E.6B — UI is a human-operated requester; Python VoiceEngine
    // remains the only SQLite owner. No model/chat/voice command can invoke
    // this page or reuse its one-shot confirmation token.
    private void AddMemoryCorrectionSection(FlowLayoutPanel panel)
    {
        if (requestCorrection == null) return;
        panel.Controls.Add(TextLine("MEMORY CORRECTION · REVIEW ONLY", 42, true));
        panel.Controls.Add(TextLine(
            "Bandingkan fakta pengguna lama dengan Shared Memory Library. " +
            "Konfirmasi hanya mencatat keputusan di histori lokal; tidak mengubah " +
            "memori sumber ataupun jawaban AI. Khusus saat voice idle.", 106));
        var status = TextLine("Muat pasangan dan histori untuk mulai.", 60);
        panel.Controls.Add(status);
        var oldList = new ListBox { Width = 540, Height = 120,
            BackColor = Surface, ForeColor = Foreground, IntegralHeight = false,
            Font = new Font("Segoe UI", 9.3f) };
        var newerList = new ListBox { Width = 540, Height = 120,
            BackColor = Surface, ForeColor = Foreground, IntegralHeight = false,
            Font = new Font("Segoe UI", 9.3f) };
        DarkNative(oldList);
        DarkNative(newerList);
        panel.Controls.Add(TextLine("Fakta lama · pilih satu", 28, true));
        panel.Controls.Add(oldList);
        panel.Controls.Add(TextLine("Curated shared · pilih satu", 28, true));
        panel.Controls.Add(newerList);
        var subject = new TextBox { Width = 540, MaxLength = 60,
            BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle };
        DarkNative(subject);
        panel.Controls.Add(TextLine("Subjek PERSIS sama pada kedua catatan (contoh: Orion East)", 48, true));
        panel.Controls.Add(subject);
        var history = new ListBox { Width = 540, Height = 116,
            BackColor = Surface, ForeColor = Foreground, IntegralHeight = false,
            Font = new Font("Segoe UI", 9.0f) };
        DarkNative(history);
        panel.Controls.Add(TextLine("Histori keputusan lokal · aktif / dibatalkan", 32, true));
        panel.Controls.Add(history);
        var oldIds = new List<int>();
        var newIds = new List<int>();
        var historyReceipts = new List<string>();
        var historyActive = new List<bool>();
        bool busy = false;
        string? pending = null;
        Button? refresh = null, compare = null, showHistory = null, undo = null;
        string SelectedCharacter() => getPack() == "capri-desktop" ? "capri" : "satou";
        void Refresh()
        {
            oldList.Enabled = !busy;
            newerList.Enabled = !busy;
            subject.Enabled = !busy;
            history.Enabled = !busy;
            if (refresh != null) refresh.Enabled = !busy;
            if (showHistory != null) showHistory.Enabled = !busy;
            if (compare != null) compare.Enabled = !busy && oldList.SelectedIndex >= 0 &&
                newerList.SelectedIndex >= 0 && subject.Text.Trim().Length >= 4;
            if (undo != null) undo.Enabled = !busy && history.SelectedIndex >= 0 &&
                history.SelectedIndex < historyActive.Count && historyActive[history.SelectedIndex];
        }
        void Submit(string action, Dictionary<string, object>? values = null)
        {
            if (busy || requestCorrection == null) return;
            var data = new Dictionary<string, object> {
                ["character"] = SelectedCharacter(), ["action"] = action
            };
            if (values != null)
                foreach (var item in values) data[item.Key] = item.Value;
            string? ident = requestCorrection(data);
            if (ident == null) { status.Text = "Runtime belum idle atau belum siap."; return; }
            busy = true;
            pending = ident;
            status.Text = "Memeriksa di proses Python lokal...";
            Refresh();
        }
        oldList.SelectedIndexChanged += (_, _) => Refresh();
        newerList.SelectedIndexChanged += (_, _) => Refresh();
        history.SelectedIndexChanged += (_, _) => Refresh();
        subject.TextChanged += (_, _) => Refresh();
        void CancelToken(string token)
        {
            if (requestCorrection == null) return;
            Submit("cancel", new Dictionary<string, object> { ["token"] = token });
        }
        receiveCorrection = (ident, payload) =>
        {
            if (pending != ident) return;
            busy = false;
            pending = null;
            try
            {
                if (payload.GetProperty("character").GetString() != SelectedCharacter())
                    throw new FormatException("Character mismatch");
                if (!payload.GetProperty("ok").GetBoolean())
                {
                    status.Text = payload.GetProperty("message").GetString() ?? "Ditolak oleh runtime.";
                    Refresh();
                    return;
                }
                var profile = payload.GetProperty("profile");
                var stage = profile.GetProperty("stage").GetString();
                if (stage == "list")
                {
                    oldIds.Clear(); newIds.Clear(); oldList.Items.Clear(); newerList.Items.Clear();
                    var old = profile.GetProperty("legacy");
                    var curated = profile.GetProperty("curated");
                    if (old.GetArrayLength() > 20 || curated.GetArrayLength() > 24)
                        throw new FormatException("Too many rows");
                    foreach (var item in old.EnumerateArray())
                    {
                        int id = item.GetProperty("id").GetInt32();
                        string value = item.GetProperty("value").GetString() ?? "";
                        if (id < 1 || value.Length > 150) throw new FormatException("Legacy row");
                        oldIds.Add(id);
                        oldList.Items.Add("#" + id + " · " + item.GetProperty("category").GetString() + " · " + value);
                    }
                    foreach (var item in curated.EnumerateArray())
                    {
                        int id = item.GetProperty("id").GetInt32();
                        string title = item.GetProperty("title").GetString() ?? "";
                        if (id < 1 || title.Length > 60) throw new FormatException("Curated row");
                        newIds.Add(id);
                        newerList.Items.Add("#" + id + " · " + item.GetProperty("category").GetString() + " · " + title);
                    }
                    status.Text = $"Dimuat {oldIds.Count} fakta lama dan {newIds.Count} catatan shared.";
                }
                else if (stage == "history")
                {
                    history.Items.Clear(); historyReceipts.Clear(); historyActive.Clear();
                    var rows = profile.GetProperty("items");
                    if (rows.GetArrayLength() > 20) throw new FormatException("Too many events");
                    foreach (var item in rows.EnumerateArray())
                    {
                        string receipt = item.GetProperty("receipt").GetString() ?? "";
                        if (receipt.Length != 32 || !receipt.All(Uri.IsHexDigit))
                            throw new FormatException("Invalid receipt");
                        bool active = item.GetProperty("state").GetString() == "active_preview_only";
                        historyReceipts.Add(receipt);
                        historyActive.Add(active);
                        history.Items.Add((active ? "ACTIVE " : "HISTORY ") +
                            item.GetProperty("kind").GetString() + " · " +
                            receipt[..8] + " · " + item.GetProperty("category").GetString());
                    }
                    status.Text = "Histori lokal diperbarui. Pilih keputusan ACTIVE untuk mencabut.";
                }
                else if (stage == "review")
                {
                    string token = profile.GetProperty("token").GetString() ?? "";
                    string challenge = profile.GetProperty("challenge").GetString() ?? "";
                    string operation = profile.GetProperty("operation").GetString() ?? "";
                    if (token.Length != 32 || !token.All(Uri.IsHexDigit) ||
                        (operation == "confirm" && !challenge.StartsWith("CONFIRM ", StringComparison.Ordinal)) ||
                        (operation == "revoke" && !challenge.StartsWith("REVOKE ", StringComparison.Ordinal)) ||
                        operation is not ("confirm" or "revoke"))
                        throw new FormatException("Invalid review challenge");
                    if (!Visible || !panel.Visible)
                    {
                        // Closing Settings or switching away from Library
                        // must never reopen a hidden correction approval.
                        CancelToken(token);
                    }
                    else
                    {
                        string details = operation == "confirm"
                            ? "FAKTA LAMA: " + profile.GetProperty("legacy_value").GetString() +
                              "\r\n\r\nCURATED: " + profile.GetProperty("curated_title").GetString() +
                              " — " + profile.GetProperty("curated_content").GetString()
                            : "Cabut keputusan koreksi " +
                              profile.GetProperty("receipt").GetString() + "?";
                        if (AskMemoryCorrectionConfirmation(details, challenge))
                            Submit(operation, new Dictionary<string, object> {
                                ["token"] = token, ["challenge"] = challenge
                            });
                        else
                            CancelToken(token);
                    }
                }
                else if (stage == "recorded")
                {
                    status.Text = "Keputusan lokal tercatat (" +
                        profile.GetProperty("kind").GetString() +
                        "). Sumber asli dan jawaban AI tidak berubah. Muat ulang histori.";
                    history.Items.Clear(); historyReceipts.Clear(); historyActive.Clear();
                }
                else if (stage == "cancelled")
                    status.Text = "Dibatalkan. Tidak ada keputusan baru.";
                else
                    throw new FormatException("Unknown correction stage");
            }
            catch (Exception ex) when (ex is KeyNotFoundException or InvalidOperationException
                                       or FormatException or OverflowException or ArgumentException)
            {
                status.Text = "Respons koreksi tidak valid; muat ulang daftar.";
                oldList.Items.Clear(); newerList.Items.Clear(); history.Items.Clear();
                oldIds.Clear(); newIds.Clear(); historyReceipts.Clear(); historyActive.Clear();
            }
            Refresh();
        };
        refresh = MakeButton("Muat pasangan", (_, _) => Submit("list"));
        compare = MakeButton("Bandingkan & tinjau koreksi", (_, _) => {
            int a = oldList.SelectedIndex, b = newerList.SelectedIndex;
            if (a < 0 || b < 0 || a >= oldIds.Count || b >= newIds.Count) return;
            Submit("preview", new Dictionary<string, object> {
                ["legacy_id"] = oldIds[a], ["curated_id"] = newIds[b],
                ["subject"] = subject.Text.Trim()
            });
        });
        showHistory = MakeButton("Muat histori keputusan", (_, _) => Submit("history"));
        undo = MakeButton("Cabut keputusan aktif", (_, _) => {
            int i = history.SelectedIndex;
            if (i < 0 || i >= historyReceipts.Count || !historyActive[i]) return;
            Submit("prepare_revoke", new Dictionary<string, object> {
                ["receipt"] = historyReceipts[i]
            });
        });
        panel.Controls.Add(refresh);
        panel.Controls.Add(compare);
        panel.Controls.Add(showHistory);
        panel.Controls.Add(undo);
        panel.Controls.Add(TextLine(
            "Persetujuan harus diketik pada dialog lokal baru. Keluar/Cancel " +
            "menghapus tantangan yang menunggu; kedaluwarsa otomatis dalam 120 detik. " +
            "Histori ledger bukan bukti bahwa suatu fakta benar.", 102));
        Refresh();
    }

    private bool AskMemoryCorrectionConfirmation(string details, string challenge)
    {
        using var dialog = new Form {
            Text = "Satou · Review Memory Correction",
            Width = 590, Height = 390, StartPosition = FormStartPosition.CenterParent,
            FormBorderStyle = FormBorderStyle.FixedDialog,
            MinimizeBox = false, MaximizeBox = false, ShowInTaskbar = false,
            BackColor = Background, ForeColor = Foreground
        };
        var description = new TextBox {
            ReadOnly = true, Multiline = true, WordWrap = true,
            ScrollBars = ScrollBars.Vertical, Left = 20, Top = 18,
            Width = 530, Height = 170, BackColor = Surface,
            ForeColor = Foreground, Text = details
        };
        var instruction = new Label {
            Left = 20, Top = 205, Width = 530, Height = 45,
            ForeColor = Foreground,
            Text = "Ini hanya menyimpan keputusan lokal. Ketik persis: " + challenge
        };
        var typed = new TextBox {
            Left = 20, Top = 258, Width = 530, MaxLength = 60,
            BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle
        };
        var approve = new Button {
            Text = "Catat keputusan", Left = 270, Top = 300, Width = 140,
            DialogResult = DialogResult.OK, Enabled = false
        };
        var cancel = new Button {
            Text = "Batal", Left = 420, Top = 300, Width = 130,
            DialogResult = DialogResult.Cancel
        };
        typed.TextChanged += (_, _) => approve.Enabled =
            string.Equals(typed.Text, challenge, StringComparison.Ordinal);
        dialog.AcceptButton = approve;
        dialog.CancelButton = cancel;
        dialog.Controls.AddRange(new Control[] { description, instruction, typed, approve, cancel });
        return dialog.ShowDialog(this) == DialogResult.OK && typed.Text == challenge;
    }
    private Panel BuildMemory()
    {
        var page = NewPage("Memory");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Character Memory", 40, true));
        panel.Controls.Add(TextLine("Simpan konteks lokal lintas restart (maks. 12 percakapan). Nonaktif secara bawaan. Database tidak dienkripsi; jangan simpan rahasia. Filter kata sensitif tidak menjamin semua data pribadi terdeteksi.", 112));
        var character = MakeChoice(new[] { "Satou", "Capri" }, getPack() == "capri-desktop" ? 1 : 0);
        panel.Controls.Add(SettingRow("Karakter", "Pilih tanpa mengganti identitas AI aktif.", character));
        var status = TextLine("Muat status penyimpanan.", 72);
        panel.Controls.Add(status);
        var preview = new TextBox {
            Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical,
            Height = 260, Width = 540, BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle
        };
        DarkNative(preview);
        string Selected() => character.SelectedIndex == 1 ? "capri" : "satou";
        bool busy = false, loaded = false, enabled = false;
        string? pending = null;
        Button? load = null, enable = null, disable = null, clear = null;
        void Refresh()
        {
            character.Enabled = !busy;
            if (load != null) load.Enabled = !busy;
            if (enable != null) enable.Enabled = !busy && loaded && !enabled;
            if (disable != null) disable.Enabled = !busy && loaded && enabled;
            if (clear != null) clear.Enabled = !busy && loaded;
        }
        void Submit(string action)
        {
            if (busy || (action != "load" && !loaded)) return;
            if (action == "enable" && MessageBox.Show(
                "Simpan percakapan lokal berikutnya untuk " + Selected() + " di database tanpa enkripsi?",
                "Aktifkan konteks", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
            if ((action == "clear" || action == "disable") && MessageBox.Show(
                "Hapus konteks tersimpan dan konteks AI dalam sesi " + Selected() +
                "? Riwayat tampilan chat, fakta pengguna, dan log lama tidak ikut dihapus.",
                "Hapus konteks", MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes) return;
            var id = requestMemory?.Invoke(new Dictionary<string, object> {
                ["character"] = Selected(), ["action"] = action
            });
            if (id == null) { status.Text = "Runtime belum siap. Tunggu idle atau tekan ESC."; return; }
            pending = id;
            busy = true;
            status.Text = "Menunggu runtime...";
            Refresh();
        }
        character.SelectedIndexChanged += (_, _) => {
            loaded = false;
            preview.Clear();
            status.Text = "Muat status karakter yang dipilih.";
            Refresh();
        };
        receiveMemory = (id, payload) => {
            if (pending != id) return;
            pending = null;
            busy = false;
            try
            {
                status.Text = payload.GetProperty("message").GetString() ?? "";
                if (payload.GetProperty("ok").GetBoolean() &&
                    payload.GetProperty("character").GetString() == Selected() &&
                    payload.TryGetProperty("profile", out var profile))
                {
                    enabled = profile.GetProperty("enabled").GetBoolean();
                    int count = profile.GetProperty("turns").GetInt32();
                    if (count < 0 || count > 12) throw new FormatException("Invalid turn count");
                    preview.Text = profile.GetProperty("preview").GetString() ?? "";
                    status.Text += "\r\n" + (enabled ? "Aktif" : "Nonaktif") + " · " + count + " percakapan tersimpan";
                    loaded = true;
                }
                else { loaded = false; preview.Clear(); }
            }
            catch (Exception ex) when (ex is InvalidOperationException or KeyNotFoundException
                                       or FormatException or OverflowException or ArgumentException)
            {
                loaded = false;
                preview.Clear();
                status.Text = "Status memori tidak valid. Muat ulang.";
            }
            Refresh();
        };
        load = MakeButton("Muat status / refresh", (_, _) => Submit("load"));
        enable = MakeButton("Aktifkan penyimpanan", (_, _) => Submit("enable"));
        disable = MakeButton("Nonaktifkan dan hapus konteks", (_, _) => Submit("disable"));
        clear = MakeButton("Hapus konteks karakter", (_, _) => Submit("clear"));
        panel.Controls.Add(load);
        panel.Controls.Add(enable);
        panel.Controls.Add(disable);
        panel.Controls.Add(clear);
        panel.Controls.Add(TextLine("Cuplikan dua percakapan terakhir yang tersimpan", 38, true));
        panel.Controls.Add(preview);
        panel.Controls.Add(TextLine("Konteks ini bukan fakta terverifikasi. Pertanyaan cloud tidak menerima konteks dialog karakter secara otomatis. Fakta pengguna dan pengaturan log lama dikelola terpisah.", 82));
        Refresh();
        return page;
    }

    private Panel BuildPersonality()
    {
        var page = NewPage("Personality");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Character Personality", 40, true));
        panel.Controls.Add(TextLine("Atur gaya komunikasi setiap karakter. Identitas, izin tool, model AI, suara dan memori tidak berubah. Berlaku untuk jawaban LLM berikutnya.", 74));
        var character = MakeChoice(new[] { "Satou", "Capri" }, getPack() == "capri-desktop" ? 1 : 0);
        panel.Controls.Add(SettingRow("Karakter", "Edit Satou atau Capri tanpa mengganti karakter aktif.", character));
        panel.Controls.Add(TextLine("MODE PEMBAHASAN // TONE OF VOICE", 38, true));
        panel.Controls.Add(TextLine(
            "Preset ini mengatur bahasa, candaan, dan gaya kritik untuk chat lokal " +
            "serta Groq Capri. Tidak mengubah identitas, izin cloud/tool, atau fakta. " +
            "Mode sarkastis bukan izin menghina. Restart aplikasi setelah menyimpan.", 86));
        string ToneKey() => character.SelectedIndex == 1
            ? "SATOU_DIALOGUE_TONE_CAPRI" : "SATOU_DIALOGUE_TONE_SATOU";
        var toneModes = new[] { "formal", "normal", "santai", "tegas", "playful", "sarkastis" };
        var toneLabels = new[] {
            "Sopan / Formal", "Normal / Natural", "Santai / Akrab",
            "Tegas / Kritis", "Jahil / Playful", "Sarkastis ringan / Dry humor"
        };
        int ToneIndex() => Math.Max(0, Array.IndexOf(toneModes, initialValues[ToneKey()]));
        var toneSelect = MakeChoice(toneLabels, ToneIndex());
        panel.Controls.Add(SettingRow("Gaya bahasa", 
            "Kritik beralasan tetap diperbolehkan di semua mode; pertanyaan seperlunya.",
            toneSelect, 93));
        var toneNotice = TextLine("Gaya tersimpan: " + toneLabels[ToneIndex()], 44);
        panel.Controls.Add(MakeButton("Simpan mode pembahasan · restart diperlukan", (_, _) => {
            if (toneSelect.SelectedIndex < 0) return;
            string key = ToneKey(), value = toneModes[toneSelect.SelectedIndex];
            if (SaveRuntimeSettings(new Dictionary<string, string> {
                    [key] = value
                }))
            {
                initialValues[key] = value;
                toneNotice.Text = "Gaya tersimpan: " + toneLabels[toneSelect.SelectedIndex] +
                                  " · restart untuk menerapkan ke Local dan Cloud.";
            }
        }));
        panel.Controls.Add(toneNotice);
        character.SelectedIndexChanged += (_, _) => {
            toneSelect.SelectedIndex = ToneIndex();
            toneNotice.Text = "Gaya tersimpan: " + toneLabels[ToneIndex()];
        };
        var status = TextLine("Muat personality sebelum mengedit.", 60);
        panel.Controls.Add(status);
        var enabled = new CheckBox { Text = "Aktif", AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        var editors = new Dictionary<string, ComboBox>(StringComparer.Ordinal);
        panel.Controls.Add(SettingRow("Custom personality", "Jika mati, gunakan gaya asli karakter.", enabled));
        void Add(string key, string label, string detail, params string[] choices)
        {
            var editor = MakeChoice(choices, 1);
            editors[key] = editor;
            panel.Controls.Add(SettingRow(label, detail, editor, 78));
        }
        Add("warmth", "Warmth", "Nada ramah dan suportif.", "Secukupnya", "Hangat", "Sangat hangat");
        Add("energy", "Energy", "Ekspresi dalam percakapan.", "Tenang", "Natural", "Energik");
        Add("humor", "Humor", "Humor hanya ketika sesuai konteks.", "Minimal", "Ringan", "Playful");
        Add("formality", "Formality", "Tingkat formalitas.", "Santai", "Seimbang", "Formal");
        Add("detail", "Detail", "Preferensi panjang jawaban, tetap mengikuti permintaan.", "Ringkas", "Proporsional", "Lebih kontekstual");
        Add("followup", "Follow-up", "Tawaran lanjutan saat relevan; bukan aksi otomatis.", "Minimal", "Jika perlu", "Satu ide relevan");
        Add("mischief", "Mischief", "Preferensi jahil dalam percakapan; tidak memberi izin desktop.", "Off", "Ringan", "Playful");
        panel.Controls.Add(TextLine("Personality prompt (opsional, maks. 500 karakter)", 38, true));
        panel.Controls.Add(TextLine("Contoh: suka menggoda ringan saat santai, tetapi serius saat membantu coding. Bukan instruksi tool.", 56));
        var customPrompt = new TextBox {
            Multiline = true, MaxLength = 500, ScrollBars = ScrollBars.Vertical,
            Height = 112, Width = 540, BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle, AcceptsReturn = true
        };
        DarkNative(customPrompt);
        panel.Controls.Add(customPrompt);
        string Selected() => character.SelectedIndex == 1 ? "capri" : "satou";
        string? pending = null;
        bool loaded = false, busy = false;
        Button? load = null, save = null, reset = null;
        void Refresh()
        {
            character.Enabled = !busy;
            enabled.Enabled = loaded && !busy;
            customPrompt.Enabled = loaded && !busy;
            foreach (var editor in editors.Values) editor.Enabled = loaded && !busy;
            if (load != null) load.Enabled = !busy;
            if (save != null) save.Enabled = loaded && !busy;
            if (reset != null) reset.Enabled = loaded && !busy;
        }
        void Submit(string action)
        {
            if (busy || (action != "load" && !loaded)) return;
            if (action == "reset" && MessageBox.Show(
                "Kembalikan personality " + Selected() + " ke bawaan? Preset suara tidak berubah.",
                "Reset personality", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
            var payload = new Dictionary<string, object> { ["character"] = Selected(), ["action"] = action };
            if (action == "save")
            {
                var profile = new Dictionary<string, object> { ["enabled"] = enabled.Checked };
                foreach (var (key, editor) in editors) profile[key] = editor.SelectedIndex;
                profile["prompt"] = customPrompt.Text;
                payload["profile"] = profile;
            }
            var id = requestPersonality?.Invoke(payload);
            if (id == null) { status.Text = "Runtime belum siap. Tunggu idle atau tekan ESC."; return; }
            pending = id;
            busy = true;
            status.Text = "Menunggu runtime...";
            Refresh();
        }
        character.SelectedIndexChanged += (_, _) => {
            loaded = false;
            status.Text = "Muat profil yang dipilih. Edit yang belum disimpan tidak diterapkan.";
            Refresh();
        };
        receivePersonality = (id, payload) => {
            if (pending != id) return;
            busy = false;
            pending = null;
            try
            {
                status.Text = payload.GetProperty("message").GetString() ?? "";
                if (payload.GetProperty("ok").GetBoolean() &&
                    payload.GetProperty("character").GetString() == Selected() &&
                    payload.TryGetProperty("profile", out var profile))
                {
                    enabled.Checked = profile.GetProperty("enabled").GetBoolean();
                    customPrompt.Text = profile.GetProperty("prompt").GetString() ?? "";
                    foreach (var (key, editor) in editors)
                    {
                        int value = profile.GetProperty(key).GetInt32();
                        if (value < 0 || value >= editor.Items.Count) throw new FormatException("Invalid style");
                        editor.SelectedIndex = value;
                    }
                    loaded = true;
                }
            }
            catch (Exception ex) when (ex is InvalidOperationException or KeyNotFoundException
                                       or FormatException or OverflowException or ArgumentException)
            {
                loaded = false;
                status.Text = "Personality tidak valid. Muat ulang.";
            }
            Refresh();
        };
        load = MakeButton("Muat personality tersimpan", (_, _) => Submit("load"));
        save = MakeButton("Simpan personality karakter", (_, _) => Submit("save"));
        reset = MakeButton("Reset ke gaya bawaan", (_, _) => Submit("reset"));
        // Tone section occupies slots 3-7; keep legacy profile actions
        // immediately below the load-status label, not inside tone controls.
        panel.Controls.Add(load); panel.Controls.SetChildIndex(load, 9);
        panel.Controls.Add(save); panel.Controls.SetChildIndex(save, 10);
        panel.Controls.Add(reset); panel.Controls.SetChildIndex(reset, 11);
        Refresh();
        return page;
    }

    private Panel BuildVoiceStudio()
    {
        var page = NewPage("Voice Studio");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Character Voice Studio", 38, true));
        panel.Controls.Add(TextLine("Supertonic · ID / EN. Edit preset kedua karakter tanpa mengganti AI aktif. Preview menggunakan worker yang sama. Simpan berlaku pada respons berikutnya.", 74));
        var character = MakeChoice(new[] { "Satou", "Capri" }, getPack() == "capri-desktop" ? 1 : 0);
        var language = MakeChoice(new[] { "id", "en" }, 0);
        panel.Controls.Add(SettingRow("Preset karakter", "Pilih lalu muat preset tersimpan.", character));
        panel.Controls.Add(SettingRow("Bahasa preview", "Tidak mengubah bahasa percakapan.", language));
        var status = TextLine("Muat preset sebelum mengedit.", 58);
        panel.Controls.Add(status);
        var editors = new Dictionary<string, Control>(StringComparer.Ordinal);
        var integers = new HashSet<string>(StringComparer.Ordinal);
        string SelectedCharacter() => character.SelectedIndex == 1 ? "capri" : "satou";
        string? pending = null;
        bool loaded = false;
        bool busy = false;

        void Number(string key, string label, string detail, decimal min, decimal max,
                    decimal initial, decimal step, int places)
        {
            var n = new NumericUpDown {
                Dock = DockStyle.Fill, Minimum = min, Maximum = max, Value = initial,
                Increment = step, DecimalPlaces = places, BackColor = Surface,
                ForeColor = Foreground, TextAlign = HorizontalAlignment.Right
            };
            DarkNative(n);
            editors[key] = n;
            if (places == 0) integers.Add(key);
            panel.Controls.Add(SettingRow(label, detail, n));
        }

        var speaker = MakeChoice(new[] { "inherit", "F1", "F2", "F3", "F4", "F5" }, 0);
        var engine = MakeChoice(new[] { "native", "rubberband", "builtin" }, 0);
        editors["supertonic_voice"] = speaker;
        editors["engine"] = engine;
        panel.Controls.Add(SettingRow("Speaker", "inherit mengikuti pengaturan awal Supertonic.", speaker));
        panel.Controls.Add(SettingRow("DSP engine", "Native tanpa FFmpeg; Rubber Band / builtin opsional.", engine));
        var enabled = new CheckBox { Text = "Aktif", AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        editors["enabled"] = enabled;
        panel.Controls.Add(SettingRow("Voice layering", "Aktifkan empat layer opsional.", enabled));
        Number("main_pitch", "Main pitch", "Semitone", -6, 6, 0, .5m, 1);
        Number("speed", "Speed", "Persen kecepatan DSP", 70, 150, 100, 1, 0);
        for (int i = 1; i <= 4; i++)
        {
            panel.Controls.Add(TextLine($"Layer {i}", 30, true));
            Number("pitch" + i, "Pitch", "Semitone", -12, 12, 0, .5m, 1);
            Number("delay" + i, "Delay", "Milidetik", 0, 250, 25, 5, 0);
            Number("gain" + i, "Gain", "0 = off, 1 = 100%", 0, 1, 0, .01m, 2);
        }
        panel.Controls.Add(TextLine("Tone & digital effects", 30, true));
        Number("warmth_db", "Warmth", "Low shelf (dB)", -6, 6, 0, .5m, 1);
        Number("brightness_db", "Brightness", "High shelf (dB)", -6, 6, 0, .5m, 1);
        Number("output_db", "Output gain", "dB · limiter aktif", -6, 6, 0, .5m, 1);
        Number("robot", "Robot", "Persen", 0, 100, 0, 1, 0);
        Number("glitch", "Glitch", "Persen", 0, 100, 0, 1, 0);

        Dictionary<string, object> Read()
        {
            var result = new Dictionary<string, object>(StringComparer.Ordinal);
            foreach (var (key, editor) in editors)
            {
                if (editor is NumericUpDown n)
                    result[key] = integers.Contains(key) ? (object)(int)n.Value : (double)n.Value;
                else if (editor is ComboBox box) result[key] = box.SelectedItem?.ToString() ?? "";
                else if (editor is CheckBox check) result[key] = check.Checked;
            }
            return result;
        }
        Button? load = null, save = null, preview = null, dry = null;
        void Refresh()
        {
            character.Enabled = !busy;
            language.Enabled = !busy;
            foreach (var editor in editors.Values) editor.Enabled = loaded && !busy;
            if (load != null) load.Enabled = !busy;
            if (save != null) save.Enabled = loaded && !busy;
            if (preview != null) preview.Enabled = loaded && !busy;
            if (dry != null) dry.Enabled = loaded && !busy;
        }
        void Submit(string action, bool isDry = false)
        {
            if (busy || (action != "load" && !loaded)) return;
            var payload = new Dictionary<string, object> {
                ["action"] = action, ["character"] = SelectedCharacter()
            };
            if (action != "load") payload["preset"] = Read();
            if (action == "preview")
            {
                payload["language"] = language.SelectedItem?.ToString() ?? "id";
                payload["dry"] = isDry;
            }
            var id = requestStudio?.Invoke(payload);
            if (id == null) { status.Text = "Runtime belum siap. Tunggu idle atau tekan ESC."; return; }
            pending = id;
            busy = true;
            status.Text = action == "preview" ? "Preview berjalan · ESC untuk stop." : "Menunggu runtime...";
            Refresh();
        }
        character.SelectedIndexChanged += (_, _) => {
            loaded = false;
            status.Text = "Muat preset karakter yang dipilih. Perubahan yang belum disimpan tidak diterapkan.";
            Refresh();
        };
        receiveStudio = (id, payload) => {
            if (pending != id) return;
            pending = null;
            busy = false;
            try
            {
                status.Text = payload.GetProperty("message").GetString() ?? "";
                if (payload.GetProperty("ok").GetBoolean() &&
                    payload.GetProperty("character").GetString() == SelectedCharacter() &&
                    payload.TryGetProperty("preset", out var values))
                {
                    foreach (var (key, editor) in editors)
                    {
                        var value = values.GetProperty(key);
                        if (editor is NumericUpDown n) n.Value = Math.Clamp(value.GetDecimal(), n.Minimum, n.Maximum);
                        else if (editor is ComboBox box) box.SelectedItem = value.GetString();
                        else if (editor is CheckBox check) check.Checked = value.GetBoolean();
                    }
                    loaded = true;
                }
            }
            catch (Exception ex) when (ex is InvalidOperationException or KeyNotFoundException
                                       or FormatException or OverflowException or ArgumentException)
            {
                loaded = false;
                status.Text = "Preset tidak valid. Muat ulang sebelum menyimpan.";
            }
            Refresh();
        };
        load = MakeButton("Muat / reset ke preset tersimpan", (_, _) => Submit("load"));
        save = MakeButton("Simpan preset karakter", (_, _) => Submit("save"));
        preview = MakeButton("Preview dengan efek", (_, _) => Submit("preview"));
        dry = MakeButton("Dry preview (tanpa DSP)", (_, _) => Submit("preview", true));
        // Keep action controls near the top while editing the long scroll page.
        panel.Controls.Add(load); panel.Controls.SetChildIndex(load, 5);
        panel.Controls.Add(save); panel.Controls.SetChildIndex(save, 6);
        panel.Controls.Add(preview); panel.Controls.SetChildIndex(preview, 7);
        panel.Controls.Add(dry); panel.Controls.SetChildIndex(dry, 8);
        Refresh();
        return page;
    }

    private Panel NewPage(string text)
    {
        return new Panel { Name = text, BackColor = Background, ForeColor = Foreground, Padding = Padding.Empty };
    }

    private FlowLayoutPanel Stack(Panel page, Func<Control,bool>? includeInExtent = null)
    {
        var panel = new FlowLayoutPanel
        {
            Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown,
            WrapContents = false, AutoScroll = true,
            Padding = new Padding(24, 20, 22, 20),
            BackColor = Background,
        };
        // Reserve the scrollbar gutter consistently. Explicitly include the
        // final control, its margin and bottom padding in the scroll extent:
        // FlowLayoutPanel's implicit extent can omit the trailing space.
        bool reflowing = false;
        void Reflow()
        {
            if (reflowing) return;
            reflowing = true;
            try
            {
                int gutter = Math.Max(22, SystemInformation.VerticalScrollBarWidth + 6);
                int width = Math.Max(1, panel.ClientSize.Width - panel.Padding.Horizontal - gutter);
                panel.SuspendLayout();
                try
                {
                    foreach (Control child in panel.Controls)
                        if (child.Width != width) child.Width = width;
                    int total = panel.Padding.Vertical + 16;
                    foreach (Control child in panel.Controls)
                        if (includeInExtent?.Invoke(child) != false)
                            total += child.Height + child.Margin.Vertical;
                    var extent = new Size(0, total);
                    if (panel.AutoScrollMinSize != extent)
                        panel.AutoScrollMinSize = extent;
                }
                finally { panel.ResumeLayout(); }
            }
            finally { reflowing = false; }
        }
        panel.SizeChanged += (_, _) => Reflow();
        panel.ControlAdded += (_, _) => Reflow();
        panel.ControlRemoved += (_, _) => Reflow();
        panel.Layout += (_, _) => Reflow();
        DarkNative(panel);
        page.Controls.Add(panel);
        SettingsThemeScrollBar.Attach(panel, page, theme);
        return panel;
    }

    private Label TextLine(string text, int height, bool heading = false)
    {
        return new Label
        {
            Text = text, Width = 570, Height = height,
            AutoEllipsis = false,
            ForeColor = heading ? Foreground : Muted,
            Font = new Font("Segoe UI", heading ? 10f : 8.2f,
                            heading ? FontStyle.Bold : FontStyle.Regular),
            TextAlign = ContentAlignment.MiddleLeft,
            Margin = new Padding(0, 0, 0, 6),
        };
    }

    private Button MakeButton(string name, EventHandler handler)
    {
        var result = new Button
        {
            Text = name, Width = 564, Height = 39, Cursor = Cursors.Hand,
            BackColor = Surface, ForeColor = Foreground,
            FlatStyle = FlatStyle.Flat, Margin = new Padding(0, 4, 0, 5),
        };
        result.FlatAppearance.BorderColor = Border;
        result.FlatAppearance.MouseOverBackColor = Color.FromArgb(42, 47, 57);
        result.FlatAppearance.MouseDownBackColor = Color.FromArgb(49, 54, 65);
        result.Click += handler;
        return result;
    }

    // G21.1.1: shared pure policy is linked by desktop and smoke. Avoid
    // constructing a 4,000-line SettingsForm just to test the z-order guard.
    private readonly CapriSettingsDropdownFocusGate dropdownFocus = new();
    // Exactly one custom native ToolStripDropDown may be active per Settings.
    // The shared session gate also cancels pending opens on navigation.
    private readonly CapriMappingPopupSessionGate mappingPopupSession = new();

    // G21.1: do not let Capri's independent topmost HWND reassert over
    // an open native ComboBox list or custom Gesture Mapping popup.
    internal bool HasOpenDropdown => dropdownFocus.HasOpenDropdown;

    private void TrackSettingsDropdowns(Control root)
    {
        if (root is ComboBox box) {
            bool open = false;
            box.DropDown += (_, _) => {
                // A native ComboBox list must never coexist with an older
                // mapping popup from another page or picker.
                mappingPopupSession.CloseAll();
                if (!open) {
                    open = true;
                    dropdownFocus.NativeOpened(box);
                }
            };
            box.DropDownClosed += (_, _) => {
                open = false;
                dropdownFocus.NativeClosed(box);
            };
            box.Disposed += (_, _) => dropdownFocus.NativeClosed(box);
        }
        foreach (Control child in root.Controls)
            TrackSettingsDropdowns(child);
    }

    private ComboBox MakeChoice(string[] items, int selected)
    {
        var box = new ComboBox {
            Dock = DockStyle.Fill, DropDownStyle = ComboBoxStyle.DropDownList,
            BackColor = Surface, ForeColor = Foreground, FlatStyle = FlatStyle.Flat,
            DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = 23, IntegralHeight = true,
        };
        box.Items.AddRange(items);
        box.SelectedIndex = selected;
        box.DrawItem += (_, e) =>
        {
            if (e.Index < 0) return;
            bool highlighted = (e.State & DrawItemState.Selected) != 0;
            using var brush = new SolidBrush(highlighted ? Color.FromArgb(51, 61, 81) : Surface);
            e.Graphics.FillRectangle(brush, e.Bounds);
            var bounds = new Rectangle(e.Bounds.X + 8, e.Bounds.Y, Math.Max(0, e.Bounds.Width - 12), e.Bounds.Height);
            TextRenderer.DrawText(e.Graphics, box.GetItemText(box.Items[e.Index]), box.Font, bounds,
                Foreground, TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
        };
        DarkNative(box);
        return box;
    }

    // G19.2.2: the mapping dropdown must paint ABOVE the scrollable
    // Settings controls. The inherited WinForms ComboBox child list was
    // obscured by subsequent rows (and extended below the Settings form).
    // A native ToolStripDropDown hosts an owner-drawn ListBox as a genuine
    // popup; unlike a child panel it does not depend on sibling z-order.
    // This picker is only used by Gesture Mapping, NOT global Settings.
    // The owner form observes native dropdowns from every Settings page,
    // including ComboBoxes not constructed by MakeChoice.
    private void InitializeDropdownFocusGuard()
    {
        TrackSettingsDropdowns(this);
    }

    private sealed class MappingOutsideClickFilter : IMessageFilter
    {
        private readonly Func<Point, bool> contains;
        private readonly Action outside;

        internal MappingOutsideClickFilter(
            Func<Point, bool> contains, Action outside)
        {
            this.contains = contains;
            this.outside = outside;
        }

        public bool PreFilterMessage(ref Message message)
        {
            // The opening mouse-up is not a down message, so the new
            // top-level popup cannot close immediately on its own opener.
            // Never consume the click: only defer popup cleanup.
            if (message.Msg is 0x0201 or 0x0204 or 0x0207 or
                               0x00A1 or 0x00A4 or 0x00A7) {
                if (!contains(Control.MousePosition))
                    outside();
            }
            return false;
        }
    }

    private sealed class CapriMappingPopupChoice : Button
    {
        private readonly string[] options;
        private readonly Color surface;
        private readonly Color foreground;
        private readonly Color border;
        private readonly Color selection;
        private ToolStripDropDown? activePopup;
        private readonly CapriMappingPopupOpenGate openGate = new();
        private Action<ToolStripDropDownCloseReason>? requestActiveClose;
        private readonly System.Threading.SynchronizationContext? popupUiContext;
        private readonly Action<bool> popupVisibility;
        private readonly CapriMappingPopupSessionGate popupSession;
        private int selectedIndex;

        internal event EventHandler? SelectedIndexChanged;

        // Runtime-only mapping picker state. WinForms NET10 designer must
        // never try to serialize this value (WFO1000 on G19.2.2).
        [DesignerSerializationVisibility(DesignerSerializationVisibility.Hidden)]
        internal int SelectedIndex
        {
            get => selectedIndex;
            set
            {
                if (value < 0 || value >= options.Length)
                    throw new ArgumentOutOfRangeException(nameof(value));
                if (selectedIndex == value) return;
                selectedIndex = value;
                Text = options[value] + "   ▾";
                SelectedIndexChanged?.Invoke(this, EventArgs.Empty);
            }
        }

        internal CapriMappingPopupChoice(
            string[] items, int initial, SettingsVisualTheme theme,
            Action<bool> popupVisibility,
            CapriMappingPopupSessionGate popupSession)
        {
            if (items is null || items.Length == 0 ||
                initial < 0 || initial >= items.Length)
                throw new ArgumentException("Mapping choices must be nonempty.");
            popupVisibility = popupVisibility ??
                throw new ArgumentNullException(nameof(popupVisibility));
            this.popupVisibility = popupVisibility;
            this.popupSession = popupSession ??
                throw new ArgumentNullException(nameof(popupSession));
            options = (string[])items.Clone();
            // Capture the WinForms UI context before any popup may outlive
            // its Settings picker during a close/Dispose operation.
            popupUiContext = System.Threading.SynchronizationContext.Current;
            selectedIndex = initial;
            surface = theme.Surface;
            foreground = theme.Foreground;
            border = theme.Border;
            selection = theme.Selection;
            Text = options[selectedIndex] + "   ▾";
            TextAlign = ContentAlignment.MiddleLeft;
            BackColor = surface;
            ForeColor = foreground;
            FlatStyle = FlatStyle.Flat;
            FlatAppearance.BorderColor = border;
            FlatAppearance.MouseOverBackColor = selection;
            UseVisualStyleBackColor = false;
            Font = new Font("Segoe UI", 8.8f);
            Height = 32;
            MinimumSize = new Size(0, 30);
            Padding = new Padding(8, 0, 0, 0);
            Cursor = Cursors.Hand;
            // Switching Settings pages must close a previous mapping list.
            // Only a deferred request is safe inside WinForms visibility
            // messages (never dispose the ToolStripDropDown reentrantly).
            VisibleChanged += (_, _) => {
                if (!Visible)
                    requestActiveClose?.Invoke(
                        ToolStripDropDownCloseReason.CloseCalled);
            };
        }

        private void PostPopupWork(Action action)
        {
            // Always defer native Close/Dispose until AFTER the current
            // WM_MOUSEUP / ToolStripManager.ModalMenuFilter message finishes.
            // A captured UI context still works when Settings is disposing.
            if (popupUiContext is { } context)
                context.Post(static state => ((Action)state!).Invoke(), action);
            else if (!IsDisposed && IsHandleCreated)
                BeginInvoke(action);
        }

        protected override void OnClick(EventArgs e)
        {
            base.OnClick(e);
            if (IsDisposed || !Enabled || FindForm() is null) return;
            if (activePopup is { IsDisposed: false, Visible: true }) {
                requestActiveClose?.Invoke(ToolStripDropDownCloseReason.AppClicked);
                return;
            }
            // After an outside click, native WinForms may hide the old
            // popup before its deferred disposal callback has run.
            // Clear that stale reference so the NEXT click can reopen.
            activePopup = null;
            requestActiveClose = null;
            // G20: NEVER construct/show a native ToolStripDropDown inside
            // the same mouse-up dispatch that activated this button.
            // The ToolStripManager modal filter may treat that mouse-up as
            // an outside click and immediately dismiss the new dropdown.
            // Queue exactly one opening after that input message completes.
            if (!IsHandleCreated || !openGate.TryQueueOpen()) return;
            BeginInvoke((Action)(() => {
                openGate.Completed();
                if (!IsDisposed && Visible && Enabled &&
                    FindForm() is { Visible: true } &&
                    activePopup is null)
                    OpenMappingPopup();
            }));
        }

        private void OpenMappingPopup()
        {
            if (IsDisposed || !Visible || !Enabled ||
                activePopup is { IsDisposed: false, Visible: true })
                return;
            int desiredWidth = Math.Max(Width, 260);
            int desiredHeight = Math.Min(300, options.Length * 28 + 4);
            var anchor = RectangleToScreen(ClientRectangle);
            var popupBounds = CapriMappingPopupPlacement.Place(
                anchor, Screen.FromControl(this).WorkingArea,
                desiredWidth, desiredHeight);
            if (popupBounds.Width < 80 || popupBounds.Height < 32) return;

            var list = new ListBox {
                BorderStyle = BorderStyle.None,
                BackColor = surface,
                ForeColor = foreground,
                DrawMode = DrawMode.OwnerDrawFixed,
                ItemHeight = 28,
                IntegralHeight = false,
                SelectionMode = SelectionMode.One,
                Font = new Font("Segoe UI", 8.8f),
                Width = popupBounds.Width - 4,
                Height = popupBounds.Height - 4
            };
            list.Items.AddRange(options);
            list.SelectedIndex = selectedIndex;
            list.TopIndex = Math.Max(0, selectedIndex - 2);
            list.DrawItem += (_, args) => {
                if (args.Index < 0 || args.Index >= options.Length) return;
                bool highlighted =
                    (args.State & DrawItemState.Selected) != 0;
                using var background = new SolidBrush(
                    highlighted ? selection : surface);
                args.Graphics.FillRectangle(background, args.Bounds);
                var textRect = new Rectangle(args.Bounds.X + 9,
                    args.Bounds.Y, Math.Max(0, args.Bounds.Width - 14),
                    args.Bounds.Height);
                TextRenderer.DrawText(args.Graphics,
                    options[args.Index], list.Font, textRect, foreground,
                    TextFormatFlags.VerticalCenter |
                    TextFormatFlags.EndEllipsis |
                    TextFormatFlags.NoPrefix);
                args.DrawFocusRectangle();
            };

            var host = new ToolStripControlHost(list) {
                AutoSize = false,
                Margin = Padding.Empty,
                Padding = Padding.Empty,
                Size = new Size(popupBounds.Width - 4,
                                popupBounds.Height - 4)
            };
            var popup = new ToolStripDropDown {
                AutoSize = false,
                Padding = new Padding(2),
                BackColor = surface,
                ForeColor = foreground,
                DropShadowEnabled = true,
                Size = popupBounds.Size,
                // G21.1: native ToolStripManager may treat focus/z-order
                // changes as outside clicks and instantly hide this popup.
                // A separate explicit outside-click filter below controls
                // closing instead of WinForms' eager modal auto-close.
                AutoClose = false
            };
            popup.Items.Add(host);
            var closeGate = new CapriMappingPopupCloseGate();
            var outsideFilter = new MappingOutsideClickFilter(
                point => !CapriMappingPopupDismissPolicy.ShouldDismiss(
                    anchor, popupBounds, point),
                () => RequestClose(ToolStripDropDownCloseReason.AppClicked));
            var settingsOwner = FindForm();

            void OwnerHidden(object? sender, EventArgs args)
            {
                if (settingsOwner is { Visible: false })
                    RequestClose(ToolStripDropDownCloseReason.CloseCalled);
            }

            void OwnerDeactivate(object? sender, EventArgs args)
            {
                // A menu can momentarily deactivate its owner as the
                // ListBox takes focus. Check AFTER this message and close
                // only if neither Settings nor the dropdown retains it.
                PostPopupWork(() => {
                    if (!popup.IsDisposed && popup.Visible &&
                        !popup.ContainsFocus &&
                        settingsOwner is { ContainsFocus: false })
                        RequestClose(ToolStripDropDownCloseReason.AppFocusChange);
                });
            }

            void RequestClose(ToolStripDropDownCloseReason reason)
            {
                if (popup.IsDisposed || !popup.Visible ||
                    !closeGate.TryQueueClose()) return;
                PostPopupWork(() => {
                    if (!popup.IsDisposed && popup.Visible && !closeGate.IsClosed)
                        // AutoClose=false pre-cancels AppClicked, Keyboard,
                        // ItemClicked and AppFocusChange in WinForms.
                        // CloseCalled is the only reliable reason for
                        // explicit deferred user/owner close requests.
                        popup.Close(CapriMappingPopupClosePolicy.ExplicitReason(reason));
                });
            }

            activePopup = popup;
            requestActiveClose = RequestClose;

            void CommitSelected()
            {
                if (IsDisposed || list.IsDisposed || popup.IsDisposed ||
                    closeGate.IsClosed || list.SelectedIndex < 0) return;
                SelectedIndex = list.SelectedIndex;
                // Selection callbacks can change Settings focus/layout;
                // the dropdown might have auto-closed already.
                RequestClose(ToolStripDropDownCloseReason.ItemClicked);
            }
            list.MouseUp += (_, args) => {
                if (args.Button != MouseButtons.Left || list.IsDisposed ||
                    popup.IsDisposed || closeGate.IsClosed) return;
                int chosen = list.IndexFromPoint(args.Location);
                if (chosen < 0) return;
                list.SelectedIndex = chosen;
                CommitSelected();
            };
            list.KeyDown += (_, args) => {
                if (args.KeyCode == Keys.Enter) {
                    CommitSelected();
                    args.Handled = true;
                    args.SuppressKeyPress = true;
                }
                else if (args.KeyCode == Keys.Escape) {
                    RequestClose(ToolStripDropDownCloseReason.Keyboard);
                    args.Handled = true;
                    args.SuppressKeyPress = true;
                }
            };
            popup.Closed += (_, _) => {
                Application.RemoveMessageFilter(outsideFilter);
                if (settingsOwner != null) {
                    settingsOwner.VisibleChanged -= OwnerHidden;
                    settingsOwner.Deactivate -= OwnerDeactivate;
                }
                popupVisibility(false);
                closeGate.MarkClosed();
                if (ReferenceEquals(activePopup, popup)) {
                    activePopup = null;
                    requestActiveClose = null;
                }
                // The old window is *actually* closed now; only then may
                // a waiting picker schedule its new list. A page switch
                // cleared pendingOpen before reaching this Closed event.
                popupSession.Closed(this);
                // NEVER Dispose synchronously in Closed: WinForms still
                // refers to its HWND inside ModalMenuFilter.SetVisibleCore.
                // This exact re-entrant disposal caused ObjectDisposedException.
                PostPopupWork(() => {
                    if (!popup.IsDisposed) popup.Dispose();
                });
            };
            // Do not Show a second native popup before the previous one's
            // Closed event. Dispose never-shown candidates immediately;
            // historical WinForms reentrancy applies only to shown menus.
            if (!popupSession.TryBegin(
                    this,
                    () => requestActiveClose?.Invoke(
                        ToolStripDropDownCloseReason.CloseCalled),
                    () => PostPopupWork(() => {
                        if (!IsDisposed && Visible && Enabled &&
                            FindForm() is { Visible: true })
                            OpenMappingPopup();
                    }))) {
                activePopup = null;
                requestActiveClose = null;
                popup.Dispose();
                return;
            }
            // Show as owner-related TOP-LEVEL popup at clamped screen
            // coordinates. It can open above when the screen is short.
            popupVisibility(true);
            popup.Show(this, PointToClient(popupBounds.Location));
            Application.AddMessageFilter(outsideFilter);
            if (settingsOwner != null) {
                settingsOwner.VisibleChanged += OwnerHidden;
                settingsOwner.Deactivate += OwnerDeactivate;
            }
            list.Focus();
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing) {
                var popup = activePopup;
                activePopup = null;
                requestActiveClose = null;
                popupVisibility(false);
                if (popup is { IsDisposed: false })
                    PostPopupWork(() => {
                        if (popup.IsDisposed) return;
                        if (popup.Visible)
                            popup.Close(ToolStripDropDownCloseReason.CloseCalled);
                        else
                            PostPopupWork(() => {
                                if (!popup.IsDisposed) popup.Dispose();
                            });
                    });
            }
            base.Dispose(disposing);
        }
    }

    private CapriMappingPopupChoice MakeMappingChoice(
        string[] labels, int selected) =>
        new(labels, selected, theme,
            visible => dropdownFocus.SetMappingVisible(visible),
            mappingPopupSession);

    private Control SettingRow(string label, string detail, Control editor, int height = 64)
    {
        var row = new TableLayoutPanel {
            Width = 560, Height = height, ColumnCount = 2, RowCount = 1,
            AccessibleName=label, AccessibleDescription=detail,
            BackColor = Surface, Padding = new Padding(12, 8, 12, 8),
            Margin = new Padding(0, 0, 0, 5),
        };
        if (theme.IsCapri)
            row.Paint += (_, e) => {
                using var pen = new Pen(Border);
                e.Graphics.DrawRectangle(pen, 0, 0,
                    Math.Max(0, row.Width - 1), Math.Max(0, row.Height - 1));
            };
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 48));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 52));
        row.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        var copy = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 2,
            Margin = new Padding(0, 0, 10, 0), BackColor = Surface };
        copy.RowStyles.Add(new RowStyle(SizeType.Absolute, 22));
        copy.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        copy.Controls.Add(new Label { Text = label, Font = new Font("Segoe UI", 8.7f, FontStyle.Bold),
            ForeColor = Foreground, Dock = DockStyle.Fill, Margin = Padding.Empty, TextAlign = ContentAlignment.MiddleLeft }, 0, 0);
        copy.Controls.Add(new Label { Text = detail, Font = new Font("Segoe UI", 7.7f), ForeColor = Muted,
            Dock = DockStyle.Fill, Margin = Padding.Empty }, 0, 1);
        var host = new Panel { Dock = DockStyle.Fill, Margin = Padding.Empty, BackColor = Surface };
        editor.Anchor = AnchorStyles.Left | AnchorStyles.Right;
        editor.Dock = DockStyle.Top;
        void Center() { editor.Dock = DockStyle.None; editor.Bounds = new Rectangle(0,
            Math.Max(0, (host.ClientSize.Height - editor.PreferredSize.Height) / 2),
            host.ClientSize.Width, editor.PreferredSize.Height); }
        host.Controls.Add(editor);
        host.SizeChanged += (_, _) => Center();
        Center();
        row.Controls.Add(copy, 0, 0);
        row.Controls.Add(host, 1, 0);
        return row;
    }

    private Panel BuildChat()
    {
        var page = NewPage("Chat");
        // The settings fields scroll independently of the action footer.
        // Neither Apply nor Reset depends on FlowLayoutPanel's scroll extent.
        var layout = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 2,
            Margin = Padding.Empty, Padding = Padding.Empty, BackColor = Background,
        };
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 92));
        var scrollHost = new Panel { Dock = DockStyle.Fill, Margin = Padding.Empty };
        var panel = Stack(scrollHost);
        var footer = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 2,
            Margin = Padding.Empty, Padding = new Padding(24, 7, 22, 10),
            BackColor = Sidebar,
        };
        footer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 48));
        footer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 52));
        footer.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        footer.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));
        var feedback = new Label
        {
            Text = "Perubahan berlaku tanpa restart Satou.",
            Dock = DockStyle.Fill, Margin = Padding.Empty,
            ForeColor = Muted, TextAlign = ContentAlignment.MiddleLeft,
            AutoEllipsis = true, Font = new Font("Segoe UI", 9f),
        };
        footer.Controls.Add(feedback, 0, 0);
        footer.SetColumnSpan(feedback, 2);
        layout.Controls.Add(scrollHost, 0, 0);
        layout.Controls.Add(footer, 0, 1);
        page.Controls.Add(layout);
        var pref = getChatPreferences();
        panel.Controls.Add(TextLine("Chat & subtitle", 34, true));
        panel.Controls.Add(TextLine("Atur cara jawaban tampil dan ukuran jendela percakapan.", 32));
        panel.Controls.Add(TextLine("TAMPILAN", 25, true));
        var mode = MakeChoice(new[] { "Instant saat suara mulai", "Sinkron suara", "Setelah suara selesai",
            "Langsung saat teks tersedia", "Typewriter" },
            pref.RevealMode switch { "sync" => 1, "after" => 2, "immediate" => 3, "typewriter" => 4, _ => 0 });
        panel.Controls.Add(SettingRow("Tampilan jawaban", "Waktu dan cara teks muncul.", mode));
        NumericUpDown Number(int min, int max, int value)
        {
            var n = new NumericUpDown { Minimum = min, Maximum = max, Value = value,
                Width = 140, BackColor = Background, ForeColor = Foreground, BorderStyle = BorderStyle.FixedSingle };
            DarkNative(n);
            return n;
        }
        var speed = Number(5, 60, pref.RevealSpeed);
        panel.Controls.Add(SettingRow("Kecepatan teks", "Karakter/detik · typewriter / estimasi.", speed));
        var auto = MakeChoice(new[] { "Saat F9 mulai merekam", "Saat model menjawab", "Manual / klik kanan" },
            pref.EffectiveVoiceOpenMode switch { "answer" => 1, "manual" => 2, _ => 0 });
        panel.Controls.Add(SettingRow("Buka chat voice", "Auto-open tanpa mengambil fokus.", auto));
        var reopen = MakeChoice(new[] { "Lanjutkan tampilan terakhir", "Halaman kosong + riwayat", "Kosongkan seluruh chat" },
            pref.ReopenMode switch { "blank" => 1, "clear" => 2, _ => 0 });
        panel.Controls.Add(SettingRow("Saat chat ditutup", "Atur tampilan ketika dibuka lagi.", reopen, 72));
        panel.Controls.Add(TextLine("Kosongkan chat hanya menghapus riwayat tampilan, bukan memory AI.", 36));
        var hoverHide = Number(1, 15, pref.HoverHideSeconds);
        var chatHide = Number(0, 300, pref.ChatHideSeconds);
        var answerHide = Number(0, 600, pref.AnswerHideSeconds);
        var composerHide = Number(0, 300, pref.ComposerHideSeconds);

        // C5.1 Capri-only appearance. Existing Satou dark UI retains
        // its separate size/layout, and none of these values affect tools.
        var bubbleMinWidth = Number(140, 220, pref.BubbleMinWidth);
        var bubbleMaxWidth = Number(200, 380, pref.BubbleMaxWidth);
        var bubbleMinHeight = Number(52, 90, pref.BubbleMinHeight);
        var bubbleMaxHeight = Number(100, 200, pref.BubbleMaxHeight);
        var bubbleOpacity = Number(60, 100, pref.BubbleOpacityPercent);
        var bubbleGap = Number(2, 30, pref.BubbleGap);
        var bubbleSide = MakeChoice(
            new[] { "Atas avatar (default)", "Bawah avatar" },
            pref.BubblePreferredSide == "below" ? 1 : 0);
        var bubbleFont = new NumericUpDown {
            Minimum = 8, Maximum = 12, DecimalPlaces = 1,
            Increment = 0.5m, Value = pref.BubbleFontTenths / 10m,
            Width = 140, BackColor = Background, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle
        };
        DarkNative(bubbleFont);
        bubbleMinWidth.ValueChanged += (_, _) => {
            if (bubbleMaxWidth.Value < bubbleMinWidth.Value)
                bubbleMaxWidth.Value = bubbleMinWidth.Value;
        };
        bubbleMaxWidth.ValueChanged += (_, _) => {
            if (bubbleMinWidth.Value > bubbleMaxWidth.Value)
                bubbleMinWidth.Value = bubbleMaxWidth.Value;
        };
        if (theme.IsCapri)
        {
            panel.Controls.Add(TextLine("NIGHT CITY · AUTO HIDE", 28, true));
            panel.Controls.Add(SettingRow("Hover toolbar", "1–15 detik setelah pointer keluar.", hoverHide, 58));
            panel.Controls.Add(SettingRow("Chat idle", "0 = tidak otomatis tutup; draft dan tool tetap aman.", chatHide, 64));
            panel.Controls.Add(SettingRow("Quick Input (C3)", "Detik sebelum input kosong menutup. Draft tidak dihapus; 0 = tetap terbuka.", composerHide, 72));
            panel.Controls.Add(SettingRow("Bubble auto-clear (detik)", "0 = tidak otomatis dibersihkan; 5–600 detik (hingga 10 menit). Setelah timeout, bubble benar-benar hilang dan hover avatar tidak memunculkan jawaban lama. Chat / All Chat tetap menyimpan riwayat. Hitung setelah jawaban selesai; streaming aman.", answerHide, 110));
            panel.Controls.Add(TextLine("NIGHT CITY · SPEECH BUBBLE", 30, true));
            panel.Controls.Add(TextLine("Bubble Capri: paragraf terbaru rata kiri-kanan. Tombol sudut ↗ memperbesar bubble, bukan membuka All Chat.", 56));
            panel.Controls.Add(SettingRow("Posisi utama", "Default di atas. Jika tak muat, posisi otomatis beralih.", bubbleSide, 66));
            panel.Controls.Add(SettingRow("Jarak ke Capri", "2–30 px dari siluet sprite yang terlihat.", bubbleGap, 58));
            panel.Controls.Add(SettingRow("Lebar minimum", "140–220 px; bubble memanjang sesuai isi.", bubbleMinWidth, 58));
            panel.Controls.Add(SettingRow("Lebar maksimum", "200–380 px; membatasi chat agar ringkas.", bubbleMaxWidth, 58));
            panel.Controls.Add(SettingRow("Tinggi minimum", "52–90 px.", bubbleMinHeight, 58));
            panel.Controls.Add(SettingRow("Tinggi maksimum", "100–200 px; teks berlebih memakai tombol ↗.", bubbleMaxHeight, 58));
            panel.Controls.Add(SettingRow("Ukuran font", "Segoe UI, 8–12 pt.", bubbleFont, 58));
            panel.Controls.Add(SettingRow("Opacity bubble", "60–100%; tidak memengaruhi avatar atau toolbar.", bubbleOpacity, 58));
        }
        panel.Controls.Add(TextLine("UKURAN JENDELA", 28, true));
        var size = MakeChoice(new[] { "Fixed / manual", "Adaptive / mengikuti isi" }, pref.SizeMode == "adaptive" ? 1 : 0);
        panel.Controls.Add(SettingRow("Mode ukuran", "Adaptive tumbuh mengikuti jawaban.", size));
        var width = Number(330, 1100, pref.Width);
        var height = Number(180, 900, pref.Height);
        var minimum = Number(180, 900, pref.AdaptiveMinHeight);
        panel.Controls.Add(SettingRow("Lebar", "330–1100 px.", width, 58));
        panel.Controls.Add(SettingRow("Tinggi fixed", "Juga berlaku untuk Show All.", height, 58));
        panel.Controls.Add(SettingRow("Tinggi min. adaptive", "Batas awal tinggi otomatis.", minimum, 58));
        var note = TextLine("Tarik sisi atau sudut untuk resize. Tinggi manual Adaptive berlaku hingga chat atau halaman berikutnya.", 52);
        // Fit the whole wrapped note at the current pane width and DPI.
        void FitResizeNote()
        {
            int textHeight = TextRenderer.MeasureText(note.Text, note.Font,
                new Size(Math.Max(1, note.Width), 0),
                TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix | TextFormatFlags.TextBoxControl).Height;
            int desired = Math.Max(52, textHeight + 12);
            if (note.Height != desired) note.Height = desired;
        }
        note.SizeChanged += (_, _) => FitResizeNote();
        note.FontChanged += (_, _) => FitResizeNote();
        note.Margin = new Padding(0, 6, 0, 12);
        panel.Controls.Add(note);
        FitResizeNote();
        ChatPreferences? lastLoaded = null;
        var apply = MakeButton("Terapkan perubahan", (_, _) =>
        {
            setChatPreferences(new ChatPreferences(
                new[] { "instant", "sync", "after", "immediate", "typewriter" }[mode.SelectedIndex],
                size.SelectedIndex == 1 ? "adaptive" : "fixed", (int)width.Value, (int)height.Value,
                (int)speed.Value, auto.SelectedIndex == 0, (int)minimum.Value,
                new[] { "recording", "answer", "manual" }[auto.SelectedIndex],
                new[] { "keep", "blank", "clear" }[reopen.SelectedIndex],
                (int)hoverHide.Value, (int)chatHide.Value, (int)answerHide.Value,
                (int)composerHide.Value, AnswerHideRevision: 1,
                BubbleMinWidth: (int)bubbleMinWidth.Value,
                BubbleMaxWidth: (int)bubbleMaxWidth.Value,
                BubbleMinHeight: (int)bubbleMinHeight.Value,
                BubbleMaxHeight: (int)bubbleMaxHeight.Value,
                BubbleFontTenths: (int)(bubbleFont.Value * 10m),
                BubbleOpacityPercent: (int)bubbleOpacity.Value,
                BubbleGap: (int)bubbleGap.Value,
                BubblePreferredSide: bubbleSide.SelectedIndex == 1 ? "below" : "above"));
            refreshChatEditor?.Invoke();
            feedback.Text = "Pengaturan diterapkan. Tidak perlu restart Satou.";
        });
        apply.BackColor = Accent;
        apply.ForeColor = Background;
        apply.FlatAppearance.BorderSize = 0;
        apply.FlatAppearance.MouseOverBackColor = Color.FromArgb(212, 224, 250);
        apply.Dock = DockStyle.Fill;
        apply.Margin = new Padding(6, 0, 0, 0);
        footer.Controls.Add(apply, 1, 1);
        var reset = MakeButton("Reset tampilan chat", (_, _) =>
        {
            setChatPreferences(ChatPreferences.Default);
            // Force refresh even if preferences were already default but the
            // user edited controls without applying them.
            lastLoaded = null;
            refreshChatEditor?.Invoke();
            feedback.Text = "Pengaturan chat dikembalikan ke default.";
        });
        reset.Dock = DockStyle.Fill;
        reset.Margin = new Padding(0, 0, 6, 0);
        footer.Controls.Add(reset, 0, 1);
        refreshChatEditor = () =>
        {
            var value = getChatPreferences();
            if (value == lastLoaded) return;
            lastLoaded = value;
            mode.SelectedIndex = value.RevealMode switch { "sync" => 1, "after" => 2, "immediate" => 3, "typewriter" => 4, _ => 0 };
            size.SelectedIndex = value.SizeMode == "adaptive" ? 1 : 0;
            width.Value = value.Width; height.Value = value.Height; minimum.Value = value.AdaptiveMinHeight;
            speed.Value = value.RevealSpeed;
            auto.SelectedIndex = value.EffectiveVoiceOpenMode switch { "answer" => 1, "manual" => 2, _ => 0 };
            reopen.SelectedIndex = value.ReopenMode switch { "blank" => 1, "clear" => 2, _ => 0 };
            hoverHide.Value = value.HoverHideSeconds;
            chatHide.Value = value.ChatHideSeconds;
            answerHide.Value = value.AnswerHideSeconds;
            composerHide.Value = value.ComposerHideSeconds;
            // Set compatible maximums first to avoid transient invalid
            // values when Reset restores the original compact dimensions.
            bubbleMaxWidth.Value = Math.Max(bubbleMinWidth.Value, value.BubbleMaxWidth);
            bubbleMinWidth.Value = value.BubbleMinWidth;
            bubbleMaxWidth.Value = value.BubbleMaxWidth;
            bubbleMinHeight.Value = value.BubbleMinHeight;
            bubbleMaxHeight.Value = value.BubbleMaxHeight;
            bubbleFont.Value = value.BubbleFontTenths / 10m;
            bubbleOpacity.Value = value.BubbleOpacityPercent;
            bubbleGap.Value = value.BubbleGap;
            bubbleSide.SelectedIndex = value.BubblePreferredSide == "below" ? 1 : 0;
        };
        return page;
    }

    private Panel BuildCapri()
    {
        var page = NewPage("Capri");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Capri Desktop · Animation", 38, true));
        panel.Controls.Add(TextLine(
            "Pengaturan khusus Capri Desktop; tidak mengubah pose, mulut, atau efek model visual lain. Artwork Capri tunduk pada lisensi nonkomersial dan atribusi sumber.", 90));
        panel.Controls.Add(TextLine("CAPRI DESKTOP · KELUARGA POSE", 30, true));
        var capriPoseIds = new[] { CapriPoseFamily.Modern, CapriPoseFamily.Classic };
        var capriPose = MakeChoice(new[] {
            "Modern · ramping (idle 60 frame, 24 FPS)",
            "Classic · aksi/gerakan (idle 16 frame, 8 FPS)"
        }, getBehavior().CapriDesktopPose == CapriPoseFamily.Classic ? 1 : 0);
        capriPose.SelectedIndexChanged += (_, _) =>
        {
            if (capriPose.SelectedIndex >= 0)
                setBehavior(getBehavior() with {
                    CapriDesktopPose = capriPoseIds[capriPose.SelectedIndex]
                });
        };
        panel.Controls.Add(SettingRow("Preset pose Capri Desktop",
            "Modern mengunci idle/blink/mouth 116 px. Classic mengunci idle/grin/arrive/mouth 240 px. Tidak memengaruhi CapriCore.",
            capriPose, 104));
        panel.Controls.Add(TextLine(
            "Modern (default) mempertahankan tampilan ramping. Reaksi klik menggunakan gerakan ringan, bukan grin Classic. Preset tersimpan otomatis.",
            80));
        var lipModes = new[] {
            CapriLipSync.Chunk, CapriLipSync.Continuous, CapriLipSync.Off
        };
        var lipMode = MakeChoice(new[] {
            "Chunk-aware · mengikuti awal potongan TTS",
            "Continuous · mulut bergerak selama Speaking",
            "Off · mulut diam"
        }, Array.IndexOf(lipModes, getBehavior().CapriMouthMode));
        lipMode.SelectedIndexChanged += (_, _) =>
        {
            if (lipMode.SelectedIndex >= 0)
                setBehavior(getBehavior() with {
                    CapriMouthMode = lipModes[lipMode.SelectedIndex]
                });
        };
        panel.Controls.Add(SettingRow("Gerakan mulut Capri",
            "Chunk-aware memakai waktu awal audio + estimasi durasi teks; bukan lip-sync fonem. TTS tanpa event chunk memakai fallback Continuous.",
            lipMode, 108));

        panel.Controls.Add(TextLine("CAPRI · FLOATING SAAT DRAG", 30, true));
        panel.Controls.Add(TextLine(
            "Jika Capri dilepas tanpa menempel ke permukaan, peluang acak atau drag berulang di area yang sama dapat mengunci mode melayang. Shadow tetap mengikuti floating lock.", 80));
        NumericUpDown FloatNumber(int min, int max, int start,
            Action<int> change)
        {
            var control = new NumericUpDown {
                Minimum = min, Maximum = max, Value = Math.Clamp(start, min, max),
                Width = 118, Height = 30, BackColor = Surface,
                ForeColor = Foreground, BorderStyle = BorderStyle.FixedSingle
            };
            DarkNative(control);
            control.ValueChanged += (_, _) => change((int)control.Value);
            return control;
        }
        var floatChance = FloatNumber(0, 100,
            getBehavior().CapriFloatingReleaseChance,
            v => setBehavior(getBehavior() with { CapriFloatingReleaseChance = v }));
        panel.Controls.Add(SettingRow("Peluang floating",
            "0–100% per pelepasan drag yang tidak berhasil duduk di permukaan.",
            floatChance, 86));
        var floatRepeats = FloatNumber(0, 10,
            getBehavior().CapriFloatingRepeatDrops,
            v => setBehavior(getBehavior() with { CapriFloatingRepeatDrops = v }));
        panel.Controls.Add(SettingRow("Drag berulang area sama",
            "Jumlah pelepasan dalam 15 detik; 0 menonaktifkan pemicu berulang.",
            floatRepeats, 86));
        var floatRadius = FloatNumber(20, 250,
            getBehavior().CapriFloatingRepeatRadius,
            v => setBehavior(getBehavior() with { CapriFloatingRepeatRadius = v }));
        panel.Controls.Add(SettingRow("Radius area sama",
            "20–250 px toleransi posisi layar untuk menghitung drag berulang.",
            floatRadius, 86));
        panel.Controls.Add(TextLine("CAPRI MODERN · SHADOW PER LAYER", 30, true));
        panel.Controls.Add(TextLine(
            "Efek ini hanya muncul saat Capri Modern idle mengambang. Masing-masing shadow memiliki warna, opacity, arah dan offset tersendiri; perubahan langsung berlaku.", 98));
        bool syncingShadow = false;
        var shadowRows = new List<(Button Color, NumericUpDown Alpha,
            NumericUpDown X, NumericUpDown Y)>();
        var shadowCount = new NumericUpDown {
            Minimum = 1, Maximum = CapriShadowStyle.MaximumLayers, Increment = 1,
            Value = getBehavior().CapriShadowLayers, Width = 118,
            Height = 30, BackColor = Surface, ForeColor = Foreground
        };
        DarkNative(shadowCount);
        panel.Controls.Add(SettingRow("Jumlah shadow aktif",
            "1 sampai 4. Pengaturan layer yang disembunyikan tetap tersimpan.",
            shadowCount, 86));

        void ApplyLayer(int index, Func<CapriShadowLayerSettings,
            CapriShadowLayerSettings> change)
        {
            if (syncingShadow) return;
            BehaviorPreferences current = getBehavior();
            var layer = CapriShadowStyle.EffectiveLayers(current)[index];
            setBehavior(CapriShadowStyle.UpdateLayer(
                current, index, change(layer)));
        }
        NumericUpDown ShadowNumber(int min, int max, int initial,
            Action<int> onChanged)
        {
            var control = new NumericUpDown {
                Minimum = min, Maximum = max, Increment = 1,
                Value = Math.Clamp(initial, min, max),
                Width = 118, Height = 30,
                BackColor = Surface, ForeColor = Foreground
            };
            DarkNative(control);
            control.ValueChanged += (_, _) => {
                if (!syncingShadow) onChanged((int)control.Value);
            };
            return control;
        }
        void RefreshColor(Button button, string hex)
        {
            var tint = CapriShadowStyle.ParseColor(hex);
            button.Text = hex.ToUpperInvariant();
            button.BackColor = tint;
            button.ForeColor = (tint.R * 299 + tint.G * 587 +
                tint.B * 114) / 1000 < 150 ? Color.White : Color.Black;
            button.FlatAppearance.BorderColor = Border;
        }
        void UpdateActiveShadowControls()
        {
            for (int index = 0; index < shadowRows.Count; index++)
            {
                var row = shadowRows[index];
                bool enabled = index < (int)shadowCount.Value;
                row.Color.Enabled = enabled;
                row.Alpha.Enabled = enabled;
                row.X.Enabled = enabled;
                row.Y.Enabled = enabled;
            }
        }
        for (int i = 0; i < CapriShadowStyle.MaximumLayers; i++)
        {
            int index = i;
            var saved = CapriShadowStyle.EffectiveLayers(getBehavior())[index];
            panel.Controls.Add(TextLine($"SHADOW {index + 1}", 26, true));
            var color = new Button {
                Width = 118, Height = 32, FlatStyle = FlatStyle.Flat,
                ForeColor = Foreground
            };
            RefreshColor(color, saved.Color);
            color.Click += (_, _) => {
                var current = CapriShadowStyle.EffectiveLayers(getBehavior())[index];
                using var dialog = new ColorDialog {
                    Color = CapriShadowStyle.ParseColor(current.Color),
                    FullOpen = true, AnyColor = true
                };
                if (dialog.ShowDialog(this) != DialogResult.OK) return;
                string selected = CapriShadowStyle.ToHex(dialog.Color);
                ApplyLayer(index, layer => layer with { Color = selected });
                RefreshColor(color, selected);
            };
            panel.Controls.Add(SettingRow($"Warna shadow {index + 1}",
                "Warna layer ini saja. Pilih warna melalui Color Picker.",
                color, 84));

            var alpha = ShadowNumber(0, CapriShadowStyle.MaximumOpacity,
                saved.Opacity, v => ApplyLayer(index,
                    layer => layer with { Opacity = v }));
            panel.Controls.Add(SettingRow($"Opacity shadow {index + 1} (%)",
                "0 menghilangkan layer, 100 paling terlihat.",
                alpha, 80));

            var x = ShadowNumber(-CapriShadowStyle.MaximumOffset,
                CapriShadowStyle.MaximumOffset, saved.X,
                v => ApplyLayer(index, layer => layer with { X = v }));
            panel.Controls.Add(SettingRow($"Arah/offset X shadow {index + 1}",
                "Minus = kiri, plus = kanan; tidak ikut terbalik saat Capri berubah arah.",
                x, 85));

            var y = ShadowNumber(-CapriShadowStyle.MaximumOffset,
                CapriShadowStyle.MaximumOffset, saved.Y,
                v => ApplyLayer(index, layer => layer with { Y = v }));
            panel.Controls.Add(SettingRow($"Arah/offset Y shadow {index + 1}",
                "Minus = atas, plus = bawah. Independen dari layer lain.",
                y, 85));
            shadowRows.Add((color, alpha, x, y));
        }
        shadowCount.ValueChanged += (_, _) => {
            UpdateActiveShadowControls();
            if (!syncingShadow)
                setBehavior(getBehavior() with {
                    CapriShadowLayers = (int)shadowCount.Value
                });
        };
        UpdateActiveShadowControls();

        var resetShadow = MakeButton("Reset bayangan", (_, _) => {
            syncingShadow = true;
            try
            {
                var next = getBehavior() with {
                    CapriShadowColor = CapriShadowStyle.DefaultColor,
                    CapriShadowOpacity = CapriShadowStyle.DefaultOpacity,
                    CapriShadowLayers = CapriShadowStyle.DefaultLayers,
                    CapriShadowOffsetX = CapriShadowStyle.DefaultOffsetX,
                    CapriShadowOffsetY = CapriShadowStyle.DefaultOffsetY,
                    CapriShadowProfiles = null
                };
                setBehavior(next);
                shadowCount.Value = next.CapriShadowLayers;
                var defaults = CapriShadowStyle.EffectiveLayers(next);
                for (int i = 0; i < shadowRows.Count; i++)
                {
                    var row = shadowRows[i];
                    RefreshColor(row.Color, defaults[i].Color);
                    row.Alpha.Value = defaults[i].Opacity;
                    row.X.Value = defaults[i].X;
                    row.Y.Value = defaults[i].Y;
                }
                UpdateActiveShadowControls();
            }
            finally { syncingShadow = false; }
        });
        resetShadow.Width = 118;
        panel.Controls.Add(SettingRow("Reset semua shadow",
            "Reset warna, opacity, posisi dan jumlah bayangan.",
            resetShadow, 80));

        var animateLeave = new CheckBox {
            Text = "Aktif", Checked = getBehavior().AnimateDockExit,
            AutoSize = true, BackColor = Surface, ForeColor = Foreground
        };
        animateLeave.CheckedChanged += (_, _) =>
            setBehavior(getBehavior() with {
                AnimateDockExit = animateLeave.Checked
            });
        panel.Controls.Add(SettingRow("Animasi sembunyikan ke dock",
            "Classic memakai leave.png asli (12 frame). Modern fade-out tanpa mengubah sudut tubuh. Static, voice aktif, atau mode Off langsung menyembunyikan karakter.",
            animateLeave, 110));

        panel.Controls.Add(TextLine(
            "Teleport Capri Desktop, termasuk native perch_leave/perch_arrive, laydown_leave, " +
            "Capri Ribbons dan Hybrid Recall, kini dipusatkan di halaman Teleport FX.", 70));
        panel.Controls.Add(TextLine("CAPRI · ARAH SPRITE", 30, true));
        var nativeFacing = MakeChoice(new[] {
            "Asli menghadap kanan", "Asli menghadap kiri"
        }, getBehavior().WalkNativeFacing == "right" ? 0 : 1);
        nativeFacing.SelectedIndexChanged += (_, _) => {
            if (nativeFacing.SelectedIndex >= 0)
                setBehavior(getBehavior() with {
                    WalkNativeFacing = nativeFacing.SelectedIndex == 0
                        ? "right" : "left"
                });
        };
        panel.Controls.Add(SettingRow("Arah asli sprite walk.png",
            "Jika kaki berjalan ke arah salah, sesuaikan arah asli walk.png. Idle Capri memakai arah asli kiri, kanan dibalik.",
            nativeFacing, 89));

        return page;
    }

    private Panel BuildPoseCalibration()
    {
        var page = NewPage("Capri Pose");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Capri · Pose Calibration", 38, true));
        panel.Controls.Add(TextLine(
            "Khusus Capri Desktop. Uji pose melalui tombol Preview, lalu ubah angka untuk melihat hasil langsung. Pengaturan otomatis tersimpan. X positif ke kanan, Y positif ke bawah; satuan piksel desktop.", 104));
        panel.Controls.Add(TextLine(
            "Efek teleport, mode recall, dan kontrol Ribbons berada pada menu Teleport FX. " +
            "Halaman ini khusus kalibrasi posisi, permukaan, dan arah pose.", 70));
        var controls = new List<(NumericUpDown Editor, Func<BehaviorPreferences, int> Read)>();
        var facingControls = new List<(ComboBox Editor, Func<BehaviorPreferences, int> Read)>();
        bool syncing = false;
        void Facing(string title, Func<BehaviorPreferences, int> read,
            Func<BehaviorPreferences, int, BehaviorPreferences> write)
        {
            var choice = MakeChoice(new[] { "Acak", "Ke tengah jendela", "Ke luar jendela",
                "Selalu kiri", "Selalu kanan", "Pertahankan arah" }, read(getBehavior()));
            choice.SelectedIndexChanged += (_, _) => {
                if (!syncing && choice.SelectedIndex >= 0)
                    setBehavior(write(getBehavior(), choice.SelectedIndex));
            };
            facingControls.Add((choice, read));
            panel.Controls.Add(SettingRow(title, "Arah hadap menurut sisi tempat avatar mendarat.", choice, 82));
        }
        void SurfaceFacing(string title, string detail,
            Func<BehaviorPreferences, int> read,
            Func<BehaviorPreferences, int, BehaviorPreferences> write)
        {
            var choice = MakeChoice(new[] {
                "Otomatis ke tengah layar", "Selalu hadap kiri", "Selalu hadap kanan"
            }, read(getBehavior()));
            choice.SelectedIndexChanged += (_, _) => {
                if (!syncing && choice.SelectedIndex >= 0)
                    setBehavior(write(getBehavior(), choice.SelectedIndex));
            };
            facingControls.Add((choice, read));
            panel.Controls.Add(SettingRow(title, detail, choice, 87));
        }
        void Number(string title, string detail, int min, int max,
            Func<BehaviorPreferences, int> read,
            Func<BehaviorPreferences, int, BehaviorPreferences> write)
        {
            var n = new NumericUpDown {
                Minimum = min, Maximum = max, Increment = 1,
                Value = read(getBehavior()), Width = 118, Height = 30,
                BackColor = Surface, ForeColor = Foreground
            };
            DarkNative(n);
            n.ValueChanged += (_, _) => {
                if (!syncing) setBehavior(write(getBehavior(), (int)n.Value));
            };
            controls.Add((n, read));
            panel.Controls.Add(SettingRow(title, detail, n, 75));
        }
        void Preview(string action, string title)
        {
            var button = new Button {
                Text = "Preview", Width = 118, Height = 32,
                FlatStyle = FlatStyle.Flat, BackColor = Surface,
                ForeColor = Foreground
            };
            button.Click += (_, _) => previewEmote(action);
            panel.Controls.Add(SettingRow(title,
                "Pilih permukaan yang valid; nonaktifkan Jangan Teleport untuk berpindah.", button, 76));
        }
        panel.Controls.Add(TextLine("TAHAN DRAG · AUTO REST", 30, true));
        var autoRest = new CheckBox { Text = "Aktif", Checked = getBehavior().CapriDropRestEnabled,
            AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        autoRest.CheckedChanged += (_, _) => setBehavior(getBehavior() with {
            CapriDropRestEnabled = autoRest.Checked });
        panel.Controls.Add(SettingRow("Auto duduk / berbaring", "Tahan tombol kiri saat avatar berada dekat sisi atas jendela atau taskbar sampai pose muncul.", autoRest, 90));
        Number("Jeda tahan drag (detik)", "Jangan lepaskan mouse atau menggeser avatar sebelum pose muncul.", 1, 10,
            p => p.CapriDropRestDelay, (p, v) => p with { CapriDropRestDelay = v });
        var restMode = MakeChoice(new[] { "Acak duduk / berbaring", "Duduk saja", "Berbaring saja" },
            getBehavior().CapriDropRestMode);
        restMode.SelectedIndexChanged += (_, _) => {
            if (restMode.SelectedIndex >= 0) setBehavior(getBehavior() with {
                CapriDropRestMode = restMode.SelectedIndex });
        };
        panel.Controls.Add(SettingRow("Pose saat tahan drag", "Tidak memakai peluang event ambient; ini merupakan aksi drag yang eksplisit.", restMode, 90));
        panel.Controls.Add(TextLine("Capri Desktop selalu berada di lapisan terdepan. Duduk pada jendela mengikuti titik pijakan saat jendela digeser; hanya overlap nyata yang memicu floating.", 85));
        panel.Controls.Add(TextLine("UKURAN SPRITE EVENT", 30, true));
        Number("Duduk (%)", "50–150%; 100% = skala asli dari ukuran avatar global.",
            50, 150, p => p.CapriPerchScale, (p, v) => p with { CapriPerchScale = v });
        Number("Berbaring (%)", "50–150%; 100% = skala asli dari ukuran avatar global.",
            50, 150, p => p.CapriLaydownScale, (p, v) => p with { CapriLaydownScale = v });
        Number("Tidur (%)", "50–150%; 100% = skala asli dari ukuran avatar global.",
            50, 150, p => p.CapriSleepScale, (p, v) => p with { CapriSleepScale = v });
        Preview("sleep", "Uji tidur");
        Preview("wake", "Uji bangun · skala global");
        panel.Controls.Add(TextLine("DUDUK · TASKBAR", 30, true));
        Number("Offset X", "−200 hingga +200 px; positif ke kanan.",
            -200, 200, p => p.CapriPerchTaskbarX, (p, v) => p with { CapriPerchTaskbarX = v });
        Number("Offset Y", "−200 hingga +200 px; positif ke bawah.",
            -200, 200, p => p.CapriPerchTaskbarY, (p, v) => p with { CapriPerchTaskbarY = v });
        SurfaceFacing("Arah duduk di taskbar",
            "Otomatis: sisi kiri monitor hadap kanan; sisi kanan hadap kiri.",
            p => p.CapriPerchTaskbarFacingMode,
            (p, v) => p with { CapriPerchTaskbarFacingMode = v });
        Preview("perch-taskbar", "Uji pose");
        panel.Controls.Add(TextLine("DUDUK · DOCK", 30, true));
        SurfaceFacing("Arah duduk di dock",
            "Otomatis: Capri berbalik ke tengah monitor saat dock bergeser melintasi layar.",
            p => p.CapriPerchDockFacingMode,
            (p, v) => p with { CapriPerchDockFacingMode = v });
        panel.Controls.Add(TextLine(
            "Seret Capri ke atas dock untuk menguji arah. Dock tetap dapat digeser tanpa melepas posisi duduk.",
            65));
        panel.Controls.Add(TextLine("BERBARING · TASKBAR", 30, true));
        Number("Offset X", "−200 hingga +200 px; positif ke kanan.",
            -200, 200, p => p.CapriLaydownTaskbarX, (p, v) => p with { CapriLaydownTaskbarX = v });
        Number("Offset Y", "−200 hingga +200 px; positif ke bawah.",
            -200, 200, p => p.CapriLaydownTaskbarY, (p, v) => p with { CapriLaydownTaskbarY = v });
        Preview("lay-taskbar", "Uji pose");
        panel.Controls.Add(TextLine("DUDUK · JENDELA", 30, true));
        Number("Offset X", "−200 hingga +200 px; positif ke kanan.",
            -200, 200, p => p.CapriPerchWindowX, (p, v) => p with { CapriPerchWindowX = v });
        Number("Offset Y", "−200 hingga +200 px; positif ke bawah.",
            -200, 200, p => p.CapriPerchWindowY, (p, v) => p with { CapriPerchWindowY = v });
        Number("Jarak dari ujung (px)", "Batas minimum pusat pose untuk mode bebas; pilih mode Ujung untuk duduk tepat di sisi jendela.",
            0, 400, p => p.CapriPerchWindowInset, (p, v) => p with { CapriPerchWindowInset = v });
        var windowEdge = MakeChoice(new[] {
            "Posisi saat jatuh / bebas", "Ujung kiri", "Ujung kanan"
        }, getBehavior().CapriPerchWindowEdgeMode);
        windowEdge.SelectedIndexChanged += (_, _) => {
            if (!syncing && windowEdge.SelectedIndex >= 0)
                setBehavior(getBehavior() with {
                    CapriPerchWindowEdgeMode = windowEdge.SelectedIndex
                });
        };
        facingControls.Add((windowEdge, p => p.CapriPerchWindowEdgeMode));
        panel.Controls.Add(SettingRow("Lokasi duduk di jendela",
            "Boleh duduk di ujung kiri/kanan tanpa batas inset lama.",
            windowEdge, 90));
        var perchFacing = MakeChoice(new[] {
            "Ikuti arah sebelumnya", "Selalu hadap kiri", "Selalu hadap kanan"
        }, getBehavior().CapriPerchFacingMode);
        perchFacing.SelectedIndexChanged += (_, _) => {
            if (!syncing && perchFacing.SelectedIndex >= 0)
                setBehavior(getBehavior() with {
                    CapriPerchFacingMode = perchFacing.SelectedIndex
                });
        };
        facingControls.Add((perchFacing, p => p.CapriPerchFacingMode));
        panel.Controls.Add(SettingRow("Arah duduk umum",
            "Untuk permukaan selain taskbar/dock. Taskbar dan dock otomatis menghadap tengah layar atau mengikuti pilihan kiri/kanan masing-masing.",
            perchFacing, 86));
        Facing("Arah hadap", p => p.CapriPerchWindowFacing,
            (p, v) => p with { CapriPerchWindowFacing = v });
        Preview("perch-window", "Uji pose acak");
        panel.Controls.Add(TextLine("DUDUK · FILE / ICON DESKTOP", 30, true));
        Number("Offset X ikon", "Minus kiri, plus kanan; mencakup file dan folder di desktop.",
            -200, 200, p => p.CapriPerchIconX, (p, v) => p with { CapriPerchIconX = v });
        Number("Offset Y ikon", "Minus naik, plus turun; agar pose duduk tepat di puncak ikon.",
            -200, 200, p => p.CapriPerchIconY, (p, v) => p with { CapriPerchIconY = v });
        panel.Controls.Add(TextLine("DUDUK · JENDELA FOLDER EXPLORER", 30, true));
        Number("Offset X folder", "Khusus jendela folder File Explorer; ikon folder di desktop memakai offset ikon.",
            -200, 200, p => p.CapriPerchFolderX, (p, v) => p with { CapriPerchFolderX = v });
        Number("Offset Y folder", "Atur ketinggian duduk pada atas jendela folder Explorer.",
            -200, 200, p => p.CapriPerchFolderY, (p, v) => p with { CapriPerchFolderY = v });
        panel.Controls.Add(TextLine("BERBARING · JENDELA", 30, true));
        Number("Offset X", "−200 hingga +200 px; positif ke kanan.",
            -200, 200, p => p.CapriLaydownWindowX, (p, v) => p with { CapriLaydownWindowX = v });
        Number("Offset Y", "−200 hingga +200 px; positif ke bawah.",
            -200, 200, p => p.CapriLaydownWindowY, (p, v) => p with { CapriLaydownWindowY = v });
        Number("Jarak dari ujung (px)", "Batas minimum pusat pose dari ujung kiri/kanan; otomatis diperkecil pada jendela sempit.",
            0, 400, p => p.CapriLaydownWindowInset, (p, v) => p with { CapriLaydownWindowInset = v });
        Facing("Arah hadap", p => p.CapriLaydownWindowFacing,
            (p, v) => p with { CapriLaydownWindowFacing = v });
        Preview("lay-window", "Uji pose acak");
        var reset = new Button {
            Text = "Reset pose", Width = 118, Height = 32,
            FlatStyle = FlatStyle.Flat, BackColor = Surface, ForeColor = Foreground
        };
        reset.Click += (_, _) => {
            setBehavior(getBehavior() with {
                CapriPerchScale = 100, CapriLaydownScale = 100, CapriSleepScale = 100,
                CapriPerchTaskbarX = 0, CapriPerchTaskbarY = 0,
                CapriLaydownTaskbarX = 0, CapriLaydownTaskbarY = 0,
                CapriPerchWindowX = 0, CapriPerchWindowY = 0,
                CapriPerchIconX = 0, CapriPerchIconY = 0,
                CapriPerchFolderX = 0, CapriPerchFolderY = 0,
                CapriPerchWindowEdgeMode = 0, CapriPerchFacingMode = 0,
                CapriPerchTaskbarFacingMode = 0, CapriPerchDockFacingMode = 0,
                CapriLaydownWindowX = 0, CapriLaydownWindowY = 0,
                CapriPerchWindowInset = 100, CapriLaydownWindowInset = 160,
                CapriPerchWindowFacing = 1, CapriLaydownWindowFacing = 1
            });
            syncing = true;
            try {
                foreach (var item in controls) item.Editor.Value = item.Read(getBehavior());
                foreach (var item in facingControls) item.Editor.SelectedIndex = item.Read(getBehavior());
            }
            finally { syncing = false; }
        };
        panel.Controls.Add(SettingRow("Reset kalibrasi", "Skala 100%, offset 0, jarak ujung dan arah kembali default; preferensi lain tetap.", reset, 88));
        Preview("idle", "Akhiri preview");
        return page;
    }

    private Panel BuildRandomEvents()
    {
        var page = NewPage("Random Events");
        var panel = Stack(page);
        var current = getBehavior();
        panel.Controls.Add(TextLine("Capri · Random Events", 38, true));
        panel.Controls.Add(TextLine(
            "Semua efek adalah animasi lokal tanpa tool/LLM/screenshot. Micro glitch idle/duduk memiliki toggle sendiri; event gerak, teleport dan emote lain tetap OFF kecuali master dinyalakan.", 98));
        void Toggle(string label, string description, bool initial,
            Func<BehaviorPreferences, bool, BehaviorPreferences> update)
        {
            var check = new CheckBox {
                Text = "Aktif", Checked = initial,
                AutoSize = true, ForeColor = Foreground,
                BackColor = Surface
            };
            check.CheckedChanged += (_, _) =>
                setBehavior(update(getBehavior(), check.Checked));
            panel.Controls.Add(SettingRow(label, description, check, 82));
        }

        NumericUpDown Number(string label, string description,
            int min, int max, int step, int initial,
            Func<BehaviorPreferences, int, BehaviorPreferences> update)
        {
            var control = new NumericUpDown {
                Minimum = min, Maximum = max, Increment = step,
                Value = Math.Clamp(initial, min, max),
                Width = 135, Height = 30,
                BackColor = Surface, ForeColor = Foreground
            };
            DarkNative(control);
            control.ValueChanged += (_, _) =>
                setBehavior(update(getBehavior(), (int)control.Value));
            panel.Controls.Add(SettingRow(label, description, control, 89));
            return control;
        }

        Toggle("Master random events",
            "Jika OFF, tidak ada langkah, teleport atau emote ambient. Micro glitch memiliki toggle terpisah.",
            current.SceneRandomEvents,
            (p, v) => p with { SceneRandomEvents = v });

        panel.Controls.Add(TextLine("MICRO GLITCH · IDLE & DUDUK", 30, true));
        panel.Controls.Add(TextLine(
            "Independen dari master random events. Hanya memakai klip glitch asli pada idle/perch, tanpa membatalkan physics seat.", 87));
        Toggle("Micro glitch otomatis",
            "Saat aktif, glitch singkat dapat muncul acak ketika Capri idle atau duduk.",
            current.CapriMicroGlitchEnabled,
            (p, v) => p with { CapriMicroGlitchEnabled = v });
        Number("Interval micro glitch (detik)",
            "6–120 detik dengan variasi acak. Tidak ada event lain.",
            6, 120, 1, current.CapriMicroGlitchSeconds,
            (p, v) => p with { CapriMicroGlitchSeconds = v });
        Number("Peluang micro glitch (%)",
            "0% tidak pernah; 100% setiap interval. Default 45%.",
            0, 100, 1, current.CapriMicroGlitchChance,
            (p, v) => p with { CapriMicroGlitchChance = v });
        panel.Controls.Add(TextLine("PELUANG SETIAP EFEK GLITCH", 30, true));
        panel.Controls.Add(TextLine(
            "Bobot setiap efek menentukan peluang muncul dan proporsi pilihan antara glitch normal dan blink glitch. Nilai 0 menonaktifkan variasi itu; keduanya tidak saling menimpa.", 95));
        Number("Idle glitch (%)",
            "Sprite idle_blink_glitch.png saat Capri idle biasa.",
            0, 100, 1, current.CapriIdleGlitchChance,
            (p, v) => p with { CapriIdleGlitchChance = v });
        Number("Floating idle glitch (%)",
            "Sprite idle_blink_glitch.png saat Capri mengambang terkunci.",
            0, 100, 1, current.CapriFloatingGlitchChance,
            (p, v) => p with { CapriFloatingGlitchChance = v });
        Number("Duduk / perch glitch (%)",
            "Sprite perch_glitch.png / *_flipped sesuai arah Capri.",
            0, 100, 1, current.CapriPerchGlitchChance,
            (p, v) => p with { CapriPerchGlitchChance = v });
        Number("Duduk / perch blink glitch (%)",
            "Sprite perch_blink_glitch.png / *_flipped; dipilih secara berbobot bersama perch_glitch.",
            0, 100, 1, current.CapriPerchBlinkGlitchChance,
            (p, v) => p with { CapriPerchBlinkGlitchChance = v });
        Number("Berbaring / laydown glitch (%)",
            "Sprite laydown_glitch.png / *_flipped jika pose tersedia.",
            0, 100, 1, current.CapriLaydownGlitchChance,
            (p, v) => p with { CapriLaydownGlitchChance = v });
        Number("Berbaring / laydown blink glitch (%)",
            "Sprite laydown_blink_glitch.png / *_flipped, khusus saat berbaring.",
            0, 100, 1, current.CapriLaydownBlinkGlitchChance,
            (p, v) => p with { CapriLaydownBlinkGlitchChance = v });
        panel.Controls.Add(TextLine("GLITCH EVENT TAMBAHAN · RANDOM EVENTS", 30, true));
        Number("Peluang glitch timer (%)", "0 = tidak pernah; 100 = setiap kesempatan valid.", 0, 100, 1, current.SceneGlitchChance, (p, v) => p with { SceneGlitchChance = v });
        Toggle("Glitch otomatis",
            "Interval glitch tambahan saat Random Events aktif. Efek memakai sprite native dan tidak melepas floating/perch/laydown.",
            current.SceneIdleGlitchEnabled,
            (p, v) => p with { SceneIdleGlitchEnabled = v });
        Number("Interval glitch (detik)",
            "5–180 detik, dengan variasi ±20%. Contoh 12 detik menghasilkan 10–14 detik.",
            5, 180, 1, current.SceneIdleGlitchSeconds,
            (p, v) => p with { SceneIdleGlitchSeconds = v });

        panel.Controls.Add(TextLine("GERAKAN ACAK · 4 ARAH", 30, true));
        Number("Peluang berjalan (%)", "0 = tidak pernah; 100 = setiap kesempatan valid.", 0, 100, 1, current.SceneMoveChance, (p, v) => p with { SceneMoveChance = v });
        Toggle("Random walking",
            "Kiri, kanan, naik, turun; arah, jarak, dan kecepatan dipilih dalam rentang di bawah.",
            current.SceneRandomMovement,
            (p, v) => p with { SceneRandomMovement = v });
        var minMoveInterval = Number("Jeda gerakan minimum (detik)",
            "Awal rentang waktu acak (15–360 detik).",
            15, 360, 5, current.SceneMoveMinIntervalSeconds,
            (p, v) => p with {
                SceneMoveMinIntervalSeconds = v,
                SceneMoveIntervalSeconds = Math.Max(v, p.SceneMoveIntervalSeconds)
            });
        var maxMoveInterval = Number("Jeda gerakan maksimum (detik)",
            "Waktu aktual diacak antara minimum dan maksimum.",
            15, 360, 5, current.SceneMoveIntervalSeconds,
            (p, v) => p with {
                SceneMoveIntervalSeconds = v,
                SceneMoveMinIntervalSeconds = Math.Min(v, p.SceneMoveMinIntervalSeconds)
            });

        // Keep low/high paired ranges valid even when the user edits one
        // bound before the other. Never silently discard a valid setting.
        var minDistance = Number("Jarak minimum (px)", "40–400 px.",
            40, 400, 10, current.SceneMoveMinDistance,
            (p, v) => p with {
                SceneMoveMinDistance = v,
                SceneMoveMaxDistance = Math.Max(v, p.SceneMoveMaxDistance)
            });
        var maxDistance = Number("Jarak maksimum (px)", "40–400 px.",
            40, 400, 10, current.SceneMoveMaxDistance,
            (p, v) => p with {
                SceneMoveMaxDistance = v,
                SceneMoveMinDistance = Math.Min(v, p.SceneMoveMinDistance)
            });
        var minSpeed = Number("Kecepatan minimum (px/s)", "80–480 px/detik.",
            80, 480, 20, current.SceneMoveMinSpeed,
            (p, v) => p with {
                SceneMoveMinSpeed = v,
                SceneMoveMaxSpeed = Math.Max(v, p.SceneMoveMaxSpeed)
            });
        var maxSpeed = Number("Kecepatan maksimum (px/s)", "80–480 px/detik.",
            80, 480, 20, current.SceneMoveMaxSpeed,
            (p, v) => p with {
                SceneMoveMaxSpeed = v,
                SceneMoveMinSpeed = Math.Min(v, p.SceneMoveMinSpeed)
            });

        // If the minimum is raised beyond its maximum, the validated JSON
        // increases the maximum too (and vice versa). Keep both UI values
        // synchronized so the displayed pair always matches the real prefs.
        bool syncingRanges = false;
        void SyncRanges(object? _, EventArgs __)
        {
            if (syncingRanges) return;
            syncingRanges = true;
            try
            {
                var p = getBehavior();
                minMoveInterval.Value = p.SceneMoveMinIntervalSeconds;
                maxMoveInterval.Value = p.SceneMoveIntervalSeconds;
                minDistance.Value = p.SceneMoveMinDistance;
                maxDistance.Value = p.SceneMoveMaxDistance;
                minSpeed.Value = p.SceneMoveMinSpeed;
                maxSpeed.Value = p.SceneMoveMaxSpeed;
            }
            finally { syncingRanges = false; }
        }
        minMoveInterval.ValueChanged += SyncRanges;
        maxMoveInterval.ValueChanged += SyncRanges;
        minDistance.ValueChanged += SyncRanges;
        maxDistance.ValueChanged += SyncRanges;
        minSpeed.ValueChanged += SyncRanges;
        maxSpeed.ValueChanged += SyncRanges;

        panel.Controls.Add(TextLine("PERUBAHAN ARAH HADAP", 30, true));
        Number("Peluang berbalik (%)", "0 = tidak pernah; 100 = setiap kesempatan valid.", 0, 100, 1, current.SceneTurnChance, (p, v) => p with { SceneTurnChance = v });
        Toggle("Random turn kiri / kanan",
            "Hanya saat Capri idle melayang (floating lock). Tidak berputar ketika duduk, berbaring, jatuh, berjalan, atau berdiri di permukaan.",
            current.SceneRandomTurn,
            (p, v) => p with { SceneRandomTurn = v });
        Number("Interval random turn (detik)",
            "10–360 detik. Peluang diuji hanya saat idle melayang; tidak mengganggu seat, drag, atau teleport.",
            10, 360, 5, current.SceneTurnIntervalSeconds,
            (p, v) => p with { SceneTurnIntervalSeconds = v });

        panel.Controls.Add(TextLine("EMOTE, PERCH & TELEPORT", 30, true));
        Number("Interval emote (detik)", "30–360 detik untuk tidur, menari, duduk atau berbaring.",
            30, 360, 15, current.SceneIntervalSeconds,
            (p, v) => p with { SceneIntervalSeconds = v });
        Toggle("Teleport acak",
            "Default OFF. Teleport memakai FX Capri yang dipilih, lalu berpindah "
            + "ke permukaan atau layar yang dipilih secara acak.",
            current.SceneRandomTeleport,
            (p, v) => p with { SceneRandomTeleport = v });
        panel.Controls.Add(TextLine("TUJUAN TELEPORT ACAK", 30, true));
        Toggle("Jendela aplikasi acak",
            "Capri dapat teleport langsung duduk atau berbaring di bagian atas jendela "
            + "yang valid. Hanya membaca batas jendela, tanpa konten layar.",
            current.SceneWindowPerch && current.SceneTeleportToWindows,
            (p, v) => p with {
                SceneWindowPerch = v, SceneTeleportToWindows = v
            });
        Toggle("Taskbar",
            "Capri dapat mendarat duduk atau berbaring di atas taskbar.",
            current.SceneTeleportToTaskbar,
            (p, v) => p with { SceneTeleportToTaskbar = v });
        Toggle("Semua monitor",
            "Pilih monitor tujuan acak dari seluruh layar aktif. "
            + "Jika OFF, gunakan monitor tempat Capri sekarang.",
            current.SceneTeleportAllMonitors,
            (p, v) => p with { SceneTeleportAllMonitors = v });
        panel.Controls.Add(TextLine(
            "Jika tidak ditemukan permukaan yang valid, Capri memilih "
            + "posisi bebas dan mengambang. Floating menggunakan idle "
            + "dengan gravity lock, bukan sprite duduk di udara.", 100));
        panel.Controls.Add(TextLine("BOBOT EVENT ACAK", 30, true));
        panel.Controls.Add(TextLine("Bobot relatif 0–100, bukan persentase langsung. 0 menonaktifkan pilihan; bobot aktif dinormalisasi. Jika semua 0, hasil idle.", 90));
        Number("Lewati event / Idle", "Bobot 0–100.", 0, 100, 1, current.SceneWeightIdle, (p, v) => p with { SceneWeightIdle = v });
        Number("Glitch", "Bobot 0–100.", 0, 100, 1, current.SceneWeightGlitch, (p, v) => p with { SceneWeightGlitch = v });
        Number("Menari", "Bobot 0–100.", 0, 100, 1, current.SceneWeightDance, (p, v) => p with { SceneWeightDance = v });
        Number("Tidur", "Bobot 0–100.", 0, 100, 1, current.SceneWeightSleep, (p, v) => p with { SceneWeightSleep = v });
        Number("Duduk", "Bobot 0–100.", 0, 100, 1, current.SceneWeightPerch, (p, v) => p with { SceneWeightPerch = v });
        Number("Berbaring", "Bobot 0–100.", 0, 100, 1, current.SceneWeightLaydown, (p, v) => p with { SceneWeightLaydown = v });
        Number("Teleport", "Bobot 0–100.", 0, 100, 1, current.SceneWeightTeleport, (p, v) => p with { SceneWeightTeleport = v });
        panel.Controls.Add(TextLine("BOBOT EVENT SETELAH TELEPORT", 30, true));
        panel.Controls.Add(TextLine("Bobot relatif 0–100, bukan persentase langsung. 0 menonaktifkan pilihan; bobot aktif dinormalisasi. Jika semua 0, hasil idle.", 90));
        Number("Idle", "Bobot 0–100; posisi bebas dengan gravitasi.", 0, 100, 1,
            current.SceneLandingIdle, (p, v) => p with { SceneLandingIdle = v });
        Number("Floating", "Bobot 0–100; posisi acak dan langsung melayang terkunci.",
            0, 100, 1, current.SceneLandingFloating,
            (p, v) => p with { SceneLandingFloating = v });
        Number("Glitch", "Bobot 0–100.", 0, 100, 1, current.SceneLandingGlitch, (p, v) => p with { SceneLandingGlitch = v });
        Number("Menari", "Bobot 0–100.", 0, 100, 1, current.SceneLandingDance, (p, v) => p with { SceneLandingDance = v });
        Number("Tidur", "Bobot 0–100.", 0, 100, 1, current.SceneLandingSleep, (p, v) => p with { SceneLandingSleep = v });
        Number("Duduk", "Bobot 0–100; jendela atau taskbar valid.",
            0, 100, 1, current.SceneLandingPerch, (p, v) => p with { SceneLandingPerch = v });
        Number("Berbaring", "Bobot 0–100; jendela atau taskbar valid.",
            0, 100, 1, current.SceneLandingLaydown, (p, v) => p with { SceneLandingLaydown = v });
        panel.Controls.Add(TextLine("DURASI POSE", 30, true));
        Number("Tidur / Sleep (detik)",
            "5–600 detik. Berlaku untuk emote manual dan event acak.",
            5, 600, 5, current.SceneSleepSeconds,
            (p, v) => p with { SceneSleepSeconds = v });
        Number("Duduk / Perch (detik)",
            "5–600 detik; berlaku juga untuk duduk di atas jendela dan taskbar.",
            5, 600, 5, current.ScenePerchSeconds,
            (p, v) => p with { ScenePerchSeconds = v });
        Number("Berbaring / Laydown (detik)",
            "5–600 detik. Sesudah selesai kembali ke pose biasa.",
            5, 600, 5, current.SceneLaydownSeconds,
            (p, v) => p with { SceneLaydownSeconds = v });
        panel.Controls.Add(TextLine(
            "Event otomatis melewati kesempatan jika sedang voice, drag, recall, chat/settings terbuka atau sedang beremote. Model selain Capri Desktop tidak menerima random event ini.", 98));
        return page;
    }

    private Panel BuildBehavior()
    {
        var page = NewPage("Behavior");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Expression & Event Rules", 42, true));
        panel.Controls.Add(TextLine(
            "Tentukan event yang boleh memicu ekspresi. Tidak mengubah mikrofon, pemrosesan AI, izin tools, maupun voice.", 82));

        var modes = new[] { "events", "adaptive-preview" };
        var current = getBehavior();
        var mode = MakeChoice(new[] {
            "Event Rules · stabil (direkomendasikan)",
            "Adaptive Preview · state-aware (belum AI)"
        }, Array.IndexOf(modes, current.ExpressionMode));
        mode.SelectedIndexChanged += (_, _) =>
        {
            if (mode.SelectedIndex >= 0)
                setBehavior(getBehavior() with { ExpressionMode = modes[mode.SelectedIndex] });
        };
        panel.Controls.Add(SettingRow("Mode ekspresi",
            "Adaptive Preview saat ini tetap menggunakan aturan event; inferensi kontekstual belum aktif.",
            mode, 98));

        void Toggle(string label, string description, bool value,
            Func<BehaviorPreferences, bool, BehaviorPreferences> update)
        {
            var check = new CheckBox {
                Text = "Aktif", Checked = value, AutoSize = true,
                ForeColor = Foreground, BackColor = Surface
            };
            check.CheckedChanged += (_, _) =>
                setBehavior(update(getBehavior(), check.Checked));
            panel.Controls.Add(SettingRow(label, description, check, 86));
        }

        Toggle("Master reaksi", "Mengizinkan reaksi sementara karena interaksi lokal.",
            current.EnableReactions, (p, v) => p with { EnableReactions = v });
        panel.Controls.Add(TextLine("EVENT INTERAKSI", 30, true));
        Toggle("Klik avatar", "Klik singkat menampilkan surprised/grin.",
            current.EnableClickReactions, (p, v) => p with { EnableClickReactions = v });
        Toggle("Panggil avatar", "Saat karakter dipanggil dari dock.",
            current.OnSummoned, (p, v) => p with { OnSummoned = v });
        Toggle("Chat dibuka", "Saat membuka panel chat.",
            current.OnChatOpened, (p, v) => p with { OnChatOpened = v });
        Toggle("Ganti model visual", "Setelah mengganti karakter aktif.",
            current.OnModelSwitched, (p, v) => p with { OnModelSwitched = v });
        panel.Controls.Add(TextLine("EVENT VOICE", 30, true));
        Toggle("F9 · Recording", "Ekspresi attentive saat merekam.",
            current.OnRecording, (p, v) => p with { OnRecording = v });
        Toggle("Processing", "Ekspresi thinking saat memproses.",
            current.OnProcessing, (p, v) => p with { OnProcessing = v });
        Toggle("Confirmation", "Ekspresi concerned/confused saat konfirmasi.",
            current.OnConfirming, (p, v) => p with { OnConfirming = v });
        Toggle("Speaking", "Ekspresi attentive; audio dan mouth sprite tetap berjalan.",
            current.OnSpeaking, (p, v) => p with { OnSpeaking = v });
        panel.Controls.Add(TextLine("IDLE", 30, true));
        Toggle("Blink", "Kedipan saat idle; berhenti pada Static Mode.",
            current.EnableBlink, (p, v) => p with { EnableBlink = v });
        panel.Controls.Add(TextLine(
            "Prioritas Voice > event interaksi > Idle. Capri Desktop menggunakan sprite animasi asli; CapriCore menggunakan PNG ekspresi statis.", 92));
        panel.Controls.Add(TextLine(
            "Adaptive Preview menyiapkan pengaturan untuk AI kontekstual nanti. Saat ini belum menganalisis emosi teks atau mengaktifkan model tambahan.", 92));
        return page;
    }

    private Panel BuildDock()
    {
        var page = NewPage("Desktop Dock");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Desktop Dock", 38, true));
        panel.Controls.Add(TextLine("Menu independen dari karakter. Klik kiri Menu untuk Settings, klik kanan untuk chat.", 52));
        var themes = new[] { "dark", "light", "violet", "glass", "capricorn", "cyberchip" };
        var theme = MakeChoice(new[] { "Midnight", "Light", "Violet", "Graphite", "Capricorn Inspired", "Cyberchip" }, Array.IndexOf(themes, getDock().Theme));
        theme.SelectedIndexChanged += (_, _) => { if (theme.SelectedIndex >= 0) setDock(getDock() with { Theme = themes[theme.SelectedIndex] }); };
        panel.Controls.Add(SettingRow("Tema / desain",
            "Capricorn: pink & crimson. Cyberchip: cyan & teal, tanpa aksen pink.",
            theme, 96));
        var orientations = new[] { "horizontal", "vertical" };
        var orientation = MakeChoice(new[] { "Horizontal", "Vertical" }, Array.IndexOf(orientations, getDock().Orientation));
        orientation.SelectedIndexChanged += (_, _) => { if (orientation.SelectedIndex >= 0) setDock(getDock() with { Orientation = orientations[orientation.SelectedIndex] }); };
        panel.Controls.Add(SettingRow("Orientasi",
            "Urutan kontrol tetap sama dalam Horizontal maupun Vertical.", orientation, 78));
        var directions = new[] { "bottom-to-top", "top-to-bottom", "stacked" };
        var direction = MakeChoice(
            new[] { "Bawah → Atas (-90°)", "Atas → Bawah (+90°)",
                    "Huruf ke bawah (C / a / p / r / i)" },
            Array.IndexOf(directions, getDock().VerticalTextDirection));
        direction.SelectedIndexChanged += (_, _) =>
        {
            if (direction.SelectedIndex >= 0)
                setDock(getDock() with {
                    VerticalTextDirection = directions[direction.SelectedIndex]
                });
        };
        panel.Controls.Add(SettingRow("Arah teks vertikal",
            "Putar teks atau susun tiap huruf rapat ke bawah.", direction, 92));
        var initial = getDock().Collapsed ? 2 : getDock().Compact ? 1 : 0;
        var layoutMode = MakeChoice(new[] {
            "Normal · nama & seluruh tombol",
            "Compact · tanpa nama, tombol lengkap",
            "Collapsed · hanya tombol expand"
        },initial);
        layoutMode.SelectedIndexChanged += (_, _) => {
            if (layoutMode.SelectedIndex < 0) return;
            setDock(getDock() with {
                Compact = layoutMode.SelectedIndex == 1 ||
                          (layoutMode.SelectedIndex == 2 && getDock().Compact),
                Collapsed = layoutMode.SelectedIndex == 2
            });
        };
        panel.Controls.Add(SettingRow("Tampilan dock",
            "Compact seperti referensi. Minus pada dock tetap untuk minimize.",layoutMode,96));
        panel.Controls.Add(TextLine("Klik kanan tombol minus/plus pada dock untuk berpindah Normal ↔ Compact. Klik kiri untuk minimize/expand.",60));
        var scale = new NumericUpDown { Minimum = 70, Maximum = 180, Increment = 5, Value = getDock().ScalePercent,
            BackColor = Surface, ForeColor = Foreground, BorderStyle = BorderStyle.FixedSingle, Width = 110 };
        DarkNative(scale);
        var sizes = new[] { 85, 100, 120, 140 };
        int SizeIndex() { int i = Array.IndexOf(sizes, (int)scale.Value); return i >= 0 ? i : 4; }
        var sizePreset = MakeChoice(new[] { "Small · 85%", "Medium · 100%", "Large · 120%", "XL · 140%", "Custom" }, SizeIndex());
        sizePreset.SelectedIndexChanged += (_, _) => { if (sizePreset.SelectedIndex >= 0 && sizePreset.SelectedIndex < sizes.Length) scale.Value = sizes[sizePreset.SelectedIndex]; };
        scale.ValueChanged += (_, _) => {
            sizePreset.SelectedIndex = SizeIndex();
            setDock(getDock() with { ScalePercent = (int)scale.Value });
        };
        panel.Controls.Add(SettingRow("Preset ukuran", "Pilih ukuran cepat atau Custom.", sizePreset, 72));
        panel.Controls.Add(SettingRow("Skala dock (%)", "70–180%. Berlaku juga pada dock minimized.", scale, 82));
        var opacity = new NumericUpDown { Minimum = 5, Maximum = 100, Increment = 5, Value = getDock().OpacityPercent,
            BackColor = Surface, ForeColor = Foreground, BorderStyle = BorderStyle.FixedSingle, Width = 110 };
        DarkNative(opacity);
        opacity.ValueChanged += (_, _) => setDock(getDock() with { OpacityPercent = (int)opacity.Value });
        panel.Controls.Add(SettingRow("Opacity normal (%)", "5–100%. Pada 5%, Dock sangat transparan.", opacity, 72));
        var dimOpacity = new NumericUpDown { Minimum = 5, Maximum = 100, Increment = 5,
            Value = getDock().DimOpacityPercent, BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle, Width = 110 };
        DarkNative(dimOpacity);
        dimOpacity.ValueChanged += (_, _) => setDock(getDock() with { DimOpacityPercent = (int)dimOpacity.Value });
        panel.Controls.Add(SettingRow("Opacity redup (%)", "5–100%. Klik kanan grip geser dock untuk beralih antara normal dan redup.", dimOpacity, 92));
        var glows = new[] { "off", "low", "medium", "high" };
        var glow = MakeChoice(new[] { "Off", "Low", "Medium", "High" }, Array.IndexOf(glows, getDock().Glow));
        glow.SelectedIndexChanged += (_, _) => { if (glow.SelectedIndex >= 0) setDock(getDock() with { Glow = glows[glow.SelectedIndex] }); };
        panel.Controls.Add(SettingRow("Highlight hover", "Intensitas garis aksen saat pointer di tombol.", glow, 82));
        void Toggle(string label, string detail, bool initial, Action<bool> change)
        {
            var box = new CheckBox { Text = "Aktif", Checked = initial, ForeColor = Foreground, BackColor = Surface, AutoSize = true };
            box.CheckedChanged += (_, _) => change(box.Checked);
            panel.Controls.Add(SettingRow(label, detail, box, 78));
        }
        Toggle("Dock modular Capri",
            "Klik nama Capri untuk ganti mode. Di mode Chatbox, kedua klik buka/tutup. Klik kanan membuka dengan awalan Capri.",
            getDock().Modular,
            v=>setDock(getDock() with {Modular=v}));
        Toggle("Panel musik","Media lokal Windows; panel muncul di atas Dock. Tidak membaca tab atau mengirim judul ke model.",getDock().MusicEnabled,
            v=>setDock(getDock() with {MusicEnabled=v}));
        Toggle("Buka panel saat musik mulai", "Panel terbuka di awal sesi. Setelah diciutkan, panel tetap kecil saat lagu berganti.",
            getDock().MusicAutoExpand, v=>setDock(getDock() with {MusicAutoExpand=v}));
        Toggle("Ciutkan panel saat musik dijeda", "Panel bisa dibuka kembali dengan tombol musik.",
            getDock().MusicCollapsePaused, v=>setDock(getDock() with {MusicCollapsePaused=v}));
        Toggle("Deteksi Spotify","Baca sesi media Spotify yang dilaporkan Windows.",getDock().MusicSpotify,
            v=>setDock(getDock() with {MusicSpotify=v}));
        Toggle("Deteksi media browser","YouTube dan media browser lain bila dipublikasikan ke Windows.",getDock().MusicBrowser,
            v=>setDock(getDock() with {MusicBrowser=v}));
        Toggle("Deteksi media aplikasi lain","Baca sesi media aplikasi lain yang dipublikasikan ke Windows; tanpa membaca browser atau merekam audio.",getDock().MusicOther,
            v=>setDock(getDock() with {MusicOther=v}));
        Toggle("Capri menikmati musik","Perch music atau floating sway saat media terdeteksi bermain; aktivitas lain tetap prioritas.",getDock().MusicAvatarEnjoyment,
            v=>setDock(getDock() with {MusicAvatarEnjoyment=v}));
        Toggle("Efek not musik Capri","Empat gambar lokal muncul di sekitar kepala; tanpa audio tambahan.",getDock().MusicAvatarNotes,
            v=>setDock(getDock() with {MusicAvatarNotes=v}));
        Toggle("Tampilkan judul / artis","Metadata media lokal saja; OFF menyembunyikan judul dan artis.",getDock().MusicShowTitle,
            v=>setDock(getDock() with {MusicShowTitle=v}));
        Toggle("Nama model", "Tampilkan nama karakter aktif di dock.", getDock().ShowName,
            v => setDock(getDock() with { ShowName = v }));
        var nameModes = new[] { "first-word", "full", "custom" };
        var nameChoice = MakeChoice(new[] {
            "Kata pertama (default · Capri)", "Nama lengkap (Capri Desktop)",
            "Nama sendiri (rename)"
        }, Array.IndexOf(nameModes,getDock().NameMode));
        nameChoice.SelectedIndexChanged += (_, _) =>
        {
            if (nameChoice.SelectedIndex >= 0)
                setDock(getDock() with { NameMode = nameModes[nameChoice.SelectedIndex] });
        };
        panel.Controls.Add(SettingRow("Aturan nama dock",
            "Hanya label visual, tidak mengubah AI, voice atau karakter.",
            nameChoice, 94));
        var customName = new TextBox {
            Text = getDock().CustomName, MaxLength = 32,
            BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle, Width = 200
        };
        DarkNative(customName);
        customName.TextChanged += (_, _) =>
        {
            var value = customName.Text.Trim();
            if (DockPreferences.ValidCustomName(value))
                setDock(getDock() with { CustomName = value });
        };
        panel.Controls.Add(SettingRow("Rename nama dock",
            "Untuk Nama sendiri. 1–32 huruf/angka dan spasi.",
            customName, 82));
        panel.Controls.Add(TextLine(
            "Nama kosong akan menggunakan kata pertama. Nama custom tidak mengubah personality atau memory AI.",
            64));
        var spawnSides = new[] { "auto", "top", "bottom", "left", "right" };
        var spawn = MakeChoice(new[] {
            "Otomatis (horizontal atas, vertikal kiri)", "Atas dock",
            "Bawah dock", "Kiri dock", "Kanan dock"
        }, Array.IndexOf(spawnSides, getDock().SpawnSide));
        spawn.SelectedIndexChanged += (_, _) =>
        {
            if (spawn.SelectedIndex >= 0)
                setDock(getDock() with { SpawnSide = spawnSides[spawn.SelectedIndex] });
        };
        panel.Controls.Add(SettingRow("Area spawn avatar",
            "Jika sisi pilihan tidak muat, sistem mencari sisi aman.",
            spawn, 98));
        Toggle("Indikator status", "Tampilkan titik status voice.", getDock().ShowStatus,
            v => setDock(getDock() with { ShowStatus = v }));
        Toggle("Kunci posisi", "Mencegah dock tergeser secara tidak sengaja.", getDock().LockPosition,
            v => setDock(getDock() with { LockPosition = v }));
        Toggle("Selalu di atas", "Khusus dock, terpisah dari avatar.", getDock().TopMost,
            v => setDock(getDock() with { TopMost = v }));
        Toggle("Avatar saat startup", "Jika mati, hanya dock yang terlihat saat mulai.", getDock().StartVisible,
            v => setDock(getDock() with { StartVisible = v }));
        var modes = new[] { "recall-hide", "toggle" };
        var summon = MakeChoice(new[] { "Panggil dulu, lalu sembunyikan", "Langsung tampil / sembunyi" }, Array.IndexOf(modes, getDock().SummonMode));
        summon.SelectedIndexChanged += (_, _) => { if (summon.SelectedIndex >= 0) setDock(getDock() with { SummonMode = modes[summon.SelectedIndex] }); };
        panel.Controls.Add(SettingRow("Tombol panggil", "Panggil avatar ke atas dock atau sembunyikan.", summon, 90));
        panel.Controls.Add(MakeButton("Reset posisi dock & panggil avatar", (_, _) => resetDock()));
        panel.Controls.Add(TextLine(
            "Vertical memakai shell, urutan tombol dan aksen yang konsisten dengan Horizontal. Nama diputar dan dock tetap ramping. Pengaturan tersimpan otomatis.",
            90));
        return page;
    }

    private Panel BuildTeleportFx()
    {
        var page = NewPage("Teleport FX");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Teleport & Ribbons", 34, true));
        panel.Controls.Add(TextLine("Efek untuk dock, recall, dan random teleport Capri. Random teleport tidak dibatasi cakupan summon/hide/recall. " +
            "Perubahan disimpan otomatis; pengaturan Capri Desktop terpisah dari Satou.", 70));
        panel.Controls.Add(TextLine("TELEPORT FX · PROFILES", 30, true));
        panel.Controls.Add(TextLine(
            "Efek procedurally drawn antara karakter dan tombol panggil. Tidak menambah aset, suara atau izin akses.", 67));
        Action? refreshFxSwatches = null;
        if (SettingsPackId != "capri-desktop")
        {
            // Other packs should not offer Capri Ribbons/Capri Glitch:
            // those are Capri Desktop-exclusive renderer choices.
            var effectStyles = new[] {
                "off", "fade", "electric", "glitch", "electric-glitch"
            };
            var effectLabels = new[] {
                "Off · instan", "Minimal fade",
                "Electric link · listrik ke dock",
                "Glitch teleport · pixel distortion",
                "Electric + Glitch · hybrid"
            };
            int chosen = Array.IndexOf(effectStyles,
                getBehavior().TransitOtherStyle);
            var otherFx = MakeChoice(effectLabels, Math.Max(0, chosen));
            otherFx.SelectedIndexChanged += (_, _) =>
            {
                if (otherFx.SelectedIndex < 0) return;
                setBehavior(DockTransitPolicy.WithStyle(getBehavior(),
                    "other", effectStyles[otherFx.SelectedIndex]));
                refreshFxSwatches?.Invoke();
            };
            panel.Controls.Add(SettingRow("Efek teleport",
                "Efek untuk Satou atau CapriCore. Capri Ribbons hanya ada pada Capri Desktop.",
                otherFx, 94));
        }
        if (SettingsPackId == "capri-desktop")
        {
            panel.Controls.Add(TextLine("CAPRI DESKTOP · RECALL & RIBBONS", 30, true));
            AddCapriTransitEditor(panel);
            AddCapriRecallLandingControl(panel);
            AddCapriRibbonControls(panel);
            AddCapriTransitPreview(panel);
        }

        var scopes = new[] { "all", "summon-hide", "recall" };
        var scope = MakeChoice(new[] {
            "Semua · summon, hide dan recall",
            "Summon + hide saja", "Recall saja"
        }, Array.IndexOf(scopes, getBehavior().TransitScope));
        scope.SelectedIndexChanged += (_, _) =>
        {
            if (scope.SelectedIndex >= 0)
                setBehavior(getBehavior() with {
                    TransitScope = scopes[scope.SelectedIndex]
                });
        };
        panel.Controls.Add(SettingRow("Berlaku untuk",
            "Cakupan ini hanya untuk summon/hide/recall dock. Random teleport Capri selalu menggunakan efek Capri terpilih pada Teleport FX.",
            scope, 90));

        var fxSpeeds = new[] { "fast", "normal", "dramatic" };
        var speedFx = MakeChoice(new[] {
            "Fast · 140 ms", "Normal · 360 ms", "Dramatic · 800 ms"
        }, Array.IndexOf(fxSpeeds, getBehavior().TransitSpeed));
        // A custom duration fully overrides the preset. Disable the preset
        // control instead of displaying two competing active choices.
        speedFx.Enabled = getBehavior().TransitCustomDurationMs == 0;
        speedFx.SelectedIndexChanged += (_, _) =>
        {
            if (speedFx.Enabled && speedFx.SelectedIndex >= 0 &&
                getBehavior().TransitCustomDurationMs == 0)
                setBehavior(getBehavior() with {
                    TransitSpeed = fxSpeeds[speedFx.SelectedIndex]
                });
        };
        panel.Controls.Add(SettingRow("Durasi teleport",
            "Fast memotong animasi lama menjadi fade singkat; Normal/Dramatic dapat memakai 12 frame Classic. Eco sedikit lebih lama.",
            speedFx, 92));

        var fxIntensities = new[] { "low", "medium", "high" };
        var intensity = MakeChoice(new[] {
            "Low · hemat efek", "Medium", "High · spark lebih banyak"
        }, Array.IndexOf(fxIntensities, getBehavior().TransitIntensity));
        intensity.SelectedIndexChanged += (_, _) =>
        {
            if (intensity.SelectedIndex >= 0)
                setBehavior(getBehavior() with {
                    TransitIntensity = fxIntensities[intensity.SelectedIndex]
                });
        };
        panel.Controls.Add(SettingRow("Intensitas",
            "Mengatur densitas efek; Static Mode tetap mematikan animasi.",
            intensity, 90));


        panel.Controls.Add(TextLine("DETAIL FX & WARNA", 32, true));
        panel.Controls.Add(TextLine(
            "Warna berlaku untuk Electric, Glitch, Hybrid, Capri Glitch dan Capri Ribbons. Semua perubahan tersimpan otomatis; uji pada teleport berikutnya.", 74));

        void ColorSetting(string label, string detail,
            Func<BehaviorPreferences, string> readColor,
            Func<BehaviorPreferences, string, BehaviorPreferences> writeColor,
            Func<Color> fallback)
        {
            var area = new FlowLayoutPanel {
                Width = 256, Height = 36, WrapContents = false,
                BackColor = Surface, Margin = Padding.Empty
            };
            var pick = new Button {
                Width = 170, Height = 32, FlatStyle = FlatStyle.Flat,
                Margin = new Padding(0, 0, 4, 0), Cursor = Cursors.Hand
            };
            var auto = new Button {
                Text = "Auto", Width = 66, Height = 32,
                BackColor = Background, ForeColor = Foreground,
                FlatStyle = FlatStyle.Flat, Margin = Padding.Empty,
                Cursor = Cursors.Hand
            };
            pick.FlatAppearance.BorderColor = Border;
            auto.FlatAppearance.BorderColor = Border;
            void Refresh()
            {
                var setting = readColor(getBehavior());
                var color = DockTransitPolicy.ResolveColor(setting, fallback());
                pick.BackColor = color;
                pick.ForeColor = (color.R * 299 + color.G * 587 +
                    color.B * 114) / 1000 > 145 ? Color.Black : Color.White;
                pick.Text = setting == "auto" ? "Pilih warna…" : setting;
            }
            pick.Click += (_, _) => {
                using var picker = new ColorDialog {
                    Color = DockTransitPolicy.ResolveColor(
                        readColor(getBehavior()), fallback()),
                    FullOpen = true, AllowFullOpen = true,
                    SolidColorOnly = true
                };
                if (picker.ShowDialog(this) != DialogResult.OK) return;
                string hex = $"#{picker.Color.R:X2}{picker.Color.G:X2}{picker.Color.B:X2}";
                setBehavior(writeColor(getBehavior(), hex));
                Refresh();
            };
            auto.Click += (_, _) => {
                setBehavior(writeColor(getBehavior(), "auto"));
                Refresh();
            };
            area.Controls.Add(pick);
            area.Controls.Add(auto);
            Refresh();
            refreshFxSwatches += Refresh;
            panel.Controls.Add(SettingRow(label, detail, area, 82));
        }

        (Color Primary, Color Secondary) AutoFxColors()
        {
            var style = getPack() == "capri-desktop"
                ? getBehavior().TransitCapriStyle
                : getBehavior().TransitOtherStyle;
            return DockTransitPolicy.Palette(getPack(), style: style);
        }
        ColorSetting("Warna listrik utama",
            "Auto memakai warna pack; pilih warna bebas atau reset Auto.",
            p => p.TransitPrimaryColor,
            (p, hex) => p with { TransitPrimaryColor = hex },
            () => AutoFxColors().Primary);
        ColorSetting("Warna aksen / glitch",
            "Warna garis inti, pixel split, dan burst. Auto sesuai pack.",
            p => p.TransitSecondaryColor,
            (p, hex) => p with { TransitSecondaryColor = hex },
            () => AutoFxColors().Secondary);

        var patterns = new[] { "clean", "jagged", "fractured", "chaotic" };
        var patternControl = MakeChoice(new[] {
            "Clean · garis tenang", "Jagged · zig-zag",
            "Fractured · cabang terputus", "Chaotic · bentuk abstrak"
        }, Array.IndexOf(patterns, getBehavior().TransitLinePattern));
        patternControl.SelectedIndexChanged += (_, _) => {
            if (patternControl.SelectedIndex >= 0)
                setBehavior(getBehavior() with {
                    TransitLinePattern = patterns[patternControl.SelectedIndex]
                });
        };
        panel.Controls.Add(SettingRow("Bentuk garis listrik",
            "Pilih garis rapi, zig-zag, pecahan, atau abstrak.", patternControl, 90));

        void FxNumber(string name, string detail, int min, int max,
            int current, Func<BehaviorPreferences, int, BehaviorPreferences> change,
            int step = 1)
        {
            var numeric = new NumericUpDown {
                Minimum = min, Maximum = max, Value = Math.Clamp(current, min, max),
                Increment = step, Width = 220, Height = 30,
                BackColor = Surface, ForeColor = Foreground,
                BorderStyle = BorderStyle.FixedSingle,
                TextAlign = HorizontalAlignment.Center
            };
            DarkNative(numeric);
            numeric.ValueChanged += (_, _) =>
                setBehavior(change(getBehavior(), (int)numeric.Value));
            panel.Controls.Add(SettingRow(name, detail, numeric, 78));
        }

        FxNumber("Jumlah garis", "1–6 garis. Intensitas High menambah arc.",
            1, 6, getBehavior().TransitLineCount,
            (p, n) => p with { TransitLineCount = n });
        FxNumber("Ketebalan garis", "1–6 px, glow mengikuti ukuran.",
            1, 6, getBehavior().TransitLineWidth,
            (p, n) => p with { TransitLineWidth = n });
        FxNumber("Abstraksi / jitter", "0–100. Makin besar, garis makin liar.",
            0, 100, getBehavior().TransitJitter,
            (p, n) => p with { TransitJitter = n }, 5);
        FxNumber("Distorsi glitch", "0–100. Mengatur pecahan piksel dan scan line.",
            0, 100, getBehavior().TransitGlitchStrength,
            (p, n) => p with { TransitGlitchStrength = n }, 5);

        var burstCheck = new CheckBox {
            Text = "Aktifkan burst kecil", AutoSize = true,
            Checked = getBehavior().TransitShowBurst,
            BackColor = Surface, ForeColor = Foreground
        };
        burstCheck.CheckedChanged += (_, _) =>
            setBehavior(getBehavior() with { TransitShowBurst = burstCheck.Checked });
        panel.Controls.Add(SettingRow("Cahaya titik awal/akhir",
            "Halo kecil pada avatar dan tombol; tidak ada white-flash layar.",
            burstCheck, 83));

        var customEnabled = new CheckBox {
            Text = "Custom", Width = 92, AutoSize = false, Height = 30,
            Checked = getBehavior().TransitCustomDurationMs > 0,
            BackColor = Surface, ForeColor = Foreground,
            Margin = new Padding(0, 4, 4, 0)
        };
        var customValue = new NumericUpDown {
            Minimum = 100, Maximum = 1800, Increment = 20,
            Value = getBehavior().TransitCustomDurationMs > 0
                ? getBehavior().TransitCustomDurationMs : 400,
            Width = 110, Height = 30,
            Enabled = customEnabled.Checked,
            BackColor = Surface, ForeColor = Foreground,
            TextAlign = HorizontalAlignment.Center,
            Margin = Padding.Empty
        };
        DarkNative(customValue);
        var customPanel = new FlowLayoutPanel {
            Width = 250, Height = 36, WrapContents = false,
            BackColor = Surface, Margin = Padding.Empty
        };
        customPanel.Controls.Add(customEnabled);
        customPanel.Controls.Add(customValue);
        customEnabled.CheckedChanged += (_, _) => {
            customValue.Enabled = customEnabled.Checked;
            speedFx.Enabled = !customEnabled.Checked;
            setBehavior(getBehavior() with {
                TransitCustomDurationMs = customEnabled.Checked
                    ? (int)customValue.Value : 0
            });
        };
        customValue.ValueChanged += (_, _) => {
            if (customEnabled.Checked)
                setBehavior(getBehavior() with {
                    TransitCustomDurationMs = (int)customValue.Value
                });
        };
        panel.Controls.Add(SettingRow("Durasi custom (ms)",
            "100–1800 ms. Jika aktif, dropdown Fast/Normal/Dramatic dinonaktifkan.",
            customPanel, 94));


        return page;
    }

    private Panel BuildAppearance()
    {
        var page = NewPage("Appearance");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Appearance", 38, true));
        bool managedCharacter = Environment.GetEnvironmentVariable("SATOU_VISUAL_EVENTS_STDIN") == "1" &&
            (Environment.GetEnvironmentVariable("SATOU_MANAGED_CHARACTER") is "satou" or "capri");
        panel.Controls.Add(TextLine(
            managedCharacter
                ? "Ganti karakter saat idle. AI, suara, avatar dan konteks aktif mengikuti pilihan."
                : "Ubah profil, ukuran dan aset karakter tanpa mengganti AI atau voice.", 50));
        panel.Controls.Add(TextLine("Model visual", 28, true));
        var packChoice = new ComboBox
        {
            DropDownStyle = ComboBoxStyle.DropDownList, Height = 32,
            FlatStyle = FlatStyle.Flat, BackColor = Surface, ForeColor = Foreground,
        };
        DarkNative(packChoice);
        packChoice.Enabled = !managedCharacter;
        string NoteFor(string id) => id switch
        {
            "capri-desktop" => "Capri Desktop (utama): sprite animasi asli. Credit: lachydotmcg/capri-desktop; nonkomersial.",
            "capri-core" => "CapriCore: model terpisah, ekspresi PNG dan pose statis. Credit: CapriChooms/CapriCore; cek hak artwork.",
            _ => managedCharacter ? "Model terikat pada identitas sesi." : "Pilih karakter. AI, voice dan memory tetap sama."
        };
        var packNote = TextLine(NoteFor(getPack()), 78);
        var ids = new List<string>();
        bool filling = false;
        void RefreshPacks()
        {
            filling = true;
            try
            {
                ids.Clear();
                ids.Add("default");
                ids.AddRange(AvatarPackStore.List(projectRoot));
                if (managedCharacter && !ids.Contains(getPack())) ids.Add(getPack());
                packChoice.Items.Clear();
                foreach (var id in ids)
                    packChoice.Items.Add(id switch {
                        "default" => "Satou / model lama",
                        "capri-desktop" => "Capri Desktop ★ utama (animated)",
                        "capri-core" => "CapriCore (expressions + poses)",
                        _ => id
                    });
                packChoice.SelectedIndex = Math.Max(0, ids.IndexOf(getPack()));
            }
            finally { filling = false; }
        }
        RefreshPacks();
        packChoice.SelectedIndexChanged += (_, _) =>
        {
            if (filling || packChoice.SelectedIndex < 0) return;
            if (!selectPack(ids[packChoice.SelectedIndex]))
            {
                packNote.Text = "Model tidak valid atau aset hilang. Model sebelumnya dipertahankan.";
                RefreshPacks();
            }
            else packNote.Text = NoteFor(getPack());
        };
        if (managedCharacter && requestCharacterSwitch != null)
        {
            var switchStatus = TextLine("Karakter aktif: " + (getPack() == "capri-desktop" ? "Capri" : "Satou"), 52);
            panel.Controls.Add(MakeButton("Gunakan Satou", (_, _) =>
                switchStatus.Text = requestCharacterSwitch("satou")));
            panel.Controls.Add(MakeButton("Gunakan Capri", (_, _) =>
                switchStatus.Text = requestCharacterSwitch("capri")));
            panel.Controls.Add(switchStatus);
            refreshCharacterEditor = message => {
                RefreshPacks();
                packNote.Text = NoteFor(getPack());
                switchStatus.Text = "Aktif: " + (getPack() == "capri-desktop" ? "Capri" : "Satou") + " · " + message;
            };
        }
        panel.Controls.Add(SettingRow("Model aktif", managedCharacter ? "Mengikuti identitas runtime." : "Satu karakter dimuat pada satu waktu.", packChoice, 88));
        panel.Controls.Add(MakeButton("+ Tambah model (folder manifest)", (_, _) =>
        {
            if (projectRoot == null || managedCharacter) return;
            using var picker = new FolderBrowserDialog { Description = "Pilih folder model PNG dengan manifest.json" };
            if (picker.ShowDialog(this) != DialogResult.OK) return;
            try
            {
                var id = AvatarPackStore.Import(projectRoot, picker.SelectedPath);
                bool activated = selectPack(id);
                packNote.Text = activated ? "Model ditambahkan: " + id : "Model diimpor, tetapi belum aktif.";
            }
            catch (Exception ex) when (AvatarPackStore.Expected(ex))
            { packNote.Text = "Impor gagal. Periksa format, nama folder, aset dan duplikat."; }
            RefreshPacks();
        }));
        panel.Controls.Add(MakeButton("Hapus model dari daftar", (_, _) =>
        {
            if (projectRoot == null || managedCharacter || packChoice.SelectedIndex <= 0) return;
            var id = ids[packChoice.SelectedIndex];
            if (id == AvatarPackStore.CorePackId)
            {
                packNote.Text = "CapriCore dikelola lewat importer. Tidak dapat diarsipkan dari daftar ini; artwork Capri Desktop tetap aman.";
                return;
            }
            if (id == "capri-desktop" && AvatarPackStore.CoreAvailable(projectRoot))
            {
                packNote.Text = "Capri Desktop dilindungi karena menyimpan aset lokal CapriCore. Hapus model custom lain melalui tombol ini; dua model Capri tetap aman.";
                return;
            }
            if (MessageBox.Show(this, "Keluarkan model dari daftar? File dipindahkan ke folder arsip lokal.",
                "Satou", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
            try
            {
                if (getPack() == id && !selectPack("default")) return;
                AvatarPackStore.Archive(projectRoot, id);
                packNote.Text = "Model dipindahkan ke arsip lokal: " + id;
            }
            catch (Exception ex) when (AvatarPackStore.Expected(ex))
            { packNote.Text = "Model tidak dapat diarsipkan."; }
            RefreshPacks();
        }));
        panel.Controls.Add(MakeButton("Refresh daftar model", (_, _) => RefreshPacks()));
        panel.Controls.Add(packNote);
        panel.Controls.Add(TextLine("Motion & ukuran avatar", 34, true));
        void FxNumber(string name, string detail, int min, int max,
            int current, Func<BehaviorPreferences, int, BehaviorPreferences> change,
            int step = 1)
        {
            var numeric = new NumericUpDown {
                Minimum = min, Maximum = max, Value = Math.Clamp(current, min, max),
                Increment = step, Width = 220, Height = 30,
                BackColor = Surface, ForeColor = Foreground,
                BorderStyle = BorderStyle.FixedSingle,
                TextAlign = HorizontalAlignment.Center
            };
            DarkNative(numeric);
            numeric.ValueChanged += (_, _) =>
                setBehavior(change(getBehavior(), (int)numeric.Value));
            panel.Controls.Add(SettingRow(name, detail, numeric, 78));
        }

        panel.Controls.Add(TextLine("MANUAL MOVEMENT", 34, true));
        panel.Controls.Add(TextLine(
            "Kiri/Kanan/Naik/Turun manual. Gerak otomatis adalah opsi terpisah pada halaman Random Events (khusus Capri).", 70));

        var walkingEnabled = new CheckBox {
            Text = "Aktifkan gerak manual", AutoSize = true,
            Checked = getBehavior().WalkEnabled,
            BackColor = Surface, ForeColor = Foreground
        };
        walkingEnabled.CheckedChanged += (_, _) => {
            setBehavior(getBehavior() with {
                WalkEnabled = walkingEnabled.Checked
            });
        };
        panel.Controls.Add(SettingRow("Gerakan manual",
            "Mati secara default; bergerak hanya dari tombol Settings.",
            walkingEnabled, 88));

        FxNumber("Kecepatan jalan (px/s)",
            "80–480 px per detik. Tidak memengaruhi durasi teleport.",
            AvatarWalkController.MinSpeed, AvatarWalkController.MaxSpeed,
            getBehavior().WalkSpeedPx,
            (p, v) => p with { WalkSpeedPx = v }, 20);
        FxNumber("Jarak langkah (px)",
            "40–400 px per klik. Dibatasi otomatis pada tepi monitor.",
            AvatarWalkController.MinDistance, AvatarWalkController.MaxDistance,
            getBehavior().WalkDistancePx,
            (p, v) => p with { WalkDistancePx = v }, 20);

        var walkStatus = TextLine(
            "Siap. Gerakan berhenti otomatis di tepi layar.", 42);
        var walkControls = new FlowLayoutPanel {
            Width = 564, Height = 46, WrapContents = false,
            BackColor = Background, Margin = new Padding(0, 1, 0, 5)
        };
        Button WalkButton(string label, int direction)
        {
            var button = new Button {
                Text = label, Width = 174, Height = 36,
                BackColor = Surface, ForeColor = Foreground,
                FlatStyle = FlatStyle.Flat, Cursor = Cursors.Hand,
                Enabled = walkingEnabled.Checked,
                Margin = new Padding(0, 0, 8, 0)
            };
            button.FlatAppearance.BorderColor = Border;
            button.Click += (_, _) => walkStatus.Text = requestWalk(direction);
            return button;
        }
        var walkLeft = WalkButton("← Jalan ke kiri", -1);
        var walkRight = WalkButton("Jalan ke kanan →", 1);
        var stopWalking = MakeButton("Stop", (_, _) => {
            stopWalk();
            walkStatus.Text = "Gerakan dihentikan.";
        });
        stopWalking.Width = 160;
        stopWalking.Height = 36;
        stopWalking.Margin = Padding.Empty;
        walkControls.Controls.Add(walkLeft);
        walkControls.Controls.Add(walkRight);
        walkControls.Controls.Add(stopWalking);
        walkingEnabled.CheckedChanged += (_, _) => {
            walkLeft.Enabled = walkRight.Enabled = walkingEnabled.Checked;
            walkStatus.Text = walkingEnabled.Checked
                ? "Gerakan manual aktif." : "Gerakan manual dimatikan.";
        };
        panel.Controls.Add(walkControls);
        var verticalControls = new FlowLayoutPanel {
            Width = 564, Height = 43, WrapContents = false,
            BackColor = Background
        };
        var moveUp = MakeButton("↑ Naik", (_, _) => {
            walkStatus.Text = requestVerticalMove(-1);
        });
        var moveDown = MakeButton("↓ Turun", (_, _) => {
            walkStatus.Text = requestVerticalMove(1);
        });
        moveUp.Width = moveDown.Width = 170;
        moveUp.Height = moveDown.Height = 36;
        moveUp.Enabled = moveDown.Enabled = walkingEnabled.Checked;
        verticalControls.Controls.Add(moveUp);
        verticalControls.Controls.Add(moveDown);
        walkingEnabled.CheckedChanged += (_, _) => {
            moveUp.Enabled = moveDown.Enabled = walkingEnabled.Checked;
        };
        panel.Controls.Add(verticalControls);
        panel.Controls.Add(walkStatus);
        panel.Controls.Add(TextLine(
            "Walking Smooth: posisi 30 FPS Balanced; sprite 12 FPS. Arah terakhir dipertahankan saat idle: kiri asli, kanan mirror (Capri Classic/Modern), termasuk ekspresi dan mulut. Eco tetap 6 FPS; voice, drag, recall dan Static membatalkan langkah.", 85));

        panel.Controls.Add(TextLine("Ukuran tampilan (preset)", 28, true));

        avatarModeSelector = new ComboBox
        {
            Width = 564, Height = 32, DropDownStyle = ComboBoxStyle.DropDownList,
            BackColor = Surface, ForeColor = Foreground,
            FlatStyle = FlatStyle.Flat,
        };
        avatarModeSelector.Items.AddRange(new object[] { "Chibi 2D", "Full-size 2D" });
        avatarModeSelector.SelectedIndex = currentMode() == "full" ? 1 : 0;
        DarkNative(avatarModeSelector);
        avatarModeSelector.SelectedIndexChanged += (_, _) =>
        {
            if (updatingSize || avatarModeSelector == null) return;
            changeMode(avatarModeSelector.SelectedIndex == 0 ? "chibi" : "full");
            NotifyAvatarSize(currentMode(), currentHeight());
        };
        panel.Controls.Add(avatarModeSelector);
        panel.Controls.Add(TextLine("Ukuran karakter", 30, true));

        var controls = new TableLayoutPanel
        {
            Width = 564, Height = 54, ColumnCount = 4,
            Margin = new Padding(0, 0, 0, 6),
            BackColor = Background,
        };
        controls.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 42));
        controls.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        controls.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 42));
        controls.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 72));
        var minus = MakeButton("−", (_, _) => AdjustSize(-20));
        minus.Dock = DockStyle.Fill;
        minus.Width = 40;
        var plus = MakeButton("+", (_, _) => AdjustSize(+20));
        plus.Dock = DockStyle.Fill;
        plus.Width = 40;
        avatarSizeSlider = new TrackBar
        {
            Minimum = 80, Maximum = 600, Value = 200,
            TickStyle = TickStyle.None, AutoSize = false,
            Height = 32, Dock = DockStyle.Fill,
            BackColor = Background, SmallChange = 10, LargeChange = 20,
        };
        avatarSizeSlider.ValueChanged += (_, _) =>
        {
            if (!updatingSize) setHeight(avatarSizeSlider.Value);
        };
        sizeValue = new Label
        {
            Dock = DockStyle.Fill, ForeColor = Foreground,
            TextAlign = ContentAlignment.MiddleRight, Text = "200 px",
        };
        controls.Controls.Add(minus, 0, 0);
        controls.Controls.Add(avatarSizeSlider, 1, 0);
        controls.Controls.Add(plus, 2, 0);
        controls.Controls.Add(sizeValue, 3, 0);
        panel.Controls.Add(controls);
        panel.Controls.Add(MakeButton("Reset ukuran karakter", (_, _) =>
            setHeight(currentMode() == "chibi" ? 200 : 450)));
        NotifyAvatarSize(currentMode(), currentHeight());

        panel.Controls.Add(TextLine("Animasi & performa", 30, true));
        var motionModes = new[] { "balanced", "eco", "static" };
        var motion = MakeChoice(new[] { "Balanced (default)", "Eco / Reduced motion", "Static / tanpa animasi" },
            Math.Max(0, Array.IndexOf(motionModes, getMotionMode())));
        motion.SelectedIndexChanged += (_, _) =>
        {
            if (motion.SelectedIndex >= 0) setMotionMode(motionModes[motion.SelectedIndex]);
        };
        panel.Controls.Add(SettingRow("Mode animasi",
            "Eco mengurangi redraw. Static tetap berubah saat fase voice berganti.", motion, 90));

        // H36: presentation-only right-hold menu mode. The old ring remains.
        panel.Controls.Add(TextLine("Menu Klik Kanan Tahan", 30, true));
        var holdLayoutNames = new[] { "cascade", "radial" };
        var holdLayoutChoice = MakeChoice(
            new[] { "Menu Kotak / Kategori & Submenu", "Menu Radial / Lingkaran" },
            Math.Max(0, Array.IndexOf(holdLayoutNames, getRadial().HoldMenuLayout)));
        holdLayoutChoice.SelectedIndexChanged += (_, _) => {
            if (holdLayoutChoice.SelectedIndex >= 0)
                setRadial(getRadial() with {
                    HoldMenuLayout = holdLayoutNames[holdLayoutChoice.SelectedIndex]
                });
        };
        panel.Controls.Add(SettingRow("Tipe menu",
            "Klik kanan singkat tetap membuka Quick Input. Tahan 480 ms membuka menu dengan kategori dan submenu; tidak memberi izin tools.", holdLayoutChoice, 100));

        // UI-R2C: independent fill alpha, persisted locally (never .env).
        panel.Controls.Add(TextLine("Tema radial & menu", 30, true));
        var radialThemeNames = new[] { "normal", "cyberpunk", "persona", "persona_shatter" };
        var radialThemeChoice = MakeChoice(
            new[] { "Normal / Classic", "Cyberpunk / Neon", "Persona-inspired / Ring",
                "Persona-inspired / Shattered Burst" },
            Math.Max(0, Array.IndexOf(radialThemeNames, getRadial().Theme)));
        radialThemeChoice.SelectedIndexChanged += (_, _) => {
            if (radialThemeChoice.SelectedIndex >= 0)
                setRadial(getRadial() with { Theme = radialThemeNames[radialThemeChoice.SelectedIndex] });
        };
        panel.Controls.Add(SettingRow("Tema antarmuka",
            "Normal tetap tersedia. Persona menggunakan merah-hitam-putih, scrollbar khusus, dan efek hover.", radialThemeChoice, 90));

        panel.Controls.Add(TextLine(
            "Opacity cincin dan pusat independen. 0% pusat = avatar terlihat penuh. Berlaku ketika radial dibuka berikutnya.", 65));
        void RadialNumber(string label, string note, int min, int max, int step,
            Func<RadialMenuPreferences, int> read,
            Func<RadialMenuPreferences, int, RadialMenuPreferences> change)
        {
            var number = new NumericUpDown {
                Minimum = min, Maximum = max, Increment = step,
                Value = read(getRadial()), Width = 150,
                BackColor = Surface, ForeColor = Foreground,
                BorderStyle = BorderStyle.FixedSingle
            };
            DarkNative(number);
            number.ValueChanged += (_, _) =>
                setRadial(change(getRadial(), (int)number.Value));
            panel.Controls.Add(SettingRow(label, note, number, 76));
        }
        RadialNumber("Opacity cincin luar (%)",
            "0–100%. Latar belakang cincin. Teks tetap jelas.", 0, 100, 5,
            p => p.OuterOpacityPercent,
            (p, v) => p with { OuterOpacityPercent = v });
        RadialNumber("Opacity area tengah (%)",
            "0–100%. Default 0 = avatar tidak tertutup.", 0, 100, 5,
            p => p.InnerOpacityPercent,
            (p, v) => p with { InnerOpacityPercent = v });
        RadialNumber("Lebar menu kategori (px)",
            "180–400 px pada DPI 100%. Default 210 px. Persona +24 px.", 180, 400, 10,
            p => p.BoxWidthPx, (p, v) => p with { BoxWidthPx = v });
        RadialNumber("Tinggi menu kategori (px)",
            "200–480 px pada DPI 100%. Default maks. 250 px. Persona +54 px.", 200, 480, 10,
            p => p.BoxHeightPx, (p, v) => p with { BoxHeightPx = v });
        panel.Controls.Add(TextLine("Posisi dan jendela", 30, true));
        var anchor = new ComboBox
        {
            Width = 564, DropDownStyle = ComboBoxStyle.DropDownList,
            BackColor = Surface, ForeColor = Foreground,
            FlatStyle = FlatStyle.Flat,
        };
        anchor.Items.AddRange(new object[] { "Left", "Right" });
        anchor.SelectedIndex = currentAnchor() == "left" ? 0 : 1;
        DarkNative(anchor);
        anchor.SelectedIndexChanged += (_, _) =>
            changeAnchor(anchor.SelectedIndex == 0 ? "left" : "right");
        panel.Controls.Add(anchor);

        var topmost = new CheckBox
        {
            Text = "Always on top", Width = 564, Height = 34,
            Checked = isAlwaysOnTop(), ForeColor = Foreground,
            BackColor = Background,
        };
        topmost.CheckedChanged += (_, _) => changeAlwaysOnTop(topmost.Checked);
        panel.Controls.Add(topmost);
        panel.Controls.Add(MakeButton("Reset position ke monitor utama",
            (_, _) => resetPosition()));
        panel.Controls.Add(TextLine(
            "Model tambahan tersimpan lokal di workspace/avatar/packs. Model lama tetap di chibi atau full.", 52));
        panel.Controls.Add(MakeButton("Buka folder custom sprite", (_, _) => OpenArtFolder()));
        panel.Controls.Add(MakeButton("Reload model visual", (_, _) => reloadSprites()));
        if (!theme.IsCapri)
            panel.Controls.Add(MakeButton("Tutup avatar", (_, _) => exitAvatar()));
        panel.Controls.Add(TextLine(
            "Model PNG lokal tidak mengubah persona atau izin tool. Aset pihak ketiga mengikuti lisensinya.", 48));
        return page;
    }

    private void AdjustSize(int delta)
    {
        if (avatarSizeSlider == null) return;
        setHeight(Math.Clamp(avatarSizeSlider.Value + delta,
                             avatarSizeSlider.Minimum, avatarSizeSlider.Maximum));
    }

    public void NotifyAvatarSize(string mode, int height)
    {
        if (avatarSizeSlider == null) return;
        updatingSize = true;
        try
        {
            if (avatarModeSelector != null)
            {
                var expected = mode == "full" ? 1 : 0;
                if (avatarModeSelector.SelectedIndex != expected)
                    avatarModeSelector.SelectedIndex = expected;
            }
            avatarSizeSlider.Minimum = mode == "full" ? 300 : 80;
            avatarSizeSlider.Maximum = mode == "full" ? 900 : 600;
            avatarSizeSlider.Value = Math.Clamp(height, avatarSizeSlider.Minimum, avatarSizeSlider.Maximum);
            if (sizeValue != null) sizeValue.Text = avatarSizeSlider.Value + " px";
        }
        finally { updatingSize = false; }
    }

    private Panel BuildFields(
        string title, string heading, string introduction,
        (string Key, string Label, string Help, string[] Choices)[] fields)
    {
        var page = NewPage(title);
        var panel = Stack(page);
        panel.Controls.Add(TextLine(heading, 38, true));
        panel.Controls.Add(TextLine(introduction, 38));
        if (theme.IsCapri && title == "Runtime") BuildCapriStartup(panel);
        if (theme.IsCapri && title == "Voice") BuildCapriSupertonicDevice(panel);
        if (title == "AI Models")
        {
            BuildCloudAndKeyEditors(panel);
            if (theme.IsCapri) BuildCapriCloudToolConsent(panel);
        }
        foreach (var (key, label, help, options) in fields)
        {
            // Different personas see only their model-specific runtime
            // override; shared local engine controls remain accessible.
            if (theme.IsCapri && key == "SATOU_MODEL_CHAT_SATOU" ||
                !theme.IsCapri && key == "SATOU_MODEL_CHAT_CAPRI")
                continue;
            if (!theme.IsCapri && key == "SATOU_CAPRI_NATURAL_INTENT_SHADOW")
                continue;
            // A schema mismatch must not prevent the entire Settings window opening.
            // Unknown keys are never editable or included in envEditors / TrySave.
            if (!initialValues.TryGetValue(key, out var value))
            {
                System.Diagnostics.Trace.TraceWarning("Settings schema: unregistered field {0}", key);
                panel.Controls.Add(TextLine(label + " · Tidak tersedia (konfigurasi belum terdaftar).", 38));
                continue;
            }
            Control editor;
            if (options.Length > 0)
            {
                editor = MakeChoice(options, Math.Max(0, Array.IndexOf(options, value)));
            }
            else
            {
                editor = new TextBox
                {
                    Text = value, Width = 564, Height = 32,
                    MaxLength = 96, BackColor = Surface, ForeColor = Foreground,
                    BorderStyle = BorderStyle.FixedSingle,
                };
            }
            DarkNative(editor);
            editor.Margin = new Padding(0, 0, 0, 3);
            envEditors.Add(key, editor);
            panel.Controls.Add(SettingRow(label, help, editor, 86));
        }

        panel.Controls.Add(MakeButton("Simpan pengaturan lokal · restart diperlukan",
            (_, _) => SaveRuntimeSettings()));
        panel.Controls.Add(TextLine(
            "Pengaturan model lokal membutuhkan restart. Model Capri Cloud Groq dipilih di atas melalui tombol Terapkan; API key tersimpan hanya di .env lokal.", 57));
        return page;
    }

    private void BuildCloudAndKeyEditors(FlowLayoutPanel panel)
    {
        panel.Controls.Add(TextLine("MODEL CHAT CAPRI // LOKAL ATAU CLOUD", 38, true));
        panel.Controls.Add(TextLine(
            "Local memakai Qwen melalui Ollama. Cloud memakai Groq hanya " +
            "setelah konfirmasi pengguna, untuk Chat/Quick Input dan transkrip Mic yang lolos filter. " +
            "Audio, STT/TTS, Gesture, tools dan layar tetap lokal. Izin lama: tekan Terapkan lagi untuk Mic.", 98));

        var providerSettings = SafeEnvSettings.Read(projectRoot);
        var preferredRoute = providerSettings.GetValueOrDefault("SATOU_CAPRI_PROVIDER_PREFERENCE", "groq");
        cloudRoutePicker = MakeChoice(new[] {
            "Local · Qwen (Ollama)", "Cloud · Groq (opt-in)"
        }, readCloudActive?.Invoke() == true ? 1 :
            (preferredRoute == "groq" ? 1 : 0));
        panel.Controls.Add(SettingRow("Model Chat Capri",
            "Groq dipilih secara bawaan. Pilihan Local yang disimpan dihormati saat startup.",
            cloudRoutePicker, 95));
        cloudRouteStatus = TextLine("Mode aktif: " +
            (readCloudActive?.Invoke() == true ? DescribeGroqRoute() :
                "LOCAL (Groq belum aktif)"),
            42, true);
        cloudRouteStatus.ForeColor = Accent;
        panel.Controls.Add(cloudRouteStatus);
        var applyRoute = MakeButton("Terapkan model yang dipilih", (_, _) => {
            if (requestCloudRoute is null || cloudRoutePicker is null) return;
            string action = cloudRoutePicker.SelectedIndex == 1 ? "on" : "off";
            if (requestCloudRoute(action))
                cloudRouteStatus!.Text = "Menunggu konfirmasi backend...";
            else
                cloudRouteStatus!.Text =
                    "Mode belum berubah. Periksa status, izin dan konfigurasi.";
        });
        applyRoute.Enabled = requestCloudRoute != null;
        panel.Controls.Add(applyRoute);
        panel.Controls.Add(TextLine(
            "Jika Groq dipilih, key tersedia dan izin belum diingat, Capri meminta izin saat startup. " +
            "Pilih YES (Ingat) agar Groq aktif otomatis pada sesi berikutnya. " +
            "Pilih Local dan Terapkan jika ingin memakai Qwen sebagai jalur utama.", 88));

        panel.Controls.Add(TextLine("API KEYS // TERSENSOR", 38, true));
        panel.Controls.Add(TextLine(
            "Kunci disimpan di .env lokal (diabaikan Git). " +
            "Kolom selalu kosong saat dibuka; status hanya menampilkan " +
            "tersimpan/belum. Kosong berarti pertahankan nilai lama. " +
            "Centang Hapus untuk mengosongkan key.", 84));

        var configured = ApiKeyEnvStore.ReadConfigured(projectRoot);
        var secretEditors = new Dictionary<string, TextBox>(StringComparer.Ordinal);
        var clearEditors = new Dictionary<string, CheckBox>(StringComparer.Ordinal);
        foreach (var (key, label) in new[] {
            ("GROQ_API_KEY", "Groq · Cloud Chat"),
            ("TAVILY_API_KEY", "Tavily · Web Search"),
            ("SERPAPI_KEY", "SerpApi · Web Search"),
            ("GEMINI_API_KEY", "Gemini · Cloud (izin terpisah)")
        })
        {
            var entry = new TextBox {
                Text = "", Width = 515, Height = 32,
                MaxLength = 512, UseSystemPasswordChar = true,
                BackColor = Surface, ForeColor = Foreground,
                BorderStyle = BorderStyle.FixedSingle,
                PlaceholderText = configured.TryGetValue(key, out bool exists) && exists
                    ? "•••••••• · tersimpan" : "Belum disetel",
                AccessibleName = label + " · input rahasia tersensor",
            };
            DarkNative(entry);
            secretEditors[key] = entry;
            panel.Controls.Add(SettingRow(label,
                "Tidak pernah ditampilkan ulang, di-log, atau dikirim lewat IPC.", entry, 93));
            var clear = new CheckBox {
                Text = "Hapus key ini saat Simpan", AutoSize = true,
                BackColor = Background, ForeColor = Muted,
            };
            clearEditors[key] = clear;
            panel.Controls.Add(clear);
        }
        var feedback = TextLine("", 58);
        panel.Controls.Add(MakeButton("Simpan API Keys", (_, _) => {
            var updates = new Dictionary<string, string>(StringComparer.Ordinal);
            foreach (var key in ApiKeyEnvStore.Keys)
            {
                if (clearEditors[key].Checked) updates[key] = "";
                else if (secretEditors[key].TextLength > 0)
                    updates[key] = secretEditors[key].Text;
            }
            if (updates.Count == 0)
            {
                feedback.Text = "Tidak ada API key yang diubah.";
                return;
            }
            bool saved = ApiKeyEnvStore.TrySave(projectRoot, updates, out string info);
            // Never reflect secret contents or exception details to GUI.
            foreach (var key in ApiKeyEnvStore.Keys)
            {
                secretEditors[key].Clear();
                clearEditors[key].Checked = false;
            }
            feedback.Text = info;
            if (saved)
            {
                var fresh = ApiKeyEnvStore.ReadConfigured(projectRoot);
                foreach (var key in ApiKeyEnvStore.Keys)
                    secretEditors[key].PlaceholderText =
                        fresh.TryGetValue(key, out bool ok) && ok
                        ? "•••••••• · tersimpan" : "Belum disetel";
            }
        }));
        panel.Controls.Add(feedback);
        panel.Controls.Add(TextLine(
            "Groq bisa langsung diterapkan lewat pilihan model di atas setelah " +
            "API key disimpan. Tavily, SerpApi dan Gemini mengikuti pengaturan " +
            "izin masing-masing dan memerlukan restart Python untuk reload.", 84));
    }

    private string DescribeGroqRoute()
    {
        bool voiceConsentSaved = SafeEnvSettings.Read(projectRoot)
            .GetValueOrDefault("SATOU_CAPRI_GROQ_VOICE_TRANSCRIPT_ENABLED") == "true";
        return voiceConsentSaved
            ? "GROQ cloud · Chat dan transkrip Mic yang lolos filter"
            : "GROQ cloud · Chat saja. Mic lokal. Tekan Terapkan untuk meninjau izin Mic.";
    }

    internal void ApplyCloudRouteResult(bool active, string reason)
    {
        // Backend acknowledgements can arrive after Settings or its model
        // page has been disposed. The AvatarForm already tracks the active route.
        if (IsDisposed || Disposing ||
            cloudRouteStatus is not { IsDisposed: false, Disposing: false } status)
            return;
        status.Text = reason switch {
            "enabled" => "Mode aktif: " + DescribeGroqRoute(),
            "disabled" or "already_off" => "Mode aktif: LOCAL / Qwen",
            "busy" => "Tidak diubah: sesi masih sibuk.",
            "not_configured" => "Tidak diubah: API key Groq atau flag tidak valid.",
            "not_allowed" => "Tidak diubah: hanya Capri Companion terkelola.",
            _ => active ? "Mode aktif: GROQ cloud" : "Mode aktif: LOCAL"
        };
        // Preserve the last chosen preference on error/inactive startup;
        // only an accepted explicit ON/OFF action changes the picker.
        if (reason is ("enabled" or "disabled" or "already_off") &&
            cloudRoutePicker is { IsDisposed: false, Disposing: false } picker)
        {
            int index = active ? 1 : 0;
            // A non-null ComboBox can have no items after its lifecycle ends.
            // Never assign an index outside the live item collection.
            if (index < picker.Items.Count)
                picker.SelectedIndex = index;
        }
    }

    // H36-C6D: explicit, independent terms; NEVER grant every tool through a
    // generic Save Settings click or the ordinary Groq chat toggle.
    private void BuildCapriCloudToolConsent(FlowLayoutPanel panel)
    {
        const string terms = "SATOU_CAPRI_CLOUD_TOOL_TERMS";
        const string system = "SATOU_CAPRI_CLOUD_TOOL_SYSTEM_STATUS";
        const string agent = "SATOU_CAPRI_CLOUD_TOOL_AGENT_STATUS";
        const string version = "h36-c6d-v1";
        panel.Controls.Add(TextLine("CAPRI // SYARAT & PERSETUJUAN TOOL CLOUD", 42, true));
        panel.Controls.Add(TextLine(
            "Persetujuan tersimpan ini berlaku HANYA untuk tool baca-saja yang kamu pilih di bawah. " +
            "Setelah disetujui dan Capri direstart, permintaan eksplisit /plan system atau /plan agent " +
            "tidak perlu popup kirim Groq / tinjau usulan / Jalankan setiap kali. " +
            "Model hanya mengusulkan ID tool, dan Python menguji izin serta " +
            "menjalankan baca lokal. Semua hasil tetap di komputer, tidak dikirim ke Groq.",
            118));
        panel.Controls.Add(TextLine(
            "Syarat versi h36-c6d-v1: (1) Groq masih menerima kalimat kanonik publik " +
            "saat inferensi; ZDR bukan pemrosesan offline. (2) Tidak ada akses isi berkas, " +
            "nama jendela, UIA, screenshot, kamera, clipboard, memori atau teks chat. " +
            "(3) Fokus jendela, klik, ketik, hapus, web, pembacaan UI Notepad, dan akses " +
            "sensitif TIDAK tercakup dan tetap meminta izin sendiri. (4) STOP/ESC, " +
            "Gesture, pergantian sesi, batas jumlah dan audit dapat membatalkan " +
            "permintaan. (5) Izin dapat dicabut kapan pun.",
            166));
        bool saved = initialValues[terms] == version;
        var systemChoice = new CheckBox {
            Text = "Izinkan berulang: system_status (OS, versi Python, arsitektur)",
            Checked = saved && initialValues[system] == "true",
            AutoSize = true, BackColor = Surface, ForeColor = Foreground,
        };
        var agentChoice = new CheckBox {
            Text = "Izinkan berulang: agent_desktop_status (siap / kode alasan)",
            Checked = saved && initialValues[agent] == "true",
            AutoSize = true, BackColor = Surface, ForeColor = Foreground,
        };
        var acceptedTerms = new CheckBox {
            Text = "Saya sudah membaca syarat di atas dan menyetujui " +
                   "izin baca-saja berulang untuk tool yang saya pilih.",
            Checked = saved, AutoSize = true,
            BackColor = Surface, ForeColor = Foreground,
        };
        panel.Controls.Add(SettingRow("Pilih izin system_status",
            "Tidak membaca layar atau file; hanya metadata OS dan Python.", systemChoice, 78));
        panel.Controls.Add(SettingRow("Pilih izin agent_desktop_status",
            "Memerlukan Agent Desktop read-only aktif secara terpisah. Tidak membaca UI Notepad.", agentChoice, 84));
        panel.Controls.Add(SettingRow("Syarat & Ketentuan (wajib)",
            "Persetujuan baru hanya sah setelah kamu sendiri mencentang dan menekan Simpan.",
            acceptedTerms, 98));
        var status = TextLine(saved
            ? "Izin tersimpan; ubah pilihan atau cabut seluruh izin kapan saja."
            : "OFF: belum ada persetujuan tersimpan.", 58);
        status.ForeColor = Accent;
        panel.Controls.Add(status);

        panel.Controls.Add(MakeButton("SETUJUI & SIMPAN IZIN · restart Capri", (_, _) => {
            if (!acceptedTerms.Checked ||
                (!systemChoice.Checked && !agentChoice.Checked))
            {
                status.Text = "Centang syarat dan setidaknya satu tool baca-saja.";
                return;
            }
            string selected = (systemChoice.Checked ? "system_status" : "") +
                (systemChoice.Checked && agentChoice.Checked ? ", " : "") +
                (agentChoice.Checked ? "agent_desktop_status" : "");
            if (MessageBox.Show(this,
                "Saya mengizinkan Capri/Groq mengusulkan dan menjalankan " +
                "SECARA LOKAL tool berikut TANPA popup berulang:\\n\\n" +
                selected +
                "\\n\\nHanya saat saya meminta /plan yang sesuai. " +
                "Hasil tidak dikirim ke Groq. Izin berlaku sampai dicabut " +
                "atau syarat berubah. Lanjutkan?",
                "Capri · Persetujuan Tool Cloud",
                MessageBoxButtons.YesNo, MessageBoxIcon.Warning,
                MessageBoxDefaultButton.Button2) != DialogResult.Yes)
                return;
            var values = new Dictionary<string, string>(StringComparer.Ordinal) {
                [terms] = version,
                [system] = systemChoice.Checked ? "true" : "false",
                [agent] = agentChoice.Checked ? "true" : "false",
            };
            if (SafeEnvSettings.TrySave(projectRoot, values, out string response))
            {
                foreach (var pair in values) initialValues[pair.Key] = pair.Value;
                status.Text = "Izin tersimpan. Restart Capri agar grant baru berlaku. " +
                              "Cabut izin berlaku langsung pada pemeriksaan berikutnya.";
            }
            else status.Text = "Izin gagal disimpan: " + response;
        }));
        panel.Controls.Add(MakeButton("CABUT SEMUA IZIN CLOUD TOOL", (_, _) => {
            if (MessageBox.Show(this,
                "Cabut semua izin baca-saja berulang? Permintaan berikutnya " +
                "kembali memakai popup masing-masing.",
                "Capri · Cabut Izin",
                MessageBoxButtons.YesNo, MessageBoxIcon.Warning,
                MessageBoxDefaultButton.Button2) != DialogResult.Yes)
                return;
            var values = new Dictionary<string, string>(StringComparer.Ordinal) {
                [terms] = "off", [system] = "false", [agent] = "false",
            };
            if (SafeEnvSettings.TrySave(projectRoot, values, out string response))
            {
                foreach (var pair in values) initialValues[pair.Key] = pair.Value;
                acceptedTerms.Checked = false;
                systemChoice.Checked = false;
                agentChoice.Checked = false;
                status.Text = "Semua izin berulang dicabut. Python memeriksa .env " +
                              "sebelum eksekusi berikutnya.";
            }
            else status.Text = "Gagal mencabut izin: " + response;
        }));
        panel.Controls.Add(TextLine(
            "Catatan: ini bukan izin universal model cloud. Tool yang tidak " +
            "tercantum tetap memakai pemeriksaan dan persetujuan sebelumnya. " +
            "Tiga sakelar Planner Shadow/GUI juga tetap harus ON.",
            82));
    }

    private Panel BuildModes()
    {
        var page = NewPage("Modes");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Mode Assistant dan Companion", 38, true));
        panel.Controls.Add(TextLine("Pilih salah satu mode, keduanya, atau chat biasa.", 38));

        const string assistantKey = "SATOU_ASSISTANT_ENABLED";
        const string companionKey = "SATOU_COMPANION_ENABLED";
        var assistant = MakeChoice(new[] { "Aktif", "Nonaktif" }, initialValues[assistantKey] == "true" ? 0 : 1);
        var companion = MakeChoice(new[] { "Aktif", "Nonaktif" }, initialValues[companionKey] == "true" ? 0 : 1);
        panel.Controls.Add(SettingRow("Assistant", "Tool aplikasi sesuai izin dan persetujuan yang berlaku.", assistant, 86));
        panel.Controls.Add(SettingRow("Companion", "Persona, riwayat karakter, inisiatif, dan reaksi avatar.", companion, 86));
        panel.Controls.Add(MakeButton("Simpan mode · restart diperlukan", (_, _) =>
        {
            var modes = new Dictionary<string, string>(StringComparer.Ordinal) {
                [assistantKey] = assistant.SelectedIndex == 0 ? "true" : "false",
                [companionKey] = companion.SelectedIndex == 0 ? "true" : "false",
            };
            if (SaveRuntimeSettings(modes))
                foreach (var (key, value) in modes) initialValues[key] = value;
        }));
        return page;
    }

    private bool SaveRuntimeSettings(IDictionary<string, string>? updates = null)
    {
        var values = updates ?? envEditors.ToDictionary(pair => pair.Key,
                           pair => pair.Value.Text.Trim(), StringComparer.Ordinal);
        var saved = SafeEnvSettings.TrySave(projectRoot, values, out var message);
        MessageBox.Show(this, message, saved ? "Satou · Settings" : "Pengaturan tidak valid",
                        MessageBoxButtons.OK,
                        saved ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
        return saved;
    }

    // H36-B1: PC mode is explicitly a local READ-ONLY session indicator.
    // Settings cannot grant clicks/typing, and neither a saved preference nor
    // the gesture Open Palm may resume Agent Desktop without fresh consent.
    // Match Python H41 browser receipt: exact registered ASCII full path + NUL
    // + file bytes, capped at 128 MiB. This is not publisher verification.
    private static bool RegisteredNameAllowed(string name) =>
        System.Text.RegularExpressions.Regex.IsMatch(name, @"\A[a-z0-9][a-z0-9 _-]{0,79}\z") &&
        !new HashSet<string>(StringComparer.Ordinal) {
            "cmd","powershell","pwsh","wscript","cscript","mshta","rundll32","regsvr32",
            "msiexec","schtasks","taskmgr","regedit","python","pythonw","node","bash","wsl",
            "conhost","wt","terminal","satou","capri","agent-desktop","explorer","control",
            "calc","kalkulator","calculatorapp","mozilla firefox","google chrome","microsoft edge",
            "edge","file explorer","windows explorer","youtube","google","yotube","browser"
        }.Contains(name);

    private static string[] DiscoverRegisteredNames()
    {
        var names = new HashSet<string>(StringComparer.Ordinal);
        foreach (var hive in new[] { Microsoft.Win32.RegistryHive.CurrentUser, Microsoft.Win32.RegistryHive.LocalMachine })
        foreach (var view in new[] { Microsoft.Win32.RegistryView.Registry64, Microsoft.Win32.RegistryView.Registry32 })
        {
            try
            {
                using var root = Microsoft.Win32.RegistryKey.OpenBaseKey(hive, view);
                using var sub = root.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\App Paths");
                if (sub == null) continue;
                foreach (var key in sub.GetSubKeyNames().Take(512))
                {
                    if (!key.EndsWith(".exe", StringComparison.OrdinalIgnoreCase)) continue;
                    string name = key[..^4].ToLowerInvariant();
                    if (RegisteredNameAllowed(name)) names.Add(name);
                }
            }
            catch (Exception exc) when (exc is IOException or UnauthorizedAccessException or ArgumentException
                                       or System.Security.SecurityException or NotSupportedException) { }
        }
        return names.OrderBy(n => n, StringComparer.Ordinal).ToArray();
    }

    private static bool TryBrowserIdentity(string name, out string path, out string receipt)
    {
        path = ""; receipt = "";
        if (!RegisteredNameAllowed(name)) return false;
        var paths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var hive in new[] { Microsoft.Win32.RegistryHive.CurrentUser, Microsoft.Win32.RegistryHive.LocalMachine })
        foreach (var view in new[] { Microsoft.Win32.RegistryView.Registry64, Microsoft.Win32.RegistryView.Registry32 })
        {
            try
            {
                using var root = Microsoft.Win32.RegistryKey.OpenBaseKey(hive, view);
                using var sub = root.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\App Paths\" + name + ".exe");
                if (sub == null || sub.GetValueKind("") != Microsoft.Win32.RegistryValueKind.String
                    || sub.GetValue("", null, Microsoft.Win32.RegistryValueOptions.DoNotExpandEnvironmentNames) is not string raw)
                    continue;
                if (raw.Length < 4 || raw.Length > 1024 || raw.Any(ch => ch < 32 || ch > 126 || "\"<>|?*%".Contains(ch))
                    || raw[1] != ':' || (raw[2] != '\\' && raw[2] != '/') || raw.Substring(2).Contains(':')
                    || raw.Split('\\', '/').Any(part => part == "..")) continue;
                var full = Path.GetFullPath(raw);
                if (!string.Equals(Path.GetFileName(full), name + ".exe", StringComparison.OrdinalIgnoreCase)
                    || !File.Exists(full)) continue;
                paths.Add(full);
            }
            catch (Exception exc) when (exc is IOException or UnauthorizedAccessException or ArgumentException
                                       or System.Security.SecurityException or NotSupportedException) { }
        }
        if (paths.Count != 1) return false;
        return TryLaunchFileIdentity(paths.Single(),out path,out receipt);
    }

    private static bool TryLaunchFileIdentity(string raw, out string path, out string receipt, long limit=128L*1024*1024)
    {
        path=""; receipt="";
        try
        {
            if (raw.Length < 4 || raw.Length > 1024 || raw.Any(ch=>ch<32 || ch>126 || "\"<>|?*%".Contains(ch))
                || raw[1]!=':' || (raw[2]!='\\' && raw[2]!='/') || raw.Substring(2).Contains(':')
                || raw.Split('\\','/').Any(part=>part=="..")) return false;
            var full=Path.GetFullPath(raw);
            if (!string.Equals(Path.GetExtension(full),".exe",StringComparison.OrdinalIgnoreCase)
                || !RegisteredNameAllowed(Path.GetFileNameWithoutExtension(full).ToLowerInvariant())
                || !File.Exists(full)) return false;
            var before = new FileInfo(full);
            long size = before.Length;
            var stamp = before.LastWriteTimeUtc;
            if (size <= 0 || size > limit || (before.Attributes & FileAttributes.ReparsePoint) != 0) return false;
            using var digest = System.Security.Cryptography.IncrementalHash.CreateHash(System.Security.Cryptography.HashAlgorithmName.SHA256);
            digest.AppendData(System.Text.Encoding.ASCII.GetBytes(full.ToLowerInvariant() + "\0"));
            using (var stream = new FileStream(full, FileMode.Open, FileAccess.Read, FileShare.Read))
            {
                var buffer = new byte[1024 * 1024];
                long total = 0;
                int count;
                while ((count = stream.Read(buffer, 0, buffer.Length)) > 0)
                {
                    total += count;
                    if (total > limit) return false;
                    digest.AppendData(buffer, 0, count);
                }
                if (total != size) return false;
            }
            var after = new FileInfo(full);
            if (after.Length != size || after.LastWriteTimeUtc != stamp
                || (after.Attributes & FileAttributes.ReparsePoint) != 0) return false;
            path = full;
            receipt = "h41-explicit-v1:" + Convert.ToHexString(digest.GetHashAndReset()).ToLowerInvariant();
            return true;
        }
        catch (Exception exc) when (exc is IOException or UnauthorizedAccessException or ArgumentException
                                   or System.Security.SecurityException or NotSupportedException
                                   or System.Security.Cryptography.CryptographicException) { return false; }
    }

    private sealed record LaunchListEntry(string name,string kind,string target,string digest,string windowTarget="",string windowDigest="");

    private static bool ValidLaunchName(string name) => RegisteredNameAllowed(name) &&
        name is not ("notepad" or "calculator" or "paint" or "mspaint" or "action center" or "start menu") &&
        !System.Text.RegularExpressions.Regex.IsMatch(name,@"\b(dan|atau|lalu|kemudian|jika|kalau|setelah|sebelum|jangan|batal|di|lewat|melalui|dengan|itu|ini)\b");

    private static bool ValidManualPathSyntax(string raw) =>
        raw.Length>=4 && raw.Length<=1024 &&
        !raw.Any(ch=>ch<32 || ch>126 || "\"<>|?*%".Contains(ch)) &&
        char.IsAsciiLetter(raw[0]) && raw[1]==':' && (raw[2]=='\\' || raw[2]=='/') &&
        !raw.Substring(2).Contains(':') && !raw.Split('\\','/').Any(part=>part=="..") &&
        string.Equals(Path.GetExtension(raw),".exe",StringComparison.OrdinalIgnoreCase) &&
        RegisteredNameAllowed(Path.GetFileNameWithoutExtension(raw).ToLowerInvariant());

    private static bool ValidLaunchUrl(string value) =>
        value.Length <= 2048 && value.StartsWith("https://",StringComparison.Ordinal) &&
        !value.Any(ch=>ch<33 || ch>126 || ch=='\\') &&
        Uri.TryCreate(value,UriKind.Absolute,out var uri) && uri.Scheme=="https" &&
        !string.IsNullOrWhiteSpace(uri.Host) && string.IsNullOrEmpty(uri.UserInfo) &&
        !value.Substring(8).Split('/','?','#')[0].Contains('@');

    private string? LaunchListPath() => string.IsNullOrWhiteSpace(projectRoot) ? null :
        Path.Combine(projectRoot,"data","capri-launch-list.json");

    private bool TryReadLaunchList(out List<LaunchListEntry> rows, out bool exists)=>
        TryReadLaunchList(LaunchListPath(),out rows,out exists);

    // The same bounded local Settings reader is used for draft discovery.
    // Never expose executable paths, URL destinations, or receipts.
    internal static IReadOnlyList<CapriCommandSuggestionPolicy.RegisteredShortcut> ReadLaunchDiscovery(string? root)
    {
        if(string.IsNullOrWhiteSpace(root))return Array.Empty<CapriCommandSuggestionPolicy.RegisteredShortcut>();
        try
        {
            var path=Path.Combine(root,"data","capri-launch-list.json");
            if(!TryReadLaunchList(path,out var rows,out bool exists) || !exists)
                return Array.Empty<CapriCommandSuggestionPolicy.RegisteredShortcut>();
            return rows.Select(r=>new CapriCommandSuggestionPolicy.RegisteredShortcut(r.name,r.kind)).ToArray();
        }
        catch(Exception ex) when(ex is ArgumentException or IOException or UnauthorizedAccessException or NotSupportedException or System.Security.SecurityException)
        {return Array.Empty<CapriCommandSuggestionPolicy.RegisteredShortcut>();}
    }

    private static bool TryReadLaunchList(string? path,out List<LaunchListEntry> rows, out bool exists)
    {
        rows=new(); exists=false;
        try
        {
            if (path==null) return false;
            var folder=Path.GetDirectoryName(path)!;
            if (Directory.Exists(folder) && (File.GetAttributes(folder)&FileAttributes.ReparsePoint)!=0) return false;
            if (!File.Exists(path)) return true;
            exists=true;
            var info=new FileInfo(path);
            if (info.Length>256*1024 || (info.Attributes&FileAttributes.ReparsePoint)!=0) return false;
            // Bound the actual read as well as the initial stat.
            using var stream=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read);
            var raw=new byte[256*1024+1];
            int count=0;
            while(count<raw.Length)
            {
                int n=stream.Read(raw,count,raw.Length-count);
                if(n==0)break;
                count+=n;
            }
            if(count>256*1024)return false;
            Array.Resize(ref raw,count);
            using var doc=JsonDocument.Parse(raw);
            if (doc.RootElement.ValueKind!=JsonValueKind.Array || doc.RootElement.GetArrayLength()>128) return false;
            foreach (var item in doc.RootElement.EnumerateArray()) {
                if (item.ValueKind!=JsonValueKind.Object) return false;
                var props=item.EnumerateObject().ToArray();
                if (props.Length is not (4 or 6) || props.Select(p=>p.Name).Distinct(StringComparer.Ordinal).Count()!=props.Length ||
                    props.Any(p=>p.Name is not ("name" or "kind" or "target" or "digest" or "windowTarget" or "windowDigest") ||
                                 p.Value.ValueKind!=JsonValueKind.String) ||
                    !new[]{"name","kind","target","digest"}.All(key=>props.Any(p=>p.Name==key)) ||
                    (props.Length==6 && !new[]{"windowTarget","windowDigest"}.All(key=>props.Any(p=>p.Name==key)))) return false;
            }
            var parsed=JsonSerializer.Deserialize<List<LaunchListEntry>>(raw);
            if (parsed==null || parsed.Count>128 ||
                parsed.Any(r=>r==null || r.name==null || r.kind==null || r.target==null || r.digest==null ||
                    !ValidLaunchName(r.name) || (r.kind=="url" ?
                    (!ValidLaunchUrl(r.target) || r.digest!="" || r.name is "firefox" or "chrome" or "msedge") :
                    (r.kind!="app" || !ValidManualPathSyntax(r.target) || !System.Text.RegularExpressions.Regex.IsMatch(r.digest,@"\Ah41-explicit-v1:[0-9a-f]{64}\z")))) ||
                parsed.Any(r=>r.windowTarget==null || r.windowDigest==null ||
                    ((r.windowTarget!="" || r.windowDigest!="") &&
                     (r.kind!="app" || !ValidManualPathSyntax(r.windowTarget) ||
                      !string.Equals(Path.GetFileName(r.target),Path.GetFileName(r.windowTarget),StringComparison.OrdinalIgnoreCase) ||
                      !System.Text.RegularExpressions.Regex.IsMatch(r.windowDigest,@"\Ah41-explicit-v1:[0-9a-f]{64}\z")))) ||
                parsed.Select(r=>r.name).Distinct(StringComparer.Ordinal).Count()!=parsed.Count) return false;
            rows=parsed;
            return true;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or ArgumentException or JsonException or NotSupportedException or System.Security.SecurityException) { return false; }
    }

    private bool TrySaveLaunchList(List<LaunchListEntry> rows)
    {
        string? temp=null;
        try
        {
            var path=LaunchListPath();
            if (path==null || rows.Count>128) return false;
            var folder=Path.GetDirectoryName(path)!;
            Directory.CreateDirectory(folder);
            if ((File.GetAttributes(folder)&FileAttributes.ReparsePoint)!=0 ||
                (File.Exists(path) && (File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)) return false;
            var bytes=System.Text.Json.JsonSerializer.SerializeToUtf8Bytes(rows);
            if (bytes.Length>256*1024) return false;
            temp=Path.Combine(folder,".capri-launch-"+Guid.NewGuid().ToString("N")+".tmp");
            File.WriteAllBytes(temp,bytes);
            File.Move(temp,path,true);
            return true;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException or System.Security.SecurityException) { return false; }
        finally { if (temp!=null) try { File.Delete(temp); } catch (IOException) { } catch (UnauthorizedAccessException) { } }
    }

    private void BuildCapriLocalToolPermissions(FlowLayoutPanel panel)
    {
        const string mode = "SATOU_CAPRI_LOCAL_TOOL_MODE";
        const string terms = "SATOU_CAPRI_LOCAL_TOOL_TERMS";
        const string version = "h36-c7b-v1";
        string[] keys = { "SATOU_CAPRI_LOCAL_TOOL_SYSTEM", "SATOU_CAPRI_LOCAL_TOOL_AGENT",
                          "SATOU_CAPRI_LOCAL_TOOL_NOTEPAD" };
        string[] names = { "system_status", "agent_desktop_status", "agent_desktop_notepad_summary" };
        string[] help = { "OS, versi Python dan arsitektur; tanpa layar/file.",
                          "Kesiapan Agent Desktop; memerlukan opt-in read-only.",
                          "Jumlah elemen UI pada tepat satu Notepad; bukan isi teks; memerlukan opt-in read-only." };
        panel.Controls.Add(TextLine("CAPRI // IZIN TOOL LOKAL", 42, true));
        panel.Controls.Add(TextLine(
            "Pilih OFF, Saran, atau Otomatis. Otomatis hanya untuk permintaan Chat eksplisit " +
            "yang dikenali dan tool yang sudah kamu setujui. Tidak perlu popup setiap penggunaan. " +
            "Tidak ada data tool yang dikirim ke model cloud. Izin ini terpisah dari izin Groq.", 108));
        var modeChoice = MakeChoice(new[] { "OFF", "Saran", "Otomatis" },
            initialValues[mode] == "auto" ? 2 : initialValues[mode] == "suggest" ? 1 : 0);
        panel.Controls.Add(SettingRow("Mode Tool Calling", "Restart untuk mengaktifkan mode baru. OFF dapat menghentikan akses berikutnya.", modeChoice, 80));
        bool saved = initialValues[terms] == version;
        var choices = new CheckBox[keys.Length];
        for (int i = 0; i < keys.Length; i++)
        {
            choices[i] = new CheckBox {
                Text = "Izinkan berulang: " + names[i], Checked = saved && initialValues[keys[i]] == "true",
                AutoSize = true, BackColor = Surface, ForeColor = Foreground,
            };
            panel.Controls.Add(SettingRow(names[i], help[i], choices[i], 84));
        }
        const string inventoryKey = "SATOU_CAPRI_LOCAL_TOOL_INVENTORY";
        const string inventoryVersion = "h36-d2-v1";
        var inventoryChoice = new CheckBox {
            Text = "Izinkan berulang: agent_desktop_inventory",
            Checked = saved && initialValues[inventoryKey] == inventoryVersion,
            AutoSize = true, BackColor = Surface, ForeColor = Foreground,
        };
        panel.Controls.Add(SettingRow("agent_desktop_inventory (D2)",
            "Hitung aplikasi GUI dan jendela. Nama, judul, PID, dan isi tidak ditampilkan atau dikirim ke model. Izin baru terpisah.", inventoryChoice, 96));
        const string suiteVersion = "h36-suite-v1";
        string[] suiteKeys = { "SATOU_CAPRI_SUITE_DISCOVERY", "SATOU_CAPRI_SUITE_OBSERVE",
            "SATOU_CAPRI_SUITE_WINDOWS", "SATOU_CAPRI_SUITE_INTERACTION", "SATOU_CAPRI_SUITE_CLIPBOARD",
            "SATOU_CAPRI_SUITE_NOTIFICATIONS", "SATOU_CAPRI_SUITE_CAPTURE", "SATOU_CAPRI_SUITE_PHYSICAL",
            "SATOU_CAPRI_SUITE_ORCHESTRATION", "SATOU_CAPRI_SUITE_VOICE" };
        string[] suiteLabels = { "Aplikasi, jendela & monitor", "Observasi & pembacaan UI",
            "Manajemen aplikasi dan jendela", "Interaksi UI semantik", "Clipboard teks",
            "Notifikasi lokal", "Screenshot & OCR lokal", "Keyboard & mouse berbasis elemen",
            "Orkestrasi beberapa langkah", "Voice tool calling (F8)" };
        string[] suiteHelp = {
            "Daftar nama aplikasi, judul jendela, jendela aktif dan monitor.",
            "Baca struktur UI, nama dan teks elemen; termasuk editor Notepad. Data dapat bersifat pribadi.",
            "Launch aplikasi bawaan yang dikenal, tutup normal aplikasi uji, fokus, minimize, maximize, restore, move, resize dan buka surface sistem.",
            "Operasi UI semantik terbatas pada Notepad, Calculator dan Paint. Tidak melakukan submit, simpan file atau input fisik.",
            "Baca, ganti dan kosongkan isi clipboard teks sesuai instruksi eksplisit.",
            "Baca notifikasi yang sudah tersedia dan tutup satu notifikasi berfingerprint secara eksplisit; tidak menekan aksi outbound.",
            "Screenshot jendela terpilih disimpan di workspace/capri-captures; OCR memakai Tesseract lokal.",
            "Input fisik satu kali pada elemen unik aplikasi uji. Cek aktivitas pengguna sebelum dispatch. Tidak ada koordinat mentah, hold atau shortcut berbahaya.",
            "2–4 langkah eksplisit, izin setiap langkah, berhenti jika gagal atau hasil belum terverifikasi.",
            "Instruksi dan saran melalui F9/Mic sesudah review F8; tetap perlu izin kategori tool. Hasil sensitif ditampilkan di Chat, bukan dibacakan mentah."
        };
        panel.Controls.Add(TextLine("AGENT DESKTOP // IZIN FITUR TERINTEGRASI", 42, true));
        var suiteChoices = new CheckBox[suiteKeys.Length];
        for (int i = 0; i < suiteKeys.Length; i++)
        {
            suiteChoices[i] = new CheckBox {
                Text = "Izinkan berulang: " + suiteLabels[i],
                Checked = saved && initialValues[suiteKeys[i]] == suiteVersion,
                AutoSize = true, BackColor = Surface, ForeColor = Foreground,
            };
            panel.Controls.Add(SettingRow(suiteLabels[i], suiteHelp[i], suiteChoices[i], 108));
        }
        panel.Controls.Add(MakeButton("PILIH SEMUA IZIN FITUR SUITE", (_, _) => {
            foreach (var choice in suiteChoices) choice.Checked = true;
        }));
        panel.Controls.Add(MakeButton("HAPUS PILIHAN IZIN FITUR SUITE", (_, _) => {
            foreach (var choice in suiteChoices) choice.Checked = false;
        }));

        panel.Controls.Add(TextLine("CTR-02 // IZIN PERINTAH INDIVIDUAL", 42, true));
        panel.Controls.Add(TextLine(
            "Pilih perintah secara terpisah dari izin kategori di atas. Grant ini hanya mengizinkan Capri mempertimbangkan tool tersebut; " +
            "perintah sensitif tetap memerlukan popup IZINKAN SEKALI. Grant kategori dan persetujuan target tetap wajib. " +
            "Workflow tetap nonaktif sampai executor per-langkah tersedia. Default semua OFF.",
            132));
        var commandGrantList = new CheckedListBox {
            Width = 560, Height = 320, CheckOnClick = true,
            IntegralHeight = false, HorizontalScrollbar = true,
            BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle,
            Font = new Font("Segoe UI", 8.5f),
            Margin = new Padding(0, 0, 0, 8),
            AccessibleName = "Izin perintah Capri satu per satu"
        };
        foreach (var item in CapriCommandGrantCatalog.Items)
            commandGrantList.Items.Add(
                item.Display,
                saved && initialValues.TryGetValue(item.Key, out var commandValue) &&
                commandValue == CapriCommandGrantCatalog.Version);
        panel.Controls.Add(commandGrantList);
        var saveAllCommandGrantsButton = MakeButton(
            "PILIH & SIMPAN SEMUA IZIN PERINTAH", (_, _) => { });
        panel.Controls.Add(saveAllCommandGrantsButton);
        panel.Controls.Add(MakeButton("PILIH SEMUA IZIN PERINTAH (BELUM DISIMPAN)", (_, _) => {
            for (int i = 0; i < commandGrantList.Items.Count; i++)
                commandGrantList.SetItemChecked(i, true);
        }));
        panel.Controls.Add(MakeButton("HAPUS PILIHAN IZIN PERINTAH", (_, _) => {
            for (int i = 0; i < commandGrantList.Items.Count; i++)
                commandGrantList.SetItemChecked(i, false);
        }));
        const string browserKey = "SATOU_CAPRI_SUITE_BROWSER";
        const string browserVersion = "h41-browser-v1";
        var browserChoice = new CheckBox {
            Text = "Izinkan berulang: Browser default (YouTube & Google)",
            Checked = saved && initialValues[browserKey] == browserVersion,
            AutoSize = true, BackColor = Surface, ForeColor = Foreground,
        };
        panel.Controls.Add(SettingRow("Navigasi browser · H41",
            "Kirim alamat HTTPS YouTube/Google atau kata pencarian yang kamu minta ke browser default Windows. Situs tujuan menerima kata pencarian. Tidak membaca profil, akun, atau isi halaman; tidak ada submit lain. Browser pilihan khusus juga memerlukan persetujuan identitas terpisah di bawah.", browserChoice, 128));
        string[] approvedBrowsers = { "firefox", "chrome", "msedge" };
        string BrowserReceiptKey(string name) => "SATOU_CAPRI_BROWSER_" + name.ToUpperInvariant() + "_RECEIPT";
        string BrowserStatus() => "Persetujuan browser tersimpan: " + string.Join(", ",
            approvedBrowsers.Select(n => n + " = " + (initialValues[BrowserReceiptKey(n)] == "off" ? "OFF" : "tersimpan")));
        panel.Controls.Add(TextLine("BROWSER PILIHAN // IDENTITAS LOKAL", 42, true));
        panel.Controls.Add(TextLine("Simpan izin Navigasi browser di atas terlebih dahulu. Setujui satu executable terdaftar per browser; perubahan file atau lokasi membatalkan identitas. Restart Capri untuk izin baru. Tidak ada akses halaman atau profil.", 110));
        var browserApprovalStatus = TextLine(BrowserStatus(), 76);
        panel.Controls.Add(browserApprovalStatus);
        foreach (var browserName in approvedBrowsers)
        {
            string key = BrowserReceiptKey(browserName);
            panel.Controls.Add(MakeButton("SETUJUI IDENTITAS " + browserName.ToUpperInvariant(), (_, _) =>
            {
                if (initialValues[browserKey] != browserVersion || initialValues[terms] != version)
                {
                    browserApprovalStatus.Text = "Simpan izin Navigasi browser dan syarat lokal terlebih dahulu.";
                    return;
                }
                if (!TryBrowserIdentity(browserName, out string executable, out string receipt))
                {
                    browserApprovalStatus.Text = "Executable terdaftar tidak ditemukan secara unik atau identitas tidak dapat dibaca.";
                    return;
                }
                if (MessageBox.Show(this,
                    "Setujui navigasi YouTube/Google menggunakan executable ini?\n\n" + executable +
                    "\n\nAlamat/pencarian dikirim ke browser dan situs tujuan. Tidak membaca profil atau halaman. Persetujuan ini hanya untuk identitas file saat ini.",
                    "Capri · Persetujuan browser khusus", MessageBoxButtons.YesNo, MessageBoxIcon.Warning,
                    MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
                if (SafeEnvSettings.TrySave(projectRoot, new Dictionary<string,string> { [key] = receipt }, out _))
                {
                    initialValues[key] = receipt;
                    browserApprovalStatus.Text = BrowserStatus() + ". Restart Capri untuk izin baru.";
                }
                else browserApprovalStatus.Text = "Gagal menyimpan persetujuan browser.";
            }));
            panel.Controls.Add(MakeButton("CABUT IDENTITAS " + browserName.ToUpperInvariant(), (_, _) =>
            {
                if (SafeEnvSettings.TrySave(projectRoot, new Dictionary<string,string> { [key] = "off" }, out _))
                {
                    initialValues[key] = "off";
                    browserApprovalStatus.Text = BrowserStatus();
                }
                else browserApprovalStatus.Text = "Gagal mencabut persetujuan browser.";
            }));
        }
        const string appLaunchKey = "SATOU_CAPRI_SUITE_APP_LAUNCH";
        const string appLaunchVersion = "ciae-app-v1";
        const string windowKey = "SATOU_CAPRI_SUITE_REGISTERED_WINDOW";
        const string windowVersion = "ciae-window-v1";
        var windowChoice = new CheckBox {
            Text = "Izinkan kontrol jendela aplikasi terdaftar",
            Checked = saved && initialValues[windowKey] == windowVersion,
            AutoSize = true, BackColor = Surface, ForeColor = Foreground,
        };
        panel.Controls.Add(SettingRow("Active Application Control · CIAE",
            "Fokus, minimize, maximize dan restore satu jendela unik aplikasi dalam daftar Generic Launch. Memerlukan izin Discovery, Windows dan Generic Launch. Default OFF. Tidak membaca isi atau menutup aplikasi.", windowChoice, 132));
        const string planKey = "SATOU_CAPRI_SUITE_TASK_PLAN";
        const string planVersion = "ciae-plan-v1";
        var planChoice = new CheckBox {
            Text = "Izinkan urutan tindakan aplikasi (CIAE)",
            Checked = saved && initialValues[planKey] == planVersion,
            AutoSize = true, BackColor = Surface, ForeColor = Foreground,
        };
        panel.Controls.Add(SettingRow("Task Planner · CIAE",
            "Urutan 2–4 perintah eksplisit aplikasi terdaftar. Memerlukan Orkestrasi dan izin setiap langkah. Berhenti jika hasil antara belum terverifikasi. Navigasi browser hanya sebagai langkah terakhir. Default OFF.", planChoice, 144));
        const string reviewKey = "SATOU_CAPRI_INTENT_REVIEW";
        const string reviewVersion = "ciae-review-v1";
        var intentReviewChoice = new CheckBox {
            Text = "Review perintah natural dengan Qwen lokal",
            Checked = saved && initialValues[reviewKey] == reviewVersion,
            AutoSize = true, BackColor = Surface, ForeColor = Foreground,
        };
        panel.Controls.Add(SettingRow("Intelligent Intent Review · CIAE",
            "Jika parser tidak mengenali perintah aplikasi, Qwen lokal dapat mengusulkan perintah yang lebih jelas. Hanya teks perintah yang dikirim ke Ollama lokal. Usulan tidak dijalankan otomatis. Default OFF.", intentReviewChoice, 144));
        const string contextKey = "SATOU_CAPRI_CONTEXT_ROUTE";
        const string contextVersion = "ciae-context-v1";
        var appLaunchChoice = new CheckBox {
            Text = "Izinkan Generic Launch (aplikasi & website)",
            Checked = saved && initialValues[appLaunchKey] == appLaunchVersion,
            AutoSize = true, BackColor = Surface, ForeColor = Foreground,
        };
        var contextChoice = new CheckBox {
            Text = "Aktifkan konteks browser selama sesi",
            Checked = saved && initialValues[contextKey] == contextVersion,
            AutoSize = true, BackColor = Surface, ForeColor = Foreground,
        };
        panel.Controls.Add(SettingRow("Application Launcher · CIAE",
            "Buka executable atau link HTTPS yang kamu setujui. Tanpa shell atau argumen. Izin Discovery memungkinkan cek jendela aplikasi (tanpa membaca isi). Website perlu izin Navigasi browser. Default OFF.", appLaunchChoice, 132));
        panel.Controls.Add(SettingRow("Working Context · CIAE",
            "Ingat browser dan situs yang terakhir diminta selama maksimal 90 detik. Instruksi lanjutan dapat memakai tujuan itu; bukan bukti tab aktif. Izin browser tetap berlaku. Default OFF.", contextChoice, 116));
        string[] appSlotKeys = Enumerable.Range(1,8).Select(i => "SATOU_CAPRI_APP_SLOT_" + i).ToArray();
        bool listOk=TryReadLaunchList(out var launchRows,out bool listExists);
        int skippedLegacy=0;
        // Preserve only exact matching legacy identity; changed paths need approval.
        if (listOk && !listExists)
        {
            foreach (string key in appSlotKeys)
            {
                string value=initialValues[key];
                if (value=="off") continue;
                var parts=value.Split(':');
                if (parts.Length==3 && ValidLaunchName(parts[1]) &&
                    !launchRows.Any(r=>r.name==parts[1]) &&
                    TryBrowserIdentity(parts[1],out string previousPath,out string previousDigest) &&
                    previousDigest=="h41-explicit-v1:"+parts[2])
                    launchRows.Add(new LaunchListEntry(parts[1],"app",previousPath,previousDigest));
                else skippedLegacy++;
            }
        }
        panel.Controls.Add(TextLine("GENERIC LAUNCH // DAFTAR APLIKASI & WEBSITE",42,true));
        // Large list is a direct Stack child, never a two-column SettingRow
        // editor: SettingRow centers controls at PreferredSize.Height and can
        // collapse a ListBox when the host is resized.
        var appList=new ListBox {
            Width=560,Height=264,BackColor=Surface,ForeColor=Foreground,
            BorderStyle=BorderStyle.FixedSingle,HorizontalScrollbar=false,
            IntegralHeight=false,DrawMode=DrawMode.OwnerDrawFixed,
            Font=new Font("Segoe UI",10f),ItemHeight=46,
            Margin=new Padding(0,0,0,6),AccessibleName="Daftar shortcut aplikasi dan website"
        };
        DarkNative(appList);
        appList.DrawItem += (_, e) => {
            if (e.Index<0 || e.Index>=launchRows.Count) return;
            var item=launchRows[e.Index];
            bool selected=(e.State & DrawItemState.Selected)!=0;
            Color bg=selected ? Color.FromArgb(76,38,69) : Surface;
            using var brush=new SolidBrush(bg);
            e.Graphics.FillRectangle(brush,e.Bounds);
            int width=Math.Max(0,e.Bounds.Width-24);
            if (width>0) {
                var nameBounds=new Rectangle(e.Bounds.X+12,e.Bounds.Y+4,width,19);
                var pathBounds=new Rectangle(e.Bounds.X+12,e.Bounds.Y+24,width,18);
                var flags=TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix;
                TextRenderer.DrawText(e.Graphics,item.name+"  ["+(item.kind=="app"?"APP":"WEB")+"]",
                    appList.Font,nameBounds,selected?Color.White:Foreground,flags);
                TextRenderer.DrawText(e.Graphics,item.target,appList.Font,pathBounds,
                    selected?Color.FromArgb(238,206,229):Muted,flags);
            }
            using var pen=new Pen(Border);
            e.Graphics.DrawLine(pen,e.Bounds.Left,e.Bounds.Bottom-1,e.Bounds.Right,e.Bounds.Bottom-1);
            e.DrawFocusRectangle();
        };
        var appDetail=new TextBox {
            Width=560,Height=72,Multiline=true,ReadOnly=true,WordWrap=true,
            ScrollBars=ScrollBars.Vertical,BackColor=Surface,ForeColor=Foreground,
            BorderStyle=BorderStyle.FixedSingle,Font=new Font("Segoe UI",9.5f),
            Margin=new Padding(0,0,0,6),AccessibleName="Path atau link shortcut terpilih"
        };
        appList.SelectedIndexChanged += (_,_) => {
            int index=appList.SelectedIndex;
            appDetail.Text=index>=0 && index<launchRows.Count ? launchRows[index].target +
                (launchRows[index].windowTarget=="" ? "" : Environment.NewLine+"Window: "+launchRows[index].windowTarget) : "";
        };
        appList.SizeChanged += (_,_)=>appList.Invalidate();
        var appStatus=TextLine(!listOk ? "Daftar tidak valid; cabut semua izin untuk reset." :
            skippedLegacy>0 ? "Beberapa identitas lama perlu disetujui ulang: "+skippedLegacy :
            "Pilih item untuk menghapus. Izin baru perlu restart.",76);
        void RefreshLaunchList()
        {
            appList.BeginUpdate();
            try {
                appList.Items.Clear();
                foreach (var item in launchRows)
                    appList.Items.Add(item.name+"  ["+(item.kind=="app"?"APP":"WEB")+"]");
                if (appList.Items.Count>0) appList.SelectedIndex=0;
                else appDetail.Text="";
            }
            finally { appList.EndUpdate(); }
            appList.Invalidate();
        }
        RefreshLaunchList();
        panel.Controls.Add(TextLine("Daftar shortcut · maksimal 128 item. Pilih item untuk melihat lokasi lengkap.",44,true));
        panel.Controls.Add(appList);
        panel.Controls.Add(TextLine("Path / link item terpilih",28));
        panel.Controls.Add(appDetail);
        panel.Controls.Add(appStatus);
        bool SaveLaunchRows(List<LaunchListEntry> next)
        {
            if (!TrySaveLaunchList(next)) { appStatus.Text="Gagal menyimpan daftar lokal."; return false; }
            launchRows=next;
            listExists=true;
            listOk=true;
            var old=appSlotKeys.ToDictionary(k=>k,_=>"off");
            bool cleared=SafeEnvSettings.TrySave(projectRoot,old,out _);
            if (cleared) foreach(var pair in old) initialValues[pair.Key]=pair.Value;
            RefreshLaunchList();
            appStatus.Text="Daftar tersimpan ("+launchRows.Count+"). Restart untuk izin baru."+
                (cleared ? "" : " Izin slot lama tidak dapat dibersihkan; daftar baru tetap diutamakan.");
            return true;
        }
        bool MayAddLaunch() => listOk && initialValues[appLaunchKey]==appLaunchVersion && initialValues[terms]==version;
        void AddLaunchRow(string name,string kind,string target,string digest)
        {
            if (!MayAddLaunch()) { appStatus.Text="Simpan izin Generic Launch dan syarat lokal dahulu."; return; }
            if (!ValidLaunchName(name)) { appStatus.Text="Nama tidak valid atau sudah dipakai tool bawaan."; return; }
            if (kind=="url" && (initialValues[browserKey]!=browserVersion || !ValidLaunchUrl(target) ||
                               name is "firefox" or "chrome" or "msedge")) {
                appStatus.Text="Website memerlukan izin Navigasi browser, nama unik, dan link HTTPS tanpa login di URL."; return;
            }
            if (kind=="app" && name is ("firefox" or "chrome" or "msedge") &&
                !string.Equals(Path.GetFileNameWithoutExtension(target),name,StringComparison.OrdinalIgnoreCase)) {
                appStatus.Text="Alias browser harus cocok dengan executable browser."; return;
            }
            if (MessageBox.Show(this,"Setujui shortcut '"+name+"'?\n\n"+target+
                "\n\n"+(kind=="app"?"Jalankan executable tanpa argumen dengan hak pengguna Windows.":
                "Buka link ini di browser default; situs menerima alamat tersebut.")+
                "\nTidak memberi izin tambahan untuk membaca atau mengendalikan isi aplikasi.",
                "Capri · Persetujuan shortcut",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,
                MessageBoxDefaultButton.Button2)!=DialogResult.Yes) return;
            var next=launchRows.Where(r=>r.name!=name).Append(new LaunchListEntry(name,kind,target,digest))
                .OrderBy(r=>r.name,StringComparer.Ordinal).ToList();
            if (next.Count>128) { appStatus.Text="Daftar penuh (128 item)."; return; }
            SaveLaunchRows(next);
        }
        var installedNames=DiscoverRegisteredNames().Where(ValidLaunchName).ToArray();
        var appSelect=MakeChoice(installedNames.Length==0?new[]{"(tidak ditemukan)"}:installedNames,0);
        panel.Controls.Add(SettingRow("Deteksi otomatis","Pilih hasil App Paths, lalu setujui identitasnya. Tidak menjalankan atau menyetujui otomatis.",appSelect,90));
        panel.Controls.Add(MakeButton("TAMBAH DARI DETEKSI",(_,_)=>{
            if (!MayAddLaunch()) { appStatus.Text="Simpan izin Generic Launch dan syarat lokal dahulu."; return; }
            if (appSelect.SelectedItem is not string name || !TryBrowserIdentity(name,out string target,out string digest)) {
                appStatus.Text="Executable tidak ditemukan secara unik."; return;
            }
            AddLaunchRow(name,"app",target,digest);
        }));
        var launchName=new TextBox { Dock=DockStyle.Fill,BackColor=Surface,ForeColor=Foreground,MaxLength=80 };
        var launchTarget=new TextBox { Dock=DockStyle.Fill,BackColor=Surface,ForeColor=Foreground,MaxLength=2048 };
        var launchKind=MakeChoice(new[]{"Aplikasi (.exe)","Website (HTTPS)"},0);
        panel.Controls.Add(SettingRow("Jenis shortcut","Aplikasi lokal atau link browser default.",launchKind,76));
        panel.Controls.Add(SettingRow("Nama perintah","Contoh: discord, steam, kampus. Ucapkan 'Buka' + nama.",launchName,78));
        panel.Controls.Add(SettingRow("Path / link","Path .exe absolut atau URL https:// yang kamu pilih sendiri.",launchTarget,84));
        panel.Controls.Add(MakeButton("BROWSE FILE .EXE",(_,_)=>{
            using var dialog=new OpenFileDialog { Filter="Executable (*.exe)|*.exe",CheckFileExists=true,Multiselect=false };
            if (dialog.ShowDialog(this)==DialogResult.OK) {
                launchKind.SelectedIndex=0;
                launchTarget.Text=dialog.FileName;
                if (string.IsNullOrWhiteSpace(launchName.Text))
                    launchName.Text=Path.GetFileNameWithoutExtension(dialog.FileName).ToLowerInvariant();
            }
        }));
        panel.Controls.Add(MakeButton("TAMBAH / PERBARUI MANUAL",(_,_)=>{
            if (!MayAddLaunch()) { appStatus.Text="Simpan izin Generic Launch dan syarat lokal dahulu."; return; }
            string name=launchName.Text.Trim().ToLowerInvariant();
            string target=launchTarget.Text.Trim();
            if (launchKind.SelectedIndex==1) AddLaunchRow(name,"url",target,"");
            else if (TryLaunchFileIdentity(target,out string full,out string digest)) AddLaunchRow(name,"app",full,digest);
            else appStatus.Text="Path executable tidak valid, terlarang, atau file tidak dapat diverifikasi.";
        }));
        panel.Controls.Add(TextLine("TARGET PROSES JENDELA // OPSIONAL",42,true));
        var windowTargetPath=new TextBox { Dock=DockStyle.Fill,BackColor=Surface,ForeColor=Foreground,MaxLength=1024 };
        panel.Controls.Add(SettingRow("Path proses jendela","Pilih item APP di daftar. Jika launcher berbeda dari proses utama, masukkan path executable proses jendela dengan nama file yang sama. Tidak mengubah path launch.",windowTargetPath,104));
        LaunchListEntry? SelectedApp() {
            int index=appList.SelectedIndex;
            return listOk && index>=0 && index<launchRows.Count && launchRows[index].kind=="app" ? launchRows[index] : null;
        }
        appList.SelectedIndexChanged += (_,_)=>windowTargetPath.Text=SelectedApp()?.windowTarget ?? "";
        windowTargetPath.Text=SelectedApp()?.windowTarget ?? "";
        panel.Controls.Add(MakeButton("DETEKSI PATH JENDELA APLIKASI TERPILIH",(_,_)=>{
            var item=SelectedApp();
            if (item==null || !MayAddLaunch() || initialValues[windowKey]!=windowVersion ||
                initialValues["SATOU_CAPRI_SUITE_DISCOVERY"]!=suiteVersion ||
                initialValues["SATOU_CAPRI_SUITE_WINDOWS"]!=suiteVersion) {
                appStatus.Text="Pilih aplikasi dan simpan izin Discovery, Windows, Generic Launch dan Active Application Control dahulu."; return;
            }
            var candidates=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            try {
                var processes=Process.GetProcessesByName(Path.GetFileNameWithoutExtension(item.target));
                try {
                    foreach(var process in processes.Take(128)) {
                        try {
                            if(process.MainWindowHandle!=IntPtr.Zero && process.MainModule?.FileName is string candidate &&
                               ValidManualPathSyntax(candidate) &&
                               string.Equals(Path.GetFileName(candidate),Path.GetFileName(item.target),StringComparison.OrdinalIgnoreCase))
                                candidates.Add(candidate);
                        } catch (Exception ex) when (ex is InvalidOperationException or Win32Exception or NotSupportedException or System.Security.SecurityException) {}
                    }
                    if(processes.Length>128) { appStatus.Text="Terlalu banyak proses; pilih path manual."; return; }
                } finally { foreach(var process in processes) process.Dispose(); }
            } catch (Exception ex) when (ex is InvalidOperationException or Win32Exception or ArgumentException or NotSupportedException or System.Security.SecurityException) {
                appStatus.Text="Deteksi proses tidak tersedia."; return;
            }
            if(candidates.Count!=1) { appStatus.Text="Path proses jendela belum unik. Buka aplikasi dahulu atau gunakan Browse."; return; }
            windowTargetPath.Text=candidates.Single();
            appStatus.Text="Kandidat terdeteksi. Periksa path lalu setujui; belum ada izin baru.";
        }));
        panel.Controls.Add(MakeButton("BROWSE PATH PROSES JENDELA",(_,_)=>{
            using var dialog=new OpenFileDialog { Filter="Executable (*.exe)|*.exe",CheckFileExists=true,Multiselect=false };
            if(dialog.ShowDialog(this)==DialogResult.OK) windowTargetPath.Text=dialog.FileName;
        }));
        panel.Controls.Add(MakeButton("SETUJUI TARGET PROSES JENDELA",(_,_)=>{
            var item=SelectedApp();
            if(item==null || !MayAddLaunch() || initialValues[windowKey]!=windowVersion) {
                appStatus.Text="Pilih item aplikasi dan simpan izin Active Application Control dahulu."; return;
            }
            string raw=windowTargetPath.Text.Trim();
            if(!TryLaunchFileIdentity(raw,out string full,out string digest,512L*1024*1024) ||
               !string.Equals(Path.GetFileName(full),Path.GetFileName(item.target),StringComparison.OrdinalIgnoreCase)) {
                appStatus.Text="Path proses tidak valid, nama file berbeda, atau ukuran melebihi 512 MiB."; return;
            }
            if(MessageBox.Show(this,"Setujui proses pemilik jendela untuk '"+item.name+"'?\n\n"+full+
                "\n\nHanya untuk verifikasi dan kontrol jendela. Path launch tetap "+item.target+
                "\nPeriksa bahwa file ini benar milik aplikasi yang kamu maksud.",
                "Capri · Persetujuan proses jendela",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,
                MessageBoxDefaultButton.Button2)!=DialogResult.Yes) return;
            SaveLaunchRows(launchRows.Select(r=>r==item ? r with {windowTarget=full,windowDigest=digest} : r).ToList());
        }));
        panel.Controls.Add(MakeButton("HAPUS TARGET PROSES JENDELA",(_,_)=>{
            var item=SelectedApp();
            if(item!=null && item.windowTarget!="")
                SaveLaunchRows(launchRows.Select(r=>r==item ? r with {windowTarget="",windowDigest=""} : r).ToList());
        }));
        panel.Controls.Add(MakeButton("SIMPAN / MIGRASI DAFTAR",(_,_)=>{
            if (!MayAddLaunch()) { appStatus.Text="Simpan izin Generic Launch dan syarat lokal dahulu."; return; }
            if (MessageBox.Show(this,"Simpan daftar ini dan gantikan persetujuan slot lama?","Capri · Migrasi",MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)==DialogResult.Yes)
                SaveLaunchRows(launchRows.ToList());
        }));
        panel.Controls.Add(MakeButton("HAPUS ITEM TERPILIH",(_,_)=>{
            if (!listOk || appList.SelectedIndex<0 || appList.SelectedIndex>=launchRows.Count) return;
            var next=launchRows.ToList();
            next.RemoveAt(appList.SelectedIndex);
            SaveLaunchRows(next);
        }));
        const string adaptiveKey = "SATOU_CAPRI_ADAPTIVE_ROUTE";
        const string adaptiveVersion = "h40-adaptive-v1";
        var adaptiveChoice = new CheckBox {
            Text = "Aktifkan Adaptive Routing lokal (H40)",
            Checked = saved && initialValues[adaptiveKey] == adaptiveVersion,
            AutoSize = true, BackColor = Surface, ForeColor = Foreground,
        };
        panel.Controls.Add(SettingRow("Adaptive Routing · H40",
            "Kenali variasi instruksi eksplisit untuk aplikasi bawaan yang didukung. Tetap memerlukan kategori tool dan mode Otomatis; suara perlu F8 dan izin Voice. Tidak memberi akses cloud, aplikasi baru, atau eksekusi dari proposal model. Default OFF.", adaptiveChoice, 132));
        var accepted = new CheckBox {
            Text = "Saya menyetujui akses lokal berulang untuk tool terpilih.",
            Checked = saved, AutoSize = true, BackColor = Surface, ForeColor = Foreground,
        };
        panel.Controls.Add(TextLine(
            "Syarat h36-suite-v1: kategori yang dicentang mengizinkan operasi lokal yang dijelaskan, hanya saat kamu memberi instruksi yang dikenali. " +
            "Izin lama tetap terbatas pada scope aslinya. Navigasi browser memiliki persetujuan h41-browser-v1 terpisah; permintaan pencarian dikirim ke situs tujuan. Beberapa hasil seperti isi UI, judul jendela, clipboard dan notifikasi bisa sensitif; hasil tampil di Chat lokal " +
            "dan tidak dikirim ke model. Screenshot dapat tersimpan di workspace. Tidak ada shell bebas, force-close, transaksi, pengiriman pesan atau input fisik mentah. " +
            "STOP/ESC/F9, perubahan sesi, Gesture dan audit dapat membatalkan langkah berikutnya; aksi yang sudah terkirim tidak selalu bisa dibatalkan. " +
            "Tool suite: maksimal 120 langkah per proses, jeda 0,5 detik antarpermintaan. Tool lama tetap 20 panggilan dan 2 detik. Cabut izin kapan saja.", 220));
        panel.Controls.Add(SettingRow("Syarat & Ketentuan", "Centang untuk menyimpan izin berulang.", accepted, 86));
        var status = TextLine(saved ? "Izin tersimpan; dapat dicabut kapan saja." : "Belum ada izin berulang.", 60);
        status.ForeColor = Accent;
        panel.Controls.Add(status);

        saveAllCommandGrantsButton.Click += (_, _) => {
            if (CapriCommandGrantCatalog.Items.Count == 0) {
                status.Text = "Katalog izin perintah kosong; tidak ada yang disimpan.";
                return;
            }
            if (MessageBox.Show(this,
                "Simpan grant individual untuk SEMUA perintah yang terdaftar?\\n\\n" +
                "Grant ini TIDAK mengaktifkan Mode Tool Calling atau izin kategori. " +
                "Izin kategori dan persetujuan target tetap wajib. Perintah sensitif " +
                "tetap meminta popup IZINKAN SEKALI. Workflow belum dapat dieksekusi " +
                "tanpa executor per-langkah.\\n\\nLanjutkan?",
                "Capri · Simpan Semua Grant Individual",
                MessageBoxButtons.YesNo, MessageBoxIcon.Warning,
                MessageBoxDefaultButton.Button2) != DialogResult.Yes)
                return;

            var commandValues = new Dictionary<string, string>(StringComparer.Ordinal) {
                [terms] = version,
            };
            foreach (var item in CapriCommandGrantCatalog.Items)
                commandValues[item.Key] = CapriCommandGrantCatalog.Version;

            if (!SafeEnvSettings.TrySave(projectRoot, commandValues, out string response)) {
                status.Text = "Gagal menyimpan grant individual: " + response;
                return;
            }

            for (int i = 0; i < commandGrantList.Items.Count; i++)
                commandGrantList.SetItemChecked(i, true);
            foreach (var pair in commandValues)
                initialValues[pair.Key] = pair.Value;
            accepted.Checked = true;
            status.Text = "Semua grant individual tersimpan. Mode dan izin kategori tetap mengikuti pilihan terpisah.";
        };

        panel.Controls.Add(MakeButton("SIMPAN MODE & IZIN TOOL LOKAL · restart Capri", (_, _) => {
            string selectedMode = modeChoice.SelectedIndex == 2 ? "auto" :
                                  modeChoice.SelectedIndex == 1 ? "suggest" : "off";
            bool hasGrant = choices.Any(c => c.Checked) || inventoryChoice.Checked || suiteChoices.Any(c => c.Checked) || commandGrantList.CheckedItems.Count > 0 || browserChoice.Checked || adaptiveChoice.Checked || appLaunchChoice.Checked || contextChoice.Checked || windowChoice.Checked || planChoice.Checked || intentReviewChoice.Checked;
            if (hasGrant && !accepted.Checked) {
                status.Text = "Centang persetujuan syarat atau hapus pilihan tool.";
                return;
            }
            if (hasGrant && MessageBox.Show(this,
                "Simpan izin lokal berulang untuk kategori dan tool yang dipilih? Beberapa operasi dapat mengubah UI, jendela, dan clipboard. Hanya scope yang dijelaskan; bukan izin cloud.",
                "Capri · Izin Tool Lokal", MessageBoxButtons.YesNo, MessageBoxIcon.Warning,
                MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
            var values = new Dictionary<string, string>(StringComparer.Ordinal) {
                [mode] = selectedMode, [terms] = hasGrant ? version : "off",
            };
            for (int i = 0; i < keys.Length; i++) values[keys[i]] = choices[i].Checked ? "true" : "false";
            values[inventoryKey] = inventoryChoice.Checked ? inventoryVersion : "off";
            values[browserKey] = browserChoice.Checked ? browserVersion : "off";
            values[adaptiveKey] = adaptiveChoice.Checked ? adaptiveVersion : "off";
            values[appLaunchKey] = appLaunchChoice.Checked ? appLaunchVersion : "off";
            values[contextKey] = contextChoice.Checked ? contextVersion : "off";
            values[windowKey] = windowChoice.Checked ? windowVersion : "off";
            values[planKey] = planChoice.Checked ? planVersion : "off";
            values[reviewKey] = intentReviewChoice.Checked ? reviewVersion : "off";
            for (int i = 0; i < suiteKeys.Length; i++) values[suiteKeys[i]] = suiteChoices[i].Checked ? suiteVersion : "off";
            for (int i = 0; i < CapriCommandGrantCatalog.Items.Count; i++)
            {
                var item = CapriCommandGrantCatalog.Items[i];
                values[item.Key] = commandGrantList.GetItemChecked(i)
                    ? CapriCommandGrantCatalog.Version : "off";
            }
            if (SafeEnvSettings.TrySave(projectRoot, values, out string response)) {
                foreach (var pair in values) initialValues[pair.Key] = pair.Value;
                status.Text = "Mode dan izin tersimpan. Restart Capri untuk grant baru.";
            } else status.Text = "Gagal menyimpan: " + response;
        }));
        panel.Controls.Add(MakeButton("CABUT SEMUA IZIN TOOL LOKAL", (_, _) => {
            var values = new Dictionary<string, string>(StringComparer.Ordinal) {
                [mode] = "off", [terms] = "off",
            };
            foreach (string key in keys) values[key] = "false";
            values[inventoryKey] = "off";
            values[browserKey] = "off";
            foreach (string name in approvedBrowsers) values[BrowserReceiptKey(name)] = "off";
            values[adaptiveKey] = "off";
            values[appLaunchKey] = "off";
            values[contextKey] = "off";
            values[windowKey] = "off";
            values[planKey] = "off";
            values[reviewKey] = "off";
            foreach (string key in appSlotKeys) values[key] = "off";
            foreach (string key in suiteKeys) values[key] = "off";
            foreach (var item in CapriCommandGrantCatalog.Items)
                values[item.Key] = "off";
            if (SafeEnvSettings.TrySave(projectRoot, values, out string response)) {
                foreach (var pair in values) initialValues[pair.Key] = pair.Value;
                foreach (var choice in choices) choice.Checked = false;
                inventoryChoice.Checked = false;
                browserChoice.Checked = false;
                browserApprovalStatus.Text = BrowserStatus();
                adaptiveChoice.Checked = false;
                appLaunchChoice.Checked = false;
                contextChoice.Checked = false;
                windowChoice.Checked = false;
                planChoice.Checked = false;
                intentReviewChoice.Checked = false;
                if (!SaveLaunchRows(new List<LaunchListEntry>()))
                    appStatus.Text="Izin global OFF, tetapi daftar belum dapat dihapus. Jangan aktifkan kembali sebelum reset.";
                foreach (var choice in suiteChoices) choice.Checked = false;
                for (int i = 0; i < commandGrantList.Items.Count; i++)
                    commandGrantList.SetItemChecked(i, false);
                accepted.Checked = false;
                modeChoice.SelectedIndex = 0;
                status.Text = "Semua izin tool lokal dicabut.";
            } else status.Text = "Gagal mencabut: " + response;
        }));
    }

    private void BuildCapriScreenTools(FlowLayoutPanel panel)
    {
        panel.Controls.Add(TextLine("CAPRI // SCREEN TOOLS (LOKAL)", 36, true));
        panel.Controls.Add(TextLine(
            "Preferensi S9 terpisah dari izin cloud dan PC Control. " +
            "Simpan lalu restart Capri. Setiap capture/OCR/find tetap memerlukan dialog izin baru; " +
            "tidak ada pembacaan layar otomatis.", 105));
        string[] keys = { "SATOU_SCREEN_CAPTURE_ENABLED", "SATOU_SCREEN_OCR_ENABLED",
                          "SATOU_WINDOW_INSPECTION_ENABLED" };
        string[] names = { "Screenshot", "OCR lokal", "UIA / jendela" };
        string[] descriptions = {
            "Mengizinkan permintaan screenshot/area. PNG tersimpan lokal jika diminta.",
            "Membaca teks dengan Tesseract. Teks OCR hanya di viewer lokal sementara.",
            "Diperlukan untuk Text Finder (UIA + OCR) dan scope jendela di bawah kursor."
        };
        var boxes = new CheckBox[keys.Length];
        for (int i = 0; i < keys.Length; i++)
        {
            boxes[i] = new CheckBox {
                Text = "Aktifkan untuk permintaan berikutnya",
                Checked = initialValues.TryGetValue(keys[i], out var v) && v == "true",
                AutoSize = true, BackColor = Surface, ForeColor = Foreground
            };
            panel.Controls.Add(SettingRow(names[i], descriptions[i], boxes[i], 94));
        }
        var mode = MakeChoice(new[] { "Fallback · UIA dahulu", "Combined · UIA + OCR" },
            initialValues.TryGetValue("SATOU_SCREEN_SEARCH_MODE", out var m) && m == "combined" ? 1 : 0);
        panel.Controls.Add(SettingRow("Text Finder mode",
            "Fallback lebih ringan; Combined juga menjalankan OCR ketika UIA menemukan hasil.", mode, 94));
        var status = TextLine("Izin tersimpan tidak menyalakan layar. Restart diperlukan.", 62);
        status.ForeColor = Accent;
        panel.Controls.Add(status);
        panel.Controls.Add(MakeButton("SIMPAN SCREEN TOOLS · restart Capri", (_, _) => {
            var values = new Dictionary<string, string>(StringComparer.Ordinal);
            for (int i = 0; i < keys.Length; i++) values[keys[i]] = boxes[i].Checked ? "true" : "false";
            values["SATOU_SCREEN_SEARCH_MODE"] = mode.SelectedIndex == 1 ? "combined" : "fallback";
            if (SafeEnvSettings.TrySave(projectRoot, values, out string response))
            {
                foreach (var pair in values) initialValues[pair.Key] = pair.Value;
                status.Text = "Tersimpan; restart Capri untuk menerapkan perubahan, termasuk OFF.";
            }
            else status.Text = "Gagal menyimpan: " + response;
        }));
        panel.Controls.Add(MakeButton("PREVIEW PANDUAN SCREEN TOOLS", (_, _) =>
            MessageBox.Show(this, CapriScreenCommandPolicy.Help +
                "\n\nPreview ini tidak membaca layar atau menjalankan OCR.",
                "Capri · Panduan lokal", MessageBoxButtons.OK, MessageBoxIcon.Information)));
    }

    private Panel BuildCapriPcControl()
    {
        var page = NewPage("Capri PC Control");
        pcControlPage = page;
        var panel = Stack(page);
        var saved = CapriPcControlPreferences.Load(projectRoot);

        BuildCapriLocalToolPermissions(panel);
        BuildCapriScreenTools(panel);

        panel.Controls.Add(TextLine("CAPRI // PC CONTROL MANAGER", 36, true));
        panel.Controls.Add(TextLine(
            "Agent Desktop sudah tersedia untuk tool baca-saja yang punya popup izin sendiri. " +
            "Mode PC di halaman ini hanya mengatur sesi dan handoff, BUKAN izin klik, " +
            "ketik, clipboard, screenshot atau instruksi otomatis. OFF saat startup.",
            95));

        var enabled = new CheckBox {
            Text = "Izinkan sesi PC read-only manual (default OFF)",
            Checked = saved.Enabled,
            AutoSize = true, BackColor = Surface, ForeColor = Foreground
        };
        var modeChoice = MakeChoice(
            new[] { "Ask First · selalu minta izin", "Manual · tindakan eksplisit saja" },
            saved.ApprovalMode == "manual" ? 1 : 0);
        var saveLabel = TextLine("Preferensi tersimpan secara lokal. Sesi tetap OFF.", 46);
        saveLabel.ForeColor = Muted;

        void Persist(CapriPcControlPreferences next)
        {
            if (!CapriPcControlPreferences.Save(projectRoot, next))
            {
                saveLabel.Text = "Gagal menyimpan preferensi PC. Perubahan dibatalkan.";
                enabled.CheckedChanged -= ToggleEnabled;
                enabled.Checked = saved.Enabled;
                enabled.CheckedChanged += ToggleEnabled;
                modeChoice.SelectedIndexChanged -= ToggleMode;
                modeChoice.SelectedIndex = saved.ApprovalMode == "manual" ? 1 : 0;
                modeChoice.SelectedIndexChanged += ToggleMode;
                return;
            }
            saved = next;
            if (!saved.Enabled) stopPcSession?.Invoke();
            saveLabel.Text = "Tersimpan lokal; tidak memberikan izin PC otomatis.";
        }
        void ToggleEnabled(object? _, EventArgs __) =>
            Persist(saved with { Enabled = enabled.Checked });
        void ToggleMode(object? _, EventArgs __) =>
            Persist(saved with { ApprovalMode = modeChoice.SelectedIndex == 1
                ? "manual" : "ask_first" });

        enabled.CheckedChanged += ToggleEnabled;
        modeChoice.SelectedIndexChanged += ToggleMode;
        panel.Controls.Add(SettingRow("PC Control (opt-in)",
            "Pengaturan ini hanya memungkinkan sesi manual. Belum ada aksi Agent Desktop baru.",
            enabled, 92));
        panel.Controls.Add(SettingRow("Mode persetujuan",
            "Keduanya tetap memerlukan konfirmasi setiap tool. Automatic tidak tersedia.",
            modeChoice, 90));
        panel.Controls.Add(saveLabel);
        panel.Controls.Add(TextLine("PHYSICAL MOUSE TAKEOVER", 34, true));
        panel.Controls.Add(TextLine(
            "Di luar halaman PC Control yang sedang aktif, gerakan mouse " +
            "minimal 6 px per polling membuat PC PAUSED. Saat kamu bernavigasi " +
            "di halaman ini atau dialog izin lokal, gerakan mouse diizinkan " +
            "hanya untuk memilih dan menyetujui aksi. Setelah izin dikirim, " +
            "gerakan baru kembali memicu PAUSE. Tidak pulih otomatis; " +
            "klik LANJUTKAN dan setujui sesi baru.",
            112));

        var status = TextLine("PC OFF", 48, true);
        status.ForeColor = Accent;
        panel.Controls.Add(status);
        var actions = new FlowLayoutPanel {
            Width = 560, Height = 46, WrapContents = false, BackColor = Background,
        };
        Button Add(string text, int width, Action handler)
        {
            var button = new Button {
                Text = text, Width = width, Height = 34,
                FlatStyle = FlatStyle.Flat, BackColor = Surface, ForeColor = Foreground,
                Cursor = Cursors.Hand, Margin = new Padding(0, 0, 6, 0)
            };
            button.FlatAppearance.BorderColor = Border;
            button.Click += (_, _) => handler();
            actions.Controls.Add(button);
            return button;
        }
        Action? refreshActionStatus = null;
        void Refresh()
        {
            status.Text = readPcStatus?.Invoke() ?? "PC OFF";
            refreshActionStatus?.Invoke();
        }
        Add("MULAI READ-ONLY", 171, () => {
            if (MessageBox.Show(this,
                "Mulai sesi PC read-only? Ini tidak memberi izin klik, ketik, " +
                "atau pengendalian aplikasi. Setiap tool masih meminta izin sendiri.",
                "Capri · Persetujuan PC", MessageBoxButtons.YesNo,
                MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.Yes)
                return;
            saveLabel.Text = startPcSession?.Invoke(true) ?? "PC tidak tersedia.";
            Refresh();
        });
        Add("LANJUTKAN", 146, () => {
            if (MessageBox.Show(this,
                "Lanjutkan sesi PC setelah mouse takeover? Tidak ada aksi klik/ketik " +
                "otomatis yang diizinkan.",
                "Capri · Re-arm PC", MessageBoxButtons.YesNo,
                MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.Yes)
                return;
            saveLabel.Text = resumePcSession?.Invoke(true) ?? "PC tidak tersedia.";
            Refresh();
        });
        Add("STOP PC", 109, () => {
            saveLabel.Text = stopPcSession?.Invoke() ?? "PC OFF";
            Refresh();
        });
        panel.Controls.Add(actions);
        panel.Controls.Add(TextLine("H36-C3B // AKSI MANUAL NOTEPAD", 38, true));
        panel.Controls.Add(TextLine(
            "Hanya fokus satu Notepad yang sudah terbuka. Navigasi mouse " +
            "di halaman PC Control saat aktif diizinkan untuk memilih aksi " +
            "dan menyetujui popup. Gerakkan mouse ke luar Settings atau " +
            "setelah aksi disetujui untuk menguji PAUSE yang aman.",
            94));
        var focusButton = new Button {
            Text = "PRATINJAU FOKUS NOTEPAD", Width = 270, Height = 36,
            FlatStyle = FlatStyle.Flat, BackColor = Surface, ForeColor = Foreground,
            Cursor = Cursors.Hand,
        };
        focusButton.FlatAppearance.BorderColor = Border;
        var actionStatus = TextLine(
            "Notepad: siap jika PC READ-ONLY dan Python tersinkron.", 62, true);
        actionStatus.ForeColor = Accent;
        refreshActionStatus = () => actionStatus.Text =
            readPcActionStatus?.Invoke() ?? actionStatus.Text;
        focusButton.Click += (_, _) => {
            string message = requestPcFocus?.Invoke() ??
                "Aksi Notepad tidak tersedia.";
            actionStatus.Text = message;
            Refresh();
        };
        if (requestPcFocus != null)
        {
            panel.Controls.Add(focusButton);
            panel.Controls.Add(actionStatus);
        }
        panel.Controls.Add(TextLine(
            "Gesture harus STOP sebelum mode PC aktif. Untuk kembali ke Gesture, " +
            "STOP PC dahulu, lalu gunakan Mulai Gesture. F12 khusus STOP Gesture. " +
            "Mode PC tidak mengetik atau klik; fokus Notepad hanya dengan izin aksi baru.",
            84));
        Refresh();

        var refreshTimer = new System.Windows.Forms.Timer { Interval = 300 };
        refreshTimer.Tick += (_, _) => {
            if (!page.IsDisposed && page.Visible && Visible) Refresh();
        };
        page.VisibleChanged += (_, _) => {
            if (page.Visible && Visible) { Refresh(); refreshTimer.Start(); }
            else refreshTimer.Stop();
        };
        page.Disposed += (_, _) => {
            if (ReferenceEquals(pcControlPage, page)) pcControlPage = null;
            refreshTimer.Stop();
            refreshTimer.Dispose();
        };
        return page;
    }

    private Panel BuildCapriGesture()
    {
        var page = NewPage("Capri Gesture");
        var panel = Stack(page);
        var current = readGesture!();
        panel.Controls.Add(TextLine("CAPRI // GESTURE CONTROL", 34, true));
        panel.Controls.Add(TextLine(
            "Gesture lokal Windows. Kamera OFF saat aplikasi dibuka. " +
            "Setting tersimpan untuk sesi BERIKUTNYA, bukan mengubah sesi aktif.", 69));
        panel.Controls.Add(TextLine(
            "Gesture Mapping yang telah disimpan adalah sumber aksi " +
            "untuk Start SESI BARU. Bila belum ada mapping, mode G15 lama: " +
            "kepalan scroll, jempol+telunjuk tahan kiri, Peace tahan kanan. " +
            "Telapak terbuka/F12 selalu melepaskan tombol. " +
            "Atur pose dan aksi di halaman Gesture Mapping.", 110));

        // G16: Single Capri control surface for Chat, history and Mic while
        // Gesture remains a separately consented process. No direct voice
        // device or camera activation occurs from rendering this page.
        panel.Controls.Add(TextLine("VOICE & CHAT // SATU SESI CAPRI", 34, true));
        var voiceStatusLabel = TextLine("VOICE · Menunggu status", 40, true);
        voiceStatusLabel.ForeColor = Accent;
        panel.Controls.Add(voiceStatusLabel);
        panel.Controls.Add(TextLine(
            "Chat dan All Chat memakai riwayat Capri yang sama. Mic hanya aktif " +
            "setelah voice.ready dari Python. F9/F8/F7 tetap tersedia; " +
            "Gesture F12 tetap STOP darurat.", 73));
        var voiceActions = new FlowLayoutPanel {
            Width = 530, Height = 46, BackColor = Background
        };
        Button VoiceAction(string label, Action? action, int width)
        {
            var button = new Button {
                Text = label, Width = width, Height = 36,
                FlatStyle = FlatStyle.Flat, BackColor = Surface,
                ForeColor = Foreground, Enabled = action != null
            };
            button.Click += (_, _) => action?.Invoke();
            voiceActions.Controls.Add(button);
            return button;
        }
        VoiceAction("BUKA CHAT", openUnifiedChat, 140);
        VoiceAction("ALL CHAT", openUnifiedHistory, 140);
        var voiceMic = VoiceAction("MIC · MULAI/KIRIM", toggleUnifiedMic, 171);
        void RefreshUnifiedVoice()
        {
            voiceStatusLabel.Text = readUnifiedVoiceStatus?.Invoke() ??
                "VOICE · Status tidak tersedia";
            voiceMic.Enabled = toggleUnifiedMic != null &&
                canUseUnifiedMic?.Invoke() == true;
        }
        RefreshUnifiedVoice();
        panel.Controls.Add(voiceActions);
        panel.Controls.Add(TextLine("HOLD-TO-TALK // IZIN MIC TERPISAH", 34, true));
        var micHoldEnabled = new CheckBox {
            Text = "Izinkan gesture Hold-to-Talk pada sesi berikutnya",
            AutoSize = true, Checked = current.HoldToTalkEnabled,
            BackColor = Surface, ForeColor = Foreground
        };
        panel.Controls.Add(SettingRow("Gesture Mic (opt-in)",
            "Default OFF. Memilih ON tidak langsung menyalakan mic. " +
            "Ketika Start Gesture, izin mic diminta lagi secara terpisah.",
            micHoldEnabled, 94));
        var micPoseChoices = CapriGesturePreferences.HoldToTalkPoseChoices;
        var micPoseLabels = new[] {
            "🖐️ Kelingking", "🖐️ Manis", "🖕 Tengah", "👍 Jempol",
            "🤙 Shaka", "☝️ Telunjuk", "✊ Kepalan", "🤏 Jempol + Telunjuk",
            "✌️ Peace", "👌 OK", "🤘 Horns", "🤟 I Love You",
            "👍3 Jempol + Telunjuk + Tengah", "✌️3 Telunjuk + Tengah + Manis"
        };
        var micPoseSelect = MakeChoice(micPoseLabels,
            Math.Max(0, Array.IndexOf(micPoseChoices, current.HoldToTalkPose)));
        panel.Controls.Add(SettingRow("Pose Hold-to-Talk",
            "Satu-satunya pilihan pose Push-to-Talk; Gesture Mapping " +
            "hanya untuk aksi mouse/scroll. F12 tetap STOP.",
            micPoseSelect, 88));

        panel.Controls.Add(TextLine("VOICE-TO-TEXT // DIKTE WINDOWS", 34, true));
        var dictationEnabled = new CheckBox {
            Text = "Aktifkan dikte langsung pada sesi berikutnya",
            AutoSize = true, Checked = current.DictationEnabled,
            BackColor = Surface, ForeColor = Foreground
        };
        panel.Controls.Add(SettingRow("Dikte universal (opt-in)",
            "Tahan pose untuk bicara, lepas untuk mengetik pada kolom aktif. " +
            "Whisper lokal; bukan pesan AI. Tidak menekan Enter otomatis.",
            dictationEnabled, 100));
        var dictationChoices = CapriGesturePreferences.DictationPoseChoices;
        var dictationPose = MakeChoice(new[] { "Belum dipilih" }.Concat(micPoseLabels).ToArray(),
            Math.Max(0, Array.IndexOf(dictationChoices, current.DictationPose)));
        panel.Controls.Add(SettingRow("Pose dikte",
            "Pilih pose bebas (nonaktifkan aksi pose itu di Gesture Mapping). " +
            "14 pose seperti Hold-to-Talk. Pilih pose berbeda dari Hold-to-Talk dan rearm. " +
            "F12/ESC membatalkan.", dictationPose, 118));
        var dictationPreview = TextLine("", 60);
        void UpdateDictationPreview()
        {
            string pose = dictationChoices[Math.Clamp(dictationPose.SelectedIndex, 0, dictationChoices.Length - 1)];
            string mic = micPoseChoices[Math.Clamp(micPoseSelect.SelectedIndex, 0, micPoseChoices.Length - 1)];
            dictationPreview.Text = !dictationEnabled.Checked ? "DIKTE OFF" :
                pose.Length == 0 || (micHoldEnabled.Checked &&
                    pose == mic)
                    ? "Pilih pose bebas dan berbeda dari Hold-to-Talk." :
                    "PREVIEW · " + pose + " → Tahan: rekam · Lepas: ketik · Tidak kirim/Enter.";
        }
        dictationEnabled.CheckedChanged += (_, _) => UpdateDictationPreview();
        dictationPose.SelectedIndexChanged += (_, _) => UpdateDictationPreview();
        micHoldEnabled.CheckedChanged += (_, _) => UpdateDictationPreview();
        micPoseSelect.SelectedIndexChanged += (_, _) => UpdateDictationPreview();
        UpdateDictationPreview();
        panel.Controls.Add(dictationPreview);

        var speed = MakeChoice(new[] { "Balanced", "Fast" },
                               current.Speed == "fast" ? 1 : 0);
        panel.Controls.Add(SettingRow("Kecepatan cursor",
            "Balanced lebih mudah dikendalikan; Fast lebih responsif.", speed, 76));
        var gain = new NumericUpDown { Minimum = 70, Maximum = 150,
            Increment = 5, Value = current.CursorSensitivity, Width = 110 };
        DarkNative(gain);
        panel.Controls.Add(SettingRow("Sensitivitas cursor (%)",
            "70–150%; hanya berlaku pada sesi baru.", gain, 76));
        // Fixed allowlist of stable MediaPipe indices, never arbitrary index.
        var cursorLandmarks = CapriGesturePreferences.CursorLandmarkChoices;
        var landmarkLabels = new[] {
            "☝ Ujung telunjuk · 8 (default)",
            "Ruas tengah telunjuk · 6",
            "Pangkal telunjuk · 5",
            "Tengah telapak · 9"
        };
        var cursorAnchor = MakeChoice(landmarkLabels,
            Math.Max(0, Array.IndexOf(cursorLandmarks, current.CursorLandmark)));
        panel.Controls.Add(SettingRow("Landmark penggerak cursor",
            "Satu titik untuk seluruh pose. Scroll tetap memakai telapak; " +
            "simpan dan Start ulang untuk menerapkan.", cursorAnchor, 92));
        // G22.3: choosing a single-finger neutral only affects rearming,
        // not the selected cursor landmark or a pose's mapped action.
        // A selected finger must already be an enabled Cursor Move rule.
        var neutralRearmChoices = CapriGesturePreferences.NeutralRearmPoseChoices;
        var neutralRearm = MakeChoice(new[] {
            "🖱 Semua pose Cursor Move · default",
            "🖐 Hanya Open Palm",
            "☝ Telunjuk · Cursor Move",
            "👍 Jempol · Cursor Move",
            "🖕 Jari tengah · Cursor Move",
            "🖐 Jari manis · Cursor Move",
            "🤙 Jari kelingking · Cursor Move"
        }, Math.Max(0, Array.IndexOf(
            neutralRearmChoices, current.NeutralRearmPose)));
        panel.Controls.Add(SettingRow("Gesture Neutral / Rearm",
            "Open Palm SELALU bisa rearm dan release. Jari pilihan juga " +
            "rearm setelah 150ms HANYA bila Gesture Mapping = Cursor Move " +
            "dan Enabled. Tidak mengubah aksi atau batas rate.",
            neutralRearm, 106));
        // G22.2: operator-configurable QUOTA and rolling window, not
        // unlimited input. Separate Drag and Scroll caps stay bounded.
        var actionRateWindows = CapriGesturePreferences.ActionRateWindowChoices;
        var rateWindow = MakeChoice(new[] {
            "5 detik · sangat responsif",
            "10 detik · responsif (default)",
            "15 detik · seimbang",
            "30 detik · konservatif"
        }, Math.Max(0, Array.IndexOf(
            actionRateWindows, current.ActionRateWindowSeconds)));
        panel.Controls.Add(SettingRow("Periode batas klik / navigasi",
            "Berlaku pada klik & Forward/Backward, setelah Simpan dan " +
            "Start baru. Rearm 150ms bisa melalui Open Palm atau " +
            "pose Cursor Move yang diizinkan.", rateWindow, 90));
        var buttonRateCounts = CapriGesturePreferences.ButtonActionLimitChoices;
        var buttonRate = MakeChoice(new[] {
            "6 aksi · ketat", "12 aksi · default",
            "20 aksi · longgar", "30 aksi · maksimum"
        }, Math.Max(0, Array.IndexOf(
            buttonRateCounts, current.ButtonActionLimit)));
        panel.Controls.Add(SettingRow("Maks. klik / navigasi",
            "Maksimum aksi yang berhasil dikirim pada periode di atas. " +
            "Tidak boleh tidak terbatas.", buttonRate, 90));
        var dragRateCounts = CapriGesturePreferences.DragActionLimitChoices;
        var dragRate = MakeChoice(new[] {
            "2 Drag · ketat",
            "4 Drag · default",
            "6 Drag · longgar"
        }, Math.Max(0, Array.IndexOf(
            dragRateCounts, current.DragActionLimit)));
        panel.Controls.Add(SettingRow("Maksimum Drag",
            "Batas Drag per periode pilihan di bawah; " +
            "juga memakai kuota klik. STOP/F12 selalu release.", dragRate, 94));
        var dragRatePeriods = CapriGesturePreferences.DragRateWindowChoices;
        var dragRatePeriod = MakeChoice(new[] {
            "10 detik · responsif",
            "20 detik · seimbang",
            "30 detik · default"
        }, Math.Max(0, Array.IndexOf(
            dragRatePeriods, current.DragRateWindowSeconds)));
        panel.Controls.Add(SettingRow("Periode batas Drag",
            "2/4/6 Drag per periode ini. Berbeda dari kuota klik; " +
            "F12 dan pelepasan tombol selalu aktif.",
            dragRatePeriod, 90));
        var scrollRateCounts = CapriGesturePreferences.ScrollActionLimitChoices;
        var scrollRate = MakeChoice(new[] {
            "50 scroll · ketat",
            "100 scroll · default",
            "150 scroll · longgar"
        }, Math.Max(0, Array.IndexOf(
            scrollRateCounts, current.ScrollActionLimit)));
        panel.Controls.Add(SettingRow("Maksimum Scroll",
            "Jumlah event per periode yang dipilih di bawah; " +
            "scroll tidak menggerakkan cursor.", scrollRate, 93));
        var scrollRatePeriods = CapriGesturePreferences.ScrollRateWindowChoices;
        var scrollRatePeriod = MakeChoice(new[] {
            "15 detik · responsif",
            "30 detik · seimbang",
            "60 detik · default"
        }, Math.Max(0, Array.IndexOf(
            scrollRatePeriods, current.ScrollRateWindowSeconds)));
        panel.Controls.Add(SettingRow("Periode batas Scroll",
            "50/100/150 event scroll per periode ini. " +
            "Tidak memindahkan cursor dan tidak menghapus rearm.",
            scrollRatePeriod, 91));
        panel.Controls.Add(TextLine(
            "RATE LIMIT // Hitungan dan periode tersimpan. " +
            "Perubahan HANYA berlaku setelah Simpan + STOP + Mulai sesi baru. " +
            "Rate C/D/S di status adalah BATAS KONFIGURASI, bukan error. " +
            "Overlay Cooldown hanya dipicu oleh BLOCKED sesungguhnya dari gate. " +
            "Gate=rearm atau physical_displacement bukan rate limit.",
            96));
        var smooth = MakeChoice(new[] { "Smooth", "Balanced", "Responsive" },
            current.Smoothing == "smooth" ? 0 :
            current.Smoothing == "responsive" ? 2 : 1);
        panel.Controls.Add(SettingRow("Smoothing movement",
            "Smooth mengurangi jitter; Responsive mengurangi lag.", smooth, 80));
        var scrollSense = new NumericUpDown { Minimum = 70, Maximum = 150,
            Increment = 5, Value = current.ScrollSensitivity, Width = 110 };
        DarkNative(scrollSense);
        panel.Controls.Add(SettingRow("Sensitivitas scroll (%)",
            "Lebih besar = lebih mudah mengaktifkan scroll ✊.", scrollSense, 80));
        var scrollAmount = MakeChoice(new[] {
            "120 unit · ringan", "240 unit · normal", "360 unit · kuat"
        }, current.ScrollUnits == 120 ? 0 : current.ScrollUnits == 360 ? 2 : 1);
        panel.Controls.Add(SettingRow("Jarak scroll",
            "Pengaruh horizontal bergantung dukungan aplikasi.", scrollAmount, 80));
        // G19.4: session duration belongs to Gesture Control, not the
        // per-pose mapping. Manual is opt-in and still ends on F12/STOP,
        // physical takeover, camera loss or any safety fault.
        var sessionMinutes = new[] { 5, 10, 15, 30, 60, 0 };
        var sessionLabels = new[] {
            "5 menit", "10 menit (default)", "15 menit",
            "30 menit", "60 menit", "Manual · hingga STOP/F12"
        };
        int sessionIndex = Array.IndexOf(sessionMinutes, current.SessionMinutes);
        var duration = MakeChoice(sessionLabels, Math.Max(0, sessionIndex));
        panel.Controls.Add(SettingRow("Durasi sesi gesture",
            "Manual tidak memiliki timeout waktu. F12/STOP, kamera " +
            "gagal, atau mouse diambil alih tetap menghentikan sesi.",
            duration, 95));
        // G24.3: display options do not start camera, alter the input
        // session or change Capri avatar TopMost. Changes apply NEXT Start.
        var previewModeIds = CapriGesturePreferences.PreviewModes;
        var previewMode = MakeChoice(new[] {
            "ON · Tampilkan preview",
            "HIDE · Jendela tersembunyi, kamera tetap aktif",
            "OFF · Tidak membuat/render jendela preview"
        }, Math.Max(0, Array.IndexOf(previewModeIds,
            current.EffectivePreviewMode)));
        panel.Controls.Add(SettingRow("Camera Preview · ON / HIDE / OFF",
            "HIDE menyimpan jendela HighGUI tanpa menggambar frame; " +
            "OFF tidak membuat jendela. Kamera dan gesture tetap aktif " +
            "setelah izin sesi. F12/STOP selalu berlaku.", previewMode, 122));
        // G24.4: two local presentation-only themes. A theme change
        // never opens a camera or modifies any gesture action/mic consent.
        var previewThemeIds = CapriGesturePreferences.PreviewThemes;
        var previewTheme = MakeChoice(new[] {
            "Night City · neon cyan / violet / cyberpunk",
            "Modern Black · hitam minimalis / monochrome",
            "Night City / Dock · magenta, cyan, panel dock"
        }, Math.Max(0, Array.IndexOf(
            previewThemeIds, current.PreviewTheme)));
        panel.Controls.Add(SettingRow("Tema Camera Preview",
            "Mengubah frame kamera, label LIVE/F12, status pose/aksi " +
            "dan warna judul Windows (jika didukung). Tidak mengubah " +
            "tema avatar atau tampilan Settings lain.", previewTheme, 115));
        // C4.1: camera-free sample for the selected HighGUI palette.
        // Paint only on Settings invalidation; never opens a camera,
        // changes gesture session/pointer, or starts another process.
        var previewThemeSample = new Panel {
            Width = 540, Height = 88, BackColor = Surface,
            Margin = new Padding(0, 0, 0, 12),
        };
        previewThemeSample.Paint += (_, args) => {
            (Color backdrop, Color plate, Color outline,
             Color glow, Color ink, string title) colors =
                previewTheme.SelectedIndex switch {
                    1 => (
                        Color.FromArgb(13, 13, 13),
                        Color.FromArgb(29, 29, 29),
                        Color.FromArgb(74, 74, 74),
                        Color.FromArgb(214, 214, 214),
                        Color.FromArgb(248, 248, 248),
                        "MODERN BLACK"),
                    2 => (
                        Color.FromArgb(19, 11, 20),
                        Color.FromArgb(42, 14, 37),
                        Color.FromArgb(232, 59, 169),
                        Color.FromArgb(245, 46, 192),
                        Color.FromArgb(249, 232, 244),
                        "NIGHT CITY / DOCK"),
                    _ => (
                        Color.FromArgb(13, 12, 21),
                        Color.FromArgb(20, 18, 34),
                        Color.FromArgb(77, 137, 206),
                        Color.FromArgb(45, 211, 241),
                        Color.FromArgb(237, 241, 244),
                        "NIGHT CITY"),
                };
            var g = args.Graphics;
            var w = previewThemeSample.ClientSize.Width;
            var h = previewThemeSample.ClientSize.Height;
            if (w < 30 || h < 30) return;
            g.Clear(colors.backdrop);
            using var fill = new SolidBrush(colors.plate);
            using var line = new Pen(colors.outline, 1);
            using var accent = new Pen(colors.glow, 2);
            using var ink = new SolidBrush(colors.ink);
            using var indicator = new SolidBrush(colors.glow);
            using var caption = new Font("Segoe UI", 9f, FontStyle.Bold);
            using var hintFont = new Font("Segoe UI", 8f, FontStyle.Regular);
            g.FillRectangle(fill, 1, 1, w - 2, 37);
            g.DrawRectangle(line, 1, 1, w - 3, h - 3);
            g.DrawLine(accent, 2, 39, w - 3, 39);
            g.DrawString("CAPRI  /  " + colors.title, caption, ink,
                new PointF(12, 10));
            g.DrawString("LIVE  ·  F12 STOP", hintFont, indicator,
                new PointF(Math.Max(14, w - 138), 12));
            g.DrawString("CONTOH WARNA  /  kamera tidak aktif", hintFont,
                ink, new PointF(12, 52));
        };
        previewTheme.SelectedIndexChanged += (_, _) =>
            previewThemeSample.Invalidate();
        panel.Controls.Add(TextLine(
            "CONTOH TEMA PREVIEW (tanpa menyalakan kamera)", 30, true));
        panel.Controls.Add(previewThemeSample);
        panel.Controls.Add(TextLine(
            "NIGHT CITY: bingkai neon, indikator cyan dan panel HUD. " +
            "MODERN BLACK: graphite, putih netral dan layout minimal. " +
            "NIGHT CITY / DOCK: panel gelap-magenta bergaya dock Capri " +
            "dengan accent cyan. Ketiga tema mempertahankan skeleton, " +
            "deadzone dan status gesture. Berlaku setelah Stop/Start.", 108));
        // G24.5b: cosmetic gate-state text, never sends OS input.
        panel.Controls.Add(TextLine(
            "CURSOR FEEDBACK // GESTURE STATE", 34, true));
        var cursorFeedbackEnabled = new CheckBox {
            Text = "Tampilkan status gesture di dekat kursor",
            Checked = current.CursorFeedbackEnabled, AutoSize = true,
            BackColor = Surface, ForeColor = Foreground
        };
        panel.Controls.Add(SettingRow("Teks indikator ON / OFF",
            "Status: Rearm, Hold, Cooldown, Rate Limit dan Handoff. " +
            "Muncul saat gesture menunggu input; tidak mengambil alih " +
            "gerakan kursor/klik. Tidak tampil saat input aktif.",
            cursorFeedbackEnabled, 103));
        var cursorFeedbackText = new TextBox {
            Text = current.CursorFeedbackText, MaxLength = 24,
            Width = 240, BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle
        };
        panel.Controls.Add(SettingRow("Teks status · Cooldown",
            "Jeda antar-aksi (bukan kuota rate). Bisa custom 1–24 " +
            "karakter. Pengaturan lama Cooldown tetap dipertahankan.",
            cursorFeedbackText, 88));
        TextBox StateText(string text) => new() {
            Text = text, MaxLength = 24, Width = 240,
            BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle
        };
        var rearmText = StateText(current.CursorFeedbackRearmText);
        var holdText = StateText(current.CursorFeedbackHoldText);
        var rateText = StateText(current.CursorFeedbackRateText);
        var handoffText = StateText(current.CursorFeedbackHandoffText);
        panel.Controls.Add(SettingRow("Teks status · Rearm",
            "Horns atau aksi lain belum boleh dipicu ulang. " +
            "Kembali ke pose rearm pilihan selama 150 ms.",
            rearmText, 86));
        panel.Controls.Add(SettingRow("Teks status · Hold / Dwell",
            "Pose/gerakan masih dalam waktu tunggu stabil.",
            holdText, 82));
        panel.Controls.Add(SettingRow("Teks status · Rate Limit",
            "Kuota benar-benar menolak percobaan input baru.",
            rateText, 82));
        panel.Controls.Add(SettingRow("Teks status · Handoff",
            "Gesture ditahan karena pengguna menggerakkan mouse fisik " +
            "atau Windows menolak output. Perlu rearm.",
            handoffText, 88));
        panel.Controls.Add(TextLine(
            "Semua teks boleh diubah (1–24 karakter: huruf, angka, " +
            "spasi, tanda - _ . ! ?). Warna/font dan arah berlaku " +
            "untuk seluruh status; kamera dan limit tidak berubah.", 78));
        var cursorFeedbackFonts = CapriGesturePreferences.CursorFeedbackFonts;
        var cursorFeedbackFont = MakeChoice(new[] {
            "Night City · Bahnschrift / neon magenta",
            "Modern Black · Segoe UI / netral",
            "Terminal · Consolas / cyan",
            "Classic · Tahoma"
        }, Math.Max(0, Array.IndexOf(cursorFeedbackFonts,
            current.CursorFeedbackFontTheme)));
        panel.Controls.Add(SettingRow("Tema font teks kursor",
            "Font dan warna overlay. Tidak mengubah tema kamera.",
            cursorFeedbackFont, 85));
        var cursorFeedbackPositions =
            CapriGesturePreferences.CursorFeedbackPositions;
        var cursorFeedbackPosition = MakeChoice(new[] {
            "Adaptif / AUTO · mulai di atas, pindah bila terpotong",
            "Atas · fallback otomatis",
            "Bawah · fallback otomatis",
            "Kiri · fallback otomatis",
            "Kanan · fallback otomatis"
        }, Math.Max(0, Array.IndexOf(cursorFeedbackPositions,
            current.CursorFeedbackPosition)));
        panel.Controls.Add(SettingRow("Arah teks kursor",
            "Prioritas posisi awal. Auto berpindah ke sisi lain ketika " +
            "mendekati tepi monitor (termasuk multi-monitor).",
            cursorFeedbackPosition, 97));
        var cursorFeedbackStates = new[] {
            "cooldown", "rearm", "hold", "rate", "handoff"
        };
        var cursorFeedbackState = MakeChoice(new[] {
            "Cooldown · jeda antar-aksi", "Rearm · aksi belum siap",
            "Hold · pose menunggu stabil",
            "Rate Limit · kuota benar-benar habis",
            "Handoff · kursor sementara diambil alih"
        }, 0);
        panel.Controls.Add(SettingRow("Status contoh untuk preview",
            "Pilih kondisi lalu TEST untuk melihat label di kursor. " +
            "Tidak mengubah status gate asli.", cursorFeedbackState, 88));
        var cursorFeedbackSample = TextLine(
            "PREVIEW: " + current.CursorFeedbackText, 42, true);
        cursorFeedbackSample.ForeColor = Accent;
        void RefreshSample()
        {
            string sample = cursorFeedbackState.SelectedIndex switch {
                1 => rearmText.Text, 2 => holdText.Text,
                3 => rateText.Text, 4 => handoffText.Text,
                _ => cursorFeedbackText.Text
            };
            cursorFeedbackSample.Text = "PREVIEW: " +
                (sample.Length == 0 ? "(kosong)" : sample);
        }
        foreach (var box in new[] { cursorFeedbackText, rearmText,
                                    holdText, rateText, handoffText })
            box.TextChanged += (_, _) => RefreshSample();
        cursorFeedbackState.SelectedIndexChanged += (_, _) => RefreshSample();
        panel.Controls.Add(cursorFeedbackSample);
        var testCursorHint = new Button {
            Text = "TEST TEXT DI KURSOR · VISUAL SAJA",
            Width = 280, Height = 36,
            FlatStyle = FlatStyle.Flat, BackColor = Surface,
            ForeColor = Foreground
        };
        testCursorHint.Click += (_, _) => {
            // Does not start a camera, consume a quota or simulate an
            // action in the Python gate. Uses CURRENT unsaved form values.
            var draft = current with {
                CursorFeedbackEnabled = cursorFeedbackEnabled.Checked,
                CursorFeedbackText = cursorFeedbackText.Text.Trim(),
                CursorFeedbackRearmText = rearmText.Text.Trim(),
                CursorFeedbackHoldText = holdText.Text.Trim(),
                CursorFeedbackRateText = rateText.Text.Trim(),
                CursorFeedbackHandoffText = handoffText.Text.Trim(),
                CursorFeedbackFontTheme = cursorFeedbackFonts[Math.Clamp(
                    cursorFeedbackFont.SelectedIndex, 0,
                    cursorFeedbackFonts.Length - 1)],
                CursorFeedbackPosition = cursorFeedbackPositions[Math.Clamp(
                    cursorFeedbackPosition.SelectedIndex, 0,
                    cursorFeedbackPositions.Length - 1)]
            };
            if (CapriGestureCursorFeedback.ShowVisualTest(
                    draft, cursorFeedbackStates[Math.Clamp(
                        cursorFeedbackState.SelectedIndex, 0,
                        cursorFeedbackStates.Length - 1)]))
                cursorFeedbackSample.Text =
                    "PREVIEW VISUAL: contoh status tampil, tanpa input gesture.";
            else
                cursorFeedbackSample.Text =
                    "Preview tidak tersedia: aktifkan ON dan cek teks 1-24 karakter.";
        };
        panel.Controls.Add(SettingRow("Uji visual label",
            "Uji label pilihan tanpa kamera, gesture atau menghabiskan " +
            "kuota. Ini hanya contoh visual, bukan bukti aksi ditolak.",
            testCursorHint, 106));
        panel.Controls.Add(TextLine(
            "Overlay tidak bisa diklik, tidak merebut fokus atau " +
            "menggerakkan kursor; hilang otomatis. Tersimpan untuk " +
            "sesi gesture berikutnya. F12 / STOP menutup overlay.", 82));
        var previewSize = MakeChoice(new[] {
            "Sangat kecil · 240×180", "Kecil · 320×240",
            "Sedang · 480×360", "Besar · 640×480"
        }, Math.Max(0, Array.IndexOf(
            CapriGesturePreferences.PreviewSizes, current.PreviewSize)));
        panel.Controls.Add(SettingRow("Ukuran preview kamera",
            "Ukuran jendela preview, bukan resolusi pemrosesan kamera.",
            previewSize, 86));
        var previewPosition = MakeChoice(new[] {
            "Kiri atas", "Kanan atas", "Kiri bawah", "Kanan bawah"
        }, Math.Max(0, Array.IndexOf(
            CapriGesturePreferences.PreviewPositions,
            current.PreviewPosition)));
        panel.Controls.Add(SettingRow("Posisi awal preview",
            "Jendela dipasang di sudut layar, tidak memindah avatar Capri.",
            previewPosition, 88));
        var previewTopMost = new CheckBox {
            Text = "Always on Top · preview",
            Checked = current.PreviewTopMost,
            AutoSize = true, BackColor = Surface, ForeColor = Foreground
        };
        panel.Controls.Add(SettingRow("Preview selalu di depan",
            "Khusus preview, BUKAN avatar. Jika bertabrakan dengan " +
            "jendela Capri yang terdeteksi, preview tidak dipaksa " +
            "TopMost. Default OFF; tidak menjamin anti-overlap 100%.",
            previewTopMost, 118));
        panel.Controls.Add(TextLine(
            "Pengaturan preview berlaku pada Start berikutnya. " +
            "HIDE dan OFF tetap mengaktifkan pengambilan frame MediaPipe; " +
            "HIDE diuji untuk membandingkan kelancaran cursor, bukan " +
            "perbaikan yang dijamin. Tutup X preview ON: perilaku lama " +
            "G23 dipertahankan; F12/Stop lebih aman.", 112));
        var thumbZone = new NumericUpDown {
            Minimum = CapriGestureDeadzoneGeometry.MinimumPercent,
            Maximum = CapriGestureDeadzoneGeometry.MaximumPercent,
            Increment = 5, Value = current.ThumbDeadzonePercent,
            Width = 110
        };
        DarkNative(thumbZone);
        panel.Controls.Add(SettingRow("Deadzone jempol · horizontal (%)",
            "10–200%; 100 = standar. Lebar zona deteksi jempol " +
            "terlipat, bukan deadzone pergerakan cursor.", thumbZone, 86));
        var thumbHeightZone = new NumericUpDown {
            Minimum = CapriGestureDeadzoneGeometry.MinimumPercent,
            Maximum = CapriGestureDeadzoneGeometry.MaximumPercent,
            Increment = 5, Value = current.ThumbDeadzoneHeightPercent,
            Width = 110
        };
        DarkNative(thumbHeightZone);
        panel.Controls.Add(SettingRow("Deadzone jempol · vertikal (%)",
            "10–200%; 100 = standar. Tinggi zona independen dari lebar.",
            thumbHeightZone, 82));
        panel.Controls.Add(TextLine(
            "HAND VISUALIZER // AREA DEADZONE (KAMERA OFF)", 34, true));
        var thumbPreview = new CapriGestureDeadzonePreview {
            DeadzonePercent = (int)thumbZone.Value,
            DeadzoneHeightPercent = (int)thumbHeightZone.Value,
            Width = 610, Height = 236,
            Margin = new Padding(0, 0, 0, 6)
        };
        thumbZone.ValueChanged += (_, _) =>
            thumbPreview.DeadzonePercent = (int)thumbZone.Value;
        thumbHeightZone.ValueChanged += (_, _) =>
            thumbPreview.DeadzoneHeightPercent = (int)thumbHeightZone.Value;
        panel.Controls.Add(thumbPreview);
        panel.Controls.Add(TextLine(
            "Ilustrasi tangan statis (bukan kamera asli). Warna sian " +
            "menunjukkan lebar dan tinggi zona deteksi jempol terlipat. " +
            "Nilai baru dipakai setelah Simpan dan Start sesi baru.", 74));

        // Keep legacy G15 fallback toggles in persisted preferences, but
        // do not expose competing action controls on the Mapping page.
        // Only speed, smoothing and deadzone are edited in this form.
        CapriGesturePreferences Snapshot() => readGesture!() with {
            Speed = speed.SelectedIndex == 1 ? "fast" : "balanced",
            CursorSensitivity = (int)gain.Value,
            CursorLandmark = cursorLandmarks[Math.Clamp(
                cursorAnchor.SelectedIndex, 0, cursorLandmarks.Length - 1)],
            ActionRateWindowSeconds = actionRateWindows[Math.Clamp(
                rateWindow.SelectedIndex, 0, actionRateWindows.Length - 1)],
            ButtonActionLimit = buttonRateCounts[Math.Clamp(
                buttonRate.SelectedIndex, 0, buttonRateCounts.Length - 1)],
            DragActionLimit = dragRateCounts[Math.Clamp(
                dragRate.SelectedIndex, 0, dragRateCounts.Length - 1)],
            ScrollActionLimit = scrollRateCounts[Math.Clamp(
                scrollRate.SelectedIndex, 0, scrollRateCounts.Length - 1)],
            DragRateWindowSeconds = dragRatePeriods[Math.Clamp(
                dragRatePeriod.SelectedIndex, 0, dragRatePeriods.Length - 1)],
            ScrollRateWindowSeconds = scrollRatePeriods[Math.Clamp(
                scrollRatePeriod.SelectedIndex, 0, scrollRatePeriods.Length - 1)],
            NeutralRearmPose = neutralRearmChoices[Math.Clamp(
                neutralRearm.SelectedIndex, 0, neutralRearmChoices.Length - 1)],
            Smoothing = smooth.SelectedIndex switch {
                0 => "smooth", 2 => "responsive", _ => "balanced"
            },
            ScrollSensitivity = (int)scrollSense.Value,
            ScrollUnits = scrollAmount.SelectedIndex switch {
                0 => 120, 2 => 360, _ => 240
            },
            ThumbDeadzonePercent = (int)thumbZone.Value,
            ThumbDeadzoneHeightPercent = (int)thumbHeightZone.Value,
            SessionMinutes = sessionMinutes[Math.Clamp(
                duration.SelectedIndex, 0, sessionMinutes.Length - 1)],
            PreviewEnabled = previewModeIds[Math.Clamp(
                previewMode.SelectedIndex, 0, previewModeIds.Length - 1)] == "shown",
            PreviewMode = previewModeIds[Math.Clamp(
                previewMode.SelectedIndex, 0, previewModeIds.Length - 1)],
            PreviewSize = CapriGesturePreferences.PreviewSizes[Math.Clamp(
                previewSize.SelectedIndex, 0,
                CapriGesturePreferences.PreviewSizes.Length - 1)],
            PreviewPosition = CapriGesturePreferences.PreviewPositions[Math.Clamp(
                previewPosition.SelectedIndex, 0,
                CapriGesturePreferences.PreviewPositions.Length - 1)],
            PreviewTopMost = previewTopMost.Checked,
            PreviewTheme = previewThemeIds[Math.Clamp(
                previewTheme.SelectedIndex, 0, previewThemeIds.Length - 1)],
            CursorFeedbackEnabled = cursorFeedbackEnabled.Checked,
            CursorFeedbackText = cursorFeedbackText.Text.Trim(),
            CursorFeedbackRearmText = rearmText.Text.Trim(),
            CursorFeedbackHoldText = holdText.Text.Trim(),
            CursorFeedbackRateText = rateText.Text.Trim(),
            CursorFeedbackHandoffText = handoffText.Text.Trim(),
            CursorFeedbackFontTheme = cursorFeedbackFonts[Math.Clamp(
                cursorFeedbackFont.SelectedIndex, 0,
                cursorFeedbackFonts.Length - 1)],
            CursorFeedbackPosition = cursorFeedbackPositions[Math.Clamp(
                cursorFeedbackPosition.SelectedIndex, 0,
                cursorFeedbackPositions.Length - 1)],
            HoldToTalkEnabled = micHoldEnabled.Checked,
            HoldToTalkPose = micPoseChoices[Math.Clamp(
                micPoseSelect.SelectedIndex, 0, micPoseChoices.Length - 1)],
            DictationEnabled = dictationEnabled.Checked,
            DictationPose = dictationChoices[Math.Clamp(
                dictationPose.SelectedIndex, 0, dictationChoices.Length - 1)]
        };

        var feedback = TextLine("", 62);
        var statusLabel = TextLine("OFF · Kamera tidak aktif", 40, true);
        // G23.3x: keep the input gate visible independently of the long
        // FPS/camera metrics and the session status. No actions here.
        var inputGateLabel = TextLine(
            "INPUT · Menunggu data pose dan gate", 96, true);
        inputGateLabel.ForeColor = Foreground;
        statusLabel.ForeColor = Accent;
        panel.Controls.Add(TextLine(
            "Audit setelah STOP: M! = Windows tolak gerak, R! = readback " +
            "tidak cocok, A = koreksi kecil OS, T = pointer takeover, " +
            "S! = scroll ditolak. Hanya hitungan; tanpa gambar/koordinat.", 82));
        var save = new Button {
            Text = "Simpan preferensi", Width = 170, Height = 34,
            FlatStyle = FlatStyle.Flat, BackColor = Surface, ForeColor = Foreground
        };
        save.Click += (_, _) => feedback.Text = saveGesture!(Snapshot()) ?
            "Preferensi tersimpan. Perlu mulai ulang sesi agar berlaku." :
            "Gagal menyimpan preferensi lokal.";
        panel.Controls.Add(SettingRow("Simpan",
            "Tidak meminta izin atau menghidupkan kamera.", save, 76));

        // G17.6: same Capri Night City/Dock control styling. This checks
        // redirected WinForms -> local gesture Python launch conditions but
        // never grants camera/desktop-input permission or starts gesture.
        var diagnosis = new Button {
            Text = "DIAGNOSA STARTUP · TANPA KAMERA",
            Width = 280, Height = 37,
            FlatStyle = FlatStyle.Flat,
            BackColor = Surface, ForeColor = Foreground
        };
        diagnosis.Click += (_, _) => {
            feedback.Text = diagnoseGestureStartup?.Invoke() ??
                "Pemeriksaan hanya tersedia dalam Capri terkelola.";
            statusLabel.Text = gestureStatus?.Invoke() ?? "DIAG tidak tersedia";
        };
        panel.Controls.Add(SettingRow("Audit lingkungan Python",
            "Tidak membuka kamera atau menggerakkan cursor. " +
            "Menguji proses terarah dari Capri, maksimum 60 detik.",
            diagnosis, 85));

        // G17.7: deliberate secondary test of G15's cooperative input
        // lock and stdin STOP listener, without any webcam or input.
        var g15Doctor = new Button {
            Text = "DIAGNOSA G15 · LOCK/STOP · TANPA KAMERA",
            Width = 315, Height = 37,
            FlatStyle = FlatStyle.Flat,
            BackColor = Surface, ForeColor = Foreground
        };
        g15Doctor.Click += (_, _) => {
            feedback.Text = diagnoseG15Parity?.Invoke() ??
                "Audit G15 hanya tersedia dalam Capri terkelola.";
            statusLabel.Text = gestureStatus?.Invoke() ?? "DIAG tidak tersedia";
        };
        panel.Controls.Add(SettingRow("Audit khusus G15",
            "Menguji thread STOP dan input lock tanpa menggunakan webcam " +
            "atau menggerakkan mouse. Batas 60 detik.",
            g15Doctor, 85));

        panel.Controls.Add(TextLine("SESSION // MANUAL START / STOP", 34, true));
        panel.Controls.Add(TextLine(
            "Start mengontrol mouse Windows setelah konfirmasi tombol Mulai. " +
            "Uji pada Notepad kosong. F12 selalu menjadi stop darurat.", 68));
        panel.Controls.Add(TextLine(
            "G20.2 · START membuka popup ringkas di tengah layar. " +
            "Periksa durasi dan cara STOP, lalu pilih Batal atau Mulai. " +
            "Tidak perlu mengetik frasa persetujuan.", 88));
        var actions = new FlowLayoutPanel {
            Width = 510, Height = 47, BackColor = Background
        };
        var start = new Button {
            Text = "START GESTURE", Width = 165, Height = 37,
            FlatStyle = FlatStyle.Flat, BackColor = Accent, ForeColor = Background
        };
        var stop = new Button {
            Text = "STOP / RELEASE", Width = 166, Height = 37,
            FlatStyle = FlatStyle.Flat, BackColor = Surface, ForeColor = Foreground
        };
        start.Click += (_, _) => {
            // G20.2: same two-button modal as local Chat "/" START.
            // Unsaved Settings editors are persisted only AFTER the
            // human explicitly clicks Mulai on this centered dialog.
            feedback.Text = CapriGestureStartFlow.PromptAndStart(
                this, Snapshot(), theme, saveGesture, startGesture!);
            statusLabel.Text = gestureStatus?.Invoke() ?? "Status tidak tersedia";
        };
        stop.Click += (_, _) => {
            feedback.Text = stopGesture!();
            statusLabel.Text = gestureStatus?.Invoke() ?? "STOPPING";
        };
        actions.Controls.Add(start);
        actions.Controls.Add(stop);
        panel.Controls.Add(actions);
        panel.Controls.Add(inputGateLabel);
        panel.Controls.Add(statusLabel);
        panel.Controls.Add(feedback);
        var poll = new System.Windows.Forms.Timer { Interval = 450 };
        poll.Tick += (_, _) => {
            if (!page.IsDisposed)
            {
                statusLabel.Text = gestureStatus?.Invoke() ?? "OFF";
                inputGateLabel.Text = gestureInputDiagnostic?.Invoke() ??
                    "INPUT · Diagnostik tidak tersedia";
                RefreshUnifiedVoice();
            }
        };
        page.VisibleChanged += (_, _) => {
            if (page.Visible) poll.Start(); else poll.Stop();
        };
        page.Disposed += (_, _) => { poll.Stop(); poll.Dispose(); };
        return page;
    }

    // G19–G24: bounded mouse/navigation and five independently configured
    // keyboard preset slots on NEXT explicitly consented gesture session.
    // Mic remains separately consented. No arbitrary tools or commands.
    private Panel BuildCapriGestureMapping()
    {
        var page = NewPage("Capri Gesture Mapping");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("CAPRI // GESTURE MAPPING", 38, true));
        panel.Controls.Add(TextLine(
            "SATU KONFIGURASI MAPPING. Simpan pose, aksi, Trigger/Hold, " +
            "dan timing di sini. Profil terpilih langsung dipakai pada " +
            "START sesi gesture BERIKUTNYA setelah popup Mulai disetujui. " +
            "Simpan tidak memulai kamera/aksi dan tidak mengubah Hold " +
            "yang sedang berjalan.", 113));
        panel.Controls.Add(TextLine("POSE → ACTION // KONFIGURASI AKTIF", 38, true));
        panel.Controls.Add(TextLine(
            "Satu tombol Simpan untuk semua pose. Pengaturan klik/scroll G15 " +
            "lama dipertahankan hanya sebagai fallback jika profil mapping " +
            "belum ada. Drag kiri tersedia (Hold-only). " +
            "Forward/Backward = navigasi browser/Explorer (Trigger saja, " +
            "cursor di jendela aktif). Keyboard Slot 1–5 berisi shortcut " +
            "pilihan yang diatur di bawah, Trigger saja dan cursor OFF. " +
            "Mic Capri memerlukan izin microphone terpisah.", 133));
        var storedProfile = CapriGestureMappingPreferences.Load(projectRoot);
        var rows = storedProfile.Poses.ToDictionary(row => row.PoseId,
            StringComparer.Ordinal);
        var pose = MakeMappingChoice(CapriGestureMappingPreferences.PoseNames, 0);
        panel.Controls.Add(SettingRow("Pilih pose",
            "17 pose dengan ikon. Pilih satu pose untuk mengedit mapping.",
            pose, 81));
        var action = MakeMappingChoice(CapriGestureMappingPreferences.ActionNames, 0);
        panel.Controls.Add(SettingRow("Aksi untuk pose",
            "Aksi didukung diterapkan pada sesi gesture baru setelah izin.",
            action, 82));

        // G24.2: five independent, OFF-by-default shortcut selectors.
        // These are fixed preset IDs, not arbitrary text, VK lists, or
        // commands. They are saved in the same atomic mapping profile.
        var slotPickers = new CapriMappingPopupChoice[5];
        for (int slotIndex = 0; slotIndex < 5; slotIndex++) {
            var savedPreset = storedProfile.KeyboardSlots[slotIndex];
            int selectedPreset = Array.IndexOf(
                CapriGestureMappingPreferences.KeyboardPresetIds, savedPreset);
            slotPickers[slotIndex] = MakeMappingChoice(
                CapriGestureMappingPreferences.KeyboardPresetNames,
                Math.Max(0, selectedPreset));
            panel.Controls.Add(SettingRow(
                "Keyboard Slot " + (slotIndex + 1).ToString(),
                "Pilih shortcut untuk slot ini. Nonaktif jika belum diatur.",
                slotPickers[slotIndex], 80));
        }
        panel.Controls.Add(TextLine(
            "KEYBOARD: Tidak ada tombol otomatis. Pilih pose → Keyboard " +
            "Slot 1–5, Enabled + Trigger saja, Hold OFF, Move cursor OFF. " +
            "Setelah Simpan, Stop/Start dan setujui Mulai. " +
            "Hindari mengetes Ctrl+V pada aplikasi berisi data penting.", 109));
        var enabled = new CheckBox {
            Text = "Aktifkan pose", AutoSize = true,
            BackColor = Surface, ForeColor = Foreground
        };
        panel.Controls.Add(SettingRow("Enabled",
            "Pose ini menjalankan aksi terpilih pada sesi berikutnya.",
            enabled, 82));
        var cursor = new CheckBox {
            Text = "Izinkan cursor saat pose", AutoSize = true,
            BackColor = Surface, ForeColor = Foreground
        };
        panel.Controls.Add(SettingRow("Move cursor",
            "Hold kiri + Move cursor ON = drag sambil menahan klik. " +
            "Auto Rearm boleh diaktifkan secara eksplisit untuk Left Hold; " +
            "tombol harus UP sebelum siklus drag berikutnya.",
            cursor, 85));
        var moveOnlyWhileHolding = new CheckBox {
            Text = "Kursor bergerak hanya SETELAH Hold aktif",
            AutoSize = true, BackColor = Surface, ForeColor = Foreground
        };
        panel.Controls.Add(SettingRow("Kapan kursor boleh bergerak",
            "OFF: kursor bergerak sejak pose dikenali (perilaku lama). " +
            "ON: mulai LEFT/RIGHT DOWN dahulu, lalu gerakkan kursor " +
            "selama tombol benar-benar tertahan. Tanpa bergerak " +
            "selama Hold Start, Auto Rearm, atau setelah LEFT/RIGHT UP.",
            moveOnlyWhileHolding, 104));

        // G19.2.5: per-pose independent toggles. Users can select one
        // or BOTH modes; neither is allowed on an enabled draft. This
        // does not authorize the G15 input dispatcher to execute actions.
        var triggerMode = new CheckBox {
            Text = "Trigger", AutoSize = true,
            BackColor = Surface, ForeColor = Foreground,
            Margin = new Padding(0, 6, 22, 0)
        };
        var holdMode = new CheckBox {
            Text = "Hold", AutoSize = true,
            BackColor = Surface, ForeColor = Foreground,
            Margin = new Padding(0, 6, 0, 0)
        };
        var modes = new FlowLayoutPanel {
            AutoSize = true, WrapContents = false,
            FlowDirection = FlowDirection.LeftToRight,
            Dock = DockStyle.Fill,
            BackColor = Surface, Margin = Padding.Empty,
            Padding = new Padding(0)
        };
        modes.Controls.Add(triggerMode);
        modes.Controls.Add(holdMode);
        panel.Controls.Add(SettingRow("Mode aksi",
            "Trigger = sekali setelah stabil; Hold = tahan selama pose. " +
            "Drag kiri = Hold + Move cursor, tanpa Trigger. " +
            "Klik tengah dan Forward/Backward = Trigger saja.", modes, 89));

        NumericUpDown Timing(string title, string hint, int min, int max,
                             int increment = 50)
        {
            var input = new NumericUpDown {
                Minimum = min, Maximum = max, Increment = increment,
                Value = min, Width = 118
            };
            DarkNative(input);
            panel.Controls.Add(SettingRow(title, hint, input, 77));
            return input;
        }
        var trigger = Timing("Trigger dwell (ms)",
            "Jeda Trigger 20–1500; aktual mengikuti frame kamera.", 20, 1500, 10);
        var holdStart = Timing("Hold start (ms)",
            "Mulai Hold 20–1500; aktual mengikuti frame kamera.", 20, 1500, 10);
        var maxHold = Timing("Max hold (ms)",
            "Batas aman durasi tahan (500–15000).", 500, 15000);
        var cooldown = Timing("Cooldown (ms)",
            "Jeda aksi 20–2000; batas rate mouse tetap berlaku.", 20, 2000, 10);
        var repeat = Timing("Repeat (ms)",
            "Untuk scroll yang disetujui nanti (150–2000).", 150, 2000);
        panel.Controls.Add(TextLine(
            "AUTO REARM // POSE SAMA · OPSIONAL", 34, true));
        var autoRearm = new CheckBox {
            Text = "Izinkan pengulangan otomatis setelah aksi selesai",
            AutoSize = true, BackColor = Surface, ForeColor = Foreground
        };
        panel.Controls.Add(SettingRow("Auto Rearm · default OFF",
            "Click kiri/kanan Trigger-only (cursor OFF), Hold kanan " +
            "(cursor OFF), atau Hold kiri (cursor ON/OFF). " +
            "Hold kiri + cursor ON merupakan AUTO-DRAG eksplisit. " +
            "Aksi Drag terpisah, Mic, keyboard dan scroll tidak didukung.",
            autoRearm, 105));
        var autoRearmStatus = TextLine(
            "Auto Rearm: periksa pilihan aksi dan Move cursor.", 86);
        panel.Controls.Add(autoRearmStatus);
        var autoRearmDelay = Timing("Jeda rearm otomatis (ms)",
            "300–5000ms setelah klik selesai atau tombol Hold " +
            "terlepas oleh Max Hold. Durasi Trigger/Hold Start dan " +
            "cooldown tetap berlaku.", 300, 5000, 50);
        var autoRearmMax = Timing("Batas pengulangan otomatis",
            "1–5 pengulangan tambahan sesudah aksi pertama, bukan " +
            "total aksi. Untuk mengulang lagi setelah batas, " +
            "lakukan rearm normal 150ms.", 1, 5, 1);
        panel.Controls.Add(TextLine(
            "AUTO-DRAG: jika Left Hold + Move cursor ON dipilih, " +
            "pergerakan hanya diteruskan saat tombol sedang tertahan. " +
            "Setelah Max Hold: LEFT UP → jeda rearm → Hold Start " +
            "→ LEFT DOWN lagi. Maksimal sesuai jumlah ulang. " +
            "F12/STOP, hand loss, handoff dan batas klik/drag tetap berlaku.", 105));
        var preview = TextLine("KONFIGURASI · SESI BERIKUTNYA",
                               65, true);
        preview.ForeColor = Accent;
        panel.Controls.Add(preview);

        bool loading = false;
        string? selectedId = null;
        void Capture()
        {
            if (loading || selectedId == null) return;
            rows[selectedId] = rows[selectedId] with {
                ActionId = CapriGestureMappingPreferences.ActionIds[
                    Math.Max(0, action.SelectedIndex)],
                Enabled = enabled.Checked,
                MoveCursor = cursor.Checked,
                CursorMoveWhileHoldingOnly = moveOnlyWhileHolding.Checked,
                TriggerEnabled = triggerMode.Checked,
                HoldEnabled = holdMode.Checked,
                TriggerMs = (int)trigger.Value,
                HoldStartMs = (int)holdStart.Value,
                MaxHoldMs = (int)maxHold.Value,
                CooldownMs = (int)cooldown.Value,
                RepeatMs = (int)repeat.Value,
                AutoRearmEnabled = autoRearm.Checked,
                AutoRearmDelayMs = (int)autoRearmDelay.Value,
                AutoRearmMaxRepeats = (int)autoRearmMax.Value
            };
        }
        void ShowSelected()
        {
            if (pose.SelectedIndex < 0) return;
            loading = true;
            try
            {
                selectedId = CapriGestureMappingPreferences.PoseIds[
                    pose.SelectedIndex];
                var row = rows[selectedId];
                int index = Array.IndexOf(
                    CapriGestureMappingPreferences.ActionIds, row.ActionId);
                action.SelectedIndex = Math.Max(0, index);
                enabled.Checked = row.Enabled;
                cursor.Checked = row.MoveCursor;
                moveOnlyWhileHolding.Checked =
                    row.CursorMoveWhileHoldingOnly;
                triggerMode.Checked = row.TriggerEnabled;
                holdMode.Checked = row.HoldEnabled;
                trigger.Value = row.TriggerMs;
                holdStart.Value = row.HoldStartMs;
                maxHold.Value = row.MaxHoldMs;
                cooldown.Value = row.CooldownMs;
                repeat.Value = row.RepeatMs;
                autoRearm.Checked = row.AutoRearmEnabled;
                autoRearmDelay.Value = row.AutoRearmDelayMs;
                autoRearmMax.Value = row.AutoRearmMaxRepeats;
                bool protectedRelease = selectedId is
                    ("neutral_none" or "open_palm");
                action.Enabled = !protectedRelease &&
                    selectedId != "cursor_only";
                enabled.Enabled = !protectedRelease;
                cursor.Enabled = !protectedRelease &&
                    row.ActionId is not
                        ("scroll_universal" or "scroll_up" or "scroll_down") &&
                    !CapriGestureMappingPreferences.IsKeyboardAction(
                        row.ActionId);
            }
            finally { loading = false; }
            RefreshModeControls();
        }

        void RefreshModeControls()
        {
            if (loading || selectedId == null) return;
            bool protectedRelease = selectedId is
                ("neutral_none" or "open_palm");
            string actionName = CapriGestureMappingPreferences.ActionIds[
                Math.Max(0, action.SelectedIndex)];
            bool middleTap = actionName == "middle_click";
            bool dragAction = actionName == "drag";
            bool navigation = actionName is ("forward" or "backward");
            bool keyboardAction = CapriGestureMappingPreferences.IsKeyboardAction(
                actionName);
            if (keyboardAction &&
                (!triggerMode.Checked || holdMode.Checked || cursor.Checked)) {
                loading = true;
                try {
                    triggerMode.Checked = true;
                    holdMode.Checked = false;
                    cursor.Checked = false;
                }
                finally { loading = false; }
            }
            if (dragAction && enabled.Checked &&
                (triggerMode.Checked || !holdMode.Checked || !cursor.Checked)) {
                // G21.2: a UI selection can only enable an explicit
                // left-button Hold with pointer motion, never click Trigger.
                loading = true;
                try {
                    triggerMode.Checked = false;
                    holdMode.Checked = true;
                    cursor.Checked = true;
                }
                finally { loading = false; }
            }
            if (navigation && enabled.Checked &&
                (!triggerMode.Checked || holdMode.Checked || cursor.Checked)) {
                // G22.1: never use Hold, cursor movement or implicit
                // keyboard navigation; single XBUTTON tap only.
                loading = true;
                try {
                    triggerMode.Checked = true;
                    holdMode.Checked = false;
                    cursor.Checked = false;
                }
                finally { loading = false; }
            }
            if (middleTap && (holdMode.Checked || !triggerMode.Checked)) {
                // Single wheel-button tap, never a synthetic held button.
                loading = true;
                try {
                    holdMode.Checked = false;
                    triggerMode.Checked = true;
                }
                finally { loading = false; }
            }
            triggerMode.Enabled = !protectedRelease && !dragAction &&
                !navigation && !keyboardAction;
            holdMode.Enabled = !protectedRelease && !middleTap && !dragAction
                && !navigation && !keyboardAction;
            // Re-enable cursor checkbox when an inactive drag draft
            // is deselected/disabled; do not strand other pose editors.
            cursor.Enabled = !protectedRelease &&
                actionName is not ("scroll_universal" or "scroll_up" or "scroll_down") &&
                !navigation && !keyboardAction &&
                !(dragAction && enabled.Checked);
            trigger.Enabled = !protectedRelease && triggerMode.Checked;
            holdStart.Enabled = !protectedRelease && holdMode.Checked;
            maxHold.Enabled = !protectedRelease && holdMode.Checked;
            repeat.Enabled = !protectedRelease && holdMode.Checked;
            bool eligibleHoldOnlyMove =
                CapriGesturePoseMapping.CanMoveOnlyWhileHolding(
                    actionName, enabled.Checked, cursor.Checked,
                    triggerMode.Checked, holdMode.Checked);
            if (!eligibleHoldOnlyMove && moveOnlyWhileHolding.Checked) {
                loading = true;
                try { moveOnlyWhileHolding.Checked = false; }
                finally { loading = false; }
            }
            moveOnlyWhileHolding.Enabled = eligibleHoldOnlyMove;
            bool eligibleAutoRearm = CapriGesturePoseMapping.CanAutoRearm(
                actionName, enabled.Checked, cursor.Checked,
                triggerMode.Checked, holdMode.Checked);
            if (!eligibleAutoRearm && autoRearm.Checked) {
                loading = true;
                try { autoRearm.Checked = false; }
                finally { loading = false; }
            }
            autoRearm.Enabled = eligibleAutoRearm;
            autoRearmDelay.Enabled = eligibleAutoRearm && autoRearm.Checked;
            autoRearmMax.Enabled = eligibleAutoRearm && autoRearm.Checked;
            // G24.6b: explicit drag-like left Hold is newly eligible.
            // Other cursor-moving actions still refuse Auto Rearm.
            autoRearmStatus.ForeColor = eligibleAutoRearm
                ? Accent : Color.OrangeRed;
            autoRearmStatus.Text = !enabled.Checked
                ? "TERKUNCI: Aktifkan pose (Enabled) terlebih dahulu."
                : cursor.Checked && !eligibleAutoRearm
                    ? "TERKUNCI: hanya LEFT HOLD (Trigger OFF, Hold ON) " +
                      "yang boleh Auto Rearm dengan Move cursor ON. " +
                      "Aksi lain memerlukan Move cursor OFF."
                : !eligibleAutoRearm
                    ? "TERKUNCI: Pilih klik kiri/kanan dengan Trigger ON + " +
                      "Hold OFF, atau tahan klik kiri/kanan dengan Trigger " +
                      "OFF + Hold ON."
                : autoRearm.Checked &&
                  actionName == "left_hold" && cursor.Checked
                    ? "AUTO-DRAG AKTIF: LEFT DOWN + gerak cursor, " +
                      "LEFT UP pada Max Hold " + maxHold.Value +
                      "ms, lalu jeda " + autoRearmDelay.Value +
                      "ms + Hold Start. Saat jeda, cursor dibekukan; " +
                      "batas kuota drag juga berlaku."
                : autoRearm.Checked
                    ? "AKTIF: Hold dilepas pada Max Hold " +
                      maxHold.Value + "ms, kemudian tunggu " +
                      autoRearmDelay.Value + "ms + Hold Start. " +
                      "Tidak ada DOWN ulang sebelum UP."
                : cursor.Checked && actionName == "left_hold"
                    ? "TERSEDIA · AUTO-DRAG KIRI OPSIONAL: " +
                      "Centang Auto Rearm untuk mengulang tahan klik " +
                      "kiri sambil bergerak (hanya setelah LEFT UP)."
                : "TERSEDIA: mode aksi sudah benar. Centang Auto " +
                  "Rearm untuk pengulangan gesture yang sama.";
            cooldown.Enabled = !protectedRelease &&
                (triggerMode.Checked || holdMode.Checked);

            bool invalid = enabled.Checked &&
                !triggerMode.Checked && !holdMode.Checked;
            preview.ForeColor = invalid ? Color.OrangeRed : Accent;
            preview.Text = protectedRelease
                ? "DILINDUNGI · release selalu aktif, mode tidak bisa diubah"
                : invalid
                    ? "MAPPING TIDAK VALID · centang Trigger atau Hold"
                    : keyboardAction
                        ? "KEYBOARD · Slot " +
                          (CapriGestureMappingPreferences.KeyboardIndex(
                              actionName) + 1).ToString() +
                          " · Trigger sekali · tanpa cursor · Open Palm ulang"
                    : middleTap
                        ? "KLIK TENGAH · Trigger menekan roda mouse (bukan scroll)"
                    : navigation && enabled.Checked
                        ? "NAVIGASI · Trigger saja · browser/Explorer aktif di bawah cursor"
                    : dragAction && enabled.Checked
                        ? "DRAG KIRI · Hold + Move cursor · lepas saat pose hilang/F12/STOP"
                    : "MAPPING · " +
                      (triggerMode.Checked && holdMode.Checked
                          ? "Trigger + Hold"
                          : triggerMode.Checked ? "Trigger saja"
                          : holdMode.Checked ? "Hold saja"
                          : "Nonaktif") +
                      (moveOnlyWhileHolding.Checked
                          ? " · HOLD DULU, BARU CURSOR BERGERAK"
                          : "") +
                      (autoRearm.Checked
                          ? " · AUTO REARM +" + autoRearmMax.Value +
                            " tiap " + autoRearmDelay.Value + "ms"
                          : "") +
                      " · digunakan setelah Start berizin";
        }
        triggerMode.CheckedChanged += (_, _) => RefreshModeControls();
        holdMode.CheckedChanged += (_, _) => RefreshModeControls();
        enabled.CheckedChanged += (_, _) => RefreshModeControls();
        cursor.CheckedChanged += (_, _) => RefreshModeControls();
        moveOnlyWhileHolding.CheckedChanged += (_, _) =>
            RefreshModeControls();
        autoRearm.CheckedChanged += (_, _) => RefreshModeControls();
        autoRearmDelay.ValueChanged += (_, _) => RefreshModeControls();
        autoRearmMax.ValueChanged += (_, _) => RefreshModeControls();
        maxHold.ValueChanged += (_, _) => RefreshModeControls();
        pose.SelectedIndexChanged += (_, _) => {
            Capture();
            ShowSelected();
        };
        action.SelectedIndexChanged += (_, _) => {
            if (loading || selectedId == null) return;
            var chosen = CapriGestureMappingPreferences.ActionIds[
                Math.Max(0, action.SelectedIndex)];
            bool scrollAction = chosen is
                ("scroll_universal" or "scroll_up" or "scroll_down");
            bool dragAction = chosen == "drag";
            bool navigation = chosen is ("forward" or "backward");
            bool keyboardAction = CapriGestureMappingPreferences.IsKeyboardAction(
                chosen);
            if (scrollAction || navigation || keyboardAction)
                cursor.Checked = false;
            if (keyboardAction) {
                triggerMode.Checked = true;
                holdMode.Checked = false;
                cursor.Checked = false;
            }
            if (navigation && enabled.Checked) {
                triggerMode.Checked = true;
                holdMode.Checked = false;
                cursor.Checked = false;
            }
            if (dragAction && enabled.Checked) {
                // No hidden click-before-drag; enforce Hold-only in GUI.
                triggerMode.Checked = false;
                holdMode.Checked = true;
                cursor.Checked = true;
            }
            cursor.Enabled = !scrollAction && !navigation &&
                !keyboardAction && !(dragAction && enabled.Checked) &&
                selectedId is not ("neutral_none" or "open_palm");
            RefreshModeControls();
        };
        ShowSelected();

        var saveFeedback = TextLine(
            "Belum disimpan. Simpan lalu Stop/Start dengan popup Mulai.", 86);
        panel.Controls.Add(MakeButton("SIMPAN MAPPING",
            (_, _) => {
                Capture();
                var profile = new CapriGestureMappingPreferences(
                    CapriGestureMappingPreferences.CurrentVersion,
                    CapriGestureMappingPreferences.PoseIds
                        .Select(id => rows[id]).ToList()) {
                        RuntimeEnabled = true,
                        KeyboardSlots = slotPickers.Select(p =>
                            CapriGestureMappingPreferences.KeyboardPresetIds[
                                Math.Max(0, p.SelectedIndex)]).ToList()
                    };
                var missingMode = profile.Poses.FirstOrDefault(row =>
                    row.Enabled && !row.TriggerEnabled && !row.HoldEnabled);
                saveFeedback.Text = missingMode != null
                    ? "Gagal: pose " + missingMode.PoseId +
                      " aktif tetapi Trigger dan Hold sama-sama kosong. " +
                      "Centang salah satu atau keduanya."
                    : !profile.RuntimeSupported
                        ? "Mapping belum tersimpan: periksa aksi/mode. " +
                          "Auto-drag hanya Left Hold + Move cursor ON + " +
                          "Trigger OFF; Drag biasa butuh Hold + Move cursor. " +
                          "Klik tengah, navigasi dan Keyboard Slot 1–5 " +
                          "hanya Trigger, tanpa cursor. Keyboard slot aktif " +
                          "harus dipilih shortcut-nya. " +
                          "Push-to-Talk hanya di Gesture Control."
                        : CapriGestureMappingPreferences.Save(projectRoot, profile)
                            ? "MAPPING TERSIMPAN. Berlaku pada sesi gesture " +
                              "BERIKUTNYA. Hentikan sesi lama (F12/Stop), " +
                              "setujui popup Mulai lalu Start. Simpan tidak " +
                              "menjalankan kamera atau klik."
                            : "Konfigurasi tidak valid / Simpan gagal; " +
                              "sesi aktif tidak berubah.";
            }));
        panel.Controls.Add(saveFeedback);
        panel.Controls.Add(TextLine(
            "Mouse/scroll/drag hanya aktif setelah popup Mulai. " +
            "Drag = Hold klik kiri + gerak cursor, lepas dengan Open Palm/F12/STOP. " +
            "Klik tengah = tombol roda mouse (bukan wheel scroll); " +
            "Forward/Backward = XBUTTON browser/Explorer aktif di bawah cursor, " +
            "Trigger saja, perlu Open Palm sebelum aksi baru. " +
            "Keyboard Slot 1–5: preset Trigger sekali, perlu Open Palm " +
            "untuk pengulangan. Status 'submitted' bukan bukti aplikasi " +
            "menerima shortcut. Push-to-Talk di Gesture Control. F12/STOP " +
            "selalu menghentikan gesture.", 127));
        return page;
    }

    private Panel BuildControls()
    {
        var page = NewPage("Controls");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Controls & Privacy", 38, true));
        panel.Controls.Add(TextLine(
            "Shortcut desktop dan voice berikut ditampilkan untuk referensi.", 44));
        foreach (var value in new[]
        {
            "Klik kanan avatar — buka chat minimalis",
            "Panah kiri/kanan — navigasi pasangan tanya dan jawab",
            "Show All — tampilkan seluruh chat sementara",
            "− / + atau slider — ubah tinggi karakter",
            "Drag pada tubuh — pindahkan avatar",
            "Appearance > Manual Walking — klik Kiri/Kanan/Naik/Turun atau Stop",
            "Tahan klik kanan avatar/recall — menu emote; recall klik kanan singkat — langsung hide",
            "F9 — mulai / ulang rekaman",
            "F8 — konfirmasi transkrip (bukan izin tool)",
            "F7 — edit transkrip pada terminal",
            "F12 — STOP darurat saat Gesture Control Capri sedang berjalan",
            "ESC — batal / stop suara; Ctrl+C — keluar",
        })
            panel.Controls.Add(TextLine(value, 36));

        panel.Controls.Add(TextLine("Keamanan", 32, true));
        panel.Controls.Add(TextLine(
            "Izin screenshot dan tool execution tetap melalui persetujuan yang terpisah. API key dan model chat Capri diatur melalui Settings > AI Models.", 57));
        panel.Controls.Add(TextLine(
            "F7/F8/F9 tetap sama. API key disimpan hanya ke .env lokal melalui kolom tersensor; tidak ada izin tool otomatis.", 52));
        return page;
    }

    private void OpenArtFolder()
    {
        if (string.IsNullOrWhiteSpace(projectRoot)) return;
        var profile = currentMode() == "full" ? "full" : "chibi";
        var folder = getPack() == "default"
            ? Path.Combine(projectRoot, "workspace", "avatar", profile)
            : getPack() == AvatarPackStore.CorePackId
                ? AvatarPackStore.CoreArtFolder(projectRoot)
                : AvatarPackStore.Folder(projectRoot, getPack());
        try
        {
            Directory.CreateDirectory(folder);
            var info = new ProcessStartInfo { FileName = "explorer.exe", UseShellExecute = false };
            info.ArgumentList.Add(folder);
            Process.Start(info);
        }
        catch (Exception exception) when (exception is IOException
                                          or System.ComponentModel.Win32Exception
                                          or UnauthorizedAccessException)
        {
            MessageBox.Show(this, "Folder model visual tidak dapat dibuka.", "Satou",
                            MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }
}
