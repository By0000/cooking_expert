@echo off
setlocal
cd /d "%~dp0"
where node >nul 2>nul || (echo Node.js 22 LTS is required.&pause&exit /b 1)
where npm >nul 2>nul || (echo npm is required.&pause&exit /b 1)
where python >nul 2>nul || (echo Python 3.11+ is required for CKBMS backend.&pause&exit /b 1)
if not exist node_modules\vite\bin\vite.js (
  call npm install
  if errorlevel 1 (pause&exit /b 1)
)
echo Starting independent CKBMS backend on 127.0.0.1:8004...
start "CKBMS backend" /b cmd /c "cd /d "%~dp0" && set PYTHONPATH=%~dp0..\cook-data-core\src;%~dp0 && python -m backend.main"
timeout /t 2 /nobreak >nul
call npm run check:backend
if errorlevel 1 (echo Backend failed to start.&pause&exit /b 1)
echo CKBMS frontend: http://127.0.0.1:5174
echo CKBMS backend:  http://127.0.0.1:8004
call npm run dev
endlocal
