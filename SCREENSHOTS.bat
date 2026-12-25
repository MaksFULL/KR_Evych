@echo off
cd /d "%~dp0"
set "PYTHON=python"
where py >nul 2>nul
if not errorlevel 1 set "PYTHON=py -3"
%PYTHON% -c "import playwright.sync_api" >nul 2>nul
if errorlevel 1 (
 echo Playwright is required. Run the following command in your terminal:
 echo %PYTHON% -m pip install playwright
 pause
 exit /b 1
)
%PYTHON% screenshots.py msedge
if not errorlevel 1 start "" "%~dp0screenshots"
pause
