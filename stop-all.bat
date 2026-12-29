@echo off
echo Stopping only processes listening on project ports 5173, 5174, 8003 and 8004...
for %%P in (5173 5174 8003 8004) do for /f "tokens=5" %%I in ('netstat -ano ^| findstr ":%%P .*LISTENING"') do taskkill /PID %%I /F >nul 2>nul
echo Done.
