@echo off
rem Windows: doppio clic per avviare il gateway
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 run_gateway.py %*
) else (
    python run_gateway.py %*
)
echo.
pause
