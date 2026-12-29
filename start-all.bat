@echo off
start "Cooking expert system" cmd /k "%~dp0start-expert.bat"
timeout /t 2 /nobreak >nul
start "CKBMS management system" cmd /k "%~dp0start-database.bat"
start "Refinement worker" /b cmd /c "%~dp0start-refinement-worker.bat"
