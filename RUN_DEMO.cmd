@echo off
setlocal
cd /d "%~dp0"
echo StartupStressTest - THE BOYS
echo   1  Full simulator and offline jury demo
echo   2  React dashboard and Voice Advisor
choice /c 12 /n /m "Choose 1 or 2: "
if errorlevel 3 goto failed
if errorlevel 2 (set "mode=react") else (set "mode=streamlit")

if not exist ".venv\Scripts\python.exe" (
  echo Creating the project Python environment...
  py -3 -m venv .venv
  if errorlevel 1 goto failed
)
if not exist ".venv\setup-complete" (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
  echo installed>".venv\setup-complete"
)

if "%mode%"=="react" goto react
echo Once Streamlit is ready, open http://127.0.0.1:8520/
".venv\Scripts\python.exe" -m streamlit run application\app.py --server.address 127.0.0.1 --server.port 8520
goto finish

:react
echo Once the server is ready, open http://127.0.0.1:8000/
".venv\Scripts\python.exe" -m uvicorn api_server:app --app-dir application --host 127.0.0.1 --port 8000
:finish
if not errorlevel 1 exit /b 0
:failed
echo Check the message above. For installation or port issues, see README.md.
pause
exit /b 1
