@echo off
setlocal
cd /d "%~dp0"
if not exist work\tmp mkdir work\tmp
set "TMP=%CD%\work\tmp"
set "TEMP=%TMP%"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
if not exist .venv\Scripts\python.exe (
  py -3.12 -m venv .venv || goto :fail
)
set "PY=%CD%\.venv\Scripts\python.exe"
set "TORCH_INDEX=cpu"
where nvidia-smi >nul 2>&1 && set "TORCH_INDEX=cu126"
if /i "%~1"=="cpu" set "TORCH_INDEX=cpu"
echo Installing PyTorch for %TORCH_INDEX% ...
"%PY%" -m pip install --no-cache-dir torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/%TORCH_INDEX% --timeout 120 || goto :fail
"%PY%" -m pip install --no-cache-dir -r requirements.txt || goto :fail
"%PY%" tools\assets.py || goto :fail
"%PY%" -m pip check || goto :fail
echo Smart Vision is ready. Run run.bat
exit /b 0
:fail
echo Installation failed. See details above.
pause
exit /b 1
