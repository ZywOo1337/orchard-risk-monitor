@echo off
setlocal
chcp 65001 >nul
title Smart Orchard Operations

set "PYTHONUTF8=1"
set "STREAMLIT_BROWSER_GATHER_USAGE_STATS=false"
cd /d "%~dp0"

set "PYTHON_EXE="
if exist "D:\anaconda\python.exe" set "PYTHON_EXE=D:\anaconda\python.exe"
if not defined PYTHON_EXE (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if not defined PYTHON_EXE set "PYTHON_EXE=%%P"
    )
)

if not defined PYTHON_EXE goto NO_PYTHON

"%PYTHON_EXE%" -m streamlit --version >nul 2>&1
if errorlevel 1 goto NO_STREAMLIT

echo ============================================================
echo Smart Orchard operations system is starting.
echo ============================================================
echo.
echo The browser will open in a few seconds:
echo http://localhost:8501
echo.
echo Keep this window open while the system is in use.
echo Press Ctrl+C here to stop the system.
echo.

if /i not "%ORCHARD_NO_BROWSER%"=="1" (
    start "" powershell.exe -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 3; Start-Process 'http://localhost:8501'"
)

"%PYTHON_EXE%" -m streamlit run "app\app.py" ^
    --server.address localhost ^
    --server.port 8501 ^
    --server.headless true ^
    --browser.gatherUsageStats false

set "EXIT_CODE=%ERRORLEVEL%"
if "%EXIT_CODE%"=="0" goto NORMAL_END

echo.
echo ============================================================
echo START FAILED. Error code: %EXIT_CODE%
echo Please take a screenshot of the error shown above.
echo ============================================================
echo.
pause
exit /b %EXIT_CODE%

:NO_PYTHON
echo.
echo START FAILED: Python was not found.
echo.
pause
exit /b 1

:NO_STREAMLIT
echo.
echo START FAILED: Streamlit is not installed.
echo Python: %PYTHON_EXE%
echo Run: "%PYTHON_EXE%" -m pip install -r requirements.txt
echo.
pause
exit /b 1

:NORMAL_END
echo.
echo The system has stopped.
pause
exit /b 0
