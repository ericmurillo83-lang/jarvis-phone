@echo off
title Remove Jarvis Phone
cd /d "%~dp0"
.venv\Scripts\python.exe setup\remove.py
pause
