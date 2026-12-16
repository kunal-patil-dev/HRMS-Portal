@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3 -m venv .venv
    ) else (
        where python >nul 2>nul
        if errorlevel 1 (
            echo Python was not found. Install Python 3.11 or 3.12 and add it to PATH.
            goto failed
        )
        python -m venv .venv
    )
    if errorlevel 1 goto failed
)

".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed

".venv\Scripts\python.exe" manage.py check
if errorlevel 1 goto failed

".venv\Scripts\python.exe" manage.py migrate
if errorlevel 1 goto failed

echo Starting HRMS at http://127.0.0.1:8000/
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
exit /b %errorlevel%

:failed
echo.
echo Project setup or startup failed. Review the error above.
pause
exit /b 1
