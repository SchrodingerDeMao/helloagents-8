@echo off
setlocal

REM HelloAgents_v8 regression chain wrapper
REM Calls the Python regression runner: run_regression_chain.py

chcp 65001 >nul 2>nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "SCRIPT_DIR=%~dp0"
set "PY_RUNNER=%SCRIPT_DIR%run_regression_chain.py"

if not exist "%PY_RUNNER%" (
  echo [ERROR] Python runner not found: %PY_RUNNER%
  exit /b 2
)

where python >nul 2>nul
if %errorlevel%==0 (
  python -B -X utf8 "%PY_RUNNER%" %*
  exit /b %errorlevel%
)

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -B -X utf8 "%PY_RUNNER%" %*
  exit /b %errorlevel%
)

echo [ERROR] python/py not found. Please install Python 3 and add it to PATH.
exit /b 3
