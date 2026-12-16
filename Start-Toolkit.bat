@echo off
rem Double-click this file to open the Project Toolkit window.
rem It needs Python (free). If Python is missing it opens the download page for you.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 tools\toolkit_ui.py --folder ..
  goto :done
)
where python >nul 2>nul
if %errorlevel%==0 (
  python tools\toolkit_ui.py --folder ..
  goto :done
)
echo.
echo Python is not installed yet. It is free and needed once.
echo Opening the download page. Install it, tick "Add python.exe to PATH", then double-click this file again.
start https://www.python.org/downloads/
:done
pause
