@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title imgpdf2word — Build

echo.
echo ╔══════════════════════════════════════════════════════════════╗
echo ║     imgpdf2word — Windows 可执行文件构建脚本                ║
echo ╚══════════════════════════════════════════════════════════════╝
echo.

set "PROJECT_DIR=%~dp0"
cd /d "%PROJECT_DIR%"

:: ================================================================
:: Step 1: Validate prerequisites
:: ================================================================
echo [1/6] 验证构建前提条件...
echo.

:: Check Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo   ✗ Python not found in PATH
    pause & exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do echo   ✓ Python %%v

:: Check PyInstaller
python -c "import PyInstaller" 2>nul
if %errorlevel% neq 0 (
    echo   → Installing PyInstaller...
    pip install pyinstaller >nul 2>&1
    if %errorlevel% neq 0 (
        echo   ✗ Failed to install PyInstaller
        pause & exit /b 1
    )
)
echo   ✓ PyInstaller ready

:: Check Tesseract
set "TESSERACT_OK=0"
if exist "%PROJECT_DIR%tesseract\tesseract.exe" (
    echo   ✓ Tesseract portable found
    set "TESSERACT_OK=1"
) else (
    echo   ⚠ tesseract\tesseract.exe NOT found
    echo     The built .exe will NOT support OCR (image/scanned PDF).
    echo.
    echo   ┌─────────────────────────────────────────────────────────┐
    echo   │  To include OCR support:                                │
    echo   │  1. Download Tesseract from GitHub:                     │
    echo   │     https://github.com/UB-Mannheim/tesseract/releases   │
    echo   │  2. Install to this project's tesseract\ folder          │
    echo   │  3. Re-run this build script                            │
    echo   └─────────────────────────────────────────────────────────┘
    echo.
)

:: Check chi_sim.traineddata
if exist "%PROJECT_DIR%tesseract\tessdata\chi_sim.traineddata" (
    echo   ✓ Chinese language data ready
) else (
    echo   → Copying chi_sim.traineddata to tesseract\tessdata\...
    if not exist "%PROJECT_DIR%tesseract\tessdata" mkdir "%PROJECT_DIR%tesseract\tessdata"
    if exist "%PROJECT_DIR%offline_packages\chi_sim.traineddata" (
        copy /Y "%PROJECT_DIR%offline_packages\chi_sim.traineddata" "%PROJECT_DIR%tesseract\tessdata\" >nul
        echo   ✓ Chinese language data copied
    ) else (
        echo   ⚠ chi_sim.traineddata not found
    )
)

:: Check source files
if not exist "%PROJECT_DIR%app.py" ( echo   ✗ app.py missing & pause & exit /b 1 )
if not exist "%PROJECT_DIR%converter.py" ( echo   ✗ converter.py missing & pause & exit /b 1 )
if not exist "%PROJECT_DIR%freeze_utils.py" ( echo   ✗ freeze_utils.py missing & pause & exit /b 1 )
if not exist "%PROJECT_DIR%imgpdf2word.spec" ( echo   ✗ imgpdf2word.spec missing & pause & exit /b 1 )
echo   ✓ All source files present

echo.

:: ================================================================
:: Step 2: Quick syntax check
:: ================================================================
echo [2/6] 语法检查...
python -c "import app" 2>&1 | findstr /V "^$"
if %errorlevel% neq 0 (
    echo   ⚠ app.py import may have issues (check if dependencies installed)
) else (
    echo   ✓ app.py OK
)
python -c "import converter" 2>&1 | findstr /V "^$"
if %errorlevel% equ 0 ( echo   ✓ converter.py OK )

echo.

:: ================================================================
:: Step 3: Clean previous build
:: ================================================================
echo [3/6] 清理旧构建...
if exist "%PROJECT_DIR%build" rmdir /s /q "%PROJECT_DIR%build" 2>nul
if exist "%PROJECT_DIR%dist" rmdir /s /q "%PROJECT_DIR%dist" 2>nul
echo   ✓ 清理完成

echo.

:: ================================================================
:: Step 4: Run PyInstaller
:: ================================================================
echo [4/6] 执行 PyInstaller 构建（可能需要几分钟）...
echo.
pyinstaller imgpdf2word.spec --clean --noconfirm
if %errorlevel% neq 0 (
    echo.
    echo   ✗ PyInstaller 构建失败！请检查上方错误信息。
    pause
    exit /b 1
)
echo.
echo   ✓ PyInstaller 构建完成

:: ================================================================
:: Step 5: Verify output
:: ================================================================
echo.
echo [5/6] 验证输出...

if not exist "%PROJECT_DIR%dist\imgpdf2word\imgpdf2word.exe" (
    echo   ✗ dist\imgpdf2word\imgpdf2word.exe not found!
    pause & exit /b 1
)
echo   ✓ imgpdf2word.exe

if not exist "%PROJECT_DIR%dist\imgpdf2word\_internal" (
    echo   ✗ _internal directory not found!
    pause & exit /b 1
)
echo   ✓ _internal directory

:: Check bundled Tesseract
if exist "%PROJECT_DIR%dist\imgpdf2word\_internal\tesseract\tesseract.exe" (
    echo   ✓ Tesseract bundled in _internal
) else (
    echo   ⚠ Tesseract NOT in bundle (OCR will not work)
    echo      Run Tesseract installer first, then rebuild.
)

:: Check templates
if exist "%PROJECT_DIR%dist\imgpdf2word\_internal\templates\index.html" (
    echo   ✓ Templates bundled
)
if exist "%PROJECT_DIR%dist\imgpdf2word\_internal\static" (
    echo   ✓ Static files bundled
)

:: Report size
echo.
echo   Build size:
for %%d in ("%PROJECT_DIR%dist\imgpdf2word") do (
    for /f "tokens=3" %%s in ('dir /s "%%d" 2^>nul ^| findstr "File(s)"') do (
        set TOTAL_BYTES=%%s
    )
)
if defined TOTAL_BYTES (
    set /a TOTAL_MB=!TOTAL_BYTES! / 1048576
    echo     Total: ~!TOTAL_MB! MB
)

echo.

:: ================================================================
:: Step 6: Quick smoke test
:: ================================================================
echo [6/6] 烟雾测试（5 秒启动测试）...
echo.

echo   Starting imgpdf2word.exe...
start "" "%PROJECT_DIR%dist\imgpdf2word\imgpdf2word.exe"

:: Wait for server to start
set /a "WAIT=0"
:wait_loop
timeout /t 1 /nobreak >nul
set /a WAIT+=1

:: Check if process is running
tasklist /fi "imagename eq imgpdf2word.exe" 2>nul | findstr "imgpdf2word.exe" >nul
if %errorlevel% equ 0 (
    :: Try health check
    curl -s http://127.0.0.1:5000/health >nul 2>&1
    if %errorlevel% equ 0 (
        echo   ✓ Server is running and responding
    ) else (
        if !WAIT! LSS 10 (
            goto :wait_loop
        )
        echo   ⚠ Server process found but not responding yet
    )
) else (
    if !WAIT! LSS 8 (
        goto :wait_loop
    )
    echo   ⚠ Server not started (may be normal — check manually)
)

:: Kill the test process
taskkill /f /im imgpdf2word.exe >nul 2>&1
echo   ✓ Test complete

echo.

:: ================================================================
:: Done
:: ================================================================
echo ╔══════════════════════════════════════════════════════════════╗
echo ║                    ✓ 构建完成！                              ║
echo ╠══════════════════════════════════════════════════════════════╣
echo ║                                                            ║
echo ║  输出: dist\imgpdf2word\                                   ║
echo ║  可执行文件: dist\imgpdf2word\imgpdf2word.exe               ║
echo ║                                                            ║
if !TESSERACT_OK!==1 (
echo ║  OCR 支持: ✓ 已捆绑 Tesseract                              ║
) else (
echo ║  OCR 支持: ✗ 请提取 Tesseract 后重新构建                    ║
)
echo ║                                                            ║
echo ║  下一步: 使用 Inno Setup 打包为安装程序                      ║
echo ║          "E:\Software\inno6\ISCC.exe" installer.iss            ║
echo ╚══════════════════════════════════════════════════════════════╝
echo.
pause
