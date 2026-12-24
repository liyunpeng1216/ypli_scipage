@echo off
chcp 65001 >nul
cd /d "%~dp0"
python tools\sync_publications.py
if errorlevel 1 goto end
python tools\build_pages.py
:end
pause
