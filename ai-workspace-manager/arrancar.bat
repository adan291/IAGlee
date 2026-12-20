@echo off
rem Arranca AIGlee: backend (puerto 8000) y web (puerto 3000) en dos ventanas.
rem Para pararlo, cierra las dos ventanas.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo No existe el entorno virtual .venv. Mira COMO_ARRANCAR.txt, apartado "Primera vez".
  pause
  exit /b 1
)

start "AIGlee backend" cmd /k ".venv\Scripts\python -m uvicorn app.main:app --port 8000"
start "AIGlee web" cmd /k "cd frontend && pnpm dev"

rem Espera a que arranque la web y la abre en el navegador
timeout /t 8 /nobreak >nul
start "" http://localhost:3000
