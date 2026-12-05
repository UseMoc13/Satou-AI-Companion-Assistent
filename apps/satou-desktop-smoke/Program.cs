using System;
using System.Drawing;
using System.IO;
using Satou.Desktop;

// Dependency-free local S11-C1 preference regression checks.
// This does not start a GUI, any microphone, Ollama, or desktop tool.
// Default output: one concise summary. --verbose prints each passed check.
var verbose = Array.Exists(args, arg =>
    string.Equals(arg, "--verbose", StringComparison.OrdinalIgnoreCase));
var checks = 0;
void Verify(bool valid, string label)
{
    if (!valid) throw new InvalidOperationException("FAIL: " + label);
    checks++;
    if (verbose) Console.WriteLine("OK: " + label);
}

// CUI: no live capture, audio, or OS input in managed policy smoke.
Verify(CapriScreenCommandPolicy.Parse("Capri, screenshot layar ini") is { Action: "capture", Scope: "screen" },
    "CUI addressed primary screenshot");
Verify(CapriScreenCommandPolicy.Parse("Capri, screenshot area") is { Action: "capture", Scope: "crop" },
    "CUI manual crop");
Verify(CapriScreenCommandPolicy.Parse("Capri, screenshot jendela di bawah kursor") is { Action: "capture", Scope: "window" },
    "CUI visible cursor window");
Verify(CapriScreenCommandPolicy.Parse("Capri, baca teks di layar") is { Action: "read" },
    "CUI local OCR");
Verify(CapriScreenCommandPolicy.Parse("Capri, cari tulisan Login") is { Action: "find", Query: "Login" },
    "CUI preserve literal search label");
Verify(CapriScreenCommandPolicy.Parse("Capri, cari tulisan Settings di jendela ini") is { Scope: "window", Query: "Settings" },
    "CUI window find scope");
Verify(CapriScreenCommandPolicy.Parse("/screen find Login") is { Action: "find", Query: "Login" },
    "CUI explicit slash path");
Verify(CapriScreenCommandPolicy.Parse("Capri, screenshot Firefox") is { Action: "help" },
    "CUI unsupported named screenshot is local guidance");
Verify(CapriScreenCommandPolicy.Parse("Capri, cari tulisan Login lalu klik") is { Action: "help" },
    "CUI no compound action");
Verify(CapriScreenCommandPolicy.Parse("Apa itu screenshot?") == null,
    "CUI ordinary question is not a screen action");
Verify(CapriScreenCommandPolicy.Parse("/screen") is { Action: "help" },
    "CUI local command discovery");
Verify(CapriCapabilityIntentPolicy.GestureAction("Capri, aktifkan gesture") == "start",
    "CUI old natural gesture route");
Verify(new CapriGesturePreferences().DictationEnabled == false &&
       new CapriGesturePreferences().DictationPose == "",
    "CUI dictation default off and unassigned");
Verify(!(new CapriGesturePreferences(HoldToTalkEnabled:true, HoldToTalkPose:"ring_only") {
        DictationEnabled=true, DictationPose="ring_only" }).Valid,
    "CUI rejects identical mic poses");
Verify((new CapriGesturePreferences(HoldToTalkEnabled:true, HoldToTalkPose:"pinky_only") {
        DictationEnabled=true, DictationPose="ring_only" }).Valid,
    "CUI distinct single finger mic poses");
Verify(SafeEnvSettings.Defaults["SATOU_CAPRI_PROVIDER_PREFERENCE"] == "groq" &&
       SafeEnvSettings.Defaults["SATOU_CAPRI_GROQ_REMEMBERED_CONSENT"] == "false" &&
       SafeEnvSettings.Defaults["SATOU_GROQ_CHAT_ENABLED"] == "false",
       "Groq is offered by default without an implicit cloud grant");
Verify(SafeEnvSettings.Defaults["SATOU_SCREEN_CAPTURE_ENABLED"] == "false" &&
       SafeEnvSettings.Defaults["SATOU_SCREEN_OCR_ENABLED"] == "false" &&
       SafeEnvSettings.Defaults["SATOU_WINDOW_INSPECTION_ENABLED"] == "false",
    "CUI screen preferences default off");

Verify(CapriGesturePreferences.DictationPoseChoices.Length == 15 &&
       CapriGesturePreferences.HoldToTalkPoseChoices.All(p =>
           CapriGesturePreferences.DictationPoseChoices.Contains(p)),
    "CUI expanded dictation matches existing catalogue");
Verify((new CapriGesturePreferences(HoldToTalkEnabled:true, HoldToTalkPose:"shaka") {
        DictationEnabled=true, DictationPose="ily" }).Valid,
    "CUI expanded dual pose valid");
Verify(CapriScreenCommandPolicy.Parse("Capri, buka screenshot terakhir") is { Action:"open", Scope:"latest" } &&
       CapriScreenCommandPolicy.Parse("Capri, buka folder screenshot") is { Action:"open", Scope:"folder" },
    "CUI open saved screenshot and folder");
Verify(CapriScreenCommandPolicy.Parse("Capri, buka screenshot C:/secret.png") is { Action:"help" },
    "CUI no arbitrary screenshot path");

Verify(CapriScreenCommandPolicy.Parse("Capri, buka folder hasil screenshot") is { Action:"open", Scope:"folder" } &&
       CapriScreenCommandPolicy.Parse("Capri, buka folder screenshots") is { Action:"open", Scope:"folder" },
    "CUI folder aliases routed locally");
Verify(CapriScreenCommandPolicy.Parse("Capri, open folder") == null,
    "CUI does not hijack unrelated folder navigation");

// H39-NE1B2: synthetic-only .env API key save/read/clear checks.
// Never read the real root .env, log key bytes or contact any provider.
string keysSandbox = Path.Combine(Path.GetTempPath(),
    "satou-keys-test-" + Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(keysSandbox);
try
{
    string sandboxEnv = Path.Combine(keysSandbox, ".env");
    File.WriteAllText(sandboxEnv, "KEEP_UNRELATED=untouched\n# keep comment\n");
    Verify(!ApiKeyEnvStore.ReadConfigured(keysSandbox)["GROQ_API_KEY"],
        "Groq credential is unset by default; only configured status is exposed");
    var sampleKey = "gsk_" + new string('x', 28);
    Verify(ApiKeyEnvStore.TrySave(keysSandbox,
        new Dictionary<string, string> {
            ["GROQ_API_KEY"] = sampleKey, ["TAVILY_API_KEY"] = "tvly-synthetic-123456"
        }, out _) && ApiKeyEnvStore.ReadConfigured(keysSandbox)["GROQ_API_KEY"] &&
        ApiKeyEnvStore.ReadConfigured(keysSandbox)["TAVILY_API_KEY"],
        "masked provider credentials save to the private local env file");
    Verify(File.ReadAllText(sandboxEnv).Contains("KEEP_UNRELATED=untouched") &&
        File.ReadAllText(sandboxEnv).Contains("# keep comment"),
        "API key save preserves unrelated env values and comments");
    Verify(!ApiKeyEnvStore.TrySave(keysSandbox,
        new Dictionary<string, string> { ["GROQ_API_KEY"] = "injected\nBAD=true" },
        out _) &&
        ApiKeyEnvStore.ReadConfigured(keysSandbox)["GROQ_API_KEY"],
        "invalid or multiline keys cannot replace a saved credential");
    Verify(ApiKeyEnvStore.TrySave(keysSandbox,
        new Dictionary<string, string> { ["GROQ_API_KEY"] = "" }, out _) &&
        !ApiKeyEnvStore.ReadConfigured(keysSandbox)["GROQ_API_KEY"] &&
        ApiKeyEnvStore.ReadConfigured(keysSandbox)["TAVILY_API_KEY"],
        "explicit key deletion leaves other provider secrets intact");
    Verify(SafeEnvSettings.TrySave(keysSandbox,
        new Dictionary<string, string> {
            ["SATOU_GROQ_CHAT_ENABLED"] = "true"
        }, out _) && SafeEnvSettings.Read(keysSandbox)["SATOU_GROQ_CHAT_ENABLED"] == "true" &&
        ApiKeyEnvStore.ReadConfigured(keysSandbox)["TAVILY_API_KEY"],
        "mode preference saves independently from credentials; no cloud request");
}
finally
{
    Directory.Delete(keysSandbox, recursive: true);
}

// S15 C6.9: only Capri can repair topmost above Settings/Chat.
// Explicit radial/category menus still get interaction priority; Satou
// preserves its old Settings/Chat presentation behavior.
Verify(CompanionScenePolicy.AllowAvatarTopmostReassert(
        true, true, false, false) &&
       CompanionScenePolicy.AllowAvatarTopmostReassert(
        true, false, true, false) &&
       CompanionScenePolicy.AllowAvatarTopmostReassert(
        true, false, false, false) &&
       !CompanionScenePolicy.AllowAvatarTopmostReassert(
        true, true, false, true) &&
       !CompanionScenePolicy.AllowAvatarTopmostReassert(
        false, true, false, false) &&
       !CompanionScenePolicy.AllowAvatarTopmostReassert(
        false, false, true, false) &&
       CompanionScenePolicy.AllowAvatarTopmostReassert(
        false, false, false, false),
    "Capri z-order repairs above dock/settings; menus and Satou retain precedence");

// C6.13: Capri-dock overlap is allowed and requires consistent z-order
// repair while seated, not merely while the hover toolbar is present.
Verify(CompanionScenePolicy.CapriSeatAboveDock(
        true, true, true, new Rectangle(200, 320, 100, 150),
        new Rectangle(180, 400, 200, 50)) &&
       !CompanionScenePolicy.CapriSeatAboveDock(
        true, false, true, new Rectangle(200, 320, 100, 150),
        new Rectangle(180, 400, 200, 50)) &&
       !CompanionScenePolicy.CapriSeatAboveDock(
        false, true, true, new Rectangle(200, 320, 100, 150),
        new Rectangle(180, 400, 200, 50)) &&
       !CompanionScenePolicy.CapriSeatAboveDock(
        true, true, false, new Rectangle(200, 320, 100, 150),
        new Rectangle(180, 400, 200, 50)) &&
       !CompanionScenePolicy.CapriSeatAboveDock(
        true, true, true, new Rectangle(200, 320, 100, 50),
        new Rectangle(180, 400, 200, 50)),
    "seated Capri repairs dock overlap only when visible and physically intersecting");

// S15-C6.8: deterministic placement keeps voice review beside avatar and
// below the existing speech bubble when both would collide.
var confirmWork = new Rectangle(0, 0, 1000, 750);
var confirmAvatar = new Rectangle(700, 260, 110, 220);
var confirmSize = new Size(144, 134);
var confirmBeside = CapriVoiceConfirmationPlacement.Choose(
    confirmAvatar, confirmWork, Rectangle.Empty, confirmSize);
Verify(confirmBeside.X >= confirmWork.Left &&
    confirmBeside.X + confirmSize.Width <= confirmWork.Right,
    "voice confirmation remains within monitor working area");
// An expanded review bubble spans both avatar side candidates.
var confirmBubble = new Rectangle(470, 190, 530, 175);
var confirmBelow = CapriVoiceConfirmationPlacement.Choose(
    confirmAvatar, confirmWork, confirmBubble, confirmSize);
Verify(!confirmBubble.IntersectsWith(new Rectangle(confirmBelow, confirmSize)) &&
    confirmBelow.Y >= confirmBubble.Bottom,
    "voice confirmation avoids bubble and prefers space below it");

// The other flank is available, but owner specifically requested BELOW
// the bubble when the preferred side overlaps it.
var smallBubble = new Rectangle(490, 190, 240, 175);
var preferredFallback = CapriVoiceConfirmationPlacement.Choose(
    confirmAvatar, confirmWork, smallBubble, confirmSize);
Verify(preferredFallback.Y >= smallBubble.Bottom &&
    !smallBubble.IntersectsWith(new Rectangle(preferredFallback, confirmSize)),
    "bubble collision prefers below-bubble actions, not a second panel side");

// C6.13: owner wants compact review buttons to draw over the dock, not
// teleport far away while trying to find a dock-free region.
var confirmDock = new Rectangle(400, 373, 190, 55);
var confirmOverDock = CapriVoiceConfirmationPlacement.Choose(
    confirmAvatar, confirmWork, confirmBubble, confirmSize, confirmDock);
Verify(confirmOverDock == confirmBelow &&
    !confirmBubble.IntersectsWith(new Rectangle(confirmOverDock, confirmSize)) &&
    confirmDock.IntersectsWith(new Rectangle(confirmOverDock, confirmSize)),
    "voice review placement ignores dock collision but still protects bubble");

// C6.13: reproduce owner screenshot near the bottom dock. Buttons may
// overlap the dock and MUST retain the same avatar/bubble-relative placement.
var screenshotAvatar = new Rectangle(210, 470, 85, 145);
var screenshotBubble = new Rectangle(100, 390, 210, 90);
var screenshotDock = new Rectangle(0, 590, 400, 65);
var screenshotPanel = CapriVoiceConfirmationPlacement.Choose(
    screenshotAvatar, confirmWork, screenshotBubble, confirmSize, screenshotDock);
var screenshotWithoutDock = CapriVoiceConfirmationPlacement.Choose(
    screenshotAvatar, confirmWork, screenshotBubble, confirmSize);
var screenshotBounds = new Rectangle(screenshotPanel, confirmSize);
Verify(screenshotPanel == screenshotWithoutDock &&
       !screenshotBounds.IntersectsWith(screenshotAvatar) &&
       !screenshotBounds.IntersectsWith(screenshotBubble) &&
       screenshotBounds.IntersectsWith(screenshotDock),
    "four review buttons stay near Capri and may draw in front of bottom dock");

// C6.8.2: a four-button panel has no text preview and must fit beside
// an avatar at either edge without covering the canonical bubble.
var leftEdgeAvatar = new Rectangle(10, 220, 110, 210);
var leftEdgeLocation = CapriVoiceConfirmationPlacement.Choose(
    leftEdgeAvatar, confirmWork, Rectangle.Empty, confirmSize);
Verify(leftEdgeLocation.X >= leftEdgeAvatar.Right &&
    leftEdgeLocation.X + confirmSize.Width <= confirmWork.Right,
    "four-action panel flips to the right of an avatar near left edge");
var rightEdgeAvatar = new Rectangle(885, 220, 105, 210);
var rightEdgeLocation = CapriVoiceConfirmationPlacement.Choose(
    rightEdgeAvatar, confirmWork, Rectangle.Empty, confirmSize);
Verify(rightEdgeLocation.X + confirmSize.Width <= rightEdgeAvatar.Left &&
    rightEdgeLocation.X >= confirmWork.Left,
    "four-action panel flips to the left of an avatar near right edge");

// C6.8.3: small action surface remains near the visible avatar, and an
// expanded bubble uses an avatar-aligned, not bubble-left, fallback.
Verify(confirmSize.Width == 144 && confirmSize.Height == 134,
    "confirmation actions are compact instead of the former 178x170 card");
Verify(Math.Abs(preferredFallback.X -
    (confirmAvatar.Left + (confirmAvatar.Width - confirmSize.Width) / 2)) <= 160 &&
    !new Rectangle(preferredFallback, confirmSize).IntersectsWith(confirmAvatar),
    "below-bubble actions remain near Capri without covering its sprite");

// S14: independent visual identity and runtime capability boundaries.
var satouTheme = SettingsVisualTheme.ForPack("default");
var capriTheme = SettingsVisualTheme.ForPack("capri-desktop");
Verify(!satouTheme.IsCapri && capriTheme.IsCapri &&
    SettingsVisualTheme.ForPack("capri-core").IsCapri &&
    satouTheme.Background.R < 80 &&
    satouTheme.Surface.R < 80 &&
    satouTheme.Foreground.R > 180 &&
    satouTheme.Background != capriTheme.Background &&
    satouTheme.Accent != capriTheme.Accent,
    "Satou dark minimal and Capri Night City palettes have independent identity");
Verify(!SettingsPageRegistry.Visible("Capri Pose", false) &&
    !SettingsPageRegistry.Visible("Random Events", false) &&
    !SettingsPageRegistry.Visible("Behavior", false) &&
    SettingsPageRegistry.Visible("Capri Pose", true) &&
    SettingsPageRegistry.Visible("Voice", false) &&
    SettingsPageRegistry.Visible("Voice", true) &&
    SettingsPageRegistry.Visible("Memory Library", false),
    "Capri-specific avatar controls are not exposed in Satou settings");
Verify(SettingsPageRegistry.Group("Teleport FX", false) == "EFFECTS" &&
    SettingsPageRegistry.Group("Teleport FX", true) == "CAPRI AVATAR" &&
    SettingsPageRegistry.Visible("Teleport FX", false) &&
    SettingsPageRegistry.Visible("Teleport FX", true),
    "the current teleport settings have a persona-specific navigation group");
Verify(SafeEnvSettings.Defaults["SATOU_MODEL_CHAT"] ==
        "qwen3.5:4b-q4_K_M" &&
    SafeEnvSettings.Defaults["SATOU_STT_MODEL"] == "small" &&
    SafeEnvSettings.Defaults["SATOU_TTS_BACKEND"] == "supertonic",
    "settings UI defaults match the current Satou local assistant stack");
Verify(SettingsPageRegistry.Group("Capri Pose", true) == "CAPRI AVATAR" &&
    SettingsPageRegistry.Label("Capri Pose") == "Pose & Surface" &&
    SettingsPageRegistry.Order("Capri Pose", true) <
        SettingsPageRegistry.Order("Runtime", true) &&
    SettingsPageRegistry.Order("Runtime", false) <
        SettingsPageRegistry.Order("Memory", false),
    "navigation is compact, grouped and ordered per character");

// S15 Night City overlays stay inside working area and select usable edges.
var hoverArea = new Rectangle(0, 0, 1920, 1040);
var hoverSize = new Size(126, 38);
var hoverNearTop = CapriChatPlacement.Hover(
    new Rectangle(900, 3, 120, 190), hoverSize, hoverArea);
var hoverCenter = CapriChatPlacement.Hover(
    new Rectangle(900, 400, 120, 220), hoverSize, hoverArea);
var hoverNearBottom = CapriChatPlacement.Hover(
    new Rectangle(900, 955, 120, 80), hoverSize, hoverArea);
Verify(hoverNearTop.Y == 205 &&
       hoverCenter.Y == 632 &&
       hoverNearBottom.Y == 905 &&
       hoverNearTop.X >= 0 && hoverNearBottom.X >= 0,
       "Capri icon-only hover defaults 12px BELOW avatar, moves 9px nearer ABOVE when blocked");
var hoverAtRightEdge = CapriChatPlacement.Hover(
    new Rectangle(1890, 150, 90, 160), hoverSize, hoverArea);
Verify(hoverAtRightEdge.X + hoverSize.Width <= hoverArea.Right &&
       hoverAtRightEdge.Y == 322,
       "Capri compact hover stays inside working area while preserving bottom gap");

// C4.2: avoid obscuring tall visible Capri pose when neither ABOVE nor
// BELOW can fit. Both Chat/All/Mic and Quick Input use this pure geometry.
var verticalCrampedAvatar = new Rectangle(900, 30, 100, 990);
var sideHover = CapriChatPlacement.Hover(
    verticalCrampedAvatar, hoverSize, hoverArea);
Verify(sideHover.X + hoverSize.Width + 12 == verticalCrampedAvatar.Left &&
       sideHover.Y == 506 &&
       !new Rectangle(sideHover, hoverSize).IntersectsWith(verticalCrampedAvatar),
       "hover bar moves beside tall Capri without covering the visible body");
var sideComposer = CapriChatPlacement.Composer(
    verticalCrampedAvatar, new Size(290, 46), hoverArea);
Verify(sideComposer.X + 290 + 12 == verticalCrampedAvatar.Left &&
       sideComposer.Y == 502 &&
       !new Rectangle(sideComposer, new Size(290, 46)).IntersectsWith(
           verticalCrampedAvatar),
       "Quick Input also uses side fallback without moving Capri");
var leftEdgeTall = new Rectangle(8, 30, 100, 990);
var rightSideHover = CapriChatPlacement.Hover(
    leftEdgeTall, hoverSize, hoverArea);
Verify(rightSideHover.X == leftEdgeTall.Right + 12 &&
       !new Rectangle(rightSideHover, hoverSize).IntersectsWith(leftEdgeTall),
       "left screen edge switches hover to Capri's right side");
var multiWorkArea = new Rectangle(-1920, 0, 1920, 1040);
var negativeXAvatar = new Rectangle(-1900, 30, 100, 990);
var multiHover = CapriChatPlacement.Hover(
    negativeXAvatar, hoverSize, multiWorkArea);
Verify(multiHover.X == negativeXAvatar.Right + 12 &&
       multiWorkArea.Contains(new Rectangle(multiHover, hoverSize)),
       "side fallback respects a negative-origin second monitor");
var constrainedArea = new Rectangle(0, 0, 260, 1040);
var cannotFitEitherSide = CapriChatPlacement.Hover(
    new Rectangle(80, 30, 100, 990), hoverSize, constrainedArea);
Verify(constrainedArea.Contains(new Rectangle(cannotFitEitherSide, hoverSize)),
       "no impossible side placement escapes a physically constrained monitor");
var temporarilyOffscreenAvatar = new Rectangle(2050, 30, 100, 990);
var offscreenGuardedHover = CapriChatPlacement.Hover(
    temporarilyOffscreenAvatar, hoverSize, hoverArea);
Verify(hoverArea.Contains(new Rectangle(offscreenGuardedHover, hoverSize)),
       "transient off-monitor sprite coordinates never place side toolbar off-screen");
// C4.3: the actual dock footprint is NOT safe free space merely because
// the toolbar fits inside the monitor. Keep Chat/All/Mic and Quick Input
// completely outside the dock while preserving the existing 12px gap.
var raisedDock = new Rectangle(610, 830, 700, 175);
var nearDockCapri = new Rectangle(900, 590, 100, 225);
var normalDockOverlap = CapriChatPlacement.Hover(
    nearDockCapri, hoverSize, hoverArea);
var dockSafeHover = CapriChatPlacement.Hover(
    nearDockCapri, hoverSize, hoverArea, dockObstacle: raisedDock);
Verify(new Rectangle(normalDockOverlap, hoverSize).IntersectsWith(raisedDock) &&
       !new Rectangle(dockSafeHover, hoverSize).IntersectsWith(raisedDock) &&
       dockSafeHover.Y + hoverSize.Height + 12 == nearDockCapri.Top,
       "hover bar moves above Capri when preferred below position intersects dock");
var dockSafeComposer = CapriChatPlacement.Composer(
    nearDockCapri, new Size(290, 46), hoverArea, raisedDock);
Verify(!new Rectangle(dockSafeComposer, new Size(290, 46))
            .IntersectsWith(raisedDock) &&
       dockSafeComposer.Y + 46 + 12 == nearDockCapri.Top,
       "Quick Input avoids dock independently of hover toolbar visibility");
Verify(CapriChatPlacement.Hover(
           nearDockCapri, hoverSize, hoverArea, dockObstacle: Rectangle.Empty) ==
       normalDockOverlap,
       "empty dock obstacle preserves all prior ordinary hover positions");
var tallBehindDock = new Rectangle(900, 30, 100, 990);
var dockSideHover = CapriChatPlacement.Hover(
    tallBehindDock, hoverSize, hoverArea, dockObstacle: raisedDock);
Verify(!new Rectangle(dockSideHover, hoverSize).IntersectsWith(raisedDock) &&
       !new Rectangle(dockSideHover, hoverSize).IntersectsWith(tallBehindDock) &&
       dockSideHover.X + hoverSize.Width + 12 == tallBehindDock.Left,
       "when vertical space is blocked, dock-aware hover falls back to a full-fitting side");
var overlaidAvatar = new Rectangle(900, 825, 95, 160);
Verify(CompanionScenePolicy.AvatarAboveOwnDock(
           true, true, true, overlaidAvatar, raisedDock) &&
       !CompanionScenePolicy.AvatarAboveOwnDock(
           true, false, true, overlaidAvatar, raisedDock) &&
       !CompanionScenePolicy.AvatarAboveOwnDock(
           false, true, true, overlaidAvatar, raisedDock),
       "Always On Top keeps Capri over dock in any visible pose; OFF/other character do not");
Verify(CompanionScenePolicy.AvatarAboveOwnDock(
           true, true, true, overlaidAvatar, raisedDock) &&
       !CompanionScenePolicy.CapriSeatAboveDock(
           true, false, true, overlaidAvatar, raisedDock),
       "C4.3 avatar z-order applies even idle/bubble-only, not only while seated");

// The same 12px clearance must be measured from visible body pixels,
 // regardless of the transparent avatar HWND size or pose sheet dimensions.
var visualIdle = new Rectangle(900, 300, 58, 184);
var visualPerch = new Rectangle(900, 330, 98, 170);
var visualLaydown = new Rectangle(860, 430, 190, 125);
foreach (var visual in new[] { visualIdle, visualPerch, visualLaydown })
{
    var hover = CapriChatPlacement.Hover(visual, hoverSize, hoverArea);
    Verify(hover.Y - visual.Bottom == 12,
        "hover gap follows visible sprite bottom, independent of native pose");
}
foreach (var visual in new[] {
    new Rectangle(900, 960, 58, 68),
    new Rectangle(900, 930, 98, 98),
    new Rectangle(860, 910, 190, 118)
})
{
    var hover = CapriChatPlacement.Hover(visual, hoverSize, hoverArea);
    Verify(visual.Top - (hover.Y + hoverSize.Height) == 12,
        "taskbar-side hover uses same clearance from visible sprite head");
}
var bubbleSize = new Size(168, 58);
var answerAbove = CapriChatPlacement.Answer(
    new Rectangle(300, 430, 120, 220), bubbleSize, hoverArea);
var answerLeftAtTop = CapriChatPlacement.Answer(
    new Rectangle(300, 3, 120, 220), bubbleSize, hoverArea);
Verify(answerAbove.Y + bubbleSize.Height + 6 == 430 &&
       answerLeftAtTop.X + bubbleSize.Width + 6 == 300 &&
       answerLeftAtTop.Y == 84 &&
       answerAbove.X == 276,
       "speech bubble prefers above, then LEFT when Capri has no headroom");
var topLeftAvatar = new Rectangle(12, 3, 100, 180);
var answerRightAtTop = CapriChatPlacement.Answer(
    topLeftAvatar, bubbleSize, hoverArea);
Verify(answerRightAtTop.X == topLeftAvatar.Right + 6 &&
       answerRightAtTop.Y == 64 &&
       CapriBubbleTailPolicy.Direction(
           new Rectangle(answerRightAtTop, bubbleSize), topLeftAvatar) ==
           CapriBubbleTail.Left,
       "bubble switches to RIGHT when Capri is near the upper-left monitor edge");
var upperRightAvatar = new Rectangle(1830, 4, 80, 175);
var bubbleOnLeft = CapriChatPlacement.Answer(
    upperRightAvatar, bubbleSize, hoverArea);
Verify(bubbleOnLeft.X + bubbleSize.Width + 6 == upperRightAvatar.Left &&
       CapriBubbleTailPolicy.Direction(
           new Rectangle(bubbleOnLeft, bubbleSize), upperRightAvatar) ==
           CapriBubbleTail.Right,
       "bubble switches to LEFT near upper-right monitor edge, tail points at Capri");
var tinyArea = new Rectangle(0, 0, 250, 400);
var tinyAvatar = new Rectangle(90, 3, 70, 140);
var cannotFitSides = CapriChatPlacement.Answer(
    tinyAvatar, bubbleSize, tinyArea);
Verify(cannotFitSides.Y == tinyAvatar.Bottom + 6 &&
       !new Rectangle(cannotFitSides, bubbleSize).IntersectsWith(tinyAvatar),
       "bubble only falls BELOW when above and both lateral positions cannot fit");
Verify(CapriBubbleTailPolicy.Direction(
           new Rectangle(answerAbove, bubbleSize),
           new Rectangle(300, 430, 120, 220)) == CapriBubbleTail.Down &&
       CapriBubbleTailPolicy.Direction(
           new Rectangle(cannotFitSides, bubbleSize), tinyAvatar) ==
           CapriBubbleTail.Up &&
       CapriBubbleTailPolicy.HorizontalTip(
           new Rectangle(answerAbove, bubbleSize),
           new Rectangle(300, 430, 120, 220)) >= 22 &&
       CapriBubbleTailPolicy.VerticalTip(
           new Rectangle(answerLeftAtTop, bubbleSize),
           new Rectangle(300, 3, 120, 220)) >= 22,
       "speech tail uses correct vertical/horizontal direction and clamps tip");
// When the hover bar must sit above Capri near the taskbar, the
// speech bubble must rise above it rather than cover Chat/All/Mic.
var visualNearTaskbar = new Rectangle(850, 930, 120, 92);
var hoveringBar = new Rectangle(
    CapriChatPlacement.Hover(visualNearTaskbar, hoverSize, hoverArea),
    hoverSize);
var raisedBubble = CapriChatPlacement.Answer(visualNearTaskbar,
    bubbleSize, hoverArea, hoveringBar);
Verify(!new Rectangle(raisedBubble, bubbleSize).IntersectsWith(hoveringBar) &&
       raisedBubble.Y + bubbleSize.Height + 10 == hoveringBar.Top,
       "speech bubble rises above the hover toolbar near taskbar");

// C4.4: the bubble must fall back toward the visible sprite the moment
// the three-button toolbar disappears. Only VISIBLE windows reserve space.
var nothingReserved = CapriOverlayReservationPolicy.Active(
    hoveringBar, false, Rectangle.Empty, false);
var hoverReserved = CapriOverlayReservationPolicy.Active(
    hoveringBar, true, Rectangle.Empty, false);
var lowerBubble = CapriChatPlacement.Answer(visualNearTaskbar,
    bubbleSize, hoverArea, nothingReserved);
var higherBubble = CapriChatPlacement.Answer(visualNearTaskbar,
    bubbleSize, hoverArea, hoverReserved);
Verify(nothingReserved.IsEmpty && hoverReserved == hoveringBar &&
       higherBubble.Y < lowerBubble.Y &&
       lowerBubble.Y + bubbleSize.Height + 6 == visualNearTaskbar.Top,
       "bubble rises with visible hover actions then lowers when buttons hide");

// The separate input composer replaces the hover bar as the active
// obstacle. It must likewise raise the bubble and release the space on hide.
var composerBounds = new Rectangle(
    CapriChatPlacement.Composer(visualNearTaskbar,
        new Size(290, 46), hoverArea), new Size(290, 46));
var composerReserved = CapriOverlayReservationPolicy.Active(
    hoveringBar, false, composerBounds, true);
var bothReserved = CapriOverlayReservationPolicy.Active(
    hoveringBar, true, composerBounds, true);
var composerRaised = CapriChatPlacement.Answer(visualNearTaskbar,
    bubbleSize, hoverArea, composerReserved);
Verify(composerReserved == composerBounds &&
       bothReserved == composerBounds &&
       composerRaised.Y < lowerBubble.Y &&
       !new Rectangle(composerRaised, bubbleSize).IntersectsWith(composerBounds),
       "visible quick input lifts answer bubble and takes priority over hover");

// A hidden composer cannot leave a phantom gap when a toolbar is shown.
Verify(CapriOverlayReservationPolicy.Active(
           hoveringBar, true, composerBounds, false) == hoveringBar &&
       CapriOverlayReservationPolicy.Active(
           Rectangle.Empty, true, composerBounds, false).IsEmpty,
       "hidden or empty overlay never reserves bubble placement space");

// When there isn't enough room above either overlay, move the bubble
// to an available side rather than painting through the toolbar.
var tallVisual = new Rectangle(900, 75, 100, 940);
var hoverNearScreenTop = new Rectangle(
    CapriChatPlacement.Hover(tallVisual, hoverSize, hoverArea),
    hoverSize);
var sideBubble = CapriChatPlacement.Answer(tallVisual,
    bubbleSize, hoverArea, hoverNearScreenTop);
Verify(!new Rectangle(sideBubble, bubbleSize).IntersectsWith(hoverNearScreenTop) &&
       sideBubble.X >= hoverArea.Left && sideBubble.Y >= hoverArea.Top,
       "speech bubble avoids hover buttons even when no vertical space exists");
var answerRightEdge = CapriChatPlacement.Answer(
    new Rectangle(1900, 330, 50, 100), new Size(250, 132), hoverArea);
Verify(answerRightEdge.X >= hoverArea.Left &&
       answerRightEdge.X + 250 <= hoverArea.Right,
       "speech bubble remains inside active monitor at right edge");
var chatTimeouts = ChatPreferences.Default with {
    HoverHideSeconds = 3, ChatHideSeconds = 25, AnswerHideSeconds = 20
};
Verify(chatTimeouts.HoverHideSeconds == 3 &&
       chatTimeouts.ChatHideSeconds == 25 &&
       chatTimeouts.AnswerHideSeconds == 20 &&
       chatTimeouts.ComposerHideSeconds == 18,
       "Capri hover, composer, chat and answer hide durations stay independent");
Verify((ChatPreferences.Default with { ComposerHideSeconds = 0 }).ComposerHideSeconds == 0 &&
       CapriChatPlacement.Composer(visualIdle, new Size(290, 46),
           hoverArea).Y == visualIdle.Bottom + 12 &&
       CapriChatPlacement.Composer(
           new Rectangle(900, 970, 58, 65), new Size(290, 46),
           hoverArea).Y == 912,
       "quick composer prefers below, flips above near taskbar, 0 disables auto-hide");

Verify(CapriHoverVisibilityPolicy.CanShowDuringMotion(false, false) &&
       !CapriHoverVisibilityPolicy.CanShowDuringMotion(false, true) &&
       !CapriHoverVisibilityPolicy.CanShowDuringMotion(true, false) &&
       !CapriHoverVisibilityPolicy.CanShowDuringMotion(true, true),
       "Chat, All and Mic hover buttons are disabled during falling or dragging");

// C4.3: only a completed reply expires; simply hovering or keeping
// the pointer inside must not grant infinite reappearance / extra time.
Verify(!CapriAnswerVisibilityPolicy.ShouldHide(true, false, -1, 50000, 20, false) &&
       !CapriAnswerVisibilityPolicy.ShouldHide(true, true, 1000, 20500, 20, false) &&
       CapriAnswerVisibilityPolicy.ShouldHide(true, true, 1000, 21000, 20, false) &&
       CapriAnswerVisibilityPolicy.ShouldHide(true, true, 1000, 30000, 20, true) &&
       !CapriAnswerVisibilityPolicy.ShouldHide(true, true, 1000, 30000, 0, false) &&
       !CapriAnswerVisibilityPolicy.ShouldHide(false, true, 1000, 30000, 20, false),
       "fixed Capri bubble lifetime expires even if pointer still hovers");
Verify(!CapriAnswerVisibilityPolicy.ShouldHide(
           true, true, 1000, 6999,
           ChatPreferences.Default.AnswerHideSeconds, false) &&
       CapriAnswerVisibilityPolicy.ShouldHide(
           true, true, 1000, 7000,
           ChatPreferences.Default.AnswerHideSeconds, false) &&
       CapriAnswerVisibilityPolicy.ShouldHide(
           true, true, 1000, 9000,
           ChatPreferences.Default.AnswerHideSeconds, true) &&
       CapriAnswerVisibilityPolicy.ShouldHide(
           true, true, 1000, 601000, 600, true),
       "default 6-second timeout and selectable ten-minute timeout clear without hover pause");
var shortBubble = CapriAnswerBubblePolicy.Measure("Halo!",
    (s, width) => 18);
Verify(shortBubble.Size.Width == CapriAnswerBubblePolicy.MinWidth &&
       shortBubble.Size.Height == CapriAnswerBubblePolicy.MinHeight &&
       !shortBubble.Overflow && shortBubble.Text == "Halo!",
       "short Capri speech reply stays compact with no expand button");
var longBubble = CapriAnswerBubblePolicy.Measure(
    new string('x', 200),
    (s, width) => (s.Length + 13) / 14 * 16);
Verify(longBubble.Size.Width <= CapriAnswerBubblePolicy.MaxWidth &&
       longBubble.Size.Height <= CapriAnswerBubblePolicy.MaxHeight &&
       longBubble.Overflow && longBubble.Text.EndsWith("…"),
       "long answer is clamped with ellipsis and expand state");
var streamingBubble = CapriAnswerBubblePolicy.Measure(
    "beginning " + new string('a', 200) + " latest",
    (s, width) => (s.Length + 13) / 14 * 16,
    latestDuringStream: true);
Verify(streamingBubble.Overflow &&
       streamingBubble.Text.StartsWith("…") &&
       streamingBubble.Text.EndsWith("latest"),
       "streaming bubble keeps newer incoming text while bounded");
Verify(CapriAnswerBubblePolicy.MinWidth == 168 &&
       CapriAnswerBubblePolicy.MaxWidth == 250 &&
       CapriAnswerBubblePolicy.MinHeight == 58 &&
       CapriAnswerBubblePolicy.MaxHeight == 132 &&
       CapriAnswerBubblePolicy.TailHeight == 14,
       "square speech bubble stays inside design limits with centered tail");
var compactPreference = ChatPreferences.Default with {
    BubbleMinWidth = 190, BubbleMaxWidth = 320,
    BubbleMinHeight = 68, BubbleMaxHeight = 170,
    BubbleFontTenths = 105, BubbleOpacityPercent = 78,
    BubbleGap = 16, BubblePreferredSide = "below"
};
var customShort = CapriAnswerBubblePolicy.Measure("Halo",
    (s, width) => 18, minWidth: compactPreference.BubbleMinWidth,
    maxWidth: compactPreference.BubbleMaxWidth,
    minHeight: compactPreference.BubbleMinHeight,
    maxHeight: compactPreference.BubbleMaxHeight);
var customLong = CapriAnswerBubblePolicy.Measure(new string('x', 300),
    (s, width) => (s.Length + 13) / 14 * 16,
    minWidth: compactPreference.BubbleMinWidth,
    maxWidth: compactPreference.BubbleMaxWidth,
    minHeight: compactPreference.BubbleMinHeight,
    maxHeight: compactPreference.BubbleMaxHeight);
Verify(customShort.Size == new Size(190, 68) &&
       !customShort.Overflow &&
       customLong.Size == new Size(320, 160) && customLong.Overflow,
       "C5.1 custom bubble sizing changes only visual bounds and still truncates");
var belowPreferred = CapriChatPlacement.Answer(visualIdle,
    customShort.Size, hoverArea, Rectangle.Empty,
    compactPreference.BubblePreferredSide, compactPreference.BubbleGap);
// C5.2: a requested BELOW position remains first priority when it fits.
// When it cannot fit near the taskbar, prefer a fully visible side bubble
// instead of reverting to ABOVE and ignoring the new lateral fallback.
var bottomEdgeSprite = new Rectangle(900, 960, 58, 65);
var sideFallbackBelow = CapriChatPlacement.Answer(
    bottomEdgeSprite, customShort.Size, hoverArea,
    Rectangle.Empty, "below", 16);
Verify(belowPreferred.Y == visualIdle.Bottom + 16 &&
       sideFallbackBelow.X + customShort.Size.Width + 16 ==
           bottomEdgeSprite.Left &&
       sideFallbackBelow.Y >= hoverArea.Top &&
       sideFallbackBelow.Y + customShort.Size.Height <= hoverArea.Bottom &&
       CapriBubbleTailPolicy.Direction(
           new Rectangle(sideFallbackBelow, customShort.Size),
           bottomEdgeSprite) == CapriBubbleTail.Right &&
       CapriChatPlacement.Answer(visualIdle, customShort.Size,
           hoverArea, Rectangle.Empty, "above", 16).Y ==
           visualIdle.Top - customShort.Size.Height - 16,
       "C5.1/C5.2 bubble preferences respect side fallback and screen bounds");

// C5.4: placement-selected tail direction is authoritative. A side bubble
// never carries the old downward tail, even with a separately-sized footer.
var leftPlacement = CapriChatPlacement.AnswerWithTail(upperRightAvatar,
    bubbleSize, hoverArea, Rectangle.Empty, "above", 6);
var rightPlacement = CapriChatPlacement.AnswerWithTail(topLeftAvatar,
    bubbleSize, hoverArea, Rectangle.Empty, "above", 6);
var topPlacement = CapriChatPlacement.AnswerWithTail(
    new Rectangle(300, 430, 120, 220), bubbleSize,
    hoverArea, Rectangle.Empty, "above", 6);
var bottomPlacement = CapriChatPlacement.AnswerWithTail(
    new Rectangle(300, 430, 120, 220), bubbleSize,
    hoverArea, Rectangle.Empty, "below", 6);
Verify(leftPlacement.Tail == CapriBubbleTail.Right &&
       leftPlacement.Location.X + bubbleSize.Width + 6 == upperRightAvatar.Left &&
       rightPlacement.Tail == CapriBubbleTail.Left &&
       rightPlacement.Location.X == topLeftAvatar.Right + 6 &&
       topPlacement.Tail == CapriBubbleTail.Down &&
       bottomPlacement.Tail == CapriBubbleTail.Up,
       "C5.4 tail is explicitly oriented toward Capri in all four placements");
Verify(CapriAnswerBubblePolicy.LatestParagraph(
           "Pertama.\r\n\r\nKedua.\r\n\r\nParagraf paling baru.  ") ==
           "Paragraf paling baru." &&
       CapriAnswerBubblePolicy.LatestParagraph("Sedang menjawab…") ==
           "Sedang menjawab…" &&
       CapriAnswerBubblePolicy.LatestParagraph("\n\n") == "",
       "C5.4 bubble shows only the newest paragraph without touching full history");
var longLastParagraph = new string('z', 1600);
int SimulatedWrappedHeight(string value, int width) =>
    ((value.Length + Math.Max(1, width / 7) - 1) /
     Math.Max(1, width / 7)) * 16;
var normalParagraphFit = CapriAnswerBubblePolicy.Measure(
    longLastParagraph, SimulatedWrappedHeight);
var expandedParagraphFit = CapriAnswerBubblePolicy.Measure(
    longLastParagraph, SimulatedWrappedHeight,
    maxWidth: 600, maxHeight: 430, expanded: true);
Verify(normalParagraphFit.Overflow &&
       expandedParagraphFit.Size.Width > normalParagraphFit.Size.Width &&
       expandedParagraphFit.Size.Width <= 600 &&
       expandedParagraphFit.Size.Height <= 430 &&
       CapriAnswerBubblePolicy.FooterHeight == 18,
       "C5.4/C5.6 expanded bubble remains bounded with a compact footer");

// C5.5: the expand control is a physically connected bubble corner tab,
// not an isolated square separated by empty transparent footer pixels.
var connectedTab = CapriAnswerBubblePolicy.ConnectedExpandTab(
    new Size(250, 160), 0);
var connectedTabSide = CapriAnswerBubblePolicy.ConnectedExpandTab(
    new Size(250, 160), CapriAnswerBubblePolicy.TailHeight);
Verify(connectedTab.Top < 160 - CapriAnswerBubblePolicy.FooterHeight &&
       connectedTab.Bottom == 160 &&
       connectedTab.Right <= 250 &&
       connectedTab.Width >= 24 &&
       connectedTabSide.Left < connectedTab.Left &&
       CapriAnswerBubblePolicy.ConnectedExpandTab(
           new Size(40, 40), 0).IsEmpty,
       "C5.5 expand tab overlaps the bubble body and stays inside its window");
// The final line of a paragraph stays left aligned; the earlier wrapped
// line stretches inter-word spacing to reach both content margins.
int FixedWordWidth(string word) => word.Length * 7;
var justifiedLines = CapriJustifiedTextLayout.Wrap(
    "Satu dua tiga empat", 90, FixedWordWidth);
var explicitLines = CapriJustifiedTextLayout.Wrap(
    "Baris satu\nBaris akhir", 300, FixedWordWidth);
var longWordLines = CapriJustifiedTextLayout.Wrap(
    "abcdefghijk", 30, FixedWordWidth);
Verify(justifiedLines.Count == 2 &&
       justifiedLines[0].Text == "Satu dua" &&
       justifiedLines[0].Justify &&
       justifiedLines[1].Text == "tiga empat" &&
       !justifiedLines[1].Justify &&
       explicitLines.Count == 2 &&
       !explicitLines[0].Justify &&
       !explicitLines[1].Justify &&
       longWordLines.Count >= 3 &&
       CapriJustifiedTextLayout.MeasureHeight(
           "Satu dua tiga empat", 90, 17, FixedWordWidth) == 34,
       "C5.5 justified paragraph wrapping respects last lines, newlines and long words");
// Expanded minimum width is now allowed above the 220px compact limit:
// this prevents the narrow tall 168px column seen in the first screenshot.
var expandedWide = CapriAnswerBubblePolicy.Measure(
    new string('z', 360),
    (value, width) => (value.Length / Math.Max(1, width / 8) + 1) * 17,
    minWidth: 340, maxWidth: 600, minHeight: 68,
    maxHeight: 430, expanded: true);
Verify(expandedWide.Size.Width >= 340 &&
       expandedWide.Size.Width <= 600 &&
       expandedWide.Size.Height <= 430,
       "C5.5 expanded mode prefers a wide monitor-bounded bubble");

// C5.6: shorten the visible gap under compact speech text without
// changing caller-configured minimum height, text overflow, or tail direction.
var tightlyFittedTwoLines = CapriAnswerBubblePolicy.Measure(
    "Dua baris", (value, width) => 32);
var tightlyFittedThreeLines = CapriAnswerBubblePolicy.Measure(
    "Tiga baris", (value, width) => 48);
var reducedTab = CapriAnswerBubblePolicy.ConnectedExpandTab(
    new Size(250, 140), 0);
var reducedSideTab = CapriAnswerBubblePolicy.ConnectedExpandTab(
    new Size(250, 140), CapriAnswerBubblePolicy.TailHeight);
var reducedDownTailTab = CapriAnswerBubblePolicy.ConnectedExpandTab(
    new Size(250, 140), 0, CapriAnswerBubblePolicy.TailHeight);
int compactBodyBottom = 140 - CapriAnswerBubblePolicy.FooterHeight;
Verify(CapriAnswerBubblePolicy.VerticalPadding == 18 &&
       CapriAnswerBubblePolicy.TextTopPadding == 10 &&
       CapriAnswerBubblePolicy.TextBottomPadding == 8 &&
       CapriAnswerBubblePolicy.FooterHeight == 18 &&
       tightlyFittedTwoLines.Size.Height == 64 &&
       tightlyFittedThreeLines.Size.Height == 80 &&
       !tightlyFittedTwoLines.Overflow &&
       reducedTab.Width == 26 && reducedTab.Height == 24 &&
       reducedTab.Top == compactBodyBottom - 6 &&
       reducedTab.Bottom == 140 &&
       reducedDownTailTab.Top == compactBodyBottom -
           CapriAnswerBubblePolicy.TailHeight - 6 &&
       reducedDownTailTab.Bottom == 140 - CapriAnswerBubblePolicy.TailHeight &&
       reducedSideTab.Right <= 250 &&
       reducedSideTab.Left < reducedTab.Left,
       "C5.6 tight body spacing and a smaller tab attached to the painted bubble edge");

// C5.7: painting and measurement share a 10px top / 8px bottom
// inset. Truncated text must not inherit the former 18px internal
// expand row; footer is already OUTSIDE the bubble body.
int SyntheticLineHeight(string value, int width) =>
    ((value.Length + 13) / 14) * 16;
var clippedCompact = CapriAnswerBubblePolicy.Measure(
    new string('q', 300), SyntheticLineHeight,
    minWidth: 168, maxWidth: 250, minHeight: 58, maxHeight: 132);
int clippedPaintHeight = SyntheticLineHeight(
    clippedCompact.Text, 250 - CapriAnswerBubblePolicy.HorizontalPadding);
var exactExpanded = CapriAnswerBubblePolicy.Measure(
    "Paragraf", (value, width) => 64,
    minWidth: 340, maxWidth: 600,
    minHeight: 68, maxHeight: 430, expanded: true);
Verify(clippedCompact.Overflow &&
       clippedCompact.Size.Height < 132 &&
       clippedCompact.Size.Height ==
           clippedPaintHeight +
           CapriAnswerBubblePolicy.VerticalPadding +
           CapriAnswerBubblePolicy.TailHeight &&
       exactExpanded.Size.Height == 64 +
           CapriAnswerBubblePolicy.VerticalPadding +
           CapriAnswerBubblePolicy.TailHeight &&
       CapriAnswerBubblePolicy.VerticalPadding ==
           CapriAnswerBubblePolicy.TextTopPadding +
           CapriAnswerBubblePolicy.TextBottomPadding,
       "C5.7 balanced bottom padding with or without expand, including truncated and expanded text");

// S15-C6.1 integration: active user surfaces always win over passive
// bubble/Quick Input, and transitions cannot leak overlays to Satou.
bool CanOverlay(
    bool capri = true, bool visible = true, bool dragging = false,
    bool teleport = false, bool transit = false, bool dockExit = false,
    bool chat = false, bool settings = false, bool radial = false,
    bool category = false) =>
    CapriUiOverlayPolicy.CanShowPassiveAnswer(capri, visible,
        dragging, teleport, transit, dockExit, chat, settings, radial, category);
Verify(CanOverlay() &&
       !CanOverlay(capri: false) &&
       !CanOverlay(visible: false) &&
       !CanOverlay(dragging: true) &&
       !CanOverlay(teleport: true) &&
       !CanOverlay(transit: true) &&
       !CanOverlay(dockExit: true),
       "C6.1 passive answer is limited to visible, stable Capri scenes");
Verify(!CanOverlay(chat: true) &&
       !CanOverlay(settings: true) &&
       !CanOverlay(radial: true) &&
       !CanOverlay(category: true),
       "C6.1 active Chat/Settings/radial panels suppress speech overlays");
Verify(CapriUiOverlayPolicy.CanKeepQuickInput(
           true, true, false, false, false, false,
           false, false, false, false) &&
       !CapriUiOverlayPolicy.CanKeepQuickInput(
           true, true, false, false, false, false,
           true, false, false, false) &&
       !CapriUiOverlayPolicy.CanKeepQuickInput(
           true, true, false, false, false, false,
           false, true, false, false) &&
       !CapriUiOverlayPolicy.CanKeepQuickInput(
           true, true, true, false, false, false,
           false, false, false, false),
       "C6.1 Quick Input may stay open only without active competing windows");
// Keep geometry monitor-relative for multi-screen layouts with NEGATIVE
// virtual desktop coordinates, without shifting the accepted C5.7 layout.
var secondaryWorkArea = new Rectangle(-1920, 0, 1920, 1040);
var secondaryVisual = new Rectangle(-1790, 440, 88, 170);
var secondaryHover = CapriChatPlacement.Hover(
    secondaryVisual, hoverSize, secondaryWorkArea);
var secondaryAnswer = CapriChatPlacement.AnswerWithTail(
    secondaryVisual, bubbleSize, secondaryWorkArea,
    Rectangle.Empty, "above", 6);
Verify(secondaryWorkArea.Contains(
           new Rectangle(secondaryHover, hoverSize)) &&
       secondaryWorkArea.Contains(
           new Rectangle(secondaryAnswer.Location, bubbleSize)) &&
       secondaryAnswer.Tail == CapriBubbleTail.Down,
       "C6.1 negative-origin monitor keeps hover and answer on the same screen");

// S15-C6.2: All Chat is an answer-only VIEW of the existing turns,
// never a second transcript. Failed/empty replies do not become pages.
var answerPages = CapriAnswerHistoryPolicy.AnswerIndexes(
    new[] { false, true, false, true, true, false });
Verify(answerPages.SequenceEqual(new[] { 1, 3, 4 }) &&
       CapriAnswerHistoryPolicy.SelectLatest(answerPages) == 4 &&
       CapriAnswerHistoryPolicy.Page(answerPages, 4) == 3,
       "C6.2 read-only answer history skips unanswered turns and opens latest");
Verify(CapriAnswerHistoryPolicy.Move(answerPages, 4, -1) == 3 &&
       CapriAnswerHistoryPolicy.Move(answerPages, 3, -1) == 1 &&
       CapriAnswerHistoryPolicy.Move(answerPages, 1, -1) == 1 &&
       CapriAnswerHistoryPolicy.Move(answerPages, 1, 1) == 3 &&
       CapriAnswerHistoryPolicy.Move(answerPages, 4, 1) == 4 &&
       CapriAnswerHistoryPolicy.Move(answerPages, -1, 0) == 4,
       "C6.2 previous and next clamp to answer boundaries without changing source turns");
var emptyAnswerPages = CapriAnswerHistoryPolicy.AnswerIndexes(
    new[] { false, false });
Verify(emptyAnswerPages.Length == 0 &&
       CapriAnswerHistoryPolicy.SelectLatest(emptyAnswerPages) == -1 &&
       CapriAnswerHistoryPolicy.Move(emptyAnswerPages, -1, 1) == -1 &&
       CapriAnswerHistoryPolicy.Page(emptyAnswerPages, -1) == 0,
       "C6.2 answer-only history has a safe empty state");

// C6.2: Capri's Chat exposes answer + input. All Chat exposes ONLY
// answer viewer navigation; Satou's minimal-dark legacy toolbar is intact.
var capriChatLayout = CapriChatPanelModePolicy.For(true, false);
var capriAnswersLayout = CapriChatPanelModePolicy.For(true, true);
var satouLegacyLayout = CapriChatPanelModePolicy.For(false, false);
var satouAnswerRequested = CapriChatPanelModePolicy.For(false, true);
Verify(capriChatLayout.NightHeader &&
       capriChatLayout.Input &&
       !capriChatLayout.AnswerNavigation &&
       !capriChatLayout.LegacyToolbar &&
       capriAnswersLayout.NightHeader &&
       !capriAnswersLayout.Input &&
       capriAnswersLayout.AnswerNavigation &&
       !capriAnswersLayout.LegacyToolbar,
       "C6.2 Capri Chat input and read-only All Chat viewer have exclusive controls");
Verify(satouLegacyLayout == satouAnswerRequested &&
       satouLegacyLayout.LegacyToolbar &&
       satouLegacyLayout.Input &&
       !satouLegacyLayout.NightHeader &&
       !satouLegacyLayout.AnswerNavigation,
       "C6.2 Satou dark ChatPanel and its original controls are unchanged");

// C6.2.1: the Single/Semua header switch belongs to read-only All Chat.
// The input never reappears, and pagination only shows in Single mode.
Verify(CapriChatPanelModePolicy.ShowAnswerNavigation(true, true, false) &&
       !CapriChatPanelModePolicy.ShowAnswerNavigation(true, true, true) &&
       !CapriChatPanelModePolicy.ShowAnswerNavigation(true, false, false) &&
       !CapriChatPanelModePolicy.ShowAnswerNavigation(false, true, false) &&
       CapriChatPanelModePolicy.HistoryToggleLabel(false) == "Semua" &&
       CapriChatPanelModePolicy.HistoryToggleLabel(true) == "Single" &&
       !CapriChatPanelModePolicy.For(true, true).Input,
       "C6.2.1 All Chat toggles between single-answer paging and all answers without input");
Verify(answerPages.Select(i => new[] { "draft 0", "Jawaban A", "draft 2",
              "Jawaban B", "Jawaban C", "draft 5" }[i])
       .SequenceEqual(new[] { "Jawaban A", "Jawaban B", "Jawaban C" }) &&
       CapriAnswerHistoryPolicy.Page(answerPages,
           CapriAnswerHistoryPolicy.Move(answerPages, 4, -1)) == 2,
       "C6.2.1 combined viewer lists only assistant answers and preserves existing page selection");

// C6.2.2: old left/right/bottom chamfer strokes may not survive a resize.
// Every paint frame must use the latest bounds, including tiny sizes and
// nonzero virtual desktop origins; no cached points from prior frames.
var smallFrame = CapriNightCityFrameGeometry.ChamferPoints(
    new Rectangle(0, 0, 330, 180), 8);
var largeFrame = CapriNightCityFrameGeometry.ChamferPoints(
    new Rectangle(0, 0, 950, 720), 8);
var offsetFrame = CapriNightCityFrameGeometry.ChamferPoints(
    new Rectangle(-1920, 40, 440, 520), 9);
var tinyFrame = CapriNightCityFrameGeometry.ChamferPoints(
    new Rectangle(3, 9, 8, 7), 9);
Verify(!CapriNightCityFrameGeometry.RequiresNativeChildRegion(true) &&
       CapriNightCityFrameGeometry.RequiresNativeChildRegion(false) &&
       smallFrame.Length == 8 &&
       smallFrame[0] == new Point(8, 0) &&
       smallFrame[2] == new Point(329, 8) &&
       smallFrame[4] == new Point(321, 179) &&
       largeFrame.Length == 8 &&
       largeFrame[2] == new Point(949, 8) &&
       largeFrame[4] == new Point(941, 719) &&
       offsetFrame.Length == 8 &&
       offsetFrame[0] == new Point(-1911, 40) &&
       offsetFrame[2] == new Point(-1481, 49) &&
       offsetFrame[4] == new Point(-1490, 559) &&
       tinyFrame.Length == 8 &&
       tinyFrame.All(p => new Rectangle(3, 9, 8, 7).Contains(p)) &&
       CapriNightCityFrameGeometry.ChamferPoints(
           Rectangle.Empty, 8).Length == 0,
       "C6.2.2 Night City frame redraw geometry tracks current bounds on resize");

// C6.3: keep the reading viewport stable across incremental All Chat
// updates; follow new text only when the reader is already at the bottom.
Verify(CapriHistoryViewportPolicy.ShouldFollowEnd(true, true, 0, 0) &&
       CapriHistoryViewportPolicy.ShouldFollowEnd(true, true, 92, 100) &&
       CapriHistoryViewportPolicy.ShouldFollowEnd(true, true, 100, 100) &&
       !CapriHistoryViewportPolicy.ShouldFollowEnd(true, true, 50, 100) &&
       !CapriHistoryViewportPolicy.ShouldFollowEnd(false, true, 100, 100) &&
       !CapriHistoryViewportPolicy.ShouldFollowEnd(true, false, 100, 100),
       "C6.3 only follow live combined answers when the reader was at the bottom");
Verify(CapriHistoryViewportPolicy.RestoredOffset(true, 0, 260) == 260 &&
       CapriHistoryViewportPolicy.RestoredOffset(false, 55, 260) == 55 &&
       CapriHistoryViewportPolicy.RestoredOffset(false, 220, 70) == 70 &&
       CapriHistoryViewportPolicy.RestoredOffset(false, -2, 0) == 0,
       "C6.3 scroll restore clamps after changed answer height");
var afterTrimAnswerPages = new[] { 0, 2, 4 };
Verify(CapriAnswerHistoryPolicy.AfterRemovingOldest(-1) == -1 &&
       CapriAnswerHistoryPolicy.AfterRemovingOldest(0) == 0 &&
       CapriAnswerHistoryPolicy.AfterRemovingOldest(4) == 3 &&
       CapriAnswerHistoryPolicy.ResolveSelection(afterTrimAnswerPages, 0) == 0 &&
       CapriAnswerHistoryPolicy.ResolveSelection(afterTrimAnswerPages, 1) == 2 &&
       CapriAnswerHistoryPolicy.ResolveSelection(afterTrimAnswerPages, 3) == 4 &&
       CapriAnswerHistoryPolicy.ResolveSelection(afterTrimAnswerPages, 50) == 4 &&
       CapriAnswerHistoryPolicy.ResolveSelection(afterTrimAnswerPages, -1) == 4 &&
       CapriAnswerHistoryPolicy.ResolveSelection(Array.Empty<int>(), 7) == -1,
       "C6.3 trimmed answers keep the nearest surviving page, not an unrelated latest answer");

// C6.4: Chat and All Chat display the original user prompt together
// with Capri's reply. The viewer still has no editor or alternate transport.
var syntheticQuestions = new[] { "Halo Capri", "", "Kenapa Python populer?", "Masih menunggu…" };
var syntheticReplies = new[] { "Halo juga!", "Jawaban tanpa prompt", "Karena mudah dipakai.", "" };
var syntheticPairs = CapriAnswerHistoryPolicy.AnswerIndexes(
    syntheticQuestions.Select((question, i) =>
        CapriConversationTurnPolicy.HasVisibleContent(question, syntheticReplies[i]))
        .ToArray());
Verify(syntheticPairs.SequenceEqual(new[] { 0, 1, 2, 3 }) &&
       CapriConversationTurnPolicy.HasQuestion(syntheticQuestions[0]) &&
       !CapriConversationTurnPolicy.HasQuestion(syntheticQuestions[1]) &&
       CapriConversationTurnPolicy.HasVisibleContent("Pertanyaan belum dijawab", "") &&
       !CapriConversationTurnPolicy.HasVisibleContent("  ", "\r\n") &&
       CapriConversationTurnPolicy.UserLabel == "KAMU" &&
       CapriConversationTurnPolicy.AssistantLabel == "CAPRI",
       "C6.4 Chat and All Chat retain user prompts, assistant replies and pending questions");
Verify(CapriAnswerHistoryPolicy.Move(syntheticPairs, 3, -1) == 2 &&
       CapriAnswerHistoryPolicy.Move(syntheticPairs, 0, 1) == 1 &&
       !CapriChatPanelModePolicy.For(true, true).Input &&
       CapriChatPanelModePolicy.For(true, false).Input,
       "C6.4 Single/Semua pair history remains read-only while Chat keeps input");

// C6.5: the microphone is controlled by the authoritative Python
// voice.phase, not by optimistic button clicks. The tiny timer appears on
// the RIGHT of Mic only in recording; no new recorder is created.
Verify(CapriMicTimerPolicy.IdleWidth == 126 &&
       CapriMicTimerPolicy.RecordingWidth == 178 &&
       CapriMicTimerPolicy.TimerWidth == 52 &&
       CapriMicTimerPolicy.IsRecording("recording") &&
       !CapriMicTimerPolicy.IsRecording("idle") &&
       !CapriMicTimerPolicy.IsRecording("processing") &&
       !CapriMicTimerPolicy.IsRecording("speaking") &&
       CapriMicTimerPolicy.Elapsed(12500, 12500) == "00:00" &&
       CapriMicTimerPolicy.Elapsed(72600, 12500) == "01:00" &&
       CapriMicTimerPolicy.Elapsed(138000, 12500) == "02:05" &&
       CapriMicTimerPolicy.Elapsed(8000, 12500) == "00:00",
       "C6.5 timer to the right of Mic follows confirmed recording elapsed time");
Verify(CapriMicControlPolicy.CanRequest(true, true, false, false, false, "idle") &&
       CapriMicControlPolicy.CanRequest(true, true, false, false, false, "recording") &&
       !CapriMicControlPolicy.CanRequest(false, true, false, false, false, "idle") &&
       !CapriMicControlPolicy.CanRequest(true, false, false, false, false, "idle") &&
       !CapriMicControlPolicy.CanRequest(true, true, true, false, false, "idle") &&
       !CapriMicControlPolicy.CanRequest(true, true, false, true, false, "idle") &&
       !CapriMicControlPolicy.CanRequest(true, true, false, false, true, "idle") &&
       !CapriMicControlPolicy.CanRequest(true, true, false, false, false, "confirming") &&
       !CapriMicControlPolicy.CanRequest(true, true, false, false, false, "processing") &&
       !CapriMicControlPolicy.CanRequest(true, true, false, false, false, "speaking") &&
       CapriMicControlPolicy.PendingTimeoutMilliseconds == 5000 &&
       CapriMicControlPolicy.MinToggleIntervalMilliseconds == 650 &&
       CapriMicControlPolicy.IsRapidRepeat(1590, 1000) &&
       !CapriMicControlPolicy.IsRapidRepeat(1650, 1000) &&
       !CapriMicControlPolicy.IsRapidRepeat(250, 0),
       "C6.5 mic toggle is gated by phase and rapid-click guard");

// C6.6: Capri's dragged Chat top must not jump when its adaptive reply
// grows/shrinks at recording/processing/speaking/idle. All Chat remains a
// fixed-height read-only view, and legacy Satou retains bottom anchoring.
Verify(CapriChatReflowPolicy.TopForAdaptiveResize(true, 46, 680, 240) == 46 &&
       CapriChatReflowPolicy.TopForAdaptiveResize(true, 46, 680, 520) == 46 &&
       CapriChatReflowPolicy.TopForAdaptiveResize(false, 46, 680, 520) == 160,
       "C6.6 Capri Chat keeps its top after voice-driven adaptive reflow");
// A GUI Mic-originated conversation is shown in the passive bubble; an
// explicitly opened Chat or All Chat retains priority over that bubble.
Verify(!CapriMicReplyPolicy.ShouldAutoOpenChat(true, true) &&
       CapriMicReplyPolicy.ShouldAutoOpenChat(false, true) &&
       !CapriMicReplyPolicy.ShouldAutoOpenChat(false, false) &&
       !CapriMicReplyPolicy.ShouldShowBubbleText(true, false, "Old answer") &&
       !CapriMicReplyPolicy.ShouldShowBubbleText(true, true, "Menyiapkan jawaban…") &&
       CapriMicReplyPolicy.ShouldShowBubbleText(true, true, "Halo, aku Capri.") &&
       CapriMicReplyPolicy.ShouldShowBubbleText(false, false, "Regular typed answer"),
       "C6.6 voice Mic replies appear in Capri bubble without reviving old text");

// Avatar V1: deterministic no-window/no-image physics checks.
// Mouse-down suspension must be reversible even for a zero-pixel click.
var clickFloating = new CapriGravityMotion();
clickFloating.LockFloating();
clickFloating.Suspend();
clickFloating.RestoreAfterStationaryPress(true, false, 1000);
Verify(clickFloating.Floating && !clickFloating.Falling &&
       CapriShadowStyle.ShowModernIdle(true, clickFloating.Floating,
           false, false, true, false, false),
       "stationary click restores floating lock and shadow eligibility");
var clickFalling = new CapriGravityMotion();
clickFalling.BeginFall(100);
clickFalling.Suspend();
clickFalling.RestoreAfterStationaryPress(false, true, 200);
Verify(clickFalling.Falling && !clickFalling.Floating,
       "stationary click restores falling physics");
var clickLanded = new CapriGravityMotion();
clickLanded.Suspend();
clickLanded.RestoreAfterStationaryPress(false, false, 200);
Verify(!clickLanded.Falling && !clickLanded.Floating,
       "stationary click keeps landed avatar grounded");

var gravity = new CapriGravityMotion();
var upper = new Point(500, 25);
var monitor = new Rectangle(0, 0, 1920, 1080);
var avatar = new Size(120, 210);
Verify(!gravity.Release(upper, avatar, monitor, 1000, .99) &&
       gravity.Falling, "first upper release normally falls");
int initialFeet = 25 + avatar.Height - 7;
Verify(gravity.NextFeet(1090, initialFeet) > initialFeet &&
       gravity.RecentlyReleased(1100) &&
       !gravity.RecentlyReleased(1600),
       "gravity accelerates and tracks a bounded new-release contact window");
gravity.Suspend();
Verify(!gravity.Release(upper, avatar, monitor, 2100, .99) &&
       gravity.Release(upper, avatar, monitor, 3200, .99) &&
       gravity.Hovering(3200) && !gravity.Falling,
       "third consecutive high release triggers idle hover");
Verify(gravity.NextFeet(3400, initialFeet) == initialFeet &&
       gravity.Hovering(82000) && !gravity.Falling,
       "floating lock stays active across long idle periods"); 
// A real new drag cancels an existing float: ordinary drop falls,
 // but high-screen streak or chance can select floating again.
Verify(!gravity.Release(new Point(500, 700), avatar, monitor,
       83000, .99) &&
       !gravity.Floating && gravity.Falling,
       "new drag cancels floating and ordinary drop falls");
Verify(gravity.Release(upper, avatar, monitor,
       83500, .05) && gravity.Floating,
       "new high drag can re-enter floating through chance");
gravity.BeginFall(84000);
Verify(!gravity.Floating && gravity.Falling &&
       gravity.NextFeet(84090, initialFeet) > initialFeet,
       "explicit teleport/event reset leaves floating for gravity");
var lucky = new CapriGravityMotion();
Verify(lucky.Release(upper, avatar, monitor, 100, .05) &&
       lucky.Hovering(100), "rare upper release may hover");
var lower = new CapriGravityMotion();
Verify(!lower.Release(new Point(500, 700), avatar, monitor,
           100, 0, chancePercent: 0, repeatedDrops: 0) &&
       lower.Falling, "lower drops never trigger idle hover");
var preferredFloating = new CapriGravityMotion();
Verify(preferredFloating.Release(new Point(700, 670), avatar, monitor,
        100, .55, chancePercent: 60, repeatedDrops: 0) &&
       preferredFloating.Floating,
       "configurable chance allows floating even below old upper-half restriction");
var repeatFloating = new CapriGravityMotion();
Verify(!repeatFloating.Release(new Point(700, 520), avatar, monitor,
        1000, .9, chancePercent: 0, repeatedDrops: 3, radiusPixels: 70) &&
       !repeatFloating.Release(new Point(722, 537), avatar, monitor,
        2100, .9, chancePercent: 0, repeatedDrops: 3, radiusPixels: 70) &&
       repeatFloating.Release(new Point(710, 525), avatar, monitor,
        3200, .9, chancePercent: 0, repeatedDrops: 3, radiusPixels: 70),
       "three nearby drag releases within 15 seconds trigger floating");
var scatteredFloating = new CapriGravityMotion();
Verify(!scatteredFloating.Release(new Point(100, 120), avatar, monitor,
        1000, .9, chancePercent: 0, repeatedDrops: 2, radiusPixels: 30) &&
       !scatteredFloating.Release(new Point(380, 200), avatar, monitor,
        2000, .9, chancePercent: 0, repeatedDrops: 2, radiusPixels: 30) &&
       !scatteredFloating.Release(new Point(380, 200), avatar, monitor,
        20000, .9, chancePercent: 0, repeatedDrops: 2, radiusPixels: 30),
       "far-apart or expired drag releases reset repeat counter");
Verify((BehaviorPreferences.Default with {
           CapriFloatingReleaseChance = 100,
           CapriFloatingRepeatDrops = 10,
           CapriFloatingRepeatRadius = 250 }).Valid &&
       !(BehaviorPreferences.Default with { CapriFloatingReleaseChance = 101 }).Valid &&
       !(BehaviorPreferences.Default with { CapriFloatingRepeatDrops = 11 }).Valid,
       "floating behavior preferences validate chance and repeat thresholds");
Verify(float.IsFinite(CapriGravityMotion.BobY(1200, true)) &&
       float.IsFinite(CapriGravityMotion.SwayX(1200)) &&
       CapriGravityMotion.ShadowTrail(1200, true, 0) !=
       CapriGravityMotion.ShadowTrail(1600, true, 0),
       "sprite sway and black shadow trail track floating movement");

// V4: the visible body is wider than the old single-pixel center;
 // a narrow ledge crossing the flank must still catch a falling Capri.
var standingBody = new Rectangle(320, 0, 74, 1);
Verify(CapriLandingGeometry.CrossesTop(
        new Rectangle(305, 460, 24, 70), standingBody, 435, 480) &&
       !CapriLandingGeometry.CrossesTop(
        new Rectangle(410, 460, 24, 70), standingBody, 435, 480) &&
       !CapriLandingGeometry.CrossesTop(
        new Rectangle(305, 460, 24, 70), standingBody, 480, 500),
       "swept body lands on narrow icon/window edges, not distant/below surfaces");

Verify(CapriLandingGeometry.CrossesTop(
        new Rectangle(305, 460, 24, 70),
        standingBody, 480, 500, startingTolerance: 56) &&
       !CapriLandingGeometry.CrossesTop(
        new Rectangle(305, 460, 24, 70),
        standingBody, 480, 500),
       "newly released Capri can correct near-edge misses without affecting normal fall");

static Color ShadowRenderedPixel(string tint, int opacity)
{
    using var source = new Bitmap(2, 2);
    using (var paint = Graphics.FromImage(source))
        paint.Clear(Color.Red);
    using var output = new Bitmap(6, 6);
    using (var paint = Graphics.FromImage(output))
    {
        paint.Clear(Color.Transparent);
        using var attributes = new System.Drawing.Imaging.ImageAttributes();
        attributes.SetColorMatrix(CapriShadowStyle.TintMatrix(tint, opacity, 0));
        paint.DrawImage(source, new Rectangle(1, 1, 4, 4),
            0, 0, 2, 2, GraphicsUnit.Pixel, attributes);
    }
    return output.GetPixel(2, 2);
}
var shadowTeal = ShadowRenderedPixel("#00FF88", 35);
var shadowPink = ShadowRenderedPixel("#FF0088", 35);
var shadowLow = ShadowRenderedPixel("#00FF88", 8);
var shadowHigh = ShadowRenderedPixel("#00FF88", 85);
var shadowOff = ShadowRenderedPixel("#00FF88", 0);
Verify(shadowTeal.G > 150 && shadowTeal.R < 90 &&
       shadowPink.R > 150 && shadowPink.G < 90 &&
       shadowLow.A < shadowTeal.A && shadowLow.A > 0 &&
       shadowHigh.A > shadowTeal.A &&
       shadowOff.A == 0,
       "GDI shadow pixels visibly change color/opacity across 0-85%");

Verify(!CapriSeatStabilityPolicy.SupportLost(1000, 1190, 3) &&
       !CapriSeatStabilityPolicy.SupportLost(1000, 1800, 2) &&
       CapriSeatStabilityPolicy.SupportLost(1000, 1800, 3),
       "physics perch survives transient icon/window/dock geometry misses");
Verify(!CapriSeatStabilityPolicy.NewlyObstructed(
        1000, 1200, new IntPtr(12), new IntPtr(20), true, false) &&
       !CapriSeatStabilityPolicy.NewlyObstructed(
        1000, 1800, new IntPtr(12), new IntPtr(12), true, true) &&
       !CapriSeatStabilityPolicy.NewlyObstructed(
        1000, 1800, new IntPtr(12), new IntPtr(20), false, false) &&
       !CapriSeatStabilityPolicy.NewlyObstructed(
        1000, 1800, new IntPtr(12), new IntPtr(20), true, true) &&
       CapriSeatStabilityPolicy.NewlyObstructed(
        1000, 1800, new IntPtr(12), new IntPtr(12), true, false),
       "focus changes do not trigger floating; only newly covered bodies do");

var ledge = new Rectangle(310, 450, 68, 82);
Verify(CapriLandingGeometry.CrossesTop(ledge, 339, 430, 470) &&
       !CapriLandingGeometry.CrossesTop(ledge, 250, 430, 470) &&
       !CapriLandingGeometry.CrossesTop(ledge, 339, 480, 520),
       "small desktop icons collide only when crossed from above");
Verify(CapriLandingGeometry.TrySeat(ledge, monitor, avatar, 210,
       338, out Point onIcon) &&
       onIcon.Y < ledge.Y && onIcon.Y + avatar.Height > ledge.Top,
       "desktop icon and dock seating reuse native perch hip anchor");
Verify(CapriLandingGeometry.Occluded(
           new Rectangle(290, 260, 100, 160),
           new[] { new Rectangle(305, 280, 60, 100) }) &&
       !CapriLandingGeometry.Occluded(
           new Rectangle(290, 260, 100, 160),
           new[] { new Rectangle(500, 500, 60, 100) }),
       "rest occlusion triggers floating only on a real sprite overlap");

Verify(!CapriLandingGeometry.MeaningfullyCovered(
           new Rectangle(0, 0, 100, 100),
           new[] { new Rectangle(75, 75, 20, 20) }) &&
       CapriLandingGeometry.MeaningfullyCovered(
           new Rectangle(0, 0, 100, 100),
           new[] { new Rectangle(0, 0, 62, 48) }) &&
       !CapriLandingGeometry.MeaningfullyCovered(
           new Rectangle(0, 0, 100, 100),
           Array.Empty<Rectangle>()),
       "opening a window without significant seated-body coverage must not float Capri");

Verify(CapriLandingGeometry.TrySeat(
        new Rectangle(400, 350, 38, 50),
        new Rectangle(0, 0, 1920, 1080),
        new Size(240, 250), 230, 50,
        out Point correctedIconSeat) &&
       Math.Abs(correctedIconSeat.X + 120 - 419) <= 2,
       "narrow file-icon perch aligns to visible ledge midpoint instead of overflowing");

// V7: the seating point is stored in *supporting HWND coordinates*.
var movingWindowA = new Rectangle(100, 310, 580, 410);
var movingWindowB = new Rectangle(385, 365, 580, 410);
// Evaluate each TrySeat independently: short-circuit && can skip an
// out-variable assignment and triggers C# CS0165 on the next comparison.
bool seatedA = CapriLandingGeometry.TrySeat(movingWindowA, monitor, avatar,
    210, movingWindowA.Left + 165, out Point fixedSeatA, edgePadding: 10);
bool seatedB = CapriLandingGeometry.TrySeat(movingWindowB, monitor, avatar,
    210, movingWindowB.Left + 165, out Point fixedSeatB, edgePadding: 10);
Verify(seatedA && seatedB &&
       fixedSeatB.X - fixedSeatA.X == movingWindowB.Left - movingWindowA.Left &&
       fixedSeatB.Y - fixedSeatA.Y == movingWindowB.Top - movingWindowA.Top,
       "seated avatar follows the original local anchor when a window is moved");
bool seatedLeft = CapriLandingGeometry.TrySeat(movingWindowA, monitor, avatar,
    210, movingWindowA.Left + 10, out Point leftSeat, edgePadding: 10);
bool seatedRight = CapriLandingGeometry.TrySeat(movingWindowA, monitor, avatar,
    210, movingWindowA.Right - 10, out Point rightSeat, edgePadding: 10);
Verify(seatedLeft && seatedRight &&
       rightSeat.X > leftSeat.X &&
       Math.Abs(leftSeat.X + avatar.Width / 2 -
           (movingWindowA.Left + 10)) <= 2 &&
       Math.Abs(rightSeat.X + avatar.Width / 2 -
           (movingWindowA.Right - 10)) <= 2,
       "window perch can reach either end of the titlebar");
Verify(CapriPerchFacingPolicy.Resolve(1, 1) == -1 &&
       CapriPerchFacingPolicy.Resolve(2, -1) == 1 &&
       CapriPerchFacingPolicy.Resolve(0, 1) == 1 &&
       CapriPerchFacingPolicy.FlipPerch(-1) &&
       !CapriPerchFacingPolicy.FlipPerch(1) &&
       CapriPerchFacingPolicy.BlinkAsset(-1, true) ==
           "perch_blink_flipped" &&
       CapriPerchFacingPolicy.BlinkAsset(-1, false) == "perch_blink" &&
       CapriPerchFacingPolicy.SourceClip("perch", -1,
           c => c == "perch_flipped") == "perch_flipped" &&
       CapriPerchFacingPolicy.SourceClip("perch_talk", -1,
           c => c == "perch_talk_flipped") == "perch_talk_flipped" &&
       CapriPerchFacingPolicy.SourceClip("perch_glitch", -1,
           c => c == "perch_glitch_flipped") == "perch_glitch_flipped" &&
       CapriPerchFacingPolicy.SourceClip("perch", 1,
           c => c == "perch_flipped") == "perch" &&
       CapriPerchFacingPolicy.SourceClip("perch", -1,
           c => false) == "perch" &&
       CapriPerchFacingPolicy.SourceClip("laydown_glitch", -1,
           c => c == "laydown_glitch_flipped") == "laydown_glitch_flipped",
       "left/right perch and laydown select alternate strips with real horizontal mirror");

Verify(CapriPerchFacingPolicy.ResolveForSeat(1, 2, 1) == -1 &&
       CapriPerchFacingPolicy.ResolveForSeat(2, 1, -1) == 1 &&
       CapriPerchFacingPolicy.ResolveForSeat(0, 1, 1) == -1 &&
       CapriPerchFacingPolicy.ResolveForSeat(0, 2, -1) == 1 &&
       CapriPerchFacingPolicy.ResolveForSeat(0, 0, -1) == -1,
       "left and right window edge seats determine sprite direction and blink");
// V7.6: taskbar/dock automatic facing points INWARD, independent of
// last walking direction. Each monitor has its own center, including
// secondary monitors with negative desktop coordinates.
Verify(CapriPerchFacingPolicy.ResolveForScreenSeat(
           0, monitor, 200, -1) == 1 &&
       CapriPerchFacingPolicy.ResolveForScreenSeat(
           0, monitor, 1700, 1) == -1 &&
       CapriPerchFacingPolicy.ResolveForScreenSeat(
           0, new Rectangle(-1920, 0, 1920, 1080), -1740, -1) == 1 &&
       CapriPerchFacingPolicy.ResolveForScreenSeat(
           0, new Rectangle(-1920, 0, 1920, 1080), -220, 1) == -1 &&
       CapriPerchFacingPolicy.ResolveForScreenSeat(
           1, monitor, 200, 1) == -1 &&
       CapriPerchFacingPolicy.ResolveForScreenSeat(
           2, monitor, 1700, -1) == 1 &&
       CapriPerchFacingPolicy.SelectRender("perch_blink", -1,
           x => x == "perch_blink_flipped").Clip == "perch_blink_flipped",
       "taskbar/dock left screen faces right and right screen faces left, native blink follows");
Verify(CapriPerchFacingPolicy.ResolveForScreenSeat(
           0, monitor, 960, 1) == 1 &&
       CapriPerchFacingPolicy.ResolveForScreenSeat(
           0, monitor, 960, -1) == -1 &&
       CapriPerchFacingPolicy.ResolveForScreenSeat(
           0, monitor, 944, 1) == 1 &&
       CapriPerchFacingPolicy.ResolveForScreenSeat(
           0, monitor, 976, -1) == -1 &&
       CapriPerchFacingPolicy.ResolveForScreenSeat(
           0, monitor, 943, -1) == 1 &&
       CapriPerchFacingPolicy.ResolveForScreenSeat(
           0, monitor, 977, 1) == -1 &&
       CapriPerchFacingPolicy.ResolveForScreenSeat(
           0, Rectangle.Empty, 999, 1) == 1,
       "inward Auto facing has a 16px center hysteresis and safe invalid-monitor fallback");

// V7.3 spatial Auto remains. V7.4 keeps the artist's native *_flipped
// source sheet in the renderer instead of normalizing back to canonical.
Verify(CapriPerchFacingPolicy.ResolveForWindowSeat(0, 0, 1,
           movingWindowA, movingWindowA.Left + 30) == -1 &&
       CapriPerchFacingPolicy.ResolveForWindowSeat(0, 0, -1,
           movingWindowA, movingWindowA.Right - 30) == 1 &&
       CapriPerchFacingPolicy.ResolveForWindowSeat(1, 2, 1,
           movingWindowA, movingWindowA.Right - 30) == -1 &&
       CapriPerchFacingPolicy.ResolveForWindowSeat(2, 1, -1,
           movingWindowA, movingWindowA.Left + 30) == 1 &&
       CapriPerchFacingPolicy.ResolveForWindowSeat(0, 1, 1,
           movingWindowA, movingWindowA.Right - 30) == -1 &&
       CapriPerchFacingPolicy.ResolveForWindowSeat(0, 2, -1,
           movingWindowA, movingWindowA.Left + 30) == 1 &&
       CapriPerchFacingPolicy.SelectRender("perch", -1,
           x => x == "perch_flipped") ==
           new CapriPerchFacingPolicy.RenderChoice("perch_flipped", true) &&
       CapriPerchFacingPolicy.SelectRender("perch_blink", -1,
           x => x == "perch_blink_flipped") ==
           new CapriPerchFacingPolicy.RenderChoice("perch_blink_flipped", true) &&
       CapriPerchFacingPolicy.SelectRender("perch_talk", -1,
           x => x == "perch_talk_flipped") ==
           new CapriPerchFacingPolicy.RenderChoice("perch_talk_flipped", true) &&
       CapriPerchFacingPolicy.SelectRender("perch_music", -1,
           x => x == "perch_music_flipped") ==
           new CapriPerchFacingPolicy.RenderChoice("perch_music_flipped", true) &&
       CapriPerchFacingPolicy.SelectRender("perch_blink_glitch", -1,
           x => x == "perch_blink_glitch_flipped") ==
           new CapriPerchFacingPolicy.RenderChoice("perch_blink_glitch_flipped", true) &&
       CapriPerchFacingPolicy.SelectRender("perch_glitch", -1,
           x => x == "perch_glitch_flipped") ==
           new CapriPerchFacingPolicy.RenderChoice("perch_glitch_flipped", true) &&
       CapriPerchFacingPolicy.SelectRender("perch", -1,
           _ => false) ==
           new CapriPerchFacingPolicy.RenderChoice("perch", true) &&
       CapriPerchFacingPolicy.SelectRender("perch", 1,
           x => x == "perch_flipped") ==
           new CapriPerchFacingPolicy.RenderChoice("perch", false),
       "perch Auto uses left/right native alternative clips and a stable mirror");

Verify(CapriSeatStabilityPolicy.WindowGeometryChanged(
           movingWindowA, movingWindowB) &&
       !CapriSeatStabilityPolicy.WindowGeometryChanged(
           movingWindowA, movingWindowA) &&
       !CapriSeatStabilityPolicy.WindowGeometryChanged(
           Rectangle.Empty, movingWindowA) &&
       CapriSeatStabilityPolicy.IgnoreOcclusionDuringWindowMove(1000, 1650) &&
       !CapriSeatStabilityPolicy.IgnoreOcclusionDuringWindowMove(1000, 1651) &&
       !CapriSeatStabilityPolicy.IgnoreOcclusionDuringWindowMove(-1, 1200) &&
       CapriSeatStabilityPolicy.ReleaseOnMinimize(true) &&
       !CapriSeatStabilityPolicy.ReleaseOnMinimize(false) &&
       !CapriSeatStabilityPolicy.AttachedWindowLost(1000, 1050, 1),
       "live HWND motion does not detach perch; minimize bypasses transient debounce");

// Native Modern idle and idle blink glitch must use identical X/Y pivots
// at both default and scaled display heights, including alternate artwork.
Verify(CompanionScenePolicy.IdleGlitchAnchorShift("idle_blink_glitch") ==
           CompanionScenePolicy.ModernStandingAnchorShift &&
       CompanionScenePolicy.IdleGlitchAnchorShift("idle_blink_glitch_flipped") ==
           CompanionScenePolicy.ModernStandingAnchorShift &&
       CompanionScenePolicy.IdleGlitchAnchorShift("perch_glitch") == 0 &&
       CompanionScenePolicy.EventTop("idle_blink_glitch", 460, 200, 384) ==
           CompanionScenePolicy.StandingTop(460, 200) &&
       CompanionScenePolicy.EventTop("idle_blink_glitch_flipped", 660, 380, 384) ==
           CompanionScenePolicy.StandingTop(660, 380) &&
       CompanionScenePolicy.EventTop("perch", 460, 200, 384) !=
           CompanionScenePolicy.StandingTop(460, 200),
       "native idle glitch shares Modern standing pivot without moving seated art");

// Dock dragging uses its own local seat anchor, independent of HWND and
// screen-space X; both normal move and screen transfer preserve the seat.
var oldDock = new Rectangle(550, 860, 310, 80);
var shiftedDock = new Rectangle(840, 710, 310, 80);
var dockMonitor = new Rectangle(0, 0, 1920, 1080);
var dockActor = new Size(260, 340);
bool dockFirst = CapriDockSeatPolicy.TryFollow(oldDock, dockMonitor,
    dockActor, 230, 72, out Point firstDockSeat);
bool dockSecond = CapriDockSeatPolicy.TryFollow(shiftedDock, dockMonitor,
    dockActor, 230, 72, out Point secondDockSeat);
Verify(dockFirst && dockSecond &&
       CapriDockSeatPolicy.LocalCenterX(oldDock, firstDockSeat,
           dockActor.Width) == 72 &&
       secondDockSeat.X - firstDockSeat.X == shiftedDock.X - oldDock.X &&
       secondDockSeat.Y - firstDockSeat.Y == shiftedDock.Y - oldDock.Y &&
       CapriDockSeatPolicy.Translate(firstDockSeat, oldDock, shiftedDock) ==
           secondDockSeat &&
       CapriDockSeatPolicy.Translate(firstDockSeat, Rectangle.Empty,
           shiftedDock) == firstDockSeat &&
       CapriDockSeatPolicy.RecentlyMoved(1000, 1650) &&
       !CapriDockSeatPolicy.RecentlyMoved(1000, 1651) &&
       !CapriDockSeatPolicy.RecentlyMoved(-1, 1200),
       "moving dock keeps its local seat and suppresses transient overlap");

// V7.9.5: hybrid selection must vary but stay deterministic under a
// controlled random roll. Unsupported dock landing safely floats.
Verify(CapriRecallLandingPolicy.ValidMode("hybrid") &&
    CapriRecallLandingPolicy.Effective("hybrid", true, true, true, .15) ==
        "floating" &&
    CapriRecallLandingPolicy.Effective("hybrid", true, true, true, .85) ==
        "dock" &&
    CapriRecallLandingPolicy.Effective("hybrid", true, false, true, .85) ==
        "floating" &&
    CapriRecallLandingPolicy.Effective("hybrid", false, true, true, .85) ==
        "normal",
    "hybrid landing mixes float and dock while rejecting unavailable supports");
var fallQuick = new CapriGravityMotion();
fallQuick.BeginFall(1000);
int quickFeet = 100;
quickFeet = fallQuick.NextFeet(1100, quickFeet);
quickFeet = fallQuick.NextFeet(1200, quickFeet);
Verify(quickFeet > 125 && fallQuick.Falling &&
    fallQuick.FallStartedAt == 1000,
    "faster gravity retains falling state and a stable dangle animation epoch");
fallQuick.Land();
Verify(!fallQuick.Falling && fallQuick.FallStartedAt == -1,
    "landing clears falling art eligibility");

// V7.9.4: recall landings are explicit, bounded, and anchored to dock.
Verify(CapriRecallLandingPolicy.ValidMode("normal") &&
       CapriRecallLandingPolicy.ValidMode("floating") &&
       CapriRecallLandingPolicy.ValidMode("dock") &&
       !CapriRecallLandingPolicy.ValidMode("random-command") &&
       CapriRecallLandingPolicy.Effective("dock", true, true, true) == "dock" &&
       CapriRecallLandingPolicy.Effective("dock", true, false, true) ==
           "floating" &&
       CapriRecallLandingPolicy.Effective("dock", true, true, false) ==
           "floating" &&
       CapriRecallLandingPolicy.Effective("floating", false, true, true) ==
           "normal",
       "recall landing modes reject unknown choices and downgrade missing support");
bool canRecallSeat = CapriRecallLandingPolicy.TryDockSeat(oldDock,
    dockMonitor, dockActor, 230, out Point recallSeat, out int seatLocal);
Point relocatedRecallSeat = Point.Empty;
bool followsRecall = canRecallSeat &&
    CapriDockSeatPolicy.TryFollow(shiftedDock, dockMonitor, dockActor,
        230, seatLocal, out relocatedRecallSeat);
Verify(followsRecall && seatLocal == oldDock.Width / 2 &&
       relocatedRecallSeat.X - recallSeat.X ==
           shiftedDock.X - oldDock.X &&
       relocatedRecallSeat.Y - recallSeat.Y ==
           shiftedDock.Y - oldDock.Y,
       "direct recall dock perch stays attached after dock drag");
var floatAt = CapriRecallLandingPolicy.FloatingAboveDock(oldDock,
    dockMonitor, dockActor);
Verify(floatAt != Point.Empty &&
       floatAt.X + dockActor.Width / 2 ==
           oldDock.Left + oldDock.Width / 2 &&
       floatAt.Y + dockActor.Height < oldDock.Top,
       "floating recall appears above the dock without falling");

Verify(CapriDropContactPolicy.OnDesktopIcon(
           new Rectangle(40, 30, 70, 90),
           new Rectangle(300, 300, 50, 50), new Point(65, 50)) &&
       CapriDropContactPolicy.OnDesktopIcon(
           new Rectangle(40, 30, 70, 90),
           new Rectangle(50, 70, 60, 70), new Point(200, 200)) &&
       !CapriDropContactPolicy.OnDesktopIcon(
           new Rectangle(40, 30, 70, 90),
           new Rectangle(300, 300, 50, 50), new Point(200, 200)) &&
       !CapriDropContactPolicy.OnDesktopIcon(
           Rectangle.Empty,
           new Rectangle(50, 70, 60, 70), new Point(65, 50)),
       "explicit desktop icon drop works by pointer/body contact, not the transparent canvas");

// Generic Explorer item geometry includes desktop folders as well as
// file/shortcut icons. Fresh release tolerates transparent form feet.
Verify(CapriLandingGeometry.CrossesTop(
        new Rectangle(20, 20, 68, 92),
        new Rectangle(24, 0, 70, 1), 200, 214,
        startingTolerance: 185) &&
       !CapriLandingGeometry.CrossesTop(
        new Rectangle(20, 20, 68, 92),
        new Rectangle(24, 0, 70, 1), 200, 214,
        startingTolerance: 56),
       "desktop folder icon contact accepts high-row drop only at fresh release");

Verify(!CapriSeatStabilityPolicy.AttachedWindowLost(1000, 2500, 4) &&
       !CapriSeatStabilityPolicy.AttachedWindowLost(1000, 1200, 20) &&
       CapriSeatStabilityPolicy.AttachedWindowLost(1000, 2600, 10) &&
       CapriSeatStabilityPolicy.SupportLost(1000, 1850, 3),
       "moving-window perches debounce longer than dock/icon geometry failures");

var glitchPrefs = BehaviorPreferences.Default with {
    CapriIdleGlitchChance = 100, CapriFloatingGlitchChance = 0,
    CapriPerchGlitchChance = 100, CapriPerchBlinkGlitchChance = 0,
    CapriLaydownGlitchChance = 100, CapriLaydownBlinkGlitchChance = 0
};
Verify(CapriMicroGlitchPolicy.SelectClip("idle", false, glitchPrefs,
           .5, .5) == "idle_blink_glitch" &&
       CapriMicroGlitchPolicy.SelectClip("idle", true, glitchPrefs,
           .5, .5) == "" &&
       CapriMicroGlitchPolicy.SelectClip("perch", false, glitchPrefs,
           .5, .5) == "perch_glitch" &&
       CapriMicroGlitchPolicy.SelectClip("laydown", false, glitchPrefs,
           .5, .5) == "laydown_glitch",
       "micro glitch selects the correct native sprite for each pose");
var blinkGlitchPrefs = glitchPrefs with {
    CapriPerchBlinkGlitchChance = 100,
    CapriLaydownBlinkGlitchChance = 100
};
Verify(CapriMicroGlitchPolicy.SelectClip("perch", false,
           blinkGlitchPrefs, .5, .75) == "perch_blink_glitch" &&
       CapriMicroGlitchPolicy.SelectClip("laydown", false,
           blinkGlitchPrefs, .5, .75) == "laydown_blink_glitch" &&
       CapriMicroGlitchPolicy.SelectClip("perch", false,
           blinkGlitchPrefs, .5, .25) == "perch_glitch" &&
       CapriMicroGlitchPolicy.SelectClip("laydown", false,
           blinkGlitchPrefs, .5, .25) == "laydown_glitch" &&
       CapriMicroGlitchPolicy.SelectClip("perch", false,
           blinkGlitchPrefs with { CapriPerchGlitchChance = 0 },
           .5, .25) == "perch_blink_glitch" &&
       CapriMicroGlitchPolicy.SelectClip("laydown", false,
           blinkGlitchPrefs with { CapriLaydownBlinkGlitchChance = 0 },
           .5, .75) == "laydown_glitch" &&
       CapriMicroGlitchPolicy.Fallback("idle_blink_glitch",
           _ => false) == "" &&
       CapriMicroGlitchPolicy.Fallback("perch_blink_glitch",
           name => name == "perch_glitch") == "perch_glitch" &&
       CapriMicroGlitchPolicy.SelectClip("sleep", false,
           glitchPrefs, .1, .1) == "",
       "regular and blink effects use weighted selection without losing native pose");
Verify(CapriPerchFacingPolicy.SourceStandingGlitch(
           "idle_blink_glitch", 1, _ => true) == "idle_blink_glitch_flipped" &&
       CapriPerchFacingPolicy.SourceStandingGlitch(
           "idle_blink_glitch_flipped", -1, _ => true) == "idle_blink_glitch" &&
       CapriPerchFacingPolicy.SourceClip(
           "laydown_glitch_flipped", 1, _ => true) == "laydown_glitch" &&
       CapriPerchFacingPolicy.SourceClip(
           "laydown_blink_glitch", -1, _ => true) == "laydown_blink_glitch_flipped" &&
       CapriPerchFacingPolicy.SourceClip(
           "perch_glitch_flipped", 1, _ => true) == "perch_glitch",
       "native standing, perch, and laydown direction changes preserve sprite families");
Verify(!CapriMicroGlitchPolicy.Valid(-1) &&
       !CapriMicroGlitchPolicy.Valid(101) &&
       CapriMicroGlitchPolicy.Valid(0) &&
       CapriMicroGlitchPolicy.Valid(100),
       "all glitch-specific probabilities remain in 0..100 percent");

Verify(ReminderNoticePolicy.IsQuiet(new(22, 0), new(22, 0), new(7, 0)) &&
       ReminderNoticePolicy.IsQuiet(new(0, 0), new(22, 0), new(7, 0)) &&
       !ReminderNoticePolicy.IsQuiet(new(7, 0), new(22, 0), new(7, 0)),
       "reminder quiet hours wrap midnight and exclude the end");
Verify(!ReminderNoticePolicy.IsQuiet(new(12, 0), new(12, 0), new(12, 0)) &&
       ReminderNoticePolicy.IsQuiet(new(13, 0), new(12, 0), new(14, 0)) &&
       !ReminderNoticePolicy.IsQuiet(new(14, 0), new(12, 0), new(14, 0)),
       "reminder quiet hours support daytime and can be disabled");

var root = Path.Combine(Path.GetTempPath(), "satou-desktop-prefs-smoke-" +
                         Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(root);
try
{
    Verify(!AvatarPreferences.TryLoad(root, out var absent) &&
           absent == AvatarPreferences.Default,
           "missing file returns harmless defaults");

    var chosen = AvatarPreferences.Default with {
        Mode = "full", ChibiHeightPx = 135, FullHeightPx = 725,
        Anchor = "left", X = -1180, Y = 55, AlwaysOnTop = false,
    };
    Verify(AvatarPreferences.TrySave(root, chosen), "save local visual settings");
    Verify(AvatarPreferences.TryLoad(root, out var loaded) &&
           loaded == chosen, "restart restores both mode sizes, placement, topmost");

    var current = File.ReadAllText(AvatarPreferences.FilePath(root));
    Verify(!current.Contains("tool.execute", StringComparison.Ordinal) &&
           !current.Contains("transcript", StringComparison.Ordinal) &&
           !current.Contains("microphone", StringComparison.Ordinal),
           "preference JSON does not contain tool/audio/conversation data");

    Verify(!AvatarPreferences.TrySave(root, chosen with { Mode = "other" }) &&
           AvatarPreferences.TryLoad(root, out var preserved) &&
           preserved == chosen, "invalid setting rejected; prior file unchanged");

    File.WriteAllText(AvatarPreferences.FilePath(root), "{not JSON");
    Verify(!AvatarPreferences.TryLoad(root, out var corrupt) &&
           corrupt == AvatarPreferences.Default,
           "invalid JSON safely returns defaults");

    var duplicate = current.Replace(
        "\"mode\":\"full\"",
        "\"mode\":\"full\",\"mode\":\"chibi\"",
        StringComparison.Ordinal);
    File.WriteAllText(AvatarPreferences.FilePath(root), duplicate);
    Verify(!AvatarPreferences.TryLoad(root, out _),
           "duplicate settings properties rejected");

    File.WriteAllText(AvatarPreferences.FilePath(root),
                      new string(' ', 5000));
    Verify(!AvatarPreferences.TryLoad(root, out _),
           "oversized preferences rejected");

    var screens = new[] {
        new Rectangle(0, 0, 1920, 1080),
        new Rectangle(-1600, 0, 1600, 900),
    };
    var secondary = AvatarPreferences.ClampToScreens(
        new Point(-1450, 100), new Size(160, 200), screens);
    Verify(secondary == new Point(-1450, 100),
           "negative-coordinate secondary monitor retained");

    var gone = AvatarPreferences.ClampToScreens(
        new Point(-9000, 6500), new Size(160, 200), screens);
    Verify(gone.X >= 0 && gone.Y >= 0 &&
           gone.X + 160 <= 1920 && gone.Y + 200 <= 1080,
           "disconnected monitor recovers to primary screen");

    var edge = AvatarPreferences.ClampToScreens(
        new Point(1890, 1060), new Size(210, 280), screens);
    Verify(edge.X == 1710 && edge.Y == 800,
           "window clamped to working area after DPI/size changes");

    // S11-C2: .env editing is strictly allowlisted and must never leak keys.
    var secretEnv = "GEMINI_API_KEY=private_dummy_secret\nSATOU_MODEL_CHAT=qwen3.5:2b\n";
    File.WriteAllText(Path.Combine(root, ".env"), secretEnv);
    var inputs = SafeEnvSettings.Read(root);
    Verify(inputs["SATOU_MODEL_CHAT"] == "qwen3.5:2b",
           "settings UI reads only allowlisted model values");
    Verify(inputs["SATOU_MODEL_CHAT_SATOU"] == "" && inputs["SATOU_MODEL_CHAT_CAPRI"] == "",
           "existing configurations inherit the shared chat model");
    const string cudaKey = SafeEnvSettings.CapriCudaPythonKey;
    var cudaEnv = new Dictionary<string, string> { [cudaKey] = @"C:\Voice #2\Scripts\python.exe" };
    Verify(inputs[cudaKey] == "" && SafeEnvSettings.TrySave(root, cudaEnv, out _) &&
           SafeEnvSettings.Read(root)[cudaKey] == "C:/Voice #2/Scripts/python.exe" &&
           File.ReadAllText(Path.Combine(root, ".env")).Contains(cudaKey + "=\"C:/Voice #2/Scripts/python.exe\""),
           "CUDA preference defaults to CPU and safely round-trips a Windows path");
    foreach (string invalidCuda in new[] { @"Scripts\python.exe", @"\\server\share\python.exe",
                 "C:/${OTHER}/python.exe", "C:/bin/other.exe", "C:/tmp\nSATOU_PROFILE=true/python.exe" })
    {
        cudaEnv[cudaKey] = invalidCuda;
        Verify(!SafeEnvSettings.TrySave(root, cudaEnv, out _), "CUDA preference rejects an invalid Python path");
    }
    cudaEnv[cudaKey] = "";
    Verify(SafeEnvSettings.TrySave(root, cudaEnv, out _) && SafeEnvSettings.Read(root)[cudaKey] == "" &&
           File.ReadAllText(Path.Combine(root, ".env")).Contains("GEMINI_API_KEY=private_dummy_secret"),
           "selecting CPU clears the CUDA path and preserves other settings");
    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_MODEL_CHAT_SATOU"] = "",
        ["SATOU_MODEL_CHAT_CAPRI"] = "gemma3:4b",
    }, out _), "each character can set or inherit its model");
    var presetModels = SafeEnvSettings.Read(root);
    Verify(presetModels["SATOU_MODEL_CHAT"] == "qwen3.5:2b" &&
           presetModels["SATOU_MODEL_CHAT_CAPRI"] == "gemma3:4b",
           "preset model preference preserves the shared model");
    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_MODEL_CHAT_CAPRI"] = "invalid model",
    }, out _), "invalid preset model is rejected");
    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_MODEL_CHAT_CAPRI"] = "",
    }, out _) && SafeEnvSettings.Read(root)["SATOU_MODEL_CHAT_CAPRI"] == "",
           "clearing a preset model restores inheritance");
    Verify(inputs["SATOU_ASSISTANT_ENABLED"] == "true" &&
           inputs["SATOU_COMPANION_ENABLED"] == "true", "runtime modes default to both enabled");
    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_ASSISTANT_ENABLED"] = "false",
        ["SATOU_COMPANION_ENABLED"] = "true",
    }, out _), "runtime modes can be saved independently");
    var modeInputs = SafeEnvSettings.Read(root);
    Verify(modeInputs["SATOU_ASSISTANT_ENABLED"] == "false" &&
           modeInputs["SATOU_COMPANION_ENABLED"] == "true", "saved runtime modes are read back");
    Verify(File.ReadLines(Path.Combine(root, ".env")).Take(2)
           .SequenceEqual(secretEnv.Split('\n', StringSplitOptions.RemoveEmptyEntries)),
           "saving runtime modes preserves unrelated settings");
    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_COMPANION_ENABLED"] = "maybe",
    }, out _), "runtime mode only accepts boolean values");

    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["GEMINI_API_KEY"] = "any",
    }, out _), "secret/key editing denied");

    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_MODEL_CHAT"] = "../bad model;rm",
    }, out _), "unsafe model string rejected");

    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_MODEL_CHAT"] = "qwen3.5:4b",
        ["SATOU_LLM_STREAMING"] = "true",
    }, out _), "allowlisted settings can be saved");
    var afterEnv = File.ReadAllText(Path.Combine(root, ".env"));
    Verify(afterEnv.Contains("GEMINI_API_KEY=private_dummy_secret") &&
           afterEnv.Contains("SATOU_MODEL_CHAT=qwen3.5:4b"),
           "unrelated secret line is preserved, not edited or displayed");

    // C6.7.5: an old .env can contain duplicated allowlisted Voice keys.
    // Saving that field must remove ONLY later occurrences of that key,
    // preserve unrelated/secret lines, and use the chosen valid value.
    var duplicateEnvPath = Path.Combine(root, ".env");
    File.AppendAllText(duplicateEnvPath,
        "SATOU_TTS_CHUNK_CHARS=110\nSATOU_TTS_CHUNK_CHARS=145\n" +
        "CUSTOM_PRIVATE_FLAG=keep_this_value\n");
    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_TTS_CHUNK_CHARS"] = "180",
    }, out _), "duplicated allowlisted Voice key repairs on save");
    var repairedLines = File.ReadAllLines(duplicateEnvPath);
    Verify(repairedLines.Count(line => line.StartsWith(
        "SATOU_TTS_CHUNK_CHARS=", StringComparison.Ordinal)) == 1 &&
        repairedLines.Contains("SATOU_TTS_CHUNK_CHARS=180"),
        "duplicate Voice entries collapse to exactly one selected value");
    Verify(repairedLines.Contains("GEMINI_API_KEY=private_dummy_secret") &&
           repairedLines.Contains("CUSTOM_PRIVATE_FLAG=keep_this_value"),
        "repair leaves secrets and unknown environment keys untouched");
    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_MIC_AUTO_STOP_EXPERIMENTAL"] = "false",
    }, out _), "experimental Mic OFF persists independently of duplicate repair");
    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_TTS_CHUNK_CHARS"] = "invalid",
    }, out _), "duplicate repair does not bypass input validation");

    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_MODEL_EMBED"] = "embeddinggemma",
        ["SATOU_STT_BEAM"] = "4",
        ["SATOU_SUPERTONIC_SPEED"] = "1.15",
        ["SATOU_SUPERTONIC_STEPS"] = "8",
        ["SATOU_OLLAMA_KEEP_ALIVE"] = "30m",
    }, out _), "expanded non-secret model, STT/TTS and runtime settings accepted");

    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_SUPERTONIC_SPEED"] = "NaN",
    }, out _), "unsafe floating point speed rejected");

    // D2C3B: deliberate local Memory Review / Auto mode switching.
    Verify(inputs["SATOU_MEMORY_AUTO_SAVE_ENABLED"] == "false",
           "automatic memory defaults OFF");
    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_MEMORY_SUGGEST_ENABLED"] = "true",
        ["SATOU_MEMORY_CONVERSATIONAL_ENABLED"] = "true",
        ["SATOU_MEMORY_AUTO_SAVE_ENABLED"] = "true",
        ["SATOU_COMPANION_AUTO_CAPTURE"] = "false",
    }, out _), "explicit local auto-memory mode can be saved");
    var autoValues = SafeEnvSettings.Read(root);
    Verify(autoValues["SATOU_MEMORY_AUTO_SAVE_ENABLED"] == "true" &&
           autoValues["SATOU_MEMORY_SUGGEST_ENABLED"] == "true" &&
           autoValues["SATOU_COMPANION_AUTO_CAPTURE"] == "false",
           "auto-mode settings round trip via allowlisted env");
    Verify(File.ReadAllText(Path.Combine(root, ".env")).Contains(
           "GEMINI_API_KEY=private_dummy_secret"),
           "memory mode change never leaks or overwrites Gemini key");
    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_MEMORY_AUTO_SAVE_ENABLED"] = "TRUE;enable cloud",
    }, out _), "tampered memory toggle rejected");

    // S13-D2D1: explicit Topic Awareness config. Never expose or replace .env secrets.
    Verify(inputs["SATOU_TOPIC_TRACKING_ENABLED"] == "false",
           "topic tracking defaults disabled");
    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_TOPIC_TRACKING_ENABLED"] = "true",
        ["SATOU_TOPIC_CATEGORIES"] = "projects,studies,coding",
        ["SATOU_TOPIC_RETENTION_DAYS"] = "3",
    }, out _), "topic categories and retention may be explicitly saved");
    var trackedValues = SafeEnvSettings.Read(root);
    Verify(trackedValues["SATOU_TOPIC_TRACKING_ENABLED"] == "true" &&
           trackedValues["SATOU_TOPIC_CATEGORIES"] == "projects,studies,coding" &&
           trackedValues["SATOU_TOPIC_RETENTION_DAYS"] == "3",
           "topic config round trip");
    Verify(File.ReadAllText(Path.Combine(root, ".env")).Contains(
           "GEMINI_API_KEY=private_dummy_secret"),
           "topic config never changes Gemini API key");
    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_TOPIC_CATEGORIES"] = "projects,projects",
    }, out _), "duplicated topic categories rejected");
    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_TOPIC_CATEGORIES"] = "projects,health",
    }, out _), "sensitive topic category not allowlisted");
    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_TOPIC_RETENTION_DAYS"] = "3650",
    }, out _), "unbounded topic retention rejected");
    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_TOPIC_TRACKING_ENABLED"] = "true;upload",
    }, out _), "unsafe topic toggle rejected");

    // S13-D2D2A: perception consent and expiry are explicit, OFF by default.
    Verify(inputs["SATOU_PERCEPTION_ENABLED"] == "false",
           "Perception Ledger defaults OFF");
    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_PERCEPTION_ENABLED"] = "true",
        ["SATOU_PERCEPTION_RETENTION_DAYS"] = "3",
    }, out _), "Perception Ledger opt-in and short retention saved");
    var perceptions = SafeEnvSettings.Read(root);
    Verify(perceptions["SATOU_PERCEPTION_ENABLED"] == "true" &&
           perceptions["SATOU_PERCEPTION_RETENTION_DAYS"] == "3",
           "Perception Ledger config round trip");
    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_PERCEPTION_ENABLED"] = "true;publish",
    }, out _), "tampered perception toggle rejected");
    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_PERCEPTION_RETENTION_DAYS"] = "365",
    }, out _), "long perception retention rejected");
    Verify(File.ReadAllText(Path.Combine(root, ".env")).Contains(
           "GEMINI_API_KEY=private_dummy_secret"),
           "perception options preserve unrelated credentials");

    // S13-D2D3B: natural initiative OFF until deliberate user selection.
    Verify(inputs["SATOU_INITIATIVE_MODE"] == "off",
           "natural contextual initiative defaults OFF");
    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_INITIATIVE_MODE"] = "gentle",
    }, out _), "gentle initiative can be opted into");
    Verify(SafeEnvSettings.Read(root)["SATOU_INITIATIVE_MODE"] == "gentle",
           "initiative selection persists");
    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_INITIATIVE_MODE"] = "balanced",
    }, out _), "balanced initiative can be opted into");
    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_INITIATIVE_MODE"] = "unlimited",
    }, out _), "unbounded initiative rejected");
    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_INITIATIVE_MODE"] = "balanced;upload",
    }, out _), "malicious initiative value rejected");
    Verify(File.ReadAllText(Path.Combine(root, ".env")).Contains(
           "GEMINI_API_KEY=private_dummy_secret"),
           "initiative settings never modify cloud credentials");




    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_VOICE_TOOL_EXECUTE"] = "true",
    }, out _), "sensitive voice tool permission cannot be enabled from GUI");

    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_OLLAMA_KEEP_ALIVE"] = "1h;del",
    }, out _), "unsafe keep-alive value rejected");

    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_SUPERTONIC_VOICE"] = "F5",
        ["SATOU_SUPERTONIC_LANGUAGE"] = "auto",
        ["SATOU_PIPER_SPEED"] = "1.1",
    }, out _), "custom supported local voice selection accepted");

    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_SUPERTONIC_VOICE"] = "F6",
    }, out _), "unsupported Supertonic voice rejected");

    var choices = ChatChoices.FromAnswer("Ini beberapa saran:\r\n\r\n1. **Baca komik:** Pilih satu bab.\r\n2. Main puzzle sebentar.\r\n\r\nMana yang menarik?");
    Verify(choices.Count == 2 && choices[0].Label == "Baca komik" &&
        choices[0].FollowUp.Contains("Baca komik: Pilih satu bab.", StringComparison.Ordinal) &&
        choices[0].OpenTool == ChatChoices.Tool.None,
        "a proposed numbered choice carries its full context to ordinary chat");
    var toolChoices = ChatChoices.FromAnswer("Ini pilihannya:\n1. **Buat jadwal**: Tentukan waktu.\n2) **Buat catatan:** Simpan idenya.\n3. Lihat jadwal.");
    Verify(toolChoices.Count == 3 && toolChoices[0].OpenTool == ChatChoices.Tool.Calendar &&
        toolChoices[1].OpenTool == ChatChoices.Tool.Notes && toolChoices[2].OpenTool == ChatChoices.Tool.None,
        "only fixed choice labels can open local editors");
    Verify(ChatChoices.FromAnswer("Daftar provinsi:\n1. Aceh\n2. Bali").Count == 0 &&
        ChatChoices.FromAnswer("Saran langkah-langkah:\n1. Buka aplikasi\n2. Tekan Enter").Count == 0 &&
        ChatChoices.FromAnswer("Opsi:\n1. /tool x\n2. Menulis").Count == 0 &&
        ChatChoices.FromAnswer("Opsi:\n1. Memasak\n2. [Baca](https://example.org)").Count == 0 &&
        ChatChoices.FromAnswer("Opsi:\n1. Membaca\n3. Menulis").Count == 0,
        "informational lists, procedures and command-like entries do not offer choices");
    var calendarStart = new DateTime(2027, 3, 16, 15, 30, 0);
    var calendarZone = TimeZoneInfo.CreateCustomTimeZone("Synthetic +07", TimeSpan.FromHours(7), "Synthetic +07", "Synthetic +07");
    var calendarDraft = CalendarDraft.Build("Simulasi; uji, jadwal", calendarStart, 45, calendarZone);
    Verify(calendarDraft.Contains("DTSTART:20270316T083000Z\r\nDTEND:20270316T091500Z\r\n", StringComparison.Ordinal) &&
        calendarDraft.Contains("SUMMARY:Simulasi\\; uji\\, jadwal\r\n", StringComparison.Ordinal),
        "calendar export encodes a local event as an escaped UTC calendar draft");
    var calendarLong = CalendarDraft.Build(new string('é', 80), calendarStart, 45, calendarZone);
    Verify(calendarLong.Contains("\r\n é", StringComparison.Ordinal) && calendarLong.Split("\r\n")
        .All(line => System.Text.Encoding.UTF8.GetByteCount(line) <= 75),
        "calendar export folds UTF-8 without splitting a character");
    var calendarPath = Path.Combine(root, "schedule.ics");
    CalendarDraft.SaveNew(calendarPath, calendarDraft);
    bool refusedOverwrite = false;
    try { CalendarDraft.SaveNew(calendarPath, calendarLong); }
    catch (IOException) { refusedOverwrite = true; }
    Verify(refusedOverwrite && File.ReadAllText(calendarPath) == calendarDraft &&
        !Directory.EnumerateFiles(root, ".satou-*.tmp").Any(),
        "calendar export preserves an existing file and clears temporary files");

    var syntheticToday = new DateOnly(2027, 3, 15);
    var requestedEvent = CalendarRequest.FromText(
        "Bisa buatkan saja jadwal untuk hari Selasa besok 16/03/2027 saya latihan piano jam 8 pagi", syntheticToday);
    Verify(requestedEvent == new CalendarRequest("Latihan piano", new DateOnly(2027, 3, 16), new TimeOnly(8, 0)),
        "typed scheduling request preserves explicit date, time and activity for the draft");
    Verify(CalendarRequest.FromText("Buat acara kontrol rutin lusa pukul 4.30 sore", syntheticToday) ==
        new CalendarRequest("Kontrol rutin", syntheticToday.AddDays(2), new TimeOnly(16, 30)) &&
        CalendarRequest.FromText("Buat jadwal", syntheticToday)?.IsShortcut == true,
        "calendar drafts support relative dates, afternoon times and the short command");
    var missingTime = CalendarRequest.FromText("Tolong buat jadwal rapat 31/02/2027 pukul 25:70", syntheticToday);
    var multi = CalendarRequest.FromText("Buat jadwal rapat besok jam 8 atau jam 9", syntheticToday);
    Verify(missingTime is { Day: null, Time: null, IsShortcut: false } &&
        multi is { Day: null, Time: null, IsShortcut: false } &&
        CalendarRequest.FromText("Buat jadwal rapat besok jam 9 WIB", syntheticToday)?.Time == null,
        "invalid, ambiguous and explicit time-zone fields need user confirmation");
    Verify(CalendarRequest.FromText("Jangan buat jadwal rapat besok jam 8", syntheticToday) == null &&
        CalendarRequest.FromText("Apa maksud ‘buat jadwal’ besok jam 8?", syntheticToday) == null &&
        CalendarRequest.FromText("Buat jadwal belajar sebulan", syntheticToday) == null,
        "mentions, negation and general timetable requests stay in chat");

    Verify(ChatPreferences.Load(root) == ChatPreferences.Default, "default chat preferences");
    var chat = ChatPreferences.Default with { RevealMode = "sync", SizeMode = "adaptive",
        Width = 620, Height = 380, RevealSpeed = 25, AutoOpenVoice = false };
    chat = chat with { AdaptiveMinHeight = 310 };
    chat = chat with { HoverHideSeconds = 3, ChatHideSeconds = 40,
        ComposerHideSeconds = 28, AnswerHideSeconds = 15,
        BubbleMinWidth = 190, BubbleMaxWidth = 320,
        BubbleMinHeight = 68, BubbleMaxHeight = 170,
        BubbleFontTenths = 105, BubbleOpacityPercent = 78,
        BubbleGap = 16, BubblePreferredSide = "below" };
    ChatPreferences.Save(root, chat);
    Verify(ChatPreferences.Default.AnswerHideSeconds == 6 &&
           ChatPreferences.Default.AnswerHideRevision == 1,
           "new Capri bubble timeout defaults to 6 seconds with versioned preference");
    Verify(ChatPreferences.Load(root) == chat,
        "chat, hover, composer and answer timeout settings persist across restart");
    Verify(ChatPreferences.Load(root).BubbleMaxWidth == 320 &&
           ChatPreferences.Load(root).BubbleFontTenths == 105 &&
           ChatPreferences.Load(root).BubbleOpacityPercent == 78 &&
           ChatPreferences.Load(root).BubblePreferredSide == "below",
           "C5.1 Capri bubble appearance persists across app restarts");
    ChatPreferences.Save(root, chat with { BubbleMinWidth = 220,
        BubbleMaxWidth = 200 });
    Verify(ChatPreferences.Load(root) == chat,
        "invalid bubble width combination cannot overwrite saved settings");
    ChatPreferences.Save(root, chat with { BubbleFontTenths = 125 });
    Verify(ChatPreferences.Load(root) == chat,
        "out-of-range bubble font size cannot be saved");
    ChatPreferences.Save(root, chat with { BubbleOpacityPercent = 0 });
    Verify(ChatPreferences.Load(root) == chat,
        "transparent invisible bubble cannot be saved");
    ChatPreferences.Save(root, chat with { BubblePreferredSide = "diagonal" });
    Verify(ChatPreferences.Load(root) == chat,
        "unknown bubble placement value cannot be saved");
    ChatPreferences.Save(root, chat with { ComposerHideSeconds = -1 });
    Verify(ChatPreferences.Load(root) == chat,
        "invalid negative quick composer timeout preserves saved settings");
    ChatPreferences.Save(root, chat with { AdaptiveMinHeight = 50 });
    Verify(ChatPreferences.Load(root) == chat, "invalid adaptive minimum rejected");
    ChatPreferences.Save(root, chat with { Width = -20 });
    Verify(ChatPreferences.Load(root) == chat, "invalid chat settings preserve previous values");
    var chatFile = Path.Combine(root, "workspace", "avatar", "chat-preferences.json");
    var chatJson = File.ReadAllText(chatFile);
    Verify(!chatJson.Contains("transcript", StringComparison.OrdinalIgnoreCase) &&
           !chatJson.Contains("permission", StringComparison.OrdinalIgnoreCase),
           "chat preferences contain visual settings only");
    // Legacy C4 settings saved 20s as an unconfigured default. Migrate it
    // to 6s once, but never rewrite a genuinely custom duration or 0.
    ChatPreferences.Save(root, chat with {
        AnswerHideSeconds = 20, AnswerHideRevision = 0
    });
    var migratedBubble = ChatPreferences.Load(root);
    Verify(migratedBubble.AnswerHideSeconds == 6 &&
           migratedBubble.AnswerHideRevision == 1 &&
           migratedBubble.ComposerHideSeconds == chat.ComposerHideSeconds &&
           migratedBubble.RevealMode == chat.RevealMode,
           "old 20-second default migrates without losing other chat preferences");
    ChatPreferences.Save(root, chat with {
        AnswerHideSeconds = 11, AnswerHideRevision = 0
    });
    Verify(ChatPreferences.Load(root).AnswerHideSeconds == 11,
        "custom older bubble timeout is preserved by migration");
    ChatPreferences.Save(root, chat with {
        AnswerHideSeconds = 0, AnswerHideRevision = 0
    });
    Verify(ChatPreferences.Load(root).AnswerHideSeconds == 0,
        "explicit no-timeout setting is preserved by migration");
    File.WriteAllText(chatFile, "{bad");
    Verify(ChatPreferences.Load(root) == ChatPreferences.Default, "invalid chat file recovers to defaults");

    var behavior = ChatPreferences.Default with { VoiceOpenMode = "answer", ReopenMode = "blank" };
    ChatPreferences.Save(root, behavior);
    Verify(ChatPreferences.Load(root) == behavior, "voice open and reopen preferences persist");
    ChatPreferences.Save(root, behavior with { VoiceOpenMode = "invalid" });
    Verify(ChatPreferences.Load(root) == behavior, "invalid voice open mode rejected");
    ChatPreferences.Save(root, behavior with { ReopenMode = "invalid" });
    Verify(ChatPreferences.Load(root) == behavior, "invalid reopen mode rejected");
    // Old preferences lack both fields; the previous checkbox remains effective.
    File.WriteAllText(chatFile, "{\"RevealMode\":\"sync\",\"SizeMode\":\"adaptive\",\"Width\":450,\"Height\":420,\"RevealSpeed\":18,\"AutoOpenVoice\":false,\"AdaptiveMinHeight\":210}");
    var legacy = ChatPreferences.Load(root);
    Verify(legacy.EffectiveVoiceOpenMode == "manual" && legacy.ReopenMode == "keep" &&
           legacy.RevealMode == "sync" &&
           legacy.BubbleMinWidth == 168 && legacy.BubbleMaxWidth == 250 &&
           legacy.BubbleOpacityPercent == 100 && legacy.BubbleGap == 6 &&
           legacy.BubblePreferredSide == "above",
           "legacy chat preferences load Capri bubble defaults without losing saved settings");
    File.WriteAllText(chatFile, File.ReadAllText(chatFile).Replace("\"AutoOpenVoice\":false", "\"AutoOpenVoice\":true"));
    Verify(ChatPreferences.Load(root).EffectiveVoiceOpenMode == "recording", "legacy enabled voice auto-open retained");
    ChatPreferences.Save(root, behavior with { VoiceOpenMode = "recording", ReopenMode = "clear" });
    Verify(ChatPreferences.Load(root).ReopenMode == "clear", "clear-display mode persists");

    Verify(AnimationPolicy.Interval("balanced", "speaking", 12, true) == 83, "balanced uses sprite cadence");
    Verify(AnimationPolicy.Interval("balanced", "idle", 30, true) >= 165, "balanced idle capped");
    Verify(AnimationPolicy.Interval("eco", "idle", 30, true) == 1000, "eco idle one update per second");
    Verify(AnimationPolicy.Interval("eco", "speaking", 30, true) == 166, "eco speech redraw capped");
    Verify(AnimationPolicy.Interval("eco", "speaking", 2, true) == 500, "eco respects slower sprites");
    Verify(AnimationPolicy.Interval("static", "speaking", 30, true) == 0, "static stops animation timer");
    Verify(AnimationPolicy.Interval("balanced", "speaking", 30, false) == 0, "hidden avatar stops animation");
    Verify(AnimationPolicy.Interval("invalid", "idle", 0, true) == 1000, "invalid mode and fps safe fallback");
    var animated = AvatarPreferences.Default with { MotionMode = "eco" };
    Verify(AvatarPreferences.TrySave(root, animated) &&
        AvatarPreferences.TryLoad(root, out var loadedMotion) && loadedMotion == animated,
        "animation mode persists");
    Verify(!AvatarPreferences.TrySave(root, animated with { MotionMode = "bad" }), "invalid motion preference rejected");
    var legacyVisual = File.ReadAllText(AvatarPreferences.FilePath(root)).Replace(",\"motion_mode\":\"eco\"", "");
    Verify(AvatarPreferences.Parse(legacyVisual).MotionMode == "balanced", "legacy visual preferences retained");
    var duplicateMotion = legacyVisual[..^1] + ",\"motion_mode\":\"eco\",\"motion_mode\":\"static\"}";
    bool rejectedMotion = false;
    try { AvatarPreferences.Parse(duplicateMotion); } catch (InvalidDataException) { rejectedMotion = true; }
    Verify(rejectedMotion, "duplicate motion preference rejected");

    var packed = AvatarPreferences.Default with { PackId = "capri-desktop" };
    Verify(AvatarPreferences.TrySave(root, packed) &&
        AvatarPreferences.TryLoad(root, out var loadedPack) && loadedPack == packed,
        "character selection persists");
    Verify(!AvatarPreferences.TrySave(root, packed with { PackId = "../outside" }), "unsafe character ID rejected");
    Verify(!AvatarPreferences.TrySave(root, packed with { PackId = "CON/other" }), "invalid character ID rejected");
    var beforePacks = File.ReadAllText(AvatarPreferences.FilePath(root)).Replace(",\"pack_id\":\"capri-desktop\"", "");
    Verify(AvatarPreferences.Parse(beforePacks).PackId == "default", "legacy avatar preferences choose original model");
    bool duplicatePack = false;
    try { AvatarPreferences.Parse(beforePacks[..^1] + ",\"pack_id\":\"default\",\"pack_id\":\"capri-desktop\"}"); }
    catch (InvalidDataException) { duplicatePack = true; }
    Verify(duplicatePack, "duplicate character selection rejected");

    Verify(DockPreferences.Load(root) == DockPreferences.Default, "dock defaults");
    var dock = DockPreferences.Default with { Theme = "violet", ShowName = false, TopMost = false, StartVisible = false, X = -480, Y = 60, Collapsed = true };
    Verify(DockPreferences.Save(root, dock) && DockPreferences.Load(root) == dock, "dock settings and negative coordinates persist");
    Verify(!DockPreferences.Save(root, dock with { Theme = "invalid" }), "invalid dock theme rejected");
    Verify(!DockPreferences.Save(root, dock with { SummonMode = "invalid" }), "invalid summon mode rejected");
    Verify(!DockPreferences.Save(root, dock with { Y = null }), "partial dock position rejected");
    Verify(DockPreferences.Load(root) == dock, "invalid dock updates preserve saved settings");
    Verify(DockPreferences.Home(new Rectangle(1500, 1010, 250, 42), new Size(150, 300), new Rectangle(0, 0, 1920, 1080)) == new Point(1550, 704), "avatar returns above dock");
    Verify(DockPreferences.Home(new Rectangle(-1920, 0, 80, 42), new Size(300, 400), new Rectangle(-1920, 0, 1920, 1080)) == new Point(-1920, 0), "recall clamped on secondary monitor");
    File.WriteAllText(DockPreferences.PathFor(root), "{bad");
    Verify(DockPreferences.Load(root) == DockPreferences.Default, "corrupt dock preferences recover");

    var cyber = DockPreferences.Default with { Theme = "capricorn", Orientation = "vertical",
        ScalePercent = 140, ShowStatus = false, OpacityPercent = 85, Glow = "high", LockPosition = true };
    Verify(DockPreferences.Save(root, cyber) && DockPreferences.Load(root) == cyber, "cyber dock settings persist");
    Verify(!DockPreferences.Save(root, cyber with { ScalePercent = 69 }), "too-small dock rejected");
    Verify(!DockPreferences.Save(root, cyber with { ScalePercent = 181 }), "oversized dock rejected");
    Verify(!DockPreferences.Save(root, cyber with { Orientation = "diagonal" }), "invalid dock orientation rejected");
    Verify(!DockPreferences.Save(root, cyber with { OpacityPercent = 0 }), "invisible dock rejected");
    Verify(!DockPreferences.Save(root, cyber with { Glow = "invalid" }), "invalid highlight rejected");
    Verify(DockPreferences.Load(root) == cyber, "invalid cyber dock settings retain previous value");
    Verify(DockPreferences.Default.Pixels(32,96) == 32 && cyber.Pixels(32,96) == 45, "user scale applies to controls");
    Verify(cyber.Pixels(32,144) == 67, "user scale combines with monitor DPI");
    Verify(DockPreferences.Save(root, cyber with { Theme = "cyberchip" }), "cyberchip palette accepted");
    File.WriteAllText(DockPreferences.PathFor(root), "{\"Theme\":\"violet\",\"ShowName\":false,\"TopMost\":false,\"StartVisible\":true,\"SummonMode\":\"toggle\",\"Collapsed\":true,\"X\":100,\"Y\":200}");
    var legacyDock = DockPreferences.Load(root);
    Verify(legacyDock.Theme == "violet" && !legacyDock.ShowName && !legacyDock.TopMost &&
        legacyDock.Orientation == "horizontal" && legacyDock.ScalePercent == 100 &&
        legacyDock.OpacityPercent == 100 && legacyDock.ShowStatus &&
        legacyDock.X == 100 && legacyDock.Collapsed, "legacy dock settings migrate");
    File.WriteAllText(DockPreferences.PathFor(root), "{\"ScalePercent\":100,\"ScalePercent\":140}");
    Verify(DockPreferences.Load(root) == DockPreferences.Default, "duplicate dock fields rejected");

    // S11-D2A0.3: compact and orthogonal layout geometry.
    var compactPref = DockPreferences.Default with { Theme = "capricorn", Compact = true };
    Verify(DockPreferences.Save(root, compactPref) && DockPreferences.Load(root) == compactPref,
        "compact preference persists and remains independent of collapsed");
    var oldSettings = DockPreferences.Load(root);
    Verify(!oldSettings.Collapsed && oldSettings.Compact,
        "compact doesn't force collapsed mode");
    var normalGeom = DockLayout.Calculate(compactPref with { Compact = false }, 96, new Size(1920,1080));
    var compactGeom = DockLayout.Calculate(compactPref, 96, new Size(1920,1080));
    var collapsedGeom = DockLayout.Calculate(compactPref with { Collapsed = true },96,new Size(1920,1080));
    Verify(normalGeom.Name.Width > 100 && compactGeom.Name.IsEmpty &&
        compactGeom.Size.Width < normalGeom.Size.Width, "compact hides label and narrows horizontal panel");
    Verify(collapsedGeom.Menu.IsEmpty && collapsedGeom.Summon.IsEmpty &&
        !collapsedGeom.Collapse.IsEmpty, "collapsed keeps only grip and expand action");
    Verify(!compactGeom.Menu.IsEmpty && !compactGeom.Summon.IsEmpty,
        "compact retains all interactive actions");
    var verticalFull = DockLayout.Calculate(compactPref with { Compact = false, Orientation = "vertical" },
        96,new Size(1920,1080));
    var verticalCompact = DockLayout.Calculate(compactPref with { Orientation = "vertical" },
        96,new Size(1920,1080));
    Verify(verticalFull.Name.Height > verticalFull.Name.Width &&
        verticalFull.Size.Width < normalGeom.Size.Width &&
        verticalFull.Size.Width <= 100, "vertical name is tall and dock stays narrow");
    Verify(verticalCompact.Name.IsEmpty && verticalCompact.Size.Width < verticalFull.Size.Width,
        "vertical compact has a narrow independent column");
    bool allRegionsSafe = true, controlsNeverOverlap = true;
    foreach (var compact in new[] { false,true })
    foreach (var collapsed in new[] { false,true })
    foreach (var orientation in new[] { "horizontal","vertical" })
    foreach (var zoom in new[] { 70,100,140,180 })
    foreach (var dpi in new[] { 96,144,192 })
    {
        var preference = compactPref with { Compact=compact, Collapsed=collapsed,
            Orientation=orientation, ScalePercent=zoom };
        var g = DockLayout.Calculate(preference,dpi,new Size(960,720));
        var bounds = new Rectangle(Point.Empty,g.Size);
        var controls = new System.Collections.Generic.List<Rectangle>(g.VisibleControls());
        if (g.Size.Width > 936 || g.Size.Height > 696) allRegionsSafe=false;
        for (int i=0;i<controls.Count;i++)
        {
            if (!bounds.Contains(controls[i])) allRegionsSafe=false;
            for (int j=i+1;j<controls.Count;j++)
                if (controls[i].IntersectsWith(controls[j])) controlsNeverOverlap=false;
        }
    }
    Verify(allRegionsSafe, "all layout controls remain inside dock and small-screen working area");
    Verify(controlsNeverOverlap, "no overlap across orientation, compact, collapsed, scale and DPI");
    bool modularSafe=true;
    foreach(var orientation2 in new[]{"horizontal","vertical"})
    foreach(var compact2 in new[]{false,true})
    foreach(var collapsed2 in new[]{false,true})
    foreach(var dpi2 in new[]{96,144,192})
    {
        var g=DockLayout.Calculate(compactPref with{Orientation=orientation2,Compact=compact2,Collapsed=collapsed2,ScalePercent=180},dpi2,new Size(960,720),true);
        var rect=new Rectangle(Point.Empty,g.Size);
        var items=g.VisibleControls().ToArray();
        if(!items.All(rect.Contains)||items.Where((r,i)=>items.Skip(i+1).Any(r.IntersectsWith)).Any()||
            collapsed2!=g.Chat.IsEmpty||!g.Mic.IsEmpty||collapsed2!=g.Tools.IsEmpty||!g.Music.IsEmpty)
            modularSafe=false;
    }
    Verify(modularSafe,"modular controls remain bounded, non-overlapping and collapse correctly");
    var dockInlinePref=compactPref with {Orientation="horizontal",Compact=false,Collapsed=false,ShowName=true};
    var dockInlineClosed=DockLayout.Calculate(dockInlinePref,96,new Size(1920,1080),true);
    var dockInlineOpen=DockLayout.Calculate(dockInlinePref,96,new Size(1920,1080),true,true);
    Verify(!dockInlineClosed.Name.IsEmpty&&dockInlineOpen.Name.IsEmpty&&
        dockInlineOpen.Size==dockInlineClosed.Size&&dockInlineOpen.Grip==dockInlineClosed.Grip&&
        dockInlineOpen.Status==dockInlineClosed.Status&&dockInlineOpen.Collapse==dockInlineClosed.Collapse&&
        dockInlineOpen.Input.Left==dockInlineClosed.Name.Left&&
        dockInlineOpen.Input.Right==dockInlineClosed.Menu.Right&&
        dockInlineOpen.Input.Height==dockInlineClosed.Name.Height&&
        dockInlineOpen.Chat.IsEmpty&&dockInlineOpen.Tools.IsEmpty&&dockInlineOpen.Menu.IsEmpty&&
        dockInlineOpen.Summon.IsEmpty,
        "inline editor exactly replaces normal menu span without changing shell or cancel");
    bool inlineSafe=true;
    foreach(var orientation in new[]{"horizontal","vertical"})
    foreach(var compact in new[]{false,true})
    foreach(var collapsed in new[]{false,true})
    foreach(var dpi in new[]{96,144,192})
    {
        var q=DockLayout.Calculate(dockInlinePref with{Orientation=orientation,Compact=compact,Collapsed=collapsed,ScalePercent=180},dpi,new Size(480,320),true,true);
        var bounds=new Rectangle(Point.Empty,q.Size);
        var all=q.VisibleControls().ToArray();
        bool editing=orientation=="horizontal"&&!collapsed;
        if(!all.All(bounds.Contains)||all.Where((r,i)=>all.Skip(i+1).Any(r.IntersectsWith)).Any()||
            editing==q.Input.IsEmpty|| (editing&& (!q.Name.IsEmpty||!q.Chat.IsEmpty||!q.Menu.IsEmpty||q.Collapse.IsEmpty)))
            inlineSafe=false;
    }
    Verify(inlineSafe,"inline dock controls fit compact, collapsed, vertical and DPI layouts");
    bool sameInlineShell04d=true;
    foreach(var theme04d in new[]{"capricorn","cyberchip","dark","light"})
    foreach(var compact04d in new[]{false,true})
    foreach(var status04d in new[]{false,true})
    foreach(var dpi04d in new[]{96,144,192})
    foreach(var scale04d in new[]{70,100,180})
    foreach(var area04d in new[]{new Size(1920,1080),new Size(480,320)})
    {
        var pref04d=dockInlinePref with{Theme=theme04d,Compact=compact04d,
            ShowStatus=status04d,ScalePercent=scale04d};
        var closed04d=DockLayout.Calculate(pref04d,dpi04d,area04d,true,false);
        var open04d=DockLayout.Calculate(pref04d,dpi04d,area04d,true,true);
        if(closed04d.Size!=open04d.Size||closed04d.Grip!=open04d.Grip||
            closed04d.Status!=open04d.Status||closed04d.Collapse!=open04d.Collapse||
            closed04d.FontScale!=open04d.FontScale||open04d.Input.IsEmpty||
            Math.Abs(open04d.Input.Right-closed04d.Menu.Right)>1||
            open04d.Input.Left!=closed04d.Name.Left)sameInlineShell04d=false;
    }
    Verify(sameInlineShell04d,"inline shell invariant across themes, status, compact, scale, DPI and monitor size");
    var musicSeat05=new Rectangle(700,600,380,132);
    var chatSeat05=new Rectangle(400,310,420,250);
    var seatMonitor05=new Rectangle(0,0,1920,1080);
    var actor05=new Size(300,420);
    bool seatOk05=CapriLandingGeometry.TrySeat(musicSeat05,seatMonitor05,actor05,200,850,out Point seat05);
    Verify(seatOk05,"music overlay supports native perch geometry");
    int local05=CapriDockSeatPolicy.LocalCenterX(musicSeat05,seat05,actor05.Width);
    var movedMusic05=new Rectangle(800,640,380,132);
    Verify(seatOk05&&CapriDockSeatPolicy.TryFollow(movedMusic05,seatMonitor05,actor05,200,local05,out Point followed05)&&
        followed05.X-seat05.X==100&&followed05.Y-seat05.Y==40,"overlay perch follows moved surface local anchor");
    Verify(CapriLandingGeometry.CrossesTop(chatSeat05,new Rectangle(500,0,80,1),300,320),
        "falling avatar can cross chat overlay top");
    Verify(!CapriLandingGeometry.CrossesTop(chatSeat05,new Rectangle(10,0,80,1),300,320),
        "chat overlay requires horizontal contact");
    Verify(CapriMusicEnjoymentPolicy.Mode(true,true,false,true,"perch",false,true)=="perch","music perch maintains seat");
    Verify(CapriMusicEnjoymentPolicy.Mode(true,true,false,false,"idle",true,true)=="float","music float");
    Verify(CapriMusicEnjoymentPolicy.Mode(true,false,false,true,"perch",false,true)=="","pause clears enjoyment");
    Verify(CapriMusicEnjoymentPolicy.Mode(false,true,false,true,"perch",false,true)=="","disabled enjoyment");
    Verify(CapriMusicEnjoymentPolicy.Mode(true,true,true,true,"perch",false,true)=="","activity overrides enjoyment");
    Verify(CapriMusicEnjoymentPolicy.Mode(true,true,false,true,"laydown",false,true)=="","laydown unchanged");
    Verify(CapriMusicEnjoymentPolicy.Mode(true,true,false,true,"perch",false,false)=="","missing perch sprite falls back");
    Verify(CapriMusicEnjoymentPolicy.Mode(true,true,false,false,"idle",false,true)=="","no forced floating");
    Verify(CapriMusicEnjoymentPolicy.FloatAccent(0,200)==PointF.Empty,"float accent enters smoothly");
    var accent08=CapriMusicEnjoymentPolicy.FloatAccent(900,200);
    Verify(Math.Abs(accent08.X)<=3.5f&&Math.Abs(accent08.Y)<=2.6f,"bounded local float movement");
    Verify(CapriMusicEnjoymentPolicy.NotePhase(0,0)==0f&&CapriMusicEnjoymentPolicy.NotePhase(0,1)==.25f,"staggered notes");
    Verify(CapriMusicEnjoymentPolicy.NotePhase(2400,0)==0f,"note phase loops");
    Verify(CapriMediaPolicy.Kind("308046B0AF4A39CB")=="Firefox","Firefox hashed default AUMID");
    Verify(CapriMediaPolicy.Kind("0123456789ABCDEF")=="Browser media","unknown Firefox-style hash");
    Verify(CapriMediaPolicy.Kind("Firefox-1234")=="Firefox","Firefox installation suffix");
    Verify(CapriMediaPolicy.Kind("Chrome.abc")=="Chrome","Chromium session identity");
    Verify(CapriMediaPolicy.Kind("SpotifyAB.SpotifyMusic_abc!Spotify")=="Spotify","packaged Spotify");
    Verify(CapriMediaPolicy.Kind("Microsoft.ZuneMusic_abc!App")=="Media Player","Windows Media Player");
    Verify(CapriMediaPolicy.Kind("unknown.application")=="Windows media","generic system media");
    Verify(!CapriMediaPolicy.Permits("",DockPreferences.Default),"empty source rejected");
    Verify(!CapriMediaPolicy.Permits("308046B0AF4A39CB",DockPreferences.Default with {MusicBrowser=false}),"browser privacy toggle");
    Verify(!CapriMediaPolicy.Permits("unknown.application",DockPreferences.Default with {MusicOther=false}),"other media toggle");
    Verify(!CapriMediaPolicy.Permits("spotify.exe",DockPreferences.Default with {MusicSpotify=false}),"Spotify toggle");
    Verify(!CapriMediaPolicy.Permits("vlc.exe",DockPreferences.Default with {MusicEnabled=false}),"master media toggle");
    Verify(CapriMediaPolicy.SeekTicks(100,1000,.5)==550,"seek midpoint");
    Verify(CapriMediaPolicy.SeekTicks(100,1000,2)==1000,"seek clamps end");
    Verify(CapriMediaPolicy.SeekTicks(100,1000,-1)==100,"seek clamps start");
    Verify(CapriMediaPolicy.SeekTicks(100,100,double.NaN)==-1,"invalid timeline rejected");
    var screen06=new Rectangle(0,0,1920,1080);
    var work06=new Rectangle(0,0,1920,1040);
    var root06=new Rectangle(1400,986,360,54);
    var musicSize06=new Size(360,168);
    var chatSize06=new Size(350,260);
    var music06=CapriChatPlacement.AttachedLocation(root06,musicSize06,CapriChatPlacement.DockSide.Above,0);
    var chat06=CapriChatPlacement.AttachedLocation(new Rectangle(music06,musicSize06),chatSize06,CapriChatPlacement.DockSide.Above,5);
    var shiftedRoot06=new Rectangle(root06.X-85,root06.Y+40,root06.Width,root06.Height);
    var shiftedMusic06=CapriChatPlacement.AttachedLocation(shiftedRoot06,musicSize06,CapriChatPlacement.DockSide.Above,0);
    var shiftedChat06=CapriChatPlacement.AttachedLocation(new Rectangle(shiftedMusic06,musicSize06),chatSize06,CapriChatPlacement.DockSide.Above,5);
    Verify(shiftedMusic06.X-music06.X==-85&&shiftedMusic06.Y-music06.Y==40&&
        shiftedChat06.X-chat06.X==-85&&shiftedChat06.Y-chat06.Y==40,"attached stack translates through taskbar without side changes");
    Verify(shiftedChat06.Y+chatSize06.Height==shiftedMusic06.Y&&shiftedMusic06.Y+musicSize06.Height==shiftedRoot06.Top,"attached stack remains edge flush");
    Verify(CapriChatPlacement.SnapTaskbar(new Point(1400,991),root06.Size,screen06,work06,12)==root06.Location,"near taskbar snaps on drop");
    Verify(CapriChatPlacement.SnapTaskbar(shiftedRoot06.Location,root06.Size,screen06,work06,12)==shiftedRoot06.Location,"drag across taskbar not clamped to work area");
    Verify(CapriChatPlacement.AttachmentOffset(root06,new Rectangle(music06,musicSize06),CapriChatPlacement.DockSide.Above)==0,
        "attachment keeps explicit local offset");
    var snapWork04c=new Rectangle(0,0,1920,1040);
    var snapDock04c=new Rectangle(1400,970,400,56);
    var snapChat04c=new Rectangle(1370,650,420,310);
    Verify(CapriChatPlacement.DetectDockSnap(snapDock04c,snapChat04c,snapWork04c,24)==CapriChatPlacement.DockSide.Above,
        "chat drag near dock snaps above");
    var snapPos04c=CapriChatPlacement.DockSnapLocation(snapDock04c,snapChat04c.Size,snapWork04c,CapriChatPlacement.DockSide.Above);
    Verify(snapPos04c is Point s04c&&new Rectangle(s04c,snapChat04c.Size).Bottom==snapDock04c.Top&&
        snapWork04c.Contains(new Rectangle(s04c,snapChat04c.Size)),"snap touches dock without overlap");
    Verify(CapriChatPlacement.DetectDockSnap(snapDock04c,new Rectangle(100,100,420,310),snapWork04c,24)==null,
        "far chat stays detached");
    var snapNeg04c=new Rectangle(-1280,0,1280,720);
    var snapDockNeg04c=new Rectangle(-550,400,350,50);
    var snapNegPos04c=CapriChatPlacement.DockSnapLocation(snapDockNeg04c,new Size(400,250),snapNeg04c,CapriChatPlacement.DockSide.Left);
    Verify(snapNegPos04c is Point n04c&&snapNeg04c.Contains(new Rectangle(n04c,new Size(400,250)))&&n04c.X+400==snapDockNeg04c.Left,
        "snap follows negative-coordinate monitor");
    Verify(CapriChatPlacement.DockSnapLocation(snapDock04c,snapChat04c.Size,snapWork04c,CapriChatPlacement.DockSide.Below)==null,
        "snap rejects edge without room");
    Verify(CapriChatPlacement.DetectDockSnap(snapDock04c,new Rectangle(100,650,420,310),snapWork04c,24)==null,
        "near edge without perpendicular overlap never snaps");
    var anchor=new Rectangle(1200,980,450,56);
    var modularMusicWorkArea=new Rectangle(0,0,1920,1040);
    var above=CapriDockPanelPlacement.Above(anchor,new Size(450,132),modularMusicWorkArea);
    Verify(above.Bottom==anchor.Top-6&&modularMusicWorkArea.Contains(above),"music panel anchors above without changing dock");
    Verify(CapriDockPanelPlacement.Above(new Rectangle(0,10,450,56),new Size(450,132),modularMusicWorkArea).IsEmpty,
        "music panel avoids overflow near top edge");
    var negativeWork=new Rectangle(-1280,0,1280,720);
    var negativeAnchor=new Rectangle(-180,650,160,52);
    Verify(negativeWork.Contains(CapriDockPanelPlacement.Above(negativeAnchor,new Size(450,132),negativeWork)),
        "upper panel clamps to negative-coordinate monitor");
    var presetDock = new Rectangle(600,970,390,56);
    var seatedCapri = new Rectangle(735,820,132,150);
    var presetBounds = CapriCommandPresetPlacement.Above(
        presetDock,new Size(presetDock.Width,280),modularMusicWorkArea);
    Verify(!presetBounds.IsEmpty && modularMusicWorkArea.Contains(presetBounds) &&
        presetBounds.Bottom <= presetDock.Top-6 &&
        presetBounds.Left + presetBounds.Width/2 == presetDock.Left + presetDock.Width/2 &&
        presetBounds.IntersectsWith(seatedCapri),
        "12-slot command presets stay centered and dock-aligned even when covering seated Capri");
    var compactPreset = CapriCommandPresetPlacement.Above(
        new Rectangle(600,160,390,56),new Size(390,280),modularMusicWorkArea);
    Verify(!compactPreset.IsEmpty && compactPreset.Height==154 &&
        compactPreset.Top==0 && compactPreset.Bottom==154,
        "expanded command presets compact and scroll instead of exceeding top work area");
    Verify(CapriCommandPresetPlacement.Above(
        new Rectangle(600,50,390,56),new Size(390,280),modularMusicWorkArea).IsEmpty,
        "command preset placement rejects physically insufficient space above dock");
    var negativePresetWork = new Rectangle(-1280,0,1280,720);
    var negativePresetDock = new Rectangle(-600,650,390,56);
    var negativePreset = CapriCommandPresetPlacement.Above(
        negativePresetDock,new Size(negativePresetDock.Width,270),negativePresetWork);
    Verify(!negativePreset.IsEmpty && negativePresetWork.Contains(negativePreset) &&
        negativePreset.Left + negativePreset.Width/2 ==
            negativePresetDock.Left + negativePresetDock.Width/2 &&
        negativePreset.Bottom <= negativePresetDock.Top-6,
        "command preset panel remains centered on a negative-coordinate monitor");
    Verify(CapriCommandPresetPreferences.Default.Valid &&
        CapriCommandPresetIconCatalog.BuiltIn.Length>=20,
        "command presets start with twelve valid slots and a built-in icon catalog");
    string presetAssetId = new string('a',32);
    Verify(CapriCommandPresetIconCatalog.ValidAssetPath(
        "capri-command-preset-icons/"+presetAssetId+".png") &&
        !CapriCommandPresetIconCatalog.ValidAssetPath("../outside.png") &&
        !CapriCommandPresetIconCatalog.ValidAssetPath("capri-command-preset-icons/../../outside.png"),
        "custom preset icon paths reject traversal and accept only generated PNG assets");


    var extreme = DockLayout.Calculate(compactPref with { Orientation = "vertical",ScalePercent=180 },
        192,new Size(480,320));
    Verify(extreme.Size.Height <= 296 && extreme.Size.Width <= 456,
        "large vertical layout fits limited monitor working area");
    File.WriteAllText(DockPreferences.PathFor(root),
        "{\"Theme\":\"capricorn\",\"Compact\":true,\"Compact\":false}");
    Verify(DockPreferences.Load(root) == DockPreferences.Default,
        "duplicate compact field rejected");

    // S11-D2A0.4: independent theme palettes and rotated nameplate layout.
    var capriStyle = DockVisualStyle.ForTheme("capricorn");
    var cyberStyle = DockVisualStyle.ForTheme("cyberchip");
    Verify(capriStyle.Angular && cyberStyle.Angular &&
        capriStyle.RailPrimary != cyberStyle.RailPrimary &&
        capriStyle.RailSecondary != cyberStyle.RailSecondary,
        "Capricorn and Cyberchip use independent primary/secondary rail palettes");
    Verify(capriStyle.Trace != cyberStyle.Trace &&
        capriStyle.NamePlate != cyberStyle.NamePlate &&
        capriStyle.ButtonBorder != cyberStyle.ButtonBorder &&
        capriStyle.ContactMetal != cyberStyle.ContactMetal,
        "Cyberchip traces, nameplate, button accents and contacts never borrow Capricorn colors");
    Verify(cyberStyle.RailPrimary.G > cyberStyle.RailPrimary.R &&
        cyberStyle.RailSecondary.B > cyberStyle.RailSecondary.R,
        "Cyberchip stays teal/cyan across both rails");
    var vertSlim = DockLayout.Calculate(compactPref with {
        Compact = false, Orientation = "vertical"
    },96,new Size(1920,1080));
    Verify(vertSlim.Name.Height >= 110 && vertSlim.Name.Width <= 45 &&
        vertSlim.Size.Width <= 100 && vertSlim.Size.Height > vertSlim.Size.Width,
        "vertical normal uses a rotated nameplate footprint");
    Verify(vertSlim.Grip.Top < vertSlim.Status.Top &&
        vertSlim.Status.Top < vertSlim.Name.Top &&
        vertSlim.Name.Top < vertSlim.Menu.Top &&
        vertSlim.Menu.Top < vertSlim.Summon.Top &&
        vertSlim.Summon.Top < vertSlim.Collapse.Top,
        "vertical keeps horizontal control order");
    var directionPref = DockPreferences.Default with {
        Orientation = "vertical", Theme = "cyberchip", VerticalTextDirection = "top-to-bottom"
    };
    Verify(DockPreferences.Save(root,directionPref) &&
        DockPreferences.Load(root) == directionPref,
        "vertical text direction persists in local visual settings");
    Verify(!DockPreferences.Save(root,directionPref with {VerticalTextDirection = "sideways"}),
        "invalid text direction rejected");
    Verify(DockPreferences.Load(root) == directionPref,
        "invalid text direction does not replace saved preferences");
    File.WriteAllText(DockPreferences.PathFor(root),
        "{\"Theme\":\"cyberchip\",\"Orientation\":\"vertical\"}");
    Verify(DockPreferences.Load(root).VerticalTextDirection == "bottom-to-top",
        "legacy dock settings default to bottom-to-top");
    File.WriteAllText(DockPreferences.PathFor(root),
        "{\"VerticalTextDirection\":\"top-to-bottom\",\"VerticalTextDirection\":\"bottom-to-top\"}");
    Verify(DockPreferences.Load(root) == DockPreferences.Default,
        "duplicate direction properties rejected");

    // S11-D2A0.5: name presentation and safe, adaptive avatar spawn.
    var displayDefault = DockPreferences.Default;
    Verify(displayDefault.NameMode == "first-word" &&
        displayDefault.DisplayName("Capri Desktop") == "Capri" &&
        displayDefault.DisplayName("Satou") == "Satou",
        "dock defaults to first word of active visual model name");
    Verify((displayDefault with { NameMode = "full" }).DisplayName("Capri Desktop") ==
        "Capri Desktop", "full name display remains an option");
    var renamed = displayDefault with { NameMode = "custom", CustomName = "Neo Capri",
        SpawnSide = "left", Orientation = "vertical",
        VerticalTextDirection = "stacked" };
    Verify(renamed.Valid && renamed.DisplayName("Capri Desktop") == "Neo Capri" &&
        DockPreferences.Save(root, renamed) && DockPreferences.Load(root) == renamed,
        "renamed dock label, stacked text and spawn side persist");
    Verify((renamed with { CustomName = "" }).DisplayName("Capri Desktop") == "Capri",
        "empty custom label safely falls back to first word");
    Verify(!DockPreferences.Save(root, renamed with { CustomName = "../outside" }) &&
        !DockPreferences.Save(root, renamed with { CustomName = new string('a',33) }) &&
        !DockPreferences.Save(root, renamed with { CustomName = "line\nfeed" }),
        "invalid, overlong or multiline custom labels rejected");
    Verify(!DockPreferences.Save(root, renamed with { NameMode = "unknown" }) &&
        !DockPreferences.Save(root, renamed with { SpawnSide = "diagonal" }),
        "unknown name and spawn modes rejected without overwriting settings");
    Verify(DockPreferences.Load(root) == renamed, "invalid dock naming preferences do not overwrite valid ones");
    var stacked = DockNameText.StackedGlyphs("Capri", 9);
    Verify(stacked.Length == 5 && stacked[0] == "C" && stacked[1] == "a" &&
        stacked[2] == "p" && stacked[3] == "r" && stacked[4] == "i",
        "stacked label displays Capri as close-spaced individual letters");
    Verify(DockNameText.StackedGlyphs("e\u0301lan", 9).Length == 4,
        "vertical letter mode preserves combining marks");
    Verify(DockNameText.StackedGlyphs("VeryLongCustomName", 9).Length == 9 &&
        DockNameText.StackedGlyphs("VeryLongCustomName", 9)[8] == "…",
        "long stacked name truncates safely with ellipsis");
    var scene = new Rectangle(0,0,1000,700);
    var actor = new Size(100,180);
    var dockCenter = new Rectangle(350,480,240,48);
    var topSpawn = DockSpawn.Resolve(dockCenter, actor, scene, "auto", "horizontal");
    Verify(topSpawn.Side == "top" && topSpawn.Position.Y == 294 &&
        scene.Contains(new Rectangle(topSpawn.Position,actor)),
        "horizontal auto-spawn chooses above dock");
    var leftSpawn = DockSpawn.Resolve(new Rectangle(620,260,70,200), actor, scene,
        "auto", "vertical");
    Verify(leftSpawn.Side == "left" && leftSpawn.Position.X == 514,
        "vertical auto-spawn chooses left side");
    var bottomSpawn = DockSpawn.Resolve(new Rectangle(350,20,240,48),actor,scene,
        "auto","horizontal");
    Verify(bottomSpawn.Side == "bottom" && bottomSpawn.Position.Y == 74,
        "auto-spawn falls back below when insufficient space above");
    var rightSpawn = DockSpawn.Resolve(new Rectangle(10,260,70,200),actor,scene,
        "left","vertical");
    Verify(rightSpawn.Side == "right" && rightSpawn.Position.X == 86,
        "requested left spawn falls back right near left screen edge");
    var explicitRight = DockSpawn.Resolve(new Rectangle(920,240,70,200),actor,scene,
        "right","horizontal");
    Verify(explicitRight.Side == "left",
        "requested right spawn falls back left near right screen edge");
    var manualBottom = DockSpawn.Resolve(dockCenter,actor,scene,"bottom","horizontal");
    Verify(manualBottom.Side == "top", "requested bottom spawn falls back above when blocked");
    var altArea = new Rectangle(-1920,0,1920,1080);
    var secondarySpawn = DockSpawn.Resolve(new Rectangle(-1860,900,150,50),
        new Size(280,300),altArea,"auto","horizontal");
    Verify(altArea.Contains(new Rectangle(secondarySpawn.Position,new Size(280,300))),
        "spawn stays on negative-coordinate secondary monitor");
    bool allSpawnSidesSafe = true;
    foreach (var orientationMode in new[] { "horizontal", "vertical" })
    foreach (var side in new[] { "auto", "top", "bottom", "left", "right" })
    foreach (var near in new[] {
        new Rectangle(10,10,130,50),new Rectangle(850,10,130,50),
        new Rectangle(10,600,130,50),new Rectangle(850,600,130,50),
        new Rectangle(425,300,130,50)
    })
    {
        var candidate = DockSpawn.Resolve(near,actor,scene,side,orientationMode);
        if (!scene.Contains(new Rectangle(candidate.Position,actor)))
            allSpawnSidesSafe = false;
    }
    Verify(allSpawnSidesSafe, "all spawn sides remain within viewport near four corners");
    File.WriteAllText(DockPreferences.PathFor(root),
        "{\"NameMode\":\"full\",\"NameMode\":\"custom\"}");
    Verify(DockPreferences.Load(root) == DockPreferences.Default,
        "duplicate dock rename fields rejected");

    // S11-D2A1: display-only behavior rules, precedence and cooldown.
    var defaultBehavior = BehaviorPreferences.Load(root);
    Verify(defaultBehavior == BehaviorPreferences.Default,
        "missing behavior preferences use safe visual defaults");
    var customizedBehavior = defaultBehavior with {
        EnableReactions = true, EnableClickReactions = false, EnableBlink = false
    };
    Verify(BehaviorPreferences.Save(root, customizedBehavior) &&
        BehaviorPreferences.Load(root) == customizedBehavior,
        "behavior toggles persist without changing voice or tools");
    var behaviorJson = File.ReadAllText(BehaviorPreferences.PathFor(root));
    Verify(!behaviorJson.Contains("token", StringComparison.OrdinalIgnoreCase) &&
        !behaviorJson.Contains("conversation", StringComparison.OrdinalIgnoreCase) &&
        !behaviorJson.Contains("permission", StringComparison.OrdinalIgnoreCase),
        "behavior settings contain visual booleans only");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"EnableBlink\":false,\"EnableBlink\":true}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "duplicate behavior preferences fail closed");
    File.WriteAllText(BehaviorPreferences.PathFor(root), "{\"EnableReactions\":\"true\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "behavior settings reject non-boolean values");
    File.WriteAllText(BehaviorPreferences.PathFor(root), "{\"ToolPermission\":true}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "behavior settings reject permission-like unknown fields");
    File.WriteAllText(BehaviorPreferences.PathFor(root), "{not-json");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "corrupt behavior settings recover");
    var hybridRecallPrefs = BehaviorPreferences.Default with {
        CapriRecallLandingMode = "hybrid"
    };
    Verify(hybridRecallPrefs.Valid &&
        BehaviorPreferences.Save(root, hybridRecallPrefs) &&
        BehaviorPreferences.Load(root) == hybridRecallPrefs,
        "hybrid recall mode survives restart and JSON validation");
    var dockRecallPrefs = BehaviorPreferences.Default with {
        CapriRecallLandingMode = "dock",
        TransitCapriStyle = "capri-ribbons",
        TransitRibbonThickness = 9
    };
    Verify(dockRecallPrefs.Valid &&
        BehaviorPreferences.Save(root, dockRecallPrefs) &&
        BehaviorPreferences.Load(root) == dockRecallPrefs,
        "recall dock landing persists independently of ribbon settings");
    Verify(!(dockRecallPrefs with {
        CapriRecallLandingMode = "invalid"
    }).Valid && !BehaviorPreferences.Save(root,
        dockRecallPrefs with { CapriRecallLandingMode = "invalid" }),
        "invalid landing mode cannot overwrite saved preferences");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"CapriRecallLandingMode\":\"floating\"}");
    Verify(BehaviorPreferences.Load(root).CapriRecallLandingMode ==
        "floating", "floating landing loads from a valid saved preference");
    // V7.9.7: native surface clips track source/arrival and handedness.
    bool NativeArt(string key) => key is
        "perch_leave" or "perch_leave_flipped" or
        "perch_arrive" or "perch_arrive_flipped" or
        "perch_glitch" or "perch_glitch_flipped" or
        "laydown_leave" or "laydown_leave_flipped" or
        "laydown_glitch" or "laydown_glitch_flipped";
    Verify(CapriSurfaceTeleportPolicy.Leave("perch", NativeArt) ==
            "perch_leave" &&
        CapriSurfaceTeleportPolicy.Leave("laydown", NativeArt) ==
            "laydown_leave" &&
        CapriSurfaceTeleportPolicy.Leave("idle", NativeArt) == "" &&
        CapriSurfaceTeleportPolicy.Arrive("perch", NativeArt) ==
            "perch_arrive" &&
        CapriSurfaceTeleportPolicy.Arrive("laydown", NativeArt) ==
            "laydown_glitch",
        "native surface transit uses perch leave/arrive and laydown leave/glitch");
    Verify(CapriSurfaceTeleportPolicy.RenderClip("perch_leave",
            -1, NativeArt) == "perch_leave_flipped" &&
        CapriSurfaceTeleportPolicy.RenderClip("perch_arrive",
            -1, NativeArt) == "perch_arrive_flipped" &&
        CapriSurfaceTeleportPolicy.RenderClip("laydown_leave",
            -1, NativeArt) == "laydown_leave_flipped" &&
        CapriSurfaceTeleportPolicy.RenderClip("laydown_glitch",
            -1, NativeArt) == "laydown_glitch_flipped" &&
        CapriSurfaceTeleportPolicy.RenderClip("perch_arrive",
            1, NativeArt) == "perch_arrive",
        "left-facing source and destination native strips use flipped art");
    Verify(CapriSurfaceTeleportPolicy.Frame("perch_leave", 1f) == 11 &&
        CapriSurfaceTeleportPolicy.Frame("perch_arrive", 1f) == 13 &&
        CapriSurfaceTeleportPolicy.Frame("laydown_leave", 1f) == 11 &&
        CapriSurfaceTeleportPolicy.Frame("laydown_glitch", 1f) == 9 &&
        CapriSurfaceTeleportPolicy.Phase(.135f, false) >= .49f &&
        CapriSurfaceTeleportPolicy.Phase(.89f, true) >= .49f,
        "artist strip frame boundaries remain valid at accelerated teleport speed");
    Verify(CapriSurfaceTeleportPolicy.Leave("perch",
            key => key == "perch_glitch") == "perch_glitch" &&
        CapriSurfaceTeleportPolicy.Arrive("perch",
            key => key == "perch_glitch") == "perch_glitch" &&
        CapriSurfaceTeleportPolicy.Leave("laydown", _ => false) == "" &&
        CapriSurfaceTeleportPolicy.Arrive("laydown", _ => false) == "",
        "missing optional native strips fall back to glitch or ordinary FX");

    // V7.9.6: random scene teleports remain opt-in and use validated
    // geometry/landing routes rather than external automation.
    var randomPrefs = BehaviorPreferences.Default with {
        SceneRandomEvents = true, SceneRandomTeleport = true,
        SceneWindowPerch = true, SceneTeleportToWindows = true,
        SceneTeleportToTaskbar = true, SceneTeleportAllMonitors = true,
        SceneLandingFloating = 90
    };
    Verify(randomPrefs.Valid &&
        BehaviorPreferences.Save(root, randomPrefs) &&
        BehaviorPreferences.Load(root) == randomPrefs,
        "random teleport destination/monitor settings persist through restart");
    Verify(!BehaviorPreferences.Default.SceneRandomEvents &&
        !BehaviorPreferences.Default.SceneRandomTeleport &&
        (BehaviorPreferences.Default with {
            SceneLandingFloating = 101
        }).Valid == false,
        "ambient defaults stay off and invalid floating weights are refused");
    Verify(CapriRandomTeleportPolicy.MonitorIndex(3, 1, false, 200) == 1 &&
        CapriRandomTeleportPolicy.MonitorIndex(3, 1, true, 5) == 2 &&
        CapriRandomTeleportPolicy.MonitorIndex(0, 0, true, 2) == -1,
        "teleport monitor selection obeys local vs multi-display scope");
    var floatOnly = randomPrefs with {
        SceneLandingIdle = 0, SceneLandingFloating = 100,
        SceneLandingPerch = 0, SceneLandingLaydown = 0,
        SceneLandingSleep = 0, SceneLandingDance = 0,
        SceneLandingGlitch = 0
    };
    Verify(CapriRandomTeleportPolicy.Landing(floatOnly,
        true, true, .55) == "floating" &&
        CapriRandomTeleportPolicy.Landing(floatOnly,
        false, false, .05) == "floating",
        "floating-only landing produces a gravity-locked event");
    var perchOnly = floatOnly with {
        SceneLandingFloating = 0, SceneLandingPerch = 100
    };
    Verify(CapriRandomTeleportPolicy.Landing(perchOnly,
        true, false, .5) == "perch" &&
        CapriRandomTeleportPolicy.Landing(perchOnly with {
            SceneWindowPerch = false, SceneTeleportToTaskbar = false
        }, true, true, .5) == "idle",
        "perch requires native art and an enabled window or taskbar surface");
    Verify(CapriRandomTeleportPolicy.TryFloatPosition(
        new Rectangle(1920, 0, 1280, 900), new Size(140, 200),
        100, 320, out Point floatDest) &&
        floatDest.X >= 1920 && floatDest.X + 140 <= 3200 &&
        floatDest.Y >= 0 && floatDest.Y + 200 <= 900,
        "floating teleport destination stays within secondary monitor bounds");
    var defaultShadow = BehaviorPreferences.Default;
    // No voicePhase is accepted by the motion policy: speaking/processing
    // cannot suspend physics bobbing, while real movement/teleport still can.
    Verify(CapriIdleMotionPolicy.ShouldBobAndSway(
               true, true, false, false, false, false, false, false) &&
           !CapriIdleMotionPolicy.ShouldBobAndSway(
               false, true, false, false, false, false, false, false) &&
           !CapriIdleMotionPolicy.ShouldBobAndSway(
               true, false, false, false, false, false, false, false) &&
           !CapriIdleMotionPolicy.ShouldBobAndSway(
               true, true, true, false, false, false, false, false) &&
           !CapriIdleMotionPolicy.ShouldBobAndSway(
               true, true, false, true, false, false, false, false) &&
           !CapriIdleMotionPolicy.ShouldBobAndSway(
               true, true, false, false, true, false, false, false) &&
           !CapriIdleMotionPolicy.ShouldBobAndSway(
               true, true, false, false, false, true, false, false) &&
           !CapriIdleMotionPolicy.ShouldBobAndSway(
               true, true, false, false, false, false, true, false) &&
           !CapriIdleMotionPolicy.ShouldBobAndSway(
               true, true, false, false, false, false, false, true),
           "floating idle bob/sway depends on physics, never voice processing or speaking");

    // A cosmetic idle_blink_glitch replaces only the front artwork.
    // Shadow eligibility has no glitch timer/clip dependency.
    Verify(CapriShadowStyle.ShowModernIdle(true, true, false, false,
               true, false, false) &&
           !CapriShadowStyle.ShowModernIdle(true, false, false, false,
               true, false, false) &&
           !CapriShadowStyle.ShowModernIdle(true, true, true, false,
               true, false, false) &&
           !CapriShadowStyle.ShowModernIdle(true, true, false, true,
               true, false, false) &&
           !CapriShadowStyle.ShowModernIdle(true, true, false, false,
               false, false, false) &&
           !CapriShadowStyle.ShowModernIdle(true, true, false, false,
               true, true, false) &&
           !CapriShadowStyle.ShowModernIdle(true, true, false, false,
               true, false, true),
           "floating idle shadow persists through all voice phases but not falling, drag or teleport");
    Verify(CapriShadowStyle.Valid(defaultShadow.CapriShadowColor,
        defaultShadow.CapriShadowOpacity, defaultShadow.CapriShadowLayers) &&
        defaultShadow.CapriShadowOpacity == 8 &&
        defaultShadow.CapriShadowLayers == 2,
        "shadow defaults are subtle, always available and bounded");
    // These new settings must survive restart without affecting the
    // existing window-edge mode or older saved JSON defaults.
    var surfaceFacePrefs = BehaviorPreferences.Default with {
        CapriPerchTaskbarFacingMode = 1,
        CapriPerchDockFacingMode = 2
    };
    Verify(BehaviorPreferences.Default.CapriPerchTaskbarFacingMode == 0 &&
           BehaviorPreferences.Default.CapriPerchDockFacingMode == 0 &&
           surfaceFacePrefs.Valid &&
           BehaviorPreferences.Save(root, surfaceFacePrefs) &&
           BehaviorPreferences.Load(root) == surfaceFacePrefs &&
           !BehaviorPreferences.Save(root,
               surfaceFacePrefs with { CapriPerchTaskbarFacingMode = -1 }) &&
           !BehaviorPreferences.Save(root,
               surfaceFacePrefs with { CapriPerchDockFacingMode = 3 }) &&
           BehaviorPreferences.Load(root) == surfaceFacePrefs,
           "taskbar/dock direction persists and rejects out-of-range values");
    var customShadow = BehaviorPreferences.Default with {
        CapriShadowColor = "#BC47A5", CapriShadowOpacity = 65,
        CapriShadowLayers = 3, CapriShadowOffsetX = -42,
        CapriShadowOffsetY = 34
    };
    Verify(BehaviorPreferences.Save(root, customShadow) &&
        BehaviorPreferences.Load(root) == customShadow &&
        CapriShadowStyle.ToHex(CapriShadowStyle.ParseColor("#bc47a5")) == "#BC47A5",
        "custom shadow color opacity and count survive restart");
    Verify(!CapriShadowStyle.ValidColor("red") &&
        !CapriShadowStyle.Valid("#00FF88", 30, 2, 120, 0) &&
        !CapriShadowStyle.Valid("#00FF88", 30, 2, 0, -101) &&
        !CapriShadowStyle.ValidColor("#GG1122") &&
        !CapriShadowStyle.ValidColor("#00FFAA\n") &&
        !CapriShadowStyle.Valid("#FFFFFF", 101, 2) &&
        !CapriShadowStyle.Valid("#FFFFFF", 10, 7),
        "shadow settings reject unsupported colors and out-of-range values");
    Verify(!BehaviorPreferences.Save(root,
            customShadow with { CapriShadowColor = "#BadInput" }) &&
        !BehaviorPreferences.Save(root,
            customShadow with { CapriShadowOpacity = -1 }) &&
        !BehaviorPreferences.Save(root,
            customShadow with { CapriShadowLayers = 6 }) &&
        BehaviorPreferences.Load(root) == customShadow,
        "invalid shadow edits cannot overwrite saved preferences");
    Verify(CapriShadowStyle.LayerOpacity(8, 0) < .10f &&
        CapriShadowStyle.LayerOpacity(8, 1) <
            CapriShadowStyle.LayerOpacity(8, 0) &&
        CapriShadowStyle.LayerOpacity(0, 0) == 0 &&
        CapriShadowStyle.LayerOpacity(100, 0) > .9f,
        "custom opacity supports full visual range and tapered layers");
    var offsetA = CapriShadowStyle.TrailOffset(1500, 0, -48, 37);
    var offsetB = CapriShadowStyle.TrailOffset(1500, 0, 48, -37);
    Verify(offsetB.X - offsetA.X == 96 &&
        offsetB.Y - offsetA.Y == -74 &&
        CapriShadowStyle.Valid("#FF00AA", 80, 4, -100, 100),
        "floating shadow X/Y offsets are adjustable and within bounds");

    var shadowOne = new CapriShadowLayerSettings("#FF0088", 67, -36, 21);
    var shadowTwo = new CapriShadowLayerSettings("#00FFAA", 12, 48, -29);
    var layeredPrefs = CapriShadowStyle.UpdateLayer(
        CapriShadowStyle.UpdateLayer(BehaviorPreferences.Default, 0, shadowOne),
        1, shadowTwo) with { CapriShadowLayers = 2 };
    Verify(layeredPrefs.Valid && CapriShadowStyle.ValidProfiles(
        layeredPrefs.CapriShadowProfiles) &&
        CapriShadowStyle.EffectiveLayers(layeredPrefs)[0] == shadowOne &&
        CapriShadowStyle.EffectiveLayers(layeredPrefs)[1] == shadowTwo &&
        CapriShadowStyle.ExactLayerOffset(shadowOne, 1200, false, 0).X == -36 &&
        CapriShadowStyle.ExactLayerOffset(shadowTwo, 1200, false, 1).X == 48,
        "each shadow keeps its independent screen-space X/Y, color and alpha");
    Verify(BehaviorPreferences.Save(root, layeredPrefs) &&
        CapriShadowStyle.EffectiveLayers(BehaviorPreferences.Load(root))[0] == shadowOne &&
        CapriShadowStyle.EffectiveLayers(BehaviorPreferences.Load(root))[1] == shadowTwo,
        "per-layer styles persist independently across restart");
    var badLayer = CapriShadowStyle.UpdateLayer(layeredPrefs, 2,
        new CapriShadowLayerSettings("#FFFFFF", 11, -8, 6));
    var invalidLayer = badLayer with {
        CapriShadowProfiles = new[] {
            shadowOne, shadowTwo,
            new CapriShadowLayerSettings("#invalid", 12, 0, 0),
            CapriShadowStyle.EffectiveLayers(badLayer)[3]
        }
    };
    Verify(!invalidLayer.Valid &&
        !BehaviorPreferences.Save(root, invalidLayer),
        "bad per-layer colors cannot overwrite saved settings");
    Verify(CapriShadowStyle.EffectiveLayers(customShadow)[0].Opacity == 65 &&
        CapriShadowStyle.EffectiveLayers(customShadow)[1].Color == "#BC47A5",
        "old V5 global shadow settings remain accessible during V6 migration");

    var companionV7 = BehaviorPreferences.Default with {
        CapriPerchWindowEdgeMode = 2, CapriPerchFacingMode = 1,
        CapriPerchFolderX = -32, CapriPerchFolderY = 17,
        CapriMicroGlitchEnabled = true, CapriMicroGlitchSeconds = 17,
        CapriMicroGlitchChance = 65
    };
    Verify(companionV7.Valid && BehaviorPreferences.Save(root, companionV7) &&
        BehaviorPreferences.Load(root) == companionV7,
        "V7 edge, direction, folder offsets and cosmetic glitch preferences persist");
    Verify(!BehaviorPreferences.Save(root,
            companionV7 with { CapriPerchWindowEdgeMode = 3 }) &&
        !BehaviorPreferences.Save(root,
            companionV7 with { CapriPerchFacingMode = 4 }) &&
        !BehaviorPreferences.Save(root,
            companionV7 with { CapriPerchFolderY = 450 }) &&
        !BehaviorPreferences.Save(root,
            companionV7 with { CapriMicroGlitchSeconds = 1 }) &&
        !BehaviorPreferences.Save(root,
            companionV7 with { CapriMicroGlitchChance = 101 }) &&
        BehaviorPreferences.Load(root) == companionV7,
        "V7 folder/edge/facing/glitch preferences enforce safe bounds");
    Verify(CompanionScenePolicy.NextGlitchDelayMs(17, 0.45) > 0 &&
        !CompanionScenePolicy.Chance(0, .1) &&
        CompanionScenePolicy.Chance(100, .9),
        "isolated cosmetic glitch honors bounded random cadence and chance");
    // A V6 preference file lacks V7 fields. Its other custom settings must
    // survive migration instead of resetting the whole preference record.
    var legacyV6Json = System.Text.Json.Nodes.JsonNode.Parse(
        File.ReadAllText(BehaviorPreferences.PathFor(root)))!.AsObject();
    legacyV6Json.Remove("CapriMicroGlitchEnabled");
    legacyV6Json.Remove("CapriMicroGlitchSeconds");
    legacyV6Json.Remove("CapriMicroGlitchChance");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        legacyV6Json.ToJsonString());
    var migratedV7 = BehaviorPreferences.Load(root);
    Verify(migratedV7.CapriPerchFolderX == -32 &&
        migratedV7.CapriPerchWindowEdgeMode == 2 &&
        migratedV7.CapriMicroGlitchEnabled &&
        migratedV7.CapriMicroGlitchSeconds == 24 &&
        migratedV7.CapriMicroGlitchChance == 45,
        "V6 settings upgrade preserves seat calibration and defaults new cosmetic glitch");

    var v71Prefs = companionV7 with {
        CapriIdleGlitchChance = 71, CapriFloatingGlitchChance = 25,
        CapriPerchGlitchChance = 53, CapriPerchBlinkGlitchChance = 33,
        CapriLaydownGlitchChance = 64, CapriLaydownBlinkGlitchChance = 19
    };
    Verify(BehaviorPreferences.Save(root, v71Prefs) &&
        BehaviorPreferences.Load(root) == v71Prefs,
        "six per-effect probabilities persist without changing existing V7 pose settings");
    Verify(!BehaviorPreferences.Save(root,
            v71Prefs with { CapriIdleGlitchChance = 101 }) &&
        !BehaviorPreferences.Save(root,
            v71Prefs with { CapriPerchBlinkGlitchChance = -1 }) &&
        !BehaviorPreferences.Save(root,
            v71Prefs with { CapriLaydownGlitchChance = 125 }),
        "each new glitch probability rejects invalid values");
    var legacyV7Json = System.Text.Json.Nodes.JsonNode.Parse(
        File.ReadAllText(BehaviorPreferences.PathFor(root)))!.AsObject();
    foreach (string key in new[] {
        "CapriIdleGlitchChance", "CapriFloatingGlitchChance",
        "CapriPerchGlitchChance", "CapriPerchBlinkGlitchChance",
        "CapriLaydownGlitchChance", "CapriLaydownBlinkGlitchChance"
    }) legacyV7Json.Remove(key);
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        legacyV7Json.ToJsonString());
    var upgradedV71 = BehaviorPreferences.Load(root);
    Verify(upgradedV71.CapriPerchFolderX == -32 &&
        upgradedV71.CapriPerchFacingMode == 1 &&
        upgradedV71.CapriMicroGlitchSeconds == 17 &&
        upgradedV71.CapriIdleGlitchChance ==
            BehaviorPreferences.Default.CapriIdleGlitchChance &&
        upgradedV71.CapriPerchBlinkGlitchChance ==
            BehaviorPreferences.Default.CapriPerchBlinkGlitchChance,
        "V7 JSON upgrades to V7.1 without losing existing folder or facing settings");

    var visuals = new CompanionBehavior();
    Verify(CompanionBehavior.ValidExpression("happy") &&
        CompanionBehavior.ValidExpression("thinking") &&
        !CompanionBehavior.ValidExpression("tool.execute") &&
        !CompanionBehavior.ValidPhase("camera.read"),
        "visual states are an explicit closed vocabulary");
    var neutral = visuals.Snapshot(1000,defaultBehavior,"balanced");
    Verify(neutral.Expression == "neutral" && neutral.Pose == "standing" &&
        neutral.Gesture == "none" && neutral.Source == "idle",
        "default companion behavior remains neutral and passive");
    Verify(visuals.Snapshot(4700,defaultBehavior,"balanced").Blink &&
        !visuals.Snapshot(4700,defaultBehavior,"static").Blink &&
        !visuals.Snapshot(4700,customizedBehavior,"balanced").Blink,
        "idle micro-blink respects static mode and preferences");
    Verify(visuals.UpdateVoicePhase("recording",10000) &&
        visuals.Snapshot(10000,defaultBehavior,"balanced").Expression == "attentive" &&
        !visuals.Snapshot(10000,defaultBehavior,"balanced").Blink,
        "voice recording takes priority over idle visuals");
    Verify(!visuals.TryReact("avatar.summoned",10000,defaultBehavior) &&
        !visuals.UpdateVoicePhase("recording",10001) &&
        !visuals.UpdateVoicePhase("tool.execute",10001),
        "busy voice blocks reaction events and invalid phases");
    Verify(visuals.UpdateVoicePhase("processing",10002) &&
        visuals.Snapshot(10002,defaultBehavior,"balanced").Expression == "thinking" &&
        visuals.UpdateVoicePhase("confirming",10003) &&
        visuals.Snapshot(10003,defaultBehavior,"balanced").Expression == "confused",
        "processing and confirmation have deterministic expressions");
    Verify(visuals.UpdateVoicePhase("speaking",10004) &&
        visuals.Snapshot(10004,defaultBehavior,"balanced").Priority == 100 &&
        visuals.UpdateVoicePhase("idle",10005),
        "speech state has maximum visual priority and returns to idle");
    Verify(!visuals.TryReact("camera.read",12000,defaultBehavior) &&
        !visuals.TryReact("tool.execute",12000,defaultBehavior),
        "unsupported events cannot trigger any behavior");
    Verify(visuals.TryReact("avatar.clicked",15000,defaultBehavior) &&
        visuals.Snapshot(15010,defaultBehavior,"balanced").Expression == "surprised" &&
        !visuals.TryReact("avatar.clicked",15100,defaultBehavior),
        "direct avatar reaction has bounded cooldown");
    Verify(!visuals.TryReact("chat.opened",15200,defaultBehavior) &&
        !visuals.Expire(15500) && visuals.Expire(15900) &&
        visuals.Snapshot(16000,defaultBehavior,"balanced").Expression == "neutral",
        "lower-priority reactions cannot overwrite and one-shot expires");
    Verify(!visuals.TryReact("avatar.clicked",16100,customizedBehavior) &&
        visuals.TryReact("chat.opened",17000,defaultBehavior) &&
        visuals.TryReact("avatar.summoned",17001,defaultBehavior) &&
        visuals.Snapshot(17002,defaultBehavior,"balanced").Expression == "happy" &&
        visuals.Snapshot(17002,defaultBehavior,"balanced").Gesture == "wave",
        "higher-priority summon supersedes chat, disabled click stays disabled");
    Verify(visuals.UpdateVoicePhase("recording",17003) &&
        visuals.Snapshot(17003,defaultBehavior,"balanced").Source == "voice" &&
        visuals.UpdateVoicePhase("idle",17004) &&
        visuals.Snapshot(17005,defaultBehavior,"balanced").Expression == "neutral",
        "new voice turn cancels stale reaction without replay after idle");
    var offBehavior = defaultBehavior with { EnableReactions = false };
    Verify(!visuals.TryReact("avatar.summoned",18000,offBehavior) &&
        visuals.Snapshot(18000,offBehavior,"balanced").Expression == "neutral",
        "reactions can be disabled locally without disabling voice");
    Verify(visuals.TryReact("model.switched",19000,defaultBehavior) &&
        visuals.Snapshot(19000,defaultBehavior,"balanced").Expression == "happy" &&
        visuals.Expire(20200) &&
        !visuals.Expire(20201),
        "visual model switch triggers a one-shot reaction without repeat expiry");

    var playful = new CompanionBehavior();
    const string playfulEvent = CompanionBehavior.CapriPlayfulEvent;
    Verify(!playful.TryReact(playfulEvent, 1000, offBehavior) &&
        playful.TryReact(playfulEvent, 1000, defaultBehavior) &&
        playful.Snapshot(1200, defaultBehavior, "balanced").Expression == "happy" &&
        playful.IsCapriPlayfulActive(1899) && !playful.IsCapriPlayfulActive(1900) &&
        playful.Expire(1900) && playful.Snapshot(1900, defaultBehavior, "balanced").Source == "idle",
        "Capri emote respects reaction settings and returns to idle after 900 ms");
    Verify(!playful.TryReact(playfulEvent, 2499, defaultBehavior) &&
        playful.TryReact(playfulEvent, 2500, defaultBehavior) &&
        playful.UpdateVoicePhase("speaking", 2550) &&
        !playful.IsCapriPlayfulActive(2550) &&
        !playful.TryReact(playfulEvent, 4000, defaultBehavior) &&
        playful.UpdateVoicePhase("idle", 4001) &&
        playful.Snapshot(4001, defaultBehavior, "balanced").Source == "idle",
        "Capri emote has a cooldown and yields to voice without replay");
    Verify(CompanionBehavior.CapriPlayfulLift(0, 240) == 0f &&
        CompanionBehavior.CapriPlayfulLift(225, 240) > 9f &&
        CompanionBehavior.CapriPlayfulLift(450, 240) < 0.01f &&
        CompanionBehavior.CapriPlayfulLift(675, 240) > 9f &&
        CompanionBehavior.CapriPlayfulLift(900, 240) == 0f,
        "Capri emote draws two hops and returns to its original baseline");
    var playfulClassic = CapriPoseFamily.Select(CapriPoseFamily.Classic, "idle",
        playfulEvent, true, 500, 225);
    var playfulModern = CapriPoseFamily.Select(CapriPoseFamily.Modern, "idle",
        playfulEvent, true, 500, 225);
    Verify(playfulClassic.BaseFile == "grin.png" && playfulClassic.BaseIndex == 1 &&
        playfulModern.BaseFile == "idle.png" && !playfulModern.Bounce,
        "Capri emote reuses Classic grin and preserves the Modern frame family");

    // S11-D2B1: direct routing to imported CapriCore expression/pose art.
    Verify(CapriVisualPolicy.Pick("recording", "attentive", false, false, "none") ==
        "capri-idle-attentive.png", "recording picks real CapriCore attentive frame");
    Verify(CapriVisualPolicy.Pick("processing", "thinking", false, false, "none") ==
        "capri-idle-thinking.png", "processing picks real CapriCore thinking frame");
    Verify(CapriVisualPolicy.Pick("confirming", "confused", false, false, "none") ==
        "capri-idle-concerned.png", "confirmation picks CapriCore concerned frame");
    Verify(CapriVisualPolicy.Pick("speaking", "attentive", false, false, "none") == null,
        "speaking preserves original animated mouth sprite");
    Verify(CapriVisualPolicy.Pick("idle", "happy", false, false, "none") ==
        "capri-idle-happy.png" &&
        CapriVisualPolicy.Pick("idle", "surprised", false, false, "none") ==
        "capri-idle-surprised.png", "click and summon expressions select imported PNG");
    Verify(CapriVisualPolicy.Pick("idle", "neutral", true, false, "none") ==
        "capri-idle-blink_closed.png", "idle blink uses genuine CapriCore blink frame");
    Verify(CapriVisualPolicy.Pick("idle", "neutral", false, false, "none") == null,
        "neutral idle preserves preexisting animated sprite");
    Verify(CapriVisualPolicy.Pick("idle", "neutral", false, true, "left") ==
        "capri-dock-right.png" &&
        CapriVisualPolicy.Pick("idle", "neutral", false, true, "right") ==
        "capri-dock-left.png", "vertical dock selects hand pose facing dock edge");
    Verify(CapriVisualPolicy.Pick("idle", "neutral", false, false, "left") == null &&
        CapriVisualPolicy.Pick("idle", "neutral", false, true, "top") == null,
        "undocked or horizontal actor does not force wall pose");
    Verify(!CapriVisualPolicy.IsAllowed("evil.exe") &&
        !CapriVisualPolicy.IsAllowed("../capri-idle-happy.png") &&
        CapriVisualPolicy.IsAllowed("capri-idle-thinking.png"),
        "Capri visual policy only selects reviewed local artwork");
    Verify(CapriVisualPolicy.Pick("invalid", "happy", false, false, "none") == null &&
        CapriVisualPolicy.Pick("idle", "tool.execute", false, false, "none") == null,
        "unknown phases and expressions never select external resources");

    // S11-D2B2: per-event expression controls and adaptive-preview guardrails.
    var eventPreferences = BehaviorPreferences.Default with {
        OnSummoned = false, OnChatOpened = false, OnModelSwitched = false,
        OnRecording = false, OnProcessing = false, OnConfirming = false,
        OnSpeaking = false, EnableClickReactions = false
    };
    Verify(eventPreferences.Valid && BehaviorPreferences.Save(root, eventPreferences) &&
        BehaviorPreferences.Load(root) == eventPreferences,
        "independent voice and interaction event switches persist");
    var eventBehavior = new CompanionBehavior();
    Verify(!eventBehavior.TryReact("avatar.clicked", 5000, eventPreferences) &&
        !eventBehavior.TryReact("avatar.summoned", 5000, eventPreferences) &&
        !eventBehavior.TryReact("chat.opened", 5000, eventPreferences) &&
        !eventBehavior.TryReact("model.switched", 5000, eventPreferences),
        "individual disabled interaction events do not trigger expressions");
    Verify(eventBehavior.UpdateVoicePhase("recording", 6000) &&
        eventBehavior.Snapshot(6000, eventPreferences, "balanced").Expression == "neutral" &&
        eventBehavior.UpdateVoicePhase("processing", 6001) &&
        eventBehavior.Snapshot(6001, eventPreferences, "balanced").Expression == "neutral",
        "disabled voice recording and processing expressions stay neutral");
    Verify(eventBehavior.UpdateVoicePhase("confirming", 6002) &&
        eventBehavior.Snapshot(6002, eventPreferences, "balanced").Expression == "neutral" &&
        eventBehavior.UpdateVoicePhase("speaking", 6003) &&
        eventBehavior.Snapshot(6003, eventPreferences, "balanced").Expression == "neutral",
        "disabled confirming and speaking expressions stay neutral");
    Verify(eventBehavior.Snapshot(6003, eventPreferences, "balanced").Priority == 100 &&
        eventBehavior.UpdateVoicePhase("idle", 6004),
        "disabled voice expressions do not lower voice safety priority");
    var adaptivePreview = BehaviorPreferences.Default with {
        ExpressionMode = "adaptive-preview", OnChatOpened = false
    };
    Verify(adaptivePreview.Valid && BehaviorPreferences.Save(root, adaptivePreview) &&
        BehaviorPreferences.Load(root) == adaptivePreview,
        "adaptive preview mode is stored without activating AI inference");
    Verify(!eventBehavior.TryReact("chat.opened", 8000, adaptivePreview) &&
        eventBehavior.TryReact("avatar.clicked", 8000, adaptivePreview),
        "adaptive preview respects current event toggles exactly");
    Verify(!BehaviorPreferences.Save(root,
        BehaviorPreferences.Default with { ExpressionMode = "autonomous-tools" }) &&
        BehaviorPreferences.Load(root) == adaptivePreview,
        "unrecognized expression mode fails closed without overwriting preferences");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"ExpressionMode\":\"adaptive-preview\",\"ExpressionMode\":\"events\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "duplicate adaptive mode JSON properties are rejected");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"EnableReactions\":true,\"EnableClickReactions\":false,\"EnableBlink\":true}");
    Verify(BehaviorPreferences.Load(root) ==
        (BehaviorPreferences.Default with { EnableClickReactions = false }),
        "older three-field behavior JSON migrates without losing preferences");
    Verify(CapriVisualPolicy.IsAllowed("capri-neutral.png") &&
        CapriVisualPolicy.Pick("recording", "neutral", false, false, "none") == null &&
        CapriVisualPolicy.Pick("processing", "neutral", false, false, "none") == null &&
        CapriVisualPolicy.Pick("confirming", "neutral", false, false, "none") == null,
        "disabled voice events cannot bypass core expression policy");


    // S11-D2B3: two standing pose families, native synchronized blink+mouth.
    var modernPose = CapriPoseFamily.For("modern");
    var classicPose = CapriPoseFamily.For("classic");
    Verify(modernPose.CellWidth == 116 && modernPose.IdleFrames == 60 &&
        modernPose.IdleFps == 24 && modernPose.IdleFile == "idle.png",
        "modern Capri body uses 60 artist-authored 116px frames");
    Verify(classicPose.CellWidth == 240 && classicPose.IdleFrames == 16 &&
        classicPose.IdleFps == 8 && classicPose.IdleFile == "idle_legacy.png",
        "classic Capri body uses 16 artist-authored 240px frames");
    Verify(modernPose.BlinkFile == "idle_blink.png" &&
        modernPose.BlinkStart == 24 && modernPose.BlinkFrames == 8 &&
        modernPose.MouthFile == "idle_mouth.png" &&
        classicPose.BlinkFile == "blink.png" &&
        classicPose.BlinkStart == 9 && classicPose.BlinkFrames == 4 &&
        classicPose.MouthFile == "mouth.png",
        "each pose has its own matching blink and transparent mouth overlay");
    Verify(CapriPoseFamily.IsValid("modern") &&
        CapriPoseFamily.IsValid("classic") &&
        !CapriPoseFamily.IsValid("perch") &&
        !CapriPoseFamily.IsValid("../other"),
        "only reviewed standing pose families can be selected");
    var modernIdle = CapriPoseFamily.Select("modern", "idle", "idle",
        true, 0, -1);
    Verify(modernIdle.Family == "modern" && modernIdle.BaseFile == "idle.png" &&
        modernIdle.BaseIndex == 0 && modernIdle.MouthFile == null,
        "modern idle stays modern without unrelated classic overlays");
    var modernBlink = CapriPoseFamily.Select("modern", "idle", "idle",
        true, 3500, -1);
    Verify(modernBlink.BaseFile == "idle_blink.png" && modernBlink.BaseIndex == 0 &&
        CapriPoseFamily.Select("modern", "idle", "idle",
            false, 3500, -1).BaseFile == "idle.png",
        "modern blink aligns exactly to idle 24-31 and obeys blink toggle");
    var classicBlink = CapriPoseFamily.Select("classic", "idle", "idle",
        true, 3125, -1);
    Verify(classicBlink.BaseFile == "blink.png" && classicBlink.BaseIndex == 0,
        "classic blink aligns to legacy idle frames 9-12");
    var modernClick = CapriPoseFamily.Select("modern", "idle",
        "avatar.clicked", true, 723, 200);
    Verify(modernClick.BaseFile == "idle.png" && modernClick.Bounce &&
        !CapriPoseFamily.Select("modern", "idle",
            "avatar.clicked", true, 1400, 950).Bounce,
        "modern click uses same-family micro-motion, never classic grin");
    var classicClick = CapriPoseFamily.Select("classic", "idle",
        "avatar.clicked", true, 723, 200);
    Verify(classicClick.BaseFile == "grin.png" && classicClick.BaseIndex == 1 &&
        CapriPoseFamily.Select("classic", "idle",
            "avatar.clicked", true, 1700, 950).BaseFile == "idle_legacy.png",
        "classic click uses matching grin then returns to legacy idle");
    Verify(CapriPoseFamily.Select("modern", "idle",
            "avatar.summoned", true, 1200, 200).BaseFile == "idle.png" &&
        CapriPoseFamily.Select("classic", "idle",
            "avatar.summoned", true, 1200, 200).BaseFile == "arrive.png",
        "summon cannot mix classic arrival with modern base");
    var modernSpeaking = CapriPoseFamily.Select("modern", "speaking",
        "voice", true, 4200, -1);
    var classicSpeaking = CapriPoseFamily.Select("classic", "speaking",
        "voice", true, 4200, -1);
    Verify(modernSpeaking.BaseFile == "idle.png" &&
        modernSpeaking.MouthFile == "idle_mouth.png" &&
        classicSpeaking.BaseFile == "idle_legacy.png" &&
        classicSpeaking.MouthFile == "mouth.png",
        "talking overlays the original body without switching pose");
    Verify(CapriPoseFamily.Select("modern", "processing",
            "voice", true, 4200, -1).BaseIndex ==
        modernSpeaking.BaseIndex &&
        CapriPoseFamily.Select("modern", "recording",
            "voice", true, 4200, -1).BaseIndex == modernSpeaking.BaseIndex,
        "body animation phase stays continuous through voice transitions");
    var selectedClassic = BehaviorPreferences.Default with { CapriDesktopPose = "classic" };
    Verify(selectedClassic.Valid && BehaviorPreferences.Save(root, selectedClassic) &&
        BehaviorPreferences.Load(root) == selectedClassic,
        "selected standing pose family persists across local settings restart");
    Verify(!BehaviorPreferences.Save(root,
        BehaviorPreferences.Default with { CapriDesktopPose = "laydown" }) &&
        BehaviorPreferences.Load(root) == selectedClassic,
        "invalid pose preset cannot overwrite saved preferences");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"CapriDesktopPose\":\"modern\",\"CapriDesktopPose\":\"classic\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "duplicate pose family properties are rejected");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"EnableBlink\":false}");
    Verify(BehaviorPreferences.Load(root) ==
        (BehaviorPreferences.Default with { EnableBlink = false }),
        "legacy behavior preferences migrate with modern pose as default");


    // S11-D2B4: bounded playback-chunk lip timing + Classic clip ease-out.
    Verify(CapriLipSync.IsValid("chunk") &&
        CapriLipSync.IsValid("continuous") && CapriLipSync.IsValid("off") &&
        !CapriLipSync.IsValid("waveform") && !CapriLipSync.IsValid(null),
        "only three explicit mouth modes are allowed");
    var mouthPrefs = BehaviorPreferences.Default with { CapriMouthMode = "off" };
    Verify(mouthPrefs.Valid && BehaviorPreferences.Save(root, mouthPrefs) &&
        BehaviorPreferences.Load(root) == mouthPrefs,
        "mouth mode off persists across restart");
    Verify(!BehaviorPreferences.Save(root,
        BehaviorPreferences.Default with { CapriMouthMode = "emotion" }) &&
        BehaviorPreferences.Load(root) == mouthPrefs,
        "unsafe/unsupported lip modes cannot overwrite saved visual settings");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"CapriMouthMode\":\"chunk\",\"CapriMouthMode\":\"off\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "duplicate lip mode JSON properties fail closed");
    var speechLips = new CapriLipSync();
    Verify(speechLips.MouthFrame("chunk", 1000) == -1 &&
        speechLips.MouthFrame("continuous", 1000) == -1,
        "idle has no mouth animation");
    speechLips.SetPhase("processing", 1000);
    speechLips.NotePlaybackPartial(100, 2000);
    Verify(speechLips.HasPlaybackChunks &&
        speechLips.MouthFrame("chunk", 2100) == -1,
        "playback-start marker can arrive before asynchronous speaking phase");
    speechLips.SetPhase("speaking", 2005);
    Verify(speechLips.MouthFrame("chunk", 2000) >= 0 &&
        speechLips.MouthFrame("chunk", 2100) >= 0,
        "first playback marker drives chunk-aware mouth without needing raw audio");
    Verify(speechLips.MouthFrame("chunk", 8179) >= 0 &&
        speechLips.MouthFrame("chunk", 8180) == -1,
        "estimated chunk end closes mouth during audio queue gaps");
    Verify(speechLips.MouthFrame("continuous", 8180) >= 0 &&
        speechLips.MouthFrame("off", 2200) == -1 &&
        speechLips.MouthFrame("unknown", 2200) == -1,
        "continuous fallback and off/unknown modes behave deterministically");
    speechLips.NotePlaybackPartial(100, 8200);
    Verify(speechLips.MouthFrame("chunk", 8201) == -1,
        "duplicate cumulative subtitle length cannot restart lip motion");
    speechLips.NotePlaybackPartial(240, 8300);
    Verify(speechLips.MouthFrame("chunk", 8300) >= 0 &&
        speechLips.MouthFrame("chunk", 16879) >= 0 &&
        speechLips.MouthFrame("chunk", 16880) == -1,
        "new playback chunk reopens mouth for a bounded estimated duration");
    speechLips.SetPhase("idle", 16900);
    Verify(speechLips.MouthFrame("continuous", 17000) == -1 &&
        !speechLips.HasPlaybackChunks,
        "ESC/done idle clears stored chunk timing and closes mouth");
    speechLips.NotePlaybackPartial(400, 17500);
    Verify(!speechLips.HasPlaybackChunks,
        "stale partial after turn end cannot restart lips");
    speechLips.SetPhase("speaking", 18000);
    Verify(speechLips.MouthFrame("chunk", 18000) >= 0 &&
        speechLips.MouthFrame("chunk", 18500) >= 0,
        "non-streaming TTS uses speaking-phase fallback when no chunks arrive");
    Verify(speechLips.MouthFrame("chunk", -1) == -1 &&
        speechLips.MouthFrame("chunk", 17000) == -1,
        "negative/backwards timestamps do not move mouth");
    speechLips.Reset();
    Verify(speechLips.MouthFrame("chunk", 19000) == -1 &&
        !speechLips.HasPlaybackChunks,
        "explicit reset is safe even when voice is interrupted");
    var lipBase = CapriPoseFamily.Select("modern", "speaking",
        "voice", true, 2500, -1, -1);
    var lipShown = CapriPoseFamily.Select("classic", "speaking",
        "voice", true, 2500, -1, 3);
    Verify(lipBase.MouthFile == null &&
        lipShown.MouthFile == "mouth.png" &&
        lipShown.MouthIndex == 3,
        "lip overlay override can close/open mouth without replacing standing body");
    var beforeFade = CapriPoseFamily.Select("classic", "idle",
        "avatar.clicked", false, 2500, 700);
    var duringFade = CapriPoseFamily.Select("classic", "idle",
        "avatar.clicked", false, 2500, 810);
    var afterFade = CapriPoseFamily.Select("classic", "idle",
        "avatar.clicked", false, 2500, 900);
    Verify(beforeFade.BlendToIdle == 0f &&
        duringFade.BlendToIdle == 0f &&
        afterFade.BaseFile == "idle_legacy.png",
        "Classic click remains fully opaque and returns to matching idle");
    var arriveFade = CapriPoseFamily.Select("classic", "idle",
        "avatar.summoned", false, 2500, 870);
    Verify(arriveFade.BaseFile == "arrive.png" &&
        arriveFade.BlendToIdle > 0f && arriveFade.BlendToIdle < 1f &&
        CapriPoseFamily.Select("modern", "idle",
            "avatar.summoned", false, 2500, 870).BlendToIdle == 0f,
        "Classic arrival fades without introducing modern/classic sprite mixing");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"CapriDesktopPose\":\"classic\"}");
    Verify(BehaviorPreferences.Load(root) ==
        (BehaviorPreferences.Default with { CapriDesktopPose = "classic" }),
        "old pose preferences migrate to default chunk-aware lip mode");


    // S11-D2B5: dock hide/recall is a cancellable display-only state.
    var exitPolicy = new CapriDockTransition();
    Verify(!exitPolicy.Active &&
        exitPolicy.Sample(0).Opacity == 1f &&
        !exitPolicy.Sample(0).Finished,
        "dismiss controller defaults to inert visible appearance");
    Verify(!exitPolicy.Start("capri-core", "classic", "balanced", "idle",
        true, 1000) && !exitPolicy.Active,
        "CapriCore and other visual packs never borrow Desktop leave animation");
    Verify(!exitPolicy.Start("capri-desktop", "modern", "static", "idle",
        true, 1000) && !exitPolicy.Start("capri-desktop", "modern",
        "balanced", "speaking", true, 1000),
        "Static and active voice bypass dock exit transitions");
    Verify(!exitPolicy.Start("capri-desktop", "classic", "balanced", "idle",
        false, 1000) && !exitPolicy.Start("capri-desktop", "perch",
        "balanced", "idle", true, 1000) &&
        !exitPolicy.Start("capri-desktop", "modern", "unknown", "idle", true, 1000),
        "disabled/unknown pose and motion settings never start a transition");
    Verify(exitPolicy.Start("capri-desktop", "classic", "balanced", "idle",
        true, 1000) && exitPolicy.DurationMs == CapriDockTransition.ClassicMs,
        "Classic uses exactly 12 leave frames at 15 FPS");
    var classicFirst = exitPolicy.Sample(1000);
    Verify(classicFirst.Sprite == "leave.png" && classicFirst.Index == 0 &&
        classicFirst.Opacity == 1f && !classicFirst.Finished,
        "Classic leave starts at the first native frame");
    Verify(exitPolicy.Sample(1067).Index == 1 &&
        exitPolicy.Sample(1400).Index == 6 &&
        exitPolicy.Sample(1799).Index == 11,
        "Classic leave advances through bounded frame indices");
    Verify(!exitPolicy.Sample(1799).Finished &&
        exitPolicy.Sample(1800).Finished &&
        exitPolicy.Sample(1800).Opacity == 0f,
        "Classic hides only after finishing the final leave frame");
    exitPolicy.Cancel();
    Verify(!exitPolicy.Active && exitPolicy.DurationMs == 0 &&
        exitPolicy.Sample(1850).Opacity == 1f,
        "second dock click can cancel hide without losing avatar");
    Verify(exitPolicy.Start("capri-desktop", "classic", "eco", "idle",
        true, 2000) &&
        exitPolicy.DurationMs == CapriDockTransition.ClassicEcoMs &&
        exitPolicy.Sample(2500).Index == 6 &&
        exitPolicy.Sample(2999).Index == 11,
        "Eco Classic stretches leave so the limited FPS retains motion");
    Verify(exitPolicy.Start("capri-desktop", "modern", "balanced", "idle",
        true, 3000) && exitPolicy.DurationMs == CapriDockTransition.ModernMs,
        "Modern uses same-family fade instead of Classic leave art");
    var modernHalf = exitPolicy.Sample(3180);
    Verify(modernHalf.Sprite == null &&
        modernHalf.Opacity > 0.45f && modernHalf.Opacity < 0.55f &&
        !modernHalf.Finished,
        "Modern fade eases smoothly through half opacity");
    Verify(exitPolicy.Sample(3359).Opacity > 0f &&
        exitPolicy.Sample(3360).Finished,
        "Modern fades out completely before being hidden");
    Verify(exitPolicy.Start("capri-desktop", "modern", "eco", "idle",
        true, 3400) && exitPolicy.DurationMs == CapriDockTransition.ModernEcoMs,
        "Eco Modern transition lasts long enough for capped animation cadence");
    exitPolicy.Cancel();
    Verify(exitPolicy.Start("capri-desktop", "modern", "balanced", "idle",
        true, 4200) && exitPolicy.Sample(4210).Opacity > 0.9f,
        "re-show during leave safely resets then allows fresh hide");
    exitPolicy.Cancel();
    Verify(!exitPolicy.Active,
        "model switch, voice start and manual drag can safely cancel exit state");
    var dockExitOn = BehaviorPreferences.Default;
    Verify(dockExitOn.AnimateDockExit &&
        BehaviorPreferences.Save(root, dockExitOn) &&
        BehaviorPreferences.Load(root).AnimateDockExit,
        "dock exit animation defaults on and survives restart");
    var dockExitOff = dockExitOn with { AnimateDockExit = false };
    Verify(BehaviorPreferences.Save(root, dockExitOff) &&
        BehaviorPreferences.Load(root) == dockExitOff,
        "user can disable exit animation without changing voice settings");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"AnimateDockExit\":\"false\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "non-boolean dock animation preference fails closed");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"AnimateDockExit\":true,\"AnimateDockExit\":false}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "duplicate exit animation fields are rejected");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"CapriMouthMode\":\"off\"}");
    Verify(BehaviorPreferences.Load(root) ==
        (BehaviorPreferences.Default with { CapriMouthMode = "off" }),
        "older lip timing preferences migrate with dock animation enabled");


    // S11-D2B6: reusable teleport FX policy and no-flash timeline.
    var fxDefaults = BehaviorPreferences.Default;
    Verify(fxDefaults.TransitCapriStyle == "electric" &&
        fxDefaults.TransitOtherStyle == "fade" &&
        fxDefaults.TransitScope == "all" &&
        fxDefaults.TransitSpeed == "normal" &&
        fxDefaults.TransitIntensity == "medium",
        "Capri electric and other-model minimal fade defaults");
    Verify(DockTransitPolicy.ValidStyle("off") &&
        DockTransitPolicy.ValidStyle("fade") &&
        DockTransitPolicy.ValidStyle("electric") &&
        DockTransitPolicy.ValidStyle("glitch") &&
        DockTransitPolicy.ValidStyle("electric-glitch") &&
        DockTransitPolicy.ValidStyle("capri-glitch") &&
        !DockTransitPolicy.ValidStyle("capri-rift") &&
        DockTransitPolicy.ValidStyle("capri-ribbons") &&
        !DockTransitPolicy.ValidStyle("custom-script"),
        "FX styles are a strict display-only allowlist");
    Verify(DockTransitPolicy.ValidScope("all") &&
        DockTransitPolicy.ValidScope("recall") &&
        DockTransitPolicy.ValidScope("summon-hide") &&
        !DockTransitPolicy.ValidScope("tool.execute"),
        "teleport scopes cannot carry tool or voice permission");
    Verify(DockTransitPolicy.ValidSpeed("fast") &&
        DockTransitPolicy.ValidSpeed("normal") &&
        DockTransitPolicy.ValidSpeed("dramatic") &&
        !DockTransitPolicy.ValidSpeed("forever") &&
        DockTransitPolicy.ValidIntensity("low") &&
        DockTransitPolicy.ValidIntensity("medium") &&
        DockTransitPolicy.ValidIntensity("high") &&
        !DockTransitPolicy.ValidIntensity("unlimited"),
        "teleport speed and spark intensity are bounded");
    Verify(DockTransitPolicy.Style(fxDefaults, "capri-desktop", "hide") ==
        "electric" &&
        DockTransitPolicy.Style(fxDefaults, "capri-core", "hide") == "fade" &&
        DockTransitPolicy.Style(fxDefaults, "default", "summon") == "fade" &&
        DockTransitPolicy.Style(fxDefaults, "custom-pack", "recall") == "fade",
        "FX profile selects Capri-specific or other-model style");
    // Capri Pose and Appearance Capri controls must route to the Capri
    // preference, while another pack uses its independent preference.
    var ribbonForCapri = DockTransitPolicy.WithStyle(
        fxDefaults, "capri-desktop", "capri-ribbons");
    var ribbonForOther = DockTransitPolicy.WithStyle(
        fxDefaults, "default", "capri-ribbons");
    Verify(ribbonForCapri.TransitCapriStyle == "capri-ribbons" &&
           ribbonForCapri.TransitOtherStyle == fxDefaults.TransitOtherStyle &&
           DockTransitPolicy.Style(ribbonForCapri, "capri-desktop", "recall") ==
               "capri-ribbons" &&
           DockTransitPolicy.Style(ribbonForCapri, "default", "recall") ==
               fxDefaults.TransitOtherStyle &&
           ribbonForOther.TransitOtherStyle == "capri-ribbons" &&
           ribbonForOther.TransitCapriStyle == fxDefaults.TransitCapriStyle &&
           DockTransitPolicy.WithStyle(ribbonForCapri, "capri-desktop",
               "capri-rift") == ribbonForCapri,
           "Ribbons routes to the correct pack and removed Rift cannot be selected");

    var capriGlitchPrefs = fxDefaults with {
        TransitCapriStyle = "capri-glitch",
        TransitOtherStyle = "capri-glitch"
    };
    Verify(capriGlitchPrefs.Valid &&
        DockTransitPolicy.Style(capriGlitchPrefs, "capri-desktop", "recall") ==
            "capri-glitch" &&
        DockTransitPolicy.Style(capriGlitchPrefs, "capri-core", "summon") ==
            "capri-glitch",
        "Capri Glitch is available for Capri Desktop and other visual packs");
    Verify(DockTransitPolicy.DurationForStyle("capri-ribbons", "normal",
            "balanced") >= 720 &&
        DockTransitPolicy.DurationForStyle("capri-ribbons", "fast",
            "balanced") >= 280 &&
        DockTransitPolicy.DurationForStyle("capri-ribbons", "normal",
            "balanced", 450) == 450 &&
        DockTransitPolicy.DurationForStyle("electric", "normal",
            "balanced") ==
            DockTransitPolicy.DurationMs("normal", "balanced"),
        "ribbons have visible timing, custom durations and existing FX stay unchanged");

    // V7.9: procedural ribbons are selectable independently and vanish
    // cleanly at the end, including a zero-distance transit.
    var ribbonsPrefs = fxDefaults with { TransitCapriStyle = "capri-ribbons" };
    Verify(ribbonsPrefs.Valid &&
        DockTransitPolicy.Style(ribbonsPrefs, "capri-desktop", "recall") ==
            "capri-ribbons" &&
        DockTransitPolicy.OverlayPadding("capri-ribbons") ==
            CapriRibbonsFx.Padding &&
        CapriRibbonsFx.StrandCount == 6 &&
        CapriRibbonsFx.Padding >= 200 &&
        CapriRibbonsFx.TravelProgress(0f) == 0f &&
        CapriRibbonsFx.TravelProgress(1f) == 1f,
        "Capri Ribbons settings, persistence, timing and overlay padding");
    // V7.9.3: all user controls survive persistence and preset changes.
    var softRibbon = ribbonsPrefs.WithRibbonPreset("soft");
    var wildRibbon = ribbonsPrefs.WithRibbonPreset("wild");
    Verify(softRibbon.Valid && wildRibbon.Valid &&
        softRibbon.TransitRibbonThickness == 5 &&
        softRibbon.TransitRibbonJump == 10 &&
        wildRibbon.TransitRibbonThickness == 9 &&
        wildRibbon.TransitRibbonJump == 60 &&
        wildRibbon.TransitRibbonCount == 8 &&
        wildRibbon.TransitOtherStyle == ribbonsPrefs.TransitOtherStyle &&
        softRibbon.WithRibbonPreset("balanced").TransitRibbonCount == 6,
        "ribbon preset values and independent other-pack preferences");
    Verify(!((ribbonsPrefs with { TransitRibbonThickness = 17 }).Valid) &&
        !((ribbonsPrefs with { TransitRibbonCount = 13 }).Valid) &&
        !((ribbonsPrefs with { TransitRibbonJump = 101 }).Valid) &&
        !((ribbonsPrefs with { TransitRibbonPreset = "invalid" }).Valid),
        "out-of-range ribbon settings are rejected");
    Verify(BehaviorPreferences.Save(root, wildRibbon) &&
        BehaviorPreferences.Load(root) == wildRibbon,
        "wild ribbon controls persist after restart");
    using (var ribbonCompare = new Bitmap(600, 280,
        System.Drawing.Imaging.PixelFormat.Format32bppArgb))
    using (var cg = Graphics.FromImage(ribbonCompare))
    {
        int Painted(BehaviorPreferences p)
        {
            cg.Clear(Color.Transparent);
            CapriRibbonsFx.Draw(cg, new Point(35, 140),
                new Point(565, 140), .52f, p,
                Color.Magenta, Color.Lime);
            int count = 0;
            for (int y = 0; y < 280; y += 3)
                for (int x = 0; x < 600; x += 3)
                    if (ribbonCompare.GetPixel(x, y).A >= 70) count++;
            return count;
        }
        int softPixels = Painted(softRibbon);
        int wildPixels = Painted(wildRibbon);
        Verify(softPixels > 0 && wildPixels > softPixels,
            "wild preset produces a denser/stronger ribbon path than soft");
        cg.Clear(Color.Transparent);
        CapriRibbonsFx.Draw(cg, new Point(35, 140),
            new Point(565, 140), 1f, wildRibbon,
            Color.Magenta, Color.Lime);
        Verify(ribbonCompare.GetPixel(565, 140).A == 0,
            "custom ribbon settings still leave the final frame transparent");
    }

    using (var ribbonCanvas = new Bitmap(600, 240,
        System.Drawing.Imaging.PixelFormat.Format32bppArgb))
    using (var rg = Graphics.FromImage(ribbonCanvas))
    {
        rg.Clear(Color.Transparent);
        CapriRibbonsFx.Draw(rg, new Point(45, 120),
            new Point(555, 120), .48f, ribbonsPrefs,
            Color.Magenta, Color.Lime);
        bool ribbonVisible = false;
        for (int x = 50; x < 550 && !ribbonVisible; x += 3)
            for (int y = 20; y < 220; y += 3)
                if (ribbonCanvas.GetPixel(x, y).A > 0)
                { ribbonVisible = true; break; }
        Verify(ribbonVisible, "ribbons paint moving translucent pixels");
        rg.Clear(Color.Transparent);
        CapriRibbonsFx.Draw(rg, new Point(45, 120),
            new Point(555, 120), 1f, ribbonsPrefs,
            Color.Magenta, Color.Lime);
        Verify(ribbonCanvas.GetPixel(555, 120).A == 0,
            "ribbons clear completely on final frame");
        rg.Clear(Color.Transparent);
        CapriRibbonsFx.Draw(rg, new Point(300, 120),
            new Point(300, 120), .5f, ribbonsPrefs,
            Color.Magenta, Color.Lime);
    }

    var fxRecallOnly = fxDefaults with { TransitScope = "recall" };
    Verify(DockTransitPolicy.Style(fxRecallOnly, "capri-desktop", "hide") ==
        "off" && DockTransitPolicy.Style(fxRecallOnly, "capri-desktop", "summon") ==
        "off" && DockTransitPolicy.Style(fxRecallOnly, "capri-desktop", "recall") ==
        "electric",
        "recall-only FX scope filters hide and summon");
    var fxSummonOnly = fxDefaults with { TransitScope = "summon-hide" };
    Verify(DockTransitPolicy.Style(fxSummonOnly, "default", "recall") ==
        "off" && DockTransitPolicy.Style(fxSummonOnly, "default", "summon") ==
        "fade" && DockTransitPolicy.Style(fxSummonOnly, "capri-desktop",
            "hide") == "electric",
        "summon-hide FX scope excludes moved-avatar recall");
    Verify(DockTransitPolicy.Style(fxDefaults, "capri-desktop",
        "tool.execute") == "off" &&
        DockTransitPolicy.Style(fxDefaults, "capri-desktop", "unknown") == "off",
        "unknown animation events never trigger FX");
    Verify(DockTransitPolicy.DurationMs("fast", "balanced") == 140 &&
        DockTransitPolicy.DurationMs("normal", "balanced") == 360 &&
        DockTransitPolicy.DurationMs("dramatic", "balanced") == 800 &&
        DockTransitPolicy.DurationMs("fast", "eco") == 220 &&
        DockTransitPolicy.DurationMs("normal", "eco") == 450 &&
        DockTransitPolicy.DurationMs("fast", "balanced", 120) == 120 &&
        DockTransitPolicy.DurationMs("fast", "eco", 120) == 220 &&
        DockTransitPolicy.DurationMs("dramatic", "balanced", 1600) == 1600,
        "Fast is truly short; custom override is bounded even in Eco");
    Verify(!DockTransitPolicy.UseClassicLeave("fast", "balanced", 0) &&
        DockTransitPolicy.UseClassicLeave("normal", "balanced", 0) &&
        !DockTransitPolicy.UseClassicLeave("normal", "balanced", 250) &&
        DockTransitPolicy.UseClassicLeave("dramatic", "balanced", 1100) &&
        DockTransitPolicy.UseClassicLeave("fast", "balanced", 1000),
        "Fast and short custom durations bypass long Classic leave sprite");
    var fxBounds = DockTransitPolicy.BoundsFor(
        new Point(-500, 300), new Point(800, 900),
        new Rectangle(-1600, 0, 3520, 1080));
    Verify(fxBounds.Contains(-500, 300) && fxBounds.Contains(800, 900) &&
        fxBounds.Left >= -1600 && fxBounds.Right <= 1920,
        "electric path covers avatar and summon on negative-coordinate monitors");
    Verify(DockTransitPolicy.BoundsFor(new Point(-5000, -4000),
        new Point(5000, 4000), new Rectangle(-5000, -4000, 10000, 8000))
        .IsEmpty,
        "multi-monitor overlay rejects unbounded giant layered windows");
    Verify(DockTransitPolicy.BoundsFor(new Point(10, 10),
        new Point(20, 20), Rectangle.Empty).IsEmpty,
        "invalid virtual screens fail closed without allocating an overlay");
    var midpoint = DockTransitPolicy.Position(new Point(0, 0),
        new Point(300, 500), 0.5f);
    Verify(midpoint.X == 150f && midpoint.Y == 250f &&
        DockTransitPolicy.Position(new Point(3, 4),
            new Point(300, 500), 1f) == new PointF(300f, 500f),
        "electric endpoint uses deterministic bounded easing");
    var capriPalette = DockTransitPolicy.Palette("capri-desktop");
    var corePalette = DockTransitPolicy.Palette("capri-core");
    var neutralPalette = DockTransitPolicy.Palette("other");
    Verify(capriPalette.Primary != corePalette.Primary &&
        corePalette.Primary != neutralPalette.Primary,
        "palette profiles stay independent across visual models");
    var neonPalette = DockTransitPolicy.Palette("capri-desktop",
        style: "capri-glitch");
    Verify(neonPalette.Primary == Color.FromArgb(255, 35, 106) &&
        neonPalette.Secondary == Color.FromArgb(48, 250, 153) &&
        neonPalette.Primary != capriPalette.Primary &&
        neonPalette.Secondary != capriPalette.Secondary,
        "Capri Glitch uses its own bright-pink and green Auto palette");
    var customNeon = DockTransitPolicy.Palette("capri-core",
        fxDefaults with {
            TransitPrimaryColor = "#01ABCD",
            TransitSecondaryColor = "#FEDCBA"
        }, "capri-glitch");
    Verify(customNeon.Primary == Color.FromArgb(1, 171, 205) &&
        customNeon.Secondary == Color.FromArgb(254, 220, 186),
        "Capri Glitch neon palette respects both custom color overrides");
    Verify(DockTransitPolicy.ValidColor("auto") &&
        DockTransitPolicy.ValidColor("#11AaFF") &&
        !DockTransitPolicy.ValidColor("#FFFFFF00") &&
        !DockTransitPolicy.ValidColor("FFFFFF") &&
        !DockTransitPolicy.ValidColor("#BADHEX") &&
        !DockTransitPolicy.ValidColor("../path") &&
        !DockTransitPolicy.ValidLinePattern("shader") &&
        DockTransitPolicy.ValidLinePattern("fractured"),
        "FX colors and patterns accept only safe bounded display values");
    var customizedPalette = DockTransitPolicy.Palette("capri-desktop",
        fxDefaults with {
            TransitPrimaryColor = "#12AB34",
            TransitSecondaryColor = "#445566"
        });
    Verify(customizedPalette.Primary == Color.FromArgb(0x12, 0xAB, 0x34) &&
        customizedPalette.Secondary == Color.FromArgb(0x44, 0x55, 0x66) &&
        DockTransitPolicy.Palette("capri-core",
            fxDefaults with { TransitPrimaryColor = "auto" }).Primary ==
                corePalette.Primary,
        "custom FX colors override pack defaults without changing Auto");
    var transitFlow = new DockTransitSequence();
    Verify(!transitFlow.Active &&
        transitFlow.Current == DockTransitSequence.Stage.None &&
        transitFlow.Progress(1000) == 1f,
        "transit timeline defaults to inactive without hiding avatar");
    transitFlow.Start(DockTransitSequence.Stage.RecallOut, 1000, 460);
    Verify(transitFlow.Active && transitFlow.Progress(1000) == 0f &&
        transitFlow.Progress(1230) == 0.5f &&
        !transitFlow.Finished(1459) && transitFlow.Finished(1460),
        "recall-out remains at original position until exit completes");
    transitFlow.Cancel();
    transitFlow.Start(DockTransitSequence.Stage.RecallIn, 1460, 460);
    Verify(transitFlow.Current == DockTransitSequence.Stage.RecallIn &&
        transitFlow.Progress(1690) == 0.5f &&
        transitFlow.Finished(1920),
        "recall-in starts a separate fade after relocating hidden avatar");
    transitFlow.Cancel();
    transitFlow.Start(DockTransitSequence.Stage.SummonIn, 2000, 460);
    Verify(transitFlow.Current == DockTransitSequence.Stage.SummonIn &&
        transitFlow.Progress(2000) == 0f &&
        transitFlow.Progress(2460) == 1f,
        "summon-in begins hidden and reaches full opacity");
    transitFlow.Cancel();
    Verify(!transitFlow.Active && transitFlow.Duration == 0 &&
        transitFlow.Progress(3000) == 1f,
        "second summon click and voice interruption cancel transit cleanly");
    var fxChoice = fxDefaults with {
        TransitCapriStyle = "capri-glitch", TransitOtherStyle = "electric",
        TransitScope = "recall", TransitSpeed = "dramatic",
        TransitIntensity = "high", TransitPrimaryColor = "#FF2200",
        TransitSecondaryColor = "#0022FF", TransitLinePattern = "chaotic",
        TransitLineCount = 6, TransitLineWidth = 4, TransitJitter = 85,
        TransitGlitchStrength = 70, TransitShowBurst = false,
        TransitCustomDurationMs = 1200
    };
    Verify(ribbonsPrefs.Valid && BehaviorPreferences.Save(root, ribbonsPrefs) &&
        BehaviorPreferences.Load(root) == ribbonsPrefs,
        "Capri Ribbons effect persists through restart and JSON validation");
    // Saved Rift values migrate to Ribbons without resetting other preferences.
    var legacyFx = fxChoice with { TransitCapriStyle = "capri-ribbons" };
    Verify(BehaviorPreferences.Save(root, legacyFx),
        "legacy preference migration fixture saves correctly");
    var legacyPath = BehaviorPreferences.PathFor(root);
    File.WriteAllText(legacyPath,
        File.ReadAllText(legacyPath).Replace("capri-ribbons", "capri-rift"));
    Verify(BehaviorPreferences.Load(root) == legacyFx,
        "removed Rift setting migrates to Ribbons without resetting unrelated preferences");
    Verify(fxChoice.Valid && BehaviorPreferences.Save(root, fxChoice) &&
        BehaviorPreferences.Load(root) == fxChoice,
        "all teleport preferences survive restart");
    Verify(!BehaviorPreferences.Save(root,
        fxChoice with { TransitCapriStyle = "../bad.png" }) &&
        BehaviorPreferences.Load(root) == fxChoice,
        "invalid effect style cannot overwrite prior settings");
    Verify(!BehaviorPreferences.Save(root,
        fxChoice with { TransitIntensity = "infinite" }) &&
        BehaviorPreferences.Load(root) == fxChoice,
        "invalid intensity cannot overwrite prior settings");
    Verify(!BehaviorPreferences.Save(root,
        fxChoice with { TransitPrimaryColor = "url(data:image)" }) &&
        BehaviorPreferences.Load(root) == fxChoice,
        "malformed color cannot overwrite persisted FX settings");
    Verify(!BehaviorPreferences.Save(root,
        fxChoice with { TransitCustomDurationMs = 99 }) &&
        BehaviorPreferences.Load(root) == fxChoice,
        "custom duration below 100ms is rejected");
    Verify(!BehaviorPreferences.Save(root,
        fxChoice with { TransitLineCount = 200 }) &&
        BehaviorPreferences.Load(root) == fxChoice,
        "unbounded effect lines are rejected");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"TransitLineCount\":\"3\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "FX numeric preference type cannot be forged as a string");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"TransitCapriStyle\":\"electric\",\"TransitCapriStyle\":\"glitch\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "duplicate FX setting properties are rejected");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"AnimateDockExit\":false}");
    Verify(BehaviorPreferences.Load(root) ==
        (BehaviorPreferences.Default with { AnimateDockExit = false }),
        "legacy behavior JSON inherits safe teleport defaults");
    var reactionNoFade = CapriPoseFamily.Select("classic", "idle",
        "avatar.clicked", false, 1234, 810);
    Verify(reactionNoFade.BaseFile == "grin.png" &&
        reactionNoFade.BlendToIdle == 0f,
        "Classic clicked avatar retains full sprite opacity until event ends");
    Verify(exitPolicy.Start("capri-desktop", "classic", "balanced", "idle",
        true, 20000, 1100) && exitPolicy.DurationMs == 1100 &&
        exitPolicy.Sample(20550).Index == 6 &&
        exitPolicy.Sample(21100).Finished,
        "Classic native leave can extend for dramatic teleport duration");


    // S11-D3A: pure opt-in movement. No automation or desktop tool access.
    var walkDefaults = BehaviorPreferences.Default;
    Verify(!walkDefaults.WalkEnabled &&
        walkDefaults.WalkSpeedPx == 220 &&
        walkDefaults.WalkDistancePx == 180,
        "manual walking is disabled by default with bounded speed/distance");
    var walkPrefs = walkDefaults with {
        WalkEnabled = true, WalkSpeedPx = 320, WalkDistancePx = 240
    };
    Verify(walkPrefs.Valid && BehaviorPreferences.Save(root, walkPrefs) &&
        BehaviorPreferences.Load(root) == walkPrefs,
        "manual walking enable/speed/distance survive a restart");
    Verify(!BehaviorPreferences.Save(root,
        walkPrefs with { WalkSpeedPx = 600 }) &&
        BehaviorPreferences.Load(root) == walkPrefs,
        "invalid walk speed cannot overwrite valid preferences");
    Verify(!BehaviorPreferences.Save(root,
        walkPrefs with { WalkDistancePx = 0 }) &&
        BehaviorPreferences.Load(root) == walkPrefs,
        "invalid walking step cannot overwrite valid preferences");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"WalkEnabled\":\"true\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "manual walking enabled flag rejects forged string values");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"WalkSpeedPx\":\"500\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "manual walking speed rejects forged string values");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"TransitSpeed\":\"fast\"}");
    Verify(BehaviorPreferences.Load(root) ==
        (walkDefaults with { TransitSpeed = "fast" }),
        "legacy behavior JSON retains walking disabled by default");

    var walker = new AvatarWalkController();
    var workArea = new Rectangle(0, 0, 1000, 800);
    var avatarWindow = new Size(120, 210);
    Verify(!walker.Active &&
        walker.DurationMs == 0,
        "manual walking controller starts inert");
    Verify(walker.Start(new Point(100, 200), 1, 180, 180,
        workArea, avatarWindow, 1000) &&
        walker.DurationMs == 1000 &&
        walker.Destination == new Point(280, 200),
        "explicit right step uses configured pixels per second");
    Verify(walker.Position(1000) == new Point(100, 200) &&
        walker.Position(1500) == new Point(190, 200) &&
        walker.Position(2000) == new Point(280, 200) &&
        walker.Position(3000) == new Point(280, 200),
        "walk interpolates only X without vertical bouncing or overshoot");
    Verify(!walker.Finished(1999) && walker.Finished(2000),
        "walk duration ends deterministically");
    walker.Cancel();
    Verify(!walker.Active && walker.DurationMs == 0,
        "manual stop immediately cancels pending movement");

    Verify(walker.Start(new Point(850, 200), 1, 180, 180,
        workArea, avatarWindow, 2500) &&
        walker.Destination == new Point(880, 200) &&
        walker.DurationMs == 167,
        "right edge clamps to window width and shortens movement duration");
    walker.Cancel();
    Verify(!walker.Start(new Point(880, 200), 1, 180, 180,
        workArea, avatarWindow, 3000) && !walker.Active,
        "walking outward at right edge is a safe no-op");

    var secondaryWork = new Rectangle(-1920, -120, 1920, 1080);
    Verify(walker.Start(new Point(-1550, 140), -1, 300, 300,
        secondaryWork, avatarWindow, 4000) &&
        walker.Destination == new Point(-1850, 140) &&
        walker.Position(4500) == new Point(-1700, 140),
        "walking supports negative multi-monitor coordinates without teleport");
    walker.Cancel();

    Verify(!walker.Start(new Point(500, 200), 0, 100, 200,
        workArea, avatarWindow, 5000) &&
        !walker.Start(new Point(500, 200), 1, 401, 200,
        workArea, avatarWindow, 5000) &&
        !walker.Start(new Point(500, 200), 1, 100, 50,
        workArea, avatarWindow, 5000) &&
        !walker.Start(new Point(500, 200), 1, 100, 200,
            workArea, avatarWindow, -1),
        "invalid direction, distance, speed and timestamps fail closed");

    Verify(!walker.Start(new Point(990, 200), -1, 100, 200,
        workArea, avatarWindow, 5000) &&
        !walker.Start(new Point(100, 200), -1, 100, 200,
            new Rectangle(0, 0, 80, 100), avatarWindow, 5000),
        "out-of-bounds origin and too-small viewport refuse movement");
    Verify(walker.Start(new Point(700, 250), -1, 120, 240,
        workArea, avatarWindow, 6000) &&
        walker.Destination == new Point(580, 250) &&
        walker.Position(6250) == new Point(640, 250),
        "explicit left step preserves screen Y and uses configured speed");
    walker.Cancel();


    // S11-D3B: source artwork may point either direction. Never mirror the
    // entire form; only Classic's 240px walk sprite is eligible.
    Verify(AvatarWalkController.FlipSprite(-1, "right") &&
        !AvatarWalkController.FlipSprite(1, "right") &&
        AvatarWalkController.FlipSprite(1, "left") &&
        !AvatarWalkController.FlipSprite(-1, "left"),
        "Classic walk sprite mirrors only when movement opposes native facing");
    Verify(!AvatarWalkController.FlipSprite(0, "right") &&
        !AvatarWalkController.FlipSprite(1, "diagonal") &&
        !AvatarWalkController.FlipSprite(-1, null),
        "invalid sprite direction and facing never request a mirror");
    Verify(AvatarWalkController.SettleOpacity(-10) == 1f &&
        AvatarWalkController.SettleOpacity(0) == 1f &&
        AvatarWalkController.SettleOpacity(
            AvatarWalkController.SettleMs / 2) == 0.5f &&
        AvatarWalkController.SettleOpacity(
            AvatarWalkController.SettleMs) == 0f &&
        AvatarWalkController.SettleOpacity(
            AvatarWalkController.SettleMs + 400) == 0f,
        "walk-to-idle fade is bounded, deterministic and never overbright");
    var facingDefault = BehaviorPreferences.Default;
    Verify(facingDefault.WalkNativeFacing == "right" &&
        !facingDefault.WalkEnabled,
        "legacy users still start with disabled walking and a safe native facing");
    var facingCustom = facingDefault with {
        WalkNativeFacing = "left", WalkEnabled = true
    };
    Verify(facingCustom.Valid && BehaviorPreferences.Save(root, facingCustom) &&
        BehaviorPreferences.Load(root) == facingCustom,
        "native sprite direction survives settings restart");
    Verify(!BehaviorPreferences.Save(root,
        facingCustom with { WalkNativeFacing = "sideways" }) &&
        BehaviorPreferences.Load(root) == facingCustom,
        "invalid native sprite facing never overwrites existing settings");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"WalkNativeFacing\":17}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "incorrect native sprite facing JSON types fail closed");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"WalkNativeFacing\":\"left\",\"WalkNativeFacing\":\"right\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "duplicate native facing preferences fail closed");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"WalkEnabled\":true,\"WalkSpeedPx\":220}");
    Verify(BehaviorPreferences.Load(root) ==
        (facingDefault with { WalkEnabled = true }),
        "older manual walking preferences migrate with default sprite facing");

    var directionalWalker = new AvatarWalkController();
    Verify(directionalWalker.Start(new Point(700, 180), -1, 200, 200,
        workArea, avatarWindow, 1000) &&
        directionalWalker.Direction == -1 &&
        !directionalWalker.EdgeLimited &&
        directionalWalker.Position(1500) == new Point(600, 180),
        "left movement reports direction without affecting distance");
    directionalWalker.Cancel();
    Verify(!directionalWalker.Active && directionalWalker.Direction == 0 &&
        !directionalWalker.EdgeLimited,
        "cancel clears stale direction and edge flags");
    Verify(directionalWalker.Start(new Point(850, 180), 1, 200, 200,
        workArea, avatarWindow, 2000) &&
        directionalWalker.Direction == 1 &&
        directionalWalker.EdgeLimited &&
        directionalWalker.Destination.X == 880 &&
        directionalWalker.Position(2150).X == 880,
        "edge-limited right movement exposes feedback without overshooting");
    directionalWalker.Cancel();
    // S11-D3B1: actual avatar position is repainted faster than walk.png
    // artwork, without accelerating the 12FPS native sprite sheet.
    Verify(AvatarWalkController.WalkRenderFps == 30 &&
        AnimationPolicy.Interval("balanced", "speaking",
            AvatarWalkController.WalkRenderFps, true) == 33 &&
        AnimationPolicy.Interval("eco", "speaking",
            AvatarWalkController.WalkRenderFps, true) == 166 &&
        AnimationPolicy.Interval("static", "speaking",
            AvatarWalkController.WalkRenderFps, true) == 0,
        "smooth walking repaints at 30FPS Balanced, capped Eco, and off Static");
    Verify(AvatarWalkController.TravelProgress(0.0) == 0.0 &&
        AvatarWalkController.TravelProgress(0.5) == 0.5 &&
        AvatarWalkController.TravelProgress(1.0) == 1.0 &&
        AvatarWalkController.TravelProgress(-1.0) == 0.0 &&
        AvatarWalkController.TravelProgress(7.0) == 1.0,
        "smoothed step keeps exact endpoints, midpoint, and bounded timing");
    Verify(AvatarWalkController.TravelProgress(0.1) > 0 &&
        AvatarWalkController.TravelProgress(0.1) < 0.1 &&
        AvatarWalkController.TravelProgress(0.9) > 0.9 &&
        AvatarWalkController.TravelProgress(0.9) < 1.0 &&
        Math.Abs(AvatarWalkController.TravelProgress(0.25) +
            AvatarWalkController.TravelProgress(0.75) - 1.0) < 0.00001,
        "walk accelerates and decelerates symmetrically without overshoot");
    var smoother = new AvatarWalkController();
    Verify(smoother.Start(new Point(100, 240), 1, 200, 200,
        workArea, avatarWindow, 10_000) &&
        smoother.DurationMs == 1000 &&
        smoother.Position(10_000) == new Point(100, 240) &&
        smoother.Position(10_100).X < 120 &&
        smoother.Position(10_500) == new Point(200, 240) &&
        smoother.Position(10_900).X > 280 &&
        smoother.Position(11_000) == new Point(300, 240),
        "smoothed movement preserves requested distance and average speed");
    smoother.Cancel();
    var slowWalk = new AvatarWalkController();
    Verify(slowWalk.Start(new Point(100, 240), 1, 400, 80,
        workArea, avatarWindow, 20_000) &&
        slowWalk.DurationMs == 5000 &&
        slowWalk.Position(20_150).X > 100 &&
        slowWalk.Position(20_300).X > slowWalk.Position(20_150).X &&
        slowWalk.Position(22_500).X == 300 &&
        slowWalk.Position(25_000).X == 500,
        "long slow steps cruise after brief acceleration, without a sluggish start");
    slowWalk.Cancel();
    Verify(AvatarWalkController.EnterOpacity(-100) == 0f &&
        AvatarWalkController.EnterOpacity(0) == 0f &&
        AvatarWalkController.EnterOpacity(
            AvatarWalkController.EnterMs / 2) == 0.5f &&
        AvatarWalkController.EnterOpacity(
            AvatarWalkController.EnterMs) == 1f &&
        AvatarWalkController.EnterOpacity(1000) == 1f,
        "short walk entry blend is deterministic and never overbright");
    Verify(AvatarWalkController.SettleMs <
            CapriDockTransition.ClassicMs &&
        AvatarWalkController.SettleOpacity(0) == 1f &&
        AvatarWalkController.SettleOpacity(
            AvatarWalkController.SettleMs / 2) == 0.5f &&
        AvatarWalkController.SettleOpacity(
            AvatarWalkController.SettleMs) == 0f,
        "short settle preserves full last walk frame then reaches idle cleanly");

    // S11-D3B2: rendering orientation follows the most recent accepted
    // movement, including during walk-to-idle and after the step has stopped.
    int lastFacing = -1; // Imported standing sprites are left-facing.
    Verify(!AvatarWalkController.FlipStanding(lastFacing) &&
        AvatarWalkController.FacingAfterWalk(lastFacing, 0) == -1,
        "initial Capri standing pose stays left facing without a walk");
    lastFacing = AvatarWalkController.FacingAfterWalk(lastFacing, 1);
    Verify(lastFacing == 1 && AvatarWalkController.FlipStanding(lastFacing),
        "right walk permanently mirrors the matching idle pose");
    // Ending, cancelling, and waiting do not send a new direction.
    Verify(AvatarWalkController.FacingAfterWalk(lastFacing, 0) == 1 &&
        AvatarWalkController.FacingAfterWalk(lastFacing, 7) == 1,
        "idle and invalid commands do not restore a stale left-facing pose");
    lastFacing = AvatarWalkController.FacingAfterWalk(lastFacing, -1);
    Verify(lastFacing == -1 &&
        !AvatarWalkController.FlipStanding(lastFacing),
        "left walk restores unmirrored original standing art");
    Verify(AvatarWalkController.FacingAfterWalk(0, 0) == -1 &&
        !AvatarWalkController.FlipStanding(0),
        "invalid initial facing safely falls back to unmirrored left");
    Verify(AvatarWalkController.FlipSprite(1, "left") &&
        !AvatarWalkController.FlipSprite(-1, "left") &&
        AvatarWalkController.FlipStanding(1) &&
        !AvatarWalkController.FlipStanding(-1),
        "native-left walking and standing match after both directional steps");


    // S11-D3C1: vertical motion and scene targeting are pure policies.
    var vertical = new AvatarWalkController();
    Verify(vertical.StartVertical(new Point(220, 350), -1, 150, 150,
        workArea, avatarWindow, 1000) &&
        vertical.Active && vertical.Vertical &&
        vertical.VerticalDirection == -1 && vertical.Direction == 0 &&
        vertical.Destination == new Point(220, 200) &&
        vertical.Position(1500) == new Point(220, 275) &&
        vertical.Position(2000) == new Point(220, 200),
        "manual up movement keeps X fixed and respects speed and distance");
    vertical.Cancel();
    Verify(!vertical.Active && !vertical.Vertical &&
        vertical.VerticalDirection == 0,
        "cancelling vertical movement clears the previous axis");
    Verify(vertical.StartVertical(new Point(220, 520), 1, 300, 150,
        workArea, avatarWindow, 2200) &&
        vertical.Destination == new Point(220, 590) &&
        vertical.EdgeLimited && vertical.DurationMs == 467,
        "manual down movement stops at monitor working-area bottom");
    vertical.Cancel();
    Verify(!vertical.StartVertical(new Point(220, 590), 1, 100, 150,
        workArea, avatarWindow, 3000) &&
        !vertical.StartVertical(new Point(220, 200), 0, 100, 150,
        workArea, avatarWindow, 3000) &&
        !vertical.Active,
        "vertical movement at screen edge or invalid direction fails closed");

    var sceneDefaults = BehaviorPreferences.Default;
    Verify(!sceneDefaults.SceneRandomEvents &&
        !sceneDefaults.SceneRandomTeleport &&
        !sceneDefaults.SceneWindowPerch &&
        sceneDefaults.SceneIntervalSeconds == 120,
        "random emotes, random teleport and window scanning default OFF");
    var scenePrefs = sceneDefaults with {
        SceneRandomEvents = true,
        SceneRandomTeleport = true,
        SceneWindowPerch = true,
        SceneIntervalSeconds = 75
    };
    Verify(scenePrefs.Valid && BehaviorPreferences.Save(root, scenePrefs) &&
        BehaviorPreferences.Load(root) == scenePrefs,
        "opt-in companion scene permissions and cadence survive restart");
    Verify(!BehaviorPreferences.Save(root,
        scenePrefs with { SceneIntervalSeconds = 2 }) &&
        BehaviorPreferences.Load(root) == scenePrefs,
        "interval below 30s cannot overwrite safe scene preferences");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"SceneRandomEvents\":\"true\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "scene random toggle rejects forged string values");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"SceneIntervalSeconds\":\"90\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "scene interval rejects forged numeric strings");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"WalkEnabled\":true,\"WalkSpeedPx\":220,\"WalkDistancePx\":180}");
    Verify(BehaviorPreferences.Load(root) ==
        (sceneDefaults with { WalkEnabled = true }),
        "old walking JSON migrates without starting random events");

    var monitorRect = new Rectangle(-1920, 0, 1920, 1080);
    var windowRect = new Rectangle(-1600, 390, 900, 420);
    Verify(CompanionScenePolicy.TryPlaceOnTop(windowRect, monitorRect,
        new Size(150, 210), 200, out var seatedAt) &&
        seatedAt.Y + CompanionScenePolicy.SeatYWithinAvatar(
            new Size(150, 210), 200) == windowRect.Top &&
        seatedAt.X >= monitorRect.Left &&
        seatedAt.X + 150 <= monitorRect.Right,
        "perch aligns the seated hip on a real window top on negative monitor");
    Verify(CompanionScenePolicy.TryPlaceOnTop(
        new Rectangle(-1600, 30, 900, 420), monitorRect,
        new Size(150, 210), 200, out var upperSeat) && upperSeat.Y < monitorRect.Top &&
        !CompanionScenePolicy.TryPlaceOnTop(
        new Rectangle(-1600, 390, 120, 420), monitorRect,
        new Size(150, 210), 200, out _),
        "perch allows partial upper overflow but rejects narrow ledges");
    Verify(CompanionScenePolicy.TryRandomPosition(
        new Rectangle(-1920, -100, 1920, 1080),
        new Size(150, 210), int.MaxValue, int.MaxValue,
        out var randomPos) &&
        randomPos == new Point(-150, 770),
        "random teleport target clamps to negative-coordinate monitor bounds");
    Verify(!CompanionScenePolicy.TryRandomPosition(
        new Rectangle(0, 0, 90, 90), new Size(150, 210),
        1, 1, out _),
        "random teleport rejects monitors too small for the avatar");

    Verify(CompanionScenePolicy.NextAmbientDelayMs(30, 0) == 22500 &&
        CompanionScenePolicy.NextAmbientDelayMs(360, 0) == 270000 &&
        CompanionScenePolicy.NextAmbientDelayMs(60, .5) == 60000,
        "ambient event delays remain bounded and deterministic");
    Verify(CompanionScenePolicy.SelectAmbient(.05, true, true) ==
            "glitch" &&
        CompanionScenePolicy.SelectAmbient(.25, true, true) == "dance" &&
        CompanionScenePolicy.SelectAmbient(.40, true, true) == "sleep" &&
        CompanionScenePolicy.SelectAmbient(.55, true, true) == "perch" &&
        CompanionScenePolicy.SelectAmbient(.7, true, true) == "laydown" &&
        CompanionScenePolicy.SelectAmbient(.9, true, true) == "teleport" &&
        CompanionScenePolicy.SelectAmbient(.9, true, false) == "laydown" &&
        CompanionScenePolicy.SelectAmbient(.9, false, false) == "glitch",
        "ambient selector only chooses explicitly allowed visual events");

    // S11-D3C2 — independent frequent glitch cadence and bounded
    // auto-motion. Settings must remain disabled for existing users.
    Verify(!sceneDefaults.SceneRandomEvents &&
        !sceneDefaults.SceneRandomMovement &&
        sceneDefaults.SceneIdleGlitchEnabled &&
        sceneDefaults.SceneIdleGlitchSeconds == 12 &&
        sceneDefaults.SceneMoveIntervalSeconds == 65,
        "random motion stays opt-in, and frequent glitch has a safe default");
    var randomConfig = sceneDefaults with {
        SceneRandomEvents = true,
        SceneIdleGlitchEnabled = true,
        SceneIdleGlitchSeconds = 9,
        SceneRandomMovement = true,
        SceneMoveIntervalSeconds = 45,
        SceneMoveMinDistance = 80,
        SceneMoveMaxDistance = 300,
        SceneMoveMinSpeed = 140,
        SceneMoveMaxSpeed = 440
    };
    Verify(randomConfig.Valid &&
        BehaviorPreferences.Save(root, randomConfig) &&
        BehaviorPreferences.Load(root) == randomConfig,
        "all random event settings serialize and migrate independently");
    Verify(!BehaviorPreferences.Save(root,
        randomConfig with { SceneIdleGlitchSeconds = 4 }) &&
        !BehaviorPreferences.Save(root,
        randomConfig with { SceneMoveIntervalSeconds = 9 }) &&
        !BehaviorPreferences.Save(root,
        randomConfig with { SceneMoveMinDistance = 350 }) &&
        !BehaviorPreferences.Save(root,
        randomConfig with { SceneMoveMinSpeed = 460 }) &&
        BehaviorPreferences.Load(root) == randomConfig,
        "out-of-range random cadence and reversed speed/distance bounds fail closed");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"SceneRandomMovement\":\"yes\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "random movement rejects forged boolean strings");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"SceneIdleGlitchSeconds\":2}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "glitch cadence rejects unsafe intervals");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"SceneMoveMinDistance\":300,\"SceneMoveMaxDistance\":100}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "invalid random step ranges cannot activate background movement");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"SceneRandomEvents\":true,\"SceneRandomTeleport\":false}");
    Verify(BehaviorPreferences.Load(root) ==
        (sceneDefaults with { SceneRandomEvents = true }),
        "older random settings migrate with no unapproved roaming");

    Verify(CompanionScenePolicy.NextGlitchDelayMs(12, 0) == 9600 &&
        CompanionScenePolicy.NextGlitchDelayMs(12, .5) == 12000 &&
        CompanionScenePolicy.NextGlitchDelayMs(12, 1) == 14400 &&
        CompanionScenePolicy.NextMoveDelayMs(60, .5) == 60000,
        "glitch and random move timers vary independently without negative delay");
    var leftAuto = CompanionScenePolicy.ChooseMove(0, 0, 0,
        60, 240, 120, 320);
    var rightAuto = CompanionScenePolicy.ChooseMove(1, 5, 20,
        60, 240, 120, 320);
    var upAuto = CompanionScenePolicy.ChooseMove(2, 300, 300,
        60, 240, 120, 320);
    var downAuto = CompanionScenePolicy.ChooseMove(3, 200, 200,
        60, 240, 120, 320);
    Verify(!leftAuto.Vertical && leftAuto.Direction == -1 &&
        leftAuto.DistancePx == 60 && leftAuto.SpeedPx == 120 &&
        !rightAuto.Vertical && rightAuto.Direction == 1 &&
        upAuto.Vertical && upAuto.Direction == -1 &&
        downAuto.Vertical && downAuto.Direction == 1,
        "random direction can choose all four axes with bounded parameters");
    var extremeAuto = CompanionScenePolicy.ChooseMove(
        int.MinValue, int.MinValue, int.MaxValue,
        180, 180, 220, 220);
    Verify(extremeAuto.DistancePx == 180 &&
        extremeAuto.SpeedPx == 220 &&
        extremeAuto.Direction is (-1 or 1),
        "random step bounds are stable for extreme integer samples");
    Verify(CompanionScenePolicy.NativeLeaveMs == 800 &&
        CompanionScenePolicy.NativeArriveMs == 934 &&
        CompanionScenePolicy.NativeTeleportMs == 1734 &&
        CompanionScenePolicy.TeleportPhase(0) == "leave" &&
        CompanionScenePolicy.TeleportPhase(799) == "leave" &&
        CompanionScenePolicy.TeleportPhase(800) == "arrive" &&
        CompanionScenePolicy.TeleportPhase(1733) == "arrive" &&
        CompanionScenePolicy.TeleportPhase(1734) == "done",
        "Capri leave/arrive use complete original frames with hidden warp between");

    // S11-D3C3 — user-configurable rest poses and true min/max random
    // delays. The older JSON may contain a 15-second max: preserve it.
    Verify(sceneDefaults.SceneMoveMinIntervalSeconds == 15 &&
        sceneDefaults.SceneSleepSeconds == 90 &&
        sceneDefaults.ScenePerchSeconds == 90 &&
        sceneDefaults.SceneLaydownSeconds == 75,
        "old settings inherit safe pose durations and random time floor");
    var nextSceneSettings = sceneDefaults with {
        SceneRandomEvents = true,
        SceneRandomMovement = true,
        SceneMoveMinIntervalSeconds = 25,
        SceneMoveIntervalSeconds = 90,
        SceneSleepSeconds = 30,
        ScenePerchSeconds = 150,
        SceneLaydownSeconds = 45
    };
    Verify(nextSceneSettings.Valid &&
        BehaviorPreferences.Save(root, nextSceneSettings) &&
        BehaviorPreferences.Load(root) == nextSceneSettings,
        "pose lifetimes and random time range persist across restart");
    Verify(!BehaviorPreferences.Save(root,
        nextSceneSettings with { SceneMoveMinIntervalSeconds = 91 }) &&
        !BehaviorPreferences.Save(root,
        nextSceneSettings with { SceneSleepSeconds = 601 }) &&
        !BehaviorPreferences.Save(root,
        nextSceneSettings with { ScenePerchSeconds = 4 }) &&
        !BehaviorPreferences.Save(root,
        nextSceneSettings with { SceneLaydownSeconds = 0 }) &&
        BehaviorPreferences.Load(root) == nextSceneSettings,
        "pose and randomized interval bounds reject invalid updates");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"SceneSleepSeconds\":\"100\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "forged pose duration text is rejected");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"SceneMoveMinIntervalSeconds\":90,\"SceneMoveIntervalSeconds\":15}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "reversed random walk delay range fails closed");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"SceneRandomEvents\":true,\"SceneMoveIntervalSeconds\":15}");
    Verify(BehaviorPreferences.Load(root) ==
        (sceneDefaults with { SceneRandomEvents = true,
            SceneMoveIntervalSeconds = 15 }),
        "prior valid 15-second random movement interval still migrates");

    Verify(CompanionScenePolicy.NextMoveDelayRangeMs(15, 90, 0) == 15000 &&
        CompanionScenePolicy.NextMoveDelayRangeMs(15, 90, 1) == 90000 &&
        CompanionScenePolicy.NextMoveDelayRangeMs(15, 90, .5) == 52500 &&
        CompanionScenePolicy.NextMoveDelayRangeMs(20, 20, .9) == 20000,
        "random movement chooses a bounded delay between editable min/max");
    Verify(CompanionScenePolicy.PoseDurationMs("sleep", 25, 40, 60) == 25000 &&
        CompanionScenePolicy.PoseDurationMs("perch", 25, 40, 60) == 40000 &&
        CompanionScenePolicy.PoseDurationMs("laydown", 25, 40, 60) == 60000 &&
        CompanionScenePolicy.PoseDurationMs("glitch", 25, 40, 60) == 0,
        "sleep/perch/lay lifetimes are independent, no artificial glitch duration");
    Verify(!CompanionScenePolicy.ShouldPlayArrive(true, true, true, "electric") &&
        CompanionScenePolicy.ShouldPlayArrive(false, true, true, "electric") &&
        !CompanionScenePolicy.ShouldPlayArrive(false, false, true, "electric") &&
        !CompanionScenePolicy.ShouldPlayArrive(false, true, false, "electric") &&
        !CompanionScenePolicy.ShouldPlayArrive(false, true, true, "off"),
        "ambient teleport never replays arrive; manual respects pose, FX and asset");
    Verify(CompanionScenePolicy.TeleportFrame(0, 360, 12, true) == 0 &&
        CompanionScenePolicy.TeleportFrame(179, 360, 12, true) == 11 &&
        CompanionScenePolicy.TeleportFrame(180, 360, 14, false) == 0 &&
        CompanionScenePolicy.TeleportFrame(359, 360, 14, false) == 13 &&
        CompanionScenePolicy.TeleportFrame(500, 360, 14, false) == 13,
        "native leave and arrive fit the exact configured 360ms recall FX");

    // S11-D3C4 — face direction follows the most recent drag delta,
    // while vertical dragging never turns the actor automatically.
    Verify(CompanionScenePolicy.FacingAfterHorizontalDrag(-1, 20) == 1 &&
        CompanionScenePolicy.FacingAfterHorizontalDrag(1, -20) == -1 &&
        CompanionScenePolicy.FacingAfterHorizontalDrag(1, 0) == 1 &&
        CompanionScenePolicy.FacingAfterHorizontalDrag(-1, 3) == -1 &&
        CompanionScenePolicy.FacingAfterHorizontalDrag(0, 0) == -1,
        "drag left-to-right faces right, right-to-left faces left, vertical preserves");
    var nearest = new[] {
        new Point(730, 220), new Point(130, 250), new Point(320, 830)
    };
    Verify(CompanionScenePolicy.NearestSurfaceIndex(
        new Point(140, 240), nearest) == 1 &&
        CompanionScenePolicy.NearestSurfaceIndex(
            new Point(700, 240), nearest) == 0 &&
        CompanionScenePolicy.NearestSurfaceIndex(
            Point.Empty, Array.Empty<Point>()) == -1,
        "window surface selection follows nearest valid destination, not Z order");
    Verify(CompanionScenePolicy.OutsideSafeArea(
            new Point(-1938, 100), new Size(110, 150),
            new Rectangle(-1920, 0, 1920, 1080)) &&
        !CompanionScenePolicy.OutsideSafeArea(
            new Point(-1900, 100), new Size(110, 150),
            new Rectangle(-1920, 0, 1920, 1080)) &&
        CompanionScenePolicy.OutsideSafeArea(
            new Point(-1900, 950), new Size(110, 150),
            new Rectangle(-1920, 0, 1920, 1080)),
        "dangle only triggers for a drag beyond the monitor safety tolerance");
    Verify(CompanionScenePolicy.PoseScale("perch") == 1f &&
        CompanionScenePolicy.PoseScale("perch_talk") ==
            CompanionScenePolicy.PoseScale("perch_glitch") &&
        CompanionScenePolicy.PoseScale("laydown") == 1f &&
        CompanionScenePolicy.PoseScale("laydown_glitch") ==
            CompanionScenePolicy.PoseScale("laydown") &&
        CompanionScenePolicy.PoseScale("sleep") == 1f &&
        CompanionScenePolicy.PoseScale("idle") == 1f,
        "all resting poses use the global native scale without event-specific shrinking");
    var nearLedge = new Rectangle(100, 410, 900, 300);
    Verify(CompanionScenePolicy.TryPlaceOnTop(nearLedge,
        new Rectangle(0, 0, 1920, 1080),
        new Size(160, 220), 200, out var leftLedge, 200) &&
        CompanionScenePolicy.TryPlaceOnTop(nearLedge,
        new Rectangle(0, 0, 1920, 1080),
        new Size(160, 220), 200, out var rightLedge, 900) &&
        leftLedge.X < rightLedge.X && leftLedge.Y == rightLedge.Y,
        "nearest window ledge anchor follows avatar X without moving off surface");
    var turning = BehaviorPreferences.Default with {
        SceneRandomTurn = true,
        SceneTurnIntervalSeconds = 15
    };
    Verify(!BehaviorPreferences.Default.SceneRandomTurn &&
        turning.Valid && BehaviorPreferences.Save(root, turning) &&
        BehaviorPreferences.Load(root) == turning,
        "random facing stays opt-in and its interval persists");
    Verify(!BehaviorPreferences.Save(root,
        turning with { SceneTurnIntervalSeconds = 9 }) &&
        BehaviorPreferences.Load(root) == turning,
        "unsafe random turn interval cannot overwrite valid settings");
    File.WriteAllText(BehaviorPreferences.PathFor(root),
        "{\"SceneRandomTurn\":\"true\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "forged random turn toggle is rejected");
    Verify(CompanionScenePolicy.NextTurnDelayMs(10, 0) == 8000 &&
        CompanionScenePolicy.NextTurnDelayMs(60, .5) == 60000 &&
        CompanionScenePolicy.NextTurnDelayMs(360, 1) == 432000,
        "random turn interval is bounded with independent ±20% jitter");

    // S11-D3C5: drag semantics switch into dangle WHILE held.
    Verify(CompanionScenePolicy.UseDangleWhileDragging("idle", 12, 0, false) &&
        CompanionScenePolicy.UseDangleWhileDragging("idle", 0, 16, false) &&
        !CompanionScenePolicy.UseDangleWhileDragging("idle", 2, 2, false) &&
        !CompanionScenePolicy.UseDangleWhileDragging("perch", 90, 2, false) &&
        !CompanionScenePolicy.UseDangleWhileDragging("laydown", 70, -35, false) &&
        CompanionScenePolicy.UseDangleWhileDragging("perch", 15, -42, false) &&
        CompanionScenePolicy.UseDangleWhileDragging("laydown", 12, -50, false) &&
        CompanionScenePolicy.UseDangleWhileDragging("perch", 50, 0, true),
        "idle drag immediately dangles, seated horizontal drag stays seated, upward lift dangles");
    var windowScreen = new Rectangle(0, 0, 1920, 1080);
    Verify(CompanionScenePolicy.EligibleWindow(
            new Rectangle(250, 190, 840, 540), windowScreen, false) &&
        CompanionScenePolicy.EligibleWindow(
            new Rectangle(250, 15, 840, 540), windowScreen, false) &&
        !CompanionScenePolicy.EligibleWindow(
            new Rectangle(0, 0, 1920, 1080), windowScreen, false) &&
        !CompanionScenePolicy.EligibleWindow(
            new Rectangle(250, 190, 840, 540), windowScreen, true),
        "window perches permit top-edge normal windows but reject maximized/fullscreen");
    Verify(CompanionScenePolicy.TryPlaceOnTop(
        new Rectangle(100, 175, 850, 500), windowScreen,
        new Size(160, 220), 200, out var lowerWindowSeat, 250) &&
        lowerWindowSeat.Y >= 0 &&
        lowerWindowSeat.Y + CompanionScenePolicy.SeatYWithinAvatar(
            new Size(160, 220), 200) == 175,
        "native-scale pose can seat on a normal window without requiring full standing headroom");

    // S11-D3C6 — taskbar is a body anchor, not a full-window clamp.
    var hangingActor = new Size(400, 330);
    var hangingScreen = new Rectangle(-1920, 0, 1920, 1080);
    int perchY = CompanionScenePolicy.TaskbarY(hangingScreen,
        1032, hangingActor, 320, false);
    int lieY = CompanionScenePolicy.TaskbarY(hangingScreen,
        1032, hangingActor, 320, true);
    Verify(perchY + hangingActor.Height > hangingScreen.Bottom &&
        lieY + hangingActor.Height > hangingScreen.Bottom &&
        perchY + CompanionScenePolicy.SeatYWithinAvatar(
            hangingActor, 320) == 1032 &&
        perchY < hangingScreen.Bottom - 48 &&
        lieY < hangingScreen.Bottom - 48,
        "taskbar body meets ledge, feet can hang beyond physical screen");
    Verify(CompanionScenePolicy.ClampDrag(
        new Point(-1500, perchY), hangingActor,
        hangingScreen, 320, true) == new Point(-1500, perchY) &&
        CompanionScenePolicy.ClampDrag(
            new Point(-1500, 5000), hangingActor,
            hangingScreen, 320, true).Y + 48 <= hangingScreen.Bottom &&
        CompanionScenePolicy.ClampDrag(
            new Point(-1500, 5000), hangingActor,
            hangingScreen, 320, false).Y == 750,
        "bottom overflow keeps visible body and never loses avatar or alters other packs");
    Verify(CompanionScenePolicy.PoseScale("dangle") == 1f &&
        CompanionScenePolicy.PoseScale("walk") == 1f &&
        CompanionScenePolicy.PoseScale("perch_glitch") == 1f &&
        CompanionScenePolicy.PoseScale("laydown_glitch") == 1f,
        "dangle, walk and pose variants retain original cell scale");
    var overflowArea = Rectangle.FromLTRB(hangingScreen.Left,
        hangingScreen.Top, hangingScreen.Right, hangingScreen.Bottom +
        CompanionScenePolicy.BottomOverflowAllowance(hangingActor, 320));
    var overhangWalker = new AvatarWalkController();
    Verify(overhangWalker.Start(new Point(-1500, perchY),
        1, 100, 200, overflowArea, hangingActor, 1000) &&
        overhangWalker.Destination.Y == perchY,
        "movement can start after a taskbar overhang without snapping to dock");

    // S11-D3C7 — same baseline, vertical walking facing and manual free edges.
    Verify(CompanionScenePolicy.EventTop("glitch", 400, 384, 384) ==
        CompanionScenePolicy.StandingTop(400, 384) &&
        CompanionScenePolicy.EventTop("walk", 330, 320, 384) ==
        CompanionScenePolicy.StandingTop(330, 320) &&
        CompanionScenePolicy.EventTop("laydown", 400, 384, 250) == 143,
        "upright glitch and walking use standing pivot; laydown stays on its native pivot");
    Verify(CompanionScenePolicy.FacingDuringDrag(-1) == -1 &&
        CompanionScenePolicy.FacingDuringDrag(1) == 1 &&
        AvatarWalkController.RenderFacing(-1, 0, true) == -1 &&
        AvatarWalkController.RenderFacing(1, 0, true) == 1 &&
        AvatarWalkController.RenderFacing(-1, 1, false) == 1,
        "drag and vertical walking retain facing; horizontal walk changes it");
    var freeScreen = new Rectangle(0, 0, 1920, 1080);
    var freeActor = new Size(400, 330);
    Verify(CompanionScenePolicy.FreeDrag(new Point(-220, -120),
        freeActor, freeScreen, 320) == new Point(-220, -120) &&
        CompanionScenePolicy.FreeDrag(new Point(2000, 200),
        freeActor, freeScreen, 320) == new Point(2000, 200) &&
        CompanionScenePolicy.FreeDrag(new Point(400, 4000),
        freeActor, freeScreen, 320).Y ==
            freeScreen.Bottom - freeActor.Height +
            CompanionScenePolicy.BottomOverflowAllowance(freeActor, 320),
        "manual Capri drag can cross left/right/top, retains bottom overflow limit");
    var freeWalker = new AvatarWalkController();
    Verify(freeWalker.Start(new Point(5, 100), -1, 150, 200,
        freeScreen, freeActor, 1000, freeEdges: true) &&
        freeWalker.Destination == new Point(-145, 100) &&
        freeWalker.Start(new Point(1510, 100), 1, 150, 200,
        freeScreen, freeActor, 2000, freeEdges: true) &&
        freeWalker.Destination == new Point(1660, 100) &&
        freeWalker.StartVertical(new Point(-100, 10), -1, 150, 200,
        freeScreen, freeActor, 3000, freeEdges: true) &&
        freeWalker.Destination == new Point(-100, -140) &&
        freeWalker.Vertical &&
        freeWalker.StartVertical(new Point(-100, -140), 1, 150, 200,
        freeScreen, freeActor, 4000, freeEdges: true) &&
        freeWalker.Destination == new Point(-100, 10),
        "manual walking crosses side/top limits and can return from offscreen");
    Verify(!freeWalker.Start(new Point(-100, 10), 1, 150, 200,
        freeScreen, freeActor, 5000),
        "automatic movement and other models retain default screen safety");

    // S11-D3C8: calibration remains local and each pose/ledge has
    // its own independent settings. Legacy JSON inherits native art scale.
    var calibrated = BehaviorPreferences.Default with {
        CapriPerchScale = 90, CapriLaydownScale = 120, CapriSleepScale = 80,
        CapriPerchTaskbarX = -10, CapriPerchTaskbarY = 22,
        CapriLaydownTaskbarX = 5, CapriLaydownTaskbarY = 30,
        CapriPerchWindowX = 16, CapriPerchWindowY = -12,
        CapriLaydownWindowX = -15, CapriLaydownWindowY = 38
    };
    Verify(calibrated.Valid && BehaviorPreferences.Save(root, calibrated) &&
        BehaviorPreferences.Load(root) == calibrated &&
        calibrated.CalibrationDiffers(BehaviorPreferences.Default),
        "independent Capri pose calibration persists");
    Verify(calibrated.PoseHeight("perch", 400) == 360 &&
        calibrated.PoseHeight("laydown", 400) == 480 &&
        calibrated.PoseHeight("sleep", 400) == 320 &&
        calibrated.PoseHeight("idle", 400) == 400,
        "resting pose scales do not change global standing size");
    Verify(calibrated.SurfaceOffset("perch", true) == new Point(-10, 22) &&
        calibrated.SurfaceOffset("laydown", true) == new Point(5, 30) &&
        calibrated.SurfaceOffset("perch", false) == new Point(16, -12) &&
        calibrated.SurfaceOffset("laydown", false) == new Point(-15, 38),
        "four surface pose calibrations remain independent");
    Verify(!BehaviorPreferences.Save(root, calibrated with { CapriSleepScale = 151 }) &&
        !BehaviorPreferences.Save(root, calibrated with { CapriPerchWindowY = -201 }) &&
        BehaviorPreferences.Load(root) == calibrated,
        "invalid calibration cannot overwrite valid local settings");
    File.WriteAllText(BehaviorPreferences.PathFor(root), "{\"SceneRandomEvents\":true}");
    var migratedCalibration = BehaviorPreferences.Load(root);
    Verify(migratedCalibration.SceneRandomEvents &&
        migratedCalibration.PosePercent("perch") == 100 &&
        migratedCalibration.PosePercent("sleep") == 100 &&
        migratedCalibration.SurfaceOffset("laydown", false) == Point.Empty,
        "old preferences migrate with native scale and zero offsets");
    File.WriteAllText(BehaviorPreferences.PathFor(root), "{\"CapriPerchScale\":\"90\"}");
    Verify(BehaviorPreferences.Load(root) == BehaviorPreferences.Default,
        "calibration JSON rejects forged numeric values");
    var dragLedge = new Rectangle(-800, 400, 600, 450);
    var calibrationActor = new Size(400, 330);
    Verify(CompanionScenePolicy.OnSupportedLedge(new Point(-850, 200),
            calibrationActor, dragLedge, 200, Point.Empty) &&
        CompanionScenePolicy.OnSupportedLedge(new Point(-450, 200),
            calibrationActor, dragLedge, 200, Point.Empty) &&
        !CompanionScenePolicy.OnSupportedLedge(new Point(-1050, 200),
            calibrationActor, dragLedge, 200, Point.Empty) &&
        !CompanionScenePolicy.OnSupportedLedge(new Point(-350, 200),
            calibrationActor, dragLedge, 200, Point.Empty) &&
        !CompanionScenePolicy.OnSupportedLedge(new Point(-850, 160),
            calibrationActor, dragLedge, 200, Point.Empty) &&
        !CompanionScenePolicy.OnSupportedLedge(new Point(-850, 240),
            calibrationActor, dragLedge, 200, Point.Empty),
        "seated drag remains supported along full ledge; all four exits detach");
    Verify(CompanionScenePolicy.TryPlaceOnTop(
        new Rectangle(400, 350, 250, 300), new Rectangle(0, 0, 1920, 1080),
        new Size(400, 330), 320, out var calibratedLedge, 625, anchorOnly: true) &&
        calibratedLedge.X + 200 == 625,
        "transparent canvas width no longer blocks a valid narrower ledge");
    var sceneV9 = calibrated with { CapriPerchWindowInset = 120, CapriLaydownWindowFacing = 2,
        SceneWeightSleep = 0, SceneLandingLaydown = 100, SceneMoveChance = 42 };
    Verify(BehaviorPreferences.Save(root, sceneV9) && BehaviorPreferences.Load(root) == sceneV9,
        "random weights, timer chance, margins and facing persist");
    Verify(!BehaviorPreferences.Save(root, sceneV9 with { SceneLandingLaydown = 101 }) &&
        !BehaviorPreferences.Save(root, sceneV9 with { CapriPerchWindowFacing = 6 }) &&
        BehaviorPreferences.Load(root) == sceneV9, "invalid weights and facing fail closed");
    Verify(CompanionScenePolicy.LedgeCenter(-800, -200, 100, 0) == -700 &&
        CompanionScenePolicy.LedgeCenter(-800, -200, 100, 1) == -300 &&
        CompanionScenePolicy.LedgeCenter(0, 200, 400, .5) == 100,
        "random ledge anchor respects inset including narrow and negative-coordinate windows");
    Verify(CompanionScenePolicy.RestFacing(1, -700, dragLedge, -1, .1) == 1 &&
        CompanionScenePolicy.RestFacing(2, -700, dragLedge, 1, .1) == -1 &&
        CompanionScenePolicy.RestFacing(3, -300, dragLedge, 1, .9) == -1 &&
        CompanionScenePolicy.RestFacing(4, -700, dragLedge, -1, .1) == 1,
        "window resting direction is independently configurable");
    Verify(CompanionScenePolicy.Weighted(0, ("sleep", 0), ("laydown", 100)) == "laydown" &&
        CompanionScenePolicy.Weighted(.999, ("idle", 0), ("sleep", 0)) == "idle" &&
        CompanionScenePolicy.Weighted(.1, ("idle", 20), ("sleep", 80)) == "idle" &&
        CompanionScenePolicy.Weighted(.2, ("idle", 20), ("sleep", 80)) == "sleep",
        "weights normalize eligible events and all zero selects idle");
    Verify(!CompanionScenePolicy.Chance(0, 0) && CompanionScenePolicy.Chance(100, .999) &&
        CompanionScenePolicy.Chance(42, .419) && !CompanionScenePolicy.Chance(42, .42),
        "independent event timer probabilities respect zero and one hundred");
    Verify(sceneV9.PoseHeight("wake", 400) == 400 && sceneV9.PoseHeight("sleep", 400) == 320,
        "wake uses global scale independently of sleep");
    var dropPrefs = sceneV9 with { CapriDropRestEnabled = false, CapriDropRestDelay = 5,
        CapriDropRestMode = 2 };
    Verify(BehaviorPreferences.Save(root, dropPrefs) && BehaviorPreferences.Load(root) == dropPrefs,
        "manual drop preferences persist");
    Verify(!BehaviorPreferences.Save(root, dropPrefs with { CapriDropRestDelay = 0 }) &&
        !BehaviorPreferences.Save(root, dropPrefs with { CapriDropRestMode = 3 }) &&
        BehaviorPreferences.Load(root) == dropPrefs, "invalid drop preferences fail closed");
    Verify(CompanionScenePolicy.DropLedgeDistance(dragLedge, -500, 410, new Point(-500, 500)) == 10 &&
        CompanionScenePolicy.DropLedgeDistance(dragLedge, -500, 600, new Point(-500, 401)) == 1 &&
        CompanionScenePolicy.DropLedgeDistance(dragLedge, -1000, 400, new Point(-500, 400)) == int.MaxValue &&
        CompanionScenePolicy.DropLedgeDistance(dragLedge, -500, 600, new Point(-500, 600)) == int.MaxValue,
        "drop detection accepts nearby body or pointer but rejects unrelated surfaces");
    Verify(!CompanionScenePolicy.DropReady(3000, 2999, Point.Empty, Point.Empty, true) &&
        CompanionScenePolicy.DropReady(3000, 3000, Point.Empty, Point.Empty, true) &&
        !CompanionScenePolicy.DropReady(3000, 3000, Point.Empty, new Point(1, 0), true),
        "hold dwell requires elapsed delay and unchanged origin");
    Verify(!CompanionScenePolicy.DropReady(3000, 4000, Point.Empty, Point.Empty, false),
        "releasing before hold rest prevents any delayed pose");
    Verify(CompanionScenePolicy.DropRestPose(0, true, true, .1) == "perch" &&
        CompanionScenePolicy.DropRestPose(0, true, true, .9) == "laydown" &&
        CompanionScenePolicy.DropRestPose(1, true, true, .9) == "perch" &&
        CompanionScenePolicy.DropRestPose(2, true, true, .1) == "laydown" &&
        CompanionScenePolicy.DropRestPose(2, true, false, .1) == "idle",
        "drop pose supports random, explicit and missing sprite modes");
    Verify(CompanionScenePolicy.EventTop("wake", 400, 384, 384) ==
        CompanionScenePolicy.StandingTop(400, 384) &&
        CompanionScenePolicy.EventTop("wake", 330, 320, 384) ==
        CompanionScenePolicy.StandingTop(330, 320), "wake shares standing pivot at multiple scales");
    Verify(CompanionScenePolicy.EffectiveTopmost(true, false) &&
        CompanionScenePolicy.EffectiveTopmost(true, true) &&
        !CompanionScenePolicy.EffectiveTopmost(false, false) &&
        !CompanionScenePolicy.EffectiveTopmost(false, true),
        "window rest never changes the requested topmost preference");
    Verify(CompanionScenePolicy.TryPlaceOnTop(new Rectangle(-1500, 0, 700, 500),
        monitorRect, new Size(400, 330), 320, out var topRest, -1000, anchorOnly: true) &&
        topRest.Y < monitorRect.Top && topRest.Y + 330 > monitorRect.Top,
        "top-edge window resting permits partially offscreen actor");
    var attachment = new Rectangle(200, 300, 800, 400);
    var anchorFraction = CompanionScenePolicy.RelativeLedgeAnchor(attachment, 400);
    Verify(anchorFraction == .25 &&
        CompanionScenePolicy.FollowLedgeCenter(new Rectangle(450, 350, 800, 400),
            windowScreen, anchorFraction, 0) == 650,
        "window movement preserves relative horizontal attachment");
    Verify(CompanionScenePolicy.FollowLedgeCenter(new Rectangle(200, 300, 1200, 400),
            windowScreen, anchorFraction, 0) == 500 &&
        CompanionScenePolicy.FollowLedgeCenter(new Rectangle(200, 300, 200, 400),
            windowScreen, anchorFraction, 160) == 280,
        "window resize keeps relative anchor and clamps to a usable margin");
    Verify(CompanionScenePolicy.FollowLedgeCenter(new Rectangle(-1800, 300, 800, 400),
            monitorRect, anchorFraction, 0) == -1600,
        "relative window attachment handles negative monitor coordinates");
    var restActor = new Rectangle(450, 150, 400, 330);
    var workForOcclusion = new Rectangle(0, 0, 1920, 1040);
    Verify(CompanionScenePolicy.CoversRestingAvatar(windowScreen, windowScreen,
            workForOcclusion, restActor, false) &&
        CompanionScenePolicy.CoversRestingAvatar(workForOcclusion, windowScreen,
            workForOcclusion, restActor, true),
        "foreground borderless fullscreen and maximized apps covering avatar are detected");
    Verify(!CompanionScenePolicy.CoversRestingAvatar(new Rectangle(400, 100, 600, 500),
            windowScreen, workForOcclusion, restActor, false) &&
        !CompanionScenePolicy.CoversRestingAvatar(monitorRect, windowScreen,
            workForOcclusion, restActor, true),
        "ordinary or other-monitor windows do not suppress resting avatar");
    Verify(!CompanionScenePolicy.CoversRestingAvatar(workForOcclusion, windowScreen,
            workForOcclusion, new Rectangle(400, 1045, 200, 30), true),
        "maximized app does not suppress avatar outside its coverage");
    var occlusionActor = new Rectangle(-500, 200, 300, 250);
    Verify(CompanionScenePolicy.LocalOcclusion(occlusionActor, new Rectangle(-400, 150, 400, 200))
        == new Rectangle(100, 0, 200, 150) &&
        CompanionScenePolicy.LocalOcclusion(occlusionActor, new Rectangle(-100, 200, 200, 250)).IsEmpty,
        "ordinary window overlaps are clipped in avatar-local coordinates");
    var clipArea = new Rectangle(0, 0, 300, 250);
    Verify(!CompanionScenePolicy.FullyCovered(clipArea, new[] { new Rectangle(0, 0, 150, 250) }) &&
        !CompanionScenePolicy.FullyCovered(clipArea, Array.Empty<Rectangle>()) &&
        CompanionScenePolicy.FullyCovered(clipArea, new[] {
            new Rectangle(0, 0, 150, 250), new Rectangle(150, 0, 150, 250) }),
        "multiple occluders cover their union without hiding uncovered areas");
    Verify(!CompanionScenePolicy.FullyCovered(clipArea, new[] {
        new Rectangle(0, 0, 145, 250), new Rectangle(155, 0, 145, 250) }),
        "visible gap between overlapping applications remains visible");
    var dimDock = DockPreferences.Default with { OpacityPercent = 90, DimOpacityPercent = 35 };
    Verify(dimDock.EffectiveOpacityPercent == 90 &&
        dimDock.ToggleDim().EffectiveOpacityPercent == 35 &&
        dimDock.ToggleDim().ToggleDim() == dimDock &&
        (dimDock with { DimOpacityPercent = 100, Dimmed = true }).EffectiveOpacityPercent == 90,
        "right grip changes between independent normal and reduced opacity");
    Verify(DockPreferences.Save(root, dimDock.ToggleDim()) &&
        DockPreferences.Load(root) == dimDock.ToggleDim(),
        "dock dim amount and active state persist independently");
    Verify(!DockPreferences.Save(root, dimDock with { DimOpacityPercent = 4 }) &&
        !DockPreferences.Save(root, dimDock with { DimOpacityPercent = 101 }) &&
        DockPreferences.Load(root) == dimDock.ToggleDim(),
        "dock rejects dim opacity below 5 or above 100");
    Verify((dimDock with { OpacityPercent=5,DimOpacityPercent=5 }).Valid &&
        !(dimDock with { OpacityPercent=4 }).Valid,"dock accepts 5 percent normal/dim opacity");
    Verify(dimDock.OnlyOpacityDiffers(dimDock.ToggleDim()) &&
        dimDock.OnlyOpacityDiffers(dimDock with { OpacityPercent = 80, DimOpacityPercent = 50 }) &&
        !dimDock.OnlyOpacityDiffers(dimDock with { X = 1, Y = 2 }) &&
        !dimDock.OnlyOpacityDiffers(dimDock with { ScalePercent = 120 }),
        "opacity-only changes are isolated from dock position and layout");

    // C16-G10.1: Capri-side Gesture data are display-only and must never
    // interpret untrusted process output as consent to control Windows.
    var g101StoppedJson =
        """{"phase":"stopped","reason":"emergency_f12","ready_for_gesture":false,"camera_may_be_active":true,"cursor_can_move_after_new_frame":false}""";
    var g101OffJson =
        """{"phase":"off","reason":"idle","ready_for_gesture":false,"camera_may_be_active":false,"cursor_can_move_after_new_frame":false}""";
    Verify(GestureStatusPolicy.TryParse(g101StoppedJson, out var stoppedView) &&
           stoppedView is not null &&
           stoppedView.Phase == "stopped" &&
           stoppedView.CameraMayBeActive &&
           stoppedView.Caption == "Gesture: dihentikan" &&
           GestureStatusPolicy.TryParse(g101OffJson, out var offView) &&
           offView is not null && !offView.CameraMayBeActive,
        "Gesture UI accepts sanitized STOPPED and confirmed OFF without hiding possible camera cleanup");
    Verify(!GestureStatusPolicy.TryParse(
            """{"phase":"moving","reason":"bounded_motion","ready_for_gesture":false,"camera_may_be_active":true,"cursor_can_move_after_new_frame":true}""",
            out _) &&
           !GestureStatusPolicy.TryParse(
            """{"phase":"stopped","reason":"PRIVATE WINDOW TITLE","ready_for_gesture":false,"camera_may_be_active":true,"cursor_can_move_after_new_frame":false}""",
            out _) &&
           !GestureStatusPolicy.TryParse(
            """{"phase":"off","reason":"idle","ready_for_gesture":false,"camera_may_be_active":false,"cursor_can_move_after_new_frame":false,"x":1200}""",
            out _),
        "Gesture UI rejects forged movement permission, private reasons, and additional coordinate fields");


    // G10.2 — Passive STATUS-ONLY line monitor. These inputs are literal
    // test strings, never subprocesses, cameras, user windows or mouse APIs.
    string G102Line(string phase, string reason, bool active, bool camera) =>
        GestureStatusStreamMonitor.Prefix +
        System.Text.Json.JsonSerializer.Serialize(new
        {
            phase,
            reason,
            ready_for_gesture = active,
            camera_may_be_active = camera,
            cursor_can_move_after_new_frame = active
        });
    var stream102 = new GestureStatusStreamMonitor();
    Verify(!stream102.TryConsume(
            G102Line("moving", "bounded_motion", true, true), out _) &&
           stream102.Current.Phase == "off",
        "Gesture display refuses active movement without a prior consented prearm event");
    Verify(stream102.TryConsume(
            G102Line("prearm", "waiting_stability", false, true), out _) &&
           stream102.TryConsume(
            G102Line("waiting_hand", "waiting_open_hand", false, true), out _) &&
           stream102.TryConsume(
            G102Line("armed", "anchor_ready", true, true), out _) &&
           stream102.TryConsume(
            G102Line("moving", "bounded_motion", true, true), out _) &&
           stream102.Current.Phase == "moving",
        "Gesture display projects exact ordered prearm -> hand -> armed -> moving lifecycle");
    Verify(!stream102.TryConsume(
            "INFO: [LiteRT] " + G102Line("stopped", "user_stop", false, true), out _) &&
           !stream102.TryConsume(
            G102Line("off", "idle", false, false), out _) &&
           stream102.Current.Phase == "moving",
        "Gesture display rejects noisy stdout and premature OFF while cursor may be moving");
    Verify(stream102.TryConsume(
            G102Line("paused", "tracking_paused", false, true), out _) &&
           stream102.TryConsume(
            G102Line("armed", "anchor_ready", true, true), out _) &&
           stream102.TryConsume(
            G102Line("stopped", "emergency_f12", false, true), out _) &&
           stream102.Current.CameraMayBeActive &&
           stream102.TryConsume(
            G102Line("off", "idle", false, false), out _) &&
           !stream102.Current.CameraMayBeActive,
        "Gesture display only reports camera OFF after STOPPED and confirmed cleanup event");
    var interrupted102 = new GestureStatusStreamMonitor();
    Verify(interrupted102.TryConsume(
            G102Line("prearm", "waiting_stability", false, true), out _) &&
           interrupted102.TransportEndedUnexpectedly().Phase == "stopped" &&
           interrupted102.Current.CameraMayBeActive &&
           interrupted102.Current.Reason == "operator_stop" &&
           !interrupted102.TryConsume(
             G102Line("off", "idle", false, false), out _),
        "Gesture interrupted transport freezes at STOPPED with camera uncertain, never falsely OFF");
    interrupted102.ResetAfterExplicitCleanup();
    Verify(interrupted102.Current.Phase == "off" &&
           !interrupted102.Current.CameraMayBeActive &&
           !interrupted102.TryConsume(
             G102Line("moving", "bounded_motion", true, true), out _),
        "Gesture display reset only by trusted owner cleanup and cannot silently rearm");
    var unsafe102 = new GestureStatusStreamMonitor();
    Verify(!unsafe102.TryConsume(
            G102Line("prearm", "private_cursor_1920", false, true), out _) &&
           !unsafe102.TryConsume(
            G102Line("prearm", "waiting_stability", true, true), out _) &&
           !unsafe102.TryConsume(
            G102Line("prearm", "waiting_stability", false, true) + "garbage", out _) &&
           unsafe102.Current.Phase == "off",
        "Gesture display rejects private reason, forged permission bit and trailing data");

    // C16-G15: Capri settings never authorize camera or PC input by
    // themselves. The smoke suite does not launch a child process.
    var gestureDefaults = CapriGesturePreferences.Default;
    Verify(gestureDefaults.Valid && gestureDefaults.Speed == "balanced" &&
           !gestureDefaults.LeftHoldEnabled &&
           !gestureDefaults.RightHoldEnabled && gestureDefaults.ScrollEnabled,
        "Capri gesture defaults are local and destructive holds are OFF");
    Verify(!(gestureDefaults with { CursorSensitivity = 151 }).Valid &&
           !(gestureDefaults with { ThumbDeadzonePercent = 9 }).Valid &&
           !(gestureDefaults with { ScrollUnits = 999 }).Valid &&
           !(gestureDefaults with { Speed = "unbounded" }).Valid,
        "gesture preferences reject out-of-bounds desktop input tuning");
    string gestureRoot = Path.Combine(root, "gesture-preferences");
    Directory.CreateDirectory(gestureRoot);
    var gestureSaved = gestureDefaults with {
        CursorSensitivity = 115, Smoothing = "smooth",
        ScrollSensitivity = 135, ThumbDeadzonePercent = 85,
        ScrollUnits = 360, LeftHoldEnabled = true
    };
    Verify(CapriGesturePreferences.Save(gestureRoot, gestureSaved) &&
           CapriGesturePreferences.Load(gestureRoot) == gestureSaved,
        "Capri gesture profile is roundtripped locally without consent");
    File.WriteAllText(CapriGesturePreferences.PathFor(gestureRoot),
        "{\"Speed\":\"fast\",\"Speed\":\"balanced\"}");
    Verify(CapriGesturePreferences.Load(gestureRoot) == gestureDefaults,
        "duplicate JSON preference keys fail safely to defaults");
    // C16-G21.5: a fixed, local-only hand landmark selection. No camera,
    // Win32, IPC, cloud or gesture session is started in these checks.
    Verify(gestureDefaults.CursorLandmark == 8 &&
           CapriGesturePreferences.CursorLandmarkChoices.SequenceEqual(
               new[] { 8, 6, 5, 9 }),
        "G21.5 default cursor anchor is index fingertip 8 with four safe choices");
    Verify(!(gestureDefaults with { CursorLandmark = 0 }).Valid &&
           !(gestureDefaults with { CursorLandmark = 7 }).Valid &&
           !(gestureDefaults with { CursorLandmark = 20 }).Valid &&
           (gestureDefaults with { CursorLandmark = 6 }).Valid &&
           (gestureDefaults with { CursorLandmark = 5 }).Valid &&
           (gestureDefaults with { CursorLandmark = 9 }).Valid,
        "G21.5 unknown cursor landmarks rejected while 5 6 8 9 are allowed");
    var g215SelectedAnchor = gestureSaved with { CursorLandmark = 6 };
    Verify(CapriGesturePreferences.Save(gestureRoot, g215SelectedAnchor) &&
           CapriGesturePreferences.Load(gestureRoot) == g215SelectedAnchor,
        "G21.5 selected PIP landmark persists with all existing preferences");
    var g215LegacyPrefs = System.Text.Json.Nodes.JsonNode.Parse(
        System.Text.Json.JsonSerializer.Serialize(gestureSaved))!.AsObject();
    g215LegacyPrefs.Remove(nameof(CapriGesturePreferences.CursorLandmark));
    string g215LegacyRaw = g215LegacyPrefs.ToJsonString();
    File.WriteAllText(CapriGesturePreferences.PathFor(gestureRoot),
                      g215LegacyRaw);
    Verify(CapriGesturePreferences.Load(gestureRoot) == gestureSaved &&
           CapriGesturePreferences.Load(gestureRoot).CursorLandmark == 8,
        "G21.5 legacy preference JSON without landmark migrates in memory to index tip");
    Verify(File.ReadAllText(CapriGesturePreferences.PathFor(gestureRoot)) ==
           g215LegacyRaw,
        "G21.5 legacy preference reading never silently rewrites JSON");
    var g215UnknownAnchor = gestureSaved with { CursorLandmark = 21 };
    File.WriteAllText(CapriGesturePreferences.PathFor(gestureRoot),
        System.Text.Json.JsonSerializer.Serialize(g215UnknownAnchor));
    Verify(CapriGesturePreferences.Load(gestureRoot) == gestureDefaults &&
           !CapriGesturePreferences.Save(gestureRoot, g215UnknownAnchor),
        "G21.5 unknown persisted cursor landmark fails closed");
    CapriGesturePreferences.Save(gestureRoot, gestureSaved);

    // C16-G22.2: fully configurable but BOUNDED rate controls.
    // These assertions touch temp JSON only; no real camera/native input.
    Verify(gestureDefaults.Valid &&
           gestureDefaults.ActionRateWindowSeconds == 10 &&
           gestureDefaults.ButtonActionLimit == 12 &&
           gestureDefaults.DragActionLimit == 4 &&
           gestureDefaults.ScrollActionLimit == 100,
        "G22.2 safe Capri defaults: 12 clicks/nav per 10s, 4 drags/30s, 100 scrolls/60s");
    Verify(CapriGesturePreferences.ActionRateWindowChoices.SequenceEqual(
               new[] { 5, 10, 15, 30 }) &&
           CapriGesturePreferences.ButtonActionLimitChoices.SequenceEqual(
               new[] { 6, 12, 20, 30 }) &&
           CapriGesturePreferences.DragActionLimitChoices.SequenceEqual(
               new[] { 2, 4, 6 }) &&
           CapriGesturePreferences.ScrollActionLimitChoices.SequenceEqual(
               new[] { 50, 100, 150 }),
        "G22.2 fixed configurable windows and limits are exposed, not unlimited");
    Verify(!(gestureDefaults with { ActionRateWindowSeconds = 0 }).Valid &&
           !(gestureDefaults with { ActionRateWindowSeconds = 60 }).Valid &&
           !(gestureDefaults with { ButtonActionLimit = 0 }).Valid &&
           !(gestureDefaults with { ButtonActionLimit = 999 }).Valid &&
           !(gestureDefaults with { DragActionLimit = 0 }).Valid &&
           !(gestureDefaults with { DragActionLimit = 8 }).Valid &&
           !(gestureDefaults with { ScrollActionLimit = 0 }).Valid &&
           !(gestureDefaults with { ScrollActionLimit = 500 }).Valid,
        "G22.2 invalid rate values and OFF/unlimited inputs fail closed");
    var g222Tight = gestureDefaults with {
        ActionRateWindowSeconds = 5,
        ButtonActionLimit = 6,
        DragActionLimit = 2,
        ScrollActionLimit = 50
    };
    Verify(g222Tight.Valid && gestureDefaults.Valid &&
           g222Tight.ButtonActionLimit < gestureDefaults.ButtonActionLimit &&
           g222Tight.ScrollActionLimit < gestureDefaults.ScrollActionLimit,
        "G22.2 strict lower safe rate settings are independently valid");

    var g222Custom = gestureSaved with {
        ActionRateWindowSeconds = 5,
        ButtonActionLimit = 30,
        DragActionLimit = 6,
        ScrollActionLimit = 150,
        CursorLandmark = 6,
    };
    Verify(g222Custom.Valid &&
           CapriGesturePreferences.Save(gestureRoot, g222Custom) &&
           CapriGesturePreferences.Load(gestureRoot) == g222Custom,
        "G22.2 rate controls persist locally with selected landmark and earlier tuning");
    var g222Legacy = System.Text.Json.Nodes.JsonNode.Parse(
        System.Text.Json.JsonSerializer.Serialize(gestureSaved))!.AsObject();
    foreach (string key in new[] {
        nameof(CapriGesturePreferences.ActionRateWindowSeconds),
        nameof(CapriGesturePreferences.ButtonActionLimit),
        nameof(CapriGesturePreferences.DragActionLimit),
        nameof(CapriGesturePreferences.ScrollActionLimit)
    }) g222Legacy.Remove(key);
    string g222LegacyRaw = g222Legacy.ToJsonString();
    File.WriteAllText(CapriGesturePreferences.PathFor(gestureRoot), g222LegacyRaw);
    Verify(CapriGesturePreferences.Load(gestureRoot) == gestureSaved &&
           CapriGesturePreferences.Load(gestureRoot).ActionRateWindowSeconds == 10 &&
           CapriGesturePreferences.Load(gestureRoot).ButtonActionLimit == 12,
        "G22.2 missing rate fields migrate in memory preserving old preferences");
    Verify(File.ReadAllText(CapriGesturePreferences.PathFor(gestureRoot)) ==
           g222LegacyRaw,
        "G22.2 reading old settings never silently rewrites saved JSON");
    var g222Invalid = gestureSaved with { ButtonActionLimit = 0 };
    File.WriteAllText(CapriGesturePreferences.PathFor(gestureRoot),
        System.Text.Json.JsonSerializer.Serialize(g222Invalid));
    Verify(CapriGesturePreferences.Load(gestureRoot) == gestureDefaults &&
           !CapriGesturePreferences.Save(gestureRoot, g222Invalid),
        "G22.2 stored disabled/unbounded quota is rejected without starting gesture");
    CapriGesturePreferences.Save(gestureRoot, gestureSaved);

    // C16-G22.3: optional per-session neutral/rearm finger selection.
    // These checks use temporary JSON only; no native input or camera.
    Verify(gestureDefaults.NeutralRearmPose == "cursor_move" &&
           gestureDefaults.Valid,
        "G22.3 default preserves existing all-Cursor-Move neutral rearm");
    Verify(CapriGesturePreferences.NeutralRearmPoseChoices.SequenceEqual(
               new[] { "cursor_move", "open_palm", "index_only",
                       "thumb_only", "middle_only", "ring_only",
                       "pinky_only" }),
        "G22.3 neutral selector lists only approved exact finger poses");
    Verify(CapriGesturePreferences.NeutralRearmPoseChoices.All(
               mode => (gestureDefaults with { NeutralRearmPose = mode }).Valid),
        "G22.3 every approved neutral pose passes strict preference validation");
    Verify(!(gestureDefaults with { NeutralRearmPose = "shaka" }).Valid &&
           !(gestureDefaults with { NeutralRearmPose = "" }).Valid &&
           !(gestureDefaults with { NeutralRearmPose = "cursor_only" }).Valid &&
           !(gestureDefaults with { NeutralRearmPose = "INDEX_ONLY" }).Valid,
        "G22.3 action poses, fallback and malformed neutral IDs fail closed");
    var g223Index = gestureSaved with { NeutralRearmPose = "index_only" };
    Verify(g223Index.Valid &&
           CapriGesturePreferences.Save(gestureRoot, g223Index) &&
           CapriGesturePreferences.Load(gestureRoot) == g223Index,
        "G22.3 explicit index-finger rearm persists with other settings");
    Verify(g223Index.CursorLandmark == gestureSaved.CursorLandmark &&
           g223Index.ButtonActionLimit == gestureSaved.ButtonActionLimit &&
           g223Index.ActionRateWindowSeconds == gestureSaved.ActionRateWindowSeconds &&
           g223Index.ScrollEnabled == gestureSaved.ScrollEnabled,
        "G22.3 rearm setting cannot silently modify cursor anchor or rate limits");
    var g223Legacy = System.Text.Json.Nodes.JsonNode.Parse(
        System.Text.Json.JsonSerializer.Serialize(gestureSaved))!.AsObject();
    g223Legacy.Remove(nameof(CapriGesturePreferences.NeutralRearmPose));
    string g223LegacyRaw = g223Legacy.ToJsonString();
    File.WriteAllText(CapriGesturePreferences.PathFor(gestureRoot), g223LegacyRaw);
    Verify(CapriGesturePreferences.Load(gestureRoot) == gestureSaved &&
           File.ReadAllText(CapriGesturePreferences.PathFor(gestureRoot)) ==
               g223LegacyRaw,
        "G22.3 legacy saved preference migrates in memory without disk rewrite");
    var g223Invalid = gestureSaved with { NeutralRearmPose = "left_click" };
    File.WriteAllText(CapriGesturePreferences.PathFor(gestureRoot),
        System.Text.Json.JsonSerializer.Serialize(g223Invalid));
    Verify(CapriGesturePreferences.Load(gestureRoot) == gestureDefaults &&
           !CapriGesturePreferences.Save(gestureRoot, g223Invalid),
        "G22.3 unknown persisted neutral gesture rejects without starting input");
    CapriGesturePreferences.Save(gestureRoot, gestureSaved);

    // C16-G22.4: Drag/Scroll period selector, safe JSON migration and
    // independent quotas. Only temporary local files; no real mouse.
    Verify(gestureDefaults.DragRateWindowSeconds == 30 &&
           gestureDefaults.ScrollRateWindowSeconds == 60 &&
           gestureDefaults.Valid,
        "G22.4 conservative legacy Drag/Scroll windows default 30s/60s");
    Verify(CapriGesturePreferences.DragRateWindowChoices.SequenceEqual(
               new[] { 10, 20, 30 }) &&
           CapriGesturePreferences.ScrollRateWindowChoices.SequenceEqual(
               new[] { 15, 30, 60 }),
        "G22.4 Drag/Scroll period presets are fixed safe allowlists");
    Verify(CapriGesturePreferences.DragRateWindowChoices.All(x =>
               (gestureDefaults with { DragRateWindowSeconds = x }).Valid) &&
           CapriGesturePreferences.ScrollRateWindowChoices.All(x =>
               (gestureDefaults with { ScrollRateWindowSeconds = x }).Valid),
        "G22.4 all configured shorter window presets pass validation");
    Verify(!(gestureDefaults with { DragRateWindowSeconds = 0 }).Valid &&
           !(gestureDefaults with { ScrollRateWindowSeconds = 0 }).Valid &&
           !(gestureDefaults with { DragRateWindowSeconds = 5 }).Valid &&
           !(gestureDefaults with { ScrollRateWindowSeconds = 5 }).Valid &&
           !(gestureDefaults with { DragRateWindowSeconds = 999 }).Valid &&
           !(gestureDefaults with { ScrollRateWindowSeconds = -1 }).Valid,
        "G22.4 OFF/unlimited/unrecognized period values fail closed");
    var g224Selected = gestureSaved with {
        ActionRateWindowSeconds = 5, ButtonActionLimit = 30,
        DragRateWindowSeconds = 10, DragActionLimit = 6,
        ScrollRateWindowSeconds = 15, ScrollActionLimit = 150,
        NeutralRearmPose = "index_only"
    };
    Verify(g224Selected.Valid &&
           CapriGesturePreferences.Save(gestureRoot, g224Selected) &&
           CapriGesturePreferences.Load(gestureRoot) == g224Selected,
        "G22.4 custom click/Drag/Scroll periods and index rearm roundtrip");
    Verify(g224Selected.CursorLandmark == gestureSaved.CursorLandmark &&
           g224Selected.ThumbDeadzonePercent == gestureSaved.ThumbDeadzonePercent &&
           g224Selected.Smoothing == gestureSaved.Smoothing,
        "G22.4 rate adjustments cannot reset cursor anchor or smoothing");
    var g224Legacy = System.Text.Json.Nodes.JsonNode.Parse(
        System.Text.Json.JsonSerializer.Serialize(gestureSaved))!.AsObject();
    g224Legacy.Remove(nameof(CapriGesturePreferences.DragRateWindowSeconds));
    g224Legacy.Remove(nameof(CapriGesturePreferences.ScrollRateWindowSeconds));
    string g224LegacyRaw = g224Legacy.ToJsonString();
    File.WriteAllText(CapriGesturePreferences.PathFor(gestureRoot),
        g224LegacyRaw);
    Verify(CapriGesturePreferences.Load(gestureRoot) == gestureSaved &&
           File.ReadAllText(CapriGesturePreferences.PathFor(gestureRoot)) ==
               g224LegacyRaw,
        "G22.4 old saved JSON migrates periods in memory without rewriting");
    var g224Invalid = gestureSaved with {
        DragRateWindowSeconds = 0
    };
    File.WriteAllText(CapriGesturePreferences.PathFor(gestureRoot),
        System.Text.Json.JsonSerializer.Serialize(g224Invalid));
    Verify(CapriGesturePreferences.Load(gestureRoot) == gestureDefaults &&
           !CapriGesturePreferences.Save(gestureRoot, g224Invalid),
        "G22.4 corrupted rate period cannot be loaded or saved as privileged input");
    CapriGesturePreferences.Save(gestureRoot, gestureSaved);

    // G23.3k: legacy settings never silently enable microphone capture.
    Verify(!CapriGesturePreferences.Default.HoldToTalkEnabled &&
           CapriGesturePreferences.Default.HoldToTalkPose == "pinky_only" &&
           CapriGesturePreferences.HoldToTalkPoseChoices.Length == 14 &&
           CapriGesturePreferences.HoldToTalkPoseChoices.Contains("shaka"),
        "G23.3k legacy Capri startup keeps gesture mic OFF");
    var legacyMic = System.Text.Json.Nodes.JsonNode.Parse(
        System.Text.Json.JsonSerializer.Serialize(gestureSaved))!.AsObject();
    legacyMic.Remove(nameof(CapriGesturePreferences.HoldToTalkEnabled));
    legacyMic.Remove(nameof(CapriGesturePreferences.HoldToTalkPose));
    var legacyMicRaw = legacyMic.ToJsonString();
    File.WriteAllText(CapriGesturePreferences.PathFor(gestureRoot), legacyMicRaw);
    Verify(CapriGesturePreferences.Load(gestureRoot) == gestureSaved &&
           File.ReadAllText(CapriGesturePreferences.PathFor(gestureRoot)) ==
               legacyMicRaw,
        "G23.3k old persisted gesture settings migrate without mic auto-enablement");
    var badMicPose = gestureSaved with { HoldToTalkPose = "open_palm" };
    Verify(!badMicPose.Valid &&
           !CapriGesturePreferences.Save(gestureRoot, badMicPose),
        "G23.3k neutral/open-palm cannot be chosen for gesture mic");
    CapriGesturePreferences.Save(gestureRoot, gestureSaved);

    // G22.4: strict allowlisted subprocess rate diagnostics. These strings
    // are synthetic and never launch Python or native input.
    Verify(CapriGestureProcess.ParseActiveRateStatus(
               "[C16-G224] ACTIVE_RATE CLICK/NAV 30/5s | DRAG 6/10s | " +
               "SCROLL 150/15s | NEUTRAL index_only") ==
               " · Rate C30/5s D6/10s S150/15s (index_only)",
        "G22.4 chosen ACTIVE_RATE values appear as fixed compact UI status");
    Verify(CapriGestureProcess.ParseActiveRateStatus(
               "[C16-G224] ACTIVE_RATE CLICK/NAV 12/10s | DRAG 4/30s | " +
               "SCROLL 100/60s | NEUTRAL cursor_move") ==
               " · Rate C12/10s D4/30s S100/60s (cursor_move)",
        "G22.4 default ACTIVE_RATE remains separate from saved input drafts");
    Verify(CapriGestureProcess.ParseActiveRateStatus(
               "[C16-G224] ACTIVE_RATE CLICK/NAV 999/5s | DRAG 6/10s | " +
               "SCROLL 150/15s | NEUTRAL index_only") == null &&
           CapriGestureProcess.ParseActiveRateStatus(
               "[C16-G224] ACTIVE_RATE CLICK/NAV 30/5s | DRAG 6/1s | " +
               "SCROLL 150/15s | NEUTRAL index_only") == null,
        "G22.4 unknown rate caps or unsafe windows never enter Capri status");
    Verify(CapriGestureProcess.ParseActiveRateStatus(
               "[C16-G224] ACTIVE_RATE CLICK/NAV 30/5s | DRAG 6/10s | " +
               "SCROLL 150/15s | NEUTRAL index_only; private=example") == null &&
           CapriGestureProcess.ParseActiveRateStatus(
               "[C16-G224] ACTIVE_RATE CLICK/NAV 30/5s | DRAG 6/10s | " +
               "SCROLL 150/15s | NEUTRAL shaka") == null,
        "G22.4 unsanctioned stdout suffix and action-pose neutral fail closed");
    Verify(CapriGestureProcess.ParseRateDenialStatus(
               "[C16-G224] TRUE_RATE_DENIAL mapped_action_rate_limit " +
               "ACTIVE QUOTA C 30/30@5s D 1/6@10s S 4/150@15s") ==
               " · BLOCKED CLICK/NAV 30/30",
        "G22.4 blocked Click/Nav status sourced only from real denial");
    Verify(CapriGestureProcess.ParseRateDenialStatus(
               "[C16-G224] TRUE_RATE_DENIAL mapped_drag_rate_limit " +
               "ACTIVE QUOTA C 12/30@5s D 6/6@10s S 4/150@15s") ==
               " · BLOCKED DRAG 6/6",
        "G22.4 true Drag cap denial is independently classified");
    Verify(CapriGestureProcess.ParseRateDenialStatus(
               "[C16-G224] TRUE_RATE_DENIAL mapped_scroll_rate_limit " +
               "ACTIVE QUOTA C 12/30@5s D 1/6@10s S 150/150@15s") ==
               " · BLOCKED SCROLL 150/150",
        "G22.4 true Scroll cap denial is independently classified");
    Verify(CapriGestureProcess.ParseRateDenialStatus(
               "[C16-G224] TRUE_RATE_DENIAL mapped_scroll_rate_limit " +
               "ACTIVE QUOTA C 12/30@5s D 1/6@10s S 151/150@15s") == null &&
           CapriGestureProcess.ParseRateDenialStatus(
               "[C16-G224] TRUE_RATE_DENIAL mapped_drag_rate_limit " +
               "ACTIVE QUOTA C 31/30@5s D 6/6@10s S 1/150@15s") == null,
        "G22.4 invalid consumed counts cannot be laundered into status");
    Verify(CapriGestureProcess.ParseRateDenialStatus(
               "[C16-G224] TRUE_RATE_DENIAL mapped_action_rate_limit " +
               "ACTIVE QUOTA C 30/30@5s D 1/6@10s S 4/150@15s private") == null &&
           CapriGestureProcess.ParseRateDenialStatus(
               "[C16-G224] TRUE_RATE_DENIAL arbitrary_error " +
               "ACTIVE QUOTA C 30/30@5s D 1/6@10s S 4/150@15s") == null,
        "G22.4 raw or unlisted subprocess messages are never forwarded");
    // C16-G23.0: pure Mic gesture-owner preflight. Every check is
    // offline/side-effect-free: NO real microphone, webcam or voice toggle.
    Guid g230Session = Guid.NewGuid();
    Guid g230Request = Guid.NewGuid();
    Guid g230OwnerToken = Guid.NewGuid();
    Guid g230OtherSession = Guid.NewGuid();
    Guid g230OtherToken = Guid.NewGuid();
    bool G230Ready(
        bool gestureConsent = true, bool micConsent = true,
        bool exactHold = true, int stableMs = 350,
        bool managed = true, bool capri = true, bool voiceReady = true,
        bool switching = false, bool studio = false,
        bool pendingGuiMic = false, bool pendingGestureMic = false,
        string? phase = "idle") =>
        CapriGestureMicOwnershipPolicy.CanPrepareStart(
            g230Session, g230Request, gestureConsent, micConsent,
            exactHold, stableMs, managed, capri, voiceReady,
            switching, studio, pendingGuiMic, pendingGestureMic, phase);
    Verify(G230Ready() &&
           CapriGestureMicOwnershipPolicy.MinStablePoseMilliseconds == 300,
        "G23.0 explicit dual-consented stable hold may only prepare a mic request");
    Verify(!G230Ready(gestureConsent: false) &&
           !G230Ready(micConsent: false) &&
           !G230Ready(exactHold: false),
        "G23.0 no inferred gesture/microphone permission or trigger-only Mic");
    Verify(!G230Ready(stableMs: 299) &&
           G230Ready(stableMs: 300) &&
           !G230Ready(stableMs: 15001),
        "G23.0 reject short jitter/invalid long dwell before Mic intent");
    Verify(!G230Ready(managed: false) &&
           !G230Ready(capri: false) &&
           !G230Ready(voiceReady: false),
        "G23.0 standalone/Satou/voice-not-ready cannot request Mic");
    Verify(!G230Ready(switching: true) &&
           !G230Ready(studio: true) &&
           !G230Ready(pendingGuiMic: true) &&
           !G230Ready(pendingGestureMic: true),
        "G23.0 switching, studio or pending GUI/gesture Mic blocks request");
    Verify(!G230Ready(phase: "recording") &&
           !G230Ready(phase: "confirming") &&
           !G230Ready(phase: "processing") &&
           !G230Ready(phase: "speaking") &&
           !G230Ready(phase: "unknown"),
        "G23.0 manual F9/pending STT/other voice phases never grant gesture Mic");
    Verify(!CapriGestureMicOwnershipPolicy.CanPrepareStart(
               Guid.Empty, g230Request, true, true, true, 300,
               true, true, true, false, false, false, false, "idle") &&
           !CapriGestureMicOwnershipPolicy.CanPrepareStart(
               g230Session, Guid.Empty, true, true, true, 300,
               true, true, true, false, false, false, false, "idle") &&
           !CapriGestureMicOwnershipPolicy.CanPrepareStart(
               g230Session, g230Session, true, true, true, 300,
               true, true, true, false, false, false, false, "idle"),
        "G23.0 session/request identifiers must exist and be distinct");
    var g230Owner = CapriGestureMicOwnershipPolicy.AcceptVoiceOwnerAck(
        g230Session, g230Request, g230Session, g230Request,
        g230OwnerToken, true, "recording", 1000);
    Verify(g230Owner is not null &&
           g230Owner.GestureSessionId == g230Session &&
           g230Owner.VoiceOwnerToken == g230OwnerToken,
        "G23.0 explicit matching authoritative voice ACK creates owner proof");
    Verify(CapriGestureMicOwnershipPolicy.AcceptVoiceOwnerAck(
               g230Session, g230Request, g230OtherSession, g230Request,
               g230OwnerToken, true, "recording", 1000) == null &&
           CapriGestureMicOwnershipPolicy.AcceptVoiceOwnerAck(
               g230Session, g230Request, g230Session, g230OtherSession,
               g230OwnerToken, true, "recording", 1000) == null &&
           CapriGestureMicOwnershipPolicy.AcceptVoiceOwnerAck(
               g230Session, g230Request, g230Session, g230Request,
               g230OwnerToken, false, "recording", 1000) == null,
        "G23.0 stale session/other request/rejected ACK cannot claim ownership");
    Verify(CapriGestureMicOwnershipPolicy.AcceptVoiceOwnerAck(
               g230Session, g230Request, g230Session, g230Request,
               Guid.Empty, true, "recording", 1000) == null &&
           CapriGestureMicOwnershipPolicy.AcceptVoiceOwnerAck(
               g230Session, g230Request, g230Session, g230Request,
               g230Session, true, "recording", 1000) == null &&
           CapriGestureMicOwnershipPolicy.AcceptVoiceOwnerAck(
               g230Session, g230Request, g230Session, g230Request,
               g230OwnerToken, true, "idle", 1000) == null,
        "G23.0 missing/reused owner token or wrong voice phase fails closed");
    Verify(CapriGestureMicOwnershipPolicy.OnPoseReleased(
               g230Owner, g230Session, g230OwnerToken, 1500,
               true, false, true, "recording") ==
               CapriGestureMicEndIntent.SubmitOwnerOnly &&
           CapriGestureMicOwnershipPolicy.OnPoseReleased(
               g230Owner, g230Session, g230OwnerToken, 1300,
               true, false, true, "recording") ==
               CapriGestureMicEndIntent.CancelOwnerOnly,
        "G23.0 release after 500ms submits; short capture only cancels own Mic");
    Verify(CapriGestureMicOwnershipPolicy.OnPoseReleased(
               g230Owner, g230Session, g230OwnerToken, 1600,
               false, true, true, "recording") ==
               CapriGestureMicEndIntent.CancelOwnerOnly &&
           CapriGestureMicOwnershipPolicy.OnPoseReleased(
               g230Owner, g230Session, g230OwnerToken, 1600,
               false, false, true, "recording") ==
               CapriGestureMicEndIntent.None,
        "G23.0 F12/STOP aborts gesture-owned Mic; holding pose does not repeat");
    Verify(CapriGestureMicOwnershipPolicy.OnPoseReleased(
               g230Owner, g230OtherSession, g230OwnerToken, 2000,
               true, false, true, "recording") ==
               CapriGestureMicEndIntent.None &&
           CapriGestureMicOwnershipPolicy.OnPoseReleased(
               g230Owner, g230Session, g230OtherToken, 2000,
               true, false, true, "recording") ==
               CapriGestureMicEndIntent.None,
        "G23.0 stale gesture or replaced VoiceEngine owner token never toggles Mic");
    Verify(CapriGestureMicOwnershipPolicy.OnPoseReleased(
               g230Owner, g230Session, g230OwnerToken, 2000,
               true, false, false, "recording") ==
               CapriGestureMicEndIntent.None &&
           CapriGestureMicOwnershipPolicy.OnPoseReleased(
               g230Owner, g230Session, g230OwnerToken, 2000,
               true, false, true, "idle") ==
               CapriGestureMicEndIntent.None &&
           CapriGestureMicOwnershipPolicy.OnPoseReleased(
               null, g230Session, g230OwnerToken, 2000,
               true, false, true, "recording") ==
               CapriGestureMicEndIntent.None,
        "G23.0 disconnected bridge, manual-ended phase and absent proof do nothing");
    Verify(!CapriGestureMappingPreferences.RuntimeActionIds.Contains(
               "capri_mic_hold", StringComparer.Ordinal) &&
           !CapriGestureMappingPreferences.ActionIds.Contains(
               "capri_mic_hold", StringComparer.Ordinal),
        "G23.3m Mic action removed from mapping UI and runtime; Gesture Control only");

    // C16-G23.1: proposed Mic IPC is a PARSER ONLY. No Mic, camera,
    // VoiceEngine, keyboard or actual gesture process is used here.
    string g231Session = g230Session.ToString("N");
    string g231Request = "gmic-" + g230Request.ToString("N");
    string g231StopRequest = "gmic-" + Guid.NewGuid().ToString("N");
    string g231Owner = "gown-" + g230OwnerToken.ToString("N");
    string G231Packet(string action, string owner = "", string? session = null,
                      string? requestId = null, string character = "capri") =>
        System.Text.Json.JsonSerializer.Serialize(new {
            version = 1, type = "gesture.mic.request",
            request_id = requestId ?? g231Request,
            payload = new {
                action, session_id = session ?? g231Session,
                owner_token = owner, character
            }
        });
    var g231Start = CapriGestureMicWirePolicy.ParseProposedRequest(
        G231Packet("start"));
    Verify(g231Start != null && g231Start.Action == "start" &&
           g231Start.SessionId == g231Session &&
           g231Start.RequestId == g231Request &&
           g231Start.OwnerToken == "",
        "G23.1 valid bounded start intent contains no owner token");
    var g231Submit = CapriGestureMicWirePolicy.ParseProposedRequest(
        G231Packet("submit", g231Owner, requestId: g231StopRequest));
    var g231Cancel = CapriGestureMicWirePolicy.ParseProposedRequest(
        G231Packet("cancel", g231Owner, requestId: g231StopRequest));
    Verify(g231Submit?.Action == "submit" &&
           g231Submit.OwnerToken == g231Owner &&
           g231Cancel?.Action == "cancel" &&
           g231Cancel.OwnerToken == g231Owner,
        "G23.1 submit/cancel require exact voice-owned token on local IPC");
    Verify(CapriGestureMicWirePolicy.ParseProposedRequest(
               G231Packet("start", g231Owner)) == null &&
           CapriGestureMicWirePolicy.ParseProposedRequest(
               G231Packet("submit")) == null &&
           CapriGestureMicWirePolicy.ParseProposedRequest(
               G231Packet("cancel")) == null,
        "G23.1 no owner on start and mandatory owner on submit/cancel");
    Verify(CapriGestureMicWirePolicy.ParseProposedRequest(
               G231Packet("start", session: "bad")) == null &&
           CapriGestureMicWirePolicy.ParseProposedRequest(
               G231Packet("start", requestId: "mic-legacy")) == null &&
           CapriGestureMicWirePolicy.ParseProposedRequest(
               G231Packet("submit", "gown-BAD")) == null,
        "G23.1 malformed session/request/owner cannot become Mic input");
    Verify(CapriGestureMicWirePolicy.ParseProposedRequest(
               G231Packet("start", character: "satou")) == null &&
           CapriGestureMicWirePolicy.ParseProposedRequest(
               G231Packet("toggle")) == null &&
           CapriGestureMicWirePolicy.ParseProposedRequest(
               G231Packet("tools.execute")) == null,
        "G23.1 wrong character and old toggle/tool verbs remain prohibited");
    var g231Original = G231Packet("start");
    Verify(CapriGestureMicWirePolicy.ParseProposedRequest(
               g231Original.Replace("\"version\":1",
                                   "\"version\":1,\"version\":1")) == null &&
           CapriGestureMicWirePolicy.ParseProposedRequest(
               g231Original.Replace("\"action\":\"start\"",
                                   "\"action\":\"start\",\"action\":\"cancel\"")) == null,
        "G23.1 duplicate JSON keys cannot override Mic owner checks");
    Verify(CapriGestureMicWirePolicy.ParseProposedRequest(
               g231Original.Replace("\"version\":1",
                                   "\"version\":true")) == null &&
           CapriGestureMicWirePolicy.ParseProposedRequest(
               g231Original.Replace("\"type\":\"gesture.mic.request\"",
                                   "\"type\":\"voice.control\"")) == null,
        "G23.1 wrong schema/version cannot piggyback GUI mic toggle");
    Verify(CapriGestureMicWirePolicy.ParseProposedRequest(
               g231Original.Replace("\"character\":\"capri\"",
                                   "\"character\":\"capri\",\"tool\":\"run\"")) == null &&
           CapriGestureMicWirePolicy.ParseProposedRequest(
               new string('x', 600)) == null &&
           CapriGestureMicWirePolicy.ParseProposedRequest(null) == null,
        "G23.1 unexpected keys and oversize packets fail closed");
    Verify(g231Start is not null &&
           CapriMicControlPolicy.MinToggleIntervalMilliseconds == 650 &&
           !CapriGestureMappingPreferences.RuntimeActionIds.Contains(
               "capri_mic_hold", StringComparer.Ordinal),
        "G23.1 IPC parser does not change existing F9 Mic or enable gesture PTT");
    Verify(CapriGestureMicWirePolicy.ParseProposedRequest("{}") == null &&
           CapriGestureMicWirePolicy.ParseProposedRequest("null") == null &&
           CapriGestureMicWirePolicy.ParseProposedRequest(
               g231Original + g231Original) == null,
        "G23.1 missing/concatenated packet never grants Mic ownership");

    Verify(SettingsPageRegistry.Visible("Capri Gesture", true) &&
           !SettingsPageRegistry.Visible("Capri Gesture", false) &&
           SettingsPageRegistry.Label("Capri Gesture") == "Gesture Control",
        "gesture page is Capri-exclusive with Night City navigation");
    // G19.1: pure Night City palm hand diagram geometry; no webcam, cursor
    // input, TTS or WinForms window is opened by these contract checks.
    Verify(CapriGestureDeadzoneGeometry.MinimumPercent == 10 &&
           CapriGestureDeadzoneGeometry.MaximumPercent == 200 &&
           CapriGestureDeadzoneGeometry.DefaultPercent == 100 &&
           CapriGestureDeadzoneGeometry.IsValid(10) &&
           CapriGestureDeadzoneGeometry.IsValid(100) &&
           CapriGestureDeadzoneGeometry.IsValid(200) &&
           !CapriGestureDeadzoneGeometry.IsValid(9) &&
           !CapriGestureDeadzoneGeometry.IsValid(201),
        "G19.1.3 schematic hand deadzone keeps 100 default and bounded 10–200");
    float visual60 = CapriGestureDeadzoneGeometry.WidthInPalmSpans(10);
    float visual100 = CapriGestureDeadzoneGeometry.WidthInPalmSpans(100);
    float visual140 = CapriGestureDeadzoneGeometry.WidthInPalmSpans(200);
    Verify(visual60 < visual100 && visual100 < visual140 &&
           Math.Abs(visual140 / visual60 - 200f / 10f) < .0001f,
        "G19.1 adjustable schematic cyan zone widens proportionally");
    var palmWrist = new PointF(156, 219);
    var palmMiddle = new PointF(156, 128);
    var zone60 = CapriGestureDeadzoneGeometry.Polygon(
        palmWrist, palmMiddle, 10);
    var zone140 = CapriGestureDeadzoneGeometry.Polygon(
        palmWrist, palmMiddle, 200);
    Verify(zone60.Length == 4 && zone140.Length == 4 &&
           Math.Abs(zone60[0].Y - zone140[0].Y) < .001f &&
           Math.Abs(zone60[2].Y - zone140[2].Y) < .001f &&
           Math.Abs(zone60[0].X - zone140[0].X) > 10f,
        "G19.1 palm zone changes width but keeps same depth/joint anchors");
    var rotatedZone = CapriGestureDeadzoneGeometry.Polygon(
        new PointF(200, 150), new PointF(290, 150), 100);
    Verify(rotatedZone.Length == 4 &&
           Math.Abs(rotatedZone[0].X - rotatedZone[1].X) < .001f &&
           Math.Abs(rotatedZone[0].Y - rotatedZone[1].Y) > 90f,
        "G19.1 palm axis geometry works on a rotated synthetic hand");
    Verify((gestureDefaults with { ThumbDeadzonePercent = 10 }).Valid &&
           (gestureDefaults with { ThumbDeadzonePercent = 200 }).Valid &&
           !(gestureDefaults with { ThumbDeadzonePercent = 9 }).Valid &&
           !(gestureDefaults with { ThumbDeadzonePercent = 201 }).Valid,
        "G19.1.3 horizontal preferences accept 10–200, reject outside range");
    var customDeadzone = gestureDefaults with { ThumbDeadzonePercent = 140 };
    Verify(CapriGesturePreferences.Save(gestureRoot, customDeadzone) &&
           CapriGesturePreferences.Load(gestureRoot) == customDeadzone,
        "G19.1 custom palm deadzone roundtrips with local preferences only");

    // G19.1.1: NET10 WinForms WFO1000 requires an explicit designer
    // serialization contract for every custom Control property.
    // The diagram's percent comes from runtime Settings, not the designer.
    var deadzoneProperty = typeof(CapriGestureDeadzonePreview).GetProperty(
        "DeadzonePercent",
        System.Reflection.BindingFlags.Instance |
        System.Reflection.BindingFlags.NonPublic);
    var deadzoneDesignerPolicy = deadzoneProperty is null ? null :
        Attribute.GetCustomAttribute(deadzoneProperty,
            typeof(System.ComponentModel.DesignerSerializationVisibilityAttribute))
        as System.ComponentModel.DesignerSerializationVisibilityAttribute;
    Verify(deadzoneDesignerPolicy?.Visibility ==
           System.ComponentModel.DesignerSerializationVisibility.Hidden,
        "G19.1.1 WFO1000: runtime-only thumb zone is never serialized by designer");

    // G19.1.2: vertical thumb deadzone is an independent, local-only
    // dimension. Geometry checks never need a real WinForms window.
    Verify(gestureDefaults.ThumbDeadzoneHeightPercent == 100 &&
           (gestureDefaults with { ThumbDeadzoneHeightPercent = 10 }).Valid &&
           (gestureDefaults with { ThumbDeadzoneHeightPercent = 200 }).Valid,
        "G19.1.3 vertical percent uses 100 legacy default and accepts 10–200");
    var shortDepth = CapriGestureDeadzoneGeometry.DepthRange(10);
    var normalDepth = CapriGestureDeadzoneGeometry.DepthRange(100);
    var tallDepth = CapriGestureDeadzoneGeometry.DepthRange(200);
    Verify(Math.Abs(normalDepth.Min - CapriGestureDeadzoneGeometry.DepthMin) < .0001f &&
           Math.Abs(normalDepth.Max - CapriGestureDeadzoneGeometry.DepthMax) < .0001f &&
           (shortDepth.Max - shortDepth.Min) < (normalDepth.Max - normalDepth.Min) &&
           (normalDepth.Max - normalDepth.Min) < (tallDepth.Max - tallDepth.Min),
        "G19.1.2 palm depth scales vertically around unchanged 100% baseline");
    var shortPalm = CapriGestureDeadzoneGeometry.Polygon(
        palmWrist, palmMiddle, 100, 10);
    var tallPalm = CapriGestureDeadzoneGeometry.Polygon(
        palmWrist, palmMiddle, 100, 200);
    Verify(Math.Abs(shortPalm[0].X - tallPalm[0].X) < .001f &&
           Math.Abs(shortPalm[1].X - tallPalm[1].X) < .001f &&
           Math.Abs(shortPalm[0].Y - tallPalm[0].Y) > 10f &&
           Math.Abs(shortPalm[2].Y - tallPalm[2].Y) > 10f,
        "G19.1.2 vertical size stretches cyan zone without changing width");
    var shortWidth = CapriGestureDeadzoneGeometry.Polygon(
        palmWrist, palmMiddle, 10, 110);
    var tallWidth = CapriGestureDeadzoneGeometry.Polygon(
        palmWrist, palmMiddle, 200, 110);
    Verify(Math.Abs(shortWidth[0].Y - tallWidth[0].Y) < .001f &&
           Math.Abs(shortWidth[2].Y - tallWidth[2].Y) < .001f &&
           Math.Abs(shortWidth[0].X - tallWidth[0].X) > 10f,
        "G19.1.2 horizontal tuning does not stretch vertical size");
    Verify(!(gestureDefaults with { ThumbDeadzoneHeightPercent = 9 }).Valid &&
           !(gestureDefaults with { ThumbDeadzoneHeightPercent = 201 }).Valid &&
           !CapriGestureDeadzoneGeometry.IsValid(9),
        "G19.1.2 invalid vertical settings fail closed");
    var customizedHeight = gestureDefaults with {
        ThumbDeadzonePercent = 85, ThumbDeadzoneHeightPercent = 135
    };
    Verify(CapriGesturePreferences.Save(gestureRoot, customizedHeight) &&
           CapriGesturePreferences.Load(gestureRoot) == customizedHeight,
        "G19.1.2 independent axes persist in Capri local JSON");
    var legacyProfile = System.Text.Json.Nodes.JsonNode.Parse(
        System.Text.Json.JsonSerializer.Serialize(
            gestureDefaults with { ThumbDeadzonePercent = 125 }))!.AsObject();
    legacyProfile.Remove(nameof(CapriGesturePreferences.ThumbDeadzoneHeightPercent));
    File.WriteAllText(CapriGesturePreferences.PathFor(gestureRoot),
                      legacyProfile.ToJsonString());
    var migrated = CapriGesturePreferences.Load(gestureRoot);
    Verify(migrated.ThumbDeadzonePercent == 125 &&
           migrated.ThumbDeadzoneHeightPercent == 100 && migrated.Valid,
        "G19.1.2 legacy horizontal-only JSON migrates without losing settings");
    CapriGesturePreferences.Save(gestureRoot, gestureSaved);
    var verticalDesignerProperty =
        typeof(CapriGestureDeadzonePreview).GetProperty(
            "DeadzoneHeightPercent",
            System.Reflection.BindingFlags.Instance |
            System.Reflection.BindingFlags.NonPublic);
    var verticalDesignerPolicy = verticalDesignerProperty is null ? null :
        Attribute.GetCustomAttribute(verticalDesignerProperty,
            typeof(System.ComponentModel.DesignerSerializationVisibilityAttribute))
        as System.ComponentModel.DesignerSerializationVisibilityAttribute;
    Verify(verticalDesignerPolicy?.Visibility ==
           System.ComponentModel.DesignerSerializationVisibility.Hidden,
        "G19.1.2 vertical runtime Control property is WFO1000 designer safe");

    // Extra G19.1.3 extremes: both axes are independently persisted.
    var extremeZonePrefs = gestureDefaults with {
        ThumbDeadzonePercent = 10, ThumbDeadzoneHeightPercent = 200
    };
    Verify(CapriGesturePreferences.Save(gestureRoot, extremeZonePrefs) &&
           CapriGesturePreferences.Load(gestureRoot) == extremeZonePrefs,
        "G19.1.3 10x200 local deadzone persists independently");
    var minHeightZone = CapriGestureDeadzoneGeometry.Polygon(
        palmWrist, palmMiddle, 200, 10);
    var maxHeightZone = CapriGestureDeadzoneGeometry.Polygon(
        palmWrist, palmMiddle, 200, 200);
    Verify(Math.Abs(minHeightZone[0].X - maxHeightZone[0].X) < .001f &&
           Math.Abs(minHeightZone[0].Y - maxHeightZone[0].Y) > 10f,
        "G19.1.3 extreme horizontal width does not change vertical scaling");
    CapriGesturePreferences.Save(gestureRoot, gestureSaved);

    // G19.4: session timer and hidden camera preview are never permissions.
    // Old local preferences keep safe 10-minute, preview-ON defaults.
    Verify(gestureDefaults.SessionMinutes == 10 &&
           gestureDefaults.PreviewEnabled,
        "G19.4 default duration 10min and camera preview ON");
    Verify(new[] { 0, 5, 10, 15, 30, 60 }.All(minutes =>
               (gestureDefaults with { SessionMinutes = minutes }).Valid),
        "G19.4 manual and five bounded durations validate");
    Verify(!(gestureDefaults with { SessionMinutes = -1 }).Valid &&
           !(gestureDefaults with { SessionMinutes = 1 }).Valid &&
           !(gestureDefaults with { SessionMinutes = 90 }).Valid,
        "G19.4 unknown duration cannot be used to start camera");
    var manualProfile = gestureDefaults with {
        SessionMinutes = 0, PreviewEnabled = false,
        CursorSensitivity = 125
    };
    Verify(CapriGesturePreferences.Save(gestureRoot, manualProfile) &&
           CapriGesturePreferences.Load(gestureRoot) == manualProfile,
        "G19.4 manual + preview OFF persists alongside existing tuning");
    var originalJson = System.Text.Json.Nodes.JsonNode.Parse(
        System.Text.Json.JsonSerializer.Serialize(
            gestureSaved with { CursorSensitivity = 130 }))!.AsObject();
    originalJson.Remove(nameof(CapriGesturePreferences.SessionMinutes));
    originalJson.Remove(nameof(CapriGesturePreferences.PreviewEnabled));
    File.WriteAllText(CapriGesturePreferences.PathFor(gestureRoot),
                      originalJson.ToJsonString());
    var backCompat = CapriGesturePreferences.Load(gestureRoot);
    Verify(backCompat.Valid && backCompat.CursorSensitivity == 130 &&
           backCompat.SessionMinutes == 10 && backCompat.PreviewEnabled,
        "G19.4 old JSON retains tuning and defaults timer/preview safely");
    Verify(CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=27 infer_ms=17 preview_ms=5 mode=minimized")
           is string perfLabel &&
           perfLabel.Contains("FPS 27") &&
           perfLabel.Contains("(minimized)"),
        "G19.4 Capri status parses numeric-only preview performance");
    Verify(CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=25 infer_ms=11 preview_ms=4 mode=hidden read_ms=17 read_peak_ms=63")
           is string cameraPerf && cameraPerf.Contains("Kamera 17ms") &&
           cameraPerf.Contains("peak 63ms") &&
           cameraPerf.Contains("(hidden)"),
        "G19.5 camera read timing is strictly numeric and shown even when preview hidden");
    Verify(CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=25 infer_ms=2 preview_ms=3 mode=shown read_ms=500 read_peak_ms=20")
           == null && CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=25 infer_ms=2 preview_ms=3 mode=shown read_ms=2")
           == null,
        "G19.5 malformed or impossible camera metrics never enter UI");
    Verify(CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=26 infer_ms=16 preview_ms=0 mode=minimized read_ms=19 read_peak_ms=65 drops=48")
           is string freshPerf && freshPerf.Contains("Frame drop 48") &&
           freshPerf.Contains("Kamera 19ms") &&
           freshPerf.Contains("(minimized)"),
        "G19.6 Capri UI parses bounded freshest-frame overwrite counts");
    Verify(CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=26 infer_ms=16 preview_ms=0 mode=shown read_ms=15 read_peak_ms=65 drops=9999999")
           == null &&
           CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=26 infer_ms=16 preview_ms=0 mode=shown drops=10")
           == null &&
           CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=26 infer_ms=16 preview_ms=0 mode=shown read_ms=15 read_peak_ms=65 drops=-2")
           == null,
        "G19.6 camera status rejects unbounded, incomplete and negative drop counters");
    Verify(CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=999 infer_ms=0 preview_ms=0 mode=shown")
           == null &&
           CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=25 infer_ms=2 preview_ms=3 mode=../../private")
           == null &&
           CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=25 infer_ms=2 preview_ms=3 mode=hidden;extra") 
           == null,
        "G19.4 never displays arbitrary child stdout as performance telemetry");
    CapriGesturePreferences.Save(gestureRoot, gestureSaved);

    // G24.3: preview display is separate from camera consent and avatar.
    // All smoke assertions are read-only or use isolated temporary JSON.
    Verify(CapriGesturePreferences.Default.PreviewMode == "shown" &&
           CapriGesturePreferences.Default.PreviewSize == "medium" &&
           CapriGesturePreferences.Default.PreviewPosition == "top_right" &&
           !CapriGesturePreferences.Default.PreviewTopMost,
        "G24.3 preview defaults show, medium, right/top and TopMost OFF");
    Verify(CapriGesturePreferences.PreviewModes.SequenceEqual(new[] {
               "shown", "hidden", "off" }) &&
           CapriGesturePreferences.PreviewSizes.SequenceEqual(new[] {
               "tiny", "small", "medium", "large" }) &&
           CapriGesturePreferences.PreviewPositions.SequenceEqual(new[] {
               "top_left", "top_right", "bottom_left", "bottom_right" }),
        "G24.3 strict 3 modes, 4 sizes, 4 corners");
    Verify((gestureDefaults with {
               PreviewEnabled = false, PreviewMode = "hidden",
               PreviewSize = "tiny", PreviewPosition = "bottom_left",
               PreviewTopMost = true
           }).Valid &&
           (gestureDefaults with {
               PreviewEnabled = false, PreviewMode = "off",
               PreviewSize = "large", PreviewPosition = "bottom_right"
           }).Valid,
        "G24.3 HIDE/OFF never change consent or input tuning");
    Verify(!(gestureDefaults with { PreviewMode = "fullscreen" }).Valid &&
           !(gestureDefaults with { PreviewSize = "huge" }).Valid &&
           !(gestureDefaults with { PreviewPosition = "0,0" }).Valid,
        "G24.3 reject unknown modes, dimensions and raw coordinates");
    Verify((gestureDefaults with { PreviewEnabled = false })
               .EffectivePreviewMode == "off" &&
           (gestureDefaults with {
               PreviewEnabled = false, PreviewMode = "hidden"
           }).EffectivePreviewMode == "hidden",
        "G24.3 old PreviewEnabled=false still means OFF, not HIDE");
    var g243Root = Path.Combine(root, "g243-preview-display-policy");
    var g243Prefs = gestureDefaults with {
        PreviewEnabled = false, PreviewMode = "hidden",
        PreviewSize = "small", PreviewPosition = "bottom_right",
        PreviewTopMost = true, ScrollSensitivity = 120
    };
    Verify(CapriGesturePreferences.Save(g243Root, g243Prefs) &&
           CapriGesturePreferences.Load(g243Root) == g243Prefs,
        "G24.3 five display options roundtrip with existing G15 tuning");
    var g243OldNode = System.Text.Json.Nodes.JsonNode.Parse(
        System.Text.Json.JsonSerializer.Serialize(gestureDefaults with {
            PreviewEnabled = false, ScrollSensitivity = 130
        }))!.AsObject();
    foreach (string key in new[] {
        "PreviewMode", "PreviewSize", "PreviewPosition", "PreviewTopMost"
    })
        g243OldNode.Remove(key);
    File.WriteAllText(CapriGesturePreferences.PathFor(g243Root),
        g243OldNode.ToJsonString());
    var g243Migrated = CapriGesturePreferences.Load(g243Root);
    Verify(g243Migrated.Valid && !g243Migrated.PreviewEnabled &&
           g243Migrated.PreviewMode == "off" &&
           g243Migrated.EffectivePreviewMode == "off" &&
           g243Migrated.ScrollSensitivity == 130,
        "G24.3 legacy OFF remains OFF and preserves the gesture settings");
    Verify(g243Migrated.PreviewSize == "medium" &&
           g243Migrated.PreviewPosition == "top_right" &&
           !g243Migrated.PreviewTopMost,
        "G24.3 legacy size/corner/TopMost absent defaults safely");
    Verify(CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=28 infer_ms=12 preview_ms=0 mode=off read_ms=14 read_peak_ms=23")
           is string offPreview && offPreview.Contains("(off)") &&
           offPreview.Contains("FPS 28") &&
           offPreview.Contains("Kamera 14ms"),
        "G24.3 OFF FPS and read timing remain visible for stutter comparison");
    Verify(CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=28 infer_ms=12 preview_ms=0 mode=hidden read_ms=14 read_peak_ms=23")
           is string hidePreview && hidePreview.Contains("(hidden)") &&
           CapriGestureProcess.ParsePerformanceStatus(
               "[C16-G194] perf fps=28 infer_ms=12 preview_ms=0 mode=off;code")
           == null,
        "G24.3 HIDE vs OFF bounded metrics without untrusted stdout");

    // G24.4: preview theme is cosmetic and session-frozen, not camera
    // consent, microphone, input access, or arbitrary user text.
    Verify(CapriGesturePreferences.Default.PreviewTheme == "night_city" &&
           CapriGesturePreferences.PreviewThemes.SequenceEqual(new[] {
               "night_city", "modern_black", "night_city_dock"
           }),
        "G24.5 three preview themes, original Night City default");
    Verify((gestureDefaults with {
               PreviewTheme = "night_city"
           }).Valid &&
           (gestureDefaults with {
               PreviewTheme = "modern_black"
           }).Valid,
        "G24.4 both preview theme IDs accepted");
    Verify(!(gestureDefaults with {
               PreviewTheme = "external_css"
           }).Valid &&
           !(gestureDefaults with {
               PreviewTheme = ""
           }).Valid,
        "G24.4 arbitrary theme names never reach camera child");
    var g244Root = Path.Combine(root, "g244-preview-theme-profile");
    var g244Prefs = gestureDefaults with {
        PreviewTheme = "modern_black",
        PreviewMode = "hidden",
        PreviewEnabled = false,
        PreviewSize = "tiny",
        PreviewPosition = "bottom_left",
        PreviewTopMost = true,
        ScrollSensitivity = 135,
        HoldToTalkEnabled = true,
        HoldToTalkPose = "ring_only"
    };
    Verify(CapriGesturePreferences.Save(g244Root, g244Prefs) &&
           CapriGesturePreferences.Load(g244Root) == g244Prefs,
        "G24.4 theme JSON roundtrip preserves preview and Mic Hold settings");
    var g244OldNode = System.Text.Json.Nodes.JsonNode.Parse(
        System.Text.Json.JsonSerializer.Serialize(g244Prefs))!.AsObject();
    g244OldNode.Remove("PreviewTheme");
    File.WriteAllText(CapriGesturePreferences.PathFor(g244Root),
        g244OldNode.ToJsonString());
    var g244Migrated = CapriGesturePreferences.Load(g244Root);
    Verify(g244Migrated.Valid &&
           g244Migrated.PreviewTheme == "night_city" &&
           g244Migrated.PreviewMode == "hidden" &&
           !g244Migrated.PreviewEnabled &&
           g244Migrated.PreviewSize == "tiny" &&
           g244Migrated.PreviewPosition == "bottom_left" &&
           g244Migrated.PreviewTopMost,
        "G24.4 missing legacy theme defaults in memory without resetting preview");
    Verify(g244Migrated.HoldToTalkEnabled &&
           g244Migrated.HoldToTalkPose == "ring_only" &&
           g244Migrated.ScrollSensitivity == 135 &&
           File.ReadAllText(CapriGesturePreferences.PathFor(g244Root))
               .Contains("PreviewTheme") == false,
        "G24.4 theme migration preserves old user file and Mic authorization");
    var g244InvalidPrefs = g244Prefs with { PreviewTheme = "cmd" };
    Verify(!CapriGesturePreferences.Save(g244Root, g244InvalidPrefs) &&
           CapriGesturePreferences.Load(g244Root).PreviewTheme == "night_city",
        "G24.4 invalid theme cannot overwrite saved preferences");
    Verify((gestureDefaults with {
               PreviewTheme = "modern_black",
               PreviewMode = "off",
               PreviewEnabled = false
           }).Valid &&
           (gestureDefaults with {
               PreviewTheme = "night_city",
               PreviewMode = "hidden",
               PreviewEnabled = false
           }).Valid,
        "G24.4 both skins valid while camera preview remains hidden/off");
    Verify((gestureDefaults with {
               PreviewTheme = "modern_black", PreviewSize = "large",
               PreviewPosition = "top_left", PreviewTopMost = false
           }).Valid &&
           (gestureDefaults with {
               PreviewTheme = "night_city", PreviewSize = "small",
               PreviewPosition = "bottom_right", PreviewTopMost = true
           }).Valid,
        "G24.4 theme independent from size, location and TopMost");

    Verify(CapriGestureConsentPolicy.SessionSummary(
               gestureDefaults with {
                   PreviewTheme = "modern_black", PreviewMode = "shown"
               }).Contains("Modern Black") &&
           CapriGestureConsentPolicy.SessionSummary(
               gestureDefaults with {
                   PreviewTheme = "night_city",
                   PreviewEnabled = false, PreviewMode = "hidden"
               }).Contains("Tersembunyi / HIDE") &&
           CapriGestureConsentPolicy.SessionSummary(
               gestureDefaults with {
                   PreviewTheme = "night_city",
                   PreviewEnabled = false, PreviewMode = "off"
               }).Contains("Tersembunyi / OFF"),
        "G24.4 consent popup distinguishes two skins and ON/HIDE/OFF");

    // G24.5: click-through cursor rate-hint is presentation ONLY.
    Verify(gestureDefaults.CursorFeedbackEnabled &&
           gestureDefaults.CursorFeedbackText == "Cooldown" &&
           gestureDefaults.CursorFeedbackFontTheme == "night_city" &&
           gestureDefaults.CursorFeedbackPosition == "auto",
        "G24.5 safe cursor hint defaults without new gesture permission");
    Verify((gestureDefaults with {
               PreviewTheme = "night_city_dock"
           }).Valid &&
           CapriGestureConsentPolicy.SessionSummary(gestureDefaults with {
               PreviewTheme = "night_city_dock"
           }).Contains("Night City / Dock"),
        "G24.5 third dock preview theme in preferences and consent");
    Verify(CapriGesturePreferences.ValidCursorFeedbackText("Cooldown") &&
           CapriGesturePreferences.ValidCursorFeedbackText("Tunggu 10s!") &&
           CapriGesturePreferences.ValidCursorFeedbackText("Rate-limit_1") &&
           !CapriGesturePreferences.ValidCursorFeedbackText("") &&
           !CapriGesturePreferences.ValidCursorFeedbackText(" hi") &&
           !CapriGesturePreferences.ValidCursorFeedbackText(new string('X', 25)) &&
           !CapriGesturePreferences.ValidCursorFeedbackText("<script>") &&
           !CapriGesturePreferences.ValidCursorFeedbackText("hi\\nworld"),
        "G24.5 custom label bounded, printable and not script-like");
    Verify(CapriGesturePreferences.CursorFeedbackFonts.All(f =>
               (gestureDefaults with { CursorFeedbackFontTheme = f }).Valid) &&
           !(gestureDefaults with {
               CursorFeedbackFontTheme = "inject"
           }).Valid,
        "G24.5 four allowlisted font themes");
    Verify(CapriGesturePreferences.CursorFeedbackPositions.All(p =>
               (gestureDefaults with { CursorFeedbackPosition = p }).Valid) &&
           !(gestureDefaults with {
               CursorFeedbackPosition = "fullscreen"
           }).Valid,
        "G24.5 five bounded cursor hint placements with auto as default");
    var g245Root = Path.Combine(root, "g245-cursor-label");
    var g245Prefs = gestureDefaults with {
        PreviewTheme = "night_city_dock",
        CursorFeedbackEnabled = true, CursorFeedbackText = "Rate Terbatas",
        CursorFeedbackFontTheme = "terminal",
        CursorFeedbackPosition = "left",
        PreviewMode = "off", PreviewEnabled = false,
        HoldToTalkEnabled = true, HoldToTalkPose = "pinky_only"
    };
    Verify(CapriGesturePreferences.Save(g245Root, g245Prefs) &&
           CapriGesturePreferences.Load(g245Root) == g245Prefs,
        "G24.5 cursor text/font/position and dock theme persist independently of preview off");
    var g245Legacy = System.Text.Json.Nodes.JsonNode.Parse(
        File.ReadAllText(CapriGesturePreferences.PathFor(g245Root)))!.AsObject();
    foreach (string key in new[] {
        "CursorFeedbackEnabled", "CursorFeedbackText",
        "CursorFeedbackFontTheme", "CursorFeedbackPosition"
    }) g245Legacy.Remove(key);
    File.WriteAllText(CapriGesturePreferences.PathFor(g245Root),
        g245Legacy.ToJsonString());
    var g245Migrated = CapriGesturePreferences.Load(g245Root);
    Verify(g245Migrated.Valid &&
           g245Migrated.CursorFeedbackEnabled &&
           g245Migrated.CursorFeedbackText == "Cooldown" &&
           g245Migrated.CursorFeedbackPosition == "auto" &&
           g245Migrated.CursorFeedbackFontTheme == "night_city" &&
           g245Migrated.PreviewTheme == "night_city_dock" &&
           g245Migrated.HoldToTalkEnabled,
        "G24.5 old JSON migrates in memory without losing dock theme and Mic preferences");
    Verify(!File.ReadAllText(CapriGesturePreferences.PathFor(g245Root))
               .Contains("CursorFeedbackText") &&
           !CapriGesturePreferences.Save(g245Root,
               g245Prefs with { CursorFeedbackText = "<unsafe>" }),
        "G24.5 legacy source unchanged by Load and invalid label not saved");
    var g245Work = new Rectangle(0, 0, 600, 400);
    var g245Size = new Size(130, 33);
    var g245Top = CapriGestureCursorFeedback.ChoosePosition(
        new Point(300, 200), g245Size, g245Work, "auto");
    var g245Bottom = CapriGestureCursorFeedback.ChoosePosition(
        new Point(300, 15), g245Size, g245Work, "auto");
    Verify(g245Top.Y < 200 && g245Bottom.Y > 15 &&
           g245Work.Contains(new Rectangle(g245Top, g245Size)) &&
           g245Work.Contains(new Rectangle(g245Bottom, g245Size)),
        "G24.5 adaptive placement starts above and falls below at top edge");
    var g245Left = CapriGestureCursorFeedback.ChoosePosition(
        new Point(500, 200), g245Size, g245Work, "left");
    var g245Right = CapriGestureCursorFeedback.ChoosePosition(
        new Point(25, 200), g245Size, g245Work, "right");
    Verify(g245Left.X < 500 && g245Right.X > 25,
        "G24.5 explicit left/right placement honors preferred side");
    var g245Negative = new Rectangle(-1920, 0, 1920, 1080);
    var g245Edge = CapriGestureCursorFeedback.ChoosePosition(
        new Point(-1916, 5), g245Size, g245Negative, "auto");
    Verify(g245Negative.Contains(new Rectangle(g245Edge, g245Size)),
        "G24.5 multi-monitor negative-coordinate feedback never escapes bounds");
    Verify((gestureDefaults with {
               CursorFeedbackEnabled = false,
               CursorFeedbackText = "Cooldown"
           }).Valid &&
           CapriGestureProcess.ParseRateDenialStatus(
               "[C16-G224] TRUE_RATE_DENIAL mapped_scroll_rate_limit ACTIVE QUOTA C 0/12@10s D 0/4@30s S 100/100@60s")
               is string trueRate && trueRate.Contains("BLOCKED SCROLL") &&
           CapriGestureProcess.ParseRateDenialStatus(
               "[C16-G224] mapped_cooldown") is null,
        "G24.5 only verified rate-limit status may trigger the visual-only overlay");

    Verify(!CapriGestureCursorFeedback.ShowVisualTest(
               gestureDefaults with { CursorFeedbackEnabled = false }) &&
           !CapriGestureCursorFeedback.ShowVisualTest(
               gestureDefaults with { CursorFeedbackText = "<unsafe>" }),
        "G24.5a visual-only cursor test refuses disabled and unsafe labels without creating a window");

    // G24.5b: cosmetic states never change input authority or permission.
    Verify(gestureDefaults.CursorFeedbackRearmText == "Rearm" &&
           gestureDefaults.CursorFeedbackHoldText == "Hold..." &&
           gestureDefaults.CursorFeedbackText == "Cooldown" &&
           gestureDefaults.CursorFeedbackRateText == "Rate Limit" &&
           gestureDefaults.CursorFeedbackHandoffText == "Handoff",
        "G24.5b five bounded state label defaults with legacy Cooldown preserved");
    Verify(CapriGestureCursorFeedback.TextForState(
               gestureDefaults, "rearm") == "Rearm" &&
           CapriGestureCursorFeedback.TextForState(
               gestureDefaults, "hold") == "Hold..." &&
           CapriGestureCursorFeedback.TextForState(
               gestureDefaults, "cooldown") == "Cooldown",
        "G24.5b waiting state label projections remain distinct");
    Verify(CapriGestureCursorFeedback.TextForState(
               gestureDefaults, "rate") == "Rate Limit" &&
           CapriGestureCursorFeedback.TextForState(
               gestureDefaults, "handoff") == "Handoff" &&
           CapriGestureCursorFeedback.TextForState(
               gestureDefaults, "clear") == null &&
           CapriGestureCursorFeedback.TextForState(
               gestureDefaults, "arbitrary") == null,
        "G24.5b fixed state mapping never renders untrusted state strings");
    Verify(new[] { "clear", "rearm", "hold", "cooldown", "rate",
                    "handoff" }.All(x =>
               CapriGestureProcess.ParseGestureStateFeedback(
                   "[C16-G245B] state=" + x) == x),
        "G24.5b exact six fixed local state markers parse");
    Verify(new[] {
               "[C16-G245B] state=unknown",
               "[C16-G245B] state=rate;start",
               " [C16-G245B] state=rate",
               "[C16-G245B] state=rate\\n",
               "[C16-G245B] state=RATE",
               "[C16-G245B] state=rate extra",
               "[C16-G23W] state=rearm",
               ""
           }.All(x => CapriGestureProcess.ParseGestureStateFeedback(x) == null) &&
           CapriGestureProcess.ParseGestureStateFeedback(null) == null,
        "G24.5b rejects arbitrary or malformed Python state output");
    var g245bRoot = Path.Combine(root, "g245b-cosmetic-state");
    var g245bPrefs = gestureDefaults with {
        CursorFeedbackText = "Tunggu",
        CursorFeedbackRearmText = "Siap Lagi",
        CursorFeedbackHoldText = "Tahan...",
        CursorFeedbackRateText = "Limit!",
        CursorFeedbackHandoffText = "Pause",
        PreviewTheme = "night_city_dock", PreviewMode = "hidden",
        PreviewEnabled = false,
        HoldToTalkEnabled = true, HoldToTalkPose = "pinky_only"
    };
    Verify(g245bPrefs.Valid &&
           CapriGesturePreferences.Save(g245bRoot, g245bPrefs) &&
           CapriGesturePreferences.Load(g245bRoot) == g245bPrefs,
        "G24.5b five custom texts save and load independent of camera HIDE/Mic");
    Verify(CapriGestureCursorFeedback.TextForState(
               g245bPrefs, "cooldown") == "Tunggu" &&
           CapriGestureCursorFeedback.TextForState(
               g245bPrefs, "rearm") == "Siap Lagi" &&
           CapriGestureCursorFeedback.TextForState(
               g245bPrefs, "rate") == "Limit!",
        "G24.5b custom labels resolve from the current user preferences");
    Verify(!(g245bPrefs with { CursorFeedbackRearmText = "" }).Valid &&
           !(g245bPrefs with { CursorFeedbackHoldText = "<script>" }).Valid &&
           !(g245bPrefs with { CursorFeedbackRateText = new string('X', 25) }).Valid &&
           !(g245bPrefs with { CursorFeedbackHandoffText = " " }).Valid,
        "G24.5b reject invalid custom state labels without changing input");
    var g245bJson = System.Text.Json.Nodes.JsonNode.Parse(
        File.ReadAllText(CapriGesturePreferences.PathFor(g245bRoot)))!.AsObject();
    foreach (string key in new[] {
        "CursorFeedbackRearmText", "CursorFeedbackHoldText",
        "CursorFeedbackRateText", "CursorFeedbackHandoffText"
    }) g245bJson.Remove(key);
    File.WriteAllText(CapriGesturePreferences.PathFor(g245bRoot),
        g245bJson.ToJsonString());
    var g245bOld = CapriGesturePreferences.Load(g245bRoot);
    Verify(g245bOld.Valid &&
           g245bOld.CursorFeedbackText == "Tunggu" &&
           g245bOld.CursorFeedbackRearmText == "Rearm" &&
           g245bOld.CursorFeedbackHoldText == "Hold..." &&
           g245bOld.CursorFeedbackRateText == "Rate Limit" &&
           g245bOld.CursorFeedbackHandoffText == "Handoff",
        "G24.5b old Cooldown text is retained and new missing labels migrate");
    Verify(g245bOld.HoldToTalkEnabled &&
           g245bOld.HoldToTalkPose == "pinky_only" &&
           g245bOld.PreviewTheme == "night_city_dock" &&
           g245bOld.EffectivePreviewMode == "hidden" &&
           !File.ReadAllText(CapriGesturePreferences.PathFor(g245bRoot))
                .Contains("CursorFeedbackRearmText"),
        "G24.5b old JSON is not rewritten and Mic/HIDE/theme remain intact");
    Verify(!CapriGestureCursorFeedback.ShowVisualTest(
               gestureDefaults, "clear") &&
           !CapriGestureCursorFeedback.ShowVisualTest(
               gestureDefaults, "run_shell") &&
           !CapriGestureCursorFeedback.ShowVisualTest(
               gestureDefaults with { CursorFeedbackEnabled = false },
               "hold"),
        "G24.5b invalid or disabled visual previews create no HWND");
    Verify((gestureDefaults with {
               PreviewMode = "off", PreviewEnabled = false,
               CursorFeedbackEnabled = true
           }).Valid &&
           (gestureDefaults with {
               PreviewMode = "hidden", PreviewEnabled = false,
               CursorFeedbackEnabled = false
           }).Valid,
        "G24.5b visual states independent from HIDE/OFF camera preview");

    // G19.2.4: UI display feed must survive one malformed JSON line.
    // All checks use synthetic strings, never user chats or microphone.
    bool packetAccepted = VisualVoicePacketGuard.TryParse(
        "{\"version\":1,\"type\":\"voice.phase\",\"payload\":{\"phase\":\"idle\"}}",
        out var parsedVoicePacket);
    Verify(packetAccepted && parsedVoicePacket != null &&
           parsedVoicePacket.RootElement.GetProperty("version").GetInt32() == 1,
        "G19.2.4 valid voice display packet parses in bounded guard");
    parsedVoicePacket?.Dispose();
    Verify(!VisualVoicePacketGuard.TryParse(
               "{\"version\":1,", out var corruptPacket) &&
           corruptPacket == null &&
           !VisualVoicePacketGuard.TryParse(
               "[]", out var arrayPacket) && arrayPacket == null,
        "G19.2.4 malformed or non-object JSON is safely rejected, not fatal");
    // Evaluate both calls independently: an out variable declared after
    // && is not definitely assigned if an earlier condition short-circuits.
    bool hugeRejected = !VisualVoicePacketGuard.TryParse(
        new string('x', 48001), out var hugePacket);
    bool resumedAccepted = VisualVoicePacketGuard.TryParse(
        "{\"version\":1}", out var resumedPacket);
    Verify(hugeRejected && hugePacket == null &&
           resumedAccepted && resumedPacket != null,
        "G19.2.4 bounded guard can parse valid packet after invalid input");
    resumedPacket?.Dispose();
    Verify(VisualVoicePacketGuard.IsRecoverablePacketError(
               new System.Text.Json.JsonException()) &&
           VisualVoicePacketGuard.IsRecoverablePacketError(
               new KeyNotFoundException()) &&
           !VisualVoicePacketGuard.IsRecoverablePacketError(
               new IOException()),
        "G19.2.4 malformed display packets are recoverable, I/O errors distinct");

    // G19.2.4.2: explicit single-close contract for each mapping popup.
    // Native WinForms MouseUp/Closed interleavings require owner visual QA;
    // this smoke checks the non-reentrant pure state transitions.
    var popupGate = new CapriMappingPopupCloseGate();
    Verify(!popupGate.IsClosed && popupGate.TryQueueClose(),
        "G19.2.4.2 first dropdown close request is queued exactly once");
    Verify(!popupGate.TryQueueClose() && !popupGate.IsClosed,
        "G19.2.4.2 duplicate close during mouse callback is ignored");
    popupGate.MarkClosed();
    Verify(popupGate.IsClosed && !popupGate.TryQueueClose(),
        "G19.2.4.2 close requests cannot revive a closed popup");
    var newPopupGate = new CapriMappingPopupCloseGate();
    Verify(newPopupGate.TryQueueClose() && !newPopupGate.IsClosed,
        "G19.2.4.2 reopening dropdown starts independent close state");

    // G19.2.2: pure monitor-aware placement for top-level mapping popup.
    // No actual HWND/camera/input is created by these checks.
    var pickerWork = new Rectangle(100, 40, 1200, 720);
    var pickerBelow = CapriMappingPopupPlacement.Place(
        new Rectangle(430, 240, 340, 30), pickerWork, 340, 300);
    Verify(pickerBelow == new Rectangle(430, 270, 340, 300),
        "G19.2.2 picker opens BELOW field when there is room");
    var pickerAbove = CapriMappingPopupPlacement.Place(
        new Rectangle(430, 680, 340, 30), pickerWork, 340, 300);
    Verify(pickerAbove == new Rectangle(430, 380, 340, 300),
        "G19.2.2 picker flips ABOVE field before screen bottom");
    var pickerRight = CapriMappingPopupPlacement.Place(
        new Rectangle(1180, 240, 340, 30), pickerWork, 340, 300);
    Verify(pickerRight.X == pickerWork.Right - pickerRight.Width &&
           pickerWork.Contains(pickerRight),
        "G19.2.2 picker clamps right edge within monitor working area");
    var pickerTightWork = new Rectangle(100, 40, 250, 180);
    var pickerTight = CapriMappingPopupPlacement.Place(
        new Rectangle(105, 100, 120, 32), pickerTightWork, 420, 320);
    Verify(pickerTight.Width == pickerTightWork.Width &&
           pickerTight.Height == pickerTightWork.Bottom - 132 &&
           pickerTightWork.Contains(pickerTight),
        "G19.2.2 picker shrinks and scrolls on cramped small monitors");
    var pickerSecondaryWork = new Rectangle(-1920, 0, 1920, 1040);
    var pickerSecondary = CapriMappingPopupPlacement.Place(
        new Rectangle(-1900, 850, 330, 30),
        pickerSecondaryWork, 360, 300);
    Verify(pickerSecondary.Y == 550 &&
           pickerSecondaryWork.Contains(pickerSecondary),
        "G19.2.2 picker supports secondary monitors with negative X");
    Verify(CapriMappingPopupPlacement.Place(
            Rectangle.Empty, Rectangle.Empty, 340, 300) ==
               Rectangle.Empty &&
           CapriMappingPopupPlacement.Place(
            Rectangle.Empty, pickerWork, -1, 300) ==
               Rectangle.Empty,
        "G19.2.2 picker placement rejects missing display or bad sizes");

    // G19.2: mapping is a SEPARATE Capri Night City sidebar page and
    // independent local-only draft JSON. No camera/input must ever start.
    Verify(SettingsPageRegistry.Visible("Capri Gesture Mapping", true) &&
           !SettingsPageRegistry.Visible("Capri Gesture Mapping", false) &&
           SettingsPageRegistry.Label("Capri Gesture Mapping") == "Gesture Mapping" &&
           SettingsPageRegistry.Group("Capri Gesture Mapping", true) ==
               "CAPRI AVATAR",
        "G19.2 Gesture Mapping has a separate Capri-only Night City navigation page");
    Verify(!CapriGestureMappingPreferences.RuntimeDispatcherEnabled &&
           CapriGestureMappingPreferences.CurrentVersion == 1,
        "G19.2 mapping draft cannot activate native mouse, Mic or keyboard");
    // G23.3l: mapping Capri Mic is a Hold-only DRAFT. A separate
    // explicit pose authorization is required at process launch.
    var mappedMicG233l = CapriGestureMappingPreferences.Default with {
        RuntimeEnabled = true,
        Poses = CapriGestureMappingPreferences.Default.Poses.Select(row =>
            row.PoseId == "shaka" ? row with {
                Enabled = true, ActionId = "capri_mic_hold",
                TriggerEnabled = false, HoldEnabled = true,
                MoveCursor = false
            } : row).ToList()
    };
    Verify(!mappedMicG233l.Valid && !mappedMicG233l.RuntimeSupported &&
           !CapriGestureMappingPreferences.ActionIds.Contains("capri_mic_hold"),
        "G23.3m Gesture Mapping cannot configure any Mic action");
    var invalidMicG233l = mappedMicG233l with {
        Poses = mappedMicG233l.Poses.Select(row => row.PoseId == "shaka"
            ? row with { MoveCursor = true } : row).ToList()
    };
    Verify(!invalidMicG233l.Valid,
        "G23.3m legacy Mic draft with cursor movement is invalid");
    var invalidTriggerMicG233l = mappedMicG233l with {
        Poses = mappedMicG233l.Poses.Select(row => row.PoseId == "shaka"
            ? row with { TriggerEnabled = true } : row).ToList()
    };
    Verify(!invalidTriggerMicG233l.Valid,
        "G23.3l microphone mapping strictly requires Hold-only");
    // C16-G22.1: all new navigation assertions are offline C# profile
    // contracts. No native SendInput, camera or foreground window is opened.
    // Invalid active nav rows must fail before Capri starts the gesture worker.
    var navDefaultsG221 = CapriGestureMappingPreferences.Default;
    Verify(navDefaultsG221.Poses.All(p =>
               p.ActionId is not ("forward" or "backward") || !p.Enabled) &&
           CapriGestureMappingPreferences.RuntimeActionIds.Contains("forward") &&
           CapriGestureMappingPreferences.RuntimeActionIds.Contains("backward"),
        "G22.1 Forward and Backward action IDs registered, never default active");
    var navForwardG221 = navDefaultsG221 with {
        RuntimeEnabled = true,
        Poses = navDefaultsG221.Poses.Select(p => p.PoseId == "shaka"
            ? p with { ActionId = "forward", Enabled = true,
                       TriggerEnabled = true, HoldEnabled = false,
                       MoveCursor = false, TriggerMs = 20, CooldownMs = 20 }
            : p).ToList()
    };
    Verify(navForwardG221.Valid && navForwardG221.RuntimeSupported,
        "G22.1 explicit forward Trigger-only no-cursor mapping passes C# validation");
    var navBackwardG221 = navForwardG221 with {
        Poses = navForwardG221.Poses.Select(p => p.PoseId == "shaka"
            ? p with { ActionId = "backward" } : p).ToList()
    };
    Verify(navBackwardG221.Valid && navBackwardG221.RuntimeSupported,
        "G22.1 backward uses the exact same restricted one-shot contract");
    var navHoldG221 = navForwardG221 with {
        Poses = navForwardG221.Poses.Select(p => p.PoseId == "shaka"
            ? p with { HoldEnabled = true } : p).ToList()
    };
    Verify(!navHoldG221.Valid && !navHoldG221.RuntimeSupported,
        "G22.1 navigation Hold forbidden even with Trigger enabled");
    var navCursorG221 = navBackwardG221 with {
        Poses = navBackwardG221.Poses.Select(p => p.PoseId == "shaka"
            ? p with { MoveCursor = true } : p).ToList()
    };
    Verify(!navCursorG221.Valid && !navCursorG221.RuntimeSupported,
        "G22.1 navigation cannot move the Windows cursor");
    var navNoTriggerG221 = navForwardG221 with {
        Poses = navForwardG221.Poses.Select(p => p.PoseId == "shaka"
            ? p with { TriggerEnabled = false, HoldEnabled = true } : p).ToList()
    };
    Verify(!navNoTriggerG221.Valid && !navNoTriggerG221.RuntimeSupported,
        "G22.1 navigation requires Trigger-only and rejects Hold-only");
    var navDisabledDraftG221 = navDefaultsG221 with {
        Poses = navDefaultsG221.Poses.Select(p => p.PoseId == "shaka"
            ? p with { ActionId = "forward", Enabled = false,
                       TriggerEnabled = false, HoldEnabled = true }
            : p).ToList()
    };
    Verify(navDisabledDraftG221.Valid && navDisabledDraftG221.RuntimeSupported,
        "G22.1 prior disabled navigation drafts remain editable without privilege");
    var navKeyboardG221 = navForwardG221 with {
        Poses = navForwardG221.Poses.Select(p => p.PoseId == "shaka"
            ? p with { ActionId = "keyboard_slot_1" } : p).ToList()
    };
    var navMicG221 = navForwardG221 with {
        Poses = navForwardG221.Poses.Select(p => p.PoseId == "shaka"
            ? p with { ActionId = "capri_mic_hold" } : p).ToList()
    };
    Verify(!navKeyboardG221.RuntimeSupported && !navMicG221.RuntimeSupported,
        "G24.2 unconfigured keyboard and unconsented Mic cannot start via navigation mapping");
    string navRootG221 = Path.Combine(root, "g221-forward-profile");
    Verify(CapriGestureMappingPreferences.Save(navRootG221, navForwardG221) &&
           CapriGestureMappingPreferences.TryLoad(
               navRootG221, out var navLoadedG221) &&
           navLoadedG221.RuntimeEnabled &&
           navLoadedG221.Poses.SequenceEqual(navForwardG221.Poses) &&
           navLoadedG221.RuntimeSupported,
        "G22.1 explicit Save roundtrips valid forward mapping without legacy reset");
    bool navSnapshotG221 = false;
    if (CapriGestureProcess.TryBuildMappingSnapshot(
            navRootG221, out var navEncodedG221, out var navErrorG221)
            && navEncodedG221 != null && navErrorG221.Length == 0)
    {
        using var navDocG221 = System.Text.Json.JsonDocument.Parse(
            Convert.FromBase64String(navEncodedG221));
        foreach (var rowG221 in navDocG221.RootElement.GetProperty("Poses").EnumerateArray())
        {
            if (rowG221.GetProperty("PoseId").GetString() == "shaka" &&
                rowG221.GetProperty("ActionId").GetString() == "forward" &&
                rowG221.GetProperty("TriggerEnabled").GetBoolean() &&
                !rowG221.GetProperty("HoldEnabled").GetBoolean() &&
                !rowG221.GetProperty("MoveCursor").GetBoolean())
            {
                navSnapshotG221 = true;
                break;
            }
        }
    }
    Verify(navSnapshotG221,
        "G22.1 approved next-session snapshot contains only explicit forward Trigger");
    var mappingDefaults = CapriGestureMappingPreferences.Default;
    Verify(mappingDefaults.Valid &&
           mappingDefaults.Poses.Count == 17 &&
           CapriGestureMappingPreferences.PoseIds.Length == 17 &&
           CapriGestureMappingPreferences.ActionIds.Length ==
               CapriGestureMappingPreferences.ActionNames.Length,
        "G21.3 expanded emoji pose catalog initializes with 17 safe rows");
    // G21.3: no live WinForms, no native gesture session, no user files.
    // Verify canonical emoji labels, exact legacy ID order and safe
    // in-memory expansion of older schema-v1 13-row files.
    Verify(CapriGestureMappingPreferences.PoseIds.Length == 17 &&
           CapriGestureMappingPreferences.PoseNames.Length == 17 &&
           CapriGestureMappingPreferences.LegacyPoseIds.Length == 13 &&
           CapriGestureMappingPreferences.AddedPoseIds.Length == 4 &&
           CapriGestureMappingPreferences.LegacyPoseIds.SequenceEqual(
               CapriGestureMappingPreferences.PoseIds.Take(13)),
        "G21.3 canonical 17 pose IDs preserve all original 13 array indices");
    Verify(CapriGestureMappingPreferences.PoseNames.All(
               name => !string.IsNullOrEmpty(name) && name[0] > 127) &&
           CapriGestureMappingPreferences.PoseNames[13].Contains("Jari tengah") &&
           CapriGestureMappingPreferences.PoseNames[14].Contains("Jari kelingking") &&
           CapriGestureMappingPreferences.PoseNames[15].Contains(
               "Jempol + telunjuk + tengah") &&
           CapriGestureMappingPreferences.PoseNames[16].Contains(
               "Telunjuk + tengah + manis"),
        "G21.3 all Settings pose labels have emoji with exact new finger names");
    Verify(CapriGestureMappingPreferences.AddedPoseIds.All(
               id => mappingDefaults.Poses.Any(
                   p => p.PoseId == id && p.ActionId == "none" &&
                        !p.Enabled && !p.MoveCursor)),
        "G21.3 newly introduced poses default OFF with no OS action");

    var g213Root = Path.Combine(root, "g213-legacy-profile");
    var g213File = CapriGestureMappingPreferences.PathFor(g213Root);
    Directory.CreateDirectory(Path.GetDirectoryName(g213File)!);
    var g213Legacy = mappingDefaults with {
        RuntimeEnabled = true,
        Poses = mappingDefaults.Poses.Take(13).Select(p =>
            p.PoseId == "shaka"
                ? p with {
                    Enabled = true, ActionId = "left_click",
                    TriggerMs = 650, CooldownMs = 700
                }
                : p).ToList()
    };
    var g213Raw = System.Text.Json.JsonSerializer.Serialize(g213Legacy);
    File.WriteAllText(g213File, g213Raw);
    bool g213OldLoaded = CapriGestureMappingPreferences.TryLoad(
        g213Root, out var g213Expanded);
    Verify(g213OldLoaded && g213Expanded.Valid &&
           g213Expanded.SchemaVersion == 1 && g213Expanded.RuntimeEnabled &&
           g213Expanded.Poses.Count == 17 &&
           g213Expanded.Poses.Find(p => p.PoseId == "shaka") is {
               Enabled: true, ActionId: "left_click",
               TriggerMs: 650, CooldownMs: 700 },
        "G21.3 exact prior 13-row v1 mapping loads with old actions/timings intact");
    Verify(g213OldLoaded &&
           CapriGestureMappingPreferences.AddedPoseIds.All(
               id => g213Expanded.Poses.Any(p =>
                   p.PoseId == id && !p.Enabled &&
                   p.ActionId == "none" && !p.MoveCursor)) &&
           File.ReadAllText(g213File) == g213Raw,
        "G21.3 legacy Load expands in memory without writing source file");
    bool g213SnapshotOK = CapriGestureProcess.TryBuildMappingSnapshot(
        g213Root, out var g213Encoded, out var g213Error);
    bool g213SeventeenInSnapshot = false;
    if (g213SnapshotOK && g213Encoded is not null) {
        using var g213Doc = System.Text.Json.JsonDocument.Parse(
            Convert.FromBase64String(g213Encoded));
        g213SeventeenInSnapshot =
            g213Doc.RootElement.GetProperty("Poses").GetArrayLength() == 17 &&
            g213Doc.RootElement.GetProperty("RuntimeEnabled").GetBoolean();
    }
    Verify(g213SnapshotOK && g213Error.Length == 0 &&
           g213SeventeenInSnapshot &&
           File.ReadAllText(g213File) == g213Raw,
        "G21.3 next approved Start gets 17-row snapshot, old file remains untouched");
    Verify(CapriGestureMappingPreferences.Save(g213Root, g213Expanded) &&
           CapriGestureMappingPreferences.TryLoad(
               g213Root, out var g213Reloaded) &&
           g213Reloaded.Valid && g213Reloaded.Poses.Count == 17 &&
           g213Reloaded.Poses.Find(p => p.PoseId == "shaka") is {
               Enabled: true, ActionId: "left_click",
               TriggerMs: 650, CooldownMs: 700 },
        "G21.3 explicit Save persists 17-row v1 while preserving old mapped pose");
    var g213Truncated = g213Legacy with {
        Poses = g213Legacy.Poses.Take(12).ToList()
    };
    File.WriteAllText(g213File,
        System.Text.Json.JsonSerializer.Serialize(g213Truncated));
    bool g213RejectTruncated =
        !CapriGestureMappingPreferences.TryLoad(g213Root, out _);
    var g213BadSubset = g213Legacy with {
        Poses = g213Legacy.Poses.Take(12).Concat(
            new[] { new CapriGesturePoseMapping("middle_only") }).ToList()
    };
    File.WriteAllText(g213File,
        System.Text.Json.JsonSerializer.Serialize(g213BadSubset));
    bool g213RejectSubset =
        !CapriGestureMappingPreferences.TryLoad(g213Root, out _);
    Verify(g213RejectTruncated && g213RejectSubset,
        "G21.3 missing old pose / wrong 13-row subset rejects before camera");

    var mapNoHand = mappingDefaults.Poses.Find(p => p.PoseId == "neutral_none")!;
    var mapOpenPalm = mappingDefaults.Poses.Find(p => p.PoseId == "open_palm")!;
    var mapFist = mappingDefaults.Poses.Find(p => p.PoseId == "fist")!;
    Verify(mapNoHand.ActionId == "pause_release" && mapNoHand.Enabled &&
           !mapNoHand.MoveCursor &&
           mapOpenPalm.ActionId == "pause_release" && mapOpenPalm.Enabled &&
           mapFist.ActionId == "scroll_universal" && mapFist.Enabled,
        "G19.2 protected release states and legacy scroll draft remain explicit");
    // G19.2.5: Trigger and Hold can independently be enabled, or both.
    // These modes are DRAFT ONLY and never enter the G15 runtime.
    Verify(mappingDefaults.Poses.All(p =>
               p.TriggerEnabled && !p.HoldEnabled) &&
           !CapriGestureMappingPreferences.RuntimeDispatcherEnabled,
        "G19.2.5 legacy-safe defaults are Trigger on / Hold off, runtime disabled");
    var triggerOnly = mappingDefaults.Poses.Find(p => p.PoseId == "shaka")! with {
        ActionId = "middle_click", Enabled = true,
        TriggerEnabled = true, HoldEnabled = false
    };
    var holdOnly = triggerOnly with {
        TriggerEnabled = false, HoldEnabled = true
    };
    var triggerAndHold = triggerOnly with {
        TriggerEnabled = true, HoldEnabled = true
    };
    Verify(triggerOnly.Valid,
        "G19.2.5 enabled pose supports Trigger-only mode");
    Verify(holdOnly.Valid,
        "G19.2.5 enabled pose supports Hold-only mode");
    Verify(triggerAndHold.Valid,
        "G19.2.5 enabled pose supports simultaneous Trigger and Hold");
    var missingBoth = triggerOnly with {
        TriggerEnabled = false, HoldEnabled = false
    };
    Verify(!missingBoth.Valid &&
           !new CapriGestureMappingPreferences(1,
               mappingDefaults.Poses.ConvertAll(p => p.PoseId == "shaka"
                   ? missingBoth : p)).Valid,
        "G19.2.5 enabled pose rejects both execution modes unchecked");
    Verify((missingBoth with { Enabled = false }).Valid,
        "G19.2.5 disabled pose may keep both modes unchecked");
    Verify(!(mapOpenPalm with { HoldEnabled = true }).Valid &&
           !(mapNoHand with { TriggerEnabled = false }).Valid,
        "G19.2.5 protected release poses cannot change execution mode");

    var unsafeRelease = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "open_palm"
            ? p with { ActionId = "left_click" } : p));
    Verify(!unsafeRelease.Valid &&
           !CapriGestureMappingPreferences.Save(null, unsafeRelease),
        "G19.2 protected open palm can never be mapped to injected click");
    var disabledRelease = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "neutral_none"
            ? p with { Enabled = false } : p));
    Verify(!disabledRelease.Valid,
        "G19.2 neutral no-hand release cannot be disabled");
    var injectedAction = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "ring_only"
            ? p with { ActionId = "powershell.exe" } : p));
    Verify(!injectedAction.Valid,
        "G19.2 unknown command/action ids fail closed");
    var invalidTiming = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { TriggerMs = 19, MaxHoldMs = 18000 } : p));
    // G21.4: values as low as 20ms are editable and durable, but 19ms
    // must fail closed in BOTH C# and the independent Python parser.
    var lowLatencyG214 = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { TriggerMs = 20, HoldStartMs = 20, CooldownMs = 20 } : p));
    Verify(lowLatencyG214.Valid &&
           lowLatencyG214.Poses.Find(p => p.PoseId == "shaka") is
               { TriggerMs: 20, HoldStartMs: 20, CooldownMs: 20 },
        "G21.4 Trigger Hold and Cooldown minimum 20ms accepted without changing defaults");
    var tooShortHoldG214 = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { HoldStartMs = 19 } : p));
    Verify(!tooShortHoldG214.Valid,
        "G21.4 Hold start 19ms remains fail-closed");
    var tooShortTriggerG214 = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { TriggerMs = 19 } : p));
    Verify(!tooShortTriggerG214.Valid,
        "G21.4 Trigger 19ms remains fail-closed");
    var tooShortCooldownG214 = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { CooldownMs = 19 } : p));
    Verify(!tooShortCooldownG214.Valid,
        "G21.4 Cooldown 19ms is rejected before mapped runtime");
    var validCooldownOnlyG214 = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { CooldownMs = 20 } : p));
    Verify(validCooldownOnlyG214.Valid &&
           CapriGestureMappingPreferences.Default.Poses.Find(
               p => p.PoseId == "shaka")!.CooldownMs == 500,
        "G21.4 Cooldown minimum 20ms preserves legacy default 500ms");
    var invalidScrollCursor = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "fist"
            ? p with { MoveCursor = true } : p));
    Verify(!invalidTiming.Valid && !invalidScrollCursor.Valid,
        "G19.2 bounds and scroll cursor-stationary policy are validated");
    var duplicatePose = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { PoseId = "ring_only" } : p));
    Verify(!duplicatePose.Valid,
        "G19.2 duplicate pose IDs are rejected");
    string mappingRoot = Path.Combine(root, "gesture-mapping-v1");
    Directory.CreateDirectory(mappingRoot);
    var validDraft = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { ActionId = "middle_click", Enabled = true,
                       TriggerMs = 500, MoveCursor = false } : p));
    var savedMappingG15 = CapriGesturePreferences.Load(gestureRoot);
    Verify(CapriGestureMappingPreferences.Save(mappingRoot, validDraft) &&
           CapriGestureMappingPreferences.Load(mappingRoot).Valid &&
           CapriGestureMappingPreferences.Load(mappingRoot).Poses.Find(
               p => p.PoseId == "shaka")!.ActionId == "middle_click" &&
           CapriGesturePreferences.Load(gestureRoot) == savedMappingG15,
        "G19.2 draft persists in separate local JSON without overwriting G15 toggles");
    // G19.2.5: roundtrip new modes in the SAME v1 draft JSON; the old
    // G15 permission preferences remain untouched.
    var dualModeDraft = new CapriGestureMappingPreferences(1,
        mappingDefaults.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? triggerAndHold : p.PoseId == "ok" ? holdOnly with {
                PoseId = "ok", ActionId = "left_click"
            } : p));
    Verify(dualModeDraft.Valid &&
           CapriGestureMappingPreferences.Save(mappingRoot, dualModeDraft) &&
           CapriGestureMappingPreferences.Load(mappingRoot).Poses.Find(
               p => p.PoseId == "shaka") is {
               TriggerEnabled: true, HoldEnabled: true } &&
           CapriGestureMappingPreferences.Load(mappingRoot).Poses.Find(
               p => p.PoseId == "ok") is {
               TriggerEnabled: false, HoldEnabled: true } &&
           CapriGesturePreferences.Load(gestureRoot) == savedMappingG15,
        "G19.2.5 Trigger+Hold and Hold-only persist without touching G15");
    // Simulate an actual prior G19.2 schema-v1 JSON with NO mode fields.
    // Public init defaults must preserve the saved action/pose/timing.
    var legacyMappingNode =
        System.Text.Json.Nodes.JsonNode.Parse(
            File.ReadAllText(CapriGestureMappingPreferences.PathFor(
                mappingRoot)))!.AsObject();
    foreach (var node in legacyMappingNode["Poses"]!.AsArray()) {
        node!.AsObject().Remove("TriggerEnabled");
        node.AsObject().Remove("HoldEnabled");
    }
    File.WriteAllText(CapriGestureMappingPreferences.PathFor(mappingRoot),
        legacyMappingNode.ToJsonString());
    var recoveredLegacy = CapriGestureMappingPreferences.Load(mappingRoot);
    Verify(recoveredLegacy.Valid &&
           recoveredLegacy.Poses.Find(p => p.PoseId == "ok") is {
               ActionId: "left_click", TriggerMs: 300,
               TriggerEnabled: true, HoldEnabled: false } &&
           recoveredLegacy.Poses.Find(p => p.PoseId == "shaka") is {
               ActionId: "middle_click",
               TriggerEnabled: true, HoldEnabled: false },
        "G19.2.5 old JSON without mode keys retains actions and safe mode defaults");

    // G19.3a: runtime is OFF until explicitly opted in and started under
    // the existing exact G15 consent. Only G14 mouse/scroll primitives.
    Verify(!mappingDefaults.RuntimeEnabled &&
           !CapriGestureMappingPreferences.RuntimeDispatcherEnabled,
        "G19.3a mapping runtime defaults OFF, including older v1 JSON");
    var optedMapping = mappingDefaults with { RuntimeEnabled = true };
    Verify(optedMapping.Valid && optedMapping.RuntimeSupported &&
           optedMapping.RuntimeEnabled,
        "G19.3a explicit opt-in accepts only supported built-in mouse/scroll defaults");
    // G24.6 Auto Rearm is optional, local, per-mapping and OFF by
    // default. No smoke test runs OS input or starts camera/desktop.
    Verify(mappingDefaults.Poses.All(p =>
               !p.AutoRearmEnabled &&
               p.AutoRearmDelayMs == 800 &&
               p.AutoRearmMaxRepeats == 2),
        "G24.6 all legacy pose rows default to Auto Rearm OFF");
    var g246Optin = optedMapping with {
        Poses = optedMapping.Poses.Select(p =>
            p.PoseId == "horns" ? p with {
                ActionId = "right_hold", Enabled = true,
                TriggerEnabled = false, HoldEnabled = true,
                MoveCursor = false, AutoRearmEnabled = true,
                AutoRearmDelayMs = 750, AutoRearmMaxRepeats = 3
            } : p).ToList()
    };
    var g246Horns = g246Optin.Poses.Find(p => p.PoseId == "horns")!;
    Verify(g246Optin.Valid && g246Optin.RuntimeSupported &&
           g246Horns.AutoRearmEnabled &&
           g246Horns.AutoRearmDelayMs == 750 &&
           g246Horns.AutoRearmMaxRepeats == 3,
        "G24.6 valid opt-in Horns Right Hold-only bounded 750ms x3");
    Verify((g246Horns with { AutoRearmDelayMs = 300 }).Valid &&
           (g246Horns with { AutoRearmDelayMs = 5000 }).Valid &&
           !(g246Horns with { AutoRearmDelayMs = 299 }).Valid &&
           !(g246Horns with { AutoRearmDelayMs = 5001 }).Valid,
        "G24.6 auto rearm delay strictly limited to 300-5000ms");
    Verify((g246Horns with { AutoRearmMaxRepeats = 1 }).Valid &&
           (g246Horns with { AutoRearmMaxRepeats = 5 }).Valid &&
           !(g246Horns with { AutoRearmMaxRepeats = 0 }).Valid &&
           !(g246Horns with { AutoRearmMaxRepeats = 6 }).Valid,
        "G24.6 auto repeat ceiling strictly limited to 1-5 extra actions");
    Verify(CapriGesturePoseMapping.CanAutoRearm(
               "left_hold", true, true, false, true) &&
           CapriGesturePoseMapping.CanAutoRearm(
               "left_hold", true, false, false, true) &&
           !CapriGesturePoseMapping.CanAutoRearm(
               "right_hold", true, true, false, true) &&
           CapriGesturePoseMapping.CanAutoRearm(
               "right_hold", true, false, false, true) &&
           !CapriGesturePoseMapping.CanAutoRearm(
               "left_hold", true, false, true, true) &&
           !CapriGesturePoseMapping.CanAutoRearm(
               "drag", true, true, false, true),
        "G24.6b explicit left Hold + cursor ON enables auto drag only with Hold-only; right drag blocked");
    Verify(!(g246Horns with { TriggerEnabled = true }).Valid &&
           !(g246Horns with { HoldEnabled = false }).Valid &&
           !(g246Horns with { MoveCursor = true }).Valid &&
           !(g246Horns with { Enabled = false }).Valid,
        "G24.6 no Trigger+Hold, cursor move or disabled-pose auto permission");
    Verify(!(g246Horns with {
               ActionId = "drag", MoveCursor = true
           }).Valid &&
           !(g246Horns with {
               ActionId = "keyboard_slot_1", TriggerEnabled = true,
               HoldEnabled = false
           }).Valid &&
           !(g246Horns with {
               ActionId = "scroll_up", TriggerEnabled = true,
               HoldEnabled = false
           }).Valid,
        "G24.6 drag, keyboard and scroll can never Auto Rearm");
    Verify(!(g246Horns with {
               ActionId = "forward", TriggerEnabled = true,
               HoldEnabled = false
           }).Valid &&
           !(g246Horns with {
               ActionId = "middle_click", TriggerEnabled = true,
               HoldEnabled = false
           }).Valid,
        "G24.6 browser navigation and middle click remain one-shot");
    var g246Click = g246Horns with {
        ActionId = "right_click", TriggerEnabled = true,
        HoldEnabled = false
    };
    Verify(g246Click.Valid &&
           (g246Click with { ActionId = "left_click" }).Valid,
        "G24.6 trigger-only mouse left/right click is explicitly eligible");
    var g246Root = Path.Combine(root, "g246-auto-rearm");
    Directory.CreateDirectory(g246Root);
    Verify(CapriGestureMappingPreferences.Save(g246Root, g246Optin) &&
           CapriGestureMappingPreferences.TryLoad(
               g246Root, out var g246Loaded) &&
           g246Loaded.Valid && g246Loaded.RuntimeSupported &&
           g246Loaded.Poses.Find(p => p.PoseId == "horns") is {
               ActionId: "right_hold", AutoRearmEnabled: true,
               AutoRearmDelayMs: 750, AutoRearmMaxRepeats: 3,
               TriggerEnabled: false, HoldEnabled: true
           },
        "G24.6 bounded opt-in fields persist with unchanged v1 mapping schema");
    var g246Json = System.Text.Json.Nodes.JsonNode.Parse(
        File.ReadAllText(CapriGestureMappingPreferences.PathFor(
            g246Root)))!.AsObject();
    foreach (var rowNode in g246Json["Poses"]!.AsArray()) {
        foreach (var name in new[] {
            "AutoRearmEnabled", "AutoRearmDelayMs", "AutoRearmMaxRepeats"
        }) rowNode!.AsObject().Remove(name);
    }
    File.WriteAllText(CapriGestureMappingPreferences.PathFor(
        g246Root), g246Json.ToJsonString());
    Verify(CapriGestureMappingPreferences.TryLoad(
               g246Root, out var g246Legacy) &&
           g246Legacy.Poses.All(p =>
               !p.AutoRearmEnabled && p.AutoRearmDelayMs == 800 &&
               p.AutoRearmMaxRepeats == 2) &&
           g246Legacy.Poses.Find(p => p.PoseId == "horns") is {
               ActionId: "right_hold", Enabled: true,
               TriggerEnabled: false, HoldEnabled: true },
        "G24.6 old JSON preserves Horns Hold mapping but NO repeat permission");
    Verify(!File.ReadAllText(CapriGestureMappingPreferences.PathFor(
               g246Root)).Contains("AutoRearm") &&
           CapriGestureMappingPreferences.RuntimeDispatcherEnabled == false,
        "G24.6 migration never silently rewrites JSON or grants new Start");
    Verify(CapriGestureMappingPreferences.Save(
               g246Root, g246Optin with {
                   Poses = g246Optin.Poses.Select(p =>
                       p.PoseId == "horns" ? p with {
                           AutoRearmEnabled = false
                       } : p).ToList()
               }) &&
           !CapriGestureMappingPreferences.Load(g246Root)
               .Poses.Find(p => p.PoseId == "horns")!.AutoRearmEnabled,
        "G24.6 OFF persists without deleting Horns Hold action");

    // G24.6b: no native device used. Saved Auto Rearm Left Hold +
    // MoveCursor ON must be validated, round-trip exactly, and remain OFF
    // when the owner switches the opt-in back off.
    var g246bAutoDrag = g246Optin with {
        Poses = g246Optin.Poses.Select(p => p.PoseId == "horns"
            ? p with { ActionId = "left_hold", MoveCursor = true,
                       TriggerEnabled = false, HoldEnabled = true,
                       AutoRearmEnabled = true, AutoRearmDelayMs = 850,
                       AutoRearmMaxRepeats = 2 } : p).ToList()
    };
    Verify(g246bAutoDrag.Valid && g246bAutoDrag.RuntimeSupported &&
           g246bAutoDrag.Poses.Find(p => p.PoseId == "horns") is {
               ActionId: "left_hold", MoveCursor: true,
               AutoRearmEnabled: true, TriggerEnabled: false,
               HoldEnabled: true },
        "G24.6b left Hold with Move cursor ON explicitly qualifies for auto drag");
    Verify(CapriGestureMappingPreferences.Save(g246Root, g246bAutoDrag) &&
           CapriGestureMappingPreferences.TryLoad(
               g246Root, out var g246bLoaded) &&
           g246bLoaded.RuntimeSupported &&
           g246bLoaded.Poses.Find(p => p.PoseId == "horns") is {
               ActionId: "left_hold", MoveCursor: true,
               AutoRearmEnabled: true, AutoRearmDelayMs: 850,
               AutoRearmMaxRepeats: 2 },
        "G24.6b auto-drag opt-in persists across local mapping reload");
    Verify(!(g246bAutoDrag.Poses.Find(p => p.PoseId == "horns")! with {
               ActionId = "right_hold"
           }).Valid &&
           !(g246bAutoDrag.Poses.Find(p => p.PoseId == "horns")! with {
               ActionId = "drag"
           }).Valid &&
           !(g246bAutoDrag.Poses.Find(p => p.PoseId == "horns")! with {
               TriggerEnabled = true
           }).Valid,
        "G24.6b right held movement, bare drag and Trigger+Hold still forbidden");
    var g246bOff = g246bAutoDrag with {
        Poses = g246bAutoDrag.Poses.Select(p => p.PoseId == "horns"
            ? p with { AutoRearmEnabled = false } : p).ToList()
    };
    Verify(CapriGestureMappingPreferences.Save(g246Root, g246bOff) &&
           CapriGestureMappingPreferences.Load(g246Root)
               .Poses.Find(p => p.PoseId == "horns") is {
                   MoveCursor: true, AutoRearmEnabled: false },
        "G24.6b OFF restores ordinary Hold + pointer movement without repeats");

    // G24.6c: hold-first is a movement-timing preference only, not
    // a new native input permission. Existing JSON remains OFF.
    Verify(mappingDefaults.Poses.All(p =>
               !p.CursorMoveWhileHoldingOnly),
        "G24.6c default cursor timing is legacy movement before Hold");
    Verify(CapriGesturePoseMapping.CanMoveOnlyWhileHolding(
               "left_hold", true, true, false, true) &&
           CapriGesturePoseMapping.CanMoveOnlyWhileHolding(
               "right_hold", true, true, false, true) &&
           CapriGesturePoseMapping.CanMoveOnlyWhileHolding(
               "drag", true, true, false, true) &&
           !CapriGesturePoseMapping.CanMoveOnlyWhileHolding(
               "left_hold", true, false, false, true) &&
           !CapriGesturePoseMapping.CanMoveOnlyWhileHolding(
               "left_click", true, true, true, false),
        "G24.6c only hold-only cursor moving actions may enable Hold-first");
    var g246cHoldFirst = g246bAutoDrag with {
        Poses = g246bAutoDrag.Poses.Select(p => p.PoseId == "horns"
            ? p with { CursorMoveWhileHoldingOnly = true } : p).ToList()
    };
    var g246cHorns = g246cHoldFirst.Poses.Find(
        p => p.PoseId == "horns")!;
    Verify(g246cHoldFirst.Valid && g246cHoldFirst.RuntimeSupported &&
           g246cHorns.CursorMoveWhileHoldingOnly &&
           g246cHorns.AutoRearmEnabled && g246cHorns.MoveCursor &&
           !g246cHorns.TriggerEnabled && g246cHorns.HoldEnabled,
        "G24.6c hold-first opt-in composes safely with explicit Auto Drag");
    Verify(!(g246cHorns with { MoveCursor = false }).Valid &&
           !(g246cHorns with { HoldEnabled = false }).Valid &&
           !(g246cHorns with { TriggerEnabled = true }).Valid &&
           !(g246cHorns with { Enabled = false }).Valid,
        "G24.6c invalid cursor mode combinations never save");
    Verify(CapriGestureMappingPreferences.Save(g246Root, g246cHoldFirst) &&
           CapriGestureMappingPreferences.TryLoad(
               g246Root, out var g246cLoaded) &&
           g246cLoaded.Poses.Find(p => p.PoseId == "horns") is {
               CursorMoveWhileHoldingOnly: true,
               MoveCursor: true, AutoRearmEnabled: true },
        "G24.6c Hold-first cursor mode persists on normal Save/Reload");
    var g246cJson = System.Text.Json.Nodes.JsonNode.Parse(
        File.ReadAllText(CapriGestureMappingPreferences.PathFor(
            g246Root)))!.AsObject();
    foreach (var rowNode in g246cJson["Poses"]!.AsArray())
        rowNode!.AsObject().Remove("CursorMoveWhileHoldingOnly");
    File.WriteAllText(CapriGestureMappingPreferences.PathFor(
        g246Root), g246cJson.ToJsonString());
    Verify(CapriGestureMappingPreferences.TryLoad(
               g246Root, out var g246cLegacy) &&
           g246cLegacy.Poses.All(p => !p.CursorMoveWhileHoldingOnly) &&
           g246cLegacy.Poses.Find(p => p.PoseId == "horns") is {
               ActionId: "left_hold", MoveCursor: true,
               AutoRearmEnabled: true },
        "G24.6c older JSON defaults Hold-first OFF without losing Auto Rearm");
    Verify(!File.ReadAllText(CapriGestureMappingPreferences.PathFor(
               g246Root)).Contains("CursorMoveWhileHoldingOnly") &&
           CapriGestureMappingPreferences.Save(g246Root, g246cHoldFirst with {
               Poses = g246cHoldFirst.Poses.Select(p => p.PoseId == "horns"
                   ? p with { CursorMoveWhileHoldingOnly = false } : p).ToList()
           }) &&
           !CapriGestureMappingPreferences.Load(g246Root)
               .Poses.Find(p => p.PoseId == "horns")!.CursorMoveWhileHoldingOnly,
        "G24.6c disabled mode stays OFF and migration does not rewrite JSON");

    // G21.2: Drag kiri is a bounded existing LEFT-DOWN/move/LEFT-UP
    // operation, never a click Trigger, keyboard, Mic or app navigation.
    // Smoke uses only isolated on-disk JSON inside its temporary test root;
    // there is no native cursor input, webcam or startup process.
    Verify(CapriGestureMappingPreferences.RuntimeActionIds.Contains(
               "drag", StringComparer.Ordinal) &&
           CapriGestureMappingPreferences.ActionIds.Contains(
               "drag", StringComparer.Ordinal) &&
           !mappingDefaults.Poses.Any(p => p.ActionId == "drag" && p.Enabled),
        "G21.2 Drag kiri appears in allowlist but never auto-enables by default");
    var dragMapping = optedMapping with {
        Poses = optedMapping.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with {
                ActionId = "drag", Enabled = true,
                TriggerEnabled = false, HoldEnabled = true,
                MoveCursor = true, HoldStartMs = 400, MaxHoldMs = 900
            } : p)
    };
    Verify(dragMapping.Valid && dragMapping.RuntimeSupported &&
           dragMapping.Poses.Find(p => p.PoseId == "shaka") is {
               ActionId: "drag", TriggerEnabled: false,
               HoldEnabled: true, MoveCursor: true },
        "G21.2 runtime authorizes only explicit Shaka Hold-only moving drag");
    var dragBadTrigger = dragMapping with {
        Poses = dragMapping.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { TriggerEnabled = true } : p)
    };
    Verify(dragBadTrigger.Valid && !dragBadTrigger.RuntimeSupported,
        "G21.2 Trigger+Hold drag rejected, legacy editable draft preserved");
    var dragNoCursor = dragMapping with {
        Poses = dragMapping.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { MoveCursor = false } : p)
    };
    Verify(dragNoCursor.Valid && !dragNoCursor.RuntimeSupported,
        "G21.2 Drag cannot authorize button hold without cursor movement");
    var dragNoHold = dragMapping with {
        Poses = dragMapping.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { HoldEnabled = false } : p)
    };
    Verify(!dragNoHold.Valid && !dragNoHold.RuntimeSupported,
        "G21.2 enabled drag without Hold cannot save as an active mapping");
    var dragProtected = dragMapping with {
        Poses = dragMapping.Poses.ConvertAll(p => p.PoseId == "open_palm"
            ? p with {
                ActionId = "drag", TriggerEnabled = false,
                HoldEnabled = true, MoveCursor = true
            } : p)
    };
    Verify(!dragProtected.Valid && !dragProtected.RuntimeSupported,
        "G21.2 protected Open Palm remains release-only, never drag");
    var dragDisabledLegacy = optedMapping with {
        Poses = optedMapping.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with {
                ActionId = "drag", Enabled = false,
                TriggerEnabled = true, HoldEnabled = false,
                MoveCursor = false
            } : p)
    };
    Verify(dragDisabledLegacy.Valid && dragDisabledLegacy.RuntimeSupported,
        "G21.2 disabled legacy drag drafts remain readable without OS actions");
    var dragTestRoot = Path.Combine(root, "g212-drag-synthetic");
    Directory.CreateDirectory(dragTestRoot);
    Verify(CapriGestureMappingPreferences.Save(dragTestRoot, dragMapping) &&
           CapriGestureMappingPreferences.TryLoad(
               dragTestRoot, out var recoveredDrag) &&
           recoveredDrag.RuntimeSupported &&
           recoveredDrag.Poses.Find(p => p.PoseId == "shaka") is {
               ActionId: "drag", TriggerEnabled: false,
               HoldEnabled: true, MoveCursor: true },
        "G21.2 Drag mode saved/reloaded in existing schema-v1 without new fields");

    var wheelClickMapping = optedMapping with {
        Poses = optedMapping.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { ActionId = "middle_click", Enabled = true,
                TriggerEnabled = true, HoldEnabled = false } : p)
    };
    Verify(wheelClickMapping.Valid && wheelClickMapping.RuntimeSupported,
        "G19.5 wheel-button middle click is supported only as a consented Trigger tap");
    var unsafeMiddleHold = optedMapping with {
        Poses = optedMapping.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { ActionId = "middle_click", Enabled = true,
                TriggerEnabled = true, HoldEnabled = true } : p)
    };
    Verify(unsafeMiddleHold.Valid && !unsafeMiddleHold.RuntimeSupported,
        "G19.5 middle-button Hold is blocked rather than misrouted to scroll/right mouse");
    var unsupportedActive = optedMapping with {
        Poses = optedMapping.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { ActionId = "capri_mic_hold", Enabled = true } : p)
    };
    Verify(!unsupportedActive.Valid && !unsupportedActive.RuntimeSupported,
        "G23.3l active Mic with legacy Trigger-only mode cannot start mapped runtime");
    var unsupportedInactive = optedMapping with {
        Poses = optedMapping.Poses.ConvertAll(p => p.PoseId == "shaka"
            ? p with { ActionId = "capri_mic_hold", Enabled = false } : p)
    };
    Verify(!unsupportedInactive.Valid && !unsupportedInactive.RuntimeSupported,
        "G23.3m even disabled obsolete Mic mapping rows are not saved again");
    var keyboardMapping = optedMapping with {
        Poses = optedMapping.Poses.ConvertAll(p => p.PoseId == "ok"
            ? p with { ActionId = "keyboard_slot_1", Enabled = true } : p)
    };
    Verify(!keyboardMapping.RuntimeSupported,
        "G24.2 unconfigured enabled keyboard slot still blocks mapped session");
    var snapshotJson = System.Text.Json.JsonSerializer.Serialize(optedMapping);
    var snapshotText = Convert.ToBase64String(
        System.Text.Encoding.UTF8.GetBytes(snapshotJson));
    Verify(snapshotJson.Contains("\"RuntimeEnabled\":true") &&
           Convert.FromBase64String(snapshotText).Length <= 16384 &&
           snapshotText.Length <= 22000,
        "G19.3a snapshot is bounded and explicitly marks mapped session opt-in");
    Verify(CapriGestureMappingPreferences.Save(mappingRoot, optedMapping) &&
           CapriGestureMappingPreferences.Load(mappingRoot).RuntimeEnabled &&
           CapriGestureMappingPreferences.Load(mappingRoot).RuntimeSupported,
        "G19.3a opt-in roundtrip persists only in separate profile for next session");
    // G23.3m: Gesture Control's pose is reserved for Mic on the NEXT
    // independently consented session. Only that pose loses OS inputs,
    // and the original mapping profile must remain byte-identical.
    string savedBeforeReserve = File.ReadAllText(
        CapriGestureMappingPreferences.PathFor(mappingRoot));
    Verify(CapriGestureProcess.TryBuildMappingSnapshot(
               mappingRoot, out var reservedMicSnapshot, out var reserveError,
               "index_only") &&
           reservedMicSnapshot is not null && reserveError.Length == 0 &&
           System.Text.Json.JsonDocument.Parse(
               Convert.FromBase64String(reservedMicSnapshot))
               .RootElement.GetProperty("Poses").EnumerateArray()
               .Any(p => p.GetProperty("PoseId").GetString() == "index_only" &&
                         p.GetProperty("ActionId").GetString() == "none" &&
                         !p.GetProperty("Enabled").GetBoolean()) &&
           File.ReadAllText(CapriGestureMappingPreferences.PathFor(mappingRoot))
               == savedBeforeReserve,
        "G23.3m Gesture Control Mic pose suppresses only session mouse action");
    Verify(!CapriGestureMappingPreferences.ActionIds.Contains("capri_mic_hold") &&
           !CapriGestureMappingPreferences.ActionNames.Contains("Tahan mic Capri"),
        "G23.3m microphone mapping option is absent from Settings dropdown");
    var legacyMode = optedMapping with { RuntimeEnabled = false };
    Verify(CapriGestureMappingPreferences.Save(mappingRoot, legacyMode) &&
           !CapriGestureMappingPreferences.Load(mappingRoot).RuntimeEnabled &&
           CapriGesturePreferences.Load(gestureRoot) == savedMappingG15,
        "G19.3b old RuntimeEnabled flag persists for migration; independent G15 tuning untouched");

    // G19.3b: the saved mapping is the ONE runtime configuration.
    // A pre-upgrade G19 draft with RuntimeEnabled=false must apply at
    // NEXT explicitly consented session, not silently revert to G15.
    Verify(CapriGestureProcess.TryBuildMappingSnapshot(
               mappingRoot, out var oldDraftSnapshot, out var oldDraftError) &&
           !string.IsNullOrWhiteSpace(oldDraftSnapshot) &&
           oldDraftError.Length == 0 &&
           System.Text.Json.JsonDocument.Parse(
               Convert.FromBase64String(oldDraftSnapshot!))
               .RootElement.GetProperty("RuntimeEnabled").GetBoolean(),
        "G19.3b old draft flag OFF is upgraded to active snapshot on next Start");
    var missingMappingRoot = Path.Combine(root, "no-mapping-profile");
    Directory.CreateDirectory(missingMappingRoot);
    Verify(CapriGestureProcess.TryBuildMappingSnapshot(
               missingMappingRoot, out var absentSnapshot, out var absentError) &&
           absentSnapshot == null && absentError.Length == 0,
        "G19.3b only an ABSENT mapping profile falls back to legacy G15");
    // G23.3m migration: an owner-created old Mic mapping file must not
    // automatically activate Mic or preserve the obsolete action. Keep
    // the original bytes until the person explicitly saves the mapping.
    string legacyMicMappingRaw = System.Text.Json.JsonSerializer.Serialize(mappedMicG233l);
    File.WriteAllText(CapriGestureMappingPreferences.PathFor(mappingRoot),
                      legacyMicMappingRaw);
    Verify(CapriGestureMappingPreferences.TryLoad(
               mappingRoot, out var migratedMicG233m) &&
           migratedMicG233m.Valid && migratedMicG233m.RuntimeSupported &&
           migratedMicG233m.Poses.Find(p => p.PoseId == "shaka") is {
               ActionId: "none", Enabled: false } &&
           File.ReadAllText(CapriGestureMappingPreferences.PathFor(mappingRoot))
               == legacyMicMappingRaw &&
           CapriGestureProcess.TryBuildMappingSnapshot(
               mappingRoot, out var migratedSnapshot, out var migratedError) &&
           !string.IsNullOrWhiteSpace(migratedSnapshot),
        "G23.3m obsolete Mic mapping migrated in memory, no Mic activation");
    Verify(CapriGestureMappingPreferences.Save(mappingRoot, legacyMode) &&
           CapriGestureProcess.TryBuildMappingSnapshot(
               mappingRoot, out var restoredSnapshot, out var restoredError) &&
           !string.IsNullOrWhiteSpace(restoredSnapshot),
        "G19.3b restoring valid saved profile restores mapped session selection");

    Verify(CapriGestureMappingPreferences.TryLoad(
               mappingRoot, out var loadedBeforeCorruption) &&
           loadedBeforeCorruption.Valid &&
           !loadedBeforeCorruption.RuntimeEnabled,
        "G19.3a strict TryLoad accepts valid saved OFF profile");
    Verify(!new CapriGestureMappingPreferences(2,
               mappingDefaults.Poses).Valid &&
           !new CapriGestureMappingPreferences(1,
               mappingDefaults.Poses.GetRange(0, 12)).Valid,
        "G19.2 unknown schema version and truncated profile are rejected");
    File.WriteAllText(CapriGestureMappingPreferences.PathFor(mappingRoot),
        "{\"SchemaVersion\":1,\"SchemaVersion\":1,\"Poses\":[]}");
    Verify(CapriGestureMappingPreferences.Load(mappingRoot).Valid &&
           CapriGestureMappingPreferences.Load(mappingRoot).Poses.Find(
               p => p.PoseId == "shaka")!.ActionId == "none",
        "G19.2 duplicate JSON keys fail closed to safe local defaults");

    Verify(!CapriGestureMappingPreferences.TryLoad(
               mappingRoot, out var rejectedCorrupt) &&
           rejectedCorrupt.Valid &&
           !rejectedCorrupt.RuntimeEnabled,
        "G19.3a malformed existing profile fails strict load, not silently activated");

    Verify(!CapriGestureProcess.TryBuildMappingSnapshot(
               mappingRoot, out var invalidSnapshot, out var invalidError) &&
           invalidSnapshot == null &&
           invalidError.Contains("rusak", StringComparison.OrdinalIgnoreCase),
        "G19.3b invalid existing mapping blocks Start without unexpected G15 actions");

    // G20.2: visible authorization is the user's button click ONLY.
    // The fixed phrase remains an INTERNAL subprocess relay token so
    // Python can fail closed before camera/native dependency preload.
    Verify(CapriGestureProcess.Consent == "Mulai Gesture",
        "G20.2 fixed internal protocol token remains stable");
    string g202Timed = CapriGestureConsentPolicy.SessionSummary(gestureDefaults);
    Verify(g202Timed.Contains("10 menit") &&
           g202Timed.Contains("Tampil") &&
           g202Timed.Contains("F12") &&
           g202Timed.Contains("STOP / RELEASE") &&
           !g202Timed.Contains("PROFIL") &&
           !g202Timed.Contains("Ketik"),
        "G20.2 minimal detail shows only duration, preview and stop");
    // G23.3n: one positive Start action includes explicit Mic permission
    // only if Gesture Control enabled it; no second modal confirmation.
    string g233nMicStart = CapriGestureConsentPolicy.SessionSummary(
        gestureDefaults with {
            HoldToTalkEnabled = true, HoldToTalkPose = "shaka"
        });
    Verify(g233nMicStart.Contains("MIC") &&
           g233nMicStart.Contains("AKTIF") &&
           g233nMicStart.Contains("shaka") &&
           g233nMicStart.Contains("tahan = rekam") &&
           g233nMicStart.Contains("lepas = kirim"),
        "G23.3n unified Start popup explicitly discloses the mic pose and recording");
    // Smoke compiles pure UI policies, not the complete WinForms avatar.
    // CapriAnswerBox itself belongs to the production desktop assembly.
    // Verify the compact display contract without an unlinked UI type.
    var g233nCompactListening = CapriAnswerBubblePolicy.Measure(
        "Sedang Mendengar...", (_, _) => 20,
        minWidth: CapriAnswerBubblePolicy.MinWidth,
        maxWidth: CapriAnswerBubblePolicy.MaxWidth,
        minHeight: CapriAnswerBubblePolicy.MinHeight,
        maxHeight: CapriAnswerBubblePolicy.MaxHeight);
    Verify(g202Timed.Contains("OFF") &&
           g202Timed.Contains("tidak ada perekaman") &&
           !g233nCompactListening.Overflow &&
           g233nCompactListening.Size.Width <=
               CapriAnswerBubblePolicy.MaxWidth,
        "G23.3n Mic defaults OFF; listening text fits the compact bubble policy");
    string g202Manual = CapriGestureConsentPolicy.SessionSummary(
        gestureDefaults with { SessionMinutes = 0, PreviewEnabled = false });
    Verify(g202Manual.Contains("Manual") &&
           g202Manual.Contains("Tersembunyi") &&
           g202Manual.Contains("kamera tetap aktif") &&
           g202Manual.Contains("F12"),
        "G20.2 manual session and hidden preview remain explicit");
    Verify(typeof(System.Windows.Forms.Form).IsAssignableFrom(
               typeof(CapriGestureConsentDialog)),
        "G20.2 confirmation remains a local WinForms modal");
    Verify(CapriGestureConsentPolicy.PopupPosition ==
               System.Windows.Forms.FormStartPosition.CenterScreen,
        "G20.2 popup is centered on screen, not on avatar or Settings");
    var g202DialogType = typeof(CapriGestureConsentDialog);
    Verify(g202DialogType.GetProperty("TypedConsent",
               System.Reflection.BindingFlags.Instance |
               System.Reflection.BindingFlags.NonPublic |
               System.Reflection.BindingFlags.Public) == null &&
           !g202DialogType.GetFields(
               System.Reflection.BindingFlags.Instance |
               System.Reflection.BindingFlags.NonPublic |
               System.Reflection.BindingFlags.Public)
               .Any(field => typeof(System.Windows.Forms.TextBox)
                   .IsAssignableFrom(field.FieldType)),
        "G20.2 no typed-consent textbox or property in the modal");
    var g20OpenGate = new CapriMappingPopupOpenGate();
    Verify(g20OpenGate.TryQueueOpen() &&
           g20OpenGate.IsQueued && !g20OpenGate.TryQueueOpen(),
        "G20.2 existing mapping dropdown opening gate preserved");
    g20OpenGate.Completed();
    Verify(!g20OpenGate.IsQueued && g20OpenGate.TryQueueOpen(),
        "G20.2 existing mapping dropdown reopen behavior preserved");

    // Shared pure start-flow checks; all use fake save and start delegates.
    int g202Saved = 0, g202Started = 0;
    Func<CapriGesturePreferences, bool> g202Save = _ => {
        g202Saved++;
        return true;
    };
    Func<CapriGesturePreferences, string, string> g202Start = (_, token) => {
        g202Started++;
        return token == CapriGestureProcess.Consent ? "STARTED" : "WRONG";
    };
    Verify(CapriGestureStartFlow.TryApprovedStart(
               gestureDefaults, false, g202Save, g202Start)
               .Contains("Dibatalkan") &&
           g202Saved == 0 && g202Started == 0,
        "G20.2 Batal never saves or starts gesture");
    Verify(CapriGestureStartFlow.TryApprovedStart(
               gestureDefaults, true, g202Save, g202Start) == "STARTED" &&
           g202Saved == 1 && g202Started == 1,
        "G20.2 Settings Mulai saves once, relays token, starts once");
    Verify(CapriGestureStartFlow.TryApprovedStart(
               gestureDefaults, true, save: null, start: g202Start)
               == "STARTED" &&
           g202Saved == 1 && g202Started == 2,
        "G20.2 slash Mulai uses saved preferences without saving");
    Verify(CapriGestureStartFlow.TryApprovedStart(
               gestureDefaults, false, save: null, start: g202Start)
               .Contains("Dibatalkan") &&
           g202Started == 2,
        "G20.2 slash Batal after prior session cannot relaunch");
    Verify(CapriGestureStartFlow.TryApprovedStart(
               gestureDefaults, true, _ => false, g202Start)
               .Contains("Gagal menyimpan") &&
           g202Started == 2,
        "G20.2 Settings save failure blocks native start");
    Verify(CapriGestureStartFlow.TryApprovedStart(
               gestureDefaults with { SessionMinutes = 999 }, true,
               g202Save, g202Start).Contains("tidak valid") &&
           g202Saved == 1 && g202Started == 2,
        "G20.2 invalid duration is rejected before save/start");
    Verify(CapriGestureStartFlow.TryApprovedStart(
               gestureDefaults, true, g202Save, null!)
               .Contains("tidak valid") &&
           g202Saved == 1 && g202Started == 2,
        "G20.2 missing start callback cannot grant permission");

    // G21.1: no GUI start or synthetic OS input; only screen geometry
    // and Settings focus-guard source contracts are inspected.
    var g211PickerRect = new Rectangle(400, 310, 280, 32);
    var g211PopupRect = new Rectangle(400, 342, 280, 252);
    Verify(!CapriMappingPopupDismissPolicy.ShouldDismiss(
               g211PickerRect, g211PopupRect, new Point(412, 319)) &&
           !CapriMappingPopupDismissPolicy.ShouldDismiss(
               g211PickerRect, g211PopupRect, new Point(420, 365)),
        "G21.1 clicks in picker or popup do not instantly close it");
    Verify(CapriMappingPopupDismissPolicy.ShouldDismiss(
               g211PickerRect, g211PopupRect, new Point(800, 650)) &&
           CapriMappingPopupDismissPolicy.ShouldDismiss(
               g211PickerRect, g211PopupRect, new Point(100, 100)),
        "G21.1 outside clicks can deliberately close mapping dropdown");
    // Smoke links SettingsVisualTheme.cs but deliberately NOT the full
    // SettingsForm.cs; validate the exact shared focus gate used by Settings.
    var g211DropdownFocus = new CapriSettingsDropdownFocusGate();
    var g211NativeA = new object();
    var g211NativeB = new object();
    bool g211StartsClosed = !g211DropdownFocus.HasOpenDropdown;
    g211DropdownFocus.NativeOpened(g211NativeA);
    g211DropdownFocus.NativeOpened(g211NativeA); // duplicate event
    g211DropdownFocus.NativeOpened(g211NativeB);
    bool g211TracksNative = g211DropdownFocus.HasOpenDropdown &&
                            g211DropdownFocus.NativeOpenCount == 2;
    g211DropdownFocus.NativeClosed(g211NativeA);
    g211DropdownFocus.SetMappingVisible(true);
    g211DropdownFocus.NativeClosed(g211NativeB);
    bool g211TracksMapping = g211DropdownFocus.HasOpenDropdown &&
                             g211DropdownFocus.NativeOpenCount == 0;
    g211DropdownFocus.SetMappingVisible(false);
    Verify(g211StartsClosed && g211TracksNative && g211TracksMapping &&
           !g211DropdownFocus.HasOpenDropdown,
        "G21.1.1 native and mapping dropdown focus guard tracks open/close without SettingsForm dependency");

    // G21.1.2: AutoClose=false ToolStripDropDown must get CloseCalled,
    // not AppClicked/ItemClicked/Keyboard (WinForms cancels the latter).
    var g2112Reasons = new[] {
        System.Windows.Forms.ToolStripDropDownCloseReason.AppClicked,
        System.Windows.Forms.ToolStripDropDownCloseReason.ItemClicked,
        System.Windows.Forms.ToolStripDropDownCloseReason.Keyboard,
        System.Windows.Forms.ToolStripDropDownCloseReason.AppFocusChange,
        System.Windows.Forms.ToolStripDropDownCloseReason.CloseCalled
    };
    Verify(g2112Reasons.All(reason =>
            CapriMappingPopupClosePolicy.ExplicitReason(reason) ==
            System.Windows.Forms.ToolStripDropDownCloseReason.CloseCalled),
        "G21.1.2 all explicit popup dismissals use WinForms CloseCalled");
    var g2112Gate = new CapriMappingPopupSessionGate();
    var g2112A = new object();
    var g2112B = new object();
    int g2112Closes = 0, g2112Reopens = 0;
    Verify(!g2112Gate.HasActive && !g2112Gate.HasPendingOpen,
        "G21.1.2 popup owner starts idle");
    Verify(g2112Gate.TryBegin(g2112A, () => g2112Closes++,
               () => g2112Reopens++) &&
           g2112Gate.HasActive && !g2112Gate.HasPendingOpen,
        "G21.1.2 first picker acquires only popup slot");
    Verify(!g2112Gate.TryBegin(g2112B, () => g2112Closes++,
                () => g2112Reopens++) &&
           g2112Gate.HasActive && g2112Gate.HasPendingOpen &&
           g2112Closes == 1 && g2112Reopens == 0,
        "G21.1.2 second picker waits for actual first Closed event");
    g2112Gate.Closed(g2112A);
    Verify(!g2112Gate.HasActive && !g2112Gate.HasPendingOpen &&
           g2112Reopens == 1,
        "G21.1.2 new picker retries only after old popup is closed");
    Verify(g2112Gate.TryBegin(g2112B, () => g2112Closes++,
               () => g2112Reopens++) && g2112Gate.HasActive,
        "G21.1.2 new picker can acquire freed slot");
    g2112Gate.Closed(g2112A); // late notification from old popup
    Verify(g2112Gate.HasActive && g2112Closes == 1,
        "G21.1.2 late close from old picker cannot clear new owner");
    var g2112Third = new object();
    _ = g2112Gate.TryBegin(g2112Third, () => g2112Closes++,
                           () => g2112Reopens++);
    g2112Gate.CloseAll(); // Settings navigation before old Closed
    g2112Gate.Closed(g2112B);
    Verify(!g2112Gate.HasActive && !g2112Gate.HasPendingOpen &&
           g2112Reopens == 1,
        "G21.1.2 page switch cancels pending popup so it cannot stack");

    var gestureProcess = new CapriGestureProcess();
    Verify(!gestureProcess.IsRunning && gestureProcess.Status.StartsWith("OFF") &&
           gestureProcess.Start(null, gestureDefaults, "yes").Contains("Izin") &&
           gestureProcess.Start(null, gestureDefaults,
               CapriGestureProcess.Consent).Contains("tidak ditemukan") &&
           !gestureProcess.IsRunning,
        "G15 process stays OFF without typed consent and trusted local venv");

    Verify(gestureProcess.InputDiagnostic ==
               "INPUT · Sesi gesture tidak aktif" &&
           !gestureProcess.IsRunning,
        "G23.3x input diagnostic is independent from long camera status " +
        "and never starts a new session");

    // G23.3z native C# protocol acceptance: only bounded fixed labels
    // reach the Settings status. These tests never launch Python/camera.
    Verify(CapriGestureProcess.ParseHandoffDiagnostic(
        "[C16-G23Z] cause=physical_button clip=full count=1") ==
        Environment.NewLine +
        "HANDOFF | Cause=physical_button Clip=full Count=1",
        "G23.3z displays strict physical button handoff status");
    Verify(CapriGestureProcess.ParseHandoffDiagnostic(
        "[C16-G23Z] cause=output_constrained clip=restricted count=28") ==
        Environment.NewLine +
        "HANDOFF | Cause=output_constrained Clip=restricted Count=28",
        "G23.3z displays clip state without Windows coordinates");
    Verify(CapriGestureProcess.ParseHandoffDiagnostic(
        "[C16-G23Z] cause=private-window clip=full count=1") == null,
        "G23.3z rejects untrusted window names");
    Verify(CapriGestureProcess.ParseHandoffDiagnostic(
        "[C16-G23Z] cause=physical_button clip=unknown count=1 extra=1") == null,
        "G23.3z rejects extra stdout fields");
    Verify(CapriGestureProcess.ParseHandoffDiagnostic(
        "[C16-G23Z] cause=gate_handoff clip=full count=1000000") == null,
        "G23.3z rejects oversized handoff counters");

    // G24.2: five preset keyboard slots share existing saved G19
    // mapping; test fixtures never open camera or inject native keys.
    Verify(CapriGestureMappingPreferences.KeyboardPresetIds.Length ==
               CapriGestureMappingPreferences.KeyboardPresetNames.Length &&
           CapriGestureMappingPreferences.KeyboardPresetIds.Length == 19 &&
           CapriGestureMappingPreferences.Default.KeyboardSlotsValid &&
           CapriGestureMappingPreferences.Default.KeyboardSlots.All(
               p => p == "none"),
        "G24.2 catalogue and all five OFF defaults");
    Verify(Enumerable.Range(1, 5).All(i =>
               CapriGestureMappingPreferences.RuntimeActionIds.Contains(
                   "keyboard_slot_" + i, StringComparer.Ordinal)) &&
           !CapriGestureMappingPreferences.RuntimeActionIds.Contains(
               "capri_status_ping", StringComparer.Ordinal) &&
           !CapriGestureMappingPreferences.ActionIds.Contains(
               "capri_status_ping", StringComparer.Ordinal),
        "G24.2 all five slots registered; Ping Capri retired");
    Verify(CapriGestureProcess.ParseKeyboardSlotStatus(
               "[C16-G24K] slot=1 result=submitted") == 1 &&
           CapriGestureProcess.ParseKeyboardSlotStatus(
               "[C16-G24K] slot=5 result=submitted") == 5,
        "G24.2 exact slot submission status accepted");
    Verify(CapriGestureProcess.ParseKeyboardSlotStatus(
               "[C16-G24K] slot=6 result=submitted") == 0 &&
           CapriGestureProcess.ParseKeyboardSlotStatus(
               "[C16-G24K] slot=1 result=submitted extra=power") == 0 &&
           CapriGestureProcess.ParseKeyboardSlotStatus(
               "[C16-G24K] slot=1 result=failed") == 0 &&
           CapriGestureProcess.ParseKeyboardSlotStatus(null) == 0,
        "G24.2 malformed status never authorizes any action");
    var g242Profile = mappingDefaults with {
        RuntimeEnabled = true,
        KeyboardSlots = new() {
            "ctrl_c", "ctrl_v", "ctrl_z", "ctrl_s", "enter"
        },
        Poses = mappingDefaults.Poses.Select(row =>
            row.PoseId == "shaka" ? row with {
                ActionId = "keyboard_slot_1", Enabled = true,
                TriggerEnabled = true, HoldEnabled = false, MoveCursor = false
            } : row).ToList()
    };
    Verify(g242Profile.Valid && g242Profile.RuntimeSupported &&
           g242Profile.KeyboardSlots.SequenceEqual(new[] {
               "ctrl_c", "ctrl_v", "ctrl_z", "ctrl_s", "enter" }),
        "G24.2 five independently configured presets can activate one pose");
    Verify(!(g242Profile with {
        KeyboardSlots = new() {
            "none", "ctrl_v", "ctrl_z", "ctrl_s", "enter"
        }
    }).RuntimeSupported &&
           !(g242Profile with {
               KeyboardSlots = new() {
                   "ctrl_c", "ctrl_v", "unknown", "ctrl_s", "enter"
               }
           }).Valid,
        "G24.2 unconfigured active slot or unknown shortcut blocked");
    Verify(!(g242Profile with {
        Poses = g242Profile.Poses.Select(p => p.PoseId == "shaka"
            ? p with { HoldEnabled = true } : p).ToList()
    }).Valid &&
           !(g242Profile with {
               Poses = g242Profile.Poses.Select(p => p.PoseId == "shaka"
                   ? p with { MoveCursor = true } : p).ToList()
           }).Valid,
        "G24.2 Hold and cursor motion forbidden for keyboard slots");
    var g242Root = Path.Combine(root, "g242-keyboard-slot-profile");
    Verify(CapriGestureMappingPreferences.Save(g242Root, g242Profile) &&
           CapriGestureMappingPreferences.TryLoad(g242Root, out var
               g242Reloaded) &&
           g242Reloaded.RuntimeSupported &&
           g242Reloaded.KeyboardSlots.SequenceEqual(g242Profile.KeyboardSlots),
        "G24.2 five presets persist in existing atomic mapping JSON");
    Verify(CapriGestureProcess.TryBuildMappingSnapshot(
               g242Root, out var g242Snapshot, out var g242Error) &&
           g242Snapshot is not null &&
           System.Text.Encoding.UTF8.GetString(
               Convert.FromBase64String(g242Snapshot)).Contains(
                   "\"KeyboardSlots\""),
        "G24.2 approved session snapshot contains frozen keyboard slots");
    // G24.2: an existing G19/G23 JSON file has no KeyboardSlots field.
    // Missing means all five OFF; it must not corrupt existing mappings.
    var g242OldNode = System.Text.Json.Nodes.JsonNode.Parse(
        File.ReadAllText(CapriGestureMappingPreferences.PathFor(
            g242Root)))!.AsObject();
    g242OldNode.Remove("KeyboardSlots");
    File.WriteAllText(CapriGestureMappingPreferences.PathFor(g242Root),
        g242OldNode.ToJsonString());
    Verify(CapriGestureMappingPreferences.TryLoad(
               g242Root, out var g242MissingSlots) &&
           g242MissingSlots.KeyboardSlotsValid &&
           g242MissingSlots.KeyboardSlots.All(p => p == "none") &&
           !g242MissingSlots.RuntimeSupported,
        "G24.2 legacy files without shortcuts default OFF and block active slot");

    var g242PingRoot = Path.Combine(root, "g242-retired-ping-profile");
    var g242PingFile = CapriGestureMappingPreferences.PathFor(g242PingRoot);
    Directory.CreateDirectory(Path.GetDirectoryName(g242PingFile)!);
    var g242OldPing = mappingDefaults with {
        RuntimeEnabled = true,
        Poses = mappingDefaults.Poses.Select(p =>
            p.PoseId == "shaka" ? p with {
                ActionId = "capri_status_ping", Enabled = true
            } : p).ToList()
    };
    File.WriteAllText(g242PingFile,
        System.Text.Json.JsonSerializer.Serialize(g242OldPing));
    Verify(CapriGestureMappingPreferences.TryLoad(
               g242PingRoot, out var g242Recovered) &&
           g242Recovered.Valid &&
           g242Recovered.Poses.First(p => p.PoseId == "shaka") is {
               ActionId: "none", Enabled: false } &&
           File.ReadAllText(g242PingFile).Contains("capri_status_ping"),
        "G24.2 legacy Ping Capri mapping disabled in memory without data loss");
    Verify(CapriGestureMappingPreferences.Save(
               g242PingRoot, g242Recovered) &&
           !File.ReadAllText(g242PingFile).Contains("capri_status_ping") &&
           !CapriGestureMappingPreferences.Default.Poses.Any(
               p => p.Enabled && CapriGestureMappingPreferences.IsKeyboardAction(
                   p.ActionId)),
        "G24.2 explicit save cleans Ping; no keyboard on by default");

    // C16-G15.1: do not confuse visual asset packs with managed voice
    // identity. Preview Capri must use the existing Night City Chat/All Chat.
    Verify(CapriPreviewIdentityPolicy.CharacterForPack("capri-desktop") == "Capri" &&
           CapriPreviewIdentityPolicy.CharacterForPack("default") == "Satou" &&
           CapriPreviewIdentityPolicy.CharacterForPack("capri-core") == "Satou",
        "unmanaged Capri Desktop preview has Capri visual identity only");
    Verify(CapriChatPanelModePolicy.For(true, false).NightHeader &&
           CapriChatPanelModePolicy.For(true, false).Input &&
           !CapriChatPanelModePolicy.For(true, false).LegacyToolbar,
        "Capri preview Chat reuses Night City input/answer design");
    Verify(CapriChatPanelModePolicy.For(true, true).AnswerNavigation &&
           !CapriChatPanelModePolicy.For(true, true).Input &&
           !CapriChatPanelModePolicy.For(true, true).LegacyToolbar,
        "Capri preview All Chat remains answer-only without input");
    Verify(CapriChatPanelModePolicy.For(false, false).LegacyToolbar &&
           !CapriChatPanelModePolicy.For(false, false).NightHeader,
        "Satou visual preview keeps its intended minimal legacy layout");
    Verify(CapriPreviewIdentityPolicy.PreviewArgument == "--preview-capri" &&
           CapriPreviewIdentityPolicy.VoiceLaunchCommand ==
               "python main.py --voice --avatar --character capri",
        "visual preview is separate from full Python-managed Capri voice");
    Verify(SettingsPageRegistry.Visible("Capri Gesture",
                   CapriPreviewIdentityPolicy.IsCapriVisualPack("capri-desktop")) &&
           !SettingsPageRegistry.Visible("Capri Gesture",
                   CapriPreviewIdentityPolicy.IsCapriVisualPack("default")),
        "Capri Gesture settings follow the visual pack, not a preview mic connection");

    // C16-G16: Capri Gesture Settings can present existing voice/chat
    // without creating a microphone, triggering a gesture session, or
    // confusing the standalone visual preview with a managed voice runtime.
    Verify(CapriUnifiedSessionPolicy.VoiceStatus(false, false, "idle") ==
           "VOICE · PREVIEW (Mic tidak tersedia)",
        "G16 preview gesture view never offers a voice connection");
    Verify(CapriUnifiedSessionPolicy.VoiceStatus(true, false, "idle") ==
           "VOICE · Menunggu voice.ready",
        "G16 managed gesture view waits for authoritative voice.ready");
    Verify(CapriUnifiedSessionPolicy.VoiceStatus(true, true, "idle") ==
           "VOICE · Siap" &&
           CapriUnifiedSessionPolicy.VoiceStatus(true, true, "recording") ==
           "VOICE · RECORDING",
        "G16 voice status follows the managed ready and recording phase");
    Verify(CapriUnifiedSessionPolicy.VoiceStatus(true, true, "confirming") ==
           "VOICE · Konfirmasi transkrip" &&
           CapriUnifiedSessionPolicy.VoiceStatus(true, true, "speaking") ==
           "VOICE · Capri berbicara",
        "G16 transcript and speaking states remain read-only");
    Verify(CapriUnifiedSessionPolicy.CanUseMic(true, true, true,
               false, false, false, "idle") &&
           CapriUnifiedSessionPolicy.CanUseMic(true, true, true,
               false, false, false, "recording"),
        "G16 Mic button delegates start/stop eligibility to old mic policy");
    Verify(!CapriUnifiedSessionPolicy.CanUseMic(false, true, true,
               false, false, false, "idle") &&
           !CapriUnifiedSessionPolicy.CanUseMic(true, false, true,
               false, false, false, "idle") &&
           !CapriUnifiedSessionPolicy.CanUseMic(true, true, false,
               false, false, false, "idle"),
        "G16 preview or missing voice.ready/Capri cannot request Mic");
    Verify(!CapriUnifiedSessionPolicy.CanUseMic(true, true, true,
               true, false, false, "idle") &&
           !CapriUnifiedSessionPolicy.CanUseMic(true, true, true,
               false, true, false, "idle") &&
           !CapriUnifiedSessionPolicy.CanUseMic(true, true, true,
               false, false, true, "idle") &&
           !CapriUnifiedSessionPolicy.CanUseMic(true, true, true,
               false, false, false, "processing"),
        "G16 character switch, studio request and pending/busy Mic fail closed");

    // C16-G17.1: Gesture subprocess diagnostics never forward raw text,
    // landmarks, coordinates or camera frames into Capri UI.
    const string g171Audit =
        "[C16-G17] input_audit move_denied=1 readback_mismatch=2 " +
        "os_adjusted=3 takeover=4 scroll_attempted=5 scroll_denied=6";
    Verify(CapriGestureAuditPolicy.Summary(g171Audit) ==
           " | M!1 R!2 A3 T4 S!6",
        "G17.1 bounded gesture audit renders fixed numeric status only");
    Verify(CapriGestureAuditPolicy.Summary(
           "[C16-G17] input_audit move_denied=0 readback_mismatch=0 " +
           "os_adjusted=0 takeover=0 scroll_attempted=0 scroll_denied=0") ==
           " | M!0 R!0 A0 T0 S!0",
        "G17.1 zero failures remain explicitly readable");
    Verify(CapriGestureAuditPolicy.Summary(null) == null &&
           CapriGestureAuditPolicy.Summary("") == null,
        "G17.1 empty or null stdout cannot become a status");
    Verify(CapriGestureAuditPolicy.Summary(g171Audit + " C:\\secret") == null &&
           CapriGestureAuditPolicy.Summary(g171Audit + "\nframe=camera") == null,
        "G17.1 arbitrary path, frame or trailing subprocess data rejected");
    Verify(CapriGestureAuditPolicy.Summary(g171Audit.Replace(
               "move_denied=1", "move_denied=-1")) == null &&
           CapriGestureAuditPolicy.Summary(g171Audit.Replace(
               "takeover=4", "takeover=NaN")) == null,
        "G17.1 negative and non-numeric diagnostic fields rejected");
    Verify(CapriGestureAuditPolicy.Summary(new string('0', 193)) == null &&
           CapriGestureAuditPolicy.Summary(g171Audit.Replace(
               "scroll_denied=6", "scroll_denied=1234567")) == null,
        "G17.1 oversized output and unbounded counters rejected");

    // G17.2: Only fixed local Python gesture lifecycle tokens are surfaced.
    // UI must show startup stages rather than waiting silently for camera ON.
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=awaiting_consent") ==
           "STARTING · Menunggu konfirmasi Python",
        "G17.2 startup distinguishes Python process from input approval");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=consent_accepted") ==
           "STARTING · Izin sesi diterima Python",
        "G17.2 explicit typed consent acknowledgement is visible");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=waiting_input_lock") ==
           "STARTING · Memeriksa kendali input Windows" &&
           CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=lock_acquired") ==
           "STARTING · Kendali input diperoleh",
        "G17.2 OS input lock wait and acquisition distinguished");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=validating_model") ==
           "STARTING · Memeriksa model tangan lokal" &&
           CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=loading_dependencies") ==
           "STARTING · Memeriksa dependensi gesture",
        "G17.2 local model and dependency loading progress visible");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=initializing_landmarker") ==
           "STARTING · Menyiapkan detektor tangan" &&
           CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=opening_camera") ==
           "STARTING · Meminta akses kamera",
        "G17.2 model initialization and camera acquisition distinguished");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=prearm") ==
           "CAMERA ON · Menunggu cursor stabil",
        "G17.2 prearm is visible only after camera acquisition");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=opening_camera path=C:\\private") == null &&
           CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=opening_camera\\nframe=private") == null &&
           CapriGestureStartupPolicy.StageLabel(null) == null,
        "G17.2 unknown private stdout and poisoned phase tokens rejected");
    Verify(CapriGestureStartupPolicy.WithElapsed(
               "STARTING · Memeriksa dependensi gesture", 16).Contains(
               "16s · Masih memuat; STOP dapat membatalkan") &&
           CapriGestureStartupPolicy.WithElapsed(
               "STOPPING · Membatalkan", 16) ==
               "STOPPING · Membatalkan" &&
           CapriGestureStartupPolicy.WithElapsed(
               "OFF · operator_stop", 16) == "OFF · operator_stop",
        "G17.2 timer explains long startup without masking STOP or OFF");

    // G17.3: distinguish the exact dependency import stage; private
    // stdout is never rendered. A loading status is not camera readiness.
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=importing_opencv") ==
           "STARTING · Mengimpor OpenCV (cv2)",
        "G17.3 OpenCV import stage is isolated in Capri status");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=opencv_ready") ==
           "STARTING · OpenCV siap",
        "G17.3 OpenCV readiness is not mistaken for camera active");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=importing_mediapipe") ==
           "STARTING · Mengimpor MediaPipe",
        "G17.3 MediaPipe import is a distinct startup stage");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=mediapipe_ready") ==
           "STARTING · MediaPipe siap",
        "G17.3 MediaPipe ready is not confused with camera active");

    // G17.6: managed Capri startup diagnostics are a separate camera-free
    // CLI protocol, never the G15 real gesture consent or a cloud tool.
    Verify(CapriGestureStartupDoctor.ProbeToken == "AUDIT STARTUP G176" &&
           CapriGestureStartupDoctor.ProbeToken != CapriGestureProcess.Consent,
        "G17.6 doctor has no gesture authorization token");
    Verify(CapriGestureStartupDoctor.Timeout.TotalSeconds == 60,
        "G17.6 managed diagnostic subprocess has bounded 60-second timeout");
    Verify(CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=awaiting_probe") ==
           "DIAG · Memeriksa stdin terarah",
        "G17.6 redirects stdin like the actual Capri gesture child");
    Verify(CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=opencv_loading") ==
           "DIAG · Mengimpor OpenCV" &&
           CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=opencv_ready") == "DIAG · OpenCV siap",
        "G17.6 separate OpenCV loading/ready stages visible in Night City");
    Verify(CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=mediapipe_loading") ==
           "DIAG · Mengimpor MediaPipe" &&
           CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=mediapipe_ready") == "DIAG · MediaPipe siap",
        "G17.6 separate MediaPipe loading/ready stages visible");
    Verify(CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=landmarker_initializing") ==
           "DIAG · Menyiapkan HandLandmarker" &&
           CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=landmarker_closed") ==
           "DIAG · Model berhasil dibuat dan ditutup",
        "G17.6 bounded HandLandmarker ready/closed stages");
    Verify(CapriGestureStartupDoctor.StageLabel(null) == null &&
           CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=opencv_loading private=C:\\secrets") == null &&
           CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=opencv_loading\nframe=private") == null,
        "G17.6 leaked paths, multi-line frames or unknown stdout rejected");
    Verify(CapriGestureStartupDoctor.StageName(
               "[C16-G176] phase=opencv_loading") == "opencv_loading" &&
           CapriGestureStartupDoctor.StageName(
               "[C16-G176] phase=private") == null,
        "G17.6 only whitelisted phase names appear in final diagnostic status");
    Verify(CapriGestureStartupDoctor.EnvironmentFlags(
               "[C16-G176] env_flags=10001000") == "10001000" &&
           CapriGestureStartupDoctor.EnvironmentFlags(
               "[C16-G176] env_flags=00000000") == "00000000",
        "G17.6 environment audit keeps only eight presence bits");
    Verify(CapriGestureStartupDoctor.EnvironmentFlags(
               "[C16-G176] env_flags=10001000 path=C:\\secret") == null &&
           CapriGestureStartupDoctor.EnvironmentFlags(
               "[C16-G176] env_flags=1000100X") == null &&
           CapriGestureStartupDoctor.EnvironmentFlags(
               "[C16-G176] env_flags=000000000") == null &&
           CapriGestureStartupDoctor.EnvironmentFlags(null) == null,
        "G17.6 environment values, extra bytes and arbitrary stdout are rejected");
    var g176Info = CapriGestureStartupDoctor.BuildStartInfo(
        @"C:\FakeCapriRepo");
    Verify(g176Info.FileName.EndsWith(
               @"workspace\.venv-gesture\Scripts\python.exe",
               StringComparison.OrdinalIgnoreCase) &&
           g176Info.UseShellExecute == false &&
           g176Info.CreateNoWindow &&
           g176Info.RedirectStandardInput &&
           g176Info.RedirectStandardOutput &&
           !g176Info.RedirectStandardError &&
           g176Info.ArgumentList.Count == 4 &&
           g176Info.ArgumentList[2] ==
               "satou.control.gesture_launch_parity_g176" &&
           g176Info.ArgumentList[3] == "--offline-launch-parity",
        "G17.6 uses the same local gesture venv/redirected pipe without real input");

    // G17.7: The G176 doctor passed in real Capri, but G15 still stalls.
    // The next probe must include the STOP listener and cooperative input
    // lock WITHOUT any camera, microphone or synthetic desktop input.
    Verify(CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=stop_listener_ready") ==
           "DIAG · Thread STOP siap" &&
           CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=input_lock_acquired") ==
           "DIAG · Lock input Windows diperoleh",
        "G17.7 fixed G15 stop-listener and input-lock stages");
    Verify(CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=lock_denied") ==
           "DIAG · Lock input tidak tersedia" &&
           CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=operator_stop") ==
           "DIAG · Pembatalan terdeteksi",
        "G17.7 denied input lock and STOP fail closed");
    var g177Info = CapriGestureStartupDoctor.BuildStartInfo(
        @"C:\FakeCapriRepo", g15Parity: true);
    Verify(g177Info.ArgumentList.Count == 4 &&
           g177Info.ArgumentList[3] == "--offline-g15-lock-parity" &&
           g177Info.RedirectStandardInput &&
           g177Info.RedirectStandardOutput &&
           g177Info.UseShellExecute == false,
        "G17.7 no-camera G15 parity uses same redirected child protocol");
    Verify(CapriGestureStartupDoctor.StageLabel(
               "[C16-G176] phase=input_lock_acquired SECRET") == null &&
           CapriGestureStartupDoctor.StageName(
               "[C16-G176] phase=lock_denied") == "lock_denied",
        "G17.7 ignores freeform child stdout and only keeps exact stages");

    // G17.8: native imports now happen only AFTER typed G15 consent,
    // but BEFORE a STOP thread or Windows desktop input lease exists.
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=preloading_opencv") ==
           "STARTING · Memuat OpenCV sebelum input lock",
        "G17.8 native OpenCV preload stage visible before G15 input lock");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=opencv_preloaded") ==
           "STARTING · OpenCV sudah dimuat" &&
           CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=preloading_mediapipe") ==
           "STARTING · Memuat MediaPipe sebelum input lock",
        "G17.8 transition from completed CV2 preload to MediaPipe");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=mediapipe_preloaded") ==
           "STARTING · MediaPipe sudah dimuat" &&
           CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=dependencies_preloaded") ==
           "STARTING · Dependensi lokal siap; memasang pengaman G15",
        "G17.8 fully loaded libraries precede G15 listener + lock");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=stop_listener_ready") ==
           "STARTING · Pengaman STOP aktif",
        "G17.8 user-visible STOP listener is activated after preload");
    Verify(CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=preload_failed") ==
           "STARTING · Gagal memuat dependensi lokal" &&
           CapriGestureStartupPolicy.StageLabel(
               "[C16-G172] phase=preloading_opencv; PRIVATE") == null,
        "G17.8 preloader failure and private stdout are sanitized");

    // C17-CTR: multiple independent named preset layouts and legacy migration.
    var presetRoot = Path.Combine(root, "command-preset-layouts");
    var presetDefaults = CapriCommandPresetPreferences.Default;
    Verify(presetDefaults.Valid &&
           presetDefaults.Layouts is { Length: 1 } &&
           presetDefaults.ActiveLayout.Name == "Main" &&
           presetDefaults.ActiveSlots.Length == CapriCommandPresetPreferences.SlotCount,
        "C17-CTR one valid default layout with twelve empty slots");

    var desktopSlots = CapriCommandPresetPreferences.EmptySlots();
    desktopSlots[0] = new CapriCommandPresetSlot(
        "Notepad", "📝", "Capri, buka notepad");
    var desktopLayout = CapriCommandPresetLayout.Create("Desktop") with {
        Slots = desktopSlots
    };
    var multiLayout = presetDefaults with {
        Layouts = new[] { presetDefaults.ActiveLayout, desktopLayout },
        ActiveLayoutId = desktopLayout.Id
    };
    Verify(multiLayout.Valid &&
           multiLayout.ActiveLayout.Name == "Desktop" &&
           multiLayout.ActiveSlots[0].Command == "Capri, buka notepad",
        "C17-CTR switching active layout selects its own commands");

    var editedSlots = multiLayout.ActiveSlots.ToArray();
    editedSlots[1] = new CapriCommandPresetSlot(
        "Browser", "🌐", "Capri, buka firefox");
    var editedLayout = multiLayout.WithActiveSlots(editedSlots);
    Verify(editedLayout.Valid &&
           editedLayout.ActiveSlots[1].Command == "Capri, buka firefox" &&
           editedLayout.Layouts![0].Slots![0].Command == "",
        "C17-CTR editing active slots does not mutate another layout");

    Verify(CapriCommandPresetPreferences.Save(presetRoot, editedLayout) &&
           CapriCommandPresetPreferences.Load(presetRoot) is var savedLayouts &&
           savedLayouts.Valid &&
           savedLayouts.Layouts!.Length == 2 &&
           savedLayouts.ActiveLayout.Name == "Desktop" &&
           savedLayouts.ActiveSlots[1].Command == "Capri, buka firefox",
        "C17-CTR multiple layouts and active page persist across restart");

    var legacySlots = CapriCommandPresetPreferences.EmptySlots();
    legacySlots[0] = new CapriCommandPresetSlot(
        "Legacy Notepad", "📝", "Capri, buka notepad");
    var legacyPreferences = new CapriCommandPresetPreferences(true, legacySlots);
    File.WriteAllText(CapriCommandPresetPreferences.PathFor(presetRoot),
        System.Text.Json.JsonSerializer.Serialize(legacyPreferences));
    var migratedLayouts = CapriCommandPresetPreferences.Load(presetRoot);
    Verify(migratedLayouts.Valid &&
           migratedLayouts.Expanded &&
           migratedLayouts.Layouts is { Length: 1 } &&
           migratedLayouts.ActiveLayout.Name == "Main" &&
           migratedLayouts.ActiveSlots[0].Name == "Legacy Notepad" &&
           migratedLayouts.ActiveSlots[0].Command == "Capri, buka notepad",
        "C17-CTR old single-layout preset file migrates without losing slots");

    var duplicateName = multiLayout with {
        Layouts = new[] {
            multiLayout.Layouts![0],
            multiLayout.Layouts[1] with { Name = multiLayout.Layouts[0].Name }
        }
    };
    Verify(!duplicateName.Valid,
        "C17-CTR duplicate layout names are rejected");

    Console.WriteLine("PASS: [AVATAR SMOKE] checks=" + checks + " | failures=0" +
        (verbose ? " | detail=enabled" : " | detail=hidden (--verbose)"));
}
finally
{
    try { Directory.Delete(root, recursive: true); }
    catch (IOException) { }
    catch (UnauthorizedAccessException) { }
}
