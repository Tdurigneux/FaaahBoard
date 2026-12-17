@echo off
setlocal
REM Compile FaaahBoard.exe en local (Windows, Python 3.10+ installe)
cd /d "%~dp0"

REM --- Trouve le vrai python.exe (evite les alias/raccourcis de Windows)
set "PY="
for /f "delims=" %%i in ('python -c "import sys; print(sys.executable)" 2^>nul') do set "PY=%%i"
if not defined PY for /f "delims=" %%i in ('py -c "import sys; print(sys.executable)" 2^>nul') do set "PY=%%i"
if not defined PY (
  echo Python introuvable. Installe-le depuis https://www.python.org
  goto :err
)
echo Python utilise : %PY%

REM --- Environnement isole dans .venv (cree une seule fois)
if not exist ".venv\Scripts\python.exe" (
  echo Creation de l'environnement .venv ...
  "%PY%" -m venv .venv || goto :err
)
set "VPY=%~dp0.venv\Scripts\python.exe"

"%VPY%" -m pip install --upgrade pip -q
"%VPY%" -m pip install -r requirements.txt || goto :err

"%VPY%" -m PyInstaller --noconfirm --clean --onefile --noconsole ^
  --name FaaahBoard ^
  --paths src ^
  --collect-data customtkinter ^
  --collect-binaries sounddevice ^
  --collect-all soundfile ^
  --add-data "sounds;sounds" ^
  src\main.py || goto :err

echo.
echo OK : dist\FaaahBoard.exe
pause
exit /b 0

:err
echo.
echo ECHEC de la compilation
pause
exit /b 1
