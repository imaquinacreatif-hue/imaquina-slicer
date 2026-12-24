@echo off
setlocal
cd /d "%~dp0"
py -3.12 --version >nul 2>&1
if errorlevel 1 (
  echo Esta fase de desarrollo necesita Python 3.12 de 64 bits.
  echo Instala Python desde https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo.
echo Preparacion completada. Abre INICIAR_WINDOWS.bat.
pause
exit /b 0
:fail
echo No se pudo preparar la aplicacion. Revisa el error anterior.
pause
exit /b 1
