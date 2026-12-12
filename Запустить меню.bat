@echo off
chcp 65001 >nul
title Чайный таун — меню
cd /d "%~dp0"

set "PYEXE="
where py >nul 2>nul
if not errorlevel 1 set "PYEXE=py"
if not defined PYEXE (
    where python >nul 2>nul
    if not errorlevel 1 set "PYEXE=python"
)
if not defined PYEXE (
    echo.
    echo   Python не найден в системе.
    echo   Установи его с https://www.python.org/downloads/
    echo   и при установке поставь галочку "Add python.exe to PATH".
    echo.
    pause
    exit /b 1
)

echo Запускаю меню через %PYEXE% ...
"%PYEXE%" run.py --serve %*

if errorlevel 1 (
    echo.
    echo   Запуск не удался. Текст ошибки выше.
    echo   Частые причины: не все файлы проекта на месте, порт занят.
    echo   Попробуй: run.py --offline --port 8010
    echo.
    pause
)