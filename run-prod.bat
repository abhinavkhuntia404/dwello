@echo off
setlocal
set "ROOT=%~dp0"

echo Starting DWELLO Backend (http://127.0.0.1:8000)...
start "DWELLO Backend" cmd /k "cd /d "%ROOT%apps\backend" && .venv\Scripts\python.exe -m hypercorn app.main:app --bind 127.0.0.1:8000"

echo Starting DWELLO Frontend (Production Build on http://localhost:3000)...
start "DWELLO Frontend (Prod)" cmd /k "set "PATH=C:\Users\victus\nodejs;%PATH%" && cd /d "%ROOT%apps\frontend" && npm run start"

echo Waiting for servers to initialize...
timeout /t 5 /nobreak >nul

echo Opening DWELLO in browser...
start "" "http://localhost:3000"
endlocal
