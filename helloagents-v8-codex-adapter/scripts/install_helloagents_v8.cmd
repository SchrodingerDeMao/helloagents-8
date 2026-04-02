@echo off
setlocal

REM HelloAgents_v8 - Codex adapter installer (CMD wrapper)
REM Calls the Python installer: install_helloagents_v8.py
REM Installer syncs latest execution terminology: write_packet = packet type; execution-packets/*.md = task truth source; write-packets.md = index only.

REM Switch console codepage to UTF-8 for Python output
chcp 65001 >nul 2>nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "SCRIPT_DIR=%~dp0"
set "PY_INSTALLER=%SCRIPT_DIR%install_helloagents_v8.py"

REM When launched via double click (cmd.exe /c), the window closes immediately.
REM If started with /c, pause at the end unless HA_INSTALL_NO_PAUSE is set.
set "HA_INSTALL_SHOULD_PAUSE="
echo %CMDCMDLINE% | find /i " /c " >nul 2>nul
if %errorlevel%==0 set "HA_INSTALL_SHOULD_PAUSE=1"
if defined HA_INSTALL_NO_PAUSE set "HA_INSTALL_SHOULD_PAUSE="

echo [TIP] Run with --help to see options (model_reasoning_effort etc).
echo [TIP] Example: %~nx0 --sub-agent-reasoning-effort high --role-reasoning-effort monitor=low
echo [TIP] No args => interactive menu (--wizard).
echo [TIP] Terminology synced: write_packet = packet type, execution-packets/*.md = task source, write-packets.md = index only.

if not exist "%PY_INSTALLER%" (
  echo [ERROR] Python installer not found: %PY_INSTALLER%
  exit /b 2
)

set "HA_ARGS=%*"
if "%~1"=="" set "HA_ARGS=--wizard"

where python >nul 2>nul
if %errorlevel%==0 (
  python -B "%PY_INSTALLER%" %HA_ARGS%
  set "EXITCODE=%errorlevel%"
  goto :__done
)

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -B "%PY_INSTALLER%" %HA_ARGS%
  set "EXITCODE=%errorlevel%"
  goto :__done
)

echo [ERROR] python/py not found. Please install Python 3 and add it to PATH.
set "EXITCODE=3"

:__done
if defined HA_INSTALL_SHOULD_PAUSE (
  echo.
  echo [INFO] Press any key to close this window...
  pause >nul
)
exit /b %EXITCODE%

