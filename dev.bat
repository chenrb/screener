@echo off
chcp 65001 >nul 2>&1
cd /d "%~dp0"

REM -- kill existing server on port 8000 --
for /f "tokens=5" %%a in ('netstat -aon ^| findstr "127.0.0.1:8000.*LISTENING"') do (
    echo Killing existing server on port 8000 ^(PID %%a^)...
    taskkill /PID %%a /F >nul 2>&1
)
timeout /t 1 /nobreak >nul

REM -- config check --
if not exist "config.yaml" (
    echo config.yaml not found, copying from config_example.yaml ...
    copy config_example.yaml config.yaml
    echo Please edit config.yaml.
    exit /b 1
)

REM -- venv --
if not exist ".venv\Scripts\activate.bat" (
    echo Creating virtual environment ...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create venv.
        exit /b 1
    )
)
call .venv\Scripts\activate.bat
python --version

REM -- deps --
echo Installing dependencies...
pip install -q -r requirements.txt

REM -- migrate --
echo Running migrations...
python manage.py migrate

REM -- runserver --
echo Starting dev server on http://127.0.0.1:8000
python manage.py runserver 127.0.0.1:8000
