@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "MODE=%~1"
if "%MODE%"=="" set "MODE=pdf"
if /i "%MODE%"=="pdf" goto setup
if /i "%MODE%"=="capture" goto setup
echo Usage: run.cmd pdf   or   run.cmd capture
goto fail
:setup
if exist ".venv\Scripts\python.exe" goto ready
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -m venv .venv || goto fail
goto ready
:python
python -m venv .venv || goto fail
:ready
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import sys; sys.exit(sys.version_info < (3, 10))"
if errorlevel 1 (
  echo Please use Python 3.10 or later.
  goto fail
)
if /i "%MODE%"=="capture" goto capture
"%PY%" -c "import PIL, reportlab" >nul 2>nul
if errorlevel 1 "%PY%" -m pip install "Pillow>=11,<14" "reportlab>=4.2,<5" || goto fail
"%PY%" sune.py pdf || goto fail
goto success
:capture
"%PY%" -m pip install -r requirements.txt || goto fail
"%PY%" -m playwright install chromium || goto fail
"%PY%" sune.py capture || goto fail
:success
popd
exit /b 0
:fail
echo Failed. See the error above.
popd
exit /b 1
