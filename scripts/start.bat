@echo off
cd /d "%~dp0.."

echo Starte lokales Docker-Projekt "intranet" unter http://127.0.0.1:8001/intranet ...
docker compose up --build -d

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Fehler beim Starten von Docker Compose. Bitte pruefen, ob Docker Desktop laeuft.
    pause
    exit /b %ERRORLEVEL%
)

timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:8001/intranet"
echo.
echo Laeuft lokal unter: http://127.0.0.1:8001/intranet
echo Stoppen mit:        docker compose down
pause
