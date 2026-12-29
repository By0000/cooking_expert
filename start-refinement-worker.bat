@echo off
setlocal
cd /d "%~dp0"
if not defined COOKING_DATA_ROOT set "COOKING_DATA_ROOT=%~dp0cook-code-v2\var\graph-demo"
set "PYTHONPATH=%~dp0cook-data-core\src;%~dp0cook-code-v2\src"
rem Model calls are opt-in until the historical business scope is confirmed.
if /I "%COOKING_ALLOW_REFINEMENT_MODEL_CALLS%"=="1" (
  python -m cooking.recipes.refinement_worker --data-root "%COOKING_DATA_ROOT%" --allow-model-calls
) else (
  python -m cooking.recipes.refinement_worker --data-root "%COOKING_DATA_ROOT%" --watch-only
)
endlocal
