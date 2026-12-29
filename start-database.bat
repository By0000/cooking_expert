@echo off
setlocal
cd /d "%~dp0cook-database"
if not defined COOKING_DATA_ROOT set "COOKING_DATA_ROOT=%~dp0cook-code-v2\var\graph-demo"
if not exist "%COOKING_DATA_ROOT%\registry.sqlite3" (echo Shared registry not found: %COOKING_DATA_ROOT% & exit /b 2)
set PYTHONPATH=%~dp0cook-data-core\src;%~dp0cook-database
start "CKBMS backend" /b cmd /c "cd /d "%~dp0cook-database" && set PYTHONPATH=%~dp0cook-data-core\src;%~dp0cook-database && set COOKING_DATA_ROOT=%COOKING_DATA_ROOT% && python -m backend.main"
timeout /t 2 /nobreak >nul
call npm run dev -- --port 5174
endlocal
