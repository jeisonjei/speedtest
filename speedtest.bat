@echo off
REM ============================================
REM  Быстрая оценка скорости интернета
REM  internet_speedtest.bat
REM ============================================

set SCRIPT=%~dp0internet_speedtest.py

REM Проверяем python
where python >nul 2>&1
if %errorlevel% equ 0 (
    python "%SCRIPT%" %*
    exit /b %errorlevel%
)

REM Проверяем py (Windows Python Launcher)
where py >nul 2>&1
if %errorlevel% equ 0 (
    py "%SCRIPT%" %*
    exit /b %errorlevel%
)

REM Python не найден
echo.
echo ⚠️  Python не найден.
echo.
echo Для работы speedtest нужен Python 3.10+.
echo.
echo Варианты установки:
echo   1. Microsoft Store:  winget install Python.Python.3.12
echo   2. Официальный сайт: https://www.python.org/downloads/
echo.
echo Или скачайте portable Python:
echo   https://www.python.org/ftp/python/3.12.7/python-3.12.7-embed-amd64.zip
echo.
pause
exit /b 1
