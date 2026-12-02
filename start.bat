@echo off
title J.A.R.V.I.S.
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py
where %PY% >nul 2>nul || (
  echo Python is not installed. Get it from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH" during install.
  pause
  exit /b 1
)
if not exist .env (
  copy .env.example .env >nul
  echo Created .env - paste your keys into it, save, close Notepad, then run start.bat again.
  notepad .env
  exit /b 0
)
%PY% -m jarvis %*
pause
