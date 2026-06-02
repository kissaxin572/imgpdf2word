@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ╔══════════════════════════════════════════════════════════════╗
echo ║   imgpdf2word — 依赖预下载脚本（在有网络的外网机器运行）   ║
echo ╚══════════════════════════════════════════════════════════════╝
echo.
echo 此脚本会尽力自动下载所有需要的组件。
echo 下载失败的项会给出明确的手动下载指引。
echo.

set "SCRIPT_DIR=%~dp0"
set "PKG_DIR=%SCRIPT_DIR%offline_packages"

if not exist "%PKG_DIR%" mkdir "%PKG_DIR%"

:: ================================================================
:: 1. 检测 Python
:: ================================================================
echo [1/6] 检测 Python 环境...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo   ✗ Python 未安装，请先安装 Python 3.9+
    pause
    exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo   ✓ Python %PYVER%
echo.

:: ================================================================
:: 2. 下载 Python 依赖包
:: ================================================================
echo [2/6] 下载 Python pip 依赖包...
echo.
pip download -r "%SCRIPT_DIR%requirements.txt" -d "%PKG_DIR%"
if %errorlevel% neq 0 (
    echo   ✗ 下载失败
    pause
    exit /b 1
)
set COUNT=0
for %%f in ("%PKG_DIR%\*.whl") do set /a COUNT+=1
echo   ✓ 已下载 %COUNT% 个包
echo.

:: ================================================================
:: 3. 下载 Tesseract 中文语言包
:: ================================================================
echo [3/6] 下载 Tesseract 中文语言包...
set "CHI_SIM=%PKG_DIR%\chi_sim.traineddata"
if exist "%CHI_SIM%" (
    echo   ✓ 已存在，跳过
) else (
    curl -L -o "%CHI_SIM%" "https://github.com/tesseract-ocr/tessdata_fast/raw/main/chi_sim.traineddata" 2>nul
    if exist "%CHI_SIM%" (
        echo   ✓ 下载完成
    ) else (
        echo   ⚠ 下载失败，请手动下载
        echo     地址: https://github.com/tesseract-ocr/tessdata_fast/raw/main/chi_sim.traineddata
        echo     保存到: %CHI_SIM%
    )
)
echo.

:: ================================================================
:: 4. 下载 Tesseract OCR 便携版
:: ================================================================
echo [4/6] 下载 Tesseract OCR 便携版（约 50MB）...

set "TS_ZIP=%PKG_DIR%\tesseract-portable.zip"

:: 尝试多个可能的 URL（版本号可能变化）
set "TS_DOWNLOADED=0"

:: URL 1: 最新稳定版
curl -L --max-time 300 -o "%TS_ZIP%" "https://github.com/UB-Mannheim/tesseract/releases/download/v5.5.0/tesseract-ocr-w64-portable-5.5.0.20241111.zip" 2>nul
if exist "%TS_ZIP%" (
    for %%f in ("%TS_ZIP%") do set TS_SIZE=%%~zf
    if !TS_SIZE! GTR 1000000 (
        set "TS_DOWNLOADED=1"
        echo   ✓ 下载完成 ^(!TS_SIZE! bytes^)
    ) else (
        del "%TS_ZIP%" 2>nul
    )
)

:: URL 2: 另一个版本
if !TS_DOWNLOADED!==0 (
    curl -L --max-time 300 -o "%TS_ZIP%" "https://github.com/UB-Mannheim/tesseract/releases/download/v5.4.1/tesseract-ocr-w64-portable-5.4.1.20240701.zip" 2>nul
    if exist "%TS_ZIP%" (
        for %%f in ("%TS_ZIP%") do set TS_SIZE=%%~zf
        if !TS_SIZE! GTR 1000000 (
            set "TS_DOWNLOADED=1"
            echo   ✓ 下载完成 ^(!TS_SIZE! bytes^)
        ) else (
            del "%TS_ZIP%" 2>nul
        )
    )
)

:: URL 3: 尝试通过 PowerShell 下载
if !TS_DOWNLOADED!==0 (
    echo   curl 下载失败，尝试 PowerShell...
    powershell -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; try { Invoke-WebRequest -Uri 'https://github.com/UB-Mannheim/tesseract/releases/download/v5.5.0/tesseract-ocr-w64-portable-5.5.0.20241111.zip' -OutFile '%TS_ZIP%' -TimeoutSec 300 } catch {}" 2>nul
    if exist "%TS_ZIP%" (
        for %%f in ("%TS_ZIP%") do set TS_SIZE=%%~zf
        if !TS_SIZE! GTR 1000000 (
            set "TS_DOWNLOADED=1"
            echo   ✓ 下载完成 ^(!TS_SIZE! bytes^)
        ) else (
            del "%TS_ZIP%" 2>nul
        )
    )
)

if !TS_DOWNLOADED!==0 (
    echo.
    echo   ⚠ Tesseract 便携版自动下载失败（这是正常的，文件约 50MB）
    echo.
    echo   ┌─────────────────────────────────────────────────────────┐
    echo   │  请手动下载并放入 offline_packages\:                     │
    echo   │                                                         │
    echo   │  访问: https://github.com/UB-Mannheim/tesseract/releases│
    echo   │  下载: tesseract-ocr-w64-portable-5.x.x.zip              │
    echo   │  重命名为: tesseract-portable.zip                       │
    echo   │  放入: %PKG_DIR%                                        │
    echo   │                                                         │
    echo   │  ★ 这个文件是 OCR 识别的核心，建议一定下载！            │
    echo   └─────────────────────────────────────────────────────────┘
)
echo.

:: ================================================================
:: 5. 下载 Python 嵌入式版本
:: ================================================================
echo [5/6] 下载 Python 嵌入式版本（约 10MB，可选）...

set "PY_ZIP=%PKG_DIR%\python-3.14.5-embed-amd64.zip"
set "PY_DOWNLOADED=0"

curl -L --max-time 120 -o "%PY_ZIP%" "https://www.python.org/ftp/python/3.14.5/python-3.14.5-embed-amd64.zip" 2>nul
if exist "%PY_ZIP%" (
    for %%f in ("%PY_ZIP%") do set PY_SIZE=%%~zf
    if !PY_SIZE! GTR 500000 (
        set "PY_DOWNLOADED=1"
        echo   ✓ 下载完成 ^(!PY_SIZE! bytes^)
    ) else (
        del "%PY_ZIP%" 2>nul
    )
)

if !PY_DOWNLOADED!==0 (
    echo.
    echo   ⚠ Python 嵌入式版本下载失败（可选组件）
    echo.
    echo   ┌─────────────────────────────────────────────────────────┐
    echo   │  Python 嵌入式版本可以让公安网机器无需安装 Python。     │
    echo   │  （如果公安网机器已有 Python 3.14 则不需要）            │
    echo   │                                                         │
    echo   │  手动下载:                                              │
    echo   │  https://www.python.org/ftp/python/3.14.5/              │
    echo   │  下载: python-3.14.5-embed-amd64.zip                    │
    echo   │  放入: %PKG_DIR%                                        │
    echo   └─────────────────────────────────────────────────────────┘
)
echo.

:: ================================================================
:: 6. 下载 get-pip.py（嵌入式 Python 用）
:: ================================================================
echo [6/6] 下载 get-pip.py（嵌入式 Python 安装 pip 用）...
set "GETPIP=%PKG_DIR%\get-pip.py"
if exist "%GETPIP%" (
    echo   ✓ 已存在，跳过
) else (
    curl -L --max-time 60 -o "%GETPIP%" "https://bootstrap.pypa.io/get-pip.py" 2>nul
    if exist "%GETPIP%" (
        echo   ✓ 下载完成
    ) else (
        echo   ⚠ 下载失败（非必需组件）
        echo     地址: https://bootstrap.pypa.io/get-pip.py
        echo     保存到: %GETPIP%
    )
)
echo.

:: ================================================================
:: 完成
:: ================================================================
echo ╔══════════════════════════════════════════════════════════════╗
echo ║                    下载完成！                                ║
echo ╠══════════════════════════════════════════════════════════════╣
echo ║                                                            ║
echo ║  offline_packages\ 内容:                                    ║
echo ║    *.whl                — %COUNT% 个 Python 包               ║
echo ║    chi_sim.traineddata  — 中文 OCR 语言包                   ║
if !TS_DOWNLOADED!==1 (
echo ║    tesseract-portable.zip — Tesseract OCR 便携版 ✓          ║
) else (
echo ║    tesseract-portable.zip — [需手动下载] Tesseract 便携版   ║
)
if !PY_DOWNLOADED!==1 (
echo ║    python-3.14.5-embed-amd64.zip — Python 嵌入式版 ✓        ║
) else (
echo ║    python-3.14.5-embed-amd64.zip — [可选] Python 嵌入式版   ║
)
echo ║                                                            ║
echo ║  拷贝整个 imgpdf2word 文件夹到公安网后:                    ║
echo ║  → 双击运行 install.bat 一键安装                           ║
echo ╚══════════════════════════════════════════════════════════════╝
echo.
pause
