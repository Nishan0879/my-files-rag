@echo off
title My Files - setup
cd /d "%~dp0"
echo.
echo  My Files setup
echo  It needs about 9 GB of free disk space and an internet connection.
echo.

set "PY=py -3"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && goto have_python
set "PY=python"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && goto have_python
echo  Python 3.12 or newer is missing. Install it from https://www.python.org/downloads/
echo  Then double-click setup.bat again.
goto stop

:have_python
set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if exist "%OLLAMA%" goto have_ollama
for /f "delims=" %%i in ('where ollama 2^>nul') do set "OLLAMA=%%i"
if exist "%OLLAMA%" goto have_ollama
echo  Ollama is missing. Install it from https://ollama.com/download
echo  Then double-click setup.bat again.
goto stop

:have_ollama
echo  Step 1 of 2: installing small Python packages in this folder...
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
if not exist my_files mkdir my_files
echo  Done.
echo.
echo  Step 2 of 2: downloading two AI models: qwen3:8b, 5.2 GB, and bge-m3, 1.2 GB.
choice /c YN /m " Download them now"
if errorlevel 2 goto stop
"%OLLAMA%" pull bge-m3
if errorlevel 1 goto failed
"%OLLAMA%" pull qwen3:8b
if errorlevel 1 goto failed
echo.
echo  Setup is finished. Copy your files into my_files, then double-click start.bat.
goto stop

:failed
echo.
echo  Setup did not finish. Read the message above, then try again.
:stop
echo.
pause
