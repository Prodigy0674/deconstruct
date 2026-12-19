@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo   DECONSTRUCT - Instalador Automatico
echo ==========================================
echo.

set "UV_EXE="
where uv >nul 2>&1
if %errorlevel%==0 set "UV_EXE=uv"
if not defined UV_EXE if exist "%USERPROFILE%\.local\bin\uv.exe" set "UV_EXE=%USERPROFILE%\.local\bin\uv.exe"
if not defined UV_EXE if exist "%USERPROFILE%\.cargo\bin\uv.exe" set "UV_EXE=%USERPROFILE%\.cargo\bin\uv.exe"

if not defined UV_EXE (
    echo [1/4] Instalando gestor uv (no requiere permisos de administrador)...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    if exist "%USERPROFILE%\.local\bin\uv.exe" set "UV_EXE=%USERPROFILE%\.local\bin\uv.exe"
    if not defined UV_EXE if exist "%USERPROFILE%\.cargo\bin\uv.exe" set "UV_EXE=%USERPROFILE%\.cargo\bin\uv.exe"
) else (
    echo [1/4] Gestor uv detectado.
)

if not defined UV_EXE (
    echo Error: No se pudo instalar uv automaticamente. Verifica tu conexion a internet.
    pause
    exit /b 1
)

echo [2/4] Creando entorno Python 3.12...
"%UV_EXE%" venv --clear --python 3.12 "%~dp0.venv"
if %errorlevel% neq 0 (
    echo Error creando el entorno virtual.
    pause
    exit /b 1
)

echo [3/4] Descargando e instalando PyTorch, Demucs y dependencias (esto puede tardar 1-2 minutos)...
"%UV_EXE%" pip install --python "%~dp0.venv\Scripts\python.exe" -r "%~dp0requirements.txt"
if %errorlevel% neq 0 (
    echo Error instalando dependencias.
    pause
    exit /b 1
)

echo [4/4] Creando acceso directo en el Escritorio...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Create_Desktop_Shortcut.ps1"

echo.
echo ==========================================
echo   Listo! Ya puedes abrir Deconstruct
echo   desde el icono en tu Escritorio.
echo ==========================================
pause
