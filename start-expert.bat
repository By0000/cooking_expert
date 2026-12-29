@echo off
setlocal
cd /d "%~dp0cook-code-v2"
if not defined COOKING_DATA_ROOT set "COOKING_DATA_ROOT=%~dp0cook-code-v2\var\graph-demo"
if not exist "%COOKING_DATA_ROOT%\registry.sqlite3" (echo Shared registry not found: %COOKING_DATA_ROOT% & exit /b 2)
set PYTHONPATH=%~dp0cook-data-core\src;%~dp0cook-code-v2\src
start "Cooking API" /b cmd /c "cd /d "%~dp0cook-code-v2" && set PYTHONPATH=%~dp0cook-data-core\src;%~dp0cook-code-v2\src && set COOKING_DATA_ROOT=%COOKING_DATA_ROOT% && python -m apps.api.main"
timeout /t 2 /nobreak >nul
cd /d "%~dp0cook-code-v2\frontend"
call npm run dev -- --port 5173
endlocal
