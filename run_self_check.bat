@echo off
chcp 65001 >nul
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0"

set "PYTHON_EXE="
if exist "D:\anaconda\python.exe" set "PYTHON_EXE=D:\anaconda\python.exe"
if not defined PYTHON_EXE (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if not defined PYTHON_EXE set "PYTHON_EXE=%%P"
    )
)

if not defined PYTHON_EXE (
    echo SELF-CHECK FAILED: Python was not found.
    pause
    exit /b 1
)

"%PYTHON_EXE%" src\self_check.py
set "EXIT_CODE=%ERRORLEVEL%"
echo.
if not "%EXIT_CODE%"=="0" echo SELF-CHECK FAILED. Please keep this window and check the error above.
pause
exit /b %EXIT_CODE%
