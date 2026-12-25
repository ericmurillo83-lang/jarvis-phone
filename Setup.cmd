@echo off
title Jarvis Phone setup
cd /d "%~dp0"
where uv >nul 2>nul && goto ready
if exist "%USERPROFILE%\.local\bin\uv.exe" set "PATH=%USERPROFILE%\.local\bin;%PATH%" && goto ready
echo.
echo   Getting uv, the small tool that sets up Python for Jarvis...
winget install --id astral-sh.uv -e --accept-source-agreements --accept-package-agreements
set "PATH=%LOCALAPPDATA%\Microsoft\WinGet\Links;%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul || (echo. & echo   uv didn't install. Get it from https://docs.astral.sh/uv and run Setup again. & pause & exit /b 1)
:ready
if not exist .venv (echo. & echo   Setting up Python. This takes a minute the first time... & uv venv -q -p 3.12 .venv || (pause & exit /b 1))
uv pip install -q -p .venv\Scripts\python.exe -r requirements.txt || (echo. & echo   Something didn't download. Check the internet and run Setup again. & pause & exit /b 1)
.venv\Scripts\python.exe setup\window.py %*
pause
