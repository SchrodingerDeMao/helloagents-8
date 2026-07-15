@echo off
setlocal

REM HelloAgents v9 scheduled regression example
REM 1) Copy this file to a stable local path
REM 2) Update HELLOAGENTS_V9_ROOT / LOG_DIR if needed
REM 3) Register it with Windows Task Scheduler

chcp 65001 >nul 2>nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

REM 默认使用当前用户的 Codex skills 目录；如你用的是本仓库路径，请改成实际路径（例如：F:\codex-development-tool\skills\helloagents）
set "HELLOAGENTS_V9_ROOT=%USERPROFILE%\.codex\skills\helloagents"
set "LOG_DIR=%HELLOAGENTS_V9_ROOT%\logs"

if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
for /f %%i in ('powershell -NoProfile -Command "(Get-Date).ToString('yyyyMMdd-HHmmss')"') do set "STAMP=%%i"

set "REPORT_FILE=%LOG_DIR%\run_regression_chain_%STAMP%.json"
set "ERR_FILE=%LOG_DIR%\run_regression_chain_%STAMP%.stderr.log"
set "WORKSPACE_DIR=%TEMP%\ha_v9_regression_%STAMP%"

python -X utf8 "%HELLOAGENTS_V9_ROOT%\scripts\run_regression_chain.py" --workspace-dir "%WORKSPACE_DIR%" --cleanup > "%REPORT_FILE%" 2> "%ERR_FILE%"
set "EXITCODE=%errorlevel%"

echo [INFO] report=%REPORT_FILE%
echo [INFO] stderr=%ERR_FILE%
exit /b %EXITCODE%

