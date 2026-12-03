@echo off
chcp 65001 >nul
rem Остановить бота и его окна браузера.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop_bot.ps1"
pause
