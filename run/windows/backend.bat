@echo off
title project-vocab backend
rem The backend only starts from main\src (relative paths to hidden\.env and the certificates).
cd /d "%~dp0..\..\main\src"
"%~dp0..\..\.venv\Scripts\python.exe" -m backend
pause
