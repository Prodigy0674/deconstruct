@echo off
setlocal
cd /d "%~dp0"

set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Virtual environment not found at %PY%
    pause
    exit /b 1
)

REM Check if server is already listening on port 8765
powershell -NoProfile -Command "try { $c = New-Object System.Net.Sockets.TcpClient('127.0.0.1', 8765); $c.Close(); exit 0 } catch { exit 1 }"
if %errorlevel% neq 0 (
    start "Deconstruct Server" /min "%PY%" "%~dp0server.py"
    timeout /t 2 /nobreak >nul
)

REM Open in Edge/Chrome App Mode for a native desktop feel
where msedge >nul 2>&1
if %errorlevel%==0 (
    start "" msedge --app=http://127.0.0.1:8765
    exit /b 0
)

where chrome >nul 2>&1
if %errorlevel%==0 (
    start "" chrome --app=http://127.0.0.1:8765
    exit /b 0
)

start "" http://127.0.0.1:8765
