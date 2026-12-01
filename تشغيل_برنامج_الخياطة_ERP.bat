@echo off
title Little Princesses ERP v2.0 - Desktop Edition
chcp 65001 > nul
cd /d "%~dp0"
echo ============================================================
echo   Little Princesses ERP v2.0.0 - Desktop Launcher
echo ============================================================

if not exist "apps\web-erp\dist\index.html" (
    call npm --prefix apps\web-erp run build
)

start "" pythonw services\measurement-studio\app.py
start "" pythonw services\marketing-growth\app.py
start "" pythonw desktop_gui.py
exit /b 0
