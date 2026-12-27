@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "TMP=%CD%\work\tmp"
set "TEMP=%TMP%"
if not exist .venv\Scripts\python.exe call setup.bat
if errorlevel 1 exit /b 1
if not exist work\tmp mkdir work\tmp
if not exist models\yolo11s.pt .venv\Scripts\python.exe tools\assets.py
if not exist models\yolov8s-worldv2.pt .venv\Scripts\python.exe tools\assets.py
if not exist models\ViT-B-32.pt .venv\Scripts\python.exe tools\assets.py
if not exist demo\aboda.avi .venv\Scripts\python.exe tools\assets.py
.venv\Scripts\python.exe launch.py %*
if errorlevel 1 pause
