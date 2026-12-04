# S15 C6.9 — Capri front of dock and Settings

Date: 2026-11-26
Branch: feature/s15-c6-9-capri-front-of-dock-settings
Parent: feature/s15-c6-8-3-compact-actions-quick-correction
Status: implementation committed; native Windows QA pending.

## Accepted checkpoint C6.8.3
The owner confirmed the Capri voice-confirmation bubble / four-action Night City panel and right-click quick-correction flow looked correct. Keep all prior features: voice confirmation through the real Capri answer bubble, Bicara Lagi / Ketik Ulang / Benar / Batal, the original mini composer with draft preservation, final answers through bubble, manual Mic default, experimental toggle, avatar physics, Chat/All Chat, settings repair and F7/F8/F9/ESC. Misrecognized Whisper words in the screenshot do not mean STT accuracy is accepted. The parent branch contains a documentation-only owner acceptance commit 85e8c465cea762b3804ea270529a6af14d6d0881.

## Root cause
AvatarForm.EnsureTopmost() previously returned early when Settings or Chat was visible, skipping the non-activating HWND_TOPMOST SetWindowPos repair even though Capri TopMost was true. Dock and owned Settings activation could therefore shift their ordering above Capri. Partial seated clipping also previously blocked reassertion.

## Narrow correction
- CompanionScenePolicy.AllowAvatarTopmostReassert allows Capri z-order repair with Settings/Chat visible, while preserving the old Satou precedence and leaving radial/category menus usable.
- EnsureTopmost continues to use SWP_NOACTIVATE and no resizing/movement; avoids stealing keyboard focus. It permits Capri reassertion with partial HWND clipping, without removing the clipping region. Fully hidden/occluded, closing, transitions, and invisible guards remain.
- Dock Shown/Activated and Settings Shown/Activated trigger a forced z-order repair; opening Settings finishes with another non-activating repair. The existing dock/Settings ownership and UI remain unchanged.
- Desktop smoke contains pure policy regression checks for Capri vs Satou and active menus.

## Owner validation on Windows
Run git status --short --branch, git fetch origin, then git switch --track origin/feature/s15-c6-9-capri-front-of-dock-settings.
Run dotnet build apps/satou-desktop/Satou.Desktop.csproj.
Run dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj.
Run python main.py --voice --avatar --character capri.
Check Capri above dock while clicking and dragging it, and above Settings while opening pages, entering text and scrolling. Focus must stay in Settings when typing. Test seated, floating, window-perch, taskbar, drag, recall, partial occlusion, radial menu, Chat/All Chat and the C6.8.3 voice confirmation. Switch to Satou to confirm Settings precedence is unchanged. Check minimization and fullscreen suppression remain safe.

## Acceptance and rollback
Native Windows .NET build, smoke and physical UI QA have not been run in this GitHub edit session. Do not mark C6.9 accepted until owner feedback. Parent C6.8.3 remains intact for safe checkout rollback; never delete untracked files, local .env, user JSON or avatar packs.
