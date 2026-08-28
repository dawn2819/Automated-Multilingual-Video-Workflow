@echo off
title AI Media Localization Factory
echo ==========================================================
echo       Khoi chay AI Media Localization Factory
echo ==========================================================
echo.

cd /d "%~dp0"

:: Kiem tra virtual environment
if not exist "backend\venv\Scripts\python.exe" (
    echo [ERROR] Khong tim thay moi truong ao Python tai backend\venv.
    echo Vui long kiem tra lai quy trinh cai dat.
    pause
    exit /b
)

echo [+] Dang khoi dong API Server FastAPI...
echo [+] Giao dien web se duoc mo tai http://localhost:8000
echo [+] Mien truy cap mien phi tu xa (Cloudflare Tunnel) dang duoc thiet lap...
echo [+] Vui long giu cua so nay de duy tri ung dung hoat dong.
echo.

:: Cho 4 giay de server va tunnel khoi dong
start /b cmd /c "timeout /t 4 >nul && start http://localhost:8000"

:: Chay FastAPI bang Uvicorn trong virtual environment (bind host 0.0.0.0)
"backend\venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --app-dir backend

pause
