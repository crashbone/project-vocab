@echo off
title project-vocab database
cd /d "%~dp0.."
"%~dp0..\.venv\Scripts\python.exe" main\src\shared\deploy.py
pause
