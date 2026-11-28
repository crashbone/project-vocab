@echo off
rem Frontend and backend, each in its own window.
start "" "%~dp0backend.bat"
start "" "%~dp0frontend.bat"
