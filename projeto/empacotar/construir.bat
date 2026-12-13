@echo off
rem Gera o executavel em projeto\dist\myworkbench\ (Windows). Precisa do .venv com: pip install -e ".[empacotar]"
cd /d "%~dp0\.."
.venv\Scripts\python -m compileall -q src\myworkbench || exit /b 1
.venv\Scripts\python -m PyInstaller --noconfirm --clean --distpath dist --workpath build empacotar\myworkbench.spec
