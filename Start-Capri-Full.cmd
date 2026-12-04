@echo off
setlocal EnableExtensions DisableDelayedExpansion
REM C16-G16: Full Capri is Python-managed. This launcher never opens
REM the camera or grants Gesture/PC Control permissions automatically.
cd /d "%~dp0"
if errorlevel 1 (
    echo [CAPRI] Folder repository tidak dapat dibuka.
    exit /b 1
)
if not exist "main.py" (
    echo [CAPRI] main.py tidak ditemukan. Jalankan dari root repository.
    exit /b 1
)
where dotnet >nul 2>&1
if errorlevel 1 (
    echo [CAPRI] .NET SDK tidak ditemukan. Install SDK yang diperlukan.
    exit /b 1
)
where python >nul 2>&1
if errorlevel 1 (
    echo [CAPRI] Python untuk VoiceEngine tidak ditemukan pada PATH.
    exit /b 1
)
echo [CAPRI] Memastikan desktop build terbaru tersedia...
dotnet build "apps/satou-desktop/Satou.Desktop.csproj" --nologo --verbosity quiet
if errorlevel 1 (
    echo [CAPRI] Desktop build gagal. Voice/Gesture tidak diluncurkan.
    exit /b 1
)
echo [CAPRI] Menjalankan Voice + Chat + Avatar dalam SATU sesi.
echo [CAPRI] Gesture di Settings ^> CAPRI AVATAR atau Chat / ^> Start Gesture.
echo [CAPRI] Kamera OFF hingga konfirmasi popup MULAI. F9=Mic, F12=Stop Gesture.
python main.py --voice --avatar --character capri
set "CAPRI_EXIT_CODE=%ERRORLEVEL%"
if not "%CAPRI_EXIT_CODE%"=="0" echo [CAPRI] Runtime berhenti dengan error %CAPRI_EXIT_CODE%.
exit /b %CAPRI_EXIT_CODE%
