using System;
using System.Diagnostics;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// S11 desktop visual client: optional voice phases and bounded local
/// typed chat. Python remains authoritative for audio, models and tool grants.
/// Sprite artwork loads from local user profiles; geometric fallback is original.
/// </summary>
public sealed partial class AvatarForm : Form
{
    private static readonly Color TransparentColor = Color.FromArgb(3, 4, 5);
    private static readonly IntPtr HwndTopmost = new(-1);
    private const uint SwpNoMoveNoSizeNoActivate = 0x0001 | 0x0002 | 0x0010 | 0x0400;
    [DllImport("user32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool SetWindowPos(IntPtr window, IntPtr insertAfter,
        int x, int y, int width, int height, uint flags);

    // Only non-activating, non-resizing z-order correction. Do not fight
    // fullscreen or other topmost applications when Always On Top is off.
    private bool requestedTopmost = true;
    private bool WindowRest => packId == "capri-desktop" && sceneSeated &&
        sceneWindow != IntPtr.Zero && (!dragging || holdRestSettled && !dragDangle);

    private void EnsureTopmost(bool force = false)
    {
        // Always On Top follows the explicit owner setting. When ON,
        // keep Capri in the topmost band regardless of bubble/hover state
        // and whether it sits on taskbar, dock, or another window.
        bool effective = packId == "capri-desktop"
            ? requestedTopmost
            : CompanionScenePolicy.EffectiveTopmost(requestedTopmost, WindowRest);
        // Never raise our HWNDs above the Windows snipping selection or
        // Capri's explicitly authorized local screen operation.
        if(ScreenCaptureOwnsSurface)return;
        if (!closing && TopMost != effective) TopMost = effective;
        if(exclusiveFace) return;
        // A dock Tools popup owns the foreground surface while open. Do not
        // fight its HWND with the periodic avatar/dock z-order repair.
        if(DockToolsOwnsSurface)return;
        // G21.1: native ComboBox and mapping ToolStrip popups are separate
        // HWNDs. Reasserting Capri's topmost z-order while one is open can
        // make the list vanish or lose focus on the first click. Suspend
        // only the z-order repair (NOT Settings input, Capri TopMost, F12,
        // active gesture, mic, or the camera) until the dropdown closes.
        if (settingsPanel is { IsDisposed: false, Visible: true,
                               HasOpenDropdown: true })
            return;
        // Partial rest occlusion has its own HWND Region clipping. Capri
        // must still reassert z-order over its dock/settings; the clip is
        // retained so unrelated windows do not gain invisible hit targets.
        if (restVisualSuppressed ||
            (packId != "capri-desktop" && restOcclusionClips.Length != 0) ||
            !TopMost || !Visible || closing || !IsHandleCreated ||
            sceneTeleportStartedAt >= 0 || transit.Active || dockExit.Active ||
            !CompanionScenePolicy.AllowAvatarTopmostReassert(
                packId == "capri-desktop",
                settingsPanel?.Visible == true,
                chatPanel?.Visible == true,
                radialMenu?.Visible == true || categoryMenu?.Visible == true ||
                cascadeMenu?.Visible == true))
            return;
        long now = Environment.TickCount64;
        if (!force && now - lastTopmostCheck < 330) return;
        lastTopmostCheck = now;
        try {
            SetWindowPos(Handle, HwndTopmost, 0, 0, 0, 0,
                SwpNoMoveNoSizeNoActivate);
            // Dock's own TopMost may make it jump over a *seated* Capri
            // when the user clicks it or the hover toolbar disappears.
            // Reposition ONLY our own topmost dock just behind Capri's HWND.
            // Never toggle the dock's saved TopMost preference or activate
            // either window. Non-topmost dock needs no intervention.
            if (packId == "capri-desktop" &&
                dock is { Visible: true, IsDisposed: false,
                          IsHandleCreated: true, TopMost: true } &&
                CompanionScenePolicy.AvatarAboveOwnDock(
                    true, requestedTopmost, Visible && Opacity > 0.1,
                    HoverVisualBounds(), dock.Bounds))
            {
                SetWindowPos(dock.Handle, Handle, 0, 0, 0, 0,
                    SwpNoMoveNoSizeNoActivate);
            }
            // WinForms TopMost=true alone does not determine order *within*
            // the topmost band. After the dock/hover toolbar takes focus,
            // reassert the dependent Capri surfaces in display order:
            // avatar -> answer bubble -> four-button review -> hover toolbar.
            // Each HWND is positioned with SWP_NOACTIVATE; Settings and
            // dock retain keyboard/mouse input without raising over Capri.
            if (packId == "capri-desktop")
            {
                ReassertCapriOverlay(capriAnswerBox);
                ReassertCapriOverlay(patBubble);
                ReassertCapriOverlay(capriGuidedChoices);
                ReassertCapriOverlay(capriHoverBar);
                ReassertCapriOverlay(capriCommandPresets);
                // Mic transcript confirmation must sit ABOVE other Capri
                // surfaces in the Windows topmost band (never behind Guided).
                ReassertCapriOverlay(capriVoiceConfirmation);
            }
        }
        catch (Exception ex) when (ex is DllNotFoundException or
            EntryPointNotFoundException or System.ComponentModel.Win32Exception)
        {
            // TopMost WinForms property remains the fallback.
        }
    }

    private static void ReassertCapriOverlay(Form? overlay)
    {
        if (overlay is not { Visible: true, IsDisposed: false, IsHandleCreated: true })
            return;
        SetWindowPos(overlay.Handle, HwndTopmost, 0, 0, 0, 0,
            SwpNoMoveNoSizeNoActivate);
    }

    private readonly System.Windows.Forms.Timer animation = new() { Interval = 90 };
    // Only follows the HWND's rectangle; renderer and expensive occlusion
    // checks retain their existing cadence. Also works in Eco mode.
    private readonly System.Windows.Forms.Timer windowFollowTimer = new() { Interval = 33 };
    private readonly ToolTip surfaceHint = new() {
        AutoPopDelay = 2600, InitialDelay = 0, ReshowDelay = 0,
        ShowAlways = true
    };
    private Process? bridge;
    private StreamWriter? writer;
    private bool connected;
    private string voicePhase = "idle";
    private bool voiceReady;
    private string? pendingGroqRequestId;
    // H36-C6C: owner-bound reviewed cloud proposal (never tool approval).
    private string? pendingPlannerRequestId;
    private string? pendingPlannerIntent;
    private long pendingPlannerRequestedAt;
    private string? pendingGroqAction;
    private bool groqModeActive;
    private bool rememberGroqOnCurrentApply;
    private bool groqStartupChecked;
    private long pendingGroqRequestedAt;
    private string? pendingMicRequestId;
    private long pendingMicRequestedAt;
    // When clicking the toolbar Mic starts recording, keep its elapsed timer
    // visible during capture. Defer any configured recording-time Chat
    // auto-open until recording ends; keyboard F9 keeps its old semantics.
    private bool guiMicCaptureActive;
    private bool gestureMicListening;
    private bool guiMicBubblePending;
    private bool guiMicQuestionAccepted;
    private long guiMicIdleAt = -1;
    private bool dragging;
    private Point mouseStart;
    private Point windowStart;
    private string mode = "chibi";
    private string anchor = "right";
    private int avatarHeight = 200;
    private int chibiHeight = 200;
    private int fullHeight = 450;
    private int frame;
    private string motionMode = "balanced";
    private string packId = "default";
    private string? managedPack;
    private string characterName;
    private string? pendingCharacterSwitch;
    private string? pendingStudioRequest;
    // H39 Capri Memory IPC: bounded wait, never leave settings permanently
    // disabled if a managed Python response was dropped.
    private long pendingCapriMemoryAt = -1;
    private const int CapriMemoryReplyTimeoutMs = 12000;
    private readonly System.Windows.Forms.Timer characterSwitchWatchdog = new() { Interval = 15000 };
    private readonly string legacyPack;
    private string status = "Preview only";
    private string spriteStatus = "Geometric fallback";
    private SpriteAssets? spriteAssets;
    private CapriVisualAssets? capriVisualAssets;
    private CapriDesktopAnimations? desktopAnimations;
    private long reactionStartedAt = -1;
    // Stable across voice phases: the idle body no longer jumps to frame 0
    // every time processing/speaking toggles.
    private long desktopAnimationEpoch = Environment.TickCount64;
    private long introStartedAt = -1;
    private long phaseStartedAt = Environment.TickCount64;
    private long sequence;
    private bool closing;
    private bool capriExitPromptOpen;
    private ChatPanel? chatPanel;
    private CapriHoverBar? capriHoverBar;
    private CapriQuickComposer? capriComposer;
    // Unsent text survives a dock-theme recreation without persisting speech,
    // user drafts or secrets to JSON. Clear on character identity change.
    private string? capriComposerDraft;
    private CapriAnswerBox? capriAnswerBox;
    private CapriVoiceConfirmationPopup? capriVoiceConfirmation;
    private CapriGuidedChoicesPopup? capriGuidedChoices;
    // Latched across recording -> processing -> confirming -> idle, so
    // delayed Guided stage packets cannot steal space from Mic review.
    private bool capriMicChoiceSuspended;
    // Per-session display only. Config is explicitly copied from Python
    // settings into the child env; never used as authorization for tools.
    private readonly bool capriSuggestionButtonsEnabled =
        Environment.GetEnvironmentVariable("SATOU_CAPRI_SUGGESTION_BUTTONS") == "true";
    private readonly bool capriGuidedSpeechEnabled =
        Environment.GetEnvironmentVariable("SATOU_CAPRI_CHAT_SPEECH_MODE") == "guided";
    // Voice review is transient UI only, never inserted into Chat/All Chat
    // or the remembered final answer.
    private bool capriReviewBubbleActive;
    private readonly System.Windows.Forms.Timer capriHoverTimer = new() { Interval = 120 };
    private long capriHoverLastAt;
    private string capriLastAnswer = "";
    private bool capriLastAnswerFinal;
    private bool capriLastAnswerError;
    private SettingsForm? settingsPanel;
    private CompanionDock? dock;
    private DockPreferences dockPrefs = DockPreferences.Default;
    private RadialMenuPreferences radialPreferences = RadialMenuPreferences.Default;
    private BehaviorPreferences behaviorPreferences = BehaviorPreferences.Default;
    private CapriGesturePreferences gesturePreferences = CapriGesturePreferences.Default;
    private readonly CapriGestureProcess gestureProcess = new();
    // H36-B1: READ-ONLY session owner in the avatar process, OFF at startup.
    // Display/coordination only; never an Agent Desktop action permission.
    private readonly CapriPcControlManager pcControl = new();
    private readonly System.Windows.Forms.Timer pcPointerPoll = new() { Interval = 100 };
    private readonly System.Windows.Forms.Timer pcAckWatchdog = new() { Interval = 200 };
    private readonly System.Windows.Forms.Timer pcActionWatchdog = new() { Interval = 200 };
    // H36-C2: volatile managed-child session identity. The nonce is supplied
    // only through the existing private parent-to-child launch environment.
    private readonly string? pcPipeNonce =
        Environment.GetEnvironmentVariable("SATOU_PC_SESSION_PIPE_NONCE");
    // CTR-02C3: one-launch challenge for the local command-approval dialog.
    private readonly string? commandApprovalNonce =
        Environment.GetEnvironmentVariable("SATOU_CAPRI_COMMAND_APPROVAL_NONCE");
    private string? pendingCommandApprovalId;
    private string? pendingCommandApprovalToken;
    private readonly Dictionary<string, long> pendingCommandApprovalResults = new(StringComparer.Ordinal);
    private bool commandApprovalDialogOpen;
    private string? pcSessionId;
    private long pcWireSequence;
    private long pcLastHeartbeatMs;
    private string? pcPendingAckId;
    private long pcPendingAckGeneration;
    private long pcPendingAckSequence;
    private long pcAckRequestedAt;
    private bool pcPythonConfirmed;
    private string? pcActionRequestId;
    private long pcActionStartedAt;
    private string pcActionMessage = "";
    private bool pcActionConsentDialogOpen;
    private bool pcActionExecutionDispatched;
    private readonly bool agentDesktopToolsAvailable =
        Environment.GetEnvironmentVariable("SATOU_DESKTOP_AGENT_TOOLS_AVAILABLE") == "1";
    private readonly bool companionEnabled =
        (Environment.GetEnvironmentVariable("SATOU_COMPANION_ENABLED") ?? "true")
        .ToLowerInvariant() is "true" or "1" or "yes" or "on";
    private readonly bool assistantEnabled =
        Environment.GetEnvironmentVariable("SATOU_ASSISTANT_ENABLED") == "true";
    private readonly CompanionBehavior behavior = new();
    private readonly CapriLipSync lipSync = new();
    private readonly CapriDockTransition dockExit = new();
    private readonly DockTransitSequence transit = new();
    private DockTransitOverlay? transitOverlay;
    private readonly AvatarWalkController walk = new();
    private readonly CapriGravityMotion capriGravity = new();
    // Switch off via environment only when checking a regression. Other
    // visual packs and existing drag sprite selection remain untouched.
    private readonly bool capriPhysicsEnabled =
        Environment.GetEnvironmentVariable("SATOU_CAPRI_GRAVITY_ENABLED") != "0";
    // Local scene emotes remain listed but paused for sprite/physics QA.
    // Calibration preview can still explicitly play its selected asset.
    private readonly bool avatarPoseEventsEnabled =
        Environment.GetEnvironmentVariable("SATOU_CAPRI_POSE_EVENTS_ENABLED") == "1";
    private bool CapriPhysicsActive => companionEnabled && capriPhysicsEnabled &&
        packId == "capri-desktop" &&
        behaviorPreferences.CapriDesktopPose == CapriPoseFamily.Modern &&
        desktopAnimations != null;

    // Original Capri Desktop standing art faces left. Right steps mirror
    // standing pose too, and the direction is retained after walking stops.
    // Only accepted manual steps change this UI-only orientation state.
    private int lastFacingDirection = -1;
    // Short same-family blend from Classic walk.png back to Classic standing.
    // No extra timers, no cross-family overlays, and no voice-controlled motion.
    private long walkSettleStartedAt = -1;
    private long walkLastFrameAge;
    private bool walkSettleFlipped;
    private float walkSettleInitialOpacity = 1f;
    // Keep native walk animation phase independent of the frame-rate of
    // desktop window motion; repeated same-direction steps do not restart art.
    private long walkVisualEpoch = -1;
    private long walkEnterStartedAt = -1;
    // S11-D3C1: local-only optional scene emotes. This never grants
    // camera, screenshot, desktop input or background AI permissions.
    private readonly System.Windows.Forms.Timer rightHold = new() { Interval = 480 };
    private ContextMenuStrip? emoteMenu;
    private AvatarRadialMenu? radialMenu;
    private AvatarCategoryMenu? categoryMenu;
    private AvatarCascadeMenu? cascadeMenu;
    private ProductivityWorkspace? productivityWorkspace;
    private ReminderNotifications? reminderNotifications;
    private bool rightPending, rightHeld;
    private Point rightPressScreen;
    private string scenePose = "idle";
    private long scenePoseStartedAt = -1, scenePoseUntil = -1;
    private bool sceneSeated;
    private IntPtr sceneWindow = IntPtr.Zero;
    private long nextWindowCheck;
    private IntPtr relativeAnchorWindow;
    private double relativeWindowAnchor = .5;
    private int windowSeatLocalX;
    private bool windowSeatIsFolder;
    private Rectangle windowSeatPreviousBounds = Rectangle.Empty;
    private long windowSeatLastMovedAt = -1;
    private bool restVisualSuppressed;
    private bool restOcclusionPaused;
    private Rectangle[] restOcclusionClips = Array.Empty<Rectangle>();
    private Size restOcclusionRegionSize;
    private long restSuppressedAt;
    private long nextSceneAt = long.MaxValue;
    private long nextIdleGlitchAt = long.MaxValue;
    // Isolated micro-glitch never starts or stops a physics seat, unlike
    // the legacy ambient event scheduler (which remains OFF).
    private long nextMicroGlitchAt = long.MaxValue;
    private long microGlitchStartedAt = -1;
    private string microGlitchClip = "";
    private long nextRestBlinkAt = long.MaxValue;
    private long restBlinkStartedAt = -1;
    private long nextRandomMoveAt = long.MaxValue;
    private bool randomStepActive;
    private bool stayWalking, stayTeleport; // session-local emote constraints
    private bool sceneOnTaskbar;
    private bool dragMoved, dragDangle, dragWasFloating, dragWasFalling;
    private bool sceneOnDock;
    private int dockSeatLocalX;
    private Rectangle dockSeatPreviousBounds = Rectangle.Empty;
    private long dockSeatLastMovedAt = -1;
    private Rectangle sceneIconBounds = Rectangle.Empty;
    private long nextSurfaceCheck;
    // Physics landing owns a stable seat; old random emote expiry/occlusion
    // must not snap it immediately back to upright idle.
    private bool physicsSeatActive;
    private long physicsSeatAt = -1;
    private IntPtr physicsSeatForeground;
    private int physicsSupportMisses;
    private bool physicsSeatOverlapInitialized;
    private bool physicsSeatPreviousOverlap;
    private long dropRestDue = -1, holdRestProbeAt = -1;
    private bool holdRestSettled;
    private Point dropRestOrigin, dropRestPointer;
    private IntPtr dropRestWindow;
    private bool dropRestTaskbar;
    private string dropRestPose = "idle";
    private Rectangle dragSurface;
    private int dragSurfaceAnchorY;
    private IntPtr dragSurfaceWindow;
    private long dragDangleStartedAt;
    private long lastTopmostCheck;
    private long nextRandomTurnAt = long.MaxValue;
    private string? sceneResumePose;
    private long sceneResumeUntil;
    private bool sceneResumeAmbient;
    private bool scenePoseAmbient;
    private readonly Random sceneRandom = new();
    private const int SceneTeleportMs = 680; // fallback if native clips unavailable
    private bool sceneTeleportNative;
    private bool sceneTeleportArrive;
    // Native pose-aware FX are distinct from legacy Classic leave/arrive.
    private string sceneSurfaceLeaveClip = "";
    private string sceneSurfaceArriveClip = "";
    private string dockSurfaceLeaveClip = "";
    private string dockSurfaceArriveClip = "";
    private int dockSurfaceLeaveFacing;
    private int dockSurfaceArriveFacing;
    private int sceneSurfaceLeaveFacing;
    private bool sceneTeleportAmbient;
    private int sceneTeleportDurationMs = SceneTeleportMs;
    private string sceneTeleportStyle = "off";
    private bool quickRecallHidePending;
    private long sceneTeleportStartedAt = -1;
    private Point sceneTeleportDestination;
    private bool sceneTeleportMoved;
    private string sceneAfterTeleport = "idle";
    private IntPtr sceneAfterWindow = IntPtr.Zero;
    private bool sceneAfterTaskbar;
    private bool sceneAfterFloating;
    private int sceneAfterFacing;
    private DockTransitOverlay? sceneTeleportOverlay;

    private readonly object chatOutputLock = new();
    private Stream? chatOutput;

    public AvatarForm()
    {
        // Fail closed if Python did not acknowledge a lifecycle transition:
        // a delivered GUI packet is never proof of Python PC session state.
        pcAckWatchdog.Tick += (_, _) => {
            if (pcPendingAckId is null)
            {
                pcAckWatchdog.Stop();
                return;
            }
            if (Environment.TickCount64 - pcAckRequestedAt >= 2200)
            {
                StopPcSession();
                ShowSurfaceHint("PC OFF · Python tidak mengonfirmasi sesi; coba lagi.");
            }
        };
        // A missing/late preview never authorizes action. A prepared proposal
        // times out locally; Python separately expires the one-shot grant.
        pcActionWatchdog.Tick += (_, _) => {
            if (pcActionRequestId is null)
            {
                pcActionWatchdog.Stop();
                return;
            }
            if (Environment.TickCount64 - pcActionStartedAt > 35000)
            {
                pcActionRequestId = null;
                pcActionWatchdog.Stop();
                pcActionMessage = "Notepad: permintaan kedaluwarsa. Tidak ada retry.";
                ShowSurfaceHint(pcActionMessage);
            }
        };
        // H36-B1 conservative physical-pointer handoff. No mouse/keyboard
        // injection here; any significant displacement pauses PC mode.
        pcPointerPoll.Tick += (_, _) => {
            if (pcControl.State != CapriPcControlState.ArmedReadOnly)
            {
                pcPointerPoll.Stop();
                return;
            }
            var now = Environment.TickCount64;
            var cursor = Cursor.Position;
            // Manual navigation INSIDE the focused Capri PC Control page
            // is not a takeover. The guard still PAUSES for movement outside
            // that page and immediately after approved action dispatch.
            bool localNavigation = !pcActionExecutionDispatched &&
                (pcActionConsentDialogOpen ||
                 settingsPanel is { IsDisposed: false } panel &&
                 panel.IsTrustedPcControlNavigation(cursor));
            pcControl.ObservePointer(cursor.X, cursor.Y, now,
                trustedPcSettingsNavigation: localNavigation);
            if (pcControl.State == CapriPcControlState.PausedTakeover)
            {
                InvalidatePcAction("Notepad: sesi PAUSED; persetujuan dibatalkan.");
                pcPointerPoll.Stop();
                // Revoke immediately on mouse takeover; send failure means
                // local state also goes OFF while Python expires its lease.
                if (!SendPcLifecycle("pause", false)) StopPcSession();
                return;
            }
            if (now - pcLastHeartbeatMs >= 500)
            {
                if (!SendPcLifecycle("heartbeat", false))
                    StopPcSession();
                else
                    pcLastHeartbeatMs = now;
            }
        };
        // G23.3i: only CapriGestureProcess' managed Process handle is
        // authoritative for this session lifecycle, never child stdout.
        gestureProcess.TrustedSessionStarted += (id, allowed, pose) =>
            SendManagedGestureLifecycle("start", id, allowed, pose);
        gestureProcess.TrustedSessionExited += id =>
            SendManagedGestureLifecycle("exit", id, false, "");
        gestureProcess.TrustedMicSignal += (id, action) =>
            SendManagedGestureMicSignal(id, action);
        gestureProcess.TrustedDictationSessionStarted += (id, allowed, pose, dictation) =>
            SendManagedGestureLifecycle("start", id, allowed, pose, dictation);
        gestureProcess.TrustedDictationSignal += (id, action, request) =>
            SendManagedDictationSignal(id, action, request);
        Text = "Satou Desktop Preview — no AI/tools";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        TopMost = true;
        KeyPreview = true;
        BackColor = TransparentColor;
        TransparencyKey = TransparentColor;
        SetStyle(ControlStyles.AllPaintingInWmPaint |
                 ControlStyles.UserPaint |
                 ControlStyles.OptimizedDoubleBuffer, true);

        var root = FindProjectRoot();
        dockPrefs = DockPreferences.Load(root);
        radialPreferences = RadialMenuPreferences.Load(root);
        // Explicitly saved random-event preferences now control ambience.
        // Default remains OFF; manual sprite QA can still use its own flag.
        behaviorPreferences = BehaviorPreferences.Load(root);
        headPatEnabled = CapriHeadPatPreferences.Load(root);
        headPatTuning = CapriHeadPatPreferences.LoadTuning(root);
        headPatToleranceSettings = CapriHeadPatPreferences.LoadTolerance(root);
        headPatVoiceMode = CapriHeadPatPreferences.LoadVoiceMode(root);
        if (headPatTuning.HandGif) headPatHand = CapriHeadPatHandFrames.TryLoad(root);
        gesturePreferences = CapriGesturePreferences.Load(root);
        var restored = AvatarPreferences.TryLoad(root, out var preference);
        if (restored)
        {
            mode = preference.Mode;
            anchor = preference.Anchor;
            chibiHeight = preference.ChibiHeightPx;
            fullHeight = preference.FullHeightPx;
            requestedTopmost = preference.AlwaysOnTop;
            TopMost = requestedTopmost;
            motionMode = preference.MotionMode;
            packId = preference.PackId;
        }
        var character = Environment.GetEnvironmentVariable("SATOU_VISUAL_EVENTS_STDIN") == "1"
            ? Environment.GetEnvironmentVariable("SATOU_MANAGED_CHARACTER") : null;
        managedPack = character switch { "satou" => "default", "capri" => "capri-desktop", _ => null };
        // Standalone dotnet run is a visual preview, never a voice owner.
        // An explicit preview switch, or an already-saved Capri visual
        // pack, must still use Capri Night City Chat and Settings chrome.
        if (managedPack == null &&
            Environment.GetEnvironmentVariable("SATOU_PREVIEW_PACK") ==
                CapriPreviewIdentityPolicy.PreviewPack)
            packId = CapriPreviewIdentityPolicy.PreviewPack;
        characterName = managedPack == null
            ? CapriPreviewIdentityPolicy.CharacterForPack(packId)
            : character == "capri" ? "Capri" : "Satou";
        legacyPack = packId;
        if (managedPack != null)
        {
            packId = managedPack;
            Text = characterName + " Desktop Companion";
        }
        else
            Text = CapriPreviewIdentityPolicy.PreviewWindowTitle(packId);
        CapriDialogueBank.Root=root;
        aceEnabled=CapriAvatarControlPreferences.Load(root);
        aceWindowControlEnabled=CapriAceWindowControlPolicy.Load(root);
        ApplyAceVisualPreferences(CapriAceVisualPreferences.Load(root));
        moodEngine.Initialize(CapriMoodTuning.Load(root),MoodSessionActive,Environment.TickCount64);
        mischief.Configure(CapriMischiefTuning.Load(root),Environment.TickCount64);
        livingSchedule.Configure(CapriLivingPreferences.Load(root));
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

        // Short right click opens chat; long right click opens radial categories.
        var researchProvider = assistantEnabled
            ? Environment.GetEnvironmentVariable("SATOU_DESKTOP_RESEARCH_PROVIDER") ?? "" : "";
        chatPanel = new ChatPanel(OpenSettingsPanel, SendTypedChat, root, characterName,
            OpenChoiceTool, researchProvider, SendResearch,
            assistantEnabled ? Environment.GetEnvironmentVariable("SATOU_DESKTOP_TOOL_MENU") ?? "" : "",
            SendToolRequest, SendToolDecision,
            StartCapriGestureFromPalette, OpenPcControlFromChat,
            SendReviewedPlannerRequest, TryAvatarChat);
        chatPanel.CapriAnswerChanged += OnCapriAnswerChanged;
        chatPanel.CapriSuggestionChoicesReady += ShowCapriSuggestedChoices;
        chatPanel.ApplyCapriNightCityTheme(dockPrefs.Theme);
        capriHoverTimer.Tick += (_, _) => {
            TickCapriHover();
            TickAceVoice();
            TickAcePlan();
            TickAcePossession();
            TickAceWindow();
            TickLiving(Environment.TickCount64);
            TickCapriSfx();
            TickDockModules();
            FollowCapriGuidedChoices();
        };
        capriHoverTimer.Start();
        characterSwitchWatchdog.Tick += (_, _) => {
            characterSwitchWatchdog.Stop();
            if (pendingCharacterSwitch == null) return;
            // Unknown authoritative state: never unlock the old character.
            // A late acknowledgement can still complete the switch.
            status = "Character acknowledgement pending";
            settingsPanel?.UpdateCharacterStatus("Belum ada konfirmasi. Tunggu atau tutup aplikasi dan mulai ulang.");
            ShowSurfaceHint("Pergantian belum dikonfirmasi. Chat tetap dikunci.");
        };

        rightHold.Tick += (_, _) => {
            rightHold.Stop();
            if (!rightPending ||
                (Control.MouseButtons & MouseButtons.Right) == 0) return;
            rightPending = false;
            rightHeld = true;
            OpenHoldMenu(rightPressScreen);
        };
        windowFollowTimer.Tick += (_, _) => {
            if (exclusiveFace || !CapriPhysicsActive || !WindowRest || dragging || closing || !Visible)
                return;
            long now = Environment.TickCount64;
            if (CapriSeatStabilityPolicy.ReleaseOnMinimize(
                    CompanionWindowSurfaces.AttachedWindowMinimized(sceneWindow)))
            {
                ReleaseMinimizedWindowSeat(now);
                return;
            }
            if (CompanionWindowSurfaces.TryBounds(sceneWindow, out var ledge))
                UpdateAttachedWindowPosition(ledge);
        };
        animation.Tick += (_, _) => {
            var now = Environment.TickCount64;
            if(exclusiveFace) { EnsureTopmost(); return; }
            TickScene(now);
            TickCapriGravity(now);
            TickAieProbe(now);
            TickHeadPat(now);
            if (walk.Active)
            {
                if (voicePhase != "idle" || motionMode == "static" ||
                    !Visible || transit.Active || closing)
                    StopWalk();
                else
                {
                    Location = walk.Position(now);
                    if (walk.Finished(now)) {if(aceBodyPlan!=null && aceStepState=="walk") aceWalkCompleted=true; FinishWalkNaturally(now);}
                }
            }
            if (walkSettleStartedAt >= 0 &&
                now - walkSettleStartedAt >= AvatarWalkController.SettleMs)
            {
                walkSettleStartedAt = -1;
                UpdateAnimationCadence();
            }
            if (transit.Active)
            {
                if (transit.Finished(now))
                {
                    CompleteDockTransit();
                    return;
                }
                UpdateTransitVisual(now);
            }
            if (behavior.Expire(now))
            {
                RefreshDock();
                UpdateAnimationCadence();
            }
            EnsureTopmost();
            frame++;
            Invalidate();
        };
        UpdateAnimationCadence();
        VisibleChanged += (_, _) => {
            if (!Visible) {
                // A Hide is not necessarily a crash: track it separately.
                Program.LogDesktopLifecycle("avatar_hidden");
                StopLiveFace("avatar-hidden");
                aieProbe.Cancel();
                mischief.Cancel(Environment.TickCount64,"avatar-hidden");
                StopMischiefCue();
                headPatPressAt = -1;
                ClearPatReaction();
                headPatTolerance.Reset();
                headRub.Reset();
                rubPulse = false;
                headPatPulse.Cancel();
                CancelHoldRest();
                StopWalk();
            }
            UpdateAnimationCadence();
            EnsureTopmost(force: true);
        };
        Activated += (_, _) => EnsureTopmost(force: true);
        Deactivate += (_, _) => EnsureTopmost(force: true);
        Resize += (_, _) => {
            if (walk.Active) StopWalk();
            UpdateAnimationCadence();
        };
        Shown += (_, _) => {
            dock = new CompanionDock(dockPrefs, OpenSettingsPanel, OpenDockChat,
                SummonAvatar, DockRightRecall, OpenRadialMenu,
                ApplyDockPreferences,OnDockModuleAction);
            // Dock may briefly enter above Capri inside the topmost band
            // when focused. Restore avatar without changing foreground focus.
            dock.Activated += (_, _) => EnsureTopmost(force: true);
            dock.Shown += (_, _) => EnsureTopmost(force: true);
            // Follow the dock while its own grip is being dragged. Waiting
            // for the 180ms physics tick makes the perch visibly slide away.
            chatPanel?.BindDockSnapTarget(dock);
            if(chatPanel!=null){
                chatPanel.Move+=(_,_)=>{dockMusic?.FollowDock();FollowDockSeat();};
                chatPanel.Resize+=(_,_)=>{dockMusic?.FollowDock();FollowDockSeat();};
                chatPanel.VisibleChanged+=(_,_)=>{dockMusic?.FollowDock();FollowDockSeat();};
            }
            dock.Move += (_, _) => {FollowDockSeat();chatPanel?.FollowDockAttachment();};
            dock.Resize += (_, _) => {FollowDockSeat();chatPanel?.FollowDockAttachment();};
            dock.Move += (_,_)=>dockMusic?.FollowDock();
            dock.Resize += (_,_)=>dockMusic?.FollowDock();
            dock.VisibleChanged += (_, _) => chatPanel?.FollowDockAttachment();
            dock.Show();
            StartDesktopShortcuts();
            StartDockModules();
            RefreshDock();
            if (dockPrefs.StartVisible)
                RecallAvatar();
            else
            {
                // No entrance FX when the user opted to start hidden:
                // otherwise the timer stops but the overlay would remain.
                CancelDockHide();
                Opacity = 0.0;
                Location = HomeLocation();
                Hide();
                Opacity = 1.0;
            }
            RefreshDock();
            EnsureTopmost(force: true);
            if (CapriPhysicsActive && Visible &&
                !sceneSeated && !capriGravity.Floating)
                capriGravity.BeginFall(Environment.TickCount64);
            if (Environment.GetEnvironmentVariable("SATOU_VISUAL_EVENTS_STDIN") == "1")
            {
                StartVoicePhaseFeed();
                reminderNotifications = ReminderNotifications.Start(
                    SendWorkspacePacket, CanShowReminder, () => Bounds, ActOnReminder);
            }
            else
                StartPreviewBridge();
        };
        FormClosing += (_, args) => {
            Program.LogDesktopLifecycle("avatar_form_closing_" +
                args.CloseReason.ToString());
            DisposeDockModules();
            desktopShortcuts?.Dispose();
            desktopShortcuts=null;
            capriSfx.Dispose();
            StopLiving("avatar closing");
            aieProbe.SetEnabled(false);
            StopMischiefCue();
            StopLiveFace("avatar-closing");
            headPatPressAt = -1;
            headPatPulse.Cancel();
            gestureProcess.RequestShutdown();
            StopPcSession();
            dock?.AllowClose();
            StopScene(true);
            SaveVisualPreferences();
            StopPreviewBridge();
        };
        FormClosed += (_, _) => {
            patBubble?.Dispose();
            patBubble = null;
            headPatHand?.Dispose();
            headPatHand = null;
            characterSwitchWatchdog.Stop();
            characterSwitchWatchdog.Dispose();
            rightHold.Stop();
            rightHold.Dispose();
            pcPointerPoll.Stop();
            pcPointerPoll.Dispose();
            pcAckWatchdog.Stop();
            pcAckWatchdog.Dispose();
            pcActionWatchdog.Stop();
            pcActionWatchdog.Dispose();
            radialMenu?.Cancel();
            categoryMenu?.Close();
            // A native ToolStrip menu may still be closing through
            // ModalMenuFilter; Close, but do not synchronously Dispose it.
            cascadeMenu?.Close();
            emoteMenu?.Dispose();
            surfaceHint.Dispose();
            CancelSceneTeleport();
            capriHoverTimer.Stop();
            capriHoverTimer.Dispose();
            capriHoverBar?.Dispose();
            capriComposer?.Dispose();
            capriAnswerBox?.Dispose();
            capriVoiceConfirmation?.Dispose();
            capriGuidedChoices?.Dispose();
            windowFollowTimer.Dispose();
            animation.Dispose();
            dock?.Dispose();
            dock = null;
            try { chatOutput?.Dispose(); } catch (IOException) { }
            chatPanel?.Dispose();
            reminderNotifications?.Dispose();
            productivityWorkspace?.Dispose();
            settingsPanel?.Dispose();
            spriteAssets?.Dispose();
            capriVisualAssets?.Dispose();
            desktopAnimations?.Dispose();
            CloseTransitOverlay();
            spriteAssets = null;
            capriVisualAssets = null;
            desktopAnimations = null;
        };
    }

    private Rectangle HoverVisualBounds()
    {
        if(exclusiveFace && liveFace is {Visible:true,IsDisposed:false}) return liveFace.Bounds;
        // Sprite bounds differ substantially: idle 116x384, perch 196x384,
        // laydown 372x250. The full avatar HWND reserves room for the
        // biggest pose, so placing controls from Bounds causes huge gaps.
        if (desktopAnimations == null ||
            behaviorPreferences.CapriDesktopPose != CapriPoseFamily.Modern)
            return Bounds;
        string family = sceneSeated ? SurfacePose : scenePose == "idle"
            ? "idle" : "";
        if (family.Length == 0) return Bounds;
        bool mirror = sceneSeated
            ? CapriPerchFacingPolicy.FlipPerch(lastFacingDirection)
            : AvatarWalkController.FlipStanding(lastFacingDirection);
        string clip = sceneSeated
            ? CapriPerchFacingPolicy.SourceClip(
                family, lastFacingDirection, desktopAnimations.HasClip)
            : mirror && desktopAnimations.HasClip("idle_flipped")
                ? "idle_flipped" : "idle";
        return desktopAnimations.TryVisualScreenBounds(
            clip, sceneSeated ? PoseHeight(family) : avatarHeight,
            Bounds, mirror, out var visual) ? visual : Bounds;
    }

    private Rectangle VisibleCapriDockObstacle() =>
        dock is { Visible: true, IsDisposed: false }
            ? dock.Bounds : Rectangle.Empty;

    private Rectangle ActiveCapriOverlayReservation() =>
        CapriOverlayReservationPolicy.Active(
            capriHoverBar?.Bounds ?? Rectangle.Empty,
            capriHoverBar is { Visible: true },
            capriComposer?.Bounds ?? Rectangle.Empty,
            capriComposer is { Visible: true });

    private bool CanShowPassiveCapriAnswer() =>
        !exclusiveFace && !DockToolsOwnsSurface && CapriUiOverlayPolicy.CanShowPassiveAnswer(
            packId == "capri-desktop", Visible, dragging,
            sceneTeleportStartedAt >= 0, transit.Active, dockExit.Active,
            chatPanel?.Visible == true, settingsPanel?.Visible == true,
            radialMenu?.Visible == true || cascadeMenu?.Visible == true,
            categoryMenu?.Visible == true || emoteMenu?.Visible == true ||
                capriCommandPresets?.Visible == true);

    private bool CanKeepCapriQuickInput() =>
        !exclusiveFace && !DockToolsOwnsSurface && CapriUiOverlayPolicy.CanKeepQuickInput(
            packId == "capri-desktop", Visible, dragging,
            sceneTeleportStartedAt >= 0, transit.Active, dockExit.Active,
            chatPanel?.Visible == true, settingsPanel?.Visible == true,
            radialMenu?.Visible == true || cascadeMenu?.Visible == true,
            categoryMenu?.Visible == true || emoteMenu?.Visible == true ||
                capriCommandPresets?.Visible == true);

    private void FollowCapriVoiceConfirmation()
    {
        if (capriVoiceConfirmation is not { Visible: true }) return;
        capriVoiceConfirmation.Follow(HoverVisualBounds(),
            Screen.FromControl(this).WorkingArea,
            capriAnswerBox is { Visible: true } ? capriAnswerBox.Bounds
                                                : Rectangle.Empty,
            dock is { Visible: true } ? dock.Bounds : Rectangle.Empty);
    }

    private CapriGuidedChoicesPopup GetCapriChoicePopup()
    {
        return capriGuidedChoices ??= new CapriGuidedChoicesPopup(
            dockPrefs.Theme,
            option => chatPanel?.TrySubmitGuidedChoice(option) == true,
            (sourceId, index) => chatPanel?.TrySubmitSuggestedChoice(sourceId, index) == true);
    }

    private void ShowCapriSuggestedChoices(string sourceId,
        IReadOnlyList<ChatChoices.Choice> choices, int answerLength)
    {
        if (!capriSuggestionButtonsEnabled || capriMicChoiceSuspended ||
            voicePhase is "recording" or "confirming" ||
            capriVoiceConfirmation is { Visible: true } ||
            packId != "capri-desktop" ||
            characterName != "Capri" || closing || !Visible ||
            pendingCharacterSwitch != null || pendingGroqRequestId != null ||
            chatPanel == null || choices.Count is < 2 or > 3 ||
            // Guided responses present their own authoritative options.
            (capriGuidedSpeechEnabled && answerLength is >= 480 and <= 4000) ||
            (capriGuidedChoices is { Visible: true } popup &&
             popup.Stage is "choose" or "full_offer"))
            return;
        var chooser = GetCapriChoicePopup();
        chooser.PresentSuggestions(sourceId, choices,
            HoverVisualBounds(), Screen.FromControl(this).WorkingArea,
            capriAnswerBox is { Visible: true } ? capriAnswerBox.Bounds
                                                : Rectangle.Empty,
            dock is { Visible: true } ? dock.Bounds : Rectangle.Empty);
        chooser.SetReady(voicePhase == "idle" && chatPanel.CanSwitchCharacter);
        EnsureTopmost(force: true);
    }

    private void FollowCapriGuidedChoices()
    {
        if (capriMicChoiceSuspended ||
            capriVoiceConfirmation is { Visible: true } ||
            capriGuidedChoices is not { Visible: true }) return;
        capriGuidedChoices.Follow(HoverVisualBounds(),
            Screen.FromControl(this).WorkingArea,
            capriAnswerBox is { Visible: true } ? capriAnswerBox.Bounds
                                                : Rectangle.Empty,
            dock is { Visible: true } ? dock.Bounds : Rectangle.Empty);
    }

    private bool RequestGroqToggle(string action)
    {
        // Managed Settings and the initial startup prompt share this consent dialog.
        // Typed slash text, model output and tool commands never call it.
        if (managedPack != "capri-desktop" || characterName != "Capri" ||
            closing || pendingCharacterSwitch != null ||
            pendingGroqRequestId != null || action is not ("on" or "off"))
            return false;
        if (action == "on")
        {
            var keys = ApiKeyEnvStore.ReadConfigured(FindProjectRoot());
            if (!keys.TryGetValue("GROQ_API_KEY", out bool configured) || !configured)
            {
                ShowSurfaceHint("Simpan GROQ_API_KEY di Settings > AI Models dahulu.");
                return false;
            }
            if (!voiceReady || voicePhase != "idle" ||
                chatPanel?.CanSwitchCharacter != true ||
                pendingStudioRequest != null || gestureProcess.IsRunning)
            {
                ShowSurfaceHint("Selesaikan sesi Mic, chat, gesture, atau persetujuan dahulu.");
                return false;
            }
            var warning =
                "Aktifkan Groq untuk Chat/Quick Input dan transkrip percakapan Mic Capri?\n\n" +
                "Pesan yang lolos Privacy Gateway akan dikirim ke penyedia Groq " +
                "dan diproses di cloud. Penyaring otomatis tidak menjamin " +
                "semua data pribadi tersaring. Jangan ketik atau ucapkan rahasia atau data sensitif.\n\n" +
                "File, layar, kamera, tool, audio, dan memori Satou tetap lokal. " +
                "HANYA fakta Capri yang kamu simpan sendiri, tandai IZIN GROQ " +
                "per-fakta, dan aktifkan pada pengaturan global Capri Memory " +
                "boleh ikut sebagai konteks cloud. Izin default OFF. " +
                "YES: Izinkan dan INGAT untuk sesi Capri berikutnya di perangkat ini.\n" +
                "NO: Izinkan hanya sesi saat ini. CANCEL: Batal.\n\n" +
                "Pilih Local di Settings untuk menghentikan pengiriman berikutnya. " +
                "Permintaan yang sudah terkirim tidak dapat ditarik kembali.";
            IWin32Window consentOwner = settingsPanel is { IsDisposed: false }
                ? settingsPanel : this;
            var consent = MessageBox.Show(consentOwner, warning,
                "Izin Groq · YES=Ingat, NO=Sesi Ini, CANCEL=Batal",
                MessageBoxButtons.YesNoCancel, MessageBoxIcon.Warning,
                MessageBoxDefaultButton.Button3);
            if (consent == DialogResult.Cancel) return false;
            rememberGroqOnCurrentApply = consent == DialogResult.Yes;
        }
        // Preference alone NEVER authorizes cloud. The Python owner
        // reloads this flag and key, and revalidates the fresh consent.
        if (!SafeEnvSettings.TrySave(FindProjectRoot(),
                new Dictionary<string, string> {
                    ["SATOU_GROQ_CHAT_ENABLED"] = action == "on" ? "true" : "false",
                    ["SATOU_CAPRI_GROQ_VOICE_TRANSCRIPT_ENABLED"] = action == "on" ? "true" : "false",
                    // Persist the owner-selected route, not cloud authorization.
                    ["SATOU_CAPRI_PROVIDER_PREFERENCE"] = action == "on" ? "groq" : "local",
                    ["SATOU_CAPRI_GROQ_REMEMBERED_CONSENT"] =
                        action == "on" && rememberGroqOnCurrentApply ? "true" : "false"
                }, out _))
        {
            ShowSurfaceHint("Gagal menyimpan mode ke .env lokal.");
            return false;
        }
        return SendGroqControl(action);
    }

    private bool SendGroqControl(string action)
    {
        string ident = "groq-" + Guid.NewGuid().ToString("N");
        string packet = JsonSerializer.Serialize(new {
            version = 1, type = "groq.control", request_id = ident,
            payload = new { action, character = "capri", confirmed = action == "on" }
        });
        pendingGroqRequestId = ident;
        pendingGroqAction = action;
        pendingGroqRequestedAt = Environment.TickCount64;
        if (!WriteGuiPacket(packet, 512))
        {
            // A partially written request has unknown owner status; leave
            // chat locked, never silently restore local-only interactions.
            ShowSurfaceHint("Backend tidak dapat dikonfirmasi. Chat dikunci; " +
                            "restart Capri untuk kembali ke mode LOCAL.");
            return false;
        }
        return true;
    }

    private void TryStartPreferredGroq()
    {
        if (groqStartupChecked || !voiceReady || !companionEnabled ||
            managedPack != "capri-desktop" || characterName != "Capri" ||
            closing || pendingCharacterSwitch != null || pendingGroqRequestId != null) return;
        groqStartupChecked = true;
        string? root = FindProjectRoot();
        var saved = SafeEnvSettings.Read(root);
        if (saved.GetValueOrDefault("SATOU_CAPRI_PROVIDER_PREFERENCE") != "groq" ||
            !ApiKeyEnvStore.ReadConfigured(root).GetValueOrDefault("GROQ_API_KEY")) return;

        // The default chooses which route to offer. Only an existing grant
        // or an affirmative response in the consent dialog can activate it.
        if (saved.GetValueOrDefault("SATOU_CAPRI_GROQ_REMEMBERED_CONSENT") == "true" &&
            saved.GetValueOrDefault("SATOU_GROQ_CHAT_ENABLED") == "true")
        {
            SendGroqControl("on");
            return;
        }
        RequestGroqToggle("on");
    }

    private bool SendCapriVoiceConfirmation(string action, string text)
    {
        if (capriVoiceConfirmation is not { Visible: true } popup ||
            pendingCharacterSwitch != null || !voiceReady ||
            voicePhase != "confirming")
            return false;
        string ident = popup.PendingId;
        if (!ident.StartsWith("confirm-", StringComparison.Ordinal) ||
            ident.Length != 40) return false;
        var packet = JsonSerializer.Serialize(new {
            version = 1, type = "voice.confirm.action", request_id = ident,
            payload = new { action, text, character = "capri" }
        });
        if (!WriteGuiPacket(packet, 4096))
        {
            ShowSurfaceHint("Konfirmasi GUI tidak terhubung; gunakan F7/F8/F9.");
            return false;
        }
        return true;
    }

    private void OpenCapriVoiceCorrection(string transcript)
    {
        if (chatPanel == null || chatPanel.IsDisposed ||
            capriVoiceConfirmation is not { Visible: true } popup ||
            voicePhase != "confirming" || !CanKeepCapriQuickInput()) return;
        if (capriComposer == null || capriComposer.IsDisposed)
        {
            capriComposer = new CapriQuickComposer(
                SubmitCapriQuick, OpenCapriSlash, dockPrefs.Theme,
                chatPanel.Preferences.ComposerHideSeconds,FindProjectRoot());
            capriComposer.RestoreDraft(capriComposerDraft);
            capriComposerDraft = null;
        }
        // Use existing right-click mini composer, but this Enter routes
        // exclusively to the pending transcript edit, never chat.submit.
        string ident = popup.PendingId;
        capriComposer.BeginVoiceCorrection(transcript, value =>
        {
            if (capriVoiceConfirmation?.PendingId != ident ||
                voicePhase != "confirming") return false;
            if (!SendCapriVoiceConfirmation("edit", value)) return false;
            capriVoiceConfirmation.BeginCorrection(value);
            return true;
        });
        // Review TTS belongs to the Python owner, not the UI. Pause it
        // before the user types; leave pending transcript and F8 gate intact.
        SendCapriVoiceConfirmation("pause", "");
        capriHoverBar?.Hide();
        capriComposer.ShowNear(HoverVisualBounds(),
            Screen.FromControl(this).WorkingArea, this,
            VisibleCapriDockObstacle());
    }

    private void FollowCapriAnswerBubble()
    {
        if (capriAnswerBox is not { Visible: true }) return;
        if (!capriReviewBubbleActive && patHintUntil>Environment.TickCount64)
        {capriAnswerBox.Hide();return;}
        if (!capriReviewBubbleActive && !CanShowPassiveCapriAnswer())
        {
            capriAnswerBox.Hide();
            return;
        }
        capriAnswerBox.Follow(HoverVisualBounds(),
            Screen.FromControl(this).WorkingArea,
            ActiveCapriOverlayReservation());
        FollowCapriVoiceConfirmation();
    }

    private void ShowCapriReviewBubble(string message)
    {
        if (exclusiveFace || closing || IsDisposed || !Visible || packId != "capri-desktop" ||
            chatPanel == null) return;
        capriReviewBubbleActive = true;
        if (capriAnswerBox == null || capriAnswerBox.IsDisposed)
        {
            capriAnswerBox = new CapriAnswerBox(dockPrefs.Theme,
                chatPanel.Preferences.AnswerHideSeconds, OpenAllChatPanel,
                chatPanel.Preferences);
            // Bubble-only show/timeout/Hide must NEVER demote Capri
            // behind its dock while owner Always On Top is enabled.
            capriAnswerBox.VisibleChanged += (_, _) =>
                EnsureTopmost(force: true);
        }
        // Non-final review remains visible until the voice phase changes;
        // no answer history is updated and the final answer is untouched.
        if (message == "Sedang Mendengar..." && gestureMicListening)
            capriAnswerBox.ApplyGestureListening(
                chatPanel.Preferences.AnswerHideSeconds);
        else
            capriAnswerBox.ApplyVoiceReview(message,
                chatPanel.Preferences.AnswerHideSeconds);
        capriAnswerBox.ShowAnswerNear(HoverVisualBounds(),
            Screen.FromControl(this).WorkingArea, this,
            ActiveCapriOverlayReservation());
        EnsureTopmost(force: true);
        FollowCapriVoiceConfirmation();
    }

    private void RefreshGestureMicListeningBubble()
    {
        if (!gestureMicListening || voicePhase != "recording" ||
            closing || !Visible || chatPanel?.Visible == true)
            return;
        // The existing Capri three-button Mic toolbar already displays
        // the authoritative elapsed recording timer. Keep the bubble
        // text-only, with no redundant clock or per-second refresh.
        if (!capriReviewBubbleActive)
            ShowCapriReviewBubble("Sedang Mendengar...");
    }

    private void EndCapriReviewBubble()
    {
        capriComposer?.CloseVoiceCorrection();
        capriComposer?.Hide();
        if (!capriReviewBubbleActive) return;
        capriReviewBubbleActive = false;
        capriAnswerBox?.Hide();
        capriAnswerBox?.FinishVoiceReview();
    }

    private void TickCapriHover()
    {
        if (pendingCapriMemoryAt >= 0 && pendingStudioRequest is { } waiting &&
            waiting.StartsWith("caprimem-", StringComparison.Ordinal) &&
            Environment.TickCount64 - pendingCapriMemoryAt > CapriMemoryReplyTimeoutMs)
        {
            pendingStudioRequest = null;
            pendingCapriMemoryAt = -1;
            // A timed-out confirmation may already have been processed by the
            // owner; do not retry it. Ask user to reload authoritative list.
            using var timeout = JsonDocument.Parse(
                "{\"character\":\"capri\",\"ok\":false," +
                "\"message\":\"Respons Capri Memory tidak diterima. " +
                "Muat daftar untuk memeriksa status sebelum mencoba lagi.\"," +
                "\"profile\":null}");
            settingsPanel?.ApplyCapriMemoryResult(
                waiting, timeout.RootElement);
            ShowSurfaceHint(
                "Capri Memory: balasan Python tidak diterima; " +
                "periksa terminal dan muat ulang daftar.");
        }
        if (pendingGroqRequestId != null &&
            Environment.TickCount64 - pendingGroqRequestedAt > 10000)
        {
            // An ON ack may have been lost although the owner enabled Groq.
            // Block chat until a verified OFF ack; never assume local-only.
            if (pendingGroqAction == "on")
            {
                string ident = "groq-" + Guid.NewGuid().ToString("N");
                pendingGroqRequestId = ident;
                pendingGroqAction = "off";
                pendingGroqRequestedAt = Environment.TickCount64;
                chatPanel?.ApplyGroqStatus(false);
                WriteGuiPacket(JsonSerializer.Serialize(new {
                    version = 1, type = "groq.control", request_id = ident,
                    payload = new { action = "off", character = "capri",
                                    confirmed = false }
                }), 512);
                ShowSurfaceHint("Groq ON belum terkonfirmasi; meminta OFF. " +
                                "Chat tetap terkunci sampai ACK diterima.");
            }
            else
            {
                pendingGroqRequestedAt = Environment.TickCount64;
                ShowSurfaceHint("Status Groq belum terkonfirmasi. " +
                                "Tutup dan jalankan ulang Capri jika tetap terkunci.");
            }
        }
        if (pendingPlannerRequestId != null &&
            Environment.TickCount64 - pendingPlannerRequestedAt > 36000)
        {
            pendingPlannerRequestId = null;
            pendingPlannerIntent = null;
            chatPanel?.CompletePlannerRequest();
            ShowSurfaceHint("Planner kedaluwarsa. Tidak ada tool dijalankan.");
        }
        RefreshGestureMicListeningBubble();
        FollowCapriVoiceConfirmation();
        if (pendingMicRequestId != null &&
            Environment.TickCount64 - pendingMicRequestedAt >
                CapriMicControlPolicy.PendingTimeoutMilliseconds)
        {
            pendingMicRequestId = null;
            if (voicePhase != "recording")
            {
                guiMicCaptureActive = false;
                if (!guiMicQuestionAccepted) guiMicBubblePending = false;
            }
            // An unknown command result must never be retried automatically.
            // The next click always consults authoritative voice.phase.
            ShowSurfaceHint("Status Mic belum terkonfirmasi; gunakan F9 bila perlu.");
        }
        if (guiMicIdleAt >= 0 && voicePhase == "idle" &&
            !guiMicQuestionAccepted &&
            Environment.TickCount64 - guiMicIdleAt > 1800)
        {
            guiMicIdleAt = -1;
            guiMicBubblePending = false;
        }
        if (closing || IsDisposed || !IsHandleCreated) return;
        if(exclusiveFace)
        {
            capriHoverBar?.Hide(); capriComposer?.Hide(); capriAnswerBox?.Hide();
            FollowCapriVoiceConfirmation(); return;
        }
        // Update answer position AFTER visibility changes below, not before.
        // The composer and hover bar alternate; a hidden bar must never
        // reserve phantom space and keep the bubble too high.
        if (capriComposer is { Visible: true })
        {
            if (capriHoverBar?.Visible == true) capriHoverBar.Hide();
            if (CanKeepCapriQuickInput())
            {
                capriComposer.Follow(HoverVisualBounds(),
                    Screen.FromControl(this).WorkingArea,
                    VisibleCapriDockObstacle());
                FollowCapriAnswerBubble();
                return;
            }
            // Hide, never clear: a draft belongs to the Quick Input itself.
            capriComposer.Hide();
        }
        bool activelyRecording = CapriMicTimerPolicy.IsRecording(voicePhase);
        bool eligible = packId == "capri-desktop" && Visible && !DockToolsOwnsSurface &&
            (CapriHoverVisibilityPolicy.CanShowDuringMotion(
                dragging, capriGravity.Falling) ||
             (activelyRecording && !dragging)) &&
            Opacity > 0.1 && !transit.Active &&
            !dockExit.Active && sceneTeleportStartedAt < 0 &&
            radialMenu?.Visible != true && categoryMenu?.Visible != true &&
            cascadeMenu?.Visible != true && emoteMenu?.Visible != true &&
            settingsPanel?.Visible != true &&
            chatPanel?.Visible != true;
        if (!eligible)
        {
            if (capriHoverBar?.Visible == true) capriHoverBar.Hide();
            FollowCapriAnswerBubble();
            return;
        }
        var pointer = Control.MousePosition;
        bool onAvatar = Bounds.Contains(pointer);
        bool onBar = capriHoverBar is { Visible: true } &&
            capriHoverBar.Bounds.Contains(pointer);
        long now = Environment.TickCount64;
        // A started recording should keep the timer visible even when the
        // pointer leaves Capri. Settings / full Chat / radial menu still win.
        if (onAvatar || onBar || activelyRecording)
        {
            capriHoverLastAt = now;
            if (capriHoverBar == null || capriHoverBar.IsDisposed)
            {
                capriHoverBar = new CapriHoverBar(
                    OpenChatPanel, OpenAllChatPanel, ToggleCapriMicrophone,
                    dockPrefs.Theme);
                // Hidden hover windows must not be needed to keep Capri in
                // front. Repair immediately on both Show and Hide.
                capriHoverBar.VisibleChanged += (_, _) =>
                    EnsureTopmost(force: true);
            }
            capriHoverBar.SetVoicePhase(voicePhase, phaseStartedAt);
            capriHoverBar.Follow(HoverVisualBounds(),
                Screen.FromControl(this).WorkingArea, VisibleCapriDockObstacle());
            if (!capriHoverBar.Visible)
            {
                // Do not use dock as toolbar owner: showing a dock-owned
                // topmost form temporarily re-raises dock above Capri.
                capriHoverBar.Show(this);
                EnsureTopmost(force: true);
            }
        }
        else if (capriHoverBar?.Visible == true &&
            now - capriHoverLastAt >= (chatPanel?.Preferences.HoverHideSeconds ?? 2) * 1000L)
            capriHoverBar.Hide();

        // A completed answer never reappears on avatar hover after its
        // fixed lifetime. Only an incoming new reply can show a bubble.
        // After the toolbar appears/disappears, lift or lower the bubble
        // using only visible overlay bounds. Keeps the original speech tail
        // aligned to the same visible Capri sprite silhouette.
        FollowCapriAnswerBubble();
    }

    private void OpenAllChatPanel()
    {
        if (chatPanel == null || chatPanel.IsDisposed) return;
        capriAnswerBox?.Hide();
        capriComposer?.Hide(); // Keep draft but never layer it over All Chat.
        capriHoverBar?.Hide();
        chatPanel.ShowAllNear(this, owner: dock);
    }

    private void ToggleCapriMicrophone()
    {
        if (managedPack == null)
        {
            // A standalone WinForms preview has no authoritative Python
            // VoiceEngine or voice.ready; never imply F9 in this console
            // can start the recorder or try a second microphone device.
            ShowSurfaceHint("Mode preview tidak memiliki Mic. Jalankan: " +
                CapriPreviewIdentityPolicy.VoiceLaunchCommand);
            return;
        }
        // Ignore a double click even when the first phase acknowledgment
        // arrives extremely quickly. No automatic retries or second recorder.
        if (CapriMicControlPolicy.IsRapidRepeat(
                Environment.TickCount64, pendingMicRequestedAt))
            return;
        // No synthetic F9 and no second microphone stream: this only sends
        // a bounded command to the owner Python process over its inherited
        // private stdio pipe. No recorder starts until voice.phase confirms.
        if (!CapriMicControlPolicy.CanRequest(
                voiceReady, packId == "capri-desktop" &&
                    characterName == "Capri",
                pendingCharacterSwitch != null,
                pendingStudioRequest != null,
                pendingMicRequestId != null, voicePhase))
        {
            ShowSurfaceHint(!voiceReady
                ? "Mic belum siap. Gunakan F9 di terminal setelah voice siap."
                : "Mic sedang sibuk; selesaikan proses atau gunakan ESC.");
            return;
        }
        var ident = "mic-" + Guid.NewGuid().ToString("N");
        string packet = JsonSerializer.Serialize(new {
            version = 1, type = "voice.control", request_id = ident,
            payload = new { action = "toggle", character = "capri" },
        });
        if (!WriteGuiPacket(packet, 512))
        {
            ShowSurfaceHint("Voice bridge tidak terhubung. Gunakan F9 di terminal.");
            return;
        }
        pendingMicRequestId = ident;
        pendingMicRequestedAt = Environment.TickCount64;
        if (voicePhase == "idle")
        {
            guiMicCaptureActive = true;
            guiMicBubblePending = true;
            guiMicQuestionAccepted = false;
            guiMicIdleAt = -1;
            capriAnswerBox?.Hide();
        }
    }

    private void OnCapriAnswerChanged(string answer, bool final, bool error)
    {
        if (capriReviewBubbleActive) return;
        if (closing || IsDisposed || packId != "capri-desktop" ||
            chatPanel == null) return;
        // Avoid reviving an old response or showing a placeholder during
        // microphone capture. The real accepted reply appears in the bubble.
        if (!CapriMicReplyPolicy.ShouldShowBubbleText(
                guiMicBubblePending, guiMicQuestionAccepted, answer))
            return;
        // Show a bounded, passive face reaction only when this answer has
        // *completed*; partial streaming updates must not spam reactions.
        // Existing voice/gesture/physics and user click animations win.
        bool firstFinal = final && (!capriLastAnswerFinal ||
            capriLastAnswer != answer || capriLastAnswerError != error);
        capriLastAnswer = answer;
        capriLastAnswerFinal = final;
        capriLastAnswerError = error;
        // A passive chat update may not steal a live Head Pat warning/cooldown.
        if(patHintUntil>Environment.TickCount64){capriAnswerBox?.Hide();return;}
        // Do not animate hidden/suppressed overlays during a modal or full Chat.
        if (firstFinal && Visible && CanShowPassiveCapriAnswer())
            TriggerVisual(error ? "chat.reply.error" : "chat.reply.final");
        if (!Visible) return;
        if (!CanShowPassiveCapriAnswer())
        {
            capriAnswerBox?.Hide();
            return;
        }
        // The full history window remains authoritative for tool previews,
        // manual All Chat and other interactive flows. Never cover it with
        // an unrelated passive answer overlay.
        if (chatPanel.Visible)
        {
            capriAnswerBox?.Hide();
            return;
        }
        if (capriAnswerBox == null || capriAnswerBox.IsDisposed)
        {
            capriAnswerBox = new CapriAnswerBox(dockPrefs.Theme,
                chatPanel.Preferences.AnswerHideSeconds, OpenAllChatPanel,
                chatPanel.Preferences);
            // Bubble-only show/timeout/Hide must NEVER demote Capri
            // behind its dock while owner Always On Top is enabled.
            capriAnswerBox.VisibleChanged += (_, _) =>
                EnsureTopmost(force: true);
        }
        capriAnswerBox.ApplyAnswer(answer, final, error,
            chatPanel.Preferences.AnswerHideSeconds);
        var visual = HoverVisualBounds();
        var screen = Screen.FromControl(this).WorkingArea;
        capriAnswerBox.ShowAnswerNear(visual, screen, this,
            ActiveCapriOverlayReservation());
        EnsureTopmost(force: true);
    }

    private bool SubmitCapriQuick(string message) => SubmitCapriQuick(message,false);

    private bool SubmitCapriQuick(string message,bool suppressPassivePreview)
    {
        if (chatPanel == null || chatPanel.IsDisposed) return false;
        // Ordinary text keeps the large history window hidden; special
        // slash/catalog and calendar workflows retain their validated full
        // panel, path editor and permission/confirmation dialogs.
        if (message.StartsWith("/", StringComparison.Ordinal) ||
            CalendarRequest.FromText(message,
                DateOnly.FromDateTime(DateTime.Today)) != null)
            chatPanel.ShowChatNear(this, owner: dock);
        bool accepted = suppressPassivePreview
            ? chatPanel.TrySubmitDockQuick(message) : chatPanel.TrySubmitQuick(message);
        if (accepted) TriggerVisual("chat.opened");
        return accepted;
    }

    private void OpenCapriSlash()
    {
        if (chatPanel == null || chatPanel.IsDisposed) return;
        chatPanel.ShowChatNear(this, owner: dock);
        chatPanel.OpenToolPaletteFromRadial();
        capriComposer?.Hide();
    }

    private void OpenCapriQuickInput()
    {
        if (chatPanel == null || chatPanel.IsDisposed) return;
        // If full Chat already owns the input, bring it forward instead of
        // silently ignoring the short right-click or creating a second input.
        if (chatPanel.Visible)
        {
            // Short right-click while the answer-only viewer is open
            // explicitly returns to the active Chat/input presentation.
            chatPanel.ShowChatNear(this, owner: dock);
            return;
        }
        // One active input owner: do not open Quick Input over Settings,
        // a radial category, teleport or a hidden avatar.
        if (!CanKeepCapriQuickInput()) return;
        if (capriComposer == null || capriComposer.IsDisposed)
        {
            capriComposer = new CapriQuickComposer(
                SubmitCapriQuick, OpenCapriSlash, dockPrefs.Theme,
                chatPanel.Preferences.ComposerHideSeconds,FindProjectRoot());
            capriComposer.RestoreDraft(capriComposerDraft);
            capriComposerDraft = null;
        }
        if (capriComposer.Visible)
        {
            capriComposer.Hide();
            return;
        }
        capriHoverBar?.Hide();
        capriComposer.UpdateTimeout(chatPanel.Preferences.ComposerHideSeconds);
        capriComposer.ShowNear(HoverVisualBounds(),
            Screen.FromControl(this).WorkingArea, this,
            VisibleCapriDockObstacle());
        if(capriComposer.Visible)PlayCapriSfx("chat-open");
        EnsureTopmost(force: true);
    }

    private void OpenChatPanel()
    {
        if (chatPanel == null || chatPanel.IsDisposed)
            return;
        capriAnswerBox?.Hide();
        capriComposer?.Hide();
        capriHoverBar?.Hide();
        if (chatPanel.ToggleNear(this, owner: dock))
        {
            PlayCapriSfx("chat-open");
            TriggerVisual("chat.opened");
        }
    }

    private void OpenDockChat()
    {
        if (dock != null && chatPanel != null && !chatPanel.IsDisposed)
        {
            capriComposer?.Hide();
            capriHoverBar?.Hide();
            capriAnswerBox?.Hide();
            if (chatPanel.ToggleNear(dock, owner: dock, above: true))
            {
                PlayCapriSfx("chat-open");
                TriggerVisual("chat.opened");
            }
        }
    }

    private void RefreshDock()
    {
        var expression = behavior.Snapshot(Environment.TickCount64,
            behaviorPreferences, motionMode).Expression;
        dock?.UpdateStatus(packId == "default" ? "Satou" : packId == "capri-desktop" ? (exclusiveFace ? "Capri Face" : "Capri Desktop") :
                packId == "capri-core" ? "CapriCore" : packId,
            voicePhase, Visible, expression);
    }

    private void ApplyDockPreferences(DockPreferences value)
    {
        if (!value.Valid) return;
        if (dockPrefs.OnlyOpacityDiffers(value))
        {
            dockPrefs = dock?.Apply(value) ?? value;
            DockPreferences.Save(FindProjectRoot(), dockPrefs);
            return;
        }
        CancelDockHide();
        // Keep the avatar visually attached when only the dock's layout,
        // scale or orientation changes. A freely dragged avatar is untouched.
        var before = HomeLocation();
        bool wasDocked = !sceneOnDock && dock != null && Visible &&
            Math.Abs(Left - before.X) <= 10 && Math.Abs(Top - before.Y) <= 10;
        string previousHoverTheme = dockPrefs.Theme;
        dockPrefs = dock?.Apply(value) ?? value;
        if (previousHoverTheme != dockPrefs.Theme)
        {
            // Both Night City surfaces use the same current dock palette.
            capriHoverBar?.Dispose();
            capriHoverBar = null;
            if (capriComposer is { IsDisposed: false })
                capriComposerDraft = capriComposer.DraftText;
            capriComposer?.Dispose();
            capriComposer = null;
            capriAnswerBox?.Dispose();
            capriAnswerBox = null;
            capriVoiceConfirmation?.Dispose();
            capriVoiceConfirmation = null;
            capriGuidedChoices?.Dispose();
            capriGuidedChoices = null;
            chatPanel?.ApplyCapriNightCityTheme(dockPrefs.Theme);
        }
        if (wasDocked) Location = HomeLocation();
        else if (sceneOnDock) FollowDockSeat();
        RefreshDock();
        DockPreferences.Save(FindProjectRoot(), dockPrefs);
    }

    private void ApplyRadialPreferences(RadialMenuPreferences preferences)
    {
        if (!preferences.Valid) return;
        radialPreferences = preferences;
        // Local-only UI configuration, not an AI/voice/tool permission.
        RadialMenuPreferences.Save(FindProjectRoot(), preferences);
        // The next radial invocation picks up the new independent alpha.
    }

    private void ApplyBehaviorPreferences(BehaviorPreferences preferences)
    {
        if (!preferences.Valid) return;
        if (!preferences.CapriDropRestEnabled ||
            preferences.CapriDropRestDelay != behaviorPreferences.CapriDropRestDelay ||
            preferences.CapriDropRestMode != behaviorPreferences.CapriDropRestMode)
            CancelHoldRest();
        bool familyChanged =
            behaviorPreferences.CapriDesktopPose != preferences.CapriDesktopPose;
        bool transitConfigurationChanged =
            behaviorPreferences.TransitCapriStyle != preferences.TransitCapriStyle ||
            behaviorPreferences.TransitOtherStyle != preferences.TransitOtherStyle ||
            behaviorPreferences.TransitScope != preferences.TransitScope ||
            behaviorPreferences.TransitSpeed != preferences.TransitSpeed ||
            behaviorPreferences.TransitIntensity != preferences.TransitIntensity ||
            behaviorPreferences.TransitPrimaryColor != preferences.TransitPrimaryColor ||
            behaviorPreferences.TransitSecondaryColor != preferences.TransitSecondaryColor ||
            behaviorPreferences.TransitLinePattern != preferences.TransitLinePattern ||
            behaviorPreferences.TransitLineCount != preferences.TransitLineCount ||
            behaviorPreferences.TransitLineWidth != preferences.TransitLineWidth ||
            behaviorPreferences.TransitJitter != preferences.TransitJitter ||
            behaviorPreferences.TransitGlitchStrength != preferences.TransitGlitchStrength ||
            behaviorPreferences.TransitShowBurst != preferences.TransitShowBurst ||
            behaviorPreferences.TransitCustomDurationMs != preferences.TransitCustomDurationMs;
        bool walkingConfigChanged =
            behaviorPreferences.WalkEnabled != preferences.WalkEnabled ||
            behaviorPreferences.WalkSpeedPx != preferences.WalkSpeedPx ||
            behaviorPreferences.WalkDistancePx != preferences.WalkDistancePx ||
            behaviorPreferences.WalkNativeFacing != preferences.WalkNativeFacing;
        if (walkingConfigChanged) StopWalk();
        if (behaviorPreferences.SceneRandomEvents !=
                preferences.SceneRandomEvents ||
            behaviorPreferences.SceneIntervalSeconds !=
                preferences.SceneIntervalSeconds)
            nextSceneAt = long.MaxValue;
        if (behaviorPreferences.SceneRandomEvents != preferences.SceneRandomEvents ||
            behaviorPreferences.SceneIdleGlitchEnabled != preferences.SceneIdleGlitchEnabled ||
            behaviorPreferences.SceneIdleGlitchSeconds != preferences.SceneIdleGlitchSeconds)
            nextIdleGlitchAt = long.MaxValue;
        if (behaviorPreferences.CapriMicroGlitchEnabled != preferences.CapriMicroGlitchEnabled ||
            behaviorPreferences.CapriMicroGlitchSeconds != preferences.CapriMicroGlitchSeconds ||
            behaviorPreferences.CapriMicroGlitchChance != preferences.CapriMicroGlitchChance ||
            behaviorPreferences.CapriIdleGlitchChance != preferences.CapriIdleGlitchChance ||
            behaviorPreferences.CapriFloatingGlitchChance != preferences.CapriFloatingGlitchChance ||
            behaviorPreferences.CapriPerchGlitchChance != preferences.CapriPerchGlitchChance ||
            behaviorPreferences.CapriPerchBlinkGlitchChance != preferences.CapriPerchBlinkGlitchChance ||
            behaviorPreferences.CapriLaydownGlitchChance != preferences.CapriLaydownGlitchChance ||
            behaviorPreferences.CapriLaydownBlinkGlitchChance != preferences.CapriLaydownBlinkGlitchChance)
            nextMicroGlitchAt = long.MaxValue;
        if (behaviorPreferences.SceneRandomEvents != preferences.SceneRandomEvents ||
            behaviorPreferences.SceneRandomMovement != preferences.SceneRandomMovement ||
            behaviorPreferences.SceneMoveIntervalSeconds != preferences.SceneMoveIntervalSeconds)
            nextRandomMoveAt = long.MaxValue;
        if (behaviorPreferences.SceneRandomEvents != preferences.SceneRandomEvents ||
            behaviorPreferences.SceneRandomTurn != preferences.SceneRandomTurn ||
            behaviorPreferences.SceneTurnIntervalSeconds != preferences.SceneTurnIntervalSeconds)
            nextRandomTurnAt = long.MaxValue;
        if (behaviorPreferences.SceneRandomEvents && !preferences.SceneRandomEvents &&
            scenePoseAmbient)
            StopScene(true);
        if (randomStepActive &&
            (!preferences.SceneRandomEvents || !preferences.SceneRandomMovement))
            StopWalk();
        var previousBehavior = behaviorPreferences;
        behaviorPreferences = preferences;
        if (sceneSeated && scenePose == "perch" &&
            (previousBehavior.CapriPerchFacingMode != preferences.CapriPerchFacingMode ||
             previousBehavior.CapriPerchWindowEdgeMode != preferences.CapriPerchWindowEdgeMode ||
             previousBehavior.CapriPerchTaskbarFacingMode != preferences.CapriPerchTaskbarFacingMode ||
             previousBehavior.CapriPerchDockFacingMode != preferences.CapriPerchDockFacingMode))
        {
            if (sceneWindow != IntPtr.Zero &&
                CompanionWindowSurfaces.TryBounds(sceneWindow, out var currentSeatWindow))
                lastFacingDirection = CapriPerchFacingPolicy.ResolveForWindowSeat(
                    preferences.CapriPerchWindowEdgeMode,
                    preferences.CapriPerchFacingMode, lastFacingDirection,
                    currentSeatWindow, Left + Width / 2);
            else if (sceneOnDock || sceneOnTaskbar)
                UpdateScreenSurfaceFacing();
            else
                lastFacingDirection = CapriPerchFacingPolicy.Resolve(
                    preferences.CapriPerchFacingMode, lastFacingDirection);
        }
        if (preferences.CalibrationDiffers(previousBehavior) &&
            packId == "capri-desktop" && desktopAnimations != null)
            ApplyPoseCalibration(previousBehavior);
        if (transit.Active && !preferences.AnimateDockExit &&
            packId == "capri-desktop" &&
            transit.Current is (DockTransitSequence.Stage.DismissOut or
                DockTransitSequence.Stage.RecallOut))
            CompleteDockTransit();
        if (transit.Active && transitConfigurationChanged)
            CancelDockHide();
        if (!preferences.EnableReactions) behavior.ClearReaction();
        if (!preferences.EnableReactions || !preferences.OnSummoned)
            introStartedAt = -1;
        BehaviorPreferences.Save(FindProjectRoot(), preferences);
        if (familyChanged)
        {
            behavior.ClearReaction();
            reactionStartedAt = introStartedAt = -1;
            desktopAnimationEpoch = Environment.TickCount64;
            SetHeight(avatarHeight); // apply same-size pose change without a bounce in screen placement
            if (CapriPhysicsActive && scenePose == "idle")
                capriGravity.BeginFall(Environment.TickCount64);
            else capriGravity.Suspend();
        }
        UpdateAnimationCadence();
        RefreshDock();
        Invalidate();
    }

    private string SurfacePose => scenePose == "laydown" ||
        sceneResumePose == "laydown" ? "laydown" : "perch";

    private int PoseHeight(string pose) =>
        behaviorPreferences.PoseHeight(pose, avatarHeight);

    private Point PoseOffset(string pose, bool taskbar) =>
        behaviorPreferences.SurfaceOffset(pose, taskbar);

    private int ClipDisplayHeight(string clip, string pose)
    {
        if (clip.StartsWith("laydown", StringComparison.Ordinal)) return PoseHeight("laydown");
        if (clip.StartsWith("perch", StringComparison.Ordinal)) return PoseHeight("perch");
        if (clip == "sleep") return PoseHeight("sleep");
        if (clip == "wake") return avatarHeight;
        return avatarHeight;
    }

    private void ApplyPoseCalibration(BehaviorPreferences previous)
    {
        if (dragging) return;
        CancelSceneTeleport();
        StopWalk();
        var oldSize = Size;
        Point old = Location;
        var surfacePose = SurfacePose;
        var oldOffset = previous.SurfaceOffset(surfacePose, sceneOnTaskbar);
        var newOffset = PoseOffset(surfacePose, sceneOnTaskbar);
        Size = ComputeSize();
        Location = new Point(old.X + (oldSize.Width - Width) / 2,
            old.Y + oldSize.Height - Height);
        if (sceneSeated && (sceneWindow != IntPtr.Zero || sceneOnTaskbar))
        {
            var screen = Screen.FromControl(this);
            int height = PoseHeight(surfacePose);
            Point near = new(Location.X + newOffset.X - oldOffset.X, Location.Y);
            Point adjusted;
            bool found = sceneOnTaskbar
                ? CompanionWindowSurfaces.TryTaskbar(screen, Size, height,
                    out adjusted, near, surfacePose == "laydown", newOffset)
                : CapriPhysicsActive && sceneWindow != IntPtr.Zero
                    ? CompanionWindowSurfaces.TryFollowPerchAnchor(
                        sceneWindow, Screen.FromHandle(sceneWindow), Size, height,
                        windowSeatLocalX, behaviorPreferences.CapriPerchWindowEdgeMode,
                        windowSeatIsFolder
                            ? new Point(behaviorPreferences.CapriPerchFolderX,
                                behaviorPreferences.CapriPerchFolderY)
                            : newOffset, out adjusted)
                    : CompanionWindowSurfaces.TryFollow(sceneWindow, screen, Size,
                        height, out adjusted, near, newOffset);
            if (found)
            {
                Location = adjusted;
                if (!sceneOnTaskbar && CompanionWindowSurfaces.TryBounds(sceneWindow, out var ledge))
                {
                    if ((surfacePose != "perch" || behaviorPreferences.CapriPerchWindowEdgeMode == 0) &&
                        behaviorPreferences.WindowInset(surfacePose) != previous.WindowInset(surfacePose))
                    {
                        int left = Math.Max(ledge.Left, screen.Bounds.Left), right = Math.Min(ledge.Right, screen.Bounds.Right);
                        if (right > left)
                        {
                            int min = CompanionScenePolicy.LedgeCenter(left, right, behaviorPreferences.WindowInset(surfacePose), 0);
                            int max = CompanionScenePolicy.LedgeCenter(left, right, behaviorPreferences.WindowInset(surfacePose), 1);
                            Location = new Point(Math.Clamp(Location.X + Width / 2, min, max) - Width / 2, Location.Y);
                        }
                    }
                    if (surfacePose != "perch" &&
                        (behaviorPreferences.WindowFacing(surfacePose) != previous.WindowFacing(surfacePose) ||
                         (behaviorPreferences.WindowInset(surfacePose) != previous.WindowInset(surfacePose) &&
                          behaviorPreferences.WindowFacing(surfacePose) is 1 or 2)))
                        lastFacingDirection = CompanionScenePolicy.RestFacing(behaviorPreferences.WindowFacing(surfacePose),
                            Location.X + Width / 2, ledge, lastFacingDirection, sceneRandom.NextDouble());
                    RememberWindowAnchor();
                    if (surfacePose == "perch")
                        lastFacingDirection = CapriPerchFacingPolicy.ResolveForWindowSeat(
                            behaviorPreferences.CapriPerchWindowEdgeMode,
                            behaviorPreferences.CapriPerchFacingMode,
                            lastFacingDirection, ledge, Left + Width / 2);
                }
            }
            else Location = new Point(Location.X + newOffset.X - oldOffset.X,
                Location.Y + newOffset.Y - oldOffset.Y);
        }
        if (scenePoseUntil >= 0)
        {
            long lifetime = CompanionScenePolicy.PoseDurationMs(scenePose,
                behaviorPreferences.SceneSleepSeconds,
                behaviorPreferences.ScenePerchSeconds,
                behaviorPreferences.SceneLaydownSeconds);
            if (lifetime > 0) scenePoseUntil = Environment.TickCount64 + lifetime;
        }
        if (sceneOnDock) FollowDockSeat();
        else if (sceneOnTaskbar) UpdateScreenSurfaceFacing();
        Invalidate();
    }

    private void TriggerVisual(string eventName)
    {
        // Static mode deliberately has no animation timer. Do not leave a
        // transient expression visually stuck until an unrelated repaint.
        if (exclusiveFace || !companionEnabled || motionMode == "static") return;
        long now = Environment.TickCount64;
        if (!behavior.TryReact(eventName, now, behaviorPreferences)) return;
        reactionStartedAt = now;
        if(eventName=="avatar.clicked")PlayCapriSfx("avatar-click");
        if (eventName != "avatar.summoned") introStartedAt = -1;
        RefreshDock();
        UpdateAnimationCadence();
        Invalidate();
    }

    private Point HomeLocation()
    {
        if (dock == null) return Location;
        return DockSpawn.Resolve(dock.Bounds, Size,
            Screen.FromControl(dock).WorkingArea, dockPrefs.SpawnSide,
            dockPrefs.Orientation).Position;
    }

    private Point AvatarTransitAnchor() => new(
        Left + Width / 2, Top + Height - Math.Max(24, avatarHeight / 2));

    private Point SummonTransitAnchor() =>
        dock?.SummonPoint() ?? new Point(Left + Width / 2,
            Top + Height);

    private void CloseTransitOverlay()
    {
        if (transitOverlay == null) return;
        var old = transitOverlay;
        transitOverlay = null;
        old.Hide();
        old.Dispose();
    }

    private void StartTransitOverlay(string style, bool towardsDock)
    {
        CloseTransitOverlay();
        if (style is not ("electric" or "glitch" or "electric-glitch" or
            "capri-glitch" or "capri-ribbons") || dock == null) return;
        Point start = towardsDock ? AvatarTransitAnchor() : SummonTransitAnchor();
        Point end = towardsDock ? SummonTransitAnchor() : AvatarTransitAnchor();
        try
        {
            var virtualBounds = SystemInformation.VirtualScreen;
            if (DockTransitPolicy.BoundsFor(start, end, virtualBounds,
                    DockTransitPolicy.OverlayPadding(style)).IsEmpty)
                return;
            transitOverlay = new DockTransitOverlay(start, end, virtualBounds,
                packId, style, behaviorPreferences,
                dock.TopMost || TopMost);
            // Prepaint native premultiplied-alpha surface BEFORE Show().
            // Never display a window with an uninitialized layered buffer.
            if (!transitOverlay.SetProgress(0f))
            {
                CloseTransitOverlay();
                return;
            }
            transitOverlay.Show(); // WS_EX_NOACTIVATE, click-through, ARGB
        }
        catch (Exception ex) when (ex is ArgumentException or
            System.ComponentModel.Win32Exception or OutOfMemoryException
            or InvalidOperationException)
        {
            CloseTransitOverlay(); // FX must never stop voice/dock controls
        }
    }

    private void UpdateTransitVisual(long now)
    {
        if (!transit.Active) return;
        float progress = transit.Progress(now);
        float eased = progress * progress * (3f - 2f * progress);
        bool nativeIn = transit.Current is
            (DockTransitSequence.Stage.SummonIn or DockTransitSequence.Stage.RecallIn) &&
            dockSurfaceArriveClip.Length > 0;
        bool nativeOut = transit.Current is
            (DockTransitSequence.Stage.DismissOut or DockTransitSequence.Stage.RecallOut) &&
            dockSurfaceLeaveClip.Length > 0;
        if (nativeIn || nativeOut)
            Opacity = 1.0; // Native surface art owns its visual transition.
        else if (transit.Current is DockTransitSequence.Stage.SummonIn or
            DockTransitSequence.Stage.RecallIn)
            Opacity = Math.Clamp(0.02 + 0.98 * eased, 0.02, 1.0);
        else if (dockExit.Active && dockExit.Sample(now).Sprite is not null)
            Opacity = 1.0; // Classic leave animation uses its own body frames.
        else
            Opacity = Math.Clamp(1.0 - eased, 0.02, 1.0);
        // Native composition failure disables only the optional visual FX.
        // The recall state, avatar timing and voice continue unmodified.
        if (transitOverlay is { } overlay && !overlay.SetProgress(progress))
            CloseTransitOverlay();
    }

    private void PrepareSummonVisual()
    {
        // Install the summon event BEFORE Show/relocation so there is no
        // idle frame painted at the previous or new position.
        if (packId == AvatarPackStore.CorePackId &&
            capriVisualAssets?.HasIntro == true &&
            behaviorPreferences.EnableReactions &&
            behaviorPreferences.OnSummoned &&
            motionMode != "static")
            introStartedAt = Environment.TickCount64;
        TriggerVisual("avatar.summoned");
    }

    private void BeginDockEntrance(string action)
    {
        var style = DockTransitPolicy.Style(behaviorPreferences, packId, action);
        if (style == "off" || motionMode == "static" || voicePhase != "idle" ||
            dock == null)
        {
            Opacity = 1.0;
            PlayCapriSfx("avatar-appear");
            UpdateAnimationCadence();
            Invalidate();
            return;
        }
        var now = Environment.TickCount64;
        var stage = action == "recall"
            ? DockTransitSequence.Stage.RecallIn
            : DockTransitSequence.Stage.SummonIn;
        dockSurfaceArriveClip = sceneSeated && scenePose is ("perch" or "laydown") &&
            desktopAnimations != null
            ? CapriSurfaceTeleportPolicy.Arrive(scenePose, desktopAnimations.HasClip)
            : "";
        dockSurfaceArriveFacing = lastFacingDirection;
        int duration = DockTransitPolicy.DurationForStyle(
            style, behaviorPreferences.TransitSpeed, motionMode,
            behaviorPreferences.TransitCustomDurationMs);
        if (dockSurfaceArriveClip.Length > 0) duration = Math.Max(duration, 560);
        transit.Start(stage, now, duration);
        StartTransitOverlay(style, towardsDock: false);
        UpdateAnimationCadence();
        UpdateTransitVisual(now);
        Invalidate();
    }

    // The recall destination is established while Capri is hidden, before
    // the entrance overlay begins. Avoid an idle flash followed by a jump to
    // the dock top after the ribbon animation has already finished.
    private bool PlaceRecallLanding()
    {
        if (!CapriPhysicsActive) return false;
        string mode = CapriRecallLandingPolicy.Effective(
            behaviorPreferences.CapriRecallLandingMode, CapriPhysicsActive,
            dock is { Visible: true, IsDisposed: false },
            desktopAnimations?.HasClip("perch") == true,
            sceneRandom.NextDouble());
        if (mode == CapriRecallLandingPolicy.Normal) return false;

        if (mode == CapriRecallLandingPolicy.Dock &&
            dock is { Visible: true, IsDisposed: false } &&
            CapriRecallLandingPolicy.TryDockSeat(dock.Bounds,
                Screen.FromControl(dock).Bounds, Size, PoseHeight("perch"),
                out Point seatedAt, out int localCenter))
        {
            SetScenePose("perch", seated: true, target: seatedAt, onDock: true);
            if (sceneSeated && sceneOnDock && scenePose == "perch")
            {
                // A recall perch is persistent, unlike an ambient event.
                scenePoseUntil = -1;
                dockSeatLocalX = localCenter;
                dockSeatPreviousBounds = dock.Bounds;
                dockSeatLastMovedAt = -1;
                MarkPhysicsSeat(Environment.TickCount64);
                nextSurfaceCheck = Environment.TickCount64 + 180;
                EnsureTopmost(force: true);
                return true;
            }
        }

        // A narrow/hidden dock or missing perch art cannot leave an avatar
        // seated in midair. Floating is the safe explicit-mode fallback.
        if (dock is { Visible: true, IsDisposed: false })
        {
            Point floatAt = CapriRecallLandingPolicy.FloatingAboveDock(
                dock.Bounds, Screen.FromControl(dock).WorkingArea, Size);
            if (floatAt != Point.Empty) Location = floatAt;
        }
        capriGravity.LockFloating();
        EnsureTopmost(force: true);
        return true;
    }

    // The dock recall prepares its destination while invisible. Its
    // entrance owns the audible arrival; do not consume that slot with a
    // seat blip before the avatar has actually materialized.
    private bool sfxPreparingDockLanding;
    private void RecallAvatar()
    {
        if(exclusiveFace) StopLiveFace("recall");
        StopScene();
        CancelDockHide();
        bool wasVisible = Visible;
        // Relocate with opacity zero; initialize the selected destination
        // pose before rendering the next frame.
        Opacity = 0.0;
        PrepareSummonVisual();
        Location = HomeLocation();
        if (!Visible) Show();
        bool chosenLanding;
        sfxPreparingDockLanding=true;
        try { chosenLanding = PlaceRecallLanding(); }
        finally { sfxPreparingDockLanding=false; }
        Opacity = 0.0;
        BeginDockEntrance(wasVisible ? "recall" : "summon");
        if (CapriPhysicsActive && !chosenLanding)
            capriGravity.BeginFall(Environment.TickCount64);
        RefreshDock();
    }

    // Short right click switches Capri presentation mode. Shift preserves
    // the previous quick-hide action; long press stays in CompanionDock.
    private void DockRightRecall()
    {
        if(closing) return;
        mischief.Cancel(Environment.TickCount64,"recall");
        StopMischiefCue();
        if(packId!="capri-desktop" || characterName!="Capri" ||
            (Control.ModifierKeys & Keys.Shift)!=0)
        { QuickRecallHide(); return; }
        if(exclusiveFace) { RequestBodyMode(); return; }
        if(!Visible)
        {
            RecallAvatar();
            ShowSurfaceHint("Capri dipanggil. Klik kanan Recall lagi setelah transisi untuk Floating Face.");
            return;
        }
        var saved=CapriFacePreferences.Load(FindProjectRoot());
        string status=ShowLiveFace(saved.Payload);
        ShowSurfaceHint(status);
    }

    // Original recall-out hide path, also used by non-Capri characters.
    private void QuickRecallHide()
    {
        if (closing) return;
        if(exclusiveFace)
        { PlayCapriSfx("avatar-vanish"); StopLiveFace("dock-hide"); Hide(); StopScene(false); RefreshDock(); return; }
        // Preserve perch artwork until the dock exit completes.
        CancelDockHide();
        if (!Visible)
        {
            Location = HomeLocation();
            RefreshDock();
            return;
        }
        quickRecallHidePending = true;
        BeginDockHide(recall: true);
    }


    // Rectangular right-hold is presentation-only: same guarded action
    // callbacks as the ring, and no action simply from releasing Right.
    private void OpenHoldMenu(Point press)
    {
        if (radialPreferences.HoldMenuLayout == "radial")
        {
            OpenRadialMenu(press);
            return;
        }
        if (closing || IsDisposed) return;
        radialMenu?.Cancel();
        categoryMenu?.Close();
        emoteMenu?.Close();
        // Closing a ToolStripDropDown may re-enter native WinForms handlers.
        // Its Closed event must never dispose the HWND synchronously.
        cascadeMenu?.Close();
        cascadeMenu = null;
        AvatarCascadeMenu? popup = null;
        var menuContext = System.Threading.SynchronizationContext.Current;
        try
        {
            popup = new AvatarCascadeMenu(this, DeviceDpi, radialPreferences,
                BuildRadialCategoryItems);
            cascadeMenu = popup;
            var created = popup;
            popup.Closed += (_, _) => {
                if (ReferenceEquals(cascadeMenu, created))
                    cascadeMenu = null;
                // Mirror the proven Settings mapping dropdown teardown:
                // post cleanup after the current WM_MOUSEUP/ModalMenuFilter.
                void Cleanup()
                {
                    if (!created.IsDisposed) created.Dispose();
                }
                if (menuContext != null)
                    menuContext.Post(_ => Cleanup(), null);
                else if (!IsDisposed && IsHandleCreated)
                    BeginInvoke((Action)Cleanup);
                // If the owner is already destroyed with no UI context,
                // let process teardown release the menu instead of
                // accessing a stale HWND inside WinForms.
            };
            popup.OpenAt(press);
        }
        catch (Exception ex) when (ex is ArgumentException or
            InvalidOperationException or System.ComponentModel.Win32Exception)
        {
            // Never dispose a visible native dropdown on this callback stack.
            if (popup is { IsDisposed: false })
            {
                if (popup.Visible) popup.Close();
                else popup.Dispose();
            }
            if (ReferenceEquals(cascadeMenu, popup))
                cascadeMenu = null;
        }
    }

    // UI-R1: the radial overlay only navigates local UI. It never sends
    // tool requests, interprets user text, or bypasses the Python gate.
    private void OpenRadialMenu(Point press)
    {
        if (closing || IsDisposed) return;
        radialMenu?.Cancel();
        categoryMenu?.Close();
        emoteMenu?.Close();
        AvatarRadialMenu? overlay = null;
        try
        {
            bool overAvatar = Visible && Bounds.Contains(press);
            Point visualCenter = overAvatar
                ? new Point(Left + Width / 2,
                    Top + Height - Math.Min(avatarHeight, Height - 10) / 2 - 7)
                : press;
            int avatarDiameter = overAvatar ? Math.Min(avatarHeight, Width) : 0;
            overlay = new AvatarRadialMenu(press, visualCenter, avatarDiameter,
                DeviceDpi, radialPreferences,
                (category, point) => OpenRadialCategory(category, point));
            if (!overlay.RenderNow())
            {
                overlay.Dispose();
                overlay = null;
                OpenEmoteMenu(press); // safe fallback if layered API unavailable
                return;
            }
            radialMenu = overlay;
            overlay.FormClosed += (_, _) => {
                if (ReferenceEquals(radialMenu, overlay))
                    radialMenu = null;
            };
            overlay.Show();
            PlayCapriSfx("menu-open");
        }
        catch (Exception ex) when (ex is ArgumentException or
            System.ComponentModel.Win32Exception or InvalidOperationException)
        {
            overlay?.Cancel();
            radialMenu = null;
            // Keep right-hold usable on unsupported rendering environments.
            OpenEmoteMenu(press);
        }
    }

    private void OpenRadialCategory(AvatarRadialCategory category, Point point)
    {
        if (closing || IsDisposed) return;
        categoryMenu?.Close();
        emoteMenu?.Close();
        var entries = BuildRadialCategoryItems(category);
        AvatarCategoryMenu? box = null;
        try
        {
            box = new AvatarCategoryMenu(category, point, DeviceDpi, entries,
                radialPreferences);
            categoryMenu = box;
            box.FormClosed += (_, _) => {
                if (ReferenceEquals(categoryMenu, box)) categoryMenu = null;
            };
            box.Show(this);
        }
        catch (Exception ex) when (ex is ArgumentException or
            InvalidOperationException or System.ComponentModel.Win32Exception)
        {
            box?.Dispose();
            categoryMenu = null;
            // Fall back only to the legacy *Pose* menu. Never execute tools.
            if (category == AvatarRadialCategory.Pose) OpenEmoteMenu(point);
        }
    }

    protected override void WndProc(ref Message message)
    {
        const int systemCommand = 0x0112;
        const long closeCommand = 0xF060;
        if (message.Msg == systemCommand &&
            (message.WParam.ToInt64() & 0xFFF0) == closeCommand &&
            Visible && !closing && characterName == "Capri")
        {
            BeginInvoke((Action)RequestCapriExit);
            return;
        }
        base.WndProc(ref message);
    }

    private void RequestCapriExit()
    {
        if (closing || IsDisposed || capriExitPromptOpen || characterName != "Capri") return;

        IWin32Window owner = settingsPanel is { Visible: true, IsDisposed: false }
            ? settingsPanel : Visible || dock is not { Visible: true, IsDisposed: false }
                ? this : dock;
        capriExitPromptOpen = true;
        try
        {
            using var dialog = new CapriExitDialog();
            if (dialog.ShowDialog(owner) != DialogResult.OK ||
                closing || IsDisposed || characterName != "Capri")
                return;

            if (managedPack != null && !WriteGuiPacket(
                    """{"version":1,"type":"capri.exit"}""", 64))
            {
                MessageBox.Show(owner, "Sesi suara tidak dapat dihubungi. Gunakan Ctrl+C di terminal Capri.",
                    "Capri belum ditutup", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            Close();
        }
        finally
        {
            capriExitPromptOpen = false;
        }
    }

    private List<AvatarCategoryItem> BuildRadialCategoryItems(AvatarRadialCategory category)
    {
        var items = new List<AvatarCategoryItem>();
        void Add(string group, string title, string detail, Action execute,
                 Func<bool>? allowed = null, Func<bool>? check = null,
                 bool keepOpen = false)
            => items.Add(new AvatarCategoryItem(group, title, detail,
                execute, allowed, check, keepOpen));
        void Disabled(string group, string title, string detail)
            => items.Add(new AvatarCategoryItem(group, title, detail, null));

        bool CapriClip(string clip) => packId == "capri-desktop" &&
            desktopAnimations?.HasClip(clip) == true;
        bool CapriDesktop() => packId == "capri-desktop" && desktopAnimations != null;
        void Pose(string group, string title, string detail,
                  string command, Func<bool>? allowed = null)
        {
            string aceId=command==CompanionBehavior.CapriPlayfulEvent?"hop":
                command=="idle_blink_glitch"?"glitch":command;
            if(aceEnabled && CapriAvatarCommandPolicy.TryId(aceId,out _))
                Add(group,title,detail,()=>ShowSurfaceHint(ExecuteAvatarCommand(aceId,"radial")),allowed);
            else if (!avatarPoseEventsEnabled && command != "idle")
                Disabled(group, title, detail + " (sementara OFF)");
            else Add(group, title, detail,
                () => RunEmoteAction(command), allowed);
        }
        void OpenChatIfNeeded()
        {
            if (chatPanel is { IsDisposed: false, Visible: true })
                chatPanel.Activate();
            else OpenChatPanel();
        }
        void OpenTools()
        {
            OpenChatIfNeeded();
            chatPanel?.OpenToolPaletteFromRadial();
        }

        switch (category)
        {
            case AvatarRadialCategory.Pose:
                Add("Perilaku", "Diam · jangan berjalan",
                    "Menahan gerakan otomatis avatar", () => {
                        stayWalking = !stayWalking;
                        if (stayWalking) StopWalk();
                    }, check: () => stayWalking, keepOpen: true);
                Add("Perilaku", "Diam · jangan teleport",
                    "Menonaktifkan teleport acak", () => {
                        stayTeleport = !stayTeleport;
                        if (stayTeleport) CancelSceneTeleport();
                    }, check: () => stayTeleport, keepOpen: true);
                Add("Avatar Control", "Daftar perintah avatar", "Katalog lokal dan pengaturan ACE", () => { OpenSettingsPanel(); ShowSurfaceHint("Settings > Avatar Control"); });
                Pose("Pose dasar", "Berdiri / Idle", "Kembali ke pose berdiri", "idle");
                if (characterName == "Capri")
                    Pose("Pose dasar", "Lompat jahil", "Reaksi Capri",
                        CompanionBehavior.CapriPlayfulEvent, CanPlayCapriEmote);
                Pose("Duduk & berbaring", "Duduk di taskbar",
                    "Duduk pada tepi taskbar", "perch-taskbar", () => CapriClip("perch"));
                Pose("Duduk & berbaring", "Duduk di atas jendela acak",
                    "Mencari permukaan jendela", "perch-window", () => CapriClip("perch"));
                Pose("Duduk & berbaring", "Berbaring di taskbar",
                    "Berbaring pada taskbar", "lay-taskbar", () => CapriClip("laydown"));
                Pose("Duduk & berbaring", "Berbaring di atas jendela acak",
                    "Mencari permukaan jendela", "lay-window", () => CapriClip("laydown"));
                Pose("Duduk & berbaring", "Tidur",
                    "Animasi tidur yang tersedia", "sleep", () => CapriClip("sleep"));
                Pose("Duduk & berbaring", "Bangun",
                    "Kembali dari pose istirahat", "wake", CapriDesktop);
                Pose("Ekspresi & efek", "Menari", "Memainkan animasi dance",
                    "dance", () => CapriClip("dance"));
                Pose("Ekspresi & efek", "Glitch", "Memainkan efek glitch",
                    "idle_blink_glitch", () => CapriClip("glitch"));
                Pose("Ekspresi & efek", "Teleport ke tempat acak",
                    "Pindah sesuai aturan avatar", "teleport",
                    () => CapriDesktop() && !stayTeleport);
                Pose("Arah & gerakan", "Hadap kiri ←", "Memutar arah hadap",
                    "face-left", CapriDesktop);
                Pose("Arah & gerakan", "Hadap kanan →", "Memutar arah hadap",
                    "face-right", CapriDesktop);
                Pose("Arah & gerakan", "Naik ↑", "Gerak vertikal ke atas",
                    "up", () => behaviorPreferences.WalkEnabled && !stayWalking);
                Pose("Arah & gerakan", "Turun ↓", "Gerak vertikal ke bawah",
                    "down", () => behaviorPreferences.WalkEnabled && !stayWalking);
                Pose("Avatar", "Tarik & hide", "Kembalikan avatar ke Dock", "hide");
                break;

            case AvatarRadialCategory.Tools:
                Add("Tool aman", "Buka Tool Palette (/)",
                    "Memakai katalog & konfirmasi backend yang sama",
                    OpenTools, () => assistantEnabled &&
                        chatPanel is { IsDisposed: false, CanSwitchCharacter: true });
                Add("Tool aman", "Buka chat",
                    "Lihat hasil tool dan status persetujuan", OpenChatIfNeeded);
                Disabled("Catatan", "Eksekusi langsung tidak tersedia",
                    "Memilih kategori tidak pernah memberi izin tool");
                break;

            case AvatarRadialCategory.Productivity:
                Add("Workspace", "Console model",
                    "Buka console Satou bertab (bukan PowerShell)",
                    () => OpenProductivityPanel("terminal"), CanOpenToolWorkspace);
                Add("Produktivitas lokal", "Calendar", "Baca agenda bulan ini",
                    () => OpenProductivityPanel("calendar"), CanOpenProductivity);
                Add("Produktivitas lokal", "Notes", "Baca catatan lokal",
                    () => OpenProductivityPanel("notes"), CanOpenProductivity);
                Add("Produktivitas lokal", "Todo", "Baca daftar tugas lokal",
                    () => OpenProductivityPanel("todo"), CanOpenProductivity);
                Add("Produktivitas lokal", "Reminders", "Baca pengingat lokal",
                    () => OpenProductivityPanel("reminders"), CanOpenProductivity);
                break;

            case AvatarRadialCategory.ChatVoice:
                Add("Percakapan", "Buka chat", "Panel percakapan aktif",
                    OpenChatIfNeeded);
                Disabled("Voice", "Voice Controls",
                    "Gunakan F9/F8/F7/ESC di voice runtime");
                Add("Pengaturan", "Pengaturan suara",
                    "Buka Settings untuk mengatur voice",
                    () => {
                        if (settingsPanel is { IsDisposed: false, Visible: true })
                            settingsPanel.Activate();
                        else ShowSettingsPanel();
                    });
                break;

            case AvatarRadialCategory.Character:
                string next = characterName == "Capri" ? "satou" : "capri";
                bool CanSwitch() => managedPack != null &&
                    pendingCharacterSwitch == null && pendingStudioRequest == null &&
                    voicePhase == "idle" && !dragging &&
                    chatPanel?.CanSwitchCharacter == true &&
                    (characterName == "Capri" ? "satou" : "capri") == next;
                Add("Karakter", "Ganti ke " + (next == "capri" ? "Capri" : "Satou"),
                    "Menggunakan konfirmasi sesi karakter yang tersedia",
                    () => ShowSurfaceHint(RequestCharacterSwitch(next)), CanSwitch);
                Disabled("Sesi", "Profil suara dan memori tetap terpisah",
                    "Pergantian tidak mengubah izin tools");
                break;

            case AvatarRadialCategory.Settings:
                Add("Aplikasi", "Buka Settings",
                    "Pengaturan avatar dan aplikasi",
                    () => {
                        if (settingsPanel is { IsDisposed: false, Visible: true })
                            settingsPanel.Activate();
                        else ShowSettingsPanel();
                    });
                if (characterName == "Capri")
                    Add("Aplikasi", "Keluar dari Capri", "Akhiri avatar dan sesi suara",
                        RequestCapriExit);
                break;
        }
        return items;
    }

    private void OpenEmoteMenu(Point point)
    {
        if (closing) return;
        emoteMenu?.Close();
        emoteMenu?.Dispose();
        var menu = new ContextMenuStrip {
            BackColor = Color.FromArgb(31, 35, 45),
            ForeColor = Color.FromArgb(237, 239, 248),
            ShowImageMargin = false,
            // Only the two explicit toggles have a checkbox glyph.
            ShowCheckMargin = false
        };
        emoteMenu = menu;
        if (managedPack != null)
        {
            var switchTo = characterName == "Capri" ? "satou" : "capri";
            var switchItem = new ToolStripMenuItem("Ganti karakter → " +
                (switchTo == "capri" ? "Capri" : "Satou")) {
                BackColor = menu.BackColor, ForeColor = menu.ForeColor,
                Enabled = pendingCharacterSwitch == null && voicePhase == "idle" &&
                          chatPanel?.CanSwitchCharacter == true
            };
            switchItem.Click += (_, _) => ShowSurfaceHint(RequestCharacterSwitch(switchTo));
            menu.Items.Add(switchItem);
            menu.Items.Add(new ToolStripSeparator());
        }
        bool capri = packId == "capri-desktop" && desktopAnimations != null;
        void Add(string title, string action, bool enabled = true)
        {
            bool paused = !avatarPoseEventsEnabled &&
                action is not ("idle" or "hide" or "face-left" or "face-right");
            var item = new ToolStripMenuItem(paused ? title + " (OFF)" : title) {
                Enabled = enabled && !paused,
                BackColor = menu.BackColor,
                ForeColor = menu.ForeColor,
                CheckOnClick = false
            };
            item.Click += (_, _) => RunEmoteAction(action);
            menu.Items.Add(item);
        }
        void AddToggle(string label, Func<bool> getter, Action<bool> change)
        {
            var item = new ToolStripMenuItem(
                (getter() ? "☑  " : "☐  ") + label) {
                BackColor = menu.BackColor,
                ForeColor = menu.ForeColor,
                CheckOnClick = false
            };
            item.Click += (_, _) => {
                change(!getter());
                item.Text = (getter() ? "☑  " : "☐  ") + label;
            };
            menu.Items.Add(item);
        }
        AddToggle("Diam · jangan berjalan", () => stayWalking, value => {
            stayWalking = value;
            if (value) StopWalk();
        });
        AddToggle("Diam · jangan teleport", () => stayTeleport, value => {
            stayTeleport = value;
            if (value) CancelSceneTeleport();
        });
        menu.Items.Add(new ToolStripSeparator());
        Add("Berdiri / Idle", "idle");
        if (characterName == "Capri")
            Add("Lompat jahil", CompanionBehavior.CapriPlayfulEvent, CanPlayCapriEmote());
        Add("Duduk di taskbar", "perch-taskbar",
            capri && desktopAnimations!.HasClip("perch"));
        Add("Duduk di atas jendela acak", "perch-window",
            capri && desktopAnimations!.HasClip("perch"));
        Add("Berbaring di taskbar", "lay-taskbar",
            capri && desktopAnimations!.HasClip("laydown"));
        Add("Berbaring di atas jendela acak", "lay-window",
            capri && desktopAnimations!.HasClip("laydown"));
        Add("Tidur", "sleep", capri && desktopAnimations!.HasClip("sleep"));
        Add("Bangun", "wake", capri);
        menu.Items.Add(new ToolStripSeparator());
        Add("Menari", "dance", capri &&
            desktopAnimations!.HasClip("dance"));
        Add("Glitch", "glitch", capri &&
            desktopAnimations!.HasClip("idle_blink_glitch"));
        Add("Teleport ke tempat acak", "teleport", capri && !stayTeleport);
        menu.Items.Add(new ToolStripSeparator());
        Add("Hadap kiri ←", "face-left", capri);
        Add("Hadap kanan →", "face-right", capri);
        Add("Naik ↑", "up", behaviorPreferences.WalkEnabled && !stayWalking);
        Add("Turun ↓", "down", behaviorPreferences.WalkEnabled && !stayWalking);
        Add("Tarik & hide", "hide");
        if (characterName == "Capri")
        {
            menu.Items.Add(new ToolStripSeparator());
            var exitItem = new ToolStripMenuItem("Keluar dari Capri") {
                BackColor = menu.BackColor, ForeColor = menu.ForeColor
            };
            exitItem.Click += (_, _) => BeginInvoke((Action)RequestCapriExit);
            menu.Items.Add(exitItem);
        }
        menu.Closed += (_, _) => {
            rightPending = false;
            rightHeld = false;
        };
        menu.Show(point);
        PlayCapriSfx("menu-open");
    }

    private void ShowSurfaceHint(string message)
    {
        if (closing || !Visible || !IsHandleCreated) return;
        try {
            surfaceHint.Show(message, this,
                PointToClient(Control.MousePosition), 2600);
        }
        catch (InvalidOperationException) {
            // A help tooltip must never interfere with avatar controls.
        }
    }

    private void PreviewCalibrationPose(string action)
    {
        if (exclusiveFace || closing || packId != "capri-desktop" || desktopAnimations == null)
            return;
        if (action == "teleport")
        {
            // The Settings preview is an explicit random teleport and
            // exercises the SAME recall FX policy as normal scene teleport.
            // Do not silently do nothing when runtime gates suppress FX.
            if (stayTeleport)
            {
                ShowSurfaceHint("Uji teleport: nonaktifkan 'Diam · jangan teleport'.");
                return;
            }
            if (!Visible || motionMode == "static" || voicePhase != "idle" ||
                transit.Active || dragging || sceneTeleportStartedAt >= 0)
            {
                ShowSurfaceHint("Uji teleport hanya saat Capri idle, terlihat dan bukan mode Static.");
                return;
            }
            if (DockTransitPolicy.Style(behaviorPreferences, packId, "recall") == "off")
            {
                ShowSurfaceHint("Efek teleport tidak aktif untuk Recall. Pilih Capri Ribbons dan cakupan Semua/Recall.");
                return;
            }
        }
        // Preview the actual sleep strip, even if the previous preview
        // was a seated pose; do not substitute perch_blink for sleep.
        if (action == "sleep" && voicePhase == "idle" && !dragging &&
            motionMode != "static" && sceneTeleportStartedAt < 0)
            StopScene(false);
        RunEmoteAction(action, calibrationPreview: true);
    }

    private bool CanPlayCapriEmote() =>
        characterName == "Capri" && companionEnabled && behaviorPreferences.EnableReactions &&
        Visible && !closing && motionMode != "static" && voicePhase == "idle" &&
        scenePose == "idle" && sceneTeleportStartedAt < 0 && !transit.Active && !dockExit.Active &&
        !dragging && !walk.Active && walkSettleStartedAt < 0 &&
        pendingCharacterSwitch == null && chatPanel?.CanSwitchCharacter != false;

    private void RunEmoteAction(string action, bool calibrationPreview = false, bool avatarCommand = false)
    {
        if (closing) return;
        if(exclusiveFace) { if(action=="hide") QuickRecallHide(); return; }
        if (!calibrationPreview && !avatarPoseEventsEnabled && !(avatarCommand && aceEnabled && MoodSessionActive) &&
            action is not ("idle" or "hide" or "face-left" or "face-right"))
        {
            ShowSurfaceHint("Pose dan event manual sementara OFF saat mapping aset.");
            return;
        }
        if (action == CompanionBehavior.CapriPlayfulEvent)
        {
            if (CanPlayCapriEmote()) TriggerVisual(action);
            return;
        }
        CancelHoldRest();
        if (action == "hide") { QuickRecallHide(); return; }
        if (action is "face-left" or "face-right")
        {
            lastFacingDirection = action == "face-right" ? 1 : -1;
            Invalidate();
            return;
        }
        if (stayWalking && action is ("up" or "down")) return;
        if (stayTeleport && action == "teleport") return;
        if (action is "up" or "down")
        {
            RequestVerticalMove(action == "up" ? -1 : 1);
            return;
        }
        if (action == "idle")
        {
            StopWalk();
            StopScene(true);
            if (CapriPhysicsActive) capriGravity.BeginFall(Environment.TickCount64);
            return;
        }
        if (packId != "capri-desktop" || desktopAnimations == null)
            return;
        if (action == "teleport")
        {
            BeginRandomSceneTeleport(ambient: false);
            return;
        }
        if (action is "perch-taskbar" or "perch-window" or
            "lay-taskbar" or "lay-window")
        {
            bool lying = action.StartsWith("lay-", StringComparison.Ordinal);
            bool window = action.EndsWith("-window", StringComparison.Ordinal);
            Screen screen = Screen.FromControl(this);
            Point target;
            IntPtr chosenWindow = IntPtr.Zero;
            string pose = lying ? "laydown" : "perch";
            bool found = window
                ? CompanionWindowSurfaces.TryFindVisibleWindow(screen,
                    Size, PoseHeight(pose), out chosenWindow, out target,
                    Location, PoseOffset(pose, false), sceneRandom,
                    behaviorPreferences.WindowInset(pose))
                : CompanionWindowSurfaces.TryTaskbar(screen, Size,
                    PoseHeight(pose), out target, Location, lying: lying,
                    offset: PoseOffset(pose, true), random: sceneRandom);
            if (!found)
            {
                ShowSurfaceHint(window
                    ? "Tidak ditemukan jendela yang memiliki ruang di atasnya. Pilih jendela non-fullscreen, geser lebih rendah atau kecilkan avatar."
                    : "Taskbar bawah tidak ditemukan pada monitor ini.");
                return;
            }
            if (stayTeleport)
            {
                ShowSurfaceHint("Nonaktifkan 'Diam · jangan teleport' untuk berpindah ke permukaan lain.");
                return;
            }
            // A surface emote relocates through the same recall FX
            // timeline (style, color, duration), not an instant jump.
            BeginRandomSceneTeleport(ambient: false, fixedDestination: target,
                fixedPose: lying ? "laydown" : "perch",
                fixedWindow: chosenWindow, fixedTaskbar: !window);
            return;
        }
        if (action is "sleep" or "wake" or "dance" or "glitch")
            SetScenePose(action);
    }

    private Rectangle SceneMovementBounds()
    {
        var screen = Screen.FromControl(this);
        if (packId != "capri-desktop") return screen.WorkingArea;
        var b = screen.Bounds;
        return Rectangle.FromLTRB(b.Left, b.Top, b.Right,
            b.Bottom + CompanionScenePolicy.BottomOverflowAllowance(Size, avatarHeight));
    }

    private string RequestVerticalMove(int direction)
    {
        if (stayWalking || !behaviorPreferences.WalkEnabled || voicePhase != "idle" ||
            motionMode == "static" || !Visible || closing || dragging ||
            transit.Active || dockExit.Active || sceneTeleportStartedAt >= 0)
            return "Gerakan vertikal belum tersedia dalam kondisi ini.";
        // Vertical motion must originate from the last actual position,
        // even after a perch or prior up/down step — never reset to dock.
        StopScene(false);
        StopWalk();
        var area = SceneMovementBounds();
        long now = Environment.TickCount64;
        if (!walk.StartVertical(Location, direction,
                behaviorPreferences.WalkDistancePx,
                behaviorPreferences.WalkSpeedPx, area, Size, now,
                freeEdges: packId == "capri-desktop"))
            return "Gerakan vertikal mencapai batas bawah atau tidak tersedia.";
        walkVisualEpoch = now;
        walkEnterStartedAt = -1;
        behavior.ClearReaction();
        reactionStartedAt = introStartedAt = -1;
        UpdateAnimationCadence();
        Invalidate();
        return direction < 0 ? "Naik." : "Turun.";
    }

    private void RememberWindowAnchor()
    {
        if (sceneWindow != IntPtr.Zero &&
            CompanionWindowSurfaces.TryBounds(sceneWindow, out var bounds))
        {
            relativeAnchorWindow = sceneWindow;
            relativeWindowAnchor = CompanionScenePolicy.RelativeLedgeAnchor(
                bounds, Left + Width / 2);
            windowSeatLocalX = Left + Width / 2 - bounds.Left;
            windowSeatIsFolder = CompanionWindowSurfaces.IsExplorerFolderWindow(sceneWindow);
            windowSeatPreviousBounds = bounds;
        }
    }

    private void SetRestVisualSuppressed(bool suppressed, long now) =>
        ApplyRestOcclusion(Array.Empty<Rectangle>(), suppressed, now);

    private void ApplyRestOcclusion(Rectangle[] clips, bool hide, long now)
    {
        bool paused = hide || clips.Length != 0;
        bool wasPaused = restOcclusionPaused;
        bool wasHidden = restVisualSuppressed;
        bool changed = !restOcclusionClips.SequenceEqual(clips) ||
            (clips.Length != 0 && restOcclusionRegionSize != ClientSize);
        restVisualSuppressed = hide;
        restOcclusionPaused = paused;
        if (!wasPaused && paused)
            restSuppressedAt = now;
        else if (wasPaused && !paused)
        {
            // Keep the same pose and remaining lifetime when uncovered.
            long elapsed = Math.Max(0L, now - restSuppressedAt);
            if (scenePoseStartedAt >= 0) scenePoseStartedAt += elapsed;
            if (scenePoseUntil >= 0) scenePoseUntil += elapsed;
            if (sceneResumePose != null && sceneResumeUntil >= 0) sceneResumeUntil += elapsed;
        }
        if (changed)
        {
            restOcclusionClips = clips;
            restOcclusionRegionSize = ClientSize;
            // A native window region clips drawing AND hit testing; it does
            // not cover the underlying app with transparent hit targets.
            if (clips.Length == 0) Region = null;
            else
            {
                var visibleRegion = new Region(ClientRectangle);
                foreach (Rectangle r in clips) visibleRegion.Exclude(r);
                Region = visibleRegion;
            }
        }
        if (wasHidden != hide) Opacity = hide ? 0 : 1;
        if (wasPaused && !paused) EnsureTopmost(force: true);
        if (changed || wasHidden != hide || wasPaused != paused) Invalidate();
    }

    private void StopScene(bool returnToDock = false)
    {
        windowFollowTimer.Stop();
        CancelHoldRest();
        SetRestVisualSuppressed(false, Environment.TickCount64);
        relativeAnchorWindow = IntPtr.Zero;
        windowSeatLocalX = 0;
        windowSeatIsFolder = false;
        windowSeatPreviousBounds = Rectangle.Empty;
        windowSeatLastMovedAt = -1;
        microGlitchStartedAt = -1;
        bool wasSeated = sceneSeated;
        scenePose = "idle";
        sceneResumePose = null;
        scenePoseAmbient = false;
        scenePoseStartedAt = scenePoseUntil = -1;
        sceneWindow = IntPtr.Zero;
        sceneSeated = false;
        sceneOnTaskbar = false;
        sceneOnDock = false;
        dockSeatOverlay = null;
        dockSeatLocalX = 0;
        dockSeatPreviousBounds = Rectangle.Empty;
        dockSeatLastMovedAt = -1;
        sceneIconBounds = Rectangle.Empty;
        microGlitchStartedAt = -1;
        physicsSeatActive = false;
        physicsSeatAt = -1;
        physicsSeatForeground = IntPtr.Zero;
        physicsSupportMisses = 0;
        physicsSeatOverlapInitialized = false;
        physicsSeatPreviousOverlap = false;
        CancelSceneTeleport();
        if (returnToDock && wasSeated && Visible && !closing)
        {
            // End a perch at a valid dock home instead of leaving standing
            // art suspended at the former window titlebar's height.
            Opacity = 0;
            Location = HomeLocation();
            Opacity = 1;
        }
        EnsureTopmost(force: true);
        UpdateAnimationCadence();
        Invalidate();
    }

    private void SetScenePose(string pose, bool seated = false,
        IntPtr window = default, Point? target = null,
        bool ambient = false, bool onTaskbar = false, bool onDock = false, bool physicsLanding = false)
    {
        if (exclusiveFace || closing || motionMode == "static" ||
            packId != "capri-desktop" || desktopAnimations == null)
            return;
        CancelHoldRest();
        string priorPose = scenePose;
        IntPtr priorWindow = sceneWindow;
        string clip = pose switch {
            "perch" => "perch", "laydown" => "laydown",
            "dangle" => "dangle",
            "sleep" => seated || sceneSeated ? "perch_blink" : "sleep",
            "wake" => sceneSeated ?
                (desktopAnimations.HasClip("perch_glitch") ? "perch_glitch" : "perch")
                : "wake", "dance" => seated || sceneSeated
                ? "perch_music" : "dance",
            "glitch" => priorPose == "laydown"
                ? "laydown_glitch" : seated || sceneSeated
                ? "perch_glitch" : "idle_blink_glitch",
            _ => "idle"
        };
        if (clip != "idle" && !desktopAnimations.HasClip(clip))
            return;
        // A seated action without matching seated art must not replace
        // the perched silhouette with an upright dance/glitch in mid-air.
        if (sceneSeated && (pose is "dance" or "glitch") &&
            (clip is "dance" or "glitch")) return;
        SetRestVisualSuppressed(false, Environment.TickCount64);
        StopWalk();
        if (sceneTeleportStartedAt >= 0) CancelSceneTeleport();
        if (pose == "glitch" &&
            priorPose is ("perch" or "laydown"))
        {
            sceneResumePose = priorPose;
            sceneResumeUntil = scenePoseUntil;
            sceneResumeAmbient = scenePoseAmbient;
        }
        else sceneResumePose = null;
        if (!Visible)
        {
            Opacity = 0;
            Location = HomeLocation();
            Show();
            Opacity = 1;
        }
        if (target.HasValue)
        {
            Opacity = 0;
            Location = target.Value;
            Opacity = 1;
        }
        // A new explicit pose replaces any previous physics/dock/icon anchor.
        // A seated emote without a new destination stays on the same UI surface.
        bool keepOverlaySeat=sceneSeated&&dockSeatOverlay is {Visible:true,IsDisposed:false}&&
            !target.HasValue&&window==IntPtr.Zero&&!onTaskbar&&
            pose is ("sleep" or "wake" or "dance" or "glitch");
        if(!keepOverlaySeat)
        {
            physicsSeatActive = false;
            sceneOnDock = onDock;
            dockSeatOverlay = null;
            dockSeatLocalX = 0;
            dockSeatPreviousBounds = Rectangle.Empty;
            dockSeatLastMovedAt = -1;
            sceneIconBounds = Rectangle.Empty;
        }
        if (pose != "idle" && CapriPhysicsActive) capriGravity.Land();
        sceneSeated = seated || (sceneSeated &&
            (pose is "sleep" or "wake" or "dance" or "glitch"));
        if (pose == "perch" || pose == "laydown")
            sceneSeated = true;
        if (pose == "perch" && sceneSeated)
            lastFacingDirection = CapriPerchFacingPolicy.ResolveForSeat(
                window != IntPtr.Zero ? behaviorPreferences.CapriPerchWindowEdgeMode : 0,
                behaviorPreferences.CapriPerchFacingMode, lastFacingDirection);
        scenePose = pose;
        if(!sfxPreparingDockLanding && priorPose!=pose && sceneSeated && pose is ("perch" or "laydown"))
            PlayCapriSfx(physicsLanding?"landing":pose=="perch"?"sit":"lay");
        else if(!ambient && priorPose!=pose && pose is ("sleep" or "wake" or "dance" or "glitch"))
            PlayCapriSfx(pose);
        nextRestBlinkAt = long.MaxValue;
        restBlinkStartedAt = -1;
        scenePoseAmbient = ambient;
        if (pose == "dangle") sceneOnTaskbar = false;
        scenePoseStartedAt = Environment.TickCount64;
        long lifetime = CompanionScenePolicy.PoseDurationMs(pose,
            behaviorPreferences.SceneSleepSeconds,
            behaviorPreferences.ScenePerchSeconds,
            behaviorPreferences.SceneLaydownSeconds);
        scenePoseUntil = pose == "dangle"
            ? scenePoseStartedAt + 1800 :
            lifetime > 0 ? scenePoseStartedAt + lifetime :
            ambient ? scenePoseStartedAt + 12_000 : -1;
        if (target.HasValue || window != IntPtr.Zero || !sceneSeated ||
            pose is "perch" or "laydown")
        {
            sceneWindow = window;
            sceneOnTaskbar = onTaskbar;
        }
        if (sceneWindow != IntPtr.Zero && (sceneWindow != priorWindow || target.HasValue ||
            relativeAnchorWindow != sceneWindow))
        {
            windowSeatLastMovedAt = -1;
            RememberWindowAnchor();
        }
        else if (sceneWindow == IntPtr.Zero) relativeAnchorWindow = IntPtr.Zero;
        if (sceneSeated && scenePose == "perch" && sceneWindow != IntPtr.Zero &&
            CompanionWindowSurfaces.TryBounds(sceneWindow, out var seatedWindow))
            lastFacingDirection = CapriPerchFacingPolicy.ResolveForWindowSeat(
                behaviorPreferences.CapriPerchWindowEdgeMode,
                behaviorPreferences.CapriPerchFacingMode, lastFacingDirection,
                seatedWindow, Left + Width / 2);
        else if (sceneSeated && scenePose == "perch")
            UpdateScreenSurfaceFacing();
        nextWindowCheck = scenePoseStartedAt;
        if (WindowRest && CapriPhysicsActive) windowFollowTimer.Start();
        else windowFollowTimer.Stop();
        EnsureTopmost(force: true);
        UpdateAnimationCadence();
        Invalidate();
    }

    private void CancelSceneTeleport()
    {
        if (sceneTeleportStartedAt < 0 && sceneTeleportOverlay == null) return;
        sceneTeleportStartedAt = -1;
        sceneTeleportMoved = false;
        sceneTeleportNative = false;
        sceneTeleportArrive = false;
        sceneSurfaceLeaveClip = "";
        sceneSurfaceArriveClip = "";
        sceneTeleportAmbient = false;
        sceneTeleportDurationMs = SceneTeleportMs;
        sceneTeleportStyle = "off";
        sceneAfterFloating = false;
        if (sceneTeleportOverlay is { } fx)
        {
            sceneTeleportOverlay = null;
            fx.Hide();
            fx.Dispose();
        }
        Opacity = 1;
        EnsureTopmost(force: true);
    }

    private void CancelHoldRest()
    {
        dropRestDue = holdRestProbeAt = -1;
    }

    private bool CanHoldRest() => behaviorPreferences.CapriDropRestEnabled &&
        packId == "capri-desktop" && desktopAnimations != null && voicePhase == "idle" &&
        motionMode != "static" && Visible && !closing && dragging && dragMoved && dragDangle &&
        Capture && (Control.MouseButtons & MouseButtons.Left) != 0 &&
        !walk.Active && !transit.Active && !dockExit.Active && sceneTeleportStartedAt < 0 &&
        settingsPanel?.Visible != true && chatPanel?.Visible != true;

    private void ArmDropRest(Point pointer, long startedAt)
    {
        CancelHoldRest();
        if (!CanHoldRest() || desktopAnimations == null) return;
        string pose = CompanionScenePolicy.DropRestPose(behaviorPreferences.CapriDropRestMode,
            desktopAnimations.HasClip("perch"), desktopAnimations.HasClip("laydown"),
            sceneRandom.NextDouble());
        if (pose == "idle") return;
        var screen = Screen.FromPoint(pointer);
        int bodyX = Left + Width / 2;
        int feetY = Top + Height - 7;
        int taskbarDistance = int.MaxValue;
        var work = screen.WorkingArea;
        if (work.Bottom < screen.Bounds.Bottom)
            taskbarDistance = CompanionScenePolicy.DropLedgeDistance(
                Rectangle.FromLTRB(work.Left, work.Bottom, work.Right, screen.Bounds.Bottom),
                bodyX, feetY, pointer);
        CompanionWindowSurfaces.TryDropWindow(screen, bodyX, feetY, pointer,
            out IntPtr window, out int windowDistance);
        if (windowDistance == int.MaxValue && taskbarDistance == int.MaxValue) return;
        dropRestTaskbar = taskbarDistance <= windowDistance;
        dropRestWindow = dropRestTaskbar ? IntPtr.Zero : window;
        dropRestPose = pose;
        dropRestOrigin = Location;
        dropRestPointer = pointer;
        dropRestDue = startedAt + behaviorPreferences.CapriDropRestDelay * 1000L;
        UpdateAnimationCadence();
    }

    // Holding still near a ledge is the action; mouse-up never arms a rest.
    // Debounce enumeration until movement has stopped for 120 ms so window
    // scanning does not run once per mouse-move event.
    private bool TickDropRest(long now)
    {
        if (holdRestProbeAt < 0 && dropRestDue < 0) return false;
        if (!CanHoldRest())
        { CancelHoldRest(); UpdateAnimationCadence(); return false; }
        if (holdRestProbeAt >= 0)
        {
            if (now < holdRestProbeAt) return true;
            ArmDropRest(MousePosition, holdRestProbeAt - 120);
        }
        if (dropRestDue < 0) return false;
        if (Location != dropRestOrigin || MousePosition != dropRestPointer)
        { CancelHoldRest(); return false; }
        if (!CompanionScenePolicy.DropReady(dropRestDue, now, dropRestOrigin, Location,
                dragging && Capture && (Control.MouseButtons & MouseButtons.Left) != 0))
            return true;
        CancelHoldRest();
        UpdateAnimationCadence();
        var screen = Screen.FromPoint(dropRestPointer);
        int bodyX = Left + Width / 2, feetY = Top + Height - 7;
        string pose = dropRestPose;
        int height = PoseHeight(pose);
        Point target;
        if (dropRestTaskbar)
        {
            var work = screen.WorkingArea;
            if (work.Bottom >= screen.Bounds.Bottom ||
                CompanionScenePolicy.DropLedgeDistance(Rectangle.FromLTRB(work.Left,
                    work.Bottom, work.Right, screen.Bounds.Bottom), bodyX, feetY,
                    dropRestPointer) == int.MaxValue ||
                !CompanionWindowSurfaces.TryTaskbar(screen, Size, height,
                    out target, new Point(Location.X + PoseOffset(pose, true).X, Location.Y),
                    lying: pose == "laydown", offset: PoseOffset(pose, true))) return false;
        }
        else
        {
            if (!CompanionWindowSurfaces.TryBounds(dropRestWindow, out var bounds) ||
                CompanionScenePolicy.DropLedgeDistance(bounds, bodyX, feetY,
                    dropRestPointer) == int.MaxValue ||
                !CompanionWindowSurfaces.TryDropPlacement(dropRestWindow, screen, Size,
                    height, bodyX, PoseOffset(pose, false),
                    behaviorPreferences.WindowInset(pose), out target)) return false;
            lastFacingDirection = CompanionScenePolicy.RestFacing(
                behaviorPreferences.WindowFacing(pose), target.X + Width / 2,
                bounds, lastFacingDirection, sceneRandom.NextDouble());
        }
        SetScenePose(pose, seated: true, window: dropRestWindow, target: target,
            onTaskbar: dropRestTaskbar);
        if (scenePose != pose || !sceneSeated) return false;
        if (CapriPhysicsActive) MarkPhysicsSeat(now);
        // Remain grabbed. Rebase the drag origin and its real ledge so
        // releasing preserves the pose, or a subsequent move can detach.
        dragDangle = false;
        holdRestSettled = true;
        dragSurfaceWindow = sceneWindow;
        if (dropRestTaskbar)
        {
            var work = screen.WorkingArea;
            dragSurface = Rectangle.FromLTRB(work.Left, work.Bottom, work.Right, screen.Bounds.Bottom);
        }
        else CompanionWindowSurfaces.TryBounds(sceneWindow, out dragSurface);
        dragSurfaceAnchorY = dragSurface.Top - Top;
        mouseStart = MousePosition;
        windowStart = Location;
        EnsureTopmost(force: true);
        UpdateAnimationCadence();
        Invalidate();
        return true;
    }

    private bool TryRandomRestTarget(Screen screen, string pose,
        out IntPtr targetWindow, out Point target)
    {
        targetWindow = IntPtr.Zero;
        target = Point.Empty;
        bool useWindows = behaviorPreferences.SceneWindowPerch &&
            behaviorPreferences.SceneTeleportToWindows;
        bool useTaskbar = behaviorPreferences.SceneTeleportToTaskbar;
        if (!useWindows && !useTaskbar) return false;
        // Do not always prefer a window: otherwise taskbar landings are
        // nearly impossible whenever a valid app is open.
        bool windowsFirst = sceneRandom.Next(2) == 0;
        if (windowsFirst && useWindows &&
            CompanionWindowSurfaces.TryFindVisibleWindow(screen, Size,
                PoseHeight(pose), out targetWindow, out target, Location,
                PoseOffset(pose, false), sceneRandom,
                behaviorPreferences.WindowInset(pose)))
            return true;
        if (useTaskbar &&
            CompanionWindowSurfaces.TryTaskbar(screen, Size, PoseHeight(pose),
                out target, Location, lying: pose == "laydown",
                offset: PoseOffset(pose, true), random: sceneRandom))
            return true;
        return !windowsFirst && useWindows &&
            CompanionWindowSurfaces.TryFindVisibleWindow(screen, Size,
                PoseHeight(pose), out targetWindow, out target, Location,
                PoseOffset(pose, false), sceneRandom,
                behaviorPreferences.WindowInset(pose));
    }

    private void BeginRandomSceneTeleport(bool ambient = false,
        Point? fixedDestination = null, string fixedPose = "idle",
        IntPtr fixedWindow = default, bool fixedTaskbar = false, bool headPatEscape = false)
    {
        if (exclusiveFace || stayTeleport || closing || !Visible || (voicePhase != "idle" && !(headPatEscape && PatOwnVoice)) ||
            motionMode == "static" || transit.Active || dragging ||
            sceneTeleportStartedAt >= 0 ||
            packId != "capri-desktop" || desktopAnimations == null)
            return;
        // Teleport is an explicit event that releases permanent float lock.
        if (CapriPhysicsActive) capriGravity.BeginFall(Environment.TickCount64);
        Point destination;
        string after = "idle";
        IntPtr landingWindow = IntPtr.Zero;
        bool landingTaskbar = false;
        if (fixedDestination.HasValue)
        {
            destination = fixedDestination.Value;
            after = fixedPose;
            landingWindow = fixedWindow;
            landingTaskbar = fixedTaskbar;
        }
        else
        {
            var screens = Screen.AllScreens;
            if (screens.Length == 0) return;
            string sourceDisplay = Screen.FromControl(this).DeviceName;
            int monitor = Array.FindIndex(screens,
                candidate => candidate.DeviceName == sourceDisplay);
            int selected = CapriRandomTeleportPolicy.MonitorIndex(
                screens.Length, monitor,
                behaviorPreferences.SceneTeleportAllMonitors, sceneRandom.Next());
            if (selected < 0) return;
            var screen = screens[selected];
            var p = behaviorPreferences;
            string landing = CapriRandomTeleportPolicy.Landing(p,
                desktopAnimations.HasClip("perch"),
                desktopAnimations.HasClip("laydown"),
                sceneRandom.NextDouble(),
                hasSleep: desktopAnimations.HasClip("sleep"),
                hasDance: desktopAnimations.HasClip("dance"),
                hasGlitch: desktopAnimations.HasClip("glitch"));
            if (landing is "perch" or "laydown")
            {
                if (TryRandomRestTarget(screen, landing, out landingWindow, out destination))
                {
                    after = landing;
                    landingTaskbar = landingWindow == IntPtr.Zero;
                }
                else
                {
                    // Do not paint perched art on a nonexistent window.
                    // A missing surface becomes a free-floating arrival.
                    landing = "floating";
                }
            }
            else destination = Point.Empty;
            if (after == "idle")
            {
                var bounds = screen.WorkingArea;
                if (!CapriRandomTeleportPolicy.TryFloatPosition(bounds, Size,
                    sceneRandom.Next(Math.Max(1, bounds.Width - Width + 1)),
                    sceneRandom.Next(Math.Max(1, bounds.Height - Height + 1)),
                    out destination)) return;
                after = landing;
            }
        }
        // Capture the original surface pose BEFORE StopScene clears it.
        // This lets a seated/lying Capri visually dissolve with her
        // corresponding native leave sprite, even with Capri Ribbons active.
        string departingPose = sceneSeated &&
            scenePose is ("perch" or "laydown") ? scenePose : "";
        int departingFacing = lastFacingDirection;
        string departureArt = CapriSurfaceTeleportPolicy.Leave(
            departingPose, desktopAnimations.HasClip);
        string arrivalArt = CapriSurfaceTeleportPolicy.Arrive(
            after, desktopAnimations.HasClip);
        StopScene(false);
        StopWalk();
        sceneSurfaceLeaveClip = departureArt;
        sceneSurfaceArriveClip = arrivalArt;
        sceneSurfaceLeaveFacing = departingFacing;
        sceneAfterFacing = lastFacingDirection;
        if (landingWindow != IntPtr.Zero && CompanionWindowSurfaces.TryBounds(landingWindow, out var ledge))
            sceneAfterFacing = CompanionScenePolicy.RestFacing(behaviorPreferences.WindowFacing(after),
                destination.X + Width / 2, Rectangle.Intersect(ledge, Screen.FromPoint(
                    new Point(destination.X + Width / 2, destination.Y + Height / 2)).Bounds),
                lastFacingDirection, sceneRandom.NextDouble());
        else if (landingTaskbar && after == "perch")
        {
            int centerX = destination.X + Width / 2;
            var monitor = Screen.FromPoint(new Point(centerX,
                destination.Y + Height / 2)).Bounds;
            sceneAfterFacing = CapriPerchFacingPolicy.ResolveForScreenSeat(
                behaviorPreferences.CapriPerchTaskbarFacingMode,
                monitor, centerX, lastFacingDirection);
        }
        sceneAfterWindow = landingWindow;
        sceneAfterTaskbar = landingTaskbar;
        sceneAfterFloating = after == "floating";
        sceneTeleportDestination = destination;
        sceneAfterTeleport = after;
        sceneTeleportStartedAt = Environment.TickCount64;
        sceneTeleportMoved = false;
        sceneTeleportAmbient = ambient;
        // Random surface travel has its own FX path: the summon/hide/recall
        // scope must not silently disable the selected Capri teleport effect.
        sceneTeleportStyle = DockTransitPolicy.RandomTeleportStyle(
            behaviorPreferences, packId);
        sceneTeleportDurationMs = sceneTeleportStyle == "off"
            ? 1 : DockTransitPolicy.DurationForStyle(
                sceneTeleportStyle, behaviorPreferences.TransitSpeed, motionMode,
                behaviorPreferences.TransitCustomDurationMs);
        // Native one-shot leave/arrive art must be visible even when the
        // dock FX speed is configured as Fast (normally only 140 ms).
        if (sceneTeleportStyle != "off" &&
            (sceneSurfaceLeaveClip.Length > 0 || sceneSurfaceArriveClip.Length > 0))
            sceneTeleportDurationMs = Math.Max(560, sceneTeleportDurationMs);
        // Artist frames are sampled against the configured recall time.
        // Never stretch the animation back to the full 1734ms native cycle.
        sceneTeleportNative = sceneSurfaceLeaveClip.Length == 0 &&
            sceneSurfaceArriveClip.Length == 0 &&
            sceneTeleportStyle is not ("off" or "capri-ribbons") &&
            behaviorPreferences.CapriDesktopPose == CapriPoseFamily.Classic &&
            desktopAnimations.HasClip("leave");
        // Surface emotes land directly in perch/laydown; do not show
        // upright arrive art between the FX and a seated silhouette.
        sceneTeleportArrive = sceneSurfaceArriveClip.Length == 0 &&
            CompanionScenePolicy.ShouldPlayArrive(
                ambient || after != "idle",
                sceneTeleportNative,
                desktopAnimations.HasClip("arrive"), sceneTeleportStyle);
        if (sceneTeleportStyle is not ("off" or "fade"))
        {
            try
            {
                Point from = AvatarTransitAnchor();
                Point to = new(destination.X + Width / 2,
                    destination.Y + Height - Math.Max(24, avatarHeight / 2));
                var virtualBounds = SystemInformation.VirtualScreen;
                if (!DockTransitPolicy.BoundsFor(from, to, virtualBounds,
                        DockTransitPolicy.OverlayPadding(sceneTeleportStyle)).IsEmpty)
                {
                    sceneTeleportOverlay = new DockTransitOverlay(from, to,
                        virtualBounds, packId, sceneTeleportStyle,
                        behaviorPreferences, TopMost);
                    if (sceneTeleportOverlay.SetProgress(0))
                        sceneTeleportOverlay.Show();
                    else
                    {
                        // An optional overlay failure must not cancel
                        // valid native leave/arrive or safe teleport logic.
                        sceneTeleportOverlay.Dispose();
                        sceneTeleportOverlay = null;
                    }
                }
            }
            catch (Exception ex) when (ex is ArgumentException or
                System.ComponentModel.Win32Exception or OutOfMemoryException
                or InvalidOperationException)
            {
                if (sceneTeleportOverlay != null)
                {
                    sceneTeleportOverlay.Dispose();
                    sceneTeleportOverlay = null;
                }
            }
        }
        if (sceneTeleportStartedAt >= 0)
        {
            PlayCapriSfx("teleport-vanish");
            UpdateAnimationCadence();
        }
    }

    // Only Capri's explicitly enabled random visual events can use this
    // path. No app focus/keyboard/tool/voice actions are ever dispatched.
    private bool CanStartAmbient()
    {
        return musicEnjoymentMode.Length==0 && MischiefOwners()==0 && !AcePriority(Environment.TickCount64) && companionEnabled &&
            behaviorPreferences.SceneRandomEvents &&
            packId == "capri-desktop" && desktopAnimations != null &&
            Visible && !closing && voicePhase == "idle" &&
            !walk.Active && !dragging && motionMode != "static" &&
            !transit.Active && !dockExit.Active &&
            sceneTeleportStartedAt < 0 && scenePose == "idle" &&
            !behavior.IsCapriPlayfulActive(Environment.TickCount64) &&
            settingsPanel?.Visible != true && chatPanel?.Visible != true;
    }

    // A perched/lying Capri can hop to another valid surface on the next
    // ambient tick without unlocking manual walking or unrelated emotes.
    private bool CanStartAmbientTeleport() =>
        musicEnjoymentMode.Length==0 && MischiefOwners()==0 && !AcePriority(Environment.TickCount64) && companionEnabled && behaviorPreferences.SceneRandomEvents &&
        packId == "capri-desktop" && desktopAnimations != null &&
        Visible && !closing && voicePhase == "idle" &&
        !walk.Active && !dragging && motionMode != "static" &&
        !transit.Active && !dockExit.Active &&
        sceneTeleportStartedAt < 0 &&
        (scenePose == "idle" ||
            (scenePoseAmbient && scenePose is ("perch" or "laydown"))) &&
        !stayTeleport && !behavior.IsCapriPlayfulActive(Environment.TickCount64) &&
        settingsPanel?.Visible != true && chatPanel?.Visible != true;

    private bool StartRandomSceneMove(long now)
    {
        if (!CanStartAmbient() || stayWalking ||
            !behaviorPreferences.SceneRandomMovement)
            return false;
        var area = SceneMovementBounds();
        // Try each compass direction at most once. A blocked side is
        // skipped, not retried forever; monitor boundaries never cross.
        int first = sceneRandom.Next(4);
        for (int i = 0; i < 4; i++)
        {
            var step = CompanionScenePolicy.ChooseMove(
                (first + i) % 4, sceneRandom.Next(),
                sceneRandom.Next(),
                behaviorPreferences.SceneMoveMinDistance,
                behaviorPreferences.SceneMoveMaxDistance,
                behaviorPreferences.SceneMoveMinSpeed,
                behaviorPreferences.SceneMoveMaxSpeed);
            bool started = step.Vertical
                ? walk.StartVertical(Location, step.Direction,
                    step.DistancePx, step.SpeedPx,
                    area, Size, now)
                : walk.Start(Location, step.Direction,
                    step.DistancePx, step.SpeedPx, area, Size, now);
            if (!started) continue;
            if (!step.Vertical)
            {
                lastFacingDirection = AvatarWalkController.FacingAfterWalk(
                    lastFacingDirection, step.Direction);
                walkVisualEpoch = walkEnterStartedAt = now;
            }
            else
            {
                walkVisualEpoch = now;
                walkEnterStartedAt = -1;
            }
            randomStepActive = true;
            behavior.ClearReaction();
            reactionStartedAt = introStartedAt = -1;
            UpdateAnimationCadence();
            Invalidate();
            return true;
        }
        return false;
    }

    // A single local physics step. Window geometry is queried only while
    // falling across a ledge, not during normal idle or dragged dangle.
    private void FloatAfterObstruction(long now)
    {
        if (!CapriPhysicsActive || dragging) return;
        var monitor = Screen.FromControl(this);
        // Lock before clearing the seat so the topmost state never briefly
        // demotes while the active foreground window is moving.
        capriGravity.LockFloating();
        StopScene(false);
        // Upright idle needs more visible room than native perch art.
        // Move gently upward from a seat instead of flashing idle behind
        // the taskbar; preserve approximate horizontal position.
        int desiredTop = Math.Min(Top - 30,
            monitor.WorkingArea.Bottom - Height + 10);
        desiredTop = Math.Max(monitor.Bounds.Top - Height / 3, desiredTop);
        Location = new Point(Left, desiredTop);
        nextSurfaceCheck = now + 180;
        EnsureTopmost(force: true);
        UpdateAnimationCadence();
        Invalidate();
    }

    private void MarkPhysicsSeat(long now)
    {
        if (!sceneSeated) return;
        physicsSeatActive = true;
        physicsSeatAt = now;
        physicsSeatForeground = CompanionWindowSurfaces.ForegroundHandle();
        physicsSupportMisses = 0;
        // Snapshot existing obstacles at the moment of landing, not 650ms
        // afterward: a newly opened window during the grace period must
        // count as a *new* obstruction rather than the baseline.
        physicsSeatOverlapInitialized = true;
        physicsSeatPreviousOverlap = CurrentSeatObstructed();
        scenePoseUntil = -1; // persistent until genuine support loss/event
        nextSurfaceCheck = now + 200;
    }

    private bool NewlyCoveredPhysicsSeat(long now, bool overlapping)
    {
        if (!physicsSeatActive || now - physicsSeatAt <
            CapriSeatStabilityPolicy.MinimumSeatMs) return false;
        IntPtr current = CompanionWindowSurfaces.ForegroundHandle();
        // Establish a post-landing baseline. Existing overlapping windows
        // should not undo a newly seated pose on the first physics tick.
        if (!physicsSeatOverlapInitialized)
        {
            physicsSeatOverlapInitialized = true;
            physicsSeatPreviousOverlap = overlapping;
            physicsSeatForeground = current;
            return false;
        }
        bool newlyObstructed = CapriSeatStabilityPolicy.NewlyObstructed(
            physicsSeatAt, now, physicsSeatForeground, current, overlapping,
            physicsSeatPreviousOverlap);
        physicsSeatPreviousOverlap = overlapping;
        physicsSeatForeground = current;
        return newlyObstructed;
    }

    // Explorer refreshes and minimized-window geometry can briefly report
    // missing support. Require three consecutive checks after landing grace.
    private bool ConfirmPhysicsSupportLost(long now)
    {
        if (!physicsSeatActive) return true;
        return CapriSeatStabilityPolicy.SupportLost(
            physicsSeatAt, now, ++physicsSupportMisses);
    }

    private bool ConfirmAttachedWindowLost(long now)
    {
        if (!physicsSeatActive) return true;
        return CapriSeatStabilityPolicy.AttachedWindowLost(
            physicsSeatAt, now, ++physicsSupportMisses);
    }

    private void ConfirmPhysicsSupportPresent() =>
        physicsSupportMisses = 0;

    private Rectangle PhysicsBodyLocal =>
        CapriLandingGeometry.VisibleBody(new Rectangle(Point.Empty, Size),
            avatarHeight);

    private bool CurrentSeatObstructed()
    {
        if(dockSeatOverlay is {Visible:true,IsDisposed:false,IsHandleCreated:true} overlay)
            return CapriLandingGeometry.MeaningfullyCovered(PhysicsBodyLocal,
                CompanionWindowSurfaces.RestOcclusionRects(overlay.Handle,Bounds));
        if (sceneWindow == IntPtr.Zero) return DesktopRestObstructed();
        return CapriLandingGeometry.MeaningfullyCovered(PhysicsBodyLocal,
            CompanionWindowSurfaces.RestOcclusionRects(sceneWindow, Bounds));
    }

    private bool DesktopRestObstructed() =>
        CapriLandingGeometry.MeaningfullyCovered(PhysicsBodyLocal,
            CompanionWindowSurfaces.DesktopOcclusionRects(Bounds));

    // Explicit mouse release, not an ambient action. A sprite dropped
    // *onto* an icon/window can already overlap the ledge and therefore
    // never cross it while falling. Snap that deliberate contact first;
    // normal free-fall and rare floating retain their V6 behavior.
    private bool TrySnapSurfaceOnRelease(Point pointer, long now)
    {
        if (!CapriPhysicsActive || desktopAnimations?.HasClip("perch") != true)
            return false;
        if(TryOverlaySeatOnRelease(pointer,now))return true;
        var screen = Screen.FromPoint(pointer);
        int centerX = Left + Width / 2;
        int perchHeight = PoseHeight("perch");
        var visible = CapriLandingGeometry.VisibleBody(Bounds, avatarHeight);
        Point placement;
        IntPtr support = IntPtr.Zero;
        Rectangle icon = Rectangle.Empty;
        if (CompanionDesktopIconSurfaces.TryDropIcon(
                screen, visible, pointer, now, out var item) &&
            CapriLandingGeometry.TrySeat(item, screen.Bounds, Size,
                perchHeight, centerX + behaviorPreferences.CapriPerchIconX,
                out placement))
        {
            placement.Offset(0, behaviorPreferences.CapriPerchIconY);
            icon = item;
        }
        else if (CompanionWindowSurfaces.TryDropWindow(screen,
                     centerX, Top + Height - 7, pointer,
                     out support, out _) &&
                 CompanionWindowSurfaces.TryBounds(support, out var window))
        {
            bool folder = CompanionWindowSurfaces.IsExplorerFolderWindow(support);
            Point offset = folder
                ? new Point(behaviorPreferences.CapriPerchFolderX,
                    behaviorPreferences.CapriPerchFolderY)
                : PoseOffset("perch", false);
            if (!CompanionWindowSurfaces.TryFollowPerchAnchor(support,
                    Screen.FromHandle(support), Size, perchHeight,
                    centerX - window.Left + offset.X,
                    behaviorPreferences.CapriPerchWindowEdgeMode,
                    offset, out placement)) return false;
        }
        else return false;

        capriGravity.Land();
        SetScenePose("perch", seated: true, window: support, target: placement);
        if (!sceneSeated || scenePose != "perch") return false;
        MarkPhysicsSeat(now);
        sceneIconBounds = icon;
        nextSurfaceCheck = now + 140;
        EnsureTopmost(force: true);
        return true;
    }

    private void ReleaseMinimizedWindowSeat(long now)
    {
        if (!CapriPhysicsActive || !WindowRest || dragging) return;
        // A minimized HWND still *exists*, so a missing-HWND debounce would
        // keep Capri seated on empty desktop for about 1.2 seconds. This
        // explicit transition releases the old support on the next 33ms tick.
        StopScene(false);
        capriGravity.BeginFall(now);
        nextWindowCheck = now;
        UpdateAnimationCadence();
        Invalidate();
    }

    private bool UpdateAttachedWindowPosition(Rectangle support)
    {
        if (relativeAnchorWindow != sceneWindow) RememberWindowAnchor();
        long now = Environment.TickCount64;
        if (CapriSeatStabilityPolicy.WindowGeometryChanged(
                windowSeatPreviousBounds, support)) windowSeatLastMovedAt = now;
        var screen = Screen.FromRectangle(support);
        Point offset = windowSeatIsFolder
            ? new Point(behaviorPreferences.CapriPerchFolderX,
                behaviorPreferences.CapriPerchFolderY)
            : PoseOffset(SurfacePose, false);
        // Keep the first seat's HWND-local X, rather than recentering on
        // every movement. Right-edge mode derives from the live right edge.
        bool valid = CompanionWindowSurfaces.TryFollowPerchAnchor(
            sceneWindow, screen, Size, PoseHeight(SurfacePose),
            windowSeatLocalX, behaviorPreferences.CapriPerchWindowEdgeMode,
            offset, out Point next);
        if (!valid)
        {
            // During partial-offscreen move/resize, retain the current seat
            // and translate by observed HWND delta. Never snap to (0,0).
            next = windowSeatPreviousBounds == Rectangle.Empty
                ? Location : new Point(
                    Left + support.Left - windowSeatPreviousBounds.Left,
                    Top + support.Top - windowSeatPreviousBounds.Top);
        }
        windowSeatPreviousBounds = support;
        ConfirmPhysicsSupportPresent();
        if (!dragging && Location != next) Location = next;
        // Spatial Auto follows the current seated side, even if the
        // supporting window is resized around its original local anchor.
        if (sceneSeated && scenePose == "perch")
            lastFacingDirection = CapriPerchFacingPolicy.ResolveForWindowSeat(
                behaviorPreferences.CapriPerchWindowEdgeMode,
                behaviorPreferences.CapriPerchFacingMode,
                lastFacingDirection, support, next.X + Width / 2);
        return valid;
    }

    // Physics seats onto the closest crossed surface *above* the current
    // work-area floor: visible window, dock, or desktop Shell icon.
    private void TickCapriGravity(long now)
    {
        if (!CapriPhysicsActive || !Visible || closing || dragging ||
            motionMode == "static" || walk.Active || transit.Active ||
            dockExit.Active || sceneTeleportStartedAt >= 0 ||
            scenePose != "idle") return;
        if (!capriGravity.Falling) return;

        Screen screen = Screen.FromControl(this);
        int feet = Top + Height - 7;
        int floor = screen.WorkingArea.Bottom;
        int centerX = Left + Width / 2;
        // Use the visible torso span, not a single point in a mostly
        // transparent WinForms canvas. The foot anchor remains unchanged.
        var body = CapriLandingGeometry.VisibleBody(Bounds, avatarHeight);
        var horizontalBody = new Rectangle(body.Left, 0, body.Width, 1);
        int contactTolerance = capriGravity.RecentlyReleased(now) ? 56 : 12;
        if (feet >= floor)
        {
            SeatAtScreenFloor(screen, now);
            return;
        }
        int nextFeet = Math.Min(floor, capriGravity.NextFeet(now, feet));
        if (nextFeet <= feet) return;
        var options = new List<(int Y, string Kind, Point At,
            IntPtr Window, Rectangle Icon, Form? Overlay)>();
        int perchHeight = PoseHeight("perch");
        if (desktopAnimations?.HasClip("perch") == true)
        {
            if (CompanionWindowSurfaces.TryGravityPlacement(screen, Size,
                perchHeight, horizontalBody, feet, nextFeet,
                PoseOffset("perch", false),
                behaviorPreferences.WindowInset("perch"),
                out IntPtr window, out int top, out Point onWindow,
                startingTolerance: contactTolerance,
                edgeMode: behaviorPreferences.CapriPerchWindowEdgeMode,
                folderOffset: new Point(behaviorPreferences.CapriPerchFolderX,
                    behaviorPreferences.CapriPerchFolderY)))
                options.Add((top, "window", onWindow, window, Rectangle.Empty,null));

            if (dock is { Visible: true, IsDisposed: false } &&
                CapriLandingGeometry.CrossesTop(dock.Bounds,
                    horizontalBody, feet, nextFeet, contactTolerance) &&
                CapriLandingGeometry.TrySeat(dock.Bounds, screen.Bounds,
                    Size, perchHeight, centerX, out Point onDock))
                options.Add((dock.Top, "dock", onDock, IntPtr.Zero, Rectangle.Empty,null));

            foreach(var overlay in DockOverlaySeats())
                if(overlay.Bounds.IntersectsWith(screen.Bounds)&&
                    CapriLandingGeometry.CrossesTop(overlay.Bounds,horizontalBody,feet,nextFeet,contactTolerance)&&
                    CapriLandingGeometry.TrySeat(overlay.Bounds,screen.Bounds,Size,perchHeight,centerX,out Point onOverlay))
                    options.Add((overlay.Top,"overlay",onOverlay,IntPtr.Zero,Rectangle.Empty,overlay));

            // Explorer desktop folders/icons may sit in the upper rows.
            // On a fresh drag release, Capri's *form* bottom can be far
            // below the visible body. Use a larger bounded correction only
            // for desktop items; subsequent falling remains pixel-strict.
            int iconTolerance = capriGravity.RecentlyReleased(now)
                ? Math.Max(contactTolerance, Math.Min(avatarHeight, 185))
                : contactTolerance;
            if (CompanionDesktopIconSurfaces.TryCrossing(screen, horizontalBody,
                feet, nextFeet, now, out Rectangle iconBounds,
                startingTolerance: iconTolerance) &&
                CompanionWindowSurfaces.DesktopIconExposed(screen, iconBounds) &&
                CapriLandingGeometry.TrySeat(iconBounds, screen.Bounds,
                    Size, perchHeight,
                    centerX + behaviorPreferences.CapriPerchIconX,
                    out Point onIcon))
            {
                onIcon.Offset(0, behaviorPreferences.CapriPerchIconY);
                options.Add((iconBounds.Top, "icon", onIcon,
                    IntPtr.Zero, iconBounds,null));
            }

            var work = screen.WorkingArea;
            if (work.Bottom < screen.Bounds.Bottom &&
                CapriLandingGeometry.CrossesTop(Rectangle.FromLTRB(work.Left,
                    work.Bottom, work.Right, screen.Bounds.Bottom),
                    horizontalBody, feet, nextFeet, contactTolerance) &&
                CompanionWindowSurfaces.TryTaskbar(screen, Size, perchHeight,
                    out Point onTaskbar, Location, offset: PoseOffset("perch", true)))
                options.Add((work.Bottom, "taskbar", onTaskbar,
                    IntPtr.Zero, Rectangle.Empty,null));
        }
        if (options.Count > 0)
        {
            // For a fresh release, near-missed ledges above Capri's feet
            // are eligible too: choose the NEAREST contact rather than
            // jumping to an unrelated higher window in the same sweep.
            options.Sort((a, b) =>
                Math.Abs(a.Y - feet).CompareTo(Math.Abs(b.Y - feet)));
            var selected = options[0];
            capriGravity.Land();
            SetScenePose("perch", seated: true, window: selected.Window,
                target: selected.At, onTaskbar: selected.Kind == "taskbar",
                onDock: selected.Kind is "dock" or "overlay", physicsLanding:true);
            if (sceneSeated)
            {
                if(selected.Overlay is Form overlay)SetOverlaySeat(overlay,now);
                else MarkPhysicsSeat(now);
                if (sceneOnDock && DockSeatSupport is { Visible: true, IsDisposed: false } seatSupport)
                {
                    dockSeatLocalX = CapriDockSeatPolicy.LocalCenterX(
                        seatSupport.Bounds, Location, Width);
                    dockSeatPreviousBounds = seatSupport.Bounds;
                    dockSeatLastMovedAt = -1;
                }
                sceneIconBounds = selected.Kind == "icon" ?
                    selected.Icon : Rectangle.Empty;
                nextSurfaceCheck = now + 140;
                EnsureTopmost(force: true);
            }
            return;
        }
        Location = new Point(Left, Top + nextFeet - feet);
        if (nextFeet == floor) SeatAtScreenFloor(screen, now);
    }

    private void SeatAtScreenFloor(Screen screen, long now)
    {
        if (desktopAnimations?.HasClip("perch") != true)
        {
            capriGravity.Land();
            return;
        }
        Point landing;
        bool taskbar = CompanionWindowSurfaces.TryTaskbar(screen, Size,
            PoseHeight("perch"), out landing, Location,
            offset: PoseOffset("perch", true));
        if (!taskbar &&
            !CapriLandingGeometry.TrySeat(
                new Rectangle(screen.Bounds.Left, screen.WorkingArea.Bottom,
                    screen.Bounds.Width, 32), screen.Bounds, Size,
                PoseHeight("perch"), Left + Width / 2, out landing))
        {
            capriGravity.Land();
            return;
        }
        capriGravity.Land();
        SetScenePose("perch", seated: true, target: landing,
            onTaskbar: taskbar, physicsLanding:true);
        if (sceneSeated)
        {
            MarkPhysicsSeat(now);
            EnsureTopmost(force: true);
        }
    }

    // Auto surface mode faces into the active monitor, not toward the
    // last walk direction. The dock calls this after every move/resize;
    // taskbar and settings call it when the seated position changes.
    private void UpdateScreenSurfaceFacing()
    {
        if (packId != "capri-desktop" || !sceneSeated || scenePose != "perch" ||
            sceneWindow != IntPtr.Zero || (!sceneOnTaskbar && !sceneOnDock))
            return;
        Rectangle monitor;
        int mode;
        if (sceneOnDock && DockSeatSupport is { Visible: true, IsDisposed: false } seatSupport)
        {
            monitor = Screen.FromRectangle(seatSupport.Bounds).Bounds;
            mode = behaviorPreferences.CapriPerchDockFacingMode;
        }
        else if (sceneOnTaskbar)
        {
            monitor = Screen.FromRectangle(Bounds).Bounds;
            mode = behaviorPreferences.CapriPerchTaskbarFacingMode;
        }
        else return;
        int next = CapriPerchFacingPolicy.ResolveForScreenSeat(
            mode, monitor, Left + Width / 2, lastFacingDirection);
        if (next == lastFacingDirection) return;
        lastFacingDirection = next;
        Invalidate();
    }

    private bool FollowDockSeat()
    {
        if (exclusiveFace || !CapriPhysicsActive || !sceneSeated || !sceneOnDock ||
            dragging || closing || DockSeatSupport is not { Visible: true, IsDisposed: false } seatSupport)
            return false;
        Rectangle support = seatSupport.Bounds;
        if (support.Width <= 0 || support.Height <= 0) return false;
        if (CapriSeatStabilityPolicy.WindowGeometryChanged(
                dockSeatPreviousBounds, support))
            dockSeatLastMovedAt = Environment.TickCount64;
        var screen = Screen.FromControl(seatSupport);
        bool valid = CapriDockSeatPolicy.TryFollow(support, screen.Bounds,
            Size, PoseHeight("perch"), dockSeatLocalX, out Point following);
        if (!valid)
            following = CapriDockSeatPolicy.Translate(
                Location, dockSeatPreviousBounds, support);
        dockSeatPreviousBounds = support;
        if (Location != following) Location = following;
        UpdateScreenSurfaceFacing();
        ConfirmPhysicsSupportPresent();
        return true;
    }

    private void TickNonWindowRest(long now)
    {
        if (!CapriPhysicsActive || dragging || !sceneSeated ||
            sceneWindow != IntPtr.Zero || now < nextSurfaceCheck) return;
        nextSurfaceCheck = now + 180;
        // A different app obscuring Capri makes her float in front
        // immediately; no timer, no hiding of the sprite.
        if(sceneOnDock&&dockSeatOverlay is { } overlay)
        {
            if(overlay.IsDisposed||!overlay.Visible){FloatAfterObstruction(now);return;}
        }
        bool desktopCovered = dockSeatOverlay!=null?CurrentSeatObstructed():DesktopRestObstructed();
        if (sceneOnDock && CapriDockSeatPolicy.RecentlyMoved(dockSeatLastMovedAt, now))
        {
            // Activating/dragging our own dock must not dislodge a stable
            // Capri perch when the moving dock temporarily crosses an app.
            physicsSeatPreviousOverlap = desktopCovered;
        }
        else if (NewlyCoveredPhysicsSeat(now, desktopCovered))
        {
            FloatAfterObstruction(now);
            return;
        }
        if (sceneOnDock && !FollowDockSeat() &&
            ConfirmPhysicsSupportLost(now))
            FloatAfterObstruction(now);
        else if (sceneOnTaskbar)
            UpdateScreenSurfaceFacing();
        else if (!sceneIconBounds.IsEmpty)
        {
            if (!CompanionDesktopIconSurfaces.StillPresent(sceneIconBounds, now))
            {
                if (ConfirmPhysicsSupportLost(now)) FloatAfterObstruction(now);
            }
            else ConfirmPhysicsSupportPresent();
        }
    }

    private void TickRestBlink(long now)
    {
        bool allowed = CurrentMusicEnjoyment().Length==0 && companionEnabled && CapriPhysicsActive &&
            behaviorPreferences.EnableBlink && sceneSeated &&
            scenePose is ("perch" or "laydown") &&
            Visible && !closing && !dragging && !capriGravity.Falling &&
            !walk.Active && !transit.Active && !dockExit.Active &&
            sceneTeleportStartedAt < 0 && voicePhase == "idle" &&
            settingsPanel?.Visible != true && chatPanel?.Visible != true &&
            desktopAnimations != null &&
            desktopAnimations.HasClip(scenePose == "perch"
                ? "perch_blink" : "laydown_blink");
        if (!allowed)
        {
            nextRestBlinkAt = long.MaxValue;
            restBlinkStartedAt = -1;
            return;
        }
        // Eight native blink frames at 30 FPS occupy ~267 ms. End before
        // the nonlooping sprite returns false and exposes a fallback frame.
        if (restBlinkStartedAt >= 0 && now - restBlinkStartedAt >= 260)
        {
            restBlinkStartedAt = -1;
            UpdateAnimationCadence();
        }
        if (nextRestBlinkAt == long.MaxValue)
            nextRestBlinkAt = now + CompanionScenePolicy.NextGlitchDelayMs(
                7, sceneRandom.NextDouble());
        if (now < nextRestBlinkAt || restBlinkStartedAt >= 0) return;
        nextRestBlinkAt = now + CompanionScenePolicy.NextGlitchDelayMs(
            7, sceneRandom.NextDouble());
        if (microGlitchStartedAt >= 0) return;
        restBlinkStartedAt = now;
        UpdateAnimationCadence();
        Invalidate();
    }

    private void TickMicroGlitch(long now)
    {
        if(CurrentMusicEnjoyment().Length>0)
        {
            microGlitchStartedAt=-1;microGlitchClip="";
            nextMicroGlitchAt=long.MaxValue;
            return;
        }
        const long durationMs = 670; // all selected native strips last ~2/3 sec
        if (microGlitchStartedAt >= 0 &&
            now - microGlitchStartedAt >= durationMs)
        {
            microGlitchStartedAt = -1;
            microGlitchClip = "";
            UpdateAnimationCadence();
        }
        bool poseAllowed =
            (scenePose == "idle" && !capriGravity.Falling) ||
            ((scenePose is "perch" or "laydown") && sceneSeated);
        bool canPlay = companionEnabled && CapriPhysicsActive &&
            (behaviorPreferences.CapriMicroGlitchEnabled ||
             (behaviorPreferences.SceneRandomEvents &&
              (behaviorPreferences.SceneIdleGlitchEnabled ||
               behaviorPreferences.SceneWeightGlitch > 0))) && Visible &&
            !closing && !dragging && !walk.Active && !transit.Active &&
            !dockExit.Active && voicePhase == "idle" &&
            motionMode != "static" && sceneTeleportStartedAt < 0 &&
            settingsPanel?.Visible != true &&
            chatPanel?.Visible != true && poseAllowed;
        if (!canPlay)
        {
            microGlitchStartedAt = -1;
            microGlitchClip = "";
            nextMicroGlitchAt = long.MaxValue;
            return;
        }
        // The random-event glitch uses the same overlay state even when
        // independent micro glitch is disabled. Do not schedule micro rolls.
        if (!behaviorPreferences.CapriMicroGlitchEnabled)
        {
            nextMicroGlitchAt = long.MaxValue;
            return;
        }
        if (nextMicroGlitchAt == long.MaxValue)
            nextMicroGlitchAt = now + CompanionScenePolicy.NextGlitchDelayMs(
                behaviorPreferences.CapriMicroGlitchSeconds,
                sceneRandom.NextDouble());
        if (now < nextMicroGlitchAt || microGlitchStartedAt >= 0) return;
        nextMicroGlitchAt = now + CompanionScenePolicy.NextGlitchDelayMs(
            behaviorPreferences.CapriMicroGlitchSeconds,
            sceneRandom.NextDouble());

        // The master chance gates all effects; each native clip then has
        // its own independent 0-100% roll. No SetScenePose/StopScene here.
        if (!CompanionScenePolicy.Chance(
            behaviorPreferences.CapriMicroGlitchChance,
            sceneRandom.NextDouble())) return;
        string selected = CapriMicroGlitchPolicy.SelectClip(
            scenePose, capriGravity.Floating, behaviorPreferences,
            sceneRandom.NextDouble(), sceneRandom.NextDouble());
        if (desktopAnimations == null) return;
        selected = CapriMicroGlitchPolicy.Fallback(
            selected, desktopAnimations.HasClip);
        if (selected.Length == 0) return;
        if (scenePose is "perch" or "laydown")
            selected = CapriPerchFacingPolicy.SourceClip(
                selected, lastFacingDirection, desktopAnimations.HasClip);
        else selected = CapriPerchFacingPolicy.SourceStandingGlitch(
            selected, lastFacingDirection, desktopAnimations.HasClip);
        if (!desktopAnimations.HasClip(selected)) return;

        microGlitchClip = selected;
        microGlitchStartedAt = now;
        UpdateAnimationCadence();
        Invalidate();
    }

    private void TickScene(long now)
    {
        GuardMischiefAvatarRoute();
        if(aceBodyPlan!=null && aceStepState=="route" && (!AcePlanSafe() || !AceTargetStillValid())) CancelAcePlan("ROUTE_GUARD",true);
        if(actualMotionStarted>=0 && actualMotionMode==CapriMischiefMode.Body) return;
        // Rejection owns only the avatar transition. Recheck before moving it.
        if (patEscape && !CanPresentPatReaction(allowOwnVoice: true)) ClearPatReaction();
        if (TickDropRest(now)) return;
        if (sceneTeleportStartedAt >= 0)
        {
            if ((voicePhase != "idle" && !(patEscape && PatOwnVoice)) || closing || !Visible ||
                motionMode == "static" || transit.Active)
                CancelSceneTeleport();
        }
        if (sceneTeleportStartedAt >= 0)
        {
            long elapsed = Math.Max(0, now - sceneTeleportStartedAt);
            int duration = Math.Max(1, sceneTeleportDurationMs);
            float progress = Math.Clamp(elapsed / (float)duration, 0f, 1f);
            if (progress >= .5f && !sceneTeleportMoved)
            {
                Opacity = 0;
                Location = sceneTeleportDestination;
                lastFacingDirection = sceneAfterFacing;
                sceneTeleportMoved = true;
            }
            bool nativeLeaving = sceneSurfaceLeaveClip.Length > 0 &&
                progress < CapriSurfaceTeleportPolicy.LeaveEnd;
            bool nativeArriving = sceneSurfaceArriveClip.Length > 0 &&
                progress >= CapriSurfaceTeleportPolicy.ArriveStart;
            if (nativeLeaving || nativeArriving)
            {
                // Native pose-specific sprite stays visible during its own
                // phase; the procedural overlay continues independently.
                Opacity = 1;
            }
            else if (sceneTeleportStyle == "capri-ribbons")
            {
                // Body and ribbon overlay share one timeline: gather hides
                // Capri, travel stays hidden, reform reveals her again.
                float alpha = progress < .20f
                    ? 1f - CapriRibbonsFx.Smooth(progress / .20f)
                    : progress < CapriRibbonsFx.Arrival
                        ? 0f
                        : CapriRibbonsFx.Smooth(
                            (progress - CapriRibbonsFx.Arrival) /
                            (1f - CapriRibbonsFx.Arrival));
                Opacity = Math.Clamp(alpha, 0.0, 1.0);
            }
            else if (sceneTeleportStyle == "off")
            {
                Opacity = 1;
            }
            else if (sceneSurfaceLeaveClip.Length > 0 && progress < .5f)
            {
                // No standing-idle flash between native leave and the warp.
                Opacity = progress < CapriSurfaceTeleportPolicy.LeaveEnd
                    ? 1f - CapriRibbonsFx.Smooth(
                        CapriSurfaceTeleportPolicy.Phase(progress, false))
                    : 0f;
            }
            else if (sceneSurfaceArriveClip.Length > 0 && progress >= .5f)
            {
                // Keep the destination hidden until its native reform clip
                // is ready; otherwise the upright idle sheet would show
                // briefly between the warp and a seated arrival.
                Opacity = progress < CapriSurfaceTeleportPolicy.ArriveStart
                    ? 0f : CapriRibbonsFx.Smooth(
                        CapriSurfaceTeleportPolicy.Phase(progress, true));
            }
            else if (progress < .5f)
            {
                // Native leave owns the artist's visual; non-native fades.
                float outT = progress * 2f;
                Opacity = sceneTeleportNative ? 1 :
                    Math.Clamp(1 - outT * outT * (3 - 2 * outT),
                        .02f, 1f);
            }
            else if (sceneTeleportArrive)
            {
                // Manually-triggered teleport may display the artist's
                // arrive frames, accelerated to the recall time budget.
                Opacity = 1;
            }
            else
            {
                // Ambient teleport skips arrive and fades straight into
                // idle/perch/sleep at its destination.
                float inT = (progress - .5f) * 2f;
                Opacity = Math.Clamp(inT * inT * (3 - 2 * inT),
                    .02f, 1f);
            }
            if (sceneTeleportOverlay is { } fx &&
                !fx.SetProgress(progress))
            {
                fx.Hide();
                fx.Dispose();
                sceneTeleportOverlay = null;
            }
            if (progress >= 1f)
            {
                if (!sceneTeleportMoved)
                {
                    Opacity = 0;
                    Location = sceneTeleportDestination;
                    lastFacingDirection = sceneAfterFacing;
                }
                if(aceBodyPlan!=null && aceStepState=="route" && aceRouteToken==sceneTeleportStartedAt) aceRouteCompleted=aceRouteToken;
                string next = sceneAfterTeleport;
                bool wasAmbient = sceneTeleportAmbient;
                bool floatAfter = sceneAfterFloating;
                // Recheck the attached window at landing; never sit on a
                // vanished/minimized target. A valid taskbar uses legacy geometry.
                if (patEscape && next == "perch" && sceneAfterWindow != IntPtr.Zero &&
                    (!CompanionWindowSurfaces.AttachedWindowExists(sceneAfterWindow) ||
                     CompanionWindowSurfaces.AttachedWindowMinimized(sceneAfterWindow) ||
                     !CompanionWindowSurfaces.EscapePerchAllowed(sceneAfterWindow,
                         Screen.FromPoint(new Point(Left + Width / 2, Top + Height / 2)),
                         Math.Max(48, PoseHeight("perch") / 3))))
                {
                    next = "idle";
                    floatAfter = true;
                    var work = Screen.FromControl(this).WorkingArea;
                    Location = new Point(Math.Clamp(Left, work.Left, Math.Max(work.Left, work.Right - Width)),
                        Math.Clamp(Top, work.Top, Math.Max(work.Top, work.Bottom - Height)));
                }
                CancelSceneTeleport();
                PlayCapriSfx("teleport-appear");
                if (floatAfter && CapriPhysicsActive)
                {
                    capriGravity.LockFloating();
                    UpdateAnimationCadence();
                    Invalidate();
                }
                else if (next is "perch" or "laydown")
                    SetScenePose(next, seated: true,
                        window: sceneAfterWindow, ambient: wasAmbient,
                        onTaskbar: sceneAfterTaskbar);
                else if (next is "sleep" or "dance" or "glitch")
                    SetScenePose(next, ambient: wasAmbient);
                else
                {
                    UpdateAnimationCadence();
                    Invalidate();
                }
            }
        }

        if (WindowRest && now >= nextWindowCheck)
        {
            // Balanced desktop mode already paints at 30 FPS. Follow the
            // HWND at that rate instead of lagging 120 ms behind a live drag.
            nextWindowCheck = now + (CapriPhysicsActive ? 33 : 120);
            if (CapriSeatStabilityPolicy.ReleaseOnMinimize(
                    CompanionWindowSurfaces.AttachedWindowMinimized(sceneWindow)) &&
                CapriPhysicsActive && !dragging)
            {
                ReleaseMinimizedWindowSeat(now);
            }
            else if (!dragging && CompanionWindowSurfaces.AttachedWindowFillsDisplay(sceneWindow))
            {
                // Unlike a temporarily off-screen moving window, a confirmed
                // maximized/fullscreen support must not retain a perched avatar.
                if (CapriPhysicsActive)
                {
                    FloatAfterObstruction(now);
                    var work = Screen.FromControl(this).WorkingArea;
                    Location = new Point(Math.Clamp(Left, work.Left, Math.Max(work.Left, work.Right - Width)),
                        Math.Clamp(Top, work.Top, Math.Max(work.Top, work.Bottom - Height)));
                }
                else StopScene(true);
            }
            else if (!CompanionWindowSurfaces.AttachedWindowExists(sceneWindow))
            {
                if (!CapriPhysicsActive || ConfirmAttachedWindowLost(now))
                {
                    StopScene(!CapriPhysicsActive);
                    if (CapriPhysicsActive) capriGravity.BeginFall(now);
                }
            }
            else if (CompanionWindowSurfaces.TryBounds(sceneWindow, out var support))
            {
                var screen = Screen.FromRectangle(support);
                bool valid = UpdateAttachedWindowPosition(support);
                if (CapriPhysicsActive && !dragging)
                {
                    var occluders = CompanionWindowSurfaces.RestOcclusionRects(
                        sceneWindow, Bounds);
                    bool blocked = CapriLandingGeometry.MeaningfullyCovered(
                        PhysicsBodyLocal, occluders);
                    if (CapriSeatStabilityPolicy.IgnoreOcclusionDuringWindowMove(
                            windowSeatLastMovedAt, now) ||
                        CompanionWindowSurfaces.ForegroundHandle() == sceneWindow)
                    {
                        // A window changing position/size may cross other
                        // app windows. This is not a NEW obscuring app, and
                        // must never convert a valid perch into idle/float.
                        physicsSeatPreviousOverlap = blocked;
                        ApplyRestOcclusion(Array.Empty<Rectangle>(), false, now);
                    }
                    else if (NewlyCoveredPhysicsSeat(now, blocked))
                        FloatAfterObstruction(now);
                    else
                        ApplyRestOcclusion(Array.Empty<Rectangle>(), false, now);
                }
                else if (dragging) SetRestVisualSuppressed(false, now);
                else if (!valid || CompanionWindowSurfaces.ForegroundCoversRest(sceneWindow, screen, Bounds))
                    SetRestVisualSuppressed(true, now);
                else
                {
                    Rectangle[] clips = CompanionWindowSurfaces.RestOcclusionRects(sceneWindow, Bounds);
                    // Legacy seated clipping for non-physics character modes.
                    var visibleParts = Screen.AllScreens
                        .Select(monitor => CompanionScenePolicy.LocalOcclusion(Bounds, monitor.Bounds))
                        .Where(part => !part.IsEmpty).ToArray();
                    bool fullyCovered = visibleParts.Length != 0 &&
                        visibleParts.All(part => CompanionScenePolicy.FullyCovered(part, clips));
                    ApplyRestOcclusion(clips, fullyCovered, now);
                }
            }
            else if (CapriPhysicsActive && !dragging)
            {
                // Delay transient shell/window visibility failures.
                if (ConfirmAttachedWindowLost(now))
                {
                    StopScene(false);
                    capriGravity.BeginFall(now);
                }
            }
            else SetRestVisualSuppressed(!dragging, now);
        }
        TickNonWindowRest(now);
        if (restOcclusionPaused)
        {
            if (WindowRest && !dragging) return;
            SetRestVisualSuppressed(false, now);
        }
        if (scenePose != "idle" && !dragging)
        {
            if (scenePoseUntil >= 0 && now >= scenePoseUntil &&
                settingsPanel?.Visible != true)
                StopScene(true);
            else if (scenePose == "wake" &&
                     now - scenePoseStartedAt >= 867)
            {
                if (sceneSeated)
                {
                    var overlay=dockSeatOverlay;
                    SetScenePose("perch", seated: true, window: sceneWindow, onTaskbar: sceneOnTaskbar,onDock:sceneOnDock);
                    if(overlay is {Visible:true,IsDisposed:false}&&sceneSeated)SetOverlaySeat(overlay,now);
                }
                else StopScene();
            }
            else if (scenePose == "glitch" &&
                     now - scenePoseStartedAt >= 667)
            {
                if (sceneResumePose is "perch" or "laydown")
                {
                    scenePose = sceneResumePose;
                    scenePoseUntil = sceneResumeUntil;
                    scenePoseAmbient = sceneResumeAmbient;
                    scenePoseStartedAt = now;
                    sceneResumePose = null;
                    if (scenePoseUntil >= 0 && now >= scenePoseUntil)
                        StopScene(true);
                    else { UpdateAnimationCadence(); Invalidate(); }
                }
                else StopScene();
            }
        }

        // V7 cosmetic glitch is separate from large random emotes:
        // it never calls SetScenePose and cannot break a physics seat.
        TickMicroGlitch(now);
        TickRestBlink(now);
        if (!companionEnabled ||
            !behaviorPreferences.SceneRandomEvents)
        {
            nextSceneAt = nextIdleGlitchAt =
                nextRandomMoveAt = nextRandomTurnAt = long.MaxValue;
            return;
        }
        if (behaviorPreferences.SceneIdleGlitchEnabled && CurrentMusicEnjoyment().Length==0)
        {
            if (nextIdleGlitchAt == long.MaxValue)
                nextIdleGlitchAt = now +
                    CompanionScenePolicy.NextGlitchDelayMs(
                        behaviorPreferences.SceneIdleGlitchSeconds,
                        sceneRandom.NextDouble());
            if (now >= nextIdleGlitchAt)
            {
                nextIdleGlitchAt = now +
                    CompanionScenePolicy.NextGlitchDelayMs(
                        behaviorPreferences.SceneIdleGlitchSeconds,
                        sceneRandom.NextDouble());
                // Keep a seated/lying pose and return to it after a
                // genuine matching source-art glitch. No upright glitch
                // sprite is shown while the character is lying down.
                bool idle = CanStartAmbient();
                bool rested = behaviorPreferences.SceneRandomEvents &&
                    packId == "capri-desktop" &&
                    voicePhase == "idle" && Visible && !closing &&
                    !dragging && !walk.Active && motionMode != "static" &&
                    !transit.Active && sceneTeleportStartedAt < 0 &&
                    settingsPanel?.Visible != true &&
                    chatPanel?.Visible != true &&
                    scenePose is ("perch" or "laydown");
                // All glitch schedulers share the same weighted native
                // selector: regular perch/laydown glitch can no longer be
                // starved by a blink-only ambient timer.
                if ((idle || rested) && desktopAnimations != null &&
                    microGlitchStartedAt < 0 &&
                    CompanionScenePolicy.Chance(behaviorPreferences.SceneGlitchChance,
                        sceneRandom.NextDouble()))
                {
                    string selected = CapriMicroGlitchPolicy.SelectClip(
                        scenePose, capriGravity.Floating, behaviorPreferences,
                        sceneRandom.NextDouble(), sceneRandom.NextDouble());
                    selected = CapriMicroGlitchPolicy.Fallback(
                        selected, desktopAnimations.HasClip);
                    if (selected.Length > 0)
                    {
                        microGlitchClip = sceneSeated
                            ? CapriPerchFacingPolicy.SourceClip(
                                selected, lastFacingDirection, desktopAnimations.HasClip)
                            : CapriPerchFacingPolicy.SourceStandingGlitch(
                                selected, lastFacingDirection, desktopAnimations.HasClip);
                        if (desktopAnimations.HasClip(microGlitchClip))
                        {
                            microGlitchStartedAt = now;
                            UpdateAnimationCadence();
                            Invalidate();
                        }
                    }
                }
            }
        }
        else nextIdleGlitchAt = long.MaxValue;

        if (behaviorPreferences.SceneRandomMovement && !stayWalking)
        {
            if (nextRandomMoveAt == long.MaxValue)
                nextRandomMoveAt = now +
                    CompanionScenePolicy.NextMoveDelayRangeMs(
                        behaviorPreferences.SceneMoveMinIntervalSeconds,
                        behaviorPreferences.SceneMoveIntervalSeconds,
                        sceneRandom.NextDouble());
            if (now >= nextRandomMoveAt)
            {
                nextRandomMoveAt = now +
                    CompanionScenePolicy.NextMoveDelayRangeMs(
                        behaviorPreferences.SceneMoveMinIntervalSeconds,
                        behaviorPreferences.SceneMoveIntervalSeconds,
                        sceneRandom.NextDouble());
                if (CompanionScenePolicy.Chance(behaviorPreferences.SceneMoveChance, sceneRandom.NextDouble()) &&
                    StartRandomSceneMove(now)) return;
            }
        }
        else nextRandomMoveAt = long.MaxValue;

        if (behaviorPreferences.SceneRandomTurn)
        {
            if (nextRandomTurnAt == long.MaxValue)
                nextRandomTurnAt = now +
                    CompanionScenePolicy.NextTurnDelayMs(
                        behaviorPreferences.SceneTurnIntervalSeconds,
                        sceneRandom.NextDouble());
            if (now >= nextRandomTurnAt)
            {
                nextRandomTurnAt = now +
                    CompanionScenePolicy.NextTurnDelayMs(
                        behaviorPreferences.SceneTurnIntervalSeconds,
                        sceneRandom.NextDouble());
                if (CanStartAmbient() && CapriPhysicsActive &&
                    capriGravity.Floating && !capriGravity.Falling &&
                    !sceneSeated && microGlitchStartedAt < 0 &&
                    restBlinkStartedAt < 0 && CompanionScenePolicy.Chance(
                    behaviorPreferences.SceneTurnChance, sceneRandom.NextDouble()))
                {
                    // Change pose direction only. No walk or teleport.
                    lastFacingDirection = -lastFacingDirection;
                    Invalidate();
                    return;
                }
            }
        }
        else nextRandomTurnAt = long.MaxValue;

        if (nextSceneAt == long.MaxValue)
            nextSceneAt = now + CompanionScenePolicy.NextAmbientDelayMs(
                behaviorPreferences.SceneIntervalSeconds,
                sceneRandom.NextDouble());
        if (now < nextSceneAt) return;
        nextSceneAt = now + CompanionScenePolicy.NextAmbientDelayMs(
            behaviorPreferences.SceneIntervalSeconds,
            sceneRandom.NextDouble());
        bool freeIdle = CanStartAmbient();
        if (!freeIdle && !CanStartAmbientTeleport()) return;
        var p = behaviorPreferences;
        string choice = CompanionScenePolicy.Weighted(sceneRandom.NextDouble(),
            ("idle", p.SceneWeightIdle),
            ("glitch", freeIdle && desktopAnimations?.HasClip("idle_blink_glitch") == true ? p.SceneWeightGlitch : 0),
            ("dance", freeIdle && desktopAnimations?.HasClip("dance") == true ? p.SceneWeightDance : 0),
            ("sleep", freeIdle && desktopAnimations?.HasClip("sleep") == true ? p.SceneWeightSleep : 0),
            ("perch", !stayTeleport && desktopAnimations?.HasClip("perch") == true ? p.SceneWeightPerch : 0),
            ("laydown", !stayTeleport && desktopAnimations?.HasClip("laydown") == true ? p.SceneWeightLaydown : 0),
            ("teleport", !stayTeleport && p.SceneRandomTeleport ? p.SceneWeightTeleport : 0));
        switch (choice)
        {
            case "glitch":
                // Random idle glitch should never reset an active floating lock.
                if (microGlitchStartedAt < 0)
                {
                    microGlitchClip = CapriPerchFacingPolicy.SourceStandingGlitch(
                        "idle_blink_glitch", lastFacingDirection,
                        desktopAnimations!.HasClip);
                    microGlitchStartedAt = now;
                    UpdateAnimationCadence();
                    Invalidate();
                }
                break;
            case "dance": SetScenePose("dance", ambient: true); break;
            case "sleep": SetScenePose("sleep", ambient: true); break;
            case "perch":
            {
                if (stayTeleport) break; // no random relocations
                var monitors = Screen.AllScreens;
                if (monitors.Length == 0) break;
                int idx = CapriRandomTeleportPolicy.MonitorIndex(
                    monitors.Length, Array.FindIndex(monitors,
                        candidate => candidate.DeviceName ==
                            Screen.FromControl(this).DeviceName),
                    p.SceneTeleportAllMonitors, sceneRandom.Next());
                var screen = monitors[idx];
                IntPtr targetWindow = IntPtr.Zero;
                Point target = Point.Empty;
                bool found = TryRandomRestTarget(screen, "perch", out targetWindow, out target);
                if (found) BeginRandomSceneTeleport(ambient: true,
                    fixedDestination: target, fixedPose: "perch",
                    fixedWindow: targetWindow,
                    fixedTaskbar: targetWindow == IntPtr.Zero);
                break;
            }
            case "laydown":
            {
                if (stayTeleport) break;
                if (desktopAnimations?.HasClip("laydown") != true) break;
                var monitors = Screen.AllScreens;
                if (monitors.Length == 0) break;
                int idx = CapriRandomTeleportPolicy.MonitorIndex(
                    monitors.Length, Array.FindIndex(monitors,
                        candidate => candidate.DeviceName ==
                            Screen.FromControl(this).DeviceName),
                    p.SceneTeleportAllMonitors, sceneRandom.Next());
                var screen = monitors[idx];
                IntPtr targetWindow = IntPtr.Zero;
                Point target = Point.Empty;
                bool found = TryRandomRestTarget(screen, "laydown", out targetWindow, out target);
                if (found) BeginRandomSceneTeleport(ambient: true,
                    fixedDestination: target, fixedPose: "laydown",
                    fixedWindow: targetWindow,
                    fixedTaskbar: targetWindow == IntPtr.Zero);
                break;
            }
            case "teleport": if (!stayTeleport)
                BeginRandomSceneTeleport(ambient: true); break;
        }
    }

    private void SummonAvatar()
    {
        if (closing) return;
        mischief.Cancel(Environment.TickCount64,"recall");
        if(exclusiveFace) { RequestBodyMode(); return; }
        if (restVisualSuppressed)
        {
            RecallAvatar();
            RefreshDock();
            return;
        }
        if (transit.Active)
        {
            var stage = transit.Current;
            CancelDockHide();
            if (stage is DockTransitSequence.Stage.DismissOut or
                DockTransitSequence.Stage.RecallOut)
                RecallAvatar();
        }
        else if (!Visible)
            RecallAvatar();
        else if (sceneOnDock && sceneSeated && dockSeatOverlay==null)
            // Perched above our own dock is already "home"; clicking its
            // summon button must hide Capri, not recall her repeatedly.
            BeginDockHide(recall: false);
        else if (dockPrefs.SummonMode == "recall-hide" &&
            (Math.Abs(Left - HomeLocation().X) > 8 ||
             Math.Abs(Top - HomeLocation().Y) > 8))
            BeginDockHide(recall: true);
        else
            BeginDockHide(recall: false);
        RefreshDock();
    }

    private void BeginDockHide(bool recall = false)
    {
        if(exclusiveFace) { PlayCapriSfx("avatar-vanish"); StopLiveFace("dock-hide"); Hide(); StopScene(false); RefreshDock(); return; }
        // Capture native surface departure BEFORE StopScene clears the pose.
        // This also handles recall from a window or taskbar seat.
        string leavingPose = sceneSeated && scenePose is ("perch" or "laydown")
            ? scenePose : "";
        int leavingFacing = lastFacingDirection;
        // Preserve any seated/lying surface until the outbound animation
        // completes. Clearing a window seat here caused its leave art to
        // render at HomeLocation instead of on the departing surface.
        if (!sceneSeated) StopScene();
        StopWalk();
        if (!Visible || transit.Active || closing) return;
        PlayCapriSfx("avatar-vanish");
        var action = recall ? "recall" : "hide";
        var style = DockTransitPolicy.Style(behaviorPreferences, packId, action);
        bool enabled = style != "off" && motionMode != "static" &&
            voicePhase == "idle" &&
            (packId != "capri-desktop" || behaviorPreferences.AnimateDockExit);
        if (!enabled)
        {
            if (recall && quickRecallHidePending)
            {
                // Same action, but Static/off/active voice cannot animate.
                Hide();
                StopScene(false);
                Opacity = 0;
                Location = HomeLocation();
                Opacity = 1;
                quickRecallHidePending = false;
                SaveVisualPreferences();
                RefreshDock();
            }
            else if (recall) RecallAvatar(); // relocate without idle flash
            else
            {
                Hide();
                StopScene(false);
                Opacity = 1.0;
                RefreshDock();
            }
            return;
        }
        dockSurfaceLeaveClip = desktopAnimations != null
            ? CapriSurfaceTeleportPolicy.Leave(
                leavingPose, desktopAnimations.HasClip) : "";
        dockSurfaceLeaveFacing = leavingFacing;
        int duration = DockTransitPolicy.DurationForStyle(
            style, behaviorPreferences.TransitSpeed, motionMode,
            behaviorPreferences.TransitCustomDurationMs);
        if (dockSurfaceLeaveClip.Length > 0) duration = Math.Max(duration, 560);
        bool classicLeave = style != "capri-ribbons" &&
            DockTransitPolicy.UseClassicLeave(
            behaviorPreferences.TransitSpeed, motionMode,
            behaviorPreferences.TransitCustomDurationMs) &&
            packId == "capri-desktop" &&
            behaviorPreferences.CapriDesktopPose == CapriPoseFamily.Classic &&
            desktopAnimations?.HasClassicLeave == true;
        if (classicLeave)
        {
            duration = Math.Max(duration, motionMode == "eco"
                ? CapriDockTransition.ClassicEcoMs
                : CapriDockTransition.ClassicMs);
            dockExit.Start(packId, behaviorPreferences.CapriDesktopPose,
                motionMode, voicePhase, true, Environment.TickCount64,
                duration);
        }
        else
            dockExit.Cancel(); // Modern + other models use same-body opacity.

        long now = Environment.TickCount64;
        transit.Start(recall ? DockTransitSequence.Stage.RecallOut :
            DockTransitSequence.Stage.DismissOut, now, duration);
        behavior.ClearReaction();
        reactionStartedAt = introStartedAt = -1;
        Opacity = 1.0;
        StartTransitOverlay(style, towardsDock: true);
        UpdateAnimationCadence();
        Invalidate();
    }

    private void CompleteDockTransit()
    {
        if (!transit.Active) return;
        var stage = transit.Current;
        transit.Cancel();
        dockExit.Cancel();
        CloseTransitOverlay();
        dockSurfaceLeaveClip = "";
        dockSurfaceArriveClip = "";
        if (stage == DockTransitSequence.Stage.DismissOut)
        {
            Hide();
            StopScene(false);
            Opacity = 1.0;
        }
        else if (stage == DockTransitSequence.Stage.RecallOut)
        {
            Hide();
            StopScene(false);
            Opacity = 1.0;
            if (quickRecallHidePending)
            {
                // Right-click recall ends hidden. Never repaint an old
                // idle pose while jumping back to the hidden dock home.
                Opacity = 0;
                Location = HomeLocation();
                Opacity = 1;
                quickRecallHidePending = false;
                SaveVisualPreferences();
            }
            else
            {
                // Left recall retains its full RecallOut→RecallIn sequence.
                RecallAvatar();
            }
        }
        else
        {
            Opacity = 1.0;
            if(stage is DockTransitSequence.Stage.RecallIn or DockTransitSequence.Stage.SummonIn)
                PlayCapriSfx("avatar-appear");
        }
        RefreshDock();
        UpdateAnimationCadence();
        Invalidate();
    }

    private void FinishDockHide() => CompleteDockTransit();

    // The original walk.png facing is not verified for every art import.
    // Let the user set its native direction; mirror only Classic's walk clip
    // when the requested direction differs, never the full avatar window.
    private bool FlipWalkSprite(int direction) =>
        AvatarWalkController.FlipSprite(direction,
            behaviorPreferences.WalkNativeFacing);

    // Walking is explicit local GUI input only, not a voice/tool action.
    private string RequestWalk(int direction)
    {
        if (stayWalking) return "Diam · jangan berjalan sedang aktif.";
        if (!behaviorPreferences.WalkEnabled)
            return "Aktifkan gerakan manual terlebih dahulu.";
        if (voicePhase != "idle")
            return "Berjalan ditunda: Satou sedang menerima/menjawab suara.";
        if (motionMode == "static")
            return "Mode Static: ganti ke Balanced atau Eco untuk berjalan.";
        if (!Visible || closing || dragging ||
            WindowState == FormWindowState.Minimized ||
            transit.Active || dockExit.Active)
            return "Gerakan tidak tersedia saat avatar sibuk atau tersembunyi.";

        // Manual walking starts from the position left by drag, vertical
        // travel, perch or laydown. Never jump to the recall dock first.
        StopScene(false);
        // Consecutive same-direction clicks preserve the walk sprite phase;
        // only a genuinely new direction fades in from the idle pose.
        bool continuing = walk.Active && walk.Direction == direction;
        long previousEpoch = walkVisualEpoch;
        StopWalk();
        long now = Environment.TickCount64;
        var area = SceneMovementBounds();
        if (!walk.Start(Location, direction,
                behaviorPreferences.WalkDistancePx,
                behaviorPreferences.WalkSpeedPx, area, Size,
                now, freeEdges: packId == "capri-desktop"))
        {
            if ((direction < 0 && Left <= area.Left) ||
                (direction > 0 && Right >= area.Right))
                return "Sudah mencapai tepi monitor pada arah tersebut.";
            return "Langkah ditolak: posisi avatar tidak berada dalam area kerja layar.";
        }
        bool shortened = walk.EdgeLimited;
        lastFacingDirection = AvatarWalkController.FacingAfterWalk(
            lastFacingDirection, direction);
        walkVisualEpoch = continuing && previousEpoch >= 0
            ? previousEpoch : now;
        walkEnterStartedAt = continuing ? -1 : now;
        behavior.ClearReaction();
        reactionStartedAt = introStartedAt = -1;
        UpdateAnimationCadence();
        Invalidate();
        string result = (direction < 0 ? "Berjalan ke kiri" : "Berjalan ke kanan") +
            (shortened ? " (jarak dibatasi tepi monitor)." : ".");
        if (packId == "capri-desktop" && desktopAnimations?.HasWalkSprite != true)
            result += " walk.png tidak dapat dimuat (cek aset asli 2880×384).";
        return result;
    }

    private void FinishWalkNaturally(long now)
    {
        if (!walk.Active) return;
        bool classic = packId == "capri-desktop" &&
            desktopAnimations?.HasWalkSprite == true &&
            voicePhase == "idle" && motionMode != "static";
        walkSettleFlipped = FlipWalkSprite(AvatarWalkController.RenderFacing(
            lastFacingDirection, walk.Direction, walk.Vertical));
        // A very short edge-limited step may end before its 110ms entrance
        // finishes. Do not snap its last faint frame to full opacity.
        walkSettleInitialOpacity = walkEnterStartedAt >= 0
            ? AvatarWalkController.EnterOpacity(now - walkEnterStartedAt)
            : 1f;
        walkLastFrameAge = Math.Max(0L,
            now - (walkVisualEpoch >= 0 ? walkVisualEpoch : walk.StartedAt));
        walkVisualEpoch = walkEnterStartedAt = -1;
        walkSettleStartedAt = classic ? now : -1;
        randomStepActive = false;
        walk.Cancel();
        // After a deliberate walk, unsupported height resumes falling.
        if (CapriPhysicsActive && scenePose == "idle") capriGravity.BeginFall(now);
        // Persist the finished position once, never each animation frame.
        SaveVisualPreferences();
        UpdateAnimationCadence();
        Invalidate();
    }

    private void StopWalk()
    {
        if (!walk.Active && walkSettleStartedAt < 0) return;
        bool wasMoving = walk.Active;
        randomStepActive = false;
        walk.Cancel();
        walkSettleStartedAt = -1;
        walkVisualEpoch = walkEnterStartedAt = -1;
        // Persist a manually interrupted step, including current position.
        if (wasMoving)
        {
            if (CapriPhysicsActive && scenePose == "idle" && !dragging)
                capriGravity.BeginFall(Environment.TickCount64);
            SaveVisualPreferences();
        }
        UpdateAnimationCadence();
        Invalidate();
    }

    private void CancelDockHide()
    {
        quickRecallHidePending = false;
        StopWalk();
        if (!transit.Active && !dockExit.Active &&
            transitOverlay == null) return;
        transit.Cancel();
        dockExit.Cancel();
        CloseTransitOverlay();
        dockSurfaceLeaveClip = "";
        dockSurfaceArriveClip = "";
        Opacity = 1.0;
        RefreshDock();
        UpdateAnimationCadence();
        Invalidate();
    }

    private bool OpenChoiceTool(ChatChoices.Tool tool, CalendarRequest? request)
    {
        if (!assistantEnabled || managedPack == null || chatPanel?.CanSwitchCharacter != true)
            return false;
        switch (tool)
        {
            case ChatChoices.Tool.Notes:
                ShowSettingsPanel();
                settingsPanel!.ShowMemoryLibrary();
                return true;
            case ChatChoices.Tool.Calendar:
                using (var draft = new CalendarDraftForm(request)) draft.ShowDialog(chatPanel);
                return true;
            default:
                return false;
        }
    }

    // G20.1: a human-clicked local Chat "/" START opens exactly the
    // same Night City consent popup as Settings START. No settings page,
    // AI tool, saved approval or unattended camera/device input.
    private string StartGestureWithMicConsent(
        string? root, CapriGesturePreferences preferences, string confirmedToken)
    {
        if (pcControl.HasSession)
            return "PC Control masih aktif/PAUSED. Tekan STOP PC di Settings sebelum Start Gesture.";
        // G23.3n: the one human-clicked Start dialog explicitly displays
        // camera, desktop control AND optional per-session Mic access.
        // "MULAI + MIC" is the positive permission for this session only.
        // No second Yes/No prompt and no auto-start from a saved preference.
        if (preferences.DictationEnabled)
        {
            if (managedPack != "capri-desktop" || !voiceReady || voicePhase != "idle")
                return "Dikte memerlukan Capri managed dan VoiceEngine siap/idle.";
            return gestureProcess.Start(root, preferences, confirmedToken,
                preferences.HoldToTalkEnabled, dictationConsent: true);
        }
        return gestureProcess.Start(
            root, preferences, confirmedToken, preferences.HoldToTalkEnabled);
    }

    private void StartCapriGestureFromPalette()
    {
        string outcome = RequestCapriGestureStart();
        if (!closing) ShowSurfaceHint(outcome);
    }

    // The local owner-chat path and the palette share the same explicit
    // Start consent, saved mapping, camera/input lock and optional Mic grant.
    private string RequestCapriGestureStart()
    {
        if (closing || packId != "capri-desktop" ||
            characterName != "Capri" ||
            chatPanel is not { IsDisposed: false, Visible: true })
            return "Gesture hanya tersedia saat chat Capri aktif.";
        if (gestureProcess.IsRunning)
            return "Sesi gesture sedang berjalan atau memulai. Gunakan F12 atau STOP untuk mengakhiri sesi.";
        // Chat uses SAVED preferences only; unsaved Settings editors
        // cannot silently affect an independently consented session.
        string? root = FindProjectRoot();
        var stored = CapriGesturePreferences.Load(root);
        string outcome = CapriGestureStartFlow.PromptAndStart(
            chatPanel, stored, SettingsVisualTheme.ForPack(packId),
            save: null,
            start: (prefs, consent) =>
                closing || packId != "capri-desktop"
                    ? "Gesture hanya tersedia saat Capri aktif."
                    : StartGestureWithMicConsent(root, prefs, consent));
        return outcome;
    }

    private void OpenPcControlFromChat()
    {
        // H36-C4 slash discovery navigates to the existing consent screen;
        // it never prepares, approves, or runs a PC action by itself.
        if (closing || packId != "capri-desktop" || characterName != "Capri")
            return;
        ShowSettingsPanel();
        settingsPanel?.ShowPcControlPage();
    }

    private void OpenSettingsPanel()
    {
        // The dock menu and the Chat settings button both toggle the same
        // window. Do not create a second panel or just refocus an open panel.
        if (settingsPanel is { IsDisposed: false, Visible: true })
        {
            settingsPanel.Hide();
            return;
        }
        ShowSettingsPanel();
    }

    private void ShowSettingsPanel()
    {
        // Settings is an active modal-like surface: close passive Capri
        // overlays immediately, preserving any unsent Quick Input draft.
        capriHoverBar?.Hide();
        capriComposer?.Hide();
        capriAnswerBox?.Hide();
        // A pack change requires a fresh theme/page registry; the old form
        // must not leak Capri-exclusive controls into Satou or vice versa.
        if (settingsPanel is { IsDisposed: false } &&
            settingsPanel.SettingsPackId != packId)
        {
            settingsPanel.Dispose();
            settingsPanel = null;
        }
        if (settingsPanel == null || settingsPanel.IsDisposed)
        {
            settingsPanel = new SettingsForm(
                FindProjectRoot(),
                SetMode,
                SetHeight,
                () => avatarHeight,
                () => mode,
                () => { ReloadSpriteAssets(); SetHeight(avatarHeight); },
                SetAnchor,
                () => anchor,
                value => { requestedTopmost = value; EnsureTopmost(force: true); SaveVisualPreferences(); },
                () => requestedTopmost,
                ResetPositionToPrimary,
                () => { if (characterName == "Capri") RequestCapriExit(); else Close(); },
                () => chatPanel!.Preferences,
                value => {
                    chatPanel!.ApplyPreferences(value);
                    capriAnswerBox?.ApplyAppearance(value);
                    capriAnswerBox?.UpdateHideSeconds(value.AnswerHideSeconds);
                    FollowCapriAnswerBubble();
                },
                () => motionMode, SetMotionMode,
                () => packId, SelectPack,
                () => dockPrefs, ApplyDockPreferences,
                () => { dock?.ResetPosition(); RecallAvatar(); },
                () => behaviorPreferences, ApplyBehaviorPreferences,
                RequestWalk, RequestVerticalMove, StopWalk, PreviewCalibrationPose,
                () => radialPreferences, ApplyRadialPreferences,
                managedPack == null ? null : RequestCharacterSwitch,
                managedPack == null ? null : RequestStudio,
                managedPack == null ? null : RequestPersonality,
                managedPack == null ? null : RequestMemory,
                managedPack == null ? null : RequestLibrary,
                managedPack == null ? null : RequestSuggestions,
                managedPack == null ? null : RequestPerception,
                () => gesturePreferences,
                value => {
                    if (!CapriGesturePreferences.Save(FindProjectRoot(), value))
                        return false;
                    gesturePreferences = value;
                    return true;
                },
                (value, consent) =>
                    closing || packId != "capri-desktop"
                        ? "Gesture hanya tersedia saat Capri aktif."
                        : StartGestureWithMicConsent(FindProjectRoot(), value, consent),
                () => gestureProcess.Stop(),
                () => gestureProcess.Status,
                // G16: the Gesture page is a single control surface, not
                // a second ChatPanel, microphone recorder, or voice process.
                () => {
                    // Hand off Settings focus to the existing Chat window;
                    // hiding Settings does NOT stop an active gesture session.
                    settingsPanel?.Hide();
                    if (chatPanel is { IsDisposed: false, Visible: true })
                        chatPanel.Activate();
                    else OpenChatPanel();
                },
                () => {
                    settingsPanel?.Hide();
                    OpenAllChatPanel();
                },
                ToggleCapriMicrophone,
                () => CapriUnifiedSessionPolicy.CanUseMic(
                    managedPack == "capri-desktop", voiceReady,
                    packId == "capri-desktop" && characterName == "Capri",
                    pendingCharacterSwitch != null,
                    pendingStudioRequest != null,
                    pendingMicRequestId != null, voicePhase),
                () => CapriUnifiedSessionPolicy.VoiceStatus(
                    managedPack == "capri-desktop", voiceReady, voicePhase),
                () => closing || packId != "capri-desktop"
                    ? "Audit hanya tersedia saat Capri aktif."
                    : gestureProcess.DiagnoseStartup(FindProjectRoot()),
                () => closing || packId != "capri-desktop"
                    ? "Audit G15 hanya tersedia saat Capri aktif."
                    : gestureProcess.DiagnoseG15Parity(FindProjectRoot()),
                onGestureInputDiagnostic: () => gestureProcess.InputDiagnostic,
                onCloudRoute: managedPack == "capri-desktop"
                    ? RequestGroqToggle : null,
                onCloudActive: () => groqModeActive,
                onCorrection: managedPack == null ? null : RequestCorrection,
                onCapriMemory: managedPack == "capri-desktop" ? RequestCapriMemory : null,
                onPcStatus: PcStatus,
                onPcStart: StartPcSession,
                onPcResume: ResumePcSession,
                onPcStop: StopPcSession,
                onPcFocus: RequestPcFocusNotepad,
                onPcActionStatus: ReadPcActionStatus,
                onAieProbe: AieProbeCommand
            );
            // A topmost Settings HWND (owned by the dock) must not obscure
            // Capri's sprite after activation. Avoid Activate/BringToFront on
            // the avatar so Settings inputs and scroll remain usable.
            settingsPanel.Activated += (_, _) => EnsureTopmost(force: true);
            settingsPanel.Shown += (_, _) => EnsureTopmost(force: true);
        }
        if (!settingsPanel.Visible) settingsPanel.Show(dock ?? (Form)this);
        settingsPanel.BringToFront();
        settingsPanel.Focus();
        // Settings retains keyboard focus; only the avatar's HWND z-order
        // is repaired (SWP_NOACTIVATE) after opening the window.
        EnsureTopmost(force: true);
    }

    // H36-B1: These are local UI controls only. The Python owner remains
    // authoritative for every Agent Desktop observation and approval.
    private string PcStatus() =>
        (agentDesktopToolsAvailable ? "Agent Desktop tersedia · " :
         "Agent Desktop tidak diizinkan oleh konfigurasi · ") + pcControl.Status +
        (pcControl.HasSession
            ? pcPythonConfirmed ? " · Python tersinkron"
                : " · Menunggu konfirmasi Python"
            : "") + (pcActionMessage.Length > 0 ? " · " + pcActionMessage : "");

    // The private pipe carries no screen content or commands. The Python
    // VoiceEngine re-validates every generation; messages never grant
    // agent-desktop click/type/focus authority.
    private bool SendPcLifecycle(string action, bool confirmed)
    {
        if (!agentDesktopToolsAvailable ||
            managedPack != "capri-desktop" || characterName != "Capri" ||
            !assistantEnabled)
            return false;
        if (pcWireSequence >= 9007199254740991L) return false;
        string? packet = CapriPcSessionWire.Packet(
            pcPipeNonce, pcSessionId, action, pcControl.Generation,
            ++pcWireSequence, confirmed);
        if (packet == null || !WriteGuiPacket(packet, 512)) return false;
        if (action is "start" or "pause" or "resume")
        {
            using var doc = JsonDocument.Parse(packet);
            pcPendingAckId = doc.RootElement.GetProperty("request_id").GetString();
            pcPendingAckGeneration = pcControl.Generation;
            pcPendingAckSequence = pcWireSequence;
            pcAckRequestedAt = Environment.TickCount64;
            pcPythonConfirmed = false;
            pcAckWatchdog.Start();
        }
        return true;
    }

    private string StartPcSession(bool consent)
    {
        var pref = CapriPcControlPreferences.Load(FindProjectRoot());
        bool wasOff = !pcControl.HasSession;
        var result = pcControl.Start(
            pref, approvedByUser: consent,
            capriActive: packId == "capri-desktop" && characterName == "Capri" && !closing,
            agentDesktopOptIn: agentDesktopToolsAvailable && assistantEnabled,
            gestureRunning: gestureProcess.IsRunning,
            nowMs: Environment.TickCount64);
        if (wasOff && pcControl.State == CapriPcControlState.ArmedReadOnly)
        {
            pcSessionId = Guid.NewGuid().ToString("N");
            if (!SendPcLifecycle("start", true))
            {
                StopPcSession();
                return "PC OFF · Sinkronisasi sesi Python gagal; tidak ada kontrol diizinkan.";
            }
            pcLastHeartbeatMs = Environment.TickCount64;
            pcPointerPoll.Start();
        }
        return result;
    }

    private string ResumePcSession(bool consent)
    {
        if (!CapriPcControlPreferences.Load(FindProjectRoot()).Enabled ||
            packId != "capri-desktop" || characterName != "Capri" ||
            !agentDesktopToolsAvailable || !assistantEnabled || closing)
        {
            StopPcSession();
            return "PC OFF · Opsi PC tidak diizinkan.";
        }
        var result = pcControl.Resume(consent, gestureProcess.IsRunning,
            buttonsReleased: Control.MouseButtons == MouseButtons.None,
            nowMs: Environment.TickCount64);
        if (pcControl.State == CapriPcControlState.ArmedReadOnly)
        {
            if (!SendPcLifecycle("resume", true))
            {
                StopPcSession();
                return "PC OFF · Re-arm gagal disinkronkan; sesi dicabut.";
            }
            pcLastHeartbeatMs = Environment.TickCount64;
            pcPointerPoll.Start();
        }
        return result;
    }

    private string StopPcSession()
    {
        InvalidatePcAction("Notepad: sesi dihentikan.");
        pcPointerPoll.Stop();
        pcAckWatchdog.Stop();
        pcPendingAckId = null;
        pcPythonConfirmed = false;
        bool hadSession = pcControl.HasSession;
        pcControl.Stop();
        // STOP always revokes the local session, even if the GUI pipe dies.
        // Python independently times out a lost STOP after 2.5 seconds.
        if (hadSession) SendPcLifecycle("stop", false);
        pcSessionId = null;
        return pcControl.Status;
    }

    private void ApplyPcSessionResult(string id, bool accepted,
        string state, long generation, long sequence)
    {
        if (closing || IsDisposed || pcPendingAckId != id ||
            generation != pcPendingAckGeneration ||
            sequence != pcPendingAckSequence)
            return; // stale ACK must not re-arm after takeover or STOP.
        pcPendingAckId = null;
        pcAckWatchdog.Stop();
        string local = pcControl.State switch {
            CapriPcControlState.ArmedReadOnly => "read_only",
            CapriPcControlState.PausedTakeover => "paused",
            _ => "off"
        };
        if (!accepted || local != state)
        {
            StopPcSession();
            ShowSurfaceHint("PC OFF · Sinkronisasi sesi ditolak Python.");
            return;
        }
        pcPythonConfirmed = true;
        if (local == "read_only" && pcActionRequestId == null)
            pcActionMessage = "Notepad: siap · klik pratinjau untuk meminta izin baru.";
    }

    private void InvalidatePcAction(string message)
    {
        pcActionRequestId = null;
        pcActionWatchdog.Stop();
        pcActionExecutionDispatched = false;
        pcActionMessage = message;
    }

    private string ReadPcActionStatus() =>
        pcActionMessage.Length > 0
            ? pcActionMessage
            : pcControl.State switch {
                CapriPcControlState.ArmedReadOnly when pcPythonConfirmed =>
                    "Notepad: siap · klik pratinjau untuk meminta izin baru.",
                CapriPcControlState.PausedTakeover =>
                    "Notepad: PC PAUSED · klik LANJUTKAN dan setujui sesi.",
                _ => "Notepad: PC READ-ONLY tersinkron diperlukan."
            };

    private string PcActionRefusal(string message)
    {
        pcActionMessage = message;
        ShowSurfaceHint(message);
        if (voiceReady && voicePhase == "idle")
            SpeakAceAction("pc-action-failed");
        return message;
    }

    private string RequestPcFocusNotepad()
    {
        // Only a local Settings button may propose an action. Reject with
        // an in-page reason, not a hidden saveLabel above the scroll viewport.
        if (pcControl.State == CapriPcControlState.PausedTakeover)
            return PcActionRefusal(
                "Notepad: PC PAUSED · klik LANJUTKAN, lalu pratinjau lagi.");
        if (pcControl.State != CapriPcControlState.ArmedReadOnly ||
            !pcPythonConfirmed || pcPendingAckId != null)
            return PcActionRefusal(
                "Notepad: mulai PC READ-ONLY dan tunggu Python tersinkron.");
        if (gestureProcess.IsRunning)
            return PcActionRefusal("Notepad: hentikan Gesture dahulu.");
        if (pcActionRequestId != null)
            return PcActionRefusal("Notepad: permintaan sebelumnya masih berjalan.");
        if (closing || managedPack != "capri-desktop" ||
            characterName != "Capri" || !assistantEnabled ||
            !agentDesktopToolsAvailable || pendingCharacterSwitch != null ||
            pendingStudioRequest != null || !voiceReady || voicePhase != "idle")
            return PcActionRefusal(
                "Notepad: selesaikan Voice/Chat/pergantian karakter dahulu.");
        string? packet = CapriPcActionWire.Prepare(
            pcPipeNonce, pcSessionId, pcControl.Generation, out string? id);
        if (id == null || packet == null || !WriteGuiPacket(packet, 512))
            return PcActionRefusal("Notepad: IPC tidak tersedia; tidak ada aksi.");
        pcActionRequestId = id;
        pcActionStartedAt = Environment.TickCount64;
        pcActionMessage = "Notepad: menunggu pratinjau Python.";
        pcActionWatchdog.Start();
        return pcActionMessage;
    }

    private void ApplyCapriCommandApprovalPrompt(CapriCommandApprovalPrompt prompt)
    {
        long now = Environment.TickCount64;
        foreach (string stale in pendingCommandApprovalResults
            .Where(pair => now - pair.Value > 120_000)
            .Select(pair => pair.Key).ToArray())
            pendingCommandApprovalResults.Remove(stale);
        if (prompt is null || commandApprovalNonce is null ||
            pendingCommandApprovalId != null || pendingCommandApprovalResults.Count >= 8 ||
            commandApprovalDialogOpen || closing || IsDisposed ||
            !voiceReady || voicePhase != "idle" ||
            managedPack != "capri-desktop" || characterName != "Capri" ||
            !assistantEnabled || pendingCharacterSwitch != null ||
            pendingStudioRequest != null)
            return;

        pendingCommandApprovalId = prompt.ApprovalId;
        pendingCommandApprovalToken = prompt.Token;
        bool accepted = false;
        try
        {
            commandApprovalDialogOpen = true;
            IWin32Window owner = settingsPanel is { IsDisposed: false, Visible: true }
                ? settingsPanel : this;
            accepted = CapriCommandApprovalDialogCtr02.Confirm(owner, prompt);
        }
        catch (Exception ex) when (ex is InvalidOperationException or ObjectDisposedException)
        {
            accepted = false;
        }
        finally
        {
            commandApprovalDialogOpen = false;
        }

        if (pendingCommandApprovalId != prompt.ApprovalId ||
            pendingCommandApprovalToken != prompt.Token)
            return;

        pendingCommandApprovalId = null;
        pendingCommandApprovalToken = null;
        string? decision = CapriCommandApprovalWireCtr02.Decision(
            commandApprovalNonce, prompt.ApprovalId, prompt.Token, accepted);
        if (decision == null || !WriteGuiPacket(decision, 2048))
        {
            ShowSurfaceHint("Keputusan izin lokal tidak terkirim. Tidak ada tindakan dijalankan.");
            return;
        }
        pendingCommandApprovalResults[prompt.ApprovalId] = Environment.TickCount64;
        ShowSurfaceHint(accepted
            ? "Persetujuan lokal dikirim; menunggu pencatatan. Belum ada tindakan dijalankan."
            : "Permintaan tindakan dibatalkan.");
    }

    private void ApplyCapriCommandApprovalResult(string approvalId, string status)
    {
        if (!pendingCommandApprovalResults.Remove(approvalId) || closing || IsDisposed) return;
        ShowSurfaceHint(status switch {
            "recorded" => "Izin satu kali tercatat. Belum menjalankan tindakan; runtime masih harus memeriksa izin.",
            "denied" => "Izin ditolak. Tidak ada tindakan dijalankan.",
            "expired" => "Permintaan izin kedaluwarsa. Tidak ada tindakan dijalankan.",
            "cancelled" => "Permintaan izin dibatalkan.",
            _ => "Approval bridge tidak tersedia. Tidak ada tindakan dijalankan."
        });
    }

    private void ApplyPcActionPreview(string id, string token)
    {
        if (pcActionRequestId != id || closing || IsDisposed)
            return;
        if (pcControl.State != CapriPcControlState.ArmedReadOnly ||
            !pcPythonConfirmed || pcPendingAckId != null || gestureProcess.IsRunning)
        {
            InvalidatePcAction("Notepad: preview batal karena sesi berubah.");
            return;
        }
        // No private window title, ID or file text in this dialog.
        IWin32Window owner = settingsPanel is { IsDisposed: false }
            ? settingsPanel : this;
        pcActionConsentDialogOpen = true;
        DialogResult choice;
        try
        {
            choice = MessageBox.Show(owner,
                "Python menemukan tepat satu Notepad.\n\n" +
                "Izinkan Capri memindahkan fokus jendela SEKALI?\n" +
                "Tidak membuka aplikasi, mengetik, klik, atau membaca isi dokumen.\n\n" +
                "Gerakan mouse di dialog izin lokal ini tidak membatalkan " +
                "sesi. Di luar Settings, mouse takeover tetap aktif.",
                "Capri · Izin satu aksi Notepad", MessageBoxButtons.YesNo,
                MessageBoxIcon.Question, MessageBoxDefaultButton.Button2);
        }
        finally
        {
            pcActionConsentDialogOpen = false;
            // Do not treat the movement toward the modal Yes/No button as
            // subsequent pointer takeover after the dialog has closed.
            // New movement following this baseline is immediately observed.
            var pointer = Cursor.Position;
            pcControl.RebaselinePointer(pointer.X, pointer.Y);
        }
        if (pcActionRequestId != id) return; // STOP/PAUSE while dialog open
        bool accepted = choice == DialogResult.Yes &&
            pcControl.State == CapriPcControlState.ArmedReadOnly &&
            pcPythonConfirmed && pcPendingAckId == null &&
            !gestureProcess.IsRunning && !closing;
        var decision = CapriPcActionWire.Decision(pcPipeNonce, pcSessionId,
            pcControl.Generation, id, token, accepted);
        if (decision == null || !WriteGuiPacket(decision, 512))
        {
            InvalidatePcAction("Notepad: keputusan tidak terkirim; tidak ada retry.");
            return;
        }
        pcActionStartedAt = Environment.TickCount64;
        pcActionExecutionDispatched = accepted;
        pcActionMessage = accepted
            ? "Notepad: izin dikirim, menunggu verifikasi."
            : "Notepad: izin ditolak.";
    }

    private void ApplyPcActionResult(string id, bool ok, string reason)
    {
        if (pcActionRequestId != id || closing || IsDisposed) return;
        string cue = ok && reason == "focus_verified" ? "pc-focus-success" :
            reason switch {
                "notepad_missing" => "pc-focus-missing",
                "ambiguous_notepad" => "pc-focus-choose",
                "denied" or "session_revoked" or "session_revoked_during_action" or
                "session_changed" or "pc_session_unavailable" or "cancelled" =>
                    "pc-action-cancelled",
                _ => "pc-action-failed"
            };
        InvalidatePcAction(ok && reason == "focus_verified"
            ? "Notepad: fokus terverifikasi."
            : reason switch {
                "notepad_missing" => "Notepad: belum ada jendela.",
                "ambiguous_notepad" => "Notepad: lebih dari satu jendela.",
                "denied" => "Notepad: dibatalkan.",
                "busy" => "Notepad: aksi lain masih berjalan.",
                "session_revoked" or "session_revoked_during_action" or
                "session_changed" or "pc_session_unavailable" or "cancelled" =>
                    "Notepad: sesi dibatalkan / PAUSED.",
                _ => "Notepad: gagal atau belum terverifikasi (" + reason + ")."
            });
        ShowSurfaceHint(pcActionMessage);
        if (voiceReady && voicePhase == "idle")
            SpeakAceAction(cue);
    }

    private string RequestCharacterSwitch(string target)
    {
        if (managedPack == null || target is not ("satou" or "capri") || closing)
            return "Pergantian membutuhkan sesi karakter aktif.";
        if (pendingCharacterSwitch != null || pendingStudioRequest != null) return "Menunggu konfirmasi runtime sebelumnya.";
        var current = characterName == "Capri" ? "capri" : "satou";
        if (target == current) return "Karakter sudah aktif.";
        if (voicePhase != "idle" || dragging || chatPanel?.CanSwitchCharacter != true)
            return "Selesaikan respons atau tekan ESC dahulu.";
        var id = "switch-" + Guid.NewGuid().ToString("N");
        var packet = JsonSerializer.Serialize(new {
            version = 1, type = "character.switch", request_id = id,
            payload = new { from_character = current, target }
        });
        if (!WriteGuiPacket(packet)) return "Koneksi voice tidak tersedia.";
        pendingCharacterSwitch = id;
        chatPanel?.SetCharacterSwitchPending(true);
        characterSwitchWatchdog.Start();
        return "Menunggu konfirmasi runtime...";
    }

    private void ApplyCharacterResult(string id, string character, bool ok, string message)
    {
        if (pendingCharacterSwitch != id || managedPack == null) return;
        characterSwitchWatchdog.Stop();
        // Payload always carries authoritative identity, even for rejection.
        var nextName = character == "capri" ? "Capri" : "Satou";
        if (nextName != characterName)
        {
            StopLiving("character switch");
            moodEngine.SetEnabled(false,Environment.TickCount64);
            mischief.SetEnabled(false,Environment.TickCount64); actualMischiefAuto=false; StopMischiefCue(); CancelAceWindowObservation("SESSION_CHANGED");CancelAcePossession("SESSION_CHANGED");aceWindowList=Array.Empty<CapriAceWindow>();aceWindowListAt=-1;ClearAceFace("SESSION_CHANGED");CancelAcePlan("SESSION_CHANGED",false); CancelAceSpeechAction("sesi berubah"); aceVoicePending=null; acePriorityUntil=-1;
            if(exclusiveFace) StopLiveFace("character-switch");
            try
            {
                if (nextName != "Capri")
                {
                    gestureProcess.RequestShutdown();
                    StopPcSession();
                }
                CancelHoldRest();
                CancelDockHide();
                StopScene(true);
                StopWalk();
                productivityWorkspace?.CloseAll(); // stale reads never cross character switch
                // A Capri draft/answer must never be reused under a different
                // managed character identity (even during a rapid switch-back).
                capriComposer?.Dispose();
                capriComposer = null;
                capriHoverBar?.Dispose();
                capriHoverBar = null;
                capriAnswerBox?.Dispose();
                capriAnswerBox = null;
                capriComposerDraft = null;
                groqModeActive = false;
                pendingGroqRequestId = null;
                pendingGroqAction = null;
                capriLastAnswer = "";
                capriLastAnswerFinal = false;
                capriLastAnswerError = false;
                managedPack = character == "capri" ? "capri-desktop" : "default";
                packId = managedPack;
                characterName = nextName;
                Text = characterName + " Desktop Companion";
                ReloadSpriteAssets();
                SetHeight(avatarHeight);
                TriggerVisual("model.switched");
                chatPanel?.SwitchCharacter(characterName);
                chatPanel?.ApplyCapriNightCityTheme(dockPrefs.Theme);
                RefreshDock();
            }
            catch (Exception ex) when (AvatarPackStore.Expected(ex) || ex is InvalidOperationException)
            {
                // Keep Python authoritative; never display old art with new identity.
                Close();
                return;
            }
        }
        pendingCharacterSwitch = null;
        chatPanel?.SetCharacterSwitchPending(false);
        status = ok ? "Character: " + characterName : message;
        settingsPanel?.UpdateCharacterStatus(message);
        ShowSurfaceHint(message);
        Invalidate();
    }

    // A tool workspace can be visible while the model speaks; backend
    // permissions and the existing typed IPC still govern tool execution.
    private bool CanOpenToolWorkspace() =>
        assistantEnabled && managedPack != null && !closing &&
        pendingCharacterSwitch == null && pendingStudioRequest == null &&
        chatPanel is { IsDisposed: false, CanSwitchCharacter: true };

    // H35-E: read-only Productivity navigation. GUI cannot touch SQLite.
    private bool CanOpenProductivity() =>
        assistantEnabled && managedPack != null && !closing &&
        voicePhase == "idle" && pendingCharacterSwitch == null &&
        pendingStudioRequest == null &&
        chatPanel is { IsDisposed: false, CanSwitchCharacter: true };

    private string? SendProductivityRequest(string category, int offset, int monthDelta)
    {
        if (!CanOpenProductivity() ||
            category is not ("calendar" or "notes" or "todo" or "reminders"))
            return null;
        string ident = "productivity-" + Guid.NewGuid().ToString("N");
        var packet = JsonSerializer.Serialize(new {
            version = 1, type = "productivity.request", request_id = ident,
            payload = new { category, offset, month_delta = monthDelta }
        });
        return WriteGuiPacket(packet) ? ident : null;
    }

    private string? SendWorkspaceChange(object payload)
    {
        return CanOpenProductivity() ? SendWorkspacePacket(payload) : null;
    }

    private string? SendWorkspacePacket(object payload)
    {
        string ident = "productivity-" + Guid.NewGuid().ToString("N");
        var packet = JsonSerializer.Serialize(new {
            version = 1, type = "workspace.change", request_id = ident, payload
        });
        return WriteGuiPacket(packet, 4095) ? ident : null;
    }

    private bool CanShowReminder()
    {
        if (!CanOpenProductivity()) return false;
        foreach (Form form in Application.OpenForms)
            if (form.Modal) return false;
        return true;
    }

    private bool ActOnReminder(string action, string id, int revision)
    {
        if (!CanOpenProductivity()) return false;
        OpenProductivityPanel("reminders");
        return action == "open" || productivityWorkspace?.PrepareReminderAction(action, id, revision) == true;
    }

    private void OpenProductivityPanel(string category)
    {
        if (category == "terminal") {
            if (!CanOpenToolWorkspace()) return;
        }
        else if (!CanOpenProductivity()) return;
        productivityWorkspace ??= new ProductivityWorkspace(
            SendProductivityRequest, () => Bounds, SendTypedChat, SendWorkspaceChange);
        productivityWorkspace.OpenCategory(category);
    }

    private string? RequestStudio(Dictionary<string, object> payload) => RequestProfile("studio", payload);

    private string? RequestPersonality(Dictionary<string, object> payload) => RequestProfile("persona", payload);

    private string? RequestMemory(Dictionary<string, object> payload) => RequestProfile("memory", payload);

    private string? RequestLibrary(Dictionary<string, object> payload) => RequestProfile("library", payload);

    private string? RequestCorrection(Dictionary<string, object> payload) => RequestProfile("correction", payload);

    private string? RequestCapriMemory(Dictionary<string, object> payload) =>
        managedPack == "capri-desktop" && characterName == "Capri"
            ? RequestProfile("caprimem", payload) : null;

    private string? RequestSuggestions(Dictionary<string, object> payload) => RequestProfile("suggestions", payload);
    private string? RequestPerception(Dictionary<string, object> payload) => RequestProfile("perception", payload);

    private string? RequestProfile(string kind, Dictionary<string, object> payload)
    {
        if (managedPack == null || closing || pendingCharacterSwitch != null ||
            pendingStudioRequest != null || voicePhase != "idle" || chatPanel?.CanSwitchCharacter != true)
            return null;
        var id = kind + "-" + Guid.NewGuid().ToString("N");
        if (!WriteGuiPacket(JsonSerializer.Serialize(new {
            version = 1, type = kind + ".request", request_id = id, payload
        }), kind is "library" or "suggestions" or "correction" ? 4096 : 2048)) return null;
        pendingStudioRequest = id;
        pendingCapriMemoryAt = kind == "caprimem"
            ? Environment.TickCount64 : -1;
        return id;
    }

    private (string Pose, string Surface)? SnapshotCapriAvatarForLocalChat()
    {
        // Snapshot comes exclusively from Capri's own render/physics state.
        // No HWND, file/window title, path, coordinates, OCR or screen data
        // can enter the managed pipe or the Groq payload.
        if (managedPack != "capri-desktop" || packId != "capri-desktop"
            || characterName != "Capri" || closing || !Visible)
            return null;
        if (dragging || transit.Active || dockExit.Active ||
            sceneTeleportStartedAt >= 0)
            return ("moving", "unknown");
        if (walk.Active)
            return ("walking", "unknown");
        if (CapriPhysicsActive && capriGravity.Falling)
            return ("falling", "unknown");
        if (CapriPhysicsActive && capriGravity.Floating)
            return ("floating", "unknown");
        if (sceneSeated)
        {
            if (sceneWindow != IntPtr.Zero &&
                (CompanionWindowSurfaces.AttachedWindowMinimized(sceneWindow) ||
                 !CompanionWindowSurfaces.AttachedWindowExists(sceneWindow)))
                return ("moving", "unknown");
            string surface = sceneOnDock && DockSeatSupport is { Visible: true, IsDisposed: false }
                ? "dock" : sceneOnTaskbar ? "taskbar"
                : sceneWindow != IntPtr.Zero
                    ? windowSeatIsFolder ? "explorer_window" : "window"
                : !sceneIconBounds.IsEmpty ? "desktop_icon" : "desktop";
            string pose = scenePose == "laydown" || sceneResumePose == "laydown"
                ? "lying" : scenePose == "sleep" ? "sleeping" : "seated";
            return (pose, surface);
        }
        return (scenePose switch {
            "sleep" => "sleeping",
            "dance" => "dancing",
            "dangle" => "dangling",
            "idle" => "idle",
            _ => "moving"
        }, scenePose == "idle" ? "desktop" : "unknown");
    }

    private bool SendTypedChat(string requestId, string question)
    {
        // Never submit any text while GUI cloud consent/opt-out ACK is unknown.
        if (pendingCharacterSwitch != null || pendingStudioRequest != null ||
            pendingGroqRequestId != null) return false;
        bool catalog = ChatPanel.IsCatalogCommand(question);
        if (!catalog && SnapshotCapriAvatarForLocalChat() is { } scene)
        {
            // Per-chat locally consumed, fixed-enum observation; deliberately
            // NOT an extra field in chat.submit, tool command or Groq message.
            string observation = JsonSerializer.Serialize(new {
                version = 1, type = "avatar.scene", request_id = requestId,
                payload = new { character = "capri", pose = scene.Pose,
                                surface = scene.Surface }
            });
            if (!WriteGuiPacket(observation, 512)) return false;
        }
        bool sent = WriteGuiPacket(JsonSerializer.Serialize(new {
            version = 1, type = catalog ? "tools.catalog" : "chat.submit",
            request_id = requestId,
            payload = new { text = question },
        }));
        // Hiding the surface never cancels the Python-owned Guided session.
        // The next stage can be offered again after this local response.
        if (sent) capriGuidedChoices?.Dismiss();
        return sent;
    }

    private bool SendToolRequest(string requestId, string tool, Dictionary<string, string> arguments)
    {
        if (!assistantEnabled || pendingCharacterSwitch != null || pendingStudioRequest != null) return false;
        return WriteGuiPacket(JsonSerializer.Serialize(new {
            version = 1, type = "tools.prepare", request_id = requestId, payload = new { tool, arguments },
        }));
    }

    private bool SendToolDecision(string requestId, string token, bool accepted)
    {
        if (accepted && (!assistantEnabled || pendingCharacterSwitch != null || pendingStudioRequest != null)) return false;
        return WriteGuiPacket(JsonSerializer.Serialize(new {
            version = 1, type = "tools.decision", request_id = requestId, payload = new { token, accepted },
        }));
    }

    private bool SendResearch(string requestId, string question, string provider)
    {
        if (!assistantEnabled || pendingCharacterSwitch != null || pendingStudioRequest != null) return false;
        return WriteGuiPacket(JsonSerializer.Serialize(new {
            version = 1, type = "web.research", request_id = requestId,
            payload = new { text = question, provider },
        }));
    }

    private void SendManagedGestureMicSignal(string sessionId, string action)
    {
        if (managedPack != "capri-desktop" || closing ||
            action is not ("hold" or "release" or "cancel"))
            return;
        // Reserve the passive answer path BEFORE voice.phase arrives.
        // Never display "listening" until the VoiceEngine ACK says started.
        if (action == "hold" && IsHandleCreated && !IsDisposed)
            BeginInvoke((Action)(() => {
                if (closing || IsDisposed) return;
                guiMicCaptureActive = true;
                guiMicBubblePending = true;
                guiMicQuestionAccepted = false;
                guiMicIdleAt = -1;
            }));
        var packet = JsonSerializer.Serialize(new {
            version = 1, type = "gesture.mic.signal",
            request_id = "gmic-" + Guid.NewGuid().ToString("N"),
            payload = new { action, session_id = sessionId, character = "capri" }
        });
        if (!WriteGuiPacket(packet, 512) && IsHandleCreated && !IsDisposed)
            BeginInvoke((Action)(() => {
                gestureMicListening = false;
                guiMicCaptureActive = false;
                guiMicBubblePending = false;
            }));
    }

    private void SendManagedDictationSignal(string sessionId, string action, string request)
    {
        if (managedPack != "capri-desktop" || closing ||
            action is not ("hold" or "release" or "cancel"))
            return;
        if (action == "hold" && IsHandleCreated && !IsDisposed)
            BeginInvoke((Action)(() => {
                if (closing || IsDisposed) return;
                guiMicCaptureActive = true;
                guiMicBubblePending = true;
                guiMicQuestionAccepted = false;
                guiMicIdleAt = -1;
            }));
        if (!WriteGuiPacket(JsonSerializer.Serialize(new {
            version = 2, type = "gesture.mic.signal", request_id = request,
            payload = new { action, session_id = sessionId, character = "capri",
                purpose = "dictation" }
        }), 512))
            gestureProcess.Stop();
    }

    private void SendManagedGestureLifecycle(
        string action, string sessionId, bool micAllowed, string holdPose,
        string dictationPose = "")
    {
        // Managed process signal only: no gesture frames, audio, transcript
        // or owner token. This cannot start a microphone by itself.
        if (managedPack != "capri-desktop" || closing ||
            (action != "start" && action != "exit"))
            return;
        if (dictationPose.Length != 0)
        {
            if (!WriteGuiPacket(JsonSerializer.Serialize(new {
                version = 2, type = "gesture.session",
                request_id = "gmic-" + Guid.NewGuid().ToString("N"),
                payload = new { action, session_id = sessionId, character = "capri",
                    mic_allowed = micAllowed, hold_pose = holdPose,
                    dictation_pose = dictationPose, dictation_review = false }
            }), 512)) throw new InvalidOperationException("Dictation lifecycle unavailable");
            return;
        }
        string packet = JsonSerializer.Serialize(new {
            version = 1, type = "gesture.session",
            request_id = "gmic-" + Guid.NewGuid().ToString("N"),
            payload = new {
                action, session_id = sessionId, character = "capri",
                mic_allowed = micAllowed, hold_pose = holdPose
            }
        });
        WriteGuiPacket(packet, 512);
    }

    private bool WriteGuiPacket(string packet, int maxBytes = 2048)
    {
        if (Environment.GetEnvironmentVariable("SATOU_VISUAL_EVENTS_STDIN") != "1"
            || closing)
            return false;
        try
        {
            if (System.Text.Encoding.UTF8.GetByteCount(packet) > maxBytes)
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
        StopScene(true);
        StopWalk();
        var root = FindProjectRoot();
        SpriteAssets? loaded = null;
        CapriVisualAssets? core = null;
        CapriDesktopAnimations? desktop = null;
        var report = "Missing Satou project root";
        if (root != null)
        {
            if (packId == AvatarPackStore.CorePackId)
            {
                if (!CapriVisualAssets.TryOpen(root, out core, out report))
                    packId = "default";
            }
            else if (packId != "default" &&
                     !AvatarPackStore.TryLoad(root, packId, out loaded, out report))
            {
                if (managedPack == null) packId = "default";
                else report = "Selected character assets missing; using placeholder. " + report;
            }

            if (packId == "default")
                SpriteAssets.TryLoad(root, mode, out loaded, out report);
            else if (packId == "capri-desktop")
            {
                if (CapriDesktopAnimations.TryOpen(root, out desktop))
                    report += " | original Desktop animations available";
                else
                    report += " | optional Desktop strips unavailable";
            }
        }
        var old = spriteAssets;
        var oldCore = capriVisualAssets;
        var oldDesktop = desktopAnimations;
        spriteAssets = loaded;
        capriVisualAssets = core;
        desktopAnimations = desktop;
        musicNotes?.Dispose();
        musicNotes=packId=="capri-desktop"&&desktop!=null?new CapriMusicNotes(root):null;
        musicEnjoymentMode="";
        spriteStatus = report;
        introStartedAt = reactionStartedAt = -1;
        desktopAnimationEpoch = Environment.TickCount64;
        RefreshDock();
        old?.Dispose();
        oldCore?.Dispose();
        oldDesktop?.Dispose();
        UpdateAnimationCadence();
        Invalidate();
    }

    private bool SelectPack(string id)
    {
        if (managedPack != null && id != managedPack) return false;
        if (packId == "capri-desktop" && id != "capri-desktop")
        {
            gestureProcess.RequestShutdown();
            StopPcSession();
        }
        StopScene(true);
        CancelDockHide();
        var root = FindProjectRoot();
        if (root == null || !AvatarPreferences.ValidPackId(id)) return false;
        SpriteAssets? loaded = null;
        CapriVisualAssets? core = null;
        CapriDesktopAnimations? desktop = null;
        string report;
        if (id == AvatarPackStore.CorePackId)
        {
            if (!CapriVisualAssets.TryOpen(root, out core, out report))
                return false;
        }
        else if (id == "default")
            SpriteAssets.TryLoad(root, mode, out loaded, out report);
        else if (!AvatarPackStore.TryLoad(root, id, out loaded, out report))
            return false;

        if (id == "capri-desktop")
        {
            if (CapriDesktopAnimations.TryOpen(root, out desktop))
                report += " | original Desktop animations available";
            else
                report += " | optional Desktop strips unavailable";
        }
        var old = spriteAssets;
        var oldCore = capriVisualAssets;
        var oldDesktop = desktopAnimations;
        spriteAssets = loaded;
        capriVisualAssets = core;
        desktopAnimations = desktop;
        introStartedAt = reactionStartedAt = -1;
        desktopAnimationEpoch = Environment.TickCount64;
        spriteStatus = report;
        packId = id;
        if (managedPack == null)
        {
            // Visual-only switching used to leave characterName at Satou,
            // rendering legacy gray Chat / All Chat despite Capri sprites.
            // Do not touch microphone or runtime identity permissions.
            string previewCharacter =
                CapriPreviewIdentityPolicy.CharacterForPack(packId);
            if (characterName != previewCharacter)
            {
                moodEngine.SetEnabled(false,Environment.TickCount64);
                mischief.SetEnabled(false,Environment.TickCount64); actualMischiefAuto=false; StopMischiefCue(); CancelAceWindowObservation("SESSION_CHANGED");CancelAcePossession("SESSION_CHANGED");aceWindowList=Array.Empty<CapriAceWindow>();aceWindowListAt=-1;ClearAceFace("SESSION_CHANGED");CancelAcePlan("SESSION_CHANGED",false); CancelAceSpeechAction("sesi berubah"); aceVoicePending=null; acePriorityUntil=-1;
                characterName = previewCharacter;
                chatPanel?.SwitchCharacter(previewCharacter);
                chatPanel?.ApplyCapriNightCityTheme(dockPrefs.Theme);
            }
            Text = CapriPreviewIdentityPolicy.PreviewWindowTitle(packId);
            // Appearance can change packs within an open SettingsForm.
            // Defer rebuilding until the selection event returns so the
            // Capri-only Gesture Control page and Night City theme appear
            // immediately without requiring an app restart.
            if (IsHandleCreated && settingsPanel is { IsDisposed: false } &&
                settingsPanel.SettingsPackId != packId)
                BeginInvoke((Action)(() => {
                    if (closing || IsDisposed) return;
                    if (settingsPanel is { IsDisposed: false } previous &&
                        previous.SettingsPackId != packId)
                    {
                        previous.Dispose();
                        settingsPanel = null;
                        ShowSettingsPanel();
                    }
                }));
        }
        TriggerVisual("model.switched");
        RefreshDock();
        old?.Dispose();
        oldCore?.Dispose();
        oldDesktop?.Dispose();
        frame = 0;
        phaseStartedAt = Environment.TickCount64;
        UpdateAnimationCadence();
        SetHeight(avatarHeight);
        SaveVisualPreferences();
        return true;
    }

    private void SetMotionMode(string value)
    {
        StopWalk();
        if (!AnimationPolicy.IsValid(value) || motionMode == value) return;
        StopMischiefCue();
        if(exclusiveFace && value=="static") StopLiveFace("focus-mode");
        // Switch the render policy BEFORE ending an exit; RecallOut can
        // immediately start a return entrance and must see Static already.
        motionMode = value;
        if (value == "static")
        {
            CancelHoldRest();
            if (sceneWindow != IntPtr.Zero) StopScene(true);
        }
        if (value == "static" && transit.Active)
            CompleteDockTransit();
        if (value == "static")
        {
            behavior.ClearReaction();
            introStartedAt = reactionStartedAt = -1;
        }
        RefreshDock();
        frame = 0;
        phaseStartedAt = Environment.TickCount64;
        UpdateAnimationCadence();
        Invalidate(); // Static still repaints when the user changes a setting.
        SaveVisualPreferences();
    }

    private void UpdateAnimationCadence()
    {
        int fps = spriteAssets?.FramesPerSecond(voicePhase)
            ?? (voicePhase is "speaking" or "recording" ? 12 : voicePhase == "idle" ? 4 : 6);
        string cadencePhase = voicePhase;
        if (packId == "capri-desktop" && desktopAnimations != null)
        {
            fps = desktopAnimations.StandingFps(behaviorPreferences.CapriDesktopPose);
            // Balanced honors native 24/8 FPS for smooth standing motion.
            // Eco retains its previous 1 FPS idle cap to save CPU/battery.
            // Voice speaking/recording can still reach Eco's 6 FPS limit.
            cadencePhase = motionMode == "eco" && voicePhase == "idle"
                ? "idle" : "speaking";
        }
        if (scenePose != "idle" && packId == "capri-desktop")
        {
            fps = scenePose switch {
                "sleep" => 6,
                "dance" => sceneSeated ? 30 : 16,
                "wake" or "glitch" => 15,
                _ => 30
            };
            cadencePhase = "speaking"; // Eco retains its 6-FPS cap.
        }
        if ((dragging && dragDangle ||
             CapriPhysicsActive && capriGravity.Falling) &&
            packId == "capri-desktop" && desktopAnimations?.HasClip("dangle") == true)
        {
            fps = 20;
            cadencePhase = "speaking";
        }
        if (dropRestDue >= 0 || holdRestProbeAt >= 0)
        {
            fps = Math.Max(fps, 6);
            cadencePhase = "speaking";
        }
        if (microGlitchStartedAt >= 0 || restBlinkStartedAt >= 0)
        {
            // Without a transient animation cadence, Eco's idle 1 FPS
            // can skip an entire short blink or glitch strip.
            fps = Math.Max(fps, 24);
            cadencePhase = "speaking";
        }
        if (sceneTeleportStartedAt >= 0 || (actualMotionStarted>=0 && actualMotionMode==CapriMischiefMode.Body))
        {
            fps = 30;
            cadencePhase = "speaking";
        }
        if (walk.Active || walkSettleStartedAt >= 0)
        {
            // Smooth WinForms window position at 30 FPS in Balanced, while
            // walk.png continues sampling native 12 FPS from elapsed time.
            // AnimationPolicy preserves Eco's 6 FPS and Static's 0 FPS.
            fps = AvatarWalkController.WalkRenderFps;
            cadencePhase = "speaking";
        }
        if (transit.Active)
        {
            fps = packId == "capri-desktop" &&
                behaviorPreferences.CapriDesktopPose == CapriPoseFamily.Classic
                ? 15 : 24;
            cadencePhase = "speaking"; // Eco allows max 6FPS for transit.
        }
        if (behavior.IsCapriPlayfulActive(Environment.TickCount64))
        {
            fps = Math.Max(fps, 24);
            cadencePhase = "speaking";
        }
        if (headPatPulse.Active)
        {
            fps = Math.Max(fps, 30);
            cadencePhase = "speaking";
        }
        if(musicEnjoymentMode.Length>0)
        {
            fps=Math.Max(fps,30);cadencePhase="speaking";
        }
        int interval = AnimationPolicy.Interval(motionMode, cadencePhase, fps,
            Visible && WindowState != FormWindowState.Minimized && !closing);
        if (interval == 0)
        {
            animation.Stop();
            return;
        }
        if (animation.Interval != interval) animation.Interval = interval;
        if (IsHandleCreated && !animation.Enabled) animation.Start();
    }

    private void SaveVisualPreferences()
    {
        var root = FindProjectRoot();
        var state = new AvatarPreferences(
            1, mode, chibiHeight, fullHeight, anchor,
            Left, Top, requestedTopmost, motionMode, managedPack == null ? packId : legacyPack);
        // Only visual UI state. Never write voice/chat/tool permissions.
        AvatarPreferences.TrySave(root, state);
    }

    private Size ComputeSize()
    {
        var width = spriteAssets?.WindowWidth(avatarHeight)
                    ?? Math.Max(130, (int)(avatarHeight * 0.95) + 28);
        // CapriCore expression PNGs are full-canvas. Preserve one fixed
        // window width during expression switches, with no layout jitter.
        if (packId == AvatarPackStore.CorePackId && capriVisualAssets != null)
            width = Math.Max(width, avatarHeight + 28);
        int height = avatarHeight + 10;
        if (packId == "capri-desktop" && desktopAnimations != null)
        {
            int maxPoseHeight = Math.Max(avatarHeight, Math.Max(PoseHeight("perch"),
                Math.Max(PoseHeight("laydown"), PoseHeight("sleep"))));
            width = Math.Max(width, (int)Math.Ceiling(maxPoseHeight * 440f / 384f + 28));
            height = maxPoseHeight + 10;
        }
        return new Size(width, height);
    }

    private void SetMode(string chosen)
    {
        if (chosen != "chibi" && chosen != "full") return;
        if (mode == chosen) return;
        mode = chosen;
        ReloadSpriteAssets();
        SetHeight(mode == "chibi" ? chibiHeight : fullHeight);
    }

    private void ResetPositionToPrimary()
    {
        if(exclusiveFace) StopLiveFace("body-position");
        if (sceneWindow != IntPtr.Zero) StopScene();
        StopWalk();
        var area = Screen.PrimaryScreen?.WorkingArea
                   ?? new Rectangle(0, 0, 1280, 720);
        Location = new Point(
            Math.Clamp(area.Right - Width - 24, area.Left,
                       Math.Max(area.Left, area.Right - Width)),
            Math.Clamp(area.Bottom - Height - 24, area.Top,
                       Math.Max(area.Top, area.Bottom - Height)));
    }

    private void SetAnchor(string value)
    {
        if(exclusiveFace) StopLiveFace("body-anchor");
        StopWalk();
        if (value != "left" && value != "right") return;
        if (sceneWindow != IntPtr.Zero) StopScene();
        anchor = value;
        var area = Screen.FromControl(this).WorkingArea;
        Left = value == "left" ? area.Left + 24 : area.Right - Width - 24;
        Top = Math.Clamp(Top, area.Top, Math.Max(area.Top, area.Bottom - Height));
        SendPreview();
        Invalidate();
    }

    private void SetHeight(int proposed)
    {
        if(exclusiveFace) StopLiveFace("body-resize");
        StopScene(true);
        StopWalk();
        // User resize/pose changes invalidate screen-to-dock FX anchors.
        if (transit.Active) CancelDockHide();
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
        settingsPanel?.NotifyAvatarSize(mode, avatarHeight);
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
        // Bounded managed IPC, supplied by explicit --voice --avatar.
        // Groq control is a distinct human-confirmed UI packet; Python owns
        // all API keys, per-text privacy decisions, audio and tool privileges.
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
        string endReason = "voice_feed_eof";
        int invalidPackets = 0;
        try
        {
            // Python writes UTF-8 JSONL regardless of the Windows console code page.
            // Read the redirected pipe explicitly, not Console.In's OEM encoding.
            using var reader = new StreamReader(Console.OpenStandardInput(),
                new System.Text.UTF8Encoding(false, true),
                detectEncodingFromByteOrderMarks: false, bufferSize: 4096);
            while (await reader.ReadLineAsync() is { } line)
            {
                // A malformed display-only JSON packet is not permission to
                // close the avatar and destroy the Settings window.
                try
                {
                if (line.Length > 12_000 &&
                    (line.Length > 48_000 ||
                     !(line.StartsWith("{\"version\":1,\"type\":\"correction.result\",",
                          StringComparison.Ordinal) ||
                       line.StartsWith("{\"version\":1,\"type\":\"library.result\",",
                          StringComparison.Ordinal) ||
                       line.StartsWith("{\"version\":1,\"type\":\"facts.result\",",
                          StringComparison.Ordinal) ||
                       line.StartsWith("{\"version\":1,\"type\":\"suggestions.result\",",
                          StringComparison.Ordinal)))) continue;
                if (!VisualVoicePacketGuard.TryParse(line, out var parsed))
                {
                    if (++invalidPackets <= 3)
                        Program.LogDesktopLifecycle("voice_packet_rejected");
                    continue;
                }
                using var packet = parsed!;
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
                if (packetType == "capri.command.approval.prompt")
                {
                    if (!CapriCommandApprovalWireCtr02.TryReadPrompt(root, out var prompt) ||
                        prompt is null)
                        continue;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => ApplyCapriCommandApprovalPrompt(prompt)));
                    continue;
                }
                if (packetType == "capri.command.approval.result")
                {
                    if (!root.TryGetProperty("request_id", out var approvalId) ||
                        approvalId.ValueKind != JsonValueKind.String ||
                        !System.Text.RegularExpressions.Regex.IsMatch(
                            approvalId.GetString() ?? "", "^capproval-[a-f0-9]{32}$") ||
                        !payload.TryGetProperty("status", out var approvalStatus) ||
                        approvalStatus.ValueKind != JsonValueKind.String ||
                        approvalStatus.GetString() is not (
                            "recorded" or "denied" or "expired" or "unavailable" or "cancelled"))
                        continue;
                    string approvalIdent = approvalId.GetString()!;
                    string approvalState = approvalStatus.GetString()!;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() =>
                            ApplyCapriCommandApprovalResult(approvalIdent, approvalState)));
                    continue;
                }
                if (packetType is "pc.action.preview" or "pc.action.result")
                {
                    if (!root.TryGetProperty("request_id", out var actionId) ||
                        actionId.ValueKind != JsonValueKind.String)
                        continue;
                    string? id = actionId.GetString();
                    if (id == null || !System.Text.RegularExpressions.Regex.IsMatch(
                            id, "^pca-[a-f0-9]{32}$"))
                        continue;
                    if (packetType == "pc.action.preview")
                    {
                        if (!payload.TryGetProperty("action", out var action) ||
                            action.ValueKind != JsonValueKind.String ||
                            action.GetString() != CapriPcActionWire.Action ||
                            !payload.TryGetProperty("description", out var desc) ||
                            desc.ValueKind != JsonValueKind.String ||
                            desc.GetString() != CapriPcActionWire.Description ||
                            !payload.TryGetProperty("token", out var token) ||
                            token.ValueKind != JsonValueKind.String ||
                            !System.Text.RegularExpressions.Regex.IsMatch(
                                token.GetString() ?? "", "^[a-f0-9]{32}$"))
                            continue;
                        string approvedToken = token.GetString()!;
                        if (!closing && !IsDisposed && IsHandleCreated)
                            BeginInvoke((Action)(() =>
                                ApplyPcActionPreview(id, approvedToken)));
                    }
                    else
                    {
                        if (!payload.TryGetProperty("ok", out var success) ||
                            success.ValueKind is not (JsonValueKind.True or JsonValueKind.False) ||
                            !payload.TryGetProperty("reason", out var reason) ||
                            reason.ValueKind != JsonValueKind.String ||
                            !System.Text.RegularExpressions.Regex.IsMatch(
                                reason.GetString() ?? "", "^[a-z_]{1,60}$"))
                            continue;
                        bool ok = success.GetBoolean();
                        string code = reason.GetString()!;
                        if (!closing && !IsDisposed && IsHandleCreated)
                            BeginInvoke((Action)(() => ApplyPcActionResult(id, ok, code)));
                    }
                    continue;
                }
                if (packetType == "pc.session.result")
                {
                    if (!root.TryGetProperty("request_id", out var pcId) ||
                        pcId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("accepted", out var pcAccepted) ||
                        pcAccepted.ValueKind is not (JsonValueKind.True or JsonValueKind.False) ||
                        !payload.TryGetProperty("state", out var pcState) ||
                        pcState.ValueKind != JsonValueKind.String ||
                        pcState.GetString() is not ("off" or "read_only" or "paused") ||
                        !payload.TryGetProperty("generation", out var pcGen) ||
                        !pcGen.TryGetInt64(out long pcGeneration) ||
                        !payload.TryGetProperty("sequence", out var pcSeq) ||
                        !pcSeq.TryGetInt64(out long pcSequence))
                        continue;
                    string? ident = pcId.GetString();
                    if (ident == null || ident.Length != 35 ||
                        !ident.StartsWith("pc-", StringComparison.Ordinal) ||
                        !System.Text.RegularExpressions.Regex.IsMatch(
                            ident, "^pc-[a-f0-9]{32}$"))
                        continue;
                    bool accepted = pcAccepted.GetBoolean();
                    string state = pcState.GetString()!;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() =>
                            ApplyPcSessionResult(ident, accepted, state,
                                                 pcGeneration, pcSequence)));
                    continue;
                }
                if (packetType == "productivity.result")
                {
                    if (!root.TryGetProperty("request_id", out var prodId) ||
                        prodId.ValueKind != JsonValueKind.String)
                        continue;
                    string? ident = prodId.GetString();
                    if (ident == null || ident.Length != 45 ||
                        !ident.StartsWith("productivity-", StringComparison.Ordinal))
                        continue;
                    var result = payload.Clone();
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (closing || IsDisposed) return;
                            if (reminderNotifications?.ApplyResult(ident, result) == true) return;
                            if (result.TryGetProperty("data", out var workspaceData) &&
                                workspaceData.ValueKind == JsonValueKind.Object)
                            {
                                if (workspaceData.TryGetProperty("open_category", out var category))
                                {
                                    OpenProductivityPanel(category.GetString() ?? "");
                                    return;
                                }
                                if (workspaceData.TryGetProperty("offer_error", out _))
                                {
                                    MessageBox.Show(this, result.GetProperty("message").GetString(),
                                                    "Workspace");
                                    return;
                                }
                                if (workspaceData.TryGetProperty("offer", out _))
                                {
                                    if (!CanOpenProductivity()) return;
                                    string target = workspaceData.GetProperty("category").GetString() ?? "";
                                    bool accepted = WorkspacePreview.Review(this, workspaceData);
                                    OpenProductivityPanel(target);
                                    productivityWorkspace?.ConfirmOffer(target, workspaceData, accepted);
                                    return;
                                }
                            }
                            productivityWorkspace?.ApplyResult(ident, result);
                        }));
                    continue;
                }
                if (packetType is "studio.result" or "persona.result" or "memory.result" or "library.result" or "correction.result" or "caprimem.result" or "suggestions.result" or "perception.result")
                {
                    if (!root.TryGetProperty("request_id", out var studioId) ||
                        studioId.ValueKind != JsonValueKind.String) continue;
                    var ident = studioId.GetString();
                    var result = payload.Clone();
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (closing || IsDisposed || ident == null || pendingStudioRequest != ident) return;
                            pendingStudioRequest = null;
                            if (packetType == "caprimem.result")
                                pendingCapriMemoryAt = -1;
                            if (packetType == "library.result") settingsPanel?.ApplyLibraryResult(ident, result);
                            else if (packetType == "correction.result") settingsPanel?.ApplyCorrectionResult(ident, result);
                            else if (packetType == "caprimem.result") settingsPanel?.ApplyCapriMemoryResult(ident, result);
                            else if (packetType == "suggestions.result") settingsPanel?.ApplySuggestionsResult(ident, result);
                            else if (packetType == "perception.result") settingsPanel?.ApplyPerceptionResult(ident, result);
                            else if (packetType == "memory.result") settingsPanel?.ApplyMemoryResult(ident, result);
                            else if (packetType == "persona.result") settingsPanel?.ApplyPersonalityResult(ident, result);
                            else settingsPanel?.ApplyStudioResult(ident, result);
                        }));
                    continue;
                }
                if (packetType == "groq.control.result")
                {
                    if (!root.TryGetProperty("request_id", out var groqIdent) ||
                        groqIdent.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("active", out var activeValue) ||
                        activeValue.ValueKind is not (JsonValueKind.True or JsonValueKind.False) ||
                        !payload.TryGetProperty("reason", out var groqReason) ||
                        groqReason.ValueKind != JsonValueKind.String ||
                        groqReason.GetString() is not (
                            "enabled" or "disabled" or "already_off" or "busy" or
                            "not_allowed" or "not_configured" or "unavailable" or
                            "status" or "error"))
                        continue;
                    string ident = groqIdent.GetString() ?? "";
                    bool active = activeValue.GetBoolean();
                    string reason = groqReason.GetString() ?? "";
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (pendingGroqRequestId != ident || closing ||
                                managedPack != "capri-desktop") return;
                            pendingGroqRequestId = null;
                            pendingGroqAction = null;
                            groqModeActive = active;
                            chatPanel?.ApplyGroqStatus(active);
                            settingsPanel?.ApplyCloudRouteResult(active, reason);
                            ShowSurfaceHint(reason switch {
                                "enabled" => "Groq ON — Chat dan Mic mengikuti izin transkrip; audio dan tools lokal.",
                                "disabled" => "Groq OFF — berikutnya memakai AI lokal.",
                                "already_off" => "Groq sudah OFF.",
                                "busy" => "Groq tidak diaktifkan: sesi sedang sibuk.",
                                "not_configured" => "Groq belum dikonfigurasi. Periksa flag dan API key di Python.",
                                "not_allowed" => "Groq ditolak: hanya Capri Companion terkelola.",
                                _ => "Kontrol Groq gagal; mode lama dipertahankan."
                            });
                        }));
                    continue;
                }
                if (packetType == "chat.backend")
                {
                    if (!root.TryGetProperty("request_id", out var backendId) ||
                        backendId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("provider", out var providerValue) ||
                        providerValue.ValueKind != JsonValueKind.String ||
                        providerValue.GetString() is not ("groq" or "qwen" or "local"))
                        continue;
                    string requestId = backendId.GetString() ?? "";
                    string provider = providerValue.GetString() ?? "";
                    if (requestId.Length > 45 || !requestId.StartsWith("chat-", StringComparison.Ordinal))
                        continue;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (!closing && !IsDisposed)
                                chatPanel?.ApplyGroqReplyBackend(requestId, provider);
                        }));
                    continue;
                }
                if (packetType == "character.result")
                {
                    if (!root.TryGetProperty("request_id", out var switchId) ||
                        switchId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("character", out var character) ||
                        character.ValueKind != JsonValueKind.String ||
                        character.GetString() is not ("satou" or "capri") ||
                        !payload.TryGetProperty("ok", out var accepted) ||
                        accepted.ValueKind is not (JsonValueKind.True or JsonValueKind.False) ||
                        !payload.TryGetProperty("message", out var msg) ||
                        msg.ValueKind != JsonValueKind.String)
                        continue;
                    var ident = switchId.GetString()!;
                    var next = character.GetString()!;
                    var success = accepted.GetBoolean();
                    var message = msg.GetString() ?? "";
                    if (ident.Length > 47 || message.Length > 200) continue;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (!closing && !IsDisposed)
                                ApplyCharacterResult(ident, next, success, message);
                        }));
                    continue;
                }
                if (packetType == "tools.preview")
                {
                    if (!root.TryGetProperty("request_id", out var previewId) ||
                        previewId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("token", out var tokenValue) || tokenValue.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("text", out var previewValue) || previewValue.ValueKind != JsonValueKind.String)
                        continue;
                    var requestId = previewId.GetString()!;
                    var token = tokenValue.GetString()!;
                    var text = previewValue.GetString()!;
                    if (requestId.Length <= 48 && token.Length == 32 && text.Length <= 2500 &&
                        !IsDisposed && !closing && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (!closing && !IsDisposed) chatPanel?.ShowToolPreview(requestId, token, text);
                        }));
                    continue;
                }
                if (packetType == "planner.review.result")
                {
                    // Python owner sends only source-controlled canonical
                    // public text and a one-shot, expiring review token.
                    if (!root.TryGetProperty("request_id", out var plannerId) ||
                        plannerId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("state", out var stateEl) ||
                        stateEl.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("intent", out var intentEl) ||
                        intentEl.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("token", out var tokenEl) ||
                        tokenEl.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("canonical", out var canonicalEl) ||
                        canonicalEl.ValueKind != JsonValueKind.String)
                        continue;
                    string id = plannerId.GetString() ?? "";
                    string stage = stateEl.GetString() ?? "";
                    string intent = intentEl.GetString() ?? "";
                    string token = tokenEl.GetString() ?? "";
                    string canonical = canonicalEl.GetString() ?? "";
                    if (!CapriPlannerGuiContract.IsValidReview(
                            id, stage, intent, token, canonical))
                        continue;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => ApplyPlannerReview(
                            id, stage, intent, token, canonical)));
                    continue;
                }
                if (packetType == "planner.auto_result")
                {
                    // H36-C6D: fixed, schema-checked LOCAL tool result.
                    // No arbitrary text, tool authorization or cloud packet.
                    if (!root.TryGetProperty("request_id", out var autoId) ||
                        autoId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("tool_id", out var autoTool) ||
                        autoTool.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("data", out var autoData))
                        continue;
                    string ident = autoId.GetString() ?? "";
                    string tool = autoTool.GetString() ?? "";
                    if (payload.EnumerateObject().Count() != 2 ||
                        !CapriPlannerGuiContract.IsValidAutoResult(
                            ident, tool, autoData))
                        continue;
                    var safeData = autoData.Clone();
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => ApplyPlannerAutoResult(
                            ident, tool, safeData)));
                    continue;
                }
                if (packetType == "planner.proposal")
                {
                    // Tool IDs are DISPLAY-ONLY. Must match active GUI request
                    // and prior intent before a human may opt into local
                    // ToolPermissionGateway's independent preview.
                    if (!root.TryGetProperty("request_id", out var plannerId) ||
                        plannerId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("state", out var stageEl) ||
                        stageEl.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("tool_id", out var toolEl) ||
                        toolEl.ValueKind != JsonValueKind.String)
                        continue;
                    string id = plannerId.GetString() ?? "";
                    string stage = stageEl.GetString() ?? "";
                    string tool = toolEl.GetString() ?? "";
                    if (!CapriPlannerGuiContract.IsValidProposal(id, stage, tool))
                        continue;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => ApplyPlannerProposal(
                            id, stage, tool)));
                    continue;
                }
                if(packetType=="avatar.action.voice.result")
                {
                    if(!root.TryGetProperty("request_id",out var audioId) || audioId.ValueKind!=JsonValueKind.String ||
                        !payload.TryGetProperty("outcome",out var audioOutcome) || audioOutcome.ValueKind!=JsonValueKind.String)continue;
                    string id=audioId.GetString()??"", outcome=audioOutcome.GetString()??"";
                    if(!CapriAceActionVoicePolicy.AudioId(id) || !CapriAceActionVoicePolicy.AudioOutcome(outcome))continue;
                    if(!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(()=>{ReceiveLivingVoiceOutcome(id,outcome);ReceiveAceSpeechOutcome(id,outcome);ReceiveAceBulkVoiceOutcome(id,outcome);}));
                    continue;
                }
                if (packetType == "avatar.command.reviewed")
                {
                    if(!root.TryGetProperty("request_id",out var commandId) || commandId.ValueKind!=JsonValueKind.String ||
                       !payload.TryGetProperty("action",out var commandAction) || commandAction.ValueKind!=JsonValueKind.String) continue;
                    string reviewedId=commandId.GetString() ?? "", reviewedAction=commandAction.GetString() ?? "";
                    if(!CapriAvatarCommandPolicy.VoiceId(reviewedId) || !(CapriAvatarCommandPolicy.TryId(reviewedAction,out _) || CapriAceFacePolicy.TryId(reviewedAction,out _) || CapriAcePossessionPolicy.TryWire(reviewedAction) || CapriAceWindowControlPolicy.TryWire(reviewedAction,out _,out _) || CapriBodySequencePolicy.TryWire(reviewedAction,out _) || CapriLivingControlPolicy.ValidWire(reviewedAction))) continue;
                    if(!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(()=>QueueAceVoice(reviewedId,reviewedAction)));
                    continue;
                }
                if (packetType == "voice.tool.choice")
                {
                    // H36-C5 only fixed, local owner-generated enums.
                    // No model text, UI snapshot, secret, action argument
                    // or approval token may be carried in this packet.
                    if (!root.TryGetProperty("request_id", out var voiceToolId) ||
                        voiceToolId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("stage", out var choiceStage) ||
                        choiceStage.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("tool_id", out var choiceTool) ||
                        choiceTool.ValueKind != JsonValueKind.String)
                        continue;
                    string voiceId = voiceToolId.GetString() ?? "";
                    string stage = choiceStage.GetString() ?? "";
                    string target = choiceTool.GetString() ?? "";
                    if (!CapriVoiceToolChoice.ValidPacket(voiceId, stage, target))
                        continue;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (closing || IsDisposed ||
                                packId != "capri-desktop" ||
                                characterName != "Capri" ||
                                !assistantEnabled || !voiceReady)
                                return;
                            if (stage == "choose")
                            {
                                ShowSurfaceHint(
                                    "Capri tool aktif (30 detik). F9 sebutkan tool, " +
                                    "F8 konfirmasi. Contoh: status komputer, " +
                                    "status agent desktop, ringkasan Notepad, " +
                                    "atau fokus Notepad.");
                                return;
                            }
                            if (stage == "selected")
                            {
                                if (voicePhase != "idle" ||
                                    pendingCharacterSwitch != null ||
                                    pendingStudioRequest != null ||
                                    chatPanel is null || chatPanel.IsDisposed)
                                    return;
                                chatPanel.ShowChatNear(this, owner: dock);
                                bool accepted =
                                    chatPanel.TrySelectConfirmedVoiceTool(target);
                                ShowSurfaceHint(accepted
                                    ? "Tool dipilih. Periksa pratinjau dan beri izin di Chat/Settings."
                                    : "Tool tidak tersedia atau Chat memiliki draft. " +
                                      "Pilih lewat / secara manual.");
                                return;
                            }
                            ShowSurfaceHint(stage switch {
                                "expired" => "Waktu Capri tool habis. Ucapkan 'Capri tool' lagi.",
                                "unknown" => "Nama tool belum dikenali. Ucapkan 'Capri tool' lagi.",
                                "blocked" => "Tool tidak diizinkan pada sesi ini.",
                                _ => "Pemilihan Capri tool dibatalkan."
                            });
                        }));
                    continue;
                }
                if (packetType == "voice.guided.options")
                {
                    // Fixed one-way options from Python owner only. No raw
                    // answer, secrets, model prompts or tool approval in IPC.
                    if (!root.TryGetProperty("request_id", out var guidedId) ||
                        guidedId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("stage", out var guidedStage) ||
                        guidedStage.ValueKind != JsonValueKind.String)
                        continue;
                    var optionId = guidedId.GetString() ?? "";
                    var optionStage = guidedStage.GetString() ?? "";
                    if (optionId.Length is < 6 or > 45 ||
                        !optionId.StartsWith("chat-", StringComparison.Ordinal) ||
                        optionId.AsSpan(5).IndexOfAnyExcept(
                            "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_") >= 0 ||
                        optionStage is not ("choose" or "full_offer" or "off"))
                        continue;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (closing || IsDisposed) return;
                            if (optionStage == "off")
                            {
                                capriGuidedChoices?.Dismiss();
                                return;
                            }
                            if (packId != "capri-desktop" ||
                                characterName != "Capri" ||
                                pendingCharacterSwitch != null ||
                                pendingGroqRequestId != null ||
                                chatPanel == null) return;
                            var chooser = GetCapriChoicePopup();
                            if (capriMicChoiceSuspended ||
                                voicePhase is "recording" or "confirming" ||
                                capriVoiceConfirmation is { Visible: true })
                                chooser.SuspendForMicReview(true);
                            chooser.Present(optionId, optionStage,
                                HoverVisualBounds(), Screen.FromControl(this).WorkingArea,
                                capriAnswerBox is { Visible: true }
                                    ? capriAnswerBox.Bounds : Rectangle.Empty,
                                dock is { Visible: true }
                                    ? dock.Bounds : Rectangle.Empty);
                            chooser.SetReady(voicePhase == "idle");
                            EnsureTopmost(force: true);
                        }));
                    continue;
                }
                if (packetType is "chat.result" or "chat.error" or "voice.question" or "voice.partial" or "voice.preview")
                {
                    if (!root.TryGetProperty("request_id", out var id) ||
                        id.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("text", out var textPart) ||
                        textPart.ValueKind != JsonValueKind.String)
                        continue;
                    var requestId = root.GetProperty("request_id").GetString();
                    var response = textPart.GetString() ?? "";
                    bool guidedReplay = packetType == "chat.result" &&
                        payload.TryGetProperty("guided_replay", out var replayFlag) &&
                        replayFlag.ValueKind == JsonValueKind.True;
                    // Python publishes at most 12k Unicode code points; UTF-16 may
                    // use two code units per code point (e.g. emoji).
                    if (requestId == null || response.Length > 24000) continue;
                    if (!IsDisposed && !closing && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (closing || IsDisposed) return;
                            if (packetType == "voice.partial")
                            {
                                // Playback-start text length only. No words
                                // or audio bytes are stored by the lip timer.
                                lipSync.NotePlaybackPartial(response.Length,
                                    Environment.TickCount64);
                                if(liveFace!=null && packId=="capri-desktop" &&
                                    characterName=="Capri" && pendingCharacterSwitch==null)
                                    speechAccent.Note(requestId,response,Environment.TickCount64);
                                NoteLiveCaption(requestId, response);
                                if (packId == "capri-desktop") Invalidate();
                            }
                            if (packetType is "chat.result" or "chat.error")
                                productivityWorkspace?.ApplyChatResult(
                                    requestId, response, packetType == "chat.error");
                            if (packetType == "voice.preview")
                                capriVoiceConfirmation?.AcknowledgeEdit(response);
                            if (chatPanel == null) return;
                            switch (packetType)
                            {
                                case "voice.preview": chatPanel.ShowVoicePreview(response); break;
                                case "voice.question":
                                    if (guiMicBubblePending)
                                        guiMicQuestionAccepted = true;
                                    chatPanel.ShowVoiceQuestion(requestId, response);
                                    break;
                                case "voice.partial": chatPanel.ShowPartial(requestId, response); break;
                                default: chatPanel.ShowAnswer(
                                    requestId, response,
                                    packetType == "chat.error", guidedReplay); break;
                            }
                        }));
                    continue;
                }
                if (packetType == "voice.face.caption")
                {
                    if (!payload.TryGetProperty("text", out var captionValue) ||
                        captionValue.ValueKind != JsonValueKind.String) continue;
                    var captionText = captionValue.GetString() ?? "";
                    if (captionText.Length > 24000) continue;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => { if (!closing && !IsDisposed)
                            NoteLiveCaption("face-direct", captionText, direct: true); }));
                    continue;
                }
                if (packetType == "voice.confirm.prompt")
                {
                    if (!root.TryGetProperty("request_id", out var confirmationId) ||
                        confirmationId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("text", out var transcriptValue) ||
                        transcriptValue.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("message", out var dialogueValue) ||
                        dialogueValue.ValueKind != JsonValueKind.String)
                        continue;
                    string? ident = confirmationId.GetString();
                    string? transcript = transcriptValue.GetString();
                    string? dialogue = dialogueValue.GetString();
                    bool openEditor = payload.TryGetProperty("open_editor", out var editorFlag) &&
                        editorFlag.ValueKind == JsonValueKind.True;
                    if (ident == null || ident.Length != 40 ||
                        !ident.StartsWith("confirm-", StringComparison.Ordinal) ||
                        transcript == null || transcript.Length > 500 ||
                        dialogue == null || dialogue.Length > 1200)
                        continue;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (closing || IsDisposed || characterName != "Capri" ||
                                pendingCharacterSwitch != null ||
                                voicePhase is not ("confirming" or "processing")) return;
                            // The transcript confirmation popup has priority.
                            // Guided session and TTL are retained in the owner;
                            // only its overlapping Windows HWND is hidden.
                            capriMicChoiceSuspended = true;
                            capriGuidedChoices?.SuspendForMicReview(true);
                            ShowCapriReviewBubble(dialogue);
                            capriVoiceConfirmation ??= new CapriVoiceConfirmationPopup(
                                dockPrefs.Theme,
                                (action, text) => { SendCapriVoiceConfirmation(action, text); },
                                text => ShowCapriReviewBubble(
                                    "Oke, aku dengar koreksinya begini. Sudah benar? “" + text + "”"),
                                OpenCapriVoiceCorrection);
                            capriVoiceConfirmation.Present(ident, transcript,
                                HoverVisualBounds(), Screen.FromControl(this).WorkingArea,
                                capriAnswerBox is { Visible: true }
                                    ? capriAnswerBox.Bounds : Rectangle.Empty,
                                dock is { Visible: true }
                                    ? dock.Bounds : Rectangle.Empty);
                            if (openEditor) OpenCapriVoiceCorrection(transcript);
                            // The separate review HWND must be above the
                            // dock immediately, not one animation tick later.
                            EnsureTopmost(force: true);
                        }));
                    continue;
                }
                if (packetType == "avatar.headpat.voice.state")
                {
                    if (!root.TryGetProperty("request_id", out var patId) || patId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("state", out var patState) || patState.ValueKind != JsonValueKind.String)
                        continue;
                    string? id = patId.GetString(), state = patState.GetString();
                    if (id == null || id.Length != 36 || !id.StartsWith("pat-", StringComparison.Ordinal) ||
                        state is not ("started" or "speaking" or "done" or "cancelled")) continue;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => { if (!closing && !IsDisposed) ApplyPatVoiceState(id, state); }));
                    continue;
                }
                if (packetType == "voice.ready")
                {
                    if (!payload.TryGetProperty("ready", out var ready) ||
                        ready.ValueKind != JsonValueKind.True) continue;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            voiceReady = true;
                            TryStartPreferredGroq();
                            if (!closing && !IsDisposed) LivingVoiceReady();
                        }));
                    continue;
                }
                if (packetType == "capri.screen.result")
                {
                    if (!root.TryGetProperty("request_id", out var screenId) ||
                        screenId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("state", out var screenState) ||
                        screenState.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("file", out var screenFile) ||
                        screenFile.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("count", out var screenCount) ||
                        !screenCount.TryGetInt32(out int hits) ||
                        !payload.TryGetProperty("source", out var screenSource) ||
                        screenSource.ValueKind != JsonValueKind.String) continue;
                    string id = screenId.GetString()!, state = screenState.GetString()!,
                        file = screenFile.GetString()!, source = screenSource.GetString()!;
                    if (!closing && IsHandleCreated && !IsDisposed)
                        BeginInvoke((Action)(() => CompleteCapriScreen(id, state, file, hits, source)));
                    continue;
                }
                if (packetType == "gesture.dictation.state")
                {
                    if (!root.TryGetProperty("request_id", out var dictationId) ||
                        dictationId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("session_id", out var dictationSession) ||
                        dictationSession.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("state", out var dictationState) ||
                        dictationState.ValueKind != JsonValueKind.String) continue;
                    string state = dictationState.GetString()!;
                    if (gestureProcess.AcceptDictationStatus(dictationSession.GetString()!,
                            dictationId.GetString()!, state) &&
                        !closing && !IsDisposed && IsHandleCreated)
                    {
                        string hint = gestureProcess.DictationStatus;
                        BeginInvoke((Action)(() => {
                            if (closing || IsDisposed) return;
                            ShowSurfaceHint(hint);
                            if (state is not ("recording" or "transcribing"))
                            {
                                guiMicCaptureActive = false;
                                guiMicBubblePending = false;
                                guiMicQuestionAccepted = false;
                            }
                        }));
                    }
                    continue;
                }
                if (packetType == "gesture.mic.state")
                {
                    if (!payload.TryGetProperty("state", out var stateValue) ||
                        stateValue.ValueKind != JsonValueKind.String ||
                        stateValue.GetString() is not (
                            "started" or "ended" or "cancelled" or "failed"))
                        continue;
                    string micState = stateValue.GetString()!;
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (closing || IsDisposed) return;
                            if (micState == "started" && voicePhase == "recording")
                            {
                                gestureMicListening = true;
                                guiMicCaptureActive = true;
                                guiMicBubblePending = true;
                                guiMicQuestionAccepted = false;
                                RefreshGestureMicListeningBubble();
                            }
                            else
                            {
                                gestureMicListening = false;
                                if (capriReviewBubbleActive)
                                    EndCapriReviewBubble();
                                if (micState is "cancelled" or "failed")
                                {
                                    guiMicCaptureActive = false;
                                    guiMicBubblePending = false;
                                    guiMicQuestionAccepted = false;
                                }
                            }
                        }));
                    continue;
                }
                if (packetType == "voice.control.result")
                {
                    if (!root.TryGetProperty("request_id", out var controlId) ||
                        controlId.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("ok", out var ok) ||
                        ok.ValueKind is not (JsonValueKind.True or JsonValueKind.False) ||
                        !payload.TryGetProperty("reason", out var reason) ||
                        reason.ValueKind != JsonValueKind.String ||
                        !payload.TryGetProperty("phase", out var controlPhase) ||
                        controlPhase.ValueKind != JsonValueKind.String)
                        continue;
                    var ident = controlId.GetString();
                    var controlReason = reason.GetString();
                    if (ident == null || ident.Length > 45 ||
                        controlReason is not ("started" or "stopped" or
                            "busy" or "unavailable" or "error") ||
                        controlPhase.GetString() is not
                            ("idle" or "recording" or "processing" or "confirming" or "speaking"))
                        continue;
                    bool accepted = ok.GetBoolean();
                    if (!closing && !IsDisposed && IsHandleCreated)
                        BeginInvoke((Action)(() => {
                            if (closing || IsDisposed || pendingMicRequestId != ident)
                                return;
                            pendingMicRequestId = null;
                            if (!accepted)
                            {
                                if (voicePhase != "recording")
                                {
                                    guiMicCaptureActive = false;
                                    guiMicBubblePending = false;
                                    guiMicQuestionAccepted = false;
                                }
                                ShowSurfaceHint(controlReason == "error"
                                    ? "Perangkat Mic gagal dibuka; periksa audio di terminal."
                                    : "Voice sedang sibuk; gunakan F9 atau ESC bila perlu.");
                            }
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
                    string previousVoicePhase = voicePhase;
                    if (value == "recording" && previousVoicePhase != "recording" &&
                        !guiMicCaptureActive)
                    {
                        // This was keyboard F9, not our Mic-button session.
                        // Never let a stale no-speech GUI timeout suppress its
                        // normal full-Chat auto-open behavior.
                        guiMicBubblePending = false;
                        guiMicQuestionAccepted = false;
                        guiMicIdleAt = -1;
                    }
                    if (voicePhase != value)
                    {
                        phaseStartedAt = Environment.TickCount64;
                        frame = 0;
                    }
                    if (value != "idle")
                    {
                        CancelDockHide();
                        // Perch and lying poses can remain active while talking.
                        // Sleep, dance and glitches yield to voice immediately.
                        if (scenePose is "sleep" or "dance" or "glitch")
                            StopScene(true);
                    }
                    lipSync.SetPhase(value, Environment.TickCount64);
                    speechAccent.SetPhase(value);
                    var localMoodEvent=CapriMoodEngine.PhaseEvent(previousVoicePhase,value,
                        patVoiceId!=null || patVoiceOwned || patVoiceEnding);
                    if(localMoodEvent.HasValue) NoteLocalMood(localMoodEvent.Value,Environment.TickCount64);
                    if (voicePhase != value)
                        pendingMicRequestId = null;
                    voicePhase = value;
                    if(value is "recording" or "confirming")CancelAceSpeechAction("input suara baru");
                    if (value is "idle" or "recording" or "confirming") ClearLiveCaption();
                    if (value == "idle" && patVoiceEnding) patVoiceOwned = patVoiceEnding = false;
                    if (value is "recording" or "confirming") ClearPatReaction();
                    if (value is "recording" or "confirming")
                        capriMicChoiceSuspended = true;
                    else if (value == "idle")
                        capriMicChoiceSuspended = false;
                    if (capriMicChoiceSuspended)
                        capriGuidedChoices?.SuspendForMicReview(true);
                    if (previousVoicePhase == "confirming" && value != "confirming")
                    {
                        // A confirmed transcript must produce the same passive
                        // Capri bubble as a GUI Mic question, not auto-open Chat.
                        if (value == "processing" &&
                            capriVoiceConfirmation is { Visible: true })
                        {
                            guiMicBubblePending = true;
                            guiMicQuestionAccepted = false;
                        }
                        capriVoiceConfirmation?.Dismiss();
                        EndCapriReviewBubble();
                    }
                    capriHoverBar?.SetVoicePhase(value, phaseStartedAt);
                    if (value != "idle") { CancelHoldRest(); introStartedAt = -1; }
                    behavior.UpdateVoicePhase(value, Environment.TickCount64);
                    chatPanel?.NotifyVoicePhase(value);
                    // Restore a STILL-valid choice after Mic review has
                    // ended. A user-clicked Tutup or an owner "off" event
                    // clears PendingId, so neither can resurrect old buttons.
                    if (value == "idle" && !capriMicChoiceSuspended &&
                        capriVoiceConfirmation is not { Visible: true })
                        capriGuidedChoices?.SuspendForMicReview(false);
                    capriGuidedChoices?.SetReady(value == "idle" &&
                        !capriMicChoiceSuspended &&
                        capriVoiceConfirmation is not { Visible: true });
                    bool autoOpen = chatPanel?.TakeVoiceAutoOpen(value) == true;
                    // GUI Mic routes its reply through the same passive Capri
                    // bubble as text answers. An explicitly opened Chat/All
                    // Chat remains visible and takes priority over the bubble.
                    if (CapriMicReplyPolicy.ShouldAutoOpenChat(
                            guiMicBubblePending, autoOpen))
                    {
                        Form target = Visible || dock == null ? this : dock;
                        chatPanel?.ShowNear(target, activate: false,
                            owner: dock, above: target == dock);
                    }
                    if (previousVoicePhase == "recording" && value != "recording")
                    {
                        guiMicCaptureActive = false;
                        if (gestureMicListening)
                        {
                            gestureMicListening = false;
                            EndCapriReviewBubble();
                        }
                    }
                    if (guiMicBubblePending && value == "idle")
                    {
                        if (previousVoicePhase is "speaking" or "processing" or "confirming")
                        {
                            guiMicBubblePending = false;
                            guiMicQuestionAccepted = false;
                            guiMicIdleAt = -1;
                        }
                        else
                            guiMicIdleAt = Environment.TickCount64;
                    }
                    else if (value != "idle")
                        guiMicIdleAt = -1;
                    RefreshDock();
                    status = "Voice: " + value;
                    UpdateAnimationCadence();
                    Invalidate();
                }));
                }
                catch (Exception packetError) when (
                    VisualVoicePacketGuard.IsRecoverablePacketError(packetError))
                {
                    // The next newline remains trustworthy; no raw packet
                    // text or personal conversation content is logged.
                    if (++invalidPackets <= 3)
                        Program.LogDesktopLifecycle("voice_packet_invalid");
                    continue;
                }
            }
        }
        catch (Exception ex) when (ex is IOException or JsonException
                                   or InvalidOperationException
                                   or ObjectDisposedException
                                   or System.Text.DecoderFallbackException)
        {
            // A transport error is different from a bad packet. The owner
            // terminal continues independently while desktop logs the
            // actual reason before performing existing cleanup.
            endReason = "voice_feed_error_" + ex.GetType().Name;
        }
        finally
        {
            Program.LogDesktopLifecycle(endReason);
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
        moodEngine.SetEnabled(false,Environment.TickCount64);
        mischief.SetEnabled(false,Environment.TickCount64); actualMischiefAuto=false; StopMischiefCue(); CancelAceWindowObservation("SESSION_CHANGED");CancelAcePossession("SESSION_CHANGED");aceWindowList=Array.Empty<CapriAceWindow>();aceWindowListAt=-1;ClearAceFace("SESSION_CHANGED");CancelAcePlan("SESSION_CHANGED",false); CancelAceSpeechAction("sesi berubah"); aceVoicePending=null; acePriorityUntil=-1;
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
        if(exclusiveFace) return;
        long patNow = Environment.TickCount64;
        livePatPressAt = -1;
        // A second left click during a running escape is consumed, never
        // queued or used to restart the same transition.
        if (e.Button == MouseButtons.Left && patEscape && sceneTeleportStartedAt >= 0) return;
        patEscapePressAt = patOwnPressAt = -1;
        if (e.Button == MouseButtons.Left)
        {
            if (CapriHeadPatEscapePolicy.CanRepeat(true,
                headPatTolerance.Blocked(patNow, headPatToleranceSettings),
                headPatToleranceSettings.Teleport && !stayTeleport,
                CanPresentPatReaction(allowOwnVoice: true), AieLocalContext().Transitioning))
                patEscapePressAt = patNow;
            // Keep a pending voice ACK or text reaction alive through a
            // normal short click, even before the owner starts speaking.
            if (patHintUntil >= 0) patOwnPressAt = patNow;
        }
        else ClearPatHint();
        if (patEscape) { patEscape = patEscapeRepeat = false; CancelSceneTeleport(); }
        StopHeadRub();
        if (e.Button != MouseButtons.Left) CancelHeadPat();
        if (e.Button == MouseButtons.Right)
        {
            radialMenu?.Cancel();
            categoryMenu?.Close();
            cascadeMenu?.Close();
            rightPressScreen = PointToScreen(e.Location);
            rightPending = true;
            rightHeld = false;
            rightHold.Stop();
            rightHold.Start();
            return;
        }
        if (e.Button != MouseButtons.Left) return;
        BeginHeadPatPress(PointToScreen(e.Location), Environment.TickCount64);
        if(liveFace != null && (headPatPressAt>=0 || patOwnPressAt>=0 || patEscapePressAt>=0 ||
            headPatEnabled && headPatToleranceSettings.Enabled &&
                headPatTolerance.Blocked(patNow,headPatToleranceSettings)))
            livePatPressAt=patNow;
        SetRestVisualSuppressed(false, Environment.TickCount64);
        CancelHoldRest();
        CancelDockHide();
        CancelSceneTeleport();
        mouseStart = MousePosition;
        windowStart = Location;
        dragMoved = dragDangle = holdRestSettled = false;
        dragSurface = Rectangle.Empty;
        dragSurfaceWindow = IntPtr.Zero;
        if (packId == "capri-desktop" && sceneSeated)
        {
            if (sceneWindow != IntPtr.Zero)
            {
                // Remember the support even if the app disappears just
                // as the user grabs the avatar.
                dragSurfaceWindow = sceneWindow;
                CompanionWindowSurfaces.TryBounds(sceneWindow, out dragSurface);
            }
            else if (sceneOnDock && DockSeatSupport is { Visible: true, IsDisposed: false } seatSupport)
                dragSurface = seatSupport.Bounds;
            else if (!sceneIconBounds.IsEmpty)
                dragSurface = sceneIconBounds;
            else if (sceneOnTaskbar)
            {
                var screen = Screen.FromControl(this);
                var work = screen.WorkingArea;
                dragSurface = Rectangle.FromLTRB(work.Left, work.Bottom,
                    work.Right, screen.Bounds.Bottom);
            }
            if (!dragSurface.IsEmpty)
                dragSurfaceAnchorY = dragSurface.Top - Top;
        }
        dragWasFloating = capriGravity.Floating;
        dragWasFalling = capriGravity.Falling;
        capriGravity.Suspend();
        dragging = true;
        Capture = true;
        EnsureTopmost(force: true);
    }

    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        if(exclusiveFace) return;
        if (!dragging) { TrackHeadRub(PointToScreen(e.Location), Environment.TickCount64); return; }
        Point pointer = MousePosition;
        Point priorLocation = Location;
        int dx = pointer.X - mouseStart.X;
        int dy = pointer.Y - mouseStart.Y;
        if (Math.Abs(dx) + Math.Abs(dy) <= 6 && !dragMoved) return;
        if (!dragMoved)
        {
            CancelHeadPat();
            PlayCapriSfx("drag");
        }
        dragMoved = true;
        // Drag moves the avatar without turning it, including dangle.
        lastFacingDirection = CompanionScenePolicy.FacingDuringDrag(
            lastFacingDirection);

        Point proposed = new(windowStart.X + dx, windowStart.Y + dy);
        Rectangle screen = Screen.FromPoint(pointer).Bounds;
        // Taskbar/window rest poses may already extend below the screen.
        // Do not classify valid bottom overflow as a lifted dangle.
        int overflow = packId == "capri-desktop"
            ? CompanionScenePolicy.BottomOverflowAllowance(Size, avatarHeight) : 0;
        var dragBounds = Rectangle.FromLTRB(screen.Left, screen.Top,
            screen.Right, screen.Bottom + overflow);
        bool hanging = CompanionScenePolicy.OutsideSafeArea(
            proposed, Size, dragBounds);
        bool useDangle;
        if (dragSurfaceWindow != IntPtr.Zero || !dragSurface.IsEmpty)
        {
            bool hadSurface = !dragSurface.IsEmpty;
            bool valid = dragSurfaceWindow == IntPtr.Zero ||
                CompanionWindowSurfaces.TryBounds(dragSurfaceWindow, out dragSurface);
            useDangle = dragDangle || !hadSurface || !valid ||
                !CompanionScenePolicy.OnSupportedLedge(proposed, Size,
                    dragSurface, dragSurfaceAnchorY, Point.Empty);
        }
        else
            useDangle = dragDangle || CompanionScenePolicy.UseDangleWhileDragging(
                scenePose, dx, dy, hanging);
        if (useDangle && !dragDangle)
            dragDangleStartedAt = Environment.TickCount64;
        bool changedDangle = dragDangle != useDangle;
        dragDangle = useDangle;
        Location = packId == "capri-desktop"
            ? CompanionScenePolicy.FreeDrag(proposed, Size, screen, avatarHeight)
            : CompanionScenePolicy.ClampDrag(proposed, Size,
                screen, avatarHeight, false);
        if (changedDangle) UpdateAnimationCadence();
        // Preserve the actual window/taskbar anchor while sliding along it.
        // A detached avatar can settle again during the same mouse hold.
        if (useDangle)
        {
            holdRestSettled = false;
            sceneWindow = IntPtr.Zero;
            relativeAnchorWindow = IntPtr.Zero;
            sceneOnTaskbar = false;
            sceneOnDock = false;
            dockSeatOverlay = null;
            sceneIconBounds = Rectangle.Empty;
            SetRestVisualSuppressed(false, Environment.TickCount64);
            if (CanHoldRest() && (Location != priorLocation || changedDangle ||
                (dropRestDue >= 0 && pointer != dropRestPointer)))
            {
                CancelHoldRest();
                holdRestProbeAt = Environment.TickCount64 + 120;
            }
        }
        else CancelHoldRest();
        EnsureTopmost();
        Invalidate();
    }

    protected override void OnMouseLeave(EventArgs e)
    {
        base.OnMouseLeave(e);
        StopHeadRub();
    }

    protected override void OnMouseUp(MouseEventArgs e)
    {
        base.OnMouseUp(e);
        if(exclusiveFace) return;
        if (e.Button == MouseButtons.Right)
        {
            rightHold.Stop();
            bool shortClick = rightPending && !rightHeld;
            if (rightHeld) radialMenu?.Complete(Control.MousePosition);
            rightPending = false;
            rightHeld = false;
            if (shortClick)
            {
                if (packId == "capri-desktop") OpenCapriQuickInput();
                else OpenChatPanel();
            }
            return;
        }
        if (e.Button == MouseButtons.Left)
        {
            bool clicked = dragging && !dragMoved;
            livePatPressAt=-1;
            bool escapeTap = clicked && CapriHeadPatPolicy.ShortPress(patEscapePressAt,
                Environment.TickCount64, dragMoved) &&
                CapriHeadPatPolicy.WithinTapSlop(mouseStart, PointToScreen(e.Location)) &&
                headPatTolerance.Blocked(Environment.TickCount64, headPatToleranceSettings);
            bool cooldownTap=clicked && patHintUntil>Environment.TickCount64 &&
                CapriHeadPatPolicy.ShortPress(patOwnPressAt,Environment.TickCount64,dragMoved) &&
                CapriHeadPatPolicy.WithinTapSlop(mouseStart,PointToScreen(e.Location));
            patEscapePressAt = patOwnPressAt = -1;
            bool deferHeadPat = clicked && scenePose != "sleep" && (headPatPressAt >= 0 || escapeTap || cooldownTap);
            bool exceeded = dragging && dragMoved && dragDangle;
            CancelHoldRest();
            if(dragging && dragMoved)PlayCapriSfx("drop");
            dragging = false;
            holdRestSettled = false;
            dragDangle = false;
            dragSurface = Rectangle.Empty;
            dragSurfaceWindow = IntPtr.Zero;
            if (clicked)
            {
                if (scenePose == "sleep") SetScenePose("wake");
                else if (!deferHeadPat) TriggerVisual("avatar.clicked");
            }
            else if (exceeded)
            {
                // Dangle exists ONLY during the hold/drag. Release must
                // restore normal standing, not replay dangle for 1.8s.
                StopScene(false);
            }
            // Do not modify dangle artwork or facing during mouse hold.
            // Only the release chooses fall vs rare/repeated idle-hover.
            if (CapriPhysicsActive && scenePose == "idle")
            {
                if (dragMoved)
                {
                    long releaseTime = Environment.TickCount64;
                    if (!TrySnapSurfaceOnRelease(Control.MousePosition, releaseTime))
                        capriGravity.Release(Location, Size,
                            Screen.FromControl(this).Bounds,
                            releaseTime, sceneRandom.NextDouble(),
                            behaviorPreferences.CapriFloatingReleaseChance,
                            behaviorPreferences.CapriFloatingRepeatDrops,
                            behaviorPreferences.CapriFloatingRepeatRadius);
                }
                else capriGravity.RestoreAfterStationaryPress(
                    dragWasFloating, dragWasFalling, Environment.TickCount64);
            }
            // Resolve direct taps after restoring the pre-press gravity state.
            if (escapeTap)
            {
                Capture = false;
                TryPatEscape(repeat: true);
            }
            else if (deferHeadPat && !cooldownTap && !FinishHeadPatPress(PointToScreen(e.Location), Environment.TickCount64))
                TriggerVisual("avatar.clicked");
            headPatPressAt = -1;
            dragWasFloating = dragWasFalling = false;
            if (dragMoved && !exceeded && sceneWindow != IntPtr.Zero)
            {
                RememberWindowAnchor();
                nextWindowCheck = Environment.TickCount64;
            }
            if (dragMoved && !exceeded && sceneSeated && sceneOnDock &&
                DockSeatSupport is { Visible: true, IsDisposed: false } seatSupport)
            {
                // Sliding along the dock changes the seat's local anchor.
                // Rebase it on mouse-up so the follow timer cannot snap
                // Capri back to the old horizontal position.
                dockSeatLocalX = CapriDockSeatPolicy.LocalCenterX(
                    seatSupport.Bounds, Location, Width);
                dockSeatPreviousBounds = seatSupport.Bounds;
            }
            if (sceneSeated && (sceneOnDock || sceneOnTaskbar))
                UpdateScreenSurfaceFacing();
            EnsureTopmost(force: true);
            UpdateAnimationCadence();
            Invalidate();
            if (dragMoved) SaveVisualPreferences();
        }
        Capture = false;
    }

    protected override void OnMouseCaptureChanged(EventArgs e)
    {
        base.OnMouseCaptureChanged(e);
        if (!dragging || Capture) return;
        patEscapePressAt = patOwnPressAt = -1;
        CancelHeadPat();
        // Capture can be lost without mouse-up (Alt-Tab or another window).
        bool detached = dragMoved && dragDangle;
        CancelHoldRest();
        dragging = dragDangle = holdRestSettled = false;
        dragSurface = Rectangle.Empty;
        dragSurfaceWindow = IntPtr.Zero;
        if (detached) StopScene(false);
        else if (sceneWindow != IntPtr.Zero) RememberWindowAnchor();
        if (CapriPhysicsActive && scenePose == "idle")
        {
            // Lost capture without mouse-up still ends a real drag.
            // Only a stationary click may preserve the old floating lock.
            if (dragMoved) capriGravity.BeginFall(Environment.TickCount64);
            else capriGravity.RestoreAfterStationaryPress(
                dragWasFloating, dragWasFalling, Environment.TickCount64);
        }
        dragWasFloating = dragWasFalling = false;
        EnsureTopmost(force: true);
        UpdateAnimationCadence();
        Invalidate();
    }

    protected override void OnMouseWheel(MouseEventArgs e)
    {
        base.OnMouseWheel(e);
        if(exclusiveFace) return;
        SetHeight(avatarHeight + (e.Delta > 0 ? 20 : -20));
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var now = Environment.TickCount64;
        var visual = behavior.Snapshot(now, behaviorPreferences, motionMode);
        var g = e.Graphics;
        g.Clear(TransparentColor);
        if(exclusiveFace && !modePaintBody) return;
        ApplyMischiefBodyHide(g,now);
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        if(DrawModeBody(g,now)) return;
        if(DrawMischiefExplorePose(g,now)) return;
        var size = avatarHeight / 200f;
        var width = 180f * size;
        var left = (Width - width) / 2f;
        var top = Height - avatarHeight - 7f;
        string musicMode=musicEnjoymentMode.Length>0?CurrentMusicEnjoyment():"";
        long musicAge=Math.Max(0,now-musicEnjoymentStarted);
        GraphicsState? idleSwayPaint = null;
        // Voice phases (recording / processing / speaking) only select
        // lips and expression artwork. They must NOT freeze floating idle
        // body bob/sway or remove the configured shadow while the user
        // talks with Capri. Physics, drag, walking and teleport still win.
        if (CapriIdleMotionPolicy.ShouldBobAndSway(
                CapriPhysicsActive, scenePose == "idle", dragging,
                walk.Active, capriGravity.Falling,
                transit.Active || dockExit.Active,
                sceneTeleportStartedAt >= 0, motionMode == "static"))
        {
            idleSwayPaint = g.Save();
            var musicAccent=musicMode=="float"?CapriMusicEnjoymentPolicy.FloatAccent(musicAge,avatarHeight):PointF.Empty;
            g.TranslateTransform(CapriGravityMotion.SwayX(now)+musicAccent.X,
                CapriGravityMotion.BobY(now, capriGravity.Hovering(now))+musicAccent.Y);
        }
        GraphicsState? headPatPaint = null;
        GraphicsState? playfulPaint = null;
        if (visual.Source == CompanionBehavior.CapriPlayfulEvent && reactionStartedAt >= 0)
        {
            playfulPaint = g.Save();
            g.TranslateTransform(0, -CompanionBehavior.CapriPlayfulLift(
                now - reactionStartedAt, avatarHeight));
        }

        // S11-D2B: the optional CapriCore single-frame expression pack
        // supplements (never replaces) the original idle/speaking animation.
        // When the user has not imported extra art, the legacy behavior stays.
        bool painted = false;
        if (capriVisualAssets != null && packId == AvatarPackStore.CorePackId &&
            voicePhase == "idle" && introStartedAt >= 0 &&
            motionMode != "static")
        {
            try
            {
                painted = capriVisualAssets.TryDrawIntro(g,
                    now - introStartedAt, avatarHeight, Width, Height);
            }
            catch (Exception exc) when (exc is ArgumentException
                or System.Runtime.InteropServices.ExternalException
                or InvalidOperationException or OutOfMemoryException)
            {
                painted = false;
            }
            if (!painted) introStartedAt = -1;
        }
        if (!painted && capriVisualAssets != null && packId == AvatarPackStore.CorePackId)
        {
            bool nearVerticalDock = false;
            string dockSide = "none";
            if (dock != null && dockPrefs.Orientation == "vertical")
            {
                var spawn = DockSpawn.Resolve(dock.Bounds, Size,
                    Screen.FromControl(dock).WorkingArea, dockPrefs.SpawnSide,
                    dockPrefs.Orientation);
                nearVerticalDock = Math.Abs(Left - spawn.Position.X) <= 12 &&
                                   Math.Abs(Top - spawn.Position.Y) <= 12;
                dockSide = spawn.Side;
            }
            string? asset = CapriVisualPolicy.Pick(voicePhase, visual.Expression,
                visual.Blink, nearVerticalDock, dockSide);
            // Core has its own neutral and attentive frames. Never display
            // Capri Desktop's original idle/speaking strips for this pack.
            asset ??= voicePhase == "speaking" &&
                visual.Expression == "attentive"
                ? "capri-idle-attentive.png" : "capri-neutral.png";
            if (asset != null)
            {
                try { painted = capriVisualAssets.TryDraw(g, asset, avatarHeight, Width, Height); }
                catch (Exception exc) when (exc is ArgumentException
                    or System.Runtime.InteropServices.ExternalException
                    or InvalidOperationException or OutOfMemoryException)
                {
                    // Broken optional art falls back to the original sprite.
                    painted = false;
                }
            }
        }

        // Dock recall/hide also uses the original seated/lying native strips.
        // Draw before ordinary pose rendering; Ribbons remains an overlay.
        if (!painted && desktopAnimations != null &&
            packId == "capri-desktop" && transit.Active)
        {
            bool outbound = transit.Current is
                (DockTransitSequence.Stage.DismissOut or
                 DockTransitSequence.Stage.RecallOut);
            string baseClip = outbound ? dockSurfaceLeaveClip : dockSurfaceArriveClip;
            if (baseClip.Length > 0)
            {
                int facing = outbound ? dockSurfaceLeaveFacing : dockSurfaceArriveFacing;
                string native = CapriSurfaceTeleportPolicy.RenderClip(
                    baseClip, facing, desktopAnimations.HasClip);
                int index = CapriSurfaceTeleportPolicy.Frame(native,
                    transit.Progress(now));
                try
                {
                    painted = desktopAnimations.Draw(g, native, 0,
                        ClipDisplayHeight(native, outbound ? "perch" : scenePose),
                        Width, Height,
                        flipHorizontal: CapriPerchFacingPolicy.FlipPerch(facing),
                        holdFrame: index);
                }
                catch (Exception ex) when (ex is ArgumentException or
                    InvalidOperationException or OutOfMemoryException or
                    System.Runtime.InteropServices.ExternalException)
                {
                    // Missing optional native art falls through to existing FX.
                }
            }
        }

        // During a seated/lying surface relocation, paint the destination
        // emote immediately after the hidden warp. Otherwise the previous
        // pipeline flashed an upright idle sprite through the arrival fade.
        if (!painted && desktopAnimations != null &&
            packId == "capri-desktop" && sceneTeleportMoved &&
            sceneTeleportStartedAt >= 0 && !sceneTeleportArrive &&
            sceneSurfaceArriveClip.Length == 0 &&
            sceneAfterTeleport is ("perch" or "laydown" or "sleep" or "dance" or "glitch"))
        {
            try
            {
                painted = desktopAnimations.Draw(g, sceneAfterTeleport,
                    sceneAfterTeleport == "glitch" ? 0L : Math.Max(0, now - sceneTeleportStartedAt -
                        sceneTeleportDurationMs / 2),
                    ClipDisplayHeight(sceneAfterTeleport, sceneAfterTeleport), Width, Height,
                    flipHorizontal: sceneAfterTeleport is ("perch" or "laydown")
                        ? CapriPerchFacingPolicy.FlipPerch(lastFacingDirection)
                        : AvatarWalkController.FlipStanding(lastFacingDirection));
            }
            catch (Exception ex) when (ex is ArgumentException or
                InvalidOperationException or OutOfMemoryException or
                System.Runtime.InteropServices.ExternalException)
            {
                // Invalid optional art always falls back to normal drawing.
            }
        }

        // Native surface leave/arrival strips surround the same transparent
        // Ribbons transit. They are NOT a replacement FX or an extra pose
        // mutation: departure uses the old seat/facing, arrival uses target.
        if (!painted && desktopAnimations != null &&
            packId == "capri-desktop" && sceneTeleportStartedAt >= 0 &&
            sceneTeleportDurationMs > 0)
        {
            float progress = Math.Clamp((now - sceneTeleportStartedAt) /
                (float)sceneTeleportDurationMs, 0f, 1f);
            bool departing = progress < CapriSurfaceTeleportPolicy.LeaveEnd &&
                sceneSurfaceLeaveClip.Length > 0 && !sceneTeleportMoved;
            bool arriving = progress >= CapriSurfaceTeleportPolicy.ArriveStart &&
                sceneTeleportMoved && sceneSurfaceArriveClip.Length > 0;
            string baseClip = departing ? sceneSurfaceLeaveClip :
                arriving ? sceneSurfaceArriveClip : "";
            if (baseClip.Length > 0)
            {
                int direction = departing ? sceneSurfaceLeaveFacing :
                    sceneAfterFacing;
                string clip = CapriSurfaceTeleportPolicy.RenderClip(
                    baseClip, direction, desktopAnimations.HasClip);
                int frameIndex = CapriSurfaceTeleportPolicy.Frame(clip,
                    CapriSurfaceTeleportPolicy.Phase(progress, arriving));
                try
                {
                    painted = desktopAnimations.Draw(g, clip, 0L,
                        ClipDisplayHeight(clip, departing ? "perch" :
                            sceneAfterTeleport), Width, Height,
                        flipHorizontal: CapriPerchFacingPolicy.FlipPerch(direction),
                        holdFrame: frameIndex);
                }
                catch (Exception ex) when (ex is ArgumentException or
                    InvalidOperationException or OutOfMemoryException or
                    System.Runtime.InteropServices.ExternalException)
                {
                    // Optional artist PNGs must not break normal teleport.
                }
            }
        }

        // Capri Classic teleports use the artist's one-shot native strip
        // before and after the hidden relocation. Frame timing is independent
        // of overlay animation so no idle image flashes between phases.
        if (!painted && packId == "capri-desktop" &&
            desktopAnimations != null && sceneTeleportNative &&
            sceneTeleportStartedAt >= 0)
        {
            long elapsed = Math.Max(0,
                now - sceneTeleportStartedAt);
            bool firstHalf = elapsed < sceneTeleportDurationMs / 2L;
            string phase = firstHalf ? "leave" :
                sceneTeleportArrive ? "arrive" : "";
            if (phase.Length > 0)
            {
                int frames = phase == "leave" ? 12 : 14;
                int frameIndex = CompanionScenePolicy.TeleportFrame(
                    elapsed, sceneTeleportDurationMs, frames, firstHalf);
                try
                {
                    painted = desktopAnimations.Draw(g, phase,
                        0L, avatarHeight, Width, Height,
                        flipHorizontal: AvatarWalkController.FlipStanding(
                            lastFacingDirection),
                        holdFrame: frameIndex);
                }
                catch (Exception ex) when (ex is ArgumentException or
                    InvalidOperationException or OutOfMemoryException or
                    System.Runtime.InteropServices.ExternalException)
                {
                    // Optional artist sprites must never break voice or GUI.
                }
            }
        }

        // S11-D2B3: one consistent standing pose family. Modern uses only
        // 116px idle/blink/mouth; Classic only 240px idle_legacy/blink/mouth
        // and matching grin/arrive. No CapriCore art ever enters this path.
        if (!painted && packId == "capri-desktop" && desktopAnimations != null)
        {
            long age = motionMode == "static" ? 0L
                : Math.Max(0L, now - desktopAnimationEpoch);
            long reactionAge = visual.Source == "idle" ||
                reactionStartedAt < 0 ? -1L
                : Math.Max(0L, now - reactionStartedAt);
            try
            {
                // Pose-specific original Capri sprites take priority over
                // standing only when selected and locally available.
                // Speaking while seated selects perch_talk/laydown_talk;
                // those clips keep the same seated silhouette and pivot.
                // Shadow follows the floating PHYSICS state, not voice:
                // processing/speaking must not erase a floating lock's
                // permanent shadow. Never show it while falling, dragging,
                // seated, walking, or teleporting.
                bool modernShadow = CapriShadowStyle.ShowModernIdle(
                    CapriPhysicsActive, capriGravity.Floating, dragging,
                    walk.Active, scenePose == "idle", capriGravity.Falling,
                    sceneTeleportStartedAt >= 0);
                CapriShadowLayerSettings[] shadowStyles = modernShadow
                    ? CapriShadowStyle.EffectiveLayers(behaviorPreferences)
                    : Array.Empty<CapriShadowLayerSettings>();
                // Paint shadow BEFORE either idle or its cosmetic glitch,
                // otherwise a glitch frame would occlude the shadow or
                // skip the entire shadow branch for ~670ms.
                if (modernShadow)
                    desktopAnimations.DrawModernShadowAura(g, now, age,
                        avatarHeight, Width, Height,
                        AvatarWalkController.FlipStanding(lastFacingDirection),
                        true, shadowStyles,
                        behaviorPreferences.CapriShadowLayers);
                if (headPatPulse.Active)
                {
                    float squash = headPatPulse.ScaleY(now, HeadPatContext(now));
                    var bodyBounds = HoverVisualBounds();
                    if (squash < 1f && bodyBounds != Bounds && !bodyBounds.IsEmpty)
                    {
                        // Keep the visual lower edge on the existing support.
                        // World transforms (including bob) remain outside this scale.
                        float pivotY = bodyBounds.Bottom - Top;
                        headPatPaint = g.Save();
                        g.TranslateTransform(0, pivotY * (1f - squash));
                        g.ScaleTransform(1f, squash);
                    }
                }
                if (!painted && musicMode.Length==0 && sceneTeleportStartedAt < 0 &&
                    !dragging && !capriGravity.Falling &&
                    microGlitchStartedAt >= 0 &&
                    now - microGlitchStartedAt < 670 &&
                    desktopAnimations.HasClip(microGlitchClip))
                {
                    // Preserve the artist's alternate *_flipped frames.
                    // The original V7 asset family still needs the GDI mirror.
                    string glitchArt = sceneSeated &&
                        (microGlitchClip.StartsWith("perch", StringComparison.Ordinal) ||
                         microGlitchClip.StartsWith("laydown", StringComparison.Ordinal))
                        ? CapriPerchFacingPolicy.SelectRender(
                            microGlitchClip, lastFacingDirection,
                            desktopAnimations.HasClip).Clip
                        : CapriPerchFacingPolicy.SourceStandingGlitch(
                            microGlitchClip, lastFacingDirection,
                            desktopAnimations.HasClip);
                    painted = desktopAnimations.Draw(g, glitchArt,
                        now - microGlitchStartedAt,
                        ClipDisplayHeight(glitchArt, scenePose),
                        Width, Height,
                        flipHorizontal: sceneSeated
                            ? lastFacingDirection == -1
                            : AvatarWalkController.FlipStanding(lastFacingDirection));
                }
                if (!painted && CapriPhysicsActive && capriGravity.Falling &&
                    !dragging && !transit.Active && !dockExit.Active &&
                    sceneTeleportStartedAt < 0 &&
                    desktopAnimations.HasClip("dangle"))
                {
                    long fallAge = Math.Max(0L,
                        now - Math.Max(0L, capriGravity.FallStartedAt));
                    painted = desktopAnimations.Draw(g, "dangle",
                        fallAge, avatarHeight, Width, Height,
                        flipHorizontal: AvatarWalkController.FlipStanding(
                            lastFacingDirection));
                }
                if (!painted && dragging && dragDangle &&
                    desktopAnimations.HasClip("dangle"))
                {
                    long dangleAge = Math.Max(0L, now - dragDangleStartedAt);
                    bool flipDangle = AvatarWalkController.FlipStanding(lastFacingDirection);
                    painted = desktopAnimations.Draw(g, "dangle",
                        dangleAge, avatarHeight, Width, Height,
                        flipHorizontal: flipDangle);
                }
                if (!painted && scenePose != "idle" &&
                    sceneTeleportStartedAt < 0)
                {
                    string poseClip = scenePose switch
                    {
                        "dangle" => "dangle",
                        "perch" => voicePhase == "speaking" &&
                            desktopAnimations.HasClip("perch_talk")
                            ? "perch_talk" : musicMode=="perch" ? "perch_music" : "perch",
                        "laydown" => voicePhase == "speaking" &&
                            desktopAnimations.HasClip("laydown_talk")
                            ? "laydown_talk" : "laydown",
                        "sleep" when sceneSeated => "perch_blink",
                        "sleep" => "sleep",
                        "wake" when sceneSeated =>
                            desktopAnimations.HasClip("perch_glitch")
                            ? "perch_glitch" : "perch",
                        "wake" => "wake",
                        "dance" when sceneSeated &&
                            desktopAnimations.HasClip("perch_music")
                            => "perch_music",
                        "dance" => "dance",
                        "glitch" when sceneResumePose == "laydown" &&
                            desktopAnimations.HasClip("laydown_glitch")
                            => "laydown_glitch",
                        "glitch" when sceneSeated &&
                            desktopAnimations.HasClip("perch_glitch")
                            => "perch_glitch",
                        "glitch" => "idle_blink_glitch",
                        _ => ""
                    };
                    if (poseClip.Length > 0)
                    {
                        long poseAge = Math.Max(0L,
                            (restOcclusionPaused ? restSuppressedAt : now) - scenePoseStartedAt);
                        // Left-facing perch sprites are not truly left in
                        // the original asset; mirror the image in GDI.
                        if(musicMode=="perch"&&poseClip=="perch_music")poseAge=musicAge;
                        if (scenePose == "perch" && voicePhase == "idle" && musicMode!="perch" &&
                            restBlinkStartedAt >= 0 && microGlitchStartedAt < 0)
                        {
                            string blinking = CapriPerchFacingPolicy.BlinkAsset(
                                lastFacingDirection,
                                desktopAnimations.HasClip("perch_blink_flipped"));
                            if (desktopAnimations.HasClip(blinking))
                            {
                                poseClip = blinking;
                                poseAge = now - restBlinkStartedAt;
                            }
                        }
                        if (scenePose == "laydown" && voicePhase == "idle" &&
                            restBlinkStartedAt >= 0 && microGlitchStartedAt < 0 &&
                            desktopAnimations.HasClip("laydown_blink"))
                        {
                            // The 372x250 normal blink and blink-glitch share a pivot.
                            // Resolve the matching native alternate for left-facing art.
                            poseClip = "laydown_blink";
                            poseAge = now - restBlinkStartedAt;
                        }
                        // Keep optional *_flipped alternate sheets aligned
                        // with the actual selected left/right perch direction.
                        // Never normalize *_flipped back to the normal sheet:
                        // left-facing perch, blink, talk, music and glitch
                        // use the artist's native alternate when available.
                        var renderChoice = CapriPerchFacingPolicy.SelectRender(
                            poseClip, lastFacingDirection, desktopAnimations.HasClip);
                        poseClip = renderChoice.Clip;
                        int poseHeight = ClipDisplayHeight(poseClip, scenePose);
                        // Perch and laydown native art share right-facing
                        // source orientation. Select *_flipped and mirror
                        // using the SAME seated/lying direction contract.
                        // Standing has an opposite source orientation and
                        // intentionally uses FlipStanding elsewhere.
                        bool flipPose = (poseClip.StartsWith("perch",
                            StringComparison.Ordinal) ||
                            poseClip.StartsWith("laydown", StringComparison.Ordinal))
                            ? renderChoice.Mirror
                            : AvatarWalkController.FlipStanding(lastFacingDirection);
                        int? frame = scenePose == "sleep" &&
                            (poseClip == "perch_blink" ||
                             poseClip == "perch_blink_flipped") ? 4 : null;
                        painted = desktopAnimations.Draw(g, poseClip, poseAge,
                            poseHeight, Width, Height,
                            flipHorizontal: flipPose, holdFrame: frame);
                    }
                }
                // A missing, finished, or temporarily unloaded one-shot
                // MUST NOT reveal the upright standing sprite for a frame
                // while the physics seat still owns this pose.
                if (!painted && sceneSeated && scenePose != "idle")
                {
                    // Includes transient seated wake/glitch/dance: never
                    // expose standing art while a seat owns the silhouette.
                    string seatedFamily = SurfacePose;
                    string basePose = CapriPerchFacingPolicy.SourceClip(
                        seatedFamily, lastFacingDirection, desktopAnimations.HasClip);
                    painted = desktopAnimations.Draw(g, basePose, 0,
                        ClipDisplayHeight(basePose, seatedFamily), Width, Height,
                        flipHorizontal: CapriPerchFacingPolicy.FlipPerch(
                            lastFacingDirection), holdFrame: 0);
                }
                if (!painted)
                {
                int mouthFrame = motionMode == "static" ||
                    !behaviorPreferences.OnSpeaking ? -1 :
                    lipSync.MouthFrame(behaviorPreferences.CapriMouthMode, now);
                // Capri Desktop's original walk.png is the only animated
                // walking strip. Use it while moving in BOTH Desktop pose
                // families; otherwise Modern appeared to slide in idle.
                // It is never used by CapriCore or custom visual packs.
                bool classicWalk = desktopAnimations.HasWalkSprite;
                bool movingWithArt = walk.Active && classicWalk;
                int walkFacing = AvatarWalkController.RenderFacing(
                    lastFacingDirection, walk.Direction, walk.Vertical);
                long walkAge = Math.Max(0L, now -
                    (walkVisualEpoch >= 0 ? walkVisualEpoch : walk.StartedAt));
                float enterOpacity = walkEnterStartedAt < 0 ? 1f
                    : AvatarWalkController.EnterOpacity(
                        now - walkEnterStartedAt);

                // Once the 110ms entrance finishes, render only the walk
                // frame. During short transitions, keep the established
                // Classic standing body behind the fading walk art so the
                // avatar does not blink or vanish.
                // Give walking frames priority for the actual movement.
                // Do not let the idle-blend path conceal a short step.
                painted = movingWithArt &&
                    desktopAnimations.Draw(g, "walk", walkAge,
                        avatarHeight, Width, Height,
                        flipHorizontal: FlipWalkSprite(walkFacing));
                if (!painted)
                {
                    painted = desktopAnimations.DrawStanding(g,
                        behaviorPreferences.CapriDesktopPose, voicePhase,
                        visual.Source, behaviorPreferences.EnableBlink &&
                        motionMode != "static", age, reactionAge,
                        avatarHeight, Width, Height, mouthFrame,
                        dockExit.Active &&
                        behaviorPreferences.CapriDesktopPose == CapriPoseFamily.Classic
                            ? dockExit.Sample(now) : null,
                        flipHorizontal: AvatarWalkController.FlipStanding(
                            lastFacingDirection));
                    if (painted && movingWithArt && enterOpacity > 0.001f)
                        desktopAnimations.Draw(g, "walk", walkAge,
                            avatarHeight, Width, Height,
                            flipHorizontal: FlipWalkSprite(walkFacing),
                            opacity: enterOpacity);

                    if (painted && !walk.Active && classicWalk &&
                        walkSettleStartedAt >= 0)
                    {
                        float remaining = walkSettleInitialOpacity *
                            AvatarWalkController.SettleOpacity(
                                now - walkSettleStartedAt);
                        if (remaining > 0.001f)
                            desktopAnimations.Draw(g, "walk",
                                walkLastFrameAge, avatarHeight, Width, Height,
                                flipHorizontal: walkSettleFlipped,
                                opacity: remaining);
                    }
                }
                }
            }
            catch (Exception ex) when (ex is ArgumentException
                or InvalidOperationException or OutOfMemoryException
                or System.Runtime.InteropServices.ExternalException)
            {
                // An invalid local image never crashes the desktop/voice.
                painted = false;
            }
        }

        // Original Satou / Capri Desktop sprite strips remain the fallback.
        // The GUI never interprets an image as a tool.
        if (!painted && spriteAssets != null)
        {
            try
            {
                var elapsed = motionMode == "static" ? 0L
                    : Math.Max(0L, Environment.TickCount64 - phaseStartedAt);
                spriteAssets.Draw(g, voicePhase, avatarHeight, Width, Height, elapsed);
                painted = true;
            }
            catch (Exception exc) when (exc is ArgumentException
                                        or System.Runtime.InteropServices.ExternalException
                                        or InvalidOperationException)
            {
                spriteAssets.Dispose();
                spriteAssets = null;
                spriteStatus = "Sprite render failed (fallback)";
            }
        }
        if (!painted)
        {
        // Temporary original geometric character, always available offline.
        var eyeColor = voicePhase switch
        {
            "recording" => Color.FromArgb(39, 177, 117),
            "processing" => Color.FromArgb(205, 151, 47),
            "confirming" => Color.FromArgb(196, 111, 167),
            "speaking" => Color.FromArgb(65, 175, 216),
            _ => visual.Expression switch
            {
                "happy" => Color.FromArgb(113, 188, 134),
                "surprised" => Color.FromArgb(218, 146, 83),
                "confused" => Color.FromArgb(172, 125, 183),
                "concerned" => Color.FromArgb(157, 134, 182),
                _ => Color.FromArgb(72, 129, 145)
            },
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
            if (visual.Blink)
            {
                g.DrawLine(pen, 57, 95, 72, 95);
                g.DrawLine(pen, 108, 95, 123, 95);
            }
            else
            {
                g.FillEllipse(eye, 57, 83, 15, 21);
                g.FillEllipse(eye, 108, 83, 15, 21);
            }
            if (voicePhase == "speaking")
            {
                using var mouth = new SolidBrush(Color.FromArgb(114, 57, 79));
                g.FillEllipse(mouth, 85, 111, 12, 12 + ((frame / 2) % 3) * 3);
            }
            else if (visual.Expression == "surprised")
            {
                using var surprisedMouth = new SolidBrush(Color.FromArgb(114, 57, 79));
                g.FillEllipse(surprisedMouth, 88, 110, 9, 13);
            }
            else if (visual.Expression == "happy")
                g.DrawArc(pen, 79, 105, 24, 18, 0, 180);
            else if (voicePhase == "processing")
                g.DrawArc(pen, 81, 112, 20, 9, 180, 180);
            else
                g.DrawArc(pen, 81, 109, 20, 10, 0, 180);
            if (motionMode != "static" && (frame / 6) % 5 == 0)
            {
                // A tiny idle motion which costs no AI inference.
                g.DrawLine(pen, 58, 93, 70, 93);
            }
            g.Restore(saved);
        }
        }
        if(painted&&musicMode.Length>0)DrawMusicNotes(g,now,musicMode);
        if (headPatPaint != null) g.Restore(headPatPaint);
        if (playfulPaint != null) g.Restore(playfulPaint);
        if (idleSwayPaint != null) g.Restore(idleSwayPaint);
        DrawHeadPatHand(g, now);
        // 'status' is intentionally available in the window title for debugging.
        var title = characterName + " — " + status + " | " + spriteStatus;
        if (Text != title) Text = title;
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
