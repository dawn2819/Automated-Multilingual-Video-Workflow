@echo off
title AI Media - Cookie Extractor
cd /d "%~dp0"
echo ==========================================================
echo        AI Media Cookie Extractor
echo ==========================================================
echo Vui long DONG hoan toan Microsoft Edge truoc khi nhan phim bat ky de tiep tuc...
echo ==========================================================
pause
"backend\venv\Scripts\python.exe" extract_cookies.py
pause
