@echo off
title project-vocab migrate
cd /d "%~dp0..\.."
"%~dp0..\..\.venv\Scripts\python.exe" main\src\shared\migrate.py
pause
