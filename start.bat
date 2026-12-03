@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem Сначала останавливаем прежний запуск (если остался), потом: вход в соцсети -> поиск каждые 30 минут.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop_bot.ps1"
python run.py --open --loop 30
pause
