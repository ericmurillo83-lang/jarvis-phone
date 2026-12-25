@echo off
title Jarvis Phone
cd /d "%~dp0"
.venv\Scripts\python.exe setup\wake.py
pause
