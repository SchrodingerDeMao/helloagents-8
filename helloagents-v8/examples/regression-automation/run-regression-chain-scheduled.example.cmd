@echo off
setlocal

REM HelloAgents_v8 scheduled regression example
REM 1) Copy this file to a stable local path
REM 2) Update HELLOAGENTS_V8_ROOT / LOG_DIR if needed
REM 3) Register it with Windows Task Scheduler

chcp 65001 >nul 2>nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "HELLOAGENTS_V8_ROOT=C:\Users\Administrator\.codex\skills\helloagents-v8"
set "LOG_DIR=%HELLOAGENTS_V8_ROOT%\logs"

if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
for /f %%i in ('powershell -NoProfile -Command "(Get-Date).ToString('yyyyMMdd-HHmmss')"') do set "STAMP=%%i"

set "REPORT_FILE=%LOG_DIR%\run_regression_chain_%STAMP%.json"
set "ERR_FILE=%LOG_DIR%\run_regression_chain_%STAMP%.stderr.log"
set "WORKSPACE_DIR=%TEMP%\ha_v8_regression_%STAMP%"

python -X utf8 "%HELLOAGENTS_V8_ROOT%\scripts\run_regression_chain.py" --workspace-dir "%WORKSPACE_DIR%" --cleanup > "%REPORT_FILE%" 2> "%ERR_FILE%"
set "EXITCODE=%errorlevel%"

echo [INFO] report=%REPORT_FILE%
echo [INFO] stderr=%ERR_FILE%
exit /b %EXITCODE%
