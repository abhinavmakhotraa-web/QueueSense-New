@echo off
setlocal
cd /d "%~dp0"
echo.
echo  QueueSense - Local Demo Launcher
echo  --------------------------------
where py >nul 2>nul
if errorlevel 1 (
  echo Python Launcher was not found. Install Python 3.11 or 3.12 and enable the launcher.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv 2>nul
  if errorlevel 1 py -3.12 -m venv .venv
  if errorlevel 1 (
    echo Could not create a virtual environment. Install Python 3.11 or 3.12.
    pause
    exit /b 1
  )
)
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
if errorlevel 1 goto failed
python -m pip install -r requirements.txt
if errorlevel 1 goto failed
if not exist ".env" copy ".env.example" ".env" >nul
python -m compileall -q queuesense
if errorlevel 1 goto failed
echo.
echo Starting QueueSense at http://127.0.0.1:8000
echo Press Ctrl+C to stop the local server.
start "" http://127.0.0.1:8000
python run.py
goto end
:failed
echo.
echo Setup failed. Check the error above and verify your internet connection.
pause
:end
endlocal
