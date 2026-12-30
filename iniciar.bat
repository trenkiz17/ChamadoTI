@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto executar
where py >nul 2>&1
if errorlevel 1 (
  python -m venv .venv
) else (
  py -3 -m venv .venv
)
if errorlevel 1 goto erro
:executar
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto erro
echo Abra http://127.0.0.1:5000 no navegador. Para parar use Ctrl+C.
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto erro
exit /b
:erro
echo Confira a instalacao do Python 3.11 ou superior, a conexao e a porta 5000.
pause
exit /b 1
