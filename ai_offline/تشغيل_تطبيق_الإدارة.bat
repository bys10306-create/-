@echo off
chcp 65001 >nul
setlocal
title Local AI Server - Admin App
echo.
echo ============================================
echo    Local Offline AI - Admin Grading App
echo ============================================
echo.
echo Checking for running server...

set "DIR=%~dp0"
set "MODEL=%DIR%qwen2.5-3b-q4_k_m.gguf"
set "BIN=%DIR%llama-server.exe"

netstat -an | findstr ":8080" | findstr "LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo Server already running on port 8080
    goto OPEN
)

if not exist "%BIN%" (
    echo [ERROR] llama-server.exe not found in this folder
    pause
    exit /b 1
)
if not exist "%MODEL%" (
    echo [ERROR] Model file qwen2.5-3b-q4_k_m.gguf not found
    pause
    exit /b 1
)

echo Loading model (5-15 seconds on first start)...
echo.
start "Local AI Server" /min cmd /c "chcp 65001 >nul & cd /d ""%DIR%"" && llama-server.exe -m ""%MODEL%"" --port 8080 --host 127.0.0.1 --ctx-size 4096 --alias qwen2.5"

echo Waiting for server to be ready...
set /a tries=0
:WAIT
set /a tries+=1
if %tries% gtr 90 (
    echo [WARN] Server did not become ready in 90s. Check the minimized window.
    goto OPEN
)
powershell -NoProfile -Command "try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:8080/health' -TimeoutSec 2; if ($r.status -eq 'ok') { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if %errorlevel%==0 (
    echo [OK] Server is ready.
    goto OPEN
)
timeout /t 2 /nobreak >nul
goto WAIT

:OPEN
echo.
echo [OK] Local AI is running. Opening the Admin Grading App...
powershell -NoProfile -EncodedCommand UwB0AGEAcgB0AC0AUAByAG8AYwBlAHMAcwAgAC0ARgBpAGwAZQBQAGEAdABoACAAKABKAG8AaQBuAC0AUABhAHQAaAAgACgASgBvAGkAbgAtAFAAYQB0AGgAIABDADoAXABVAHMAZQByAHMAXABtAHUAcwB0AGEAZgBhAGEAIAAnAEQAZQBzAGsAdABvAHAAJwApACAAKABKAG8AaQBuAC0AUABhAHQAaAAgACcARQZGBjUGRwYnACAAKABKAG8AaQBuAC0AUABhAHQAaAAgACcAYQBpAF8AbwBmAGYAbABpAG4AZQAnACAAJwAqBjUGLQZKBi0GXwBIBl8AKgZEBi4GSgY1Bi4AaAB0AG0AbAAnACkAKQApAA==
echo.
echo To stop the server: close the minimized "Local AI Server" window.
echo.
pause
